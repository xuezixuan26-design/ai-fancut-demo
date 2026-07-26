from datetime import datetime, timezone
import math
import uuid
from typing import Any

from app.config import settings
from app.services.project_store import get_project
from app.utils.file_utils import project_dir
from app.utils.json_utils import read_json, write_json


EXPERIENCE_PATH = settings.storage_dir / "knowledge_base" / "experience_items.json"
EXPERIENCE_VERSION = "ai-fancut.experience-knowledge.v1"


def record_harness_experience(project_id: str, score: dict[str, Any]) -> dict[str, Any] | None:
    report = read_json(project_dir(project_id) / "harness_report.json", default={}) or {}
    run_id = str(score.get("run_id") or "")
    run = next(
        (
            item
            for item in report.get("runs") or []
            if str(item.get("run_id") or item.get("style_template") or "") == run_id
        ),
        {},
    )
    if not run:
        return None
    state = get_project(project_id)
    timeline = run.get("timeline") or {}
    items = timeline.get("timeline") or run.get("timeline_preview") or []
    condition = build_task_condition(state.candidate_clips, state.beats or {}, "ffmpeg")
    human_score = score.get("human_score")
    feedback_type = _feedback_type(human_score, bool(score.get("winner")), score.get("disliked") or [])
    entry = {
        "exp_id": str(uuid.uuid4()),
        "schema": EXPERIENCE_VERSION,
        "project_id": project_id,
        "template_id": str(run.get("style_template") or run_id),
        "condition": condition,
        "original_decision": {
            "selected_template": str(run.get("style_template") or run_id),
            "shot_ratio": _shot_ratio(items),
            "transition_type": run.get("transitions") or sorted({str(item.get("transition")) for item in items if item.get("transition")}),
            "effect_type": run.get("effects") or sorted({str(item.get("effect")) for item in items if item.get("effect")}),
        },
        "feedback_type": feedback_type,
        "feedback": {
            "human_score": human_score,
            "winner": bool(score.get("winner")),
            "liked": score.get("liked") or [],
            "disliked": score.get("disliked") or [],
            "notes": score.get("notes") or "",
        },
        "error_category": _error_categories(score.get("disliked") or [], score.get("notes") or ""),
        "weight": _initial_weight(human_score, bool(score.get("winner"))),
        "create_time": datetime.now(timezone.utc).isoformat(),
    }
    items_db = read_json(EXPERIENCE_PATH, default=[]) or []
    items_db = [
        item
        for item in items_db
        if not (item.get("project_id") == project_id and item.get("template_id") == entry["template_id"])
    ]
    items_db.append(entry)
    write_json(EXPERIENCE_PATH, items_db[-500:])
    return entry


def query_experiences(
    template_id: str | None,
    condition: dict[str, Any],
    limit: int = 5,
) -> dict[str, Any]:
    candidates = read_json(EXPERIENCE_PATH, default=[]) or []
    scored = []
    for item in candidates:
        if template_id and str(item.get("template_id")) != str(template_id):
            continue
        similarity = _condition_similarity(condition, item.get("condition") or {})
        effective_weight = float(item.get("weight") or 0) * _age_decay(item.get("create_time"))
        score = similarity * effective_weight
        if similarity >= 0.45:
            scored.append({**item, "match_score": round(score, 4), "condition_similarity": round(similarity, 4)})
    matches = sorted(scored, key=lambda item: item["match_score"], reverse=True)[:limit]
    negative = [item for item in matches if item.get("feedback_type") == "reject"]
    positive = [item for item in matches if item.get("feedback_type") == "accept"]
    return {
        "schema": "ai-fancut.experience-query.v1",
        "template_id": template_id,
        "condition": condition,
        "matches": matches,
        "constraints": {
            "avoid_transitions": _decision_values(negative, "transition_type"),
            "avoid_effects": _decision_values(negative, "effect_type"),
            "preferred_transitions": _decision_values(positive, "transition_type"),
            "preferred_effects": _decision_values(positive, "effect_type"),
        },
        "evidence_count": len(matches),
        "hard_block": False,
        "policy": "Experience evidence reranks decisions; it does not create a hard rule from a single sample.",
    }


