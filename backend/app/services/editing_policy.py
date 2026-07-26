from __future__ import annotations

from typing import Any


LOW_FLASH_TRANSITIONS = {
    "flash_white",
    "strobe_white",
    "spin_blur",
    "rotate_flash",
    "whip_flash",
    "zoom_burst",
    "zoom_spin_flash",
    "shake_zoom",
}


def build_editing_policy(
    intent: dict[str, Any],
    diagnosis: dict[str, Any],
    template_profile: dict[str, Any] | None,
) -> dict[str, Any]:
    template_profile = template_profile or {}
    transition_intensity = intent.get("transition_intensity") or "medium"
    duration_policy = intent.get("duration_policy") or "match_bgm"
    face_priority = intent.get("face_priority") or "medium"

    policy: dict[str, Any] = {
        "schema": "ai-fancut.editing-policy.v1",
        "duration_policy": duration_policy,
        "shot_selection_weights": {
            "face_score": 1.0,
            "motion_score": 1.0,
            "sharpness_score": 1.0,
            "codex_semantic_score": 1.0,
        },
        "transition_policy": {
            "intensity": transition_intensity,
            "forbidden": [],
            "allowed": [],
        },
        "timeline_policy": {
            "allow_repeat_clips": True,
            "repeat_strategy": "alternate_with_motion_variation",
            "max_same_clip_repeat_gap": 2,
            "requested_duration_sec": intent.get("requested_duration_sec"),
            "music_cut_policy": intent.get("music_cut_policy", "auto"),
            "bridge_timing": intent.get("bridge_timing", "auto"),
            "reveal_speed_multiplier": 1.0,
            "reveal_zoom_mode": "template_default",
        },
        "color_policy": intent.get("color_policy", "auto"),
        "fallbacks": [],
        "warnings": [],
        "harness_targets": {},
    }

    if face_priority == "high":
        policy["shot_selection_weights"]["face_score"] = 1.45
        policy["shot_selection_weights"]["codex_semantic_score"] = 1.15
        policy["harness_targets"]["closeup_ratio"] = 0.65

    if intent.get("beat_density") == "high":
        policy["shot_selection_weights"]["motion_score"] = 1.2
        policy["harness_targets"]["beat_hit_visual_change"] = 0.75

    reveal_motion = intent.get("reveal_motion") or {}
    if reveal_motion.get("speed_ramp"):
        policy["timeline_policy"]["reveal_speed_multiplier"] = 1.18
        policy["fallbacks"].append("increase_second_video_speed_variation")
    if reveal_motion.get("zoom"):
        policy["timeline_policy"]["reveal_zoom_mode"] = "strong_push_in"
        policy["fallbacks"].append("increase_second_video_zoom")

    if transition_intensity == "low":
        policy["transition_policy"]["forbidden"] = sorted(LOW_FLASH_TRANSITIONS)
        policy["transition_policy"]["allowed"] = ["hard_cut", "snap_zoom", "glow_flash"]
    elif transition_intensity == "high":
        policy["transition_policy"]["allowed"] = [
            "hard_cut",
            "snap_zoom",
            "zoom_burst",
            "shake_zoom",
            "glow_flash",
        ]

    risks = set(diagnosis.get("risks") or [])
    if "closeup_insufficient" in risks:
        policy["fallbacks"].append("allow_medium_closeup_and_reduce_density")
        policy["warnings"].append("closeup candidates are limited; planner will prefer medium closeups and lower cut pressure.")
        policy["shot_selection_weights"]["sharpness_score"] = 1.2
    if "weak_bgm_beats" in risks:
        policy["fallbacks"].append("reduce_pulse_zoom_for_weak_bgm")
        if transition_intensity != "high":
            existing = set(policy["transition_policy"]["forbidden"])
            policy["transition_policy"]["forbidden"] = sorted(existing | {"shake_zoom", "zoom_burst"})
    if "candidate_clip_insufficient" in risks:
        policy["fallbacks"].append("repeat_best_clips_to_match_duration")
        policy["timeline_policy"]["allow_repeat_clips"] = True

    if template_profile.get("template_id") == "god_face_beat" and face_priority == "medium":
        policy["shot_selection_weights"]["face_score"] = max(policy["shot_selection_weights"]["face_score"], 1.2)

    return policy
