from __future__ import annotations

from typing import Any


def diagnose_materials(candidate_clips: list[dict[str, Any]], beats: dict[str, Any] | None) -> dict[str, Any]:
    beats = beats or {}
    total = max(1, len(candidate_clips))
    closeups = [clip for clip in candidate_clips if clip.get("shot_size") in {"closeup", "medium_closeup"}]
    high_motion = [clip for clip in candidate_clips if clip.get("motion_energy") == "high" or clip.get("recommended_usage") == "beat_cut"]
    sharp = [clip for clip in candidate_clips if _number(clip.get("sharpness_score")) >= 0.55 or _number(clip.get("sharpness_score")) >= 5.5]
    complete = [clip for clip in candidate_clips if clip.get("human_frame_complete", True)]
    sources = {str(clip.get("source") or "") for clip in candidate_clips if clip.get("source")}
    families = {_source_family(source) for source in sources}
    strong_beats = [beat for beat in beats.get("strong_beats", []) if _is_number(beat)]

    closeup_ratio = round(len(closeups) / total, 3)
    high_motion_ratio = round(len(high_motion) / total, 3)
    sharp_ratio = round(len(sharp) / total, 3)
    complete_ratio = round(len(complete) / total, 3)

    risks: list[str] = []
    if len(candidate_clips) < 6:
        risks.append("candidate_clip_insufficient")
    if closeup_ratio < 0.35:
        risks.append("closeup_insufficient")
    if sharp_ratio < 0.5:
        risks.append("sharpness_risk")
    if len(strong_beats) < 3:
        risks.append("weak_bgm_beats")

    return {
        "schema": "ai-fancut.material-diagnosis.v1",
        "clip_count": len(candidate_clips),
        "source_count": len(sources),
        "source_family_count": len(families),
        "closeup_ratio": closeup_ratio,
        "high_motion_ratio": high_motion_ratio,
        "sharp_ratio": sharp_ratio,
        "human_complete_ratio": complete_ratio,
        "strong_beat_count": len(strong_beats),
        "audio_duration_sec": beats.get("audio_duration_sec"),
        "material_risk": "high" if len(risks) >= 3 else "medium" if risks else "low",
        "risks": risks,
    }


def _number(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _is_number(value: Any) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def _source_family(source: str) -> str:
    if "_" in source:
        return source.split("_", 1)[1]
    return source
