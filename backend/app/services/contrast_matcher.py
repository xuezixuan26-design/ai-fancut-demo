from __future__ import annotations

from math import sqrt
from typing import Any


CONTRAST_BRIDGE_WEIGHTS = {
    "energy_contrast": 0.30,
    "color_contrast": 0.25,
    "expression_contrast": 0.20,
    "gaze_continuity": 0.15,
    "composition_continuity": 0.10,
}


def rank_contrast_anchor_pairs(
    setup_clips: list[dict[str, Any]],
    reveal_clips: list[dict[str, Any]],
    endpoint_limit: int = 3,
) -> list[dict[str, Any]]:
    """Rank A-tail/B-head pairs without pretending missing embeddings exist."""
    setup_tail = setup_clips[-max(1, endpoint_limit) :]
    reveal_head = reveal_clips[: max(1, endpoint_limit)]
    ranked = [score_contrast_anchor_pair(setup, reveal) for setup in setup_tail for reveal in reveal_head]
    return sorted(
        ranked,
        key=lambda item: (
            not item.get("identity_conflict", False),
            float(item.get("transition_score") or 0),
            float(item.get("quality_floor") or 0),
        ),
        reverse=True,
    )


def score_contrast_anchor_pair(setup: dict[str, Any], reveal: dict[str, Any]) -> dict[str, Any]:
    setup_energy = _energy_score(setup)
    reveal_energy = _energy_score(reveal)
    energy_contrast = _clamp(reveal_energy - setup_energy)
    color_contrast = _color_contrast(setup, reveal)
    expression_contrast = _expression_contrast(setup, reveal)
    gaze_continuity = _gaze_continuity(setup, reveal)
    composition_continuity = _composition_continuity(setup, reveal)
    identity_similarity = _optional_vector_similarity(setup, reveal, "identity_embedding")
    quality_floor = min(_quality_score(setup), _quality_score(reveal))

    breakdown = {
        "energy_contrast": energy_contrast,
        "color_contrast": color_contrast,
        "expression_contrast": expression_contrast,
        "gaze_continuity": gaze_continuity,
        "composition_continuity": composition_continuity,
    }
    transition_score = sum(breakdown[key] * weight for key, weight in CONTRAST_BRIDGE_WEIGHTS.items())
    transition_score *= 0.72 + quality_floor * 0.28

    pending_features = []
    if identity_similarity is None:
        pending_features.append("identity_embedding")
    if not setup.get("gaze") or not reveal.get("gaze"):
        pending_features.append("gaze_label")
    if not _has_color_features(setup) or not _has_color_features(reveal):
        pending_features.append("color_features")

    identity_conflict = identity_similarity is not None and identity_similarity < 0.65
    if identity_conflict:
        transition_score = 0.0

    return {
        "schema": "ai-fancut.contrast-anchor-match.v1",
        "mode": "identity_preserving_contrast",
        "setup_key": _clip_key(setup),
        "reveal_key": _clip_key(reveal),
        "setup_timestamp": round(float(setup.get("start") or 0), 3),
        "reveal_timestamp": round(float(reveal.get("start") or 0), 3),
        "transition_score": round(_clamp(transition_score), 4),
        "contrast_score": round((energy_contrast * 0.55 + color_contrast * 0.45), 4),
        "continuity_score": round((gaze_continuity * 0.6 + composition_continuity * 0.4), 4),
        "identity_similarity": None if identity_similarity is None else round(identity_similarity, 4),
        "identity_conflict": identity_conflict,
        "quality_floor": round(quality_floor, 4),
        "score_breakdown": {key: round(value, 4) for key, value in breakdown.items()},
        "weights": CONTRAST_BRIDGE_WEIGHTS,
        "pending_features": sorted(set(pending_features)),
    }


def _energy_score(clip: dict[str, Any]) -> float:
    semantic = clip.get("semantic_features") or {}
    if semantic.get("energy_score") is not None:
        return _clamp(float(semantic["energy_score"]))
    motion = {"unknown": 0.35, "low": 0.2, "medium": 0.55, "high": 0.9}.get(str(clip.get("motion_energy") or "unknown"), 0.35)
    stage = _normalize_ten(clip.get("stage_lighting_score"))
    pose = _normalize_ten(clip.get("pose_score"))
    impact = max(_normalize_ten(clip.get("expression_score")), _normalize_ten(clip.get("beauty_impact_score")))
    return _clamp(motion * 0.45 + stage * 0.2 + pose * 0.2 + impact * 0.15)


def _color_contrast(a: dict[str, Any], b: dict[str, Any]) -> float:
    vector_similarity = _optional_vector_similarity(a, b, "color_embedding")
    if vector_similarity is not None:
        return _clamp(1.0 - vector_similarity)
    brightness_delta = abs(float(a.get("brightness") or 0) - float(b.get("brightness") or 0)) / 180.0
    saturation_delta = abs(float(a.get("saturation") or 0) - float(b.get("saturation") or 0)) / 180.0
    return _clamp(brightness_delta * 0.45 + saturation_delta * 0.55)


def _expression_contrast(a: dict[str, Any], b: dict[str, Any]) -> float:
    a_score = max(_normalize_ten(a.get("expression_score")), _normalize_ten(a.get("beauty_impact_score")))
    b_score = max(_normalize_ten(b.get("expression_score")), _normalize_ten(b.get("beauty_impact_score")))
    if a_score or b_score:
        return _clamp(b_score - a_score)
    a_tags = set(a.get("expression_tags") or [])
    b_tags = set(b.get("expression_tags") or [])
    calm = {"neutral", "cold_face", "quiet_gaze", "relaxed"}
    impact = {"open_mouth", "frown", "cold_stare", "hair_whip_turn", "pose_hit", "burst_expression"}
    return 1.0 if a_tags & calm and b_tags & impact else 0.45


def _gaze_continuity(a: dict[str, Any], b: dict[str, Any]) -> float:
    gaze_a = str(a.get("gaze") or "").lower()
    gaze_b = str(b.get("gaze") or "").lower()
    camera_values = {"camera", "direct", "direct_camera", "look_forward"}
    if gaze_a and gaze_b:
        if gaze_a in camera_values and gaze_b in camera_values:
            return 1.0
        return 0.82 if gaze_a == gaze_b else 0.42
    pos_a = str(a.get("subject_position") or "")
    pos_b = str(b.get("subject_position") or "")
    if pos_a and pos_b:
        return 0.72 if pos_a == pos_b else 0.5
    return 0.45


def _composition_continuity(a: dict[str, Any], b: dict[str, Any]) -> float:
    vector_similarity = _optional_vector_similarity(a, b, "composition_embedding")
    if vector_similarity is not None:
        return _clamp(vector_similarity)
    center_a = a.get("crop_center") or [0.5, 0.45]
    center_b = b.get("crop_center") or [0.5, 0.45]
    try:
        distance = sqrt((float(center_a[0]) - float(center_b[0])) ** 2 + (float(center_a[1]) - float(center_b[1])) ** 2)
    except (TypeError, ValueError, IndexError):
        distance = 0.5
    center_score = _clamp(1.0 - distance / 0.6)
    shot_a = str(a.get("shot_size") or "unknown")
    shot_b = str(b.get("shot_size") or "unknown")
    shot_score = 1.0 if shot_a == shot_b else 0.72 if {shot_a, shot_b} <= {"closeup", "medium_closeup", "half_body"} else 0.42
    return _clamp(center_score * 0.7 + shot_score * 0.3)


def _quality_score(clip: dict[str, Any]) -> float:
    semantic = clip.get("semantic_features") or {}
    if semantic.get("quality_score") is not None:
        return _clamp(float(semantic["quality_score"]))
    sharpness = _normalize_ten(clip.get("sharpness_score"))
    complete = 1.0 if clip.get("human_frame_complete", True) else 0.0
    return _clamp(sharpness * 0.55 + complete * 0.45)


def _optional_vector_similarity(a: dict[str, Any], b: dict[str, Any], key: str) -> float | None:
    vector_a = _feature_vector(a, key)
    vector_b = _feature_vector(b, key)
    if not vector_a or not vector_b or len(vector_a) != len(vector_b):
        return None
    dot = sum(x * y for x, y in zip(vector_a, vector_b))
    norm_a = sqrt(sum(x * x for x in vector_a))
    norm_b = sqrt(sum(y * y for y in vector_b))
    if norm_a <= 0 or norm_b <= 0:
        return None
    return _clamp((dot / (norm_a * norm_b) + 1.0) / 2.0)


def _feature_vector(clip: dict[str, Any], key: str) -> list[float]:
    raw = (clip.get("feature_vectors") or {}).get(key) or clip.get(key) or []
    try:
        return [float(value) for value in raw]
    except (TypeError, ValueError):
        return []


def _has_color_features(clip: dict[str, Any]) -> bool:
    return bool(_feature_vector(clip, "color_embedding")) or clip.get("brightness") is not None or clip.get("saturation") is not None


def _clip_key(clip: dict[str, Any]) -> str:
    return f"{clip.get('source')}::{float(clip.get('start') or 0):.3f}::{float(clip.get('end') or 0):.3f}"


def _normalize_ten(value: Any) -> float:
    try:
        return _clamp(float(value or 0) / 10.0)
    except (TypeError, ValueError):
        return 0.0


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, float(value)))