def build_task_condition(candidate_clips: list[dict[str, Any]], beats: dict[str, Any], render_engine: str) -> dict[str, Any]:
    total = max(1, len(candidate_clips))
    close_count = sum(1 for clip in candidate_clips if clip.get("shot_size") in {"closeup", "medium_closeup"})
    energies = [_motion_energy(clip) for clip in candidate_clips]
    segments = beats.get("segments") or []
    dominant_segment = max(segments, key=lambda item: int(item.get("end_ms", 0)) - int(item.get("start_ms", 0)), default={})
    material_type = "stage" if sum(1 for clip in candidate_clips if _motion_energy(clip) >= 0.7) / total >= 0.4 else "mixed"
    return {
        "face_close_ratio": round(close_count / total, 3),
        "average_action_energy": round(sum(energies) / max(1, len(energies)), 3),
        "material_type": material_type,
        "audio_segment": dominant_segment.get("seg_type", "unknown"),
        "render_engine": render_engine,
    }


def experience_summary() -> dict[str, Any]:
    items = read_json(EXPERIENCE_PATH, default=[]) or []
    return {
        "schema": EXPERIENCE_VERSION,
        "item_count": len(items),
        "positive_count": sum(1 for item in items if item.get("feedback_type") == "accept"),
        "negative_count": sum(1 for item in items if item.get("feedback_type") == "reject"),
        "modified_count": sum(1 for item in items if item.get("feedback_type") == "partial_modify"),
        "latest_items": items[-5:],
    }


def _condition_similarity(current: dict[str, Any], historical: dict[str, Any]) -> float:
    numeric = []
    for key in ("face_close_ratio", "average_action_energy"):
        try:
            numeric.append(max(0.0, 1.0 - abs(float(current.get(key, 0)) - float(historical.get(key, 0)))))
        except (TypeError, ValueError):
            numeric.append(0.0)
    categorical = [
        1.0 if current.get(key) == historical.get(key) else 0.25 if not current.get(key) or not historical.get(key) else 0.0
        for key in ("material_type", "audio_segment", "render_engine")
    ]
    return sum(numeric) * 0.3 + sum(categorical) * (0.4 / 3)


def _age_decay(created: Any) -> float:
    try:
        created_at = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
        days = max(0.0, (datetime.now(timezone.utc) - created_at).total_seconds() / 86400)
        return math.exp(-days / 365.0)
    except (TypeError, ValueError):
        return 0.7


def _feedback_type(score: Any, winner: bool, disliked: list[str]) -> str:
    value = float(score) if score is not None else None
    if winner or (value is not None and value >= 8.0):
        return "accept"
    if disliked or (value is not None and value < 5.0):
        return "reject"
    return "partial_modify"


def _initial_weight(score: Any, winner: bool) -> float:
    if winner:
        return 1.0
    if score is None:
        return 0.55
    return round(0.45 + abs(float(score) - 5.0) / 10.0, 3)


def _shot_ratio(items: list[dict[str, Any]]) -> dict[str, float]:
    total = max(1, len(items))
    buckets = ("closeup", "medium_closeup", "half_body", "full_body", "unknown")
    return {bucket: round(sum(1 for item in items if item.get("shot_size", "unknown") == bucket) / total, 3) for bucket in buckets}


def _motion_energy(clip: dict[str, Any]) -> float:
    value = clip.get("motion_energy")
    if isinstance(value, (int, float)):
        return max(0.0, min(1.0, float(value)))
    return {"low": 0.2, "medium": 0.52, "high": 0.86}.get(str(value), 0.45)


def _decision_values(items: list[dict[str, Any]], key: str) -> list[str]:
    values = []
    for item in items:
        for value in (item.get("original_decision") or {}).get(key, []) or []:
            if value not in values:
                values.append(value)
    return values[:8]


def _error_categories(disliked: list[str], notes: str) -> list[str]:
    text = " ".join([*disliked, notes]).lower()
    mapping = {
        "beat_misalign": ("beat", "节拍", "卡点"),
        "face_crop_error": ("crop", "裁切", "裁脸"),
        "transition_repeat": ("transition", "转场", "闪白"),
        "color_distortion": ("color", "颜色", "过曝", "肤色"),
        "effect_unmatch_render": ("render", "渲染", "特效"),
        "template_mismatch": ("template", "模板", "风格"),
    }
    return [name for name, words in mapping.items() if any(word in text for word in words)]
