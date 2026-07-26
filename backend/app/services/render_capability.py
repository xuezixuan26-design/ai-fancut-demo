from copy import deepcopy
from typing import Any


CAPABILITY_VERSION = "ai-fancut.render-capability.v1"

FFMPEG_EFFECTS = {
    "beauty_freeze",
    "beat_shake",
    "breathing_zoom",
    "clarity_rise",
    "contrast_zoom_spin_bridge",
    "cool_white_face_glow",
    "desaturate_to_color",
    "drift_zoom",
    "hair_rim_light",
    "micro_align",
    "micro_push",
    "mono_mystery",
    "pan_left",
    "pan_right",
    "slight_zoom",
    "slow_motion_glow",
    "slow_zoom_in",
    "slowmo_beat_freeze",
    "snap_zoom",
    "soft_blur_reveal",
    "soft_glow",
    "tilt_down",
    "tilt_up",
    "whip_push",
    "zoom_punch",
}

FFMPEG_TRANSITIONS = {
    "bloom_blur",
    "crossfade",
    "flash_black",
    "flash_white",
    "glow_flash",
    "hard_cut",
    "luma_fade",
    "rotate_flash",
    "shake_zoom",
    "soft_wash",
    "spin_blur",
    "strobe_white",
    "whip_flash",
    "whip_pan",
    "zoom_burst",
    "zoom_spin_flash",
}


def render_capability_catalog() -> dict[str, Any]:
    return {
        "schema": CAPABILITY_VERSION,
        "engines": {
            "ffmpeg": {
                "local_render_supported": True,
                "effects": sorted(FFMPEG_EFFECTS),
                "transitions": sorted(FFMPEG_TRANSITIONS),
                "transition_implementation": "synthetic bridge segment inserted between clips",
                "semantic_limitations": {
                    "crossfade": "implemented as a short fade-colored bridge, not a two-input xfade",
                    "zoom_spin_flash": "implemented as a generated flash/spin bridge, not optical flow",
                },
                "fallback_effect": "slight_zoom",
                "fallback_transition": "hard_cut",
                "parameter_policy": "renderer-owned; unknown timeline parameters are ignored",
                "risk_rules": [
                    {
                        "id": "bright_source_flash",
                        "condition": "brightness >= 0.85 and transition in flash family",
                        "action": "downgrade to soft_wash except the contrast template main bridge",
                    }
                ],
            },
            "hyperframes": {
                "local_render_supported": False,
                "export_supported": True,
                "timeline_contract": "registered paused GSAP timeline",
                "template_specific": ["contrast_special"],
            },
            "export_capcut": {
                "local_render_supported": False,
                "export_supported": True,
                "unsupported_effect_policy": "retain as export metadata when mapping exists",
            },
        },
    }


def validate_render_plan(timeline: dict[str, Any], engine: str = "ffmpeg") -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate and conservatively normalize a timeline before queue submission."""
    normalized = deepcopy(timeline)
    items = normalized.get("timeline") or []
    issues: list[dict[str, Any]] = []
    downgrades: list[dict[str, Any]] = []

    if engine != "ffmpeg":
        report = {
            "schema": "ai-fancut.render-preflight.v1",
            "capability_version": CAPABILITY_VERSION,
            "engine": engine,
            "status": "export_only" if engine in {"hyperframes", "export_capcut"} else "blocked",
            "issues": [] if engine in {"hyperframes", "export_capcut"} else [{"code": "UNKNOWN_RENDER_ENGINE"}],
            "downgrades": [],
        }
        normalized["render_preflight"] = report
        return normalized, report

    template_id = str((normalized.get("template_profile") or {}).get("template_id") or "")
    for index, item in enumerate(items):
        effect = str(item.get("effect") or "slight_zoom")
        transition = str(item.get("transition") or "hard_cut")
        if effect not in FFMPEG_EFFECTS:
            item["effect"] = "slight_zoom"
            downgrades.append(
                {"index": index, "field": "effect", "from": effect, "to": "slight_zoom", "reason": "unsupported_by_ffmpeg"}
            )
        if transition not in FFMPEG_TRANSITIONS:
            item["transition"] = "hard_cut"
            item["transition_instruction"] = {}
            downgrades.append(
                {"index": index, "field": "transition", "from": transition, "to": "hard_cut", "reason": "unsupported_by_ffmpeg"}
            )
            transition = "hard_cut"

        brightness = _number(item.get("brightness"), _number((item.get("contrast_edit") or {}).get("brightness"), 0.0))
        if (
            brightness >= 0.85
            and transition in {"flash_white", "glow_flash", "strobe_white"}
            and not (template_id == "contrast_special" and transition == "zoom_spin_flash")
        ):
            item["transition"] = "soft_wash"
            downgrades.append(
                {"index": index, "field": "transition", "from": transition, "to": "soft_wash", "reason": "bright_source_flash_risk"}
            )

        unknown_params = _unknown_transition_params(item.get("transition_instruction") or {})
        if unknown_params:
            issues.append(
                {"index": index, "code": "IGNORED_TRANSITION_PARAMS", "params": unknown_params, "severity": "info"}
            )

    width, height = _resolution(normalized.get("aspect_ratio"))
    duration = _number(normalized.get("target_duration"), 0.0)
    estimated_cost = round(max(0.1, duration) * (width * height / (1080 * 1920)) * 0.22, 2)
    report = {
        "schema": "ai-fancut.render-preflight.v1",
        "capability_version": CAPABILITY_VERSION,
        "engine": "ffmpeg",
        "status": "degraded" if downgrades else "pass",
        "checked_item_count": len(items),
        "issues": issues,
        "downgrades": downgrades,
        "estimated_relative_cost": estimated_cost,
        "resolution": {"width": width, "height": height},
    }
    normalized["render_preflight"] = report
    return normalized, report


def _unknown_transition_params(instruction: dict[str, Any]) -> list[str]:
    allowed = {"type", "name", "duration", "strength", "direction", "implementation", "params"}
    return sorted(str(key) for key in instruction if key not in allowed)


def _resolution(aspect_ratio: Any) -> tuple[int, int]:
    return (1920, 1080) if str(aspect_ratio) == "16:9" else (1080, 1920)


def _number(value: Any, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback
