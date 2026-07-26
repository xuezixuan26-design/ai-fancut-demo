from __future__ import annotations

from collections import defaultdict
from hashlib import sha1
from math import sqrt
from typing import Any


PEAK_TYPES = {"pose_freeze", "swing", "turn", "raise_hand"}


def has_structured_frame_annotations(clips: list[dict[str, Any]]) -> bool:
    return any(_frame_annotations(clip) for clip in clips)


def build_outfit_switch_groups_from_annotations(clips: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = _motion_peak_candidates(clips)
    if len(candidates) < 2:
        return []

    by_action: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for candidate in candidates:
        action_name = str(candidate.get("peak_type") or "pose_freeze")
        by_action[action_name][_source_family(str(candidate.get("source")))].append(candidate)

    groups: list[dict[str, Any]] = []
    for action_name, family_map in by_action.items():
        if len(family_map) < 2:
            continue
        selected: list[dict[str, Any]] = []
        used_outfits: set[str] = set()
        for family, family_candidates in sorted(family_map.items()):
            ranked = sorted(family_candidates, key=lambda item: item.get("filter_score", 0), reverse=True)
            chosen = None
            for item in ranked:
                outfit = str(((item.get("frame_annotation") or {}).get("outfit_feature") or {}).get("outfit_signature") or "")
                if not outfit or outfit not in used_outfits:
                    chosen = item
                    if outfit:
                        used_outfits.add(outfit)
                    break
            selected.append(chosen or ranked[0])

        selected = sorted(selected, key=lambda item: item.get("filter_score", 0), reverse=True)[:4]
        pose_scores = []
        outfit_scores = []
        switch_scores = []
        for index, item in enumerate(selected):
            previous = selected[index - 1] if index > 0 else None
            if previous:
                pose = pose_similarity(previous, item)
                outfit = outfit_diff_score(previous, item)
            else:
                pose = 0.75
                outfit = 0.35
            pose_scores.append(pose)
            outfit_scores.append(outfit)
            switch_scores.append(outfit_switch_score(previous or item, item, pose, outfit))

        avg_pose = _avg(pose_scores) or 0.0
        avg_outfit = _avg(outfit_scores) or 0.0
        avg_score = _avg(switch_scores) or 0.0
        if avg_pose < 0.6 or avg_score < 50:
            continue
        groups.append(
            {
                "action_name": action_name,
                "clips": [candidate_to_clip(item) for item in selected],
                "source_family_count": len(family_map),
                "alignment_proxy": {"annotation_driven": True, "peak_type": action_name},
                "posture_similarity_proxy": round(avg_pose, 3),
                "outfit_diff_proxy": round(avg_outfit, 3),
                "switch_candidate_score": round(avg_score, 2),
                "annotation_driven": True,
                "score": round(avg_score * len(selected), 2),
            }
        )

    return sorted(groups, key=lambda group: group.get("score", 0), reverse=True)


def enrich_clip_from_frame_annotation(clip: dict[str, Any], frame_annotation: dict[str, Any]) -> dict[str, Any]:
    human = frame_annotation.get("human_skeleton") or {}
    outfit = frame_annotation.get("outfit_feature") or {}
    motion = frame_annotation.get("motion_peak") or {}
    timestamp = float(frame_annotation.get("timestamp") or clip.get("start") or 0)
    start = max(0.0, timestamp - 0.18)
    end = max(start + 0.35, timestamp + 0.22)
    enriched = dict(clip)
    enriched.update(
        {
            "start": start,
            "end": end,
            "clip_id": frame_annotation.get("clip_id") or clip.get("clip_id") or _clip_id(clip),
            "frame_index": frame_annotation.get("frame_index"),
            "shot_size": _shot_size_from_roi(float(human.get("human_roi_ratio") or 0)),
            "human_frame_complete": bool(human.get("valid", False)) and float(human.get("keypoint_score_avg") or 0) >= 0.6,
            "outfit_signature": outfit.get("outfit_signature") or clip.get("outfit_signature"),
            "outfit_color": outfit.get("main_color_hsv") or clip.get("outfit_color"),
            "action_tags": [motion.get("peak_type") or "motion_peak"],
            "motion_amplitude_score": float(motion.get("motion_amplitude") or 0),
            "filter_score": float(frame_annotation.get("filter_score") or 0),
            "frame_annotation": frame_annotation,
            "structured_annotation_schema": "codex.full_frame_struct_annotation.v1",
        }
    )
    return enriched


def candidate_to_clip(candidate: dict[str, Any]) -> dict[str, Any]:
    clip = enrich_clip_from_frame_annotation(candidate.get("clip") or {}, candidate.get("frame_annotation") or {})
    clip["pose_similarity"] = candidate.get("pose_similarity")
    clip["outfit_diff_score"] = candidate.get("outfit_diff_score")
    clip["subject_integral_score"] = subject_integral_score(candidate)
    clip["composition_consist_score"] = composition_consistency_score(candidate)
    return clip


def pose_similarity(left: dict[str, Any], right: dict[str, Any]) -> float:
    return max(0.0, min(1.0, _cosine(_skeleton_vector(left), _skeleton_vector(right))))


def outfit_diff_score(left: dict[str, Any], right: dict[str, Any]) -> float:
    left_feature = _outfit_feature(left)
    right_feature = _outfit_feature(right)
    left_sig = str(left_feature.get("outfit_signature") or "")
    right_sig = str(right_feature.get("outfit_signature") or "")
    if left_sig and right_sig and left_sig != right_sig:
        signature_score = 0.45
    elif left_sig and right_sig:
        signature_score = 0.05
    else:
        signature_score = 0.2
    hsv_score = _hsv_distance(left_feature.get("main_color_hsv"), right_feature.get("main_color_hsv"))
    vector_score = _vector_distance(left_feature.get("color_embedding"), right_feature.get("color_embedding"))
    return max(0.0, min(1.0, signature_score + hsv_score * 0.35 + vector_score * 0.2))


def subject_integral_score(candidate: dict[str, Any]) -> float:
    human = ((candidate.get("frame_annotation") or {}).get("human_skeleton") or {})
    roi = float(human.get("human_roi_ratio") or 0)
    occlusion = float(human.get("occlusion_ratio") or 0)
    keypoint = float(human.get("keypoint_score_avg") or 0)
    roi_score = _range_score(roi, 0.25, 0.55)
    occlusion_score = 1.0 - _range_score(occlusion, 0.15, 0.45)
    return max(0.0, min(1.0, roi_score * 0.35 + occlusion_score * 0.3 + keypoint * 0.35))


def composition_consistency_score(candidate: dict[str, Any]) -> float:
    human = ((candidate.get("frame_annotation") or {}).get("human_skeleton") or {})
    roi = float(human.get("human_roi_ratio") or 0)
    if 0.28 <= roi <= 0.62:
        return 0.9
    if 0.20 <= roi <= 0.72:
        return 0.7
    return 0.45


def outfit_switch_score(left: dict[str, Any], right: dict[str, Any], pose: float | None = None, outfit: float | None = None) -> float:
    pose_value = pose if pose is not None else pose_similarity(left, right)
    outfit_value = outfit if outfit is not None else outfit_diff_score(left, right)
    subject_value = subject_integral_score(right)
    composition_value = composition_consistency_score(right)
    return round(pose_value * 40 + outfit_value * 25 + subject_value * 20 + composition_value * 15, 2)


def annotation_quality_report(clips: list[dict[str, Any]]) -> dict[str, Any]:
    frames = [annotation for clip in clips for annotation in _frame_annotations(clip)]
    if not frames:
        return {"schema": "codex.frame_annotation_quality.v1", "frame_count": 0, "status": "missing"}
    skeleton_valid = [1 for frame in frames if ((frame.get("human_skeleton") or {}).get("valid"))]
    motion_peaks = [1 for frame in frames if ((frame.get("motion_peak") or {}).get("is_motion_peak"))]
    outfit_signatures = [((frame.get("outfit_feature") or {}).get("outfit_signature")) for frame in frames]
    poor_frames = [
        frame
        for frame in frames
        if float(((frame.get("human_skeleton") or {}).get("keypoint_score_avg") or 0)) < 0.6
        or float(((frame.get("human_skeleton") or {}).get("occlusion_ratio") or 0)) > 0.45
    ]
    return {
        "schema": "codex.frame_annotation_quality.v1",
        "frame_count": len(frames),
        "skeleton_recall_proxy": round(len(skeleton_valid) / len(frames), 3),
        "motion_peak_ratio": round(len(motion_peaks) / len(frames), 3),
        "outfit_signature_count": len({value for value in outfit_signatures if value}),
        "bad_frame_detection_proxy": round(len(poor_frames) / len(frames), 3),
        "status": "ready",
    }


def _motion_peak_candidates(clips: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for clip in clips:
        for annotation in _frame_annotations(clip):
            human = annotation.get("human_skeleton") or {}
            motion = annotation.get("motion_peak") or {}
            if not human.get("valid"):
                continue
            if float(human.get("keypoint_score_avg") or 0) < 0.6:
                continue
            if float(human.get("occlusion_ratio") or 0) > 0.45:
                continue
            if not motion.get("is_motion_peak"):
                continue
            peak_type = str(motion.get("peak_type") or "pose_freeze")
            if peak_type not in PEAK_TYPES:
                peak_type = "pose_freeze"
            item = {
                "clip": clip,
                "source": clip.get("source"),
                "source_family": _source_family(str(clip.get("source"))),
                "frame_annotation": annotation,
                "peak_type": peak_type,
                "filter_score": float(annotation.get("filter_score") or 0) + float(motion.get("motion_amplitude") or 0) * 0.2,
            }
            candidates.append(item)
    return candidates


def _frame_annotations(clip: dict[str, Any]) -> list[dict[str, Any]]:
    values = (
        clip.get("frame_annotation_list")
        or clip.get("frame_annotations")
        or clip.get("structured_frame_annotations")
        or []
    )
    return [value for value in values if isinstance(value, dict)]


def _skeleton_vector(candidate: dict[str, Any]) -> list[float]:
    human = ((candidate.get("frame_annotation") or {}).get("human_skeleton") or {})
    vector = human.get("skeleton_vector")
    if isinstance(vector, list):
        return [float(value) for value in vector if isinstance(value, int | float)]
    keypoints = human.get("keypoints_2d") or []
    values: list[float] = []
    xs = [float(point[0]) for point in keypoints if isinstance(point, list) and len(point) >= 3 and float(point[2]) > 0]
    ys = [float(point[1]) for point in keypoints if isinstance(point, list) and len(point) >= 3 and float(point[2]) > 0]
    if not xs or not ys:
        return []
    center_x = sum(xs) / len(xs)
    center_y = sum(ys) / len(ys)
    scale = max(1.0, max(max(xs) - min(xs), max(ys) - min(ys)))
    for point in keypoints:
        if not isinstance(point, list) or len(point) < 3:
            continue
        score = float(point[2])
        values.extend([(float(point[0]) - center_x) / scale, (float(point[1]) - center_y) / scale, score])
    return values


def _outfit_feature(candidate: dict[str, Any]) -> dict[str, Any]:
    return ((candidate.get("frame_annotation") or {}).get("outfit_feature") or {})


def _cosine(left: list[float], right: list[float]) -> float:
    size = min(len(left), len(right))
    if size == 0:
        return 0.0
    dot = sum(left[index] * right[index] for index in range(size))
    left_norm = sqrt(sum(left[index] * left[index] for index in range(size)))
    right_norm = sqrt(sum(right[index] * right[index] for index in range(size)))
    if left_norm <= 0 or right_norm <= 0:
        return 0.0
    return dot / (left_norm * right_norm)


def _hsv_distance(left: Any, right: Any) -> float:
    if not isinstance(left, list) or not isinstance(right, list) or len(left) < 3 or len(right) < 3:
        return 0.0
    hue_delta = abs(float(left[0]) - float(right[0]))
    hue_delta = min(hue_delta, 360 - hue_delta) / 180
    sat_delta = abs(float(left[1]) - float(right[1]))
    val_delta = abs(float(left[2]) - float(right[2]))
    return max(0.0, min(1.0, hue_delta * 0.5 + sat_delta * 0.3 + val_delta * 0.2))


def _vector_distance(left: Any, right: Any) -> float:
    if not isinstance(left, list) or not isinstance(right, list):
        return 0.0
    size = min(len(left), len(right))
    if size == 0:
        return 0.0
    distance = sqrt(sum((float(left[index]) - float(right[index])) ** 2 for index in range(size)))
    return max(0.0, min(1.0, distance / sqrt(size)))


def _range_score(value: float, low: float, high: float) -> float:
    if value <= low:
        return 0.0
    if value >= high:
        return 1.0
    return (value - low) / (high - low)


def _avg(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _source_family(source: str) -> str:
    return source.rsplit("#", 1)[0].rsplit("::", 1)[0].strip() or source


def _clip_id(clip: dict[str, Any]) -> str:
    raw = f"{clip.get('source')}:{clip.get('start')}:{clip.get('end')}"
    return sha1(raw.encode("utf-8")).hexdigest()[:12]


def _shot_size_from_roi(roi: float) -> str:
    if roi >= 0.48:
        return "medium_closeup"
    if roi >= 0.25:
        return "half_body"
    return "full_body" if roi >= 0.18 else "wide"
