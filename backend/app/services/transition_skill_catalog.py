from __future__ import annotations

from typing import Any


TRANSITION_SKILL_CATALOG: dict[str, dict[str, Any]] = {
    "white_flash": {
        "skill_id": "white_flash",
        "name": "闪白转场",
        "english_name": "White Flash",
        "implementation_family": "ffmpeg_overlay_or_hyperframes_asset",
        "scene_fit": ["舞台重鼓点卡点", "动作定格切换", "高能段落切镜", "Pose收尾切换", "强节奏快剪"],
        "trigger_conditions": ["音频重拍/鼓点峰值", "舞蹈定点停顿", "动作收力瞬间", "画面节奏拐点"],
        "duration_range": [0.15, 0.25],
        "effect_params": {
            "transition_type": "global_white_exposure_overlay",
            "exposure_peak": 1.0,
            "curve": "fast_in_fast_out",
            "motion_blur": False,
            "scale": False,
            "position_shift": False,
            "beat_snap": "strict_downbeat_timestamp",
        },
        "forbidden": ["抒情慢歌", "弱鼓点段落", "慢动作镜头之间", "连续2次以上闪白"],
        "fallback": {"condition": "no_strong_downbeat", "skill": "soft_white_wash", "duration": 0.4},
        "harness_metrics": ["beat_alignment_exact", "clean_instant_cut", "no_residual_frame", "no_motion_trail", "high_energy_only"],
        "maps_to_existing_effects": ["flash_white", "strobe_white"],
    },
    "mask_reveal": {
        "skill_id": "mask_reveal",
        "name": "遮罩揭晓转场",
        "english_name": "Mask Reveal",
        "implementation_family": "hyperframes_dynamic_bridge",
        "scene_fit": ["爱豆登场亮相", "镜头切特写", "舞台C位入场", "颜值揭晓", "段落开篇"],
        "trigger_conditions": ["新段落开场", "人物首次入镜", "镜头由全景切近景", "情绪升调节点"],
        "duration_range": [0.6, 1.0],
        "effect_params": {
            "mask_type": ["linear_vertical_wipe", "linear_horizontal_wipe"],
            "mask_feather": [40, 60],
            "motion_logic": "dark_or_occluded_to_unlocked_portrait",
            "brightness_lift": "subtle",
            "violent_zoom": False,
        },
        "forbidden": ["高速快剪", "连续卡点镜头", "动作激烈段落", "高频切换段落"],
        "fallback": {"condition": "tempo_too_fast", "skill": "soft_dissolve", "duration": 0.4},
        "harness_metrics": ["smooth_mask_edge", "no_jagged_edge", "premium_reveal_mood", "not_triggered_in_high_density_drop"],
        "maps_to_existing_effects": ["black_fog_opening_reveal"],
    },
    "push_pull_bridge": {
        "skill_id": "push_pull_bridge",
        "name": "推拉衔接转场",
        "english_name": "Push Pull Bridge",
        "implementation_family": "camera_keyframe_or_hyperframes_dynamic_bridge",
        "scene_fit": ["同方向舞蹈走位", "连贯舞台运镜", "全景切近景", "镜头运动延续", "丝滑连贯混剪"],
        "trigger_conditions": ["前后镜头运动方向一致", "前推接后推", "前移接后移", "机位运动逻辑连续"],
        "duration_range": [0.3, 0.5],
        "effect_params": {
            "motion_inheritance": "previous_clip_motion_vector",
            "push_pull_speed": "uniform_matched",
            "motion_blur": "light",
            "bounce": False,
            "rebound": False,
            "stutter": False,
        },
        "forbidden": ["前后镜头运动方向冲突", "静止镜头之间", "特写怼脸静止镜头之间"],
        "fallback": {"condition": "motion_vector_mismatch", "skill": "basic_dissolve"},
        "harness_metrics": ["motion_vector_consistency", "speed_continuity", "no_jump_cut_feel", "no_forced_motion_on_static_shot"],
        "maps_to_existing_effects": ["zoom_burst", "snap_zoom", "zoom_punch", "slow_zoom_in", "breathing_zoom"],
    },
    "whip_blur": {
        "skill_id": "whip_blur",
        "name": "模糊甩镜转场",
        "english_name": "Whip Blur",
        "implementation_family": "camera_keyframe_or_hyperframes_dynamic_bridge",
        "scene_fit": ["舞台炸场快剪", "大幅度走位切换", "舞蹈动作跳转", "高燃连续切镜"],
        "trigger_conditions": ["快速动作切换", "大幅度肢体运动", "连续鼓点段落", "画面需要强动感衔接"],
        "duration_range": [0.2, 0.4],
        "effect_params": {
            "motion_type": "single_direction_fast_whip",
            "mid_frame_motion_blur": "high",
            "in_out_speed": "fast_in_fast_out_matched",
            "color_shift": False,
            "glitch_tear": False,
        },
        "forbidden": ["慢动作镜头", "抒情镜头", "温柔镜头", "静态颜值特写", "结尾收束段落"],
        "fallback": {"condition": "low_energy_section", "skill": "normal_slide_transition"},
        "harness_metrics": ["high_energy_match", "clean_motion_blur", "no_ghosting", "direction_logic_correct"],
        "maps_to_existing_effects": ["whip_pan", "whip_flash", "spin_blur", "rotate_flash", "whip_push"],
    },
    "monochrome_to_color_reveal": {
        "skill_id": "monochrome_to_color_reveal",
        "name": "黑白转彩色揭晓转场",
        "english_name": "Monochrome To Color Reveal",
        "implementation_family": "hyperframes_dynamic_bridge_or_render_keyframes",
        "scene_fit": ["高光登场", "Pose定格爆燃", "舞台名场面反转", "高潮前置铺垫", "颜值暴击镜头"],
        "trigger_conditions": ["段落高潮起点", "情绪抬升瞬间", "重点爱豆单人镜头切入"],
        "duration_range": [0.8, 1.2],
        "effect_params": {
            "start_saturation": 0,
            "end_saturation": 1.0,
            "saturation_curve": "linear",
            "brightness_lift": "subtle",
            "bloom": "low_strength_fade_in",
            "scale": False,
            "position_shift": False,
        },
        "forbidden": ["连续快剪", "密集卡点镜头", "多人杂乱群舞镜头", "全程高饱和频闪镜头"],
        "fallback": {"condition": "tempo_too_fast", "skill": "brightness_fade_in"},
        "harness_metrics": ["mood_reversal_strength", "smooth_saturation_ramp", "no_color_jump", "single_subject_priority"],
        "maps_to_existing_effects": ["monochrome_to_color_beauty_reveal", "desaturate_to_color", "clarity_rise"],
    },
}


def list_transition_skills() -> list[dict[str, Any]]:
    return list(TRANSITION_SKILL_CATALOG.values())


def get_transition_skill(skill_id: str) -> dict[str, Any]:
    try:
        return TRANSITION_SKILL_CATALOG[skill_id]
    except KeyError as exc:
        raise FileNotFoundError(f"Unknown transition skill: {skill_id}") from exc
