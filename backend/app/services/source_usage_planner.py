from __future__ import annotations

from pathlib import Path
from typing import Any

from app.services.motion_transition_catalog import build_camera_instruction, build_transition_instruction
from app.services.skill_registry import build_tracks


def apply_source_usage_policy(
    timeline: dict[str, Any],
    source_usage_requests: list[dict[str, Any]],
    source_names: list[str],
    source_dir: Path,
    reference_style: dict[str, Any] | None = None,
    beats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not source_usage_requests:
        return timeline
    updated = dict(timeline)
    items = [dict(item) for item in updated.get("timeline", []) or []]
    applied: list[dict[str, Any]] = []
    reference_style = reference_style or {}
    beats = beats or {}

    for request in source_usage_requests:
        source_name = _source_name_for_request(request, source_names)
        if not source_name:
            applied.append({**request, "status": "source_not_found"})
            continue
        mode = str(request.get("mode") or "")
        if mode in {"exclude", "reference_only"}:
            before = len(items)
            items = [item for item in items if item.get("source") != source_name]
            applied.append({**request, "source": source_name, "status": "applied", "removed_items": before - len(items)})
            continue
        if mode != "use_directly":
            applied.append({**request, "source": source_name, "status": "ignored_unknown_mode"})
            continue

        source_path = source_dir / source_name
        source_duration = _source_duration(source_path, items, source_name)
        direct_item = _direct_source_item(
            request=request,
            source_name=source_name,
            source_duration=source_duration,
            current_index=len(items),
            reference_style=reference_style,
        )
        items = [item for item in items if item.get("source") != source_name]
        items = _insert_direct_item(items, direct_item, str(request.get("placement") or "preserve_upload_order"), source_names)
        applied.append({**request, "source": source_name, "status": "applied", "direct_duration": _item_duration(direct_item)})

    items = _reflow_output_times(items)
    updated["timeline"] = items
    updated["source_usage_policy"] = {
        "schema": "ai-fancut.source-usage-policy.v1",
        "requests": source_usage_requests,
        "applied": applied,
    }
    visual_duration = round(sum(_item_duration(item) for item in items), 3)
    if visual_duration > 0:
        updated["target_duration"] = max(float(updated.get("target_duration") or 0), visual_duration)
        updated["duration_policy"] = _duration_policy_label(updated.get("duration_policy"), applied)
    updated["tracks"] = build_tracks(items, updated.get("applied_skills") or [], beats, float(updated.get("target_duration") or visual_duration or 0))
    return updated


def _source_name_for_request(request: dict[str, Any], source_names: list[str]) -> str | None:
    try:
        index = int(request.get("source_index") or 0) - 1
    except (TypeError, ValueError):
        return None
    if 0 <= index < len(source_names):
        return source_names[index]
    return None


def _source_duration(source_path: Path, items: list[dict[str, Any]], source_name: str) -> float:
    duration = _cv2_duration(source_path)
    if duration:
        return duration
    source_ends = [float(item.get("end") or 0) for item in items if item.get("source") == source_name]
    return max(source_ends, default=8.0)


def _cv2_duration(source_path: Path) -> float | None:
    if not source_path.exists():
        return None
    try:
        import cv2

        cap = cv2.VideoCapture(str(source_path))
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
        frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        cap.release()
        if fps > 0 and frames > 0:
            return round(frames / fps, 3)
    except Exception:
        return None
    return None


def _direct_source_item(
    request: dict[str, Any],
    source_name: str,
    source_duration: float,
    current_index: int,
    reference_style: dict[str, Any],
) -> dict[str, Any]:
    trim = request.get("trim") or {"mode": "full"}
    start, end = _trim_range(trim, source_duration)
    duration = max(0.05, end - start)
    effect = _direct_effect(request)
    transition = "hard_cut" if str(request.get("placement")) == "start" else "snap_zoom"
    template_profile = reference_style.get("template_profile")
    return {
        "source": source_name,
        "source_role": "user_direct_source",
        "source_usage": "direct",
        "start": round(start, 3),
        "end": round(end, 3),
        "speed": 1.0,
        "effect": effect,
        "transition": transition,
        "camera_instruction": build_camera_instruction(effect, duration, current_index, template_profile),
        "transition_instruction": build_transition_instruction(transition, current_index, template_profile) if transition != "hard_cut" else {},
        "slow_motion": {"enabled": False, "reason": "user_requested_direct_source"},
        "caption": "",
        "beat_align": False,
        "beat_hit": False,
        "music_section": "user_direct",
        "role": "user_direct_source",
        "shot_size": "user_original",
        "subject_position": "preserve_original",
        "subject_fit_mode": "cover",
        "user_locked": True,
        "edit_permissions": {
            "allow_trim": False,
            "allow_speed_change": bool(request.get("allow_speed_change")),
            "allow_transition": bool(request.get("allow_transition", True)),
            "allow_color_grade": bool(request.get("allow_color_grade", True)),
        },
    }


def _trim_range(trim: dict[str, Any], source_duration: float) -> tuple[float, float]:
    mode = str(trim.get("mode") or "full")
    if mode == "range":
        start = max(0.0, float(trim.get("start") or 0))
        end = min(source_duration, max(start + 0.05, float(trim.get("end") or source_duration)))
        return start, end
    if mode == "head":
        duration = max(0.05, min(source_duration, float(trim.get("duration") or source_duration)))
        return 0.0, duration
    return 0.0, max(0.05, source_duration)


def _direct_effect(request: dict[str, Any]) -> str:
    context = str(request.get("raw_context") or "")
    if "\u653e\u5927" in context or "\u63a8\u8fd1" in context or "\u62c9\u8fd1" in context:
        return "slow_zoom_in"
    return "slight_zoom"


def _insert_direct_item(
    items: list[dict[str, Any]],
    direct_item: dict[str, Any],
    placement: str,
    source_names: list[str],
) -> list[dict[str, Any]]:
    if placement == "start":
        return [direct_item, *items]
    if placement == "end":
        return [*items, direct_item]
    if placement == "middle":
        index = max(0, len(items) // 2)
        return [*items[:index], direct_item, *items[index:]]
    source_order = {source: index for index, source in enumerate(source_names)}
    direct_order = source_order.get(str(direct_item.get("source")), len(source_names))
    insert_at = len(items)
    for index, item in enumerate(items):
        if source_order.get(str(item.get("source")), len(source_names)) > direct_order:
            insert_at = index
            break
    return [*items[:insert_at], direct_item, *items[insert_at:]]


def _reflow_output_times(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    current = 0.0
    reflowed: list[dict[str, Any]] = []
    for item in items:
        copied = dict(item)
        duration = _item_duration(copied)
        copied["output_start"] = round(current, 3)
        copied["output_end"] = round(current + duration, 3)
        reflowed.append(copied)
        current += duration
    return reflowed


def _item_duration(item: dict[str, Any]) -> float:
    try:
        if item.get("output_start") is not None and item.get("output_end") is not None:
            duration = float(item["output_end"]) - float(item["output_start"])
            if duration > 0:
                return round(duration, 3)
        return round(max(0.05, float(item.get("end") or 0) - float(item.get("start") or 0)) / max(0.2, float(item.get("speed") or 1.0)), 3)
    except (TypeError, ValueError):
        return 0.05


def _duration_policy_label(existing: Any, applied: list[dict[str, Any]]) -> str:
    if any(item.get("status") == "applied" and item.get("mode") == "use_directly" for item in applied):
        return "user_source_direct_use_overrides_auto_duration"
    return str(existing or "auto")
