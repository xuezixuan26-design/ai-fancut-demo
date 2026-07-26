from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.services.human_frame_completeness import GLOBAL_COMPLETENESS_CONSTRAINT, STYLE_COMPLETENESS_PROFILES


PHASE_ONE_TEMPLATE_IDS = ("contrast_special", "god_face_beat", "high_energy_outfit_change")


TEMPLATE_PROFILES: dict[str, dict[str, Any]] = {
    "god_face_beat": {
        "template_id": "god_face_beat",
        "template_name": "神颜卡点",
        "positioning": "高冲击表情帧快切合集，主打涩感、爽感、视觉冲击力，全程短镜头高密度卡点。",
        "camera": {
            "mode": "快速推拉+微环绕",
            "shot_duration_range": [0.3, 0.8],
            "strength": 8,
            "motion_blur": True,
            "subject_lock": "face_mask",
            "keyframes": [{"t": 0.0, "scale": 1.0}, {"t": 0.5, "scale": 1.2}, {"t": 1.0, "scale": 1.08}],
        },
        "transition": {
            "type": "运镜转场-急速推拉闪切",
            "duration_range": [0.16, 0.24],
            "strength": 9,
            "light_overlay": True,
            "preferred": ["flash_white", "whip_flash", "zoom_burst", "shake_zoom"],
            "avoid": ["crossfade", "soft_wash", "luma_fade", "glitch", "glow_flash"],
        },
        "render": {
            "filter": "god_face_beat_universal_stage_color_grading",
            "strength": 80,
            "brightness": [5, 10],
            "contrast": [10, 15],
            "exposure": [1, 10],
            "saturation": [40, 70],
            "clarity": 10,
            "light_feel": 20,
            "allow_black_white_flash": True,
            "allow_monochrome_switch": True,
            "grading_mode": "universal_stage_adaptive",
            "forbidden_effects": ["soft_diffusion", "low_saturation_cinema", "heavy_vignette"],
        },
        "hard_numeric_constraints": {
            "shot_duration_range": [0.3, 0.8],
            "motion_strength": 8,
            "allowed_transitions": ["flash_white", "whip_flash", "zoom_burst", "shake_zoom"],
            "forbidden_transitions": ["crossfade", "soft_wash", "luma_fade", "glitch", "glow_flash"],
            "max_static_shot_duration": 0,
            "high_impact_shot_ratio": 0.75,
        },
        "asset_weight_rules": [
            {"level": "S", "weight": 10, "required_ratio_min": 0.75, "features": ["facial_expression_hit", "direct_gaze", "hair_whip_turn", "pose_hit", "high_motion_beat"]},
            {"level": "A", "weight": 3, "required_ratio_max": 0.25, "features": ["closeup", "medium_closeup", "shot_distance_variation"]},
            {"level": "forbidden", "weight": 0, "required_ratio": 0, "features": ["static_soft_shot", "wide_empty", "gentle_plain_smile", "human_frame_incomplete"]},
        ],
        "shot_ratio_config": {"face_center_closeup": 0.7, "half_body_or_near": 0.3},
        "validation_gates": {
            "pre": [{"condition": "high_impact_shot_ratio < 0.75", "action": "block", "message": "素材高光帧不足"}],
            "mid": [{"condition": "shot_duration > 0.8", "action": "split"}, {"condition": "static_shot", "action": "reject"}],
            "post": [{"condition": "soft_transition_or_low_saturation", "action": "rerender"}],
        },
        "constraints": ["human_frame_completeness", "face_complete_score_gte_0_9", "no_static_shot", "closeup_ratio_gte_0_7", "beat_peak_zoom_rebound"],
        "material_fit": ["怼脸直拍", "表情高光", "五官局部镜头", "舞蹈发力定点"],
        "knowledge_version": "god-face-beat.product-skill.v2",
        "product_skill_contract": {
            "version": "god-face-beat.product-skill.v2",
            "source": "user_provided_official_product_skill_standard",
            "positioning": "official_slot_scoring_motion_grading_transition_fallback_harness_contract",
            "design_basis": [
                "benchmark_analysis_from_50_plus_high_engagement_idol_beat_edits",
                "film_emotion_curve_beat_cut_visual_center_theory",
                "demo_issue_review_for_peak_disorder_flat_rhythm_weak_opening_weak_ending",
                "music_section_slot_plus_weighted_scoring_industry_pattern",
            ],
            "validity_loop": [
                "harness_machine_check_all_slot_rules",
                "ab_test_against_previous_rules",
                "experience_memory_optimization_from_manual_timeline_edits",
                "fully_configurable_weights_constraints_ratios",
                "gray_release_from_diagnosis_to_sorting_to_hard_constraints",
            ],
            "global_admission": {
                "allowed_material": [
                    "single_person_or_limited_group_stage_fancam",
                    "face_closeup_priority",
                    "expression_peak_or_head_hand_micro_action_peak",
                    "stage_light_with_clear_contrast_layers",
                    "fast_dense_bgm_with_strong_downbeats",
                ],
                "blocked_material": [
                    "wide_or_full_shot_dominance_without_effective_face_closeup",
                    "face_occlusion_crop_or_severe_motion_blur",
                    "flat_static_clip_without_emotion_or_action_peak",
                    "mistake_frame",
                    "severe_overexposure_dark_crush_or_skin_color_shift",
                ],
            },
            "slot_execution_contract": {
                "opening": {
                    "range": [0.0, 0.22],
                    "goal": "cold_opening_and_persona_setup_without_early_peak_release",
                    "shot_count": [1, 2],
                    "first_shot_required": {"shot_type": "close_up"},
                    "preferred_tags": ["cold_face", "neutral_stare", "look_back"],
                    "forbidden_tags": ["burst_expression", "dance_apex"],
                    "forbidden_shots": ["wide_shot", "full_body"],
                    "duration_distribution": [{"range": [0.3, 0.5], "weight": 0.75}, {"range": [0.5, 0.8], "weight": 0.25}],
                    "camera": {"strength": 4, "mode": "smooth_slow_push", "forbid_pulse_zoom": True},
                },
                "build_up": {
                    "range": [0.22, 0.4],
                    "goal": "controlled_rise_and_visual_reserve_before_drop",
                    "pre_drop_last_two_shots": {
                        "required_behavior": "buildup_only",
                        "preferred_tags": ["head_turn", "raise_hand", "raised_eyebrow"],
                        "forbidden_tags": ["burst_expression", "dance_apex"],
                    },
                    "shot_progression": ["medium_close", "close_up"],
                    "duration_distribution": [{"range": [0.5, 0.8], "weight": 0.7}, {"range": [0.3, 0.5], "weight": 0.3}],
                    "camera": {"strength": 3, "mode": "lowest_intensity_smooth_buildup", "forbid_aggressive_motion": True},
                },
                "drop_climax": {
                    "range": [0.4, 0.86],
                    "goal": "strong_downbeats_align_with_expression_action_peaks",
                    "closeup_ratio_min": 0.7,
                    "strong_beat_priority": ["burst_expression", "dance_apex", "raised_eyebrow"],
                    "allowed_shots": ["close_up", "medium_close"],
                    "forbidden_shots": ["wide_shot", "full_body"],
                    "forbidden_tags": ["static_flat_expression"],
                    "duration_distribution": [{"range": [0.3, 0.6], "weight": 0.8}, {"range": [0.6, 0.8], "weight": 0.2}],
                    "hard_rules": ["no_long_climax_shot", "no_wide_or_flat_static_filler"],
                    "camera": {"strength": 7, "mode": "downbeat_pulse_zoom", "pulse_zoom": [1.0, 1.15], "rebound_duration": 0.12},
                },
                "outro": {
                    "range": [0.86, 1.0],
                    "goal": "clean_memory_point_hold",
                    "last_shot_min_duration": 1.0,
                    "preferred_shots": ["complete_face_closeup", "static_pose"],
                    "preferred_tags": ["cold_face", "neutral_stare"],
                    "forbidden_tags": ["mistake_frame", "dynamic_violent_action"],
                    "forbidden_quality": ["truncated_body", "blurred_face"],
                    "camera": {"strength": 2, "mode": "constant_slow_push", "forbid_dynamic_effect": True},
                },
                "cross_slot_taboo": [
                    "burst_expression_or_dance_apex_forbidden_in_opening_and_build_up",
                    "flat_static_shots_forbidden_as_bulk_drop_filler",
                    "mistake_frame_and_severe_quality_defects_forbidden_globally",
                ],
            },
            "shot_scoring_formula": {
                "total_score_range": [0, 100],
                "weights": {
                    "expression_peak": 0.35,
                    "face_completeness": 0.20,
                    "shot_type_match": 0.15,
                    "action_peak": 0.15,
                    "image_quality": 0.10,
                    "composition_center": 0.05,
                },
                "dynamic_slot_logic": {
                    "opening": {"high_score_expression": ["cold_face", "neutral_stare", "look_back"], "penalize": ["burst_expression", "dance_apex"]},
                    "build_up": {"high_score_expression": ["raised_eyebrow", "micro_expression_change"], "penalize": ["burst_expression", "dance_apex"]},
                    "drop_climax": {"high_score_expression": ["burst_expression", "raised_eyebrow"], "high_score_action": ["dance_apex", "gesture_hit"]},
                    "outro": {"high_score_expression": ["cold_face", "neutral_stare"], "high_score_action": ["static_pose"], "penalize": ["violent_motion"]},
                },
                "hard_rule": "same_tag_can_score_differently_by_slot_to_prevent_early_peak_release",
            },
            "motion_contract": {
                "strength_by_slot": {"opening": 4, "build_up": 3, "drop_climax": 7, "outro": 2},
                "allowed": ["small_breathing_push_pull", "downbeat_pulse_zoom", "mild_film_vibration"],
                "forbidden": ["large_translate", "large_rotation", "continuous_aggressive_push_pull"],
            },
            "grading_contract": {
                "mode": "universal_stage_adaptive_hsl_with_face_protection",
                "base_parameters": {"brightness": [5, 10], "contrast": [10, 15], "exposure": [1, 10], "saturation": [40, 70], "clarity": 10, "light_feel": 20},
                "adaptive_hsl": "detect_blue_red_purple_white_dominant_stage_color_and_adjust_environment_color_only",
                "face_protection": ["isolate_face_from_environment_color_cast", "preserve_eye_lip_nose_highlight_detail", "subject_luminance_above_background"],
                "forbidden": ["fixed_global_color_filter", "face_overexposed", "face_crushed_shadow", "dirty_skin_tone", "over_smooth", "background_brighter_than_subject"],
            },
            "transition_contract": {
                "allowed": ["hard_cut", "flash_white", "flash_zoom"],
                "forbidden": ["fade_in_out", "crossfade", "soft_wash", "slow_wipe"],
            },
            "fallback_strategy": {
                "trigger": "high_quality_face_closeup_count < 5",
                "level1": {"max_shot_duration": 0.9, "reduce_pulse_strength": True, "moderate_saturation": True, "keep_core_expression_shots": True},
                "level2": "high_energy_outfit_change",
                "redline": "never_fill_duration_with_wide_or_low_quality_clips",
            },
            "failure_repair_strategy": {
                "closeup_shortage": {
                    "detect": ["valid_hd_close_up_count <= 5", "drop_closeup_ratio < 0.6"],
                    "repair": [
                        "allow_medium_close_as_drop_backup",
                        "never_allow_wide_or_full_shot_as_drop_filler",
                        "reduce_total_drop_shot_count",
                        "extend_build_up_shot_duration",
                        "disable_high_frequency_pulse_zoom_when_material_is_sparse",
                    ],
                },
                "blurred_or_motion_blur_material": {
                    "detect": ["low_average_sharpness_score", "high_motion_blur_rate", "not_enough_clean_frames"],
                    "repair": [
                        "exclude_blur_frames_from_drop",
                        "allow_blur_frames_only_in_build_up_if_needed",
                        "reduce_global_fast_cut_density",
                        "weaken_pulse_motion_strength",
                        "apply_moderate_clarity_without_noise_amplification",
                    ],
                },
                "weak_bgm_or_no_drop": {
                    "detect": ["no_clear_strong_beats", "flat_energy_curve", "no_drop_section"],
                    "repair": [
                        "lower_global_beat_cut_intensity",
                        "disable_dense_pulse_zoom",
                        "lengthen_single_shot_duration",
                        "suggest_switch_to_soft_or_mood_template",
                        "shift_to_slow_expression_appreciation",
                    ],
                },
                "red_stage_overexposure_or_dirty_skin": {
                    "detect": ["large_red_light_overexposure", "skin_color_shift_above_threshold"],
                    "repair": [
                        "reduce_red_saturation",
                        "compress_highlights",
                        "enable_face_skin_protection",
                        "limit_overexposed_closeups",
                        "adjust_red_hsl_hue_to_keep_clean_skin",
                    ],
                },
                "missing_ending_memory_frame": {
                    "detect": ["no_complete_static_clean_ending_face", "ending_is_motion_blur_or_truncated"],
                    "repair": [
                        "select_best_static_expression_frame_from_full_material_pool",
                        "force_replace_outro_shot",
                        "extend_ending_freeze_duration",
                        "disable_outro_dynamic_effects",
                    ],
                },
            },
            "harness_scoring_system": {
                "version": "god-face-beat.harness.v1",
                "score_bands": {"great": [85, 100], "usable": [70, 84], "repair_required": [0, 69]},
                "dimensions": {
                    "closeup_ratio": {"points": 15, "rule": "drop closeup_or_medium_closeup ratio; below 70% loses points"},
                    "face_completeness": {"points": 15, "rule": "complete unobstructed face ratio across timeline"},
                    "beat_hit_alignment": {"points": 15, "rule": "strong beats and drop points align with expression/action peak clips"},
                    "pulse_zoom_usage": {"points": 10, "rule": "pulse zoom only on climax downbeats; no random or excessive motion"},
                    "color_grading_safety": {"points": 10, "rule": "no overexposure, dark crush, dirty skin, or face color cast"},
                    "climax_density": {"points": 10, "rule": "drop is dense while intro/build/outro remain layered and not chaotic"},
                    "ending_memory_frame": {"points": 10, "rule": "outro contains clean long static memory frame"},
                    "forbidden_transition_count": {"points": 15, "rule": "soft fades/crossfades/slow wipes directly reduce score"},
                },
            },
            "harness_quality_checks": [
                "first_shot_is_close_up",
                "no_opening_peak_expression_or_dance_apex",
                "build_up_has_no_early_peak_release",
                "drop_closeup_ratio_gte_0_6",
                "drop_shot_duration_compliant",
                "strong_beats_match_peak_shot_and_pulse_zoom",
                "outro_has_valid_long_freeze",
                "no_color_shift_overexposure_or_large_face_defect",
                "all_transitions_are_allowed_hard_cut_family",
            ],
            "ideal_output_standard": {
                "bad_output": "only_stacks_pretty_clear_faces_with_flat_fast_cuts_no_hierarchy_no_peak_and_visual_fatigue",
                "top_output": "every_strong_beat_combines_face_peak_action_peak_pulse_motion_and_clean_luminous_grade",
                "emotion_curve": ["cold_opening", "smooth_buildup", "dense_peak_drop", "static_high_end_memory"],
                "must_not_happen": ["fatigue", "chaotic_flash", "blurred_face", "dirty_skin", "random_motion"],
            },
            "ultimate_capability_upgrades": {
                "advanced_visual_semantic_labels": {
                    "goal": "identify_expression_and_action_peaks_beyond_clarity_and_face_ratio",
                    "new_labels": ["raised_eyebrow", "eye_lift", "gaze_lock", "look_back", "micro_expression_buildup", "burst_expression", "stage_power_frame", "dance_apex", "action_pause_peak", "empty_expression", "loose_gaze"],
                },
                "beat_level_timeline_planner": {
                    "goal": "replace_average_duration_filling_with_exact_beat_snapping",
                    "requirements": [
                        "snap_all_clips_to_strong_beats_weak_beats_drop_tail_and_pause_points",
                        "bind_strong_beats_to_peak_shot_plus_pulse_motion",
                        "place_buildup_shots_on_weak_beats",
                        "shorten_clips_in_dense_beat_sections",
                        "lengthen_clips_in_sparse_sections",
                    ],
                },
                "face_protected_regional_grading_and_segment_motion": {
                    "goal": "protect_skin_and_detail_while_preserving_stage_atmosphere",
                    "requirements": [
                        "separate_face_region_from_environment_color_cast",
                        "correct_overexposed_red_light_or_dark_face",
                        "segment_specific_motion_strength",
                        "peak_frame_specific_luminance_and_detail_boost",
                    ],
                },
            },
            "implementation_priority": {
                "phase1": ["failure_repair_strategy", "god_face_8_dimension_harness"],
                "phase2": ["advanced_expression_action_labels", "face_protected_regional_grading"],
                "phase3": ["beat_level_timeline_planner", "segment_motion_and_peak_frame_grading"],
            },
            "codex_execution_protocol": [
                "apply_slot_hard_filters_first",
                "rank_candidates_inside_each_slot_with_official_weighted_formula",
                "score_same_tag_differently_by_slot",
                "trigger_fallback_when_candidate_pool_is_insufficient",
                "preserve_cold_opening_to_buildup_to_peak_drop_to_memory_freeze_emotion_curve",
            ],
        },
        "style_spec_doc": {
            "source": "user_provided_god_face_beat_knowledge_part1",
            "core_feature": ["脉冲缩放运镜", "分层人像调色", "高密度脸部特写卡点"],
            "admission": {
                "required": [
                    "single_person_or_limited_two_person_focus",
                    "enough_face_closeup_or_near_half_body_shots",
                    "expression_peak_or_head_motion_or_gaze_hit",
                    "dense_fast_bgm_with_clear_downbeats",
                    "human_frame_complete",
                ],
                "preferred": [
                    "high_contrast_stage_light",
                    "stage_red_light_with_preserved_face_detail",
                    "direct_gaze_or_cold_face_opening",
                    "expression_peak_and_action_peak_same_frame",
                ],
                "forbidden": [
                    "wide_or_full_shot_dominance",
                    "long_term_face_occlusion",
                    "severe_motion_blur_on_face",
                    "static_flat_expression_only",
                    "soft_bgm_without_strong_beats",
                    "flat_low_contrast_source_that_cannot_build_face_depth",
                    "severe_overexposure_or_dead_black_face_detail",
                ],
            },
            "timeline_structure": [
                {"section": "opening_hook", "range": [0.0, 0.22], "tag": "fast_closeup_atmosphere"},
                {"section": "build_up", "range": [0.22, 0.4], "tag": "controlled_motion_buildup"},
                {"section": "drop_climax", "range": [0.4, 0.86], "tag": "dense_beat_face_impact"},
                {"section": "ending_freeze", "range": [0.86, 1.0], "tag": "memory_point_hold"},
            ],
            "segment_rules": {
                "opening_hook": {
                    "shot_priority": ["face_closeup", "near_half_body"],
                    "expression": ["cold_face", "direct_gaze", "focused"],
                    "action": ["head_turn", "eye_lift", "small_hand_lift"],
                    "camera_strength": 4,
                },
                "build_up": {
                    "shot_priority": ["half_body", "medium_closeup", "closeup"],
                    "expression": ["quiet_gaze", "micro_expression_change"],
                    "action": ["small_slow_body_motion"],
                    "camera_strength": 3,
                },
                "drop_climax": {
                    "shot_ratio": {"closeup_or_medium_closeup_min": 0.7},
                    "expression": ["raised_eyebrow", "burst_expression", "sharp_direct_gaze"],
                    "action": ["head_turn", "small_dance_peak", "gesture_hit"],
                    "prefer": ["expression_peak_and_action_peak_same_frame"],
                    "camera_strength": 7,
                    "enable_beat_pulse_zoom": True,
                },
                "ending_freeze": {
                    "shot_priority": ["face_closeup"],
                    "expression": ["stable_high_memory_face"],
                    "action": ["static_pose"],
                    "camera_strength": 2,
                    "use_slow_push_hold": True,
                },
            },
            "shot_length_distribution": {
                "global_range": [0.3, 0.8],
                "opening": [{"range": [0.3, 0.5], "weight": 0.75}, {"range": [0.5, 0.8], "weight": 0.25}],
                "build_up": [{"range": [0.5, 0.8], "weight": 0.7}, {"range": [0.3, 0.5], "weight": 0.3}],
                "drop_climax": [{"range": [0.3, 0.6], "weight": 0.8}, {"range": [0.6, 0.8], "weight": 0.2}],
                "ending_freeze": {"min_duration": 1.0},
                "hard_rules": ["no_cut_shorter_than_0_3s", "avoid_climax_shot_longer_than_0_8s"],
            },
            "bgm_cut_density": {
                "intro": {"avg_shot": [0.4, 0.6], "beat_gap": 1},
                "build": {"avg_shot": [0.5, 0.8], "beat_gap": [1, 2]},
                "drop": {"avg_shot": [0.3, 0.6], "beat_gap": 1, "enable_beat_pulse_zoom": True},
                "outro": {"disable_fast_cut": True, "use_long_freeze": True},
            },
            "execution": {
                "camera": {
                    "base_mode": "breathing_slow_push_pull",
                    "beat_pulse_zoom": {"range": [1.0, 1.15], "duration": 0.12, "rebound": True},
                    "strength_by_section": {"opening_hook": 4, "build_up": 3, "drop_climax": 7, "ending_freeze": 2},
                    "allow_mild_low_frequency_vibration": True,
                    "forbidden": ["large_horizontal_translate", "large_rotation", "continuous_same_direction_hard_zoom"],
                },
                "transition": {
                    "allowed": ["hard_cut", "flash_white", "flash_zoom", "whip_flash"],
                    "forbidden": ["crossfade", "soft_wash", "slow_wipe", "luma_fade"],
                    "deployment": "hard_cut_inside_sections; effect_transition_only_on_key_downbeats",
                },
                "render": {
                    "grading_preset": "god_face_beat_universal_stage_color_grading",
                    "grading_mode": "universal_stage_adaptive",
                    "base_parameters": {
                        "brightness": [5, 10],
                        "contrast": [10, 15],
                        "exposure": [1, 10],
                        "saturation": [40, 70],
                        "clarity": 10,
                        "light_feel": 20,
                    },
                    "hsl_adjustment": {
                        "blue_stage": {
                            "blue": {"hue": [-5, 5], "saturation": [10, 25], "lightness": [5, 10]},
                            "cyan": {"hue": [-5, 5], "saturation": [5, 15], "lightness": [5, 10]},
                            "purple": {"saturation": [5, 15], "lightness": [5, 10]},
                        },
                        "red_stage": {
                            "red": {"hue": [-5, 5], "saturation": [10, 25], "lightness": [5, 10]},
                            "orange": {"saturation": [5, 15], "lightness": [5, 10]},
                            "magenta": {"saturation": [5, 20], "lightness": [5, 10]},
                        },
                        "purple_stage": {
                            "purple": {"hue": [-5, 5], "saturation": [10, 25], "lightness": [5, 10]},
                            "blue": {"saturation": [5, 15], "lightness": [5, 10]},
                            "magenta": {"saturation": [5, 15], "lightness": [5, 10]},
                        },
                        "neutral_white": {
                            "red_orange_limit": "protect_skin_tone",
                            "blue_cyan_boost": "low",
                            "saturation_cap": 40,
                            "clarity": 10,
                            "light_feel": 20,
                        },
                    },
                    "skin_protection_rules": [
                        "face_region_color_isolation",
                        "do_not_allow_blue_overflow_on_face",
                        "do_not_allow_purple_overflow_on_face",
                        "do_not_allow_red_saturation_overflow_on_face",
                        "preserve_eye_detail",
                        "preserve_lip_detail",
                        "preserve_nose_highlight",
                        "avoid_skin_dull_after_saturation_boost",
                    ],
                    "mode_branch": {
                        "stage_red": {
                            "contrast_offset": [18, 26],
                            "sharpen": [35, 45],
                            "vignette": "mild",
                            "lower_highlights": True,
                            "protect_skin_tone": True,
                            "avoid_red_channel_overflow": True,
                        },
                        "dark_monochrome": {
                            "increase_contrast": True,
                            "lift_shadow": True,
                            "enhance_face_edge": True,
                            "avoid_dead_black_face_detail": True,
                        },
                        "soft_interview": {
                            "contrast_offset": [8, 15],
                            "preserve_soft_texture": True,
                            "do_not_force_stage_contrast": True,
                        },
                    },
                    "hard_render_rule": [
                        "no_fixed_global_color_filter",
                        "no_extreme_overexpose",
                        "no_face_crushed_shadow",
                        "no_extreme_color_cast",
                        "no_over_saturation",
                        "do_not_over_smooth",
                        "do_not_over_sharpen",
                        "preserve_face_depth",
                        "preserve_eye_lip_nose_highlight_detail",
                    ],
                },
            },
            "failure_cases": [
                {"case": "full_strength_pulse_zoom_all_the_way", "reason": "visual_fatigue_and_lost_climax_hierarchy"},
                {"case": "low_contrast_flat_grade", "reason": "face_depth_and_god_face_atmosphere_missing"},
                {"case": "soft_crossfade_overuse", "reason": "destroys_sharp_beat_impact"},
                {"case": "wide_shot_dominance", "reason": "face_visual_center_is_missing"},
                {"case": "downbeat_without_pulse_zoom", "reason": "beat_cut_lacks_force"},
            ],
            "fallback": {
                "trigger": "valid_closeup_count < 5",
                "level1": {"max_shot_duration": 0.9, "reduce_pulse_strength": True, "moderate_contrast": True, "prioritize_face_clarity": True},
                "level2": "high_energy_outfit_change",
                "redline": "do_not_fill_duration_with_many_wide_shots",
            },
            "quality_checks": {
                "pre": ["enough_valid_closeups", "no_large_face_occlusion_or_severe_blur"],
                "post": [
                    "closeup_ratio_gte_0_6",
                    "climax_shot_duration_0_3_to_0_8",
                    "no_forbidden_soft_transition",
                    "drop_downbeat_matches_pulse_zoom",
                    "face_no_severe_overexpose_or_dead_black",
                    "skin_tone_not_dirty_after_saturation_boost",
                    "eye_lip_hair_edge_detail_preserved",
                    "subject_more_luminous_than_background",
                    "ending_has_freeze_with_slow_push",
                    "no_extra_caption_or_decorative_text_layer",
                ],
            },
        },
        "style_spec_part2": {
            "version": "god-face-beat.part2.v1",
            "source": "user_provided_visual_material_knowledge_engineering_plan",
            "scope": "visual_material_knowledge_base_for_three_phase_one_templates",
            "problem_statement": [
                "current_cv_metrics_lack_high_level_editing_semantics",
                "planner_needs_expression_action_outfit_completeness_saliency_stage_quality_labels",
                "hard_filtering_must_precede_vector_similarity",
                "frames_must_bind_original_time_range_and_preview_for_audit",
            ],
            "architecture": [
                "standard_semantic_label_taxonomy",
                "adaptive_frame_sampling_and_feature_pipeline",
                "structured_storage_plus_separate_vector_index",
                "template_planner_retrieval_and_harness_interfaces",
            ],
            "semantic_taxonomy": {
                "expression": [
                    "cold_face",
                    "soft_smile",
                    "wide_smile",
                    "raised_eyebrow",
                    "look_back",
                    "eyes_closed",
                    "burst_expression",
                    "mistake_frame",
                    "neutral_stare",
                ],
                "action": [
                    "head_turn",
                    "raise_hand",
                    "hair_swing",
                    "dance_apex",
                    "stand_up",
                    "continuous_dance",
                    "static_pose",
                    "slow_walk",
                    "gesture_hit",
                ],
                "outfit": {
                    "color_tag": ["red", "white", "black", "blue", "purple", "multi_color"],
                    "style_tag": ["stage_costume", "daily_casual", "training_outfit"],
                    "meta": ["outfit_group_id", "outfit_diff_score"],
                },
                "human_completeness": {
                    "occlusion_label": ["face_occluded", "hair_cutoff", "shoulder_cutoff", "arm_truncated", "body_truncated"],
                    "scores": ["face_complete_score", "body_complete_score"],
                },
                "subject_saliency": ["scene_type", "main_subject_central", "subject_area_ratio"],
                "stage_attribute": {
                    "lighting": ["cool_blue", "warm_red", "purple", "neutral_daylight", "dim_dark"],
                    "background": ["dark_stage", "simple_studio", "color_background"],
                    "shot_type": ["close_up", "medium_close", "medium_shot", "full_body"],
                    "numeric": ["energy_level"],
                },
                "image_quality": [
                    "motion_blur",
                    "overexposed",
                    "dark_crush",
                    "skin_color_shift",
                    "sharpness_score",
                    "compression_noise",
                ],
            },
            "dynamic_connectivity_features": {
                "frame_features": ["pose_vector", "gaze_dir", "main_color_hist", "composition_vec"],
                "pairwise_metrics": ["pose_similarity", "composition_contrast", "gaze_connect", "luminance_continuity"],
                "storage_rule": "dynamic_pairwise_metrics_are_calculated_at_runtime_not_persisted_as_static_tags",
            },
            "feature_pipeline": [
                {"step": "adaptive_keyframe_sampling", "output": ["pts_ms", "preview_img", "is_apex"], "hard_rule": "dance_apex_frames_must_be_retained"},
                {"step": "base_cv_reuse", "modules": ["face_detection_landmarks_occlusion", "pose_keypoints", "brightness_contrast_blur_color_histogram"]},
                {"step": "lightweight_specialized_models", "modules": ["expression_classifier", "outfit_color_style_classifier", "clarity_compression_detector"]},
                {"step": "vlm_semantic_correction", "output": ["structured_json", "natural_language_description_for_retrieval"]},
            ],
            "embedding_contract": {
                "clip_frame_emb": {"dim": 1024, "usage": ["global_semantic_search", "overall_mood_match"]},
                "pose_emb": {"dim": 256, "usage": ["pose_match", "outfit_change_same_action_matching"]},
                "composition_emb": {"dim": 128, "usage": ["composition_alignment", "color_contrast", "contrast_bridge_matching"]},
                "hard_rule": "do_not_mix_all_retrieval_into_a_single_clip_embedding",
            },
            "storage_contract": {
                "video_source": ["video_id", "source_type", "talent_id", "oss_path", "total_duration_ms", "upload_time", "meta_extra"],
                "frame_record": [
                    "frame_id",
                    "video_id",
                    "pts_ms",
                    "frame_oss_uri",
                    "is_action_apex",
                    "tags",
                    "numeric_feature",
                    "vec_index_id",
                ],
                "vector_collection": ["vec_index_id", "clip_frame_emb", "pose_emb", "composition_emb"],
                "clip_segment": ["segment_id", "video_id", "start_ms", "end_ms", "frame_ids", "dominant_tags", "avg_energy"],
            },
            "planner_protocol": [
                "load_active_template_skill_config",
                "generate_structured_filter_conditions",
                "run_sql_hard_filter_to_candidate_frame_pool",
                "choose_template_specific_vector_search_mode_within_legal_candidates",
                "call_connectivity_score_for_pairwise_ordering",
                "combine_music_structure_to_generate_candidate_timeline",
                "run_harness_checks_against_frame_labels",
                "use_fallback_when_candidates_are_insufficient",
            ],
            "template_retrieval_strategy": {
                "god_face_beat": {
                    "hard_filter": {
                        "shot_type": ["close_up", "medium_close"],
                        "face_complete_score_gte": 0.6,
                        "face_occlusion_lt": 0.4,
                        "mistake_frame": False,
                        "overexposed": False,
                    },
                    "preferred_tags": ["burst_expression", "raised_eyebrow", "dance_apex"],
                    "vector_search_mode": ["composition_match", "global_similar"],
                    "ordering_basis": ["face_center_composition", "action_peak_density"],
                    "connectivity_preference": "moderate_continuity_but_preserve_high_impact_closeups",
                },
                "high_energy_outfit_change": {
                    "hard_filter": {"face_occlusion_lt": 0.4, "mistake_frame": False, "min_distinct_outfit_group_id": 2},
                    "preferred_tags": ["dance_apex", "gesture_hit", "static_pose"],
                    "vector_search_mode": ["pose_match"],
                    "connectivity_preference": "high_pose_similarity_for_same_action_outfit_switch",
                },
                "contrast_special": {
                    "hard_filter": {
                        "setup_a": {"energy_level_lt": 0.4, "preferred_expression": ["cold_face", "neutral_stare"]},
                        "reveal_b": {"energy_level_gt": 0.6, "preferred_expression": ["burst_expression"]},
                    },
                    "vector_search_mode": ["contrast_match"],
                    "connectivity_preference": "large_composition_and_lighting_difference_with_gaze_anchor",
                },
            },
            "api_contracts": {
                "structured_label_filter": {
                    "input": ["filter_rule", "limit"],
                    "output": ["frame_id", "preview_uri", "pts_ms", "tags"],
                },
                "vector_similarity_search": {
                    "input": ["ref_frame_id", "search_mode", "top_k"],
                    "search_modes": ["pose_match", "composition_match", "contrast_match", "global_similar"],
                },
                "connectivity_score": {
                    "input": ["frameA_id", "frameB_id", "search_mode"],
                    "output": ["connect_score"],
                },
            },
            "implementation_phases": {
                "phase1": [
                    "standardize_label_taxonomy_and_schema",
                    "adaptive_sampling",
                    "pose_inference_and_face_metrics",
                    "structured_labels_plus_clip_emb_pose_emb",
                    "basic_label_filter_api",
                ],
                "phase2": [
                    "vlm_semantic_correction",
                    "full_image_quality_detection",
                    "vector_search_api",
                    "connectivity_score_api",
                    "template_specific_retrieval_mode_switching",
                ],
                "phase3": [
                    "clip_segment_aggregation",
                    "action_start_apex_end_interval_detection",
                    "planner_can_select_continuous_segments",
                ],
            },
            "codex_execution_boundaries": [
                "hard_filters_have_priority_over_vector_similarity",
                "embedding_types_must_remain_separated_by_usage",
                "all_labels_must_include_confidence_scores",
                "preview_images_must_be_persisted_for_audit",
                "embedding_model_versions_must_be_locked",
                "instant_frame_features_and_temporal_segment_features_must_be_distinguished",
                "do_not_fill_timeline_with_invalid_frames_when_candidates_are_insufficient",
            ],
        },
    },
    "korean_cold_white": {
        "template_id": "korean_cold_white",
        "template_name": "韩系冷白风",
        "positioning": "清冷悲伤氛围感，主打生人勿近的疏离感，仅适用于纯白服装素材，慢节奏柔焦叙事。",
        "camera": {
            "mode": "缓慢呼吸缩放+低速平移",
            "shot_duration_range": [1.5, 4.0],
            "strength": 3,
            "motion_blur": False,
            "micro_shake": "low",
            "keyframes": [{"t": 0.0, "scale": 1.0}, {"t": 1.0, "scale": 1.12}],
        },
        "transition": {
            "type": "基础转场-柔化叠化",
            "duration_range": [0.8, 1.2],
            "strength": 4,
            "light_overlay": False,
            "preferred": ["crossfade", "soft_wash", "luma_fade"],
            "avoid": ["flash_white", "whip_flash", "shake_zoom", "zoom_burst", "strobe_white", "glitch"],
        },
        "render": {
            "filter": "korean_cold_white_soft_diffusion",
            "strength": 70,
            "color_temp_offset": [-25, -35],
            "saturation": [-15, -25],
            "contrast": [-5, 5],
            "brightness": [5, 15],
            "soft_diffusion_layer": True,
            "highlight_suppression": True,
            "skin_tone": "cold_white_base",
            "forbidden_effects": ["high_saturation", "strobe_white", "glitch_tear", "monochrome_jump_cut"],
        },
        "hard_numeric_constraints": {
            "shot_duration_range": [1.5, 4.0],
            "motion_strength": 3,
            "allowed_transitions": ["crossfade", "soft_wash", "luma_fade"],
            "forbidden_transitions": ["flash_white", "whip_flash", "shake_zoom", "zoom_burst", "strobe_white", "glitch"],
            "slow_motion_range": [0.4, 0.7],
            "white_clothing_ratio": 0.8,
        },
        "asset_weight_rules": [
            {"level": "S", "weight": 10, "required_ratio_min": 0.8, "features": ["cold_no_smile", "head_down", "profile", "lonely_back", "pure_white_clothing", "complete_subject"]},
            {"level": "A", "weight": 2, "required_ratio_max": 0.2, "features": ["slow_graceful_motion", "soft_slow_motion"]},
            {"level": "forbidden", "weight": 0, "required_ratio": 0, "features": ["big_laugh", "explosive_dance", "impact_pose", "human_frame_incomplete", "non_white_clothing"]},
        ],
        "validation_gates": {
            "pre": [{"condition": "white_clothing_complete_ratio < 0.8", "action": "block", "message": "本风格需纯白色服装素材"}],
            "mid": [{"condition": "violent_short_action", "action": "reject"}, {"condition": "shot_too_short", "action": "merge_extend"}],
            "post": [{"condition": "flash_transition_or_warm_temperature", "action": "rerender"}],
        },
        "constraints": ["human_frame_completeness", "body_complete_score_gte_0_85", "white_clothing_required", "stable_face_focus", "no_glitch_transition", "no_large_flash"],
        "material_fit": ["纯白服装", "清冷无笑意", "侧颜低头", "背影独处", "慢动作"],
    },
    "cinema_mood": {
        "template_id": "cinema_mood",
        "template_name": "氛围电影风",
        "positioning": "港风复古叙事感，高饱和深邃五官，特写 + 环境 + 全身镜头穿插，卡点完全跟随 BGM 自适应。",
        "camera": {
            "mode": "平缓慢速推拉+情绪化环境移动",
            "shot_duration_range": [3.0, 6.0],
            "strength": 4,
            "film_shake": True,
            "keyframes": [{"t": 0.0, "x": -0.12, "y": 0.06, "scale": 1.1}, {"t": 1.0, "x": 0.12, "y": -0.08, "scale": 1.0}],
        },
        "transition": {
            "type": "基础转场-电影叠化/灰度擦除",
            "duration_range": [0.8, 1.1],
            "strength": 5,
            "mask_feather": 60,
            "preferred": ["crossfade", "luma_fade", "soft_wash"],
            "avoid": ["flash_white", "shake_zoom", "zoom_burst", "strobe_white", "spin_blur"],
        },
        "render": {
            "filter": "hong_kong_retro_cinema",
            "strength": 65,
            "contrast": [20, 35],
            "saturation": [15, 30],
            "color_temp_offset": [10, 20],
            "film_grain": True,
            "vignette": "medium",
            "style_preset": "hong_kong_retro",
            "forbidden_effects": ["large_soft_skin_diffusion", "cold_white_skin_grade", "instant_strobe_white"],
        },
        "hard_numeric_constraints": {
            "shot_duration_range": [3.0, 6.0],
            "motion_strength": 4,
            "allowed_transitions": ["crossfade", "luma_fade", "soft_wash"],
            "forbidden_transitions": ["flash_white", "shake_zoom", "zoom_burst", "strobe_white", "spin_blur"],
            "shot_ratio_config": {"face_close_up": 0.4, "environment_scene": 0.3, "full_body_back": 0.3},
        },
        "shot_ratio_config": {"face_close_up": 0.4, "environment_scene": 0.3, "full_body_back": 0.3},
        "validation_gates": {
            "pre": [{"condition": "environment_scene_ratio < 0.3", "action": "auto_fill_or_warn"}],
            "mid": [{"condition": "consecutive_short_cuts", "action": "merge_extend_min_3s"}],
            "post": [{"condition": "shot_ratio_deviation > 0.05", "action": "rearrange_timeline"}],
        },
        "constraints": ["face_complete_score_gte_0_8", "environment_ratio_gte_0_3", "shot_ratio_deviation_lte_0_05", "long_take_first"],
        "material_fit": ["港风复古", "明暗对比强", "环境远景", "五官特写", "全身/半身/背影"],
    },
    "high_energy_outfit_change": {
        "template_id": "high_energy_outfit_change",
        "template_name": "舞台变装",
        "positioning": "同一爱豆多场舞台同动作卡点变装，按动作峰值帧快速切换不同服装造型，人物姿态、位置、占比、角度强一致。",
        "camera": {
            "mode": "帧级微校准",
            "shot_duration_range": [0.2, 0.6],
            "strength": 2,
            "motion_blur": False,
            "subject_lock": "full_body_or_upper_body_alignment",
            "keyframes": [{"t": 0.0, "scale": 1.0, "x": 0.0, "y": 0.0}, {"t": 1.0, "scale": 1.02, "x": 0.0, "y": 0.0}],
        },
        "transition": {
            "type": "动作峰值硬切/瞬时闪白",
            "duration_range": [0.0, 0.1],
            "strength": 3,
            "light_overlay": True,
            "preferred": ["hard_cut", "flash_white", "whip_flash", "instant_zoom"],
            "avoid": ["crossfade", "soft_wash", "luma_fade", "glow_flash", "spin_blur"],
        },
        "render": {
            "filter": "stage_outfit_change_unify",
            "strength": 65,
            "skin_tone_unify": True,
            "contrast_unify": True,
            "saturation_unify": True,
            "brightness_deviation_max": 15,
            "color_temp_deviation_max": 20,
            "allow_stage_light_remain": True,
            "forbidden_effects": ["large_soft_diffusion", "strong_skin_smoothing", "black_white_filter_jump"],
        },
        "hard_numeric_constraints": {
            "action_group_count": [3, 4],
            "stage_per_action": [3, 4],
            "single_shot_duration": [0.2, 0.6],
            "shot_duration_range": [0.2, 0.6],
            "motion_strength": 2,
            "allowed_transitions": ["hard_cut", "flash_white", "whip_flash", "instant_zoom"],
            "forbidden_transitions": ["crossfade", "soft_wash", "luma_fade", "glow_flash", "spin_blur"],
            "alignment_error_threshold": 0.05,
            "posture_similarity_threshold": 0.9,
            "size_error_threshold": 0.10,
            "face_angle_error_degrees": 15,
            "torso_angle_error_degrees": 20,
        },
        "matching_rules": {
            "posture": {
                "required_keypoints": ["shoulder", "elbow", "waist", "head", "hand"],
                "similarity_threshold": 0.9,
                "same_action_phase_required": True,
                "same_direction_required": True,
                "prefer_peak_frame": True,
            },
            "position_scale": {
                "body_area_error_max": 0.10,
                "center_error_max": 0.05,
                "vertical_landmark_error_max": 0.08,
                "same_shot_size_required": True,
            },
            "angle": {
                "face_angle_error_max": 15,
                "torso_angle_error_max": 20,
                "strict_view_bucket": ["front", "side", "forty_five"],
            },
            "outfit_difference": {
                "visible_difference_required": True,
                "reject_same_outfit_repeat": True,
                "prefer_contrast_pairs": ["black_vs_white", "cool_vs_sweet", "bright_vs_dark"],
            },
        },
        "validation_gates": {
            "pre": [
                {"condition": "source_family_count < 2", "action": "block", "message": "不同舞台素材不足，无法生成变装效果"},
                {"condition": "matched_action_group_count < 1", "action": "block", "message": "可匹配的同动作舞台数量不足，无法生成变装效果"},
            ],
            "mid": [
                {"condition": "posture_similarity < 0.6", "action": "reject_from_action_group"},
                {"condition": "alignment_error > 0.05", "action": "micro_align_or_reject"},
                {"condition": "stage_per_action < 2", "action": "warn"},
            ],
            "post": [
                {"condition": "switch_alignment_error > 0.05", "action": "rerender"},
                {"condition": "brightness_deviation > 15", "action": "unify_color_grade"},
            ],
        },
        "action_timeline": {
            "group_count": [1, 4],
            "stage_per_action": [2, 4],
            "early_group_duration": [0.4, 0.6],
            "climax_group_duration": [0.2, 0.3],
            "one_beat_one_outfit_change": True,
            "anchor": "action_peak_frame",
        },
        "constraints": [
            "human_frame_completeness_strictest",
            "source_family_count_gte_2",
            "same_action_same_view_same_shot_size",
            "posture_similarity_gte_0_75_or_fallback_0_6",
            "alignment_error_lte_0_05",
            "hard_cut_first",
            "micro_alignment_only",
        ],
        "material_fit": ["多场舞台", "同一爱豆", "同动作定点", "不同服装造型", "舞蹈发力峰值"],
    },
    "divine_beat": {
        "template_id": "divine_beat",
        "template_name": "神颜卡点风",
        "positioning": "爱豆特写颜值快剪、鼓点卡点短视频",
        "camera": {
            "mode": "快速推拉+微环绕",
            "shot_duration_range": [0.3, 0.8],
            "strength": 8,
            "motion_blur": True,
            "subject_lock": "face_mask",
            "keyframes": [{"t": 0.0, "scale": 1.0}, {"t": 0.5, "scale": 1.2}, {"t": 1.0, "scale": 1.08}],
        },
        "transition": {
            "type": "运镜转场-急速推拉闪切",
            "duration_range": [0.16, 0.24],
            "strength": 9,
            "light_overlay": True,
            "preferred": ["flash_white", "whip_flash", "zoom_burst", "shake_zoom"],
        },
        "render": {
            "filter": "冰肌冷调",
            "strength": 60,
            "brightness": 15,
            "contrast": 25,
            "sharpen": 50,
            "temperature": -8,
            "skin_smooth": 30,
            "particle": "星光闪粉",
            "particle_opacity": 25,
        },
        "constraints": ["no_face_occlusion", "closeup_first", "beat_peak_zoom_rebound"],
        "material_fit": ["怼脸直拍", "自拍特写", "五官局部镜头"],
    },
    "korean_cool_white": {
        "template_id": "korean_cool_white",
        "template_name": "韩系冷白风",
        "positioning": "清冷韩系爱豆、私服氛围感、慢节奏抒情饭制",
        "camera": {
            "mode": "缓慢推进+平稳横移",
            "shot_duration_range": [1.5, 4.0],
            "strength": 3,
            "motion_blur": False,
            "micro_shake": "low",
            "keyframes": [{"t": 0.0, "scale": 1.0}, {"t": 1.0, "scale": 1.12}],
        },
        "transition": {
            "type": "基础转场-柔化叠化",
            "duration_range": [0.8, 1.2],
            "strength": 4,
            "light_overlay": False,
            "preferred": ["crossfade", "soft_wash", "luma_fade"],
            "avoid": ["shake_zoom", "spin_blur", "whip_pan", "strobe_white"],
        },
        "render": {
            "filter": "冷白电影",
            "strength": 70,
            "temperature": -20,
            "saturation": -10,
            "highlight": -60,
            "orange_luminance": 20,
            "hair_rim_light_opacity": 30,
            "background_blur": "light",
            "fog_opacity": 15,
            "vignette": 20,
        },
        "constraints": ["stable_face_focus", "no_glitch_transition", "no_large_flash"],
        "material_fit": ["机场私服", "外景街拍", "清冷氛围感静态照", "慢动作"],
    },
    "cinematic": {
        "template_id": "cinematic",
        "template_name": "氛围电影风",
        "positioning": "长镜头叙事、故事感混剪、高级氛围感大片",
        "camera": {
            "mode": "长镜头环绕+升降慢拉",
            "shot_duration_range": [3.0, 6.0],
            "strength": 4,
            "film_shake": True,
            "keyframes": [{"t": 0.0, "x": -0.12, "y": 0.06, "scale": 1.1}, {"t": 1.0, "x": 0.12, "y": -0.08, "scale": 1.0}],
        },
        "transition": {
            "type": "蒙版遮罩转场+运镜衔接推拉",
            "duration_range": [0.8, 1.1],
            "strength": 5,
            "mask_feather": 60,
            "preferred": ["crossfade", "luma_fade", "soft_wash"],
        },
        "render": {
            "filter": "低饱和电影灰调",
            "strength": 50,
            "contrast": 10,
            "shadow": 30,
            "vignette": 40,
            "film_grain": 12,
            "edge_light": "tindall_side_beam",
        },
        "constraints": ["weaken_high_saturation", "prefer_environment_context", "long_take_first"],
        "material_fit": ["外景旅拍", "黄昏夜景", "连贯剧情向饭拍", "远景全景"],
    },
    "sweet": {
        "template_id": "sweet",
        "template_name": "甜向安利风",
        "positioning": "甜妹/温柔爱豆、治愈日常、安利向温柔短视频",
        "camera": {
            "mode": "轻柔小幅放大+上下微升降",
            "shot_duration_range": [1.0, 3.0],
            "strength": 2,
            "breathing": True,
            "keyframes": [{"t": 0.0, "y": 0.04, "scale": 1.0}, {"t": 1.0, "y": -0.04, "scale": 1.08}],
        },
        "transition": {
            "type": "基础转场-淡入淡出+柔光渐变擦除",
            "duration_range": [0.6, 0.8],
            "strength": 3,
            "preferred": ["crossfade", "soft_wash", "luma_fade"],
        },
        "render": {
            "filter": "蜜桃清透",
            "strength": 65,
            "temperature": 12,
            "red_saturation": 15,
            "skin_luminance": 22,
            "particle": "粉色爱心飘落",
            "particle_opacity": 30,
            "soft_light": "low",
        },
        "constraints": ["no_harsh_flash", "small_motion_only", "smile_or_cute_action_first"],
        "material_fit": ["笑容特写", "可爱小动作", "室内自拍", "甜系舞台慢放"],
    },
    "stage": {
        "template_id": "stage",
        "template_name": "高能舞台风",
        "positioning": "唱跳打歌、舞蹈卡点、炸场舞台快剪",
        "camera": {
            "mode": "急速推拉+跟镜+甩镜",
            "shot_duration_range": [0.2, 0.6],
            "strength": 10,
            "motion_blur": True,
            "keyframes": [{"t": 0.0, "x": -0.08, "scale": 1.0}, {"t": 0.45, "x": 0.08, "scale": 1.28}, {"t": 1.0, "x": 0.0, "scale": 1.12}],
        },
        "transition": {
            "type": "运镜甩动转场+闪白爆光",
            "duration_range": [0.12, 0.18],
            "strength": 10,
            "light_overlay": True,
            "rgb_shift": True,
            "preferred": ["whip_pan", "flash_white", "strobe_white", "shake_zoom", "zoom_burst"],
        },
        "render": {
            "filter": "Kpop霓虹舞台",
            "strength": 75,
            "saturation": 35,
            "blue_purple_shadow": "lift",
            "highlight": -70,
            "neon_body_rim": True,
            "particle": "金箔亮片",
        },
        "constraints": ["beat_locked_cut", "high_motion_ok", "short_flash_only"],
        "material_fit": ["打歌舞台", "直拍舞蹈", "团体刀群舞", "爆发力动作镜头"],
    },
    "progressive_idol_beauty": {
        "template_id": "progressive_idol_beauty",
        "template_name": "递进颜值复刻",
        "positioning": "不同时期物料对比、颜值成长向、渐变对比混剪",
        "camera": {
            "mode": "固定定点放大，统一缩放逻辑",
            "shot_duration_range": [1.6, 2.2],
            "strength": 1,
            "motion_blur": False,
            "keyframes": [{"t": 0.0, "scale": 1.0}, {"t": 1.0, "scale": 1.14}],
        },
        "transition": {
            "type": "分屏分割转场+渐变叠化",
            "duration_range": [0.8, 1.0],
            "strength": 4,
            "split_screen": "left_right",
            "preferred": ["crossfade", "luma_fade", "soft_wash"],
        },
        "render": {
            "filter": "统一冷白基底",
            "strength": 50,
            "skin_hsl_unify": True,
            "material_color_match": True,
            "particle": "轻微星光",
        },
        "constraints": ["uniform_camera_logic", "skin_color_consistency", "avoid_large_position_jump"],
        "material_fit": ["早年旧图vs近期高清物料", "不同年份舞台对比", "成长向合集"],
    },
    "monochrome_beauty_reveal": {
        "template_id": "monochrome_beauty_reveal",
        "template_name": "黑白揭晓颜值",
        "positioning": "悬疑氛围感、反差颜值向、黑白转彩色惊艳镜头",
        "camera": {
            "mode": "匀速缓慢推进人脸",
            "shot_duration_range": [2.0, 4.0],
            "strength": 3,
            "motion_blur": False,
            "keyframes": [{"t": 0.0, "scale": 1.0}, {"t": 1.0, "scale": 1.12}],
        },
        "transition": {
            "type": "黑白渐变上色转场+叠化",
            "duration_range": [0.9, 1.1],
            "strength": 5,
            "preferred": ["crossfade", "luma_fade", "glow_flash"],
        },
        "render": {
            "opening_filter": "黑白去色",
            "opening_contrast": 30,
            "opening_vignette": 35,
            "reveal_saturation_keyframe": [0, 100],
            "reveal_rim_light": True,
            "sharpen": 45,
            "reveal_particle": "星光闪光",
        },
        "constraints": ["monochrome_to_color_progression", "stable_face_center", "particle_only_on_reveal"],
        "material_fit": ["氛围感侧脸", "神秘远景", "反转惊艳怼脸镜头"],
    },
    "contrast_special": {
        "template_id": "contrast_special",
        "template_name": "反差转场",
        "positioning": "Two uploaded videos are edited as a simple before-after contrast: first upload is childhood/setup, second upload is grown-up stage reveal, with one strong transition between them.",
        "camera": {
            "mode": "first part slow push + middle zoom spin flash + second part stage punch",
            "shot_duration_range": [0.65, 1.8],
            "strength": 6,
            "motion_blur": True,
            "keyframes": [{"t": 0.0, "scale": 1.0}, {"t": 0.46, "scale": 1.34, "rotate": 7}, {"t": 1.0, "scale": 1.08, "rotate": 0}],
        },
        "transition": {
            "type": "single time-jump zoom/spin flash bridge",
            "duration_range": [0.58, 0.68],
            "strength": 9,
            "light_overlay": True,
            "preferred": ["zoom_spin_flash"],
            "avoid": ["crossfade", "soft_wash", "luma_fade", "frequent_multi_transition"],
        },
        "render": {
            "filter": "before_after_stage_contrast",
            "strength": 68,
            "setup_saturation": -8,
            "setup_brightness": 4,
            "bridge_flash": True,
            "bridge_motion_blur": True,
            "reveal_contrast": 24,
            "reveal_sharpen": 42,
        },
        "hard_numeric_constraints": {
            "source_family_count": 2,
            "part_count": 2,
            "bridge_count": 1,
            "setup_ratio": [0.38, 0.48],
            "bridge_duration": [0.58, 0.68],
            "reveal_ratio": [0.48, 0.58],
            "allowed_transitions": ["hard_cut", "zoom_spin_flash", "glow_flash"],
            "forbidden_transitions": ["crossfade", "soft_wash", "luma_fade", "multi_bridge"],
        },
        "constraints": [
            "must_use_two_source_families",
            "respect_upload_order",
            "preserve_source_temporal_order_inside_each_part",
            "first_upload_childhood_setup",
            "second_upload_stage_reveal",
            "exactly_one_contrast_bridge",
            "no_interleaving_between_two_videos",
            "no_repeated_frames_or_overlapping_source_ranges",
            "shorten_output_if_unique_material_is_insufficient",
            "no_subtitles",
        ],
        "material_fit": ["childhood video + grown stage video", "before-after idol edit", "daily-to-stage contrast", "one transition showcase"],
        "knowledge_version": "contrast-special.part1.v1",
        "style_spec_doc": {
            "source": "user_provided_contrast_special_knowledge_part1",
            "material_sub_types": {
                "daily_interview": {
                    "name": "日常 VS 舞台",
                    "setup_preferred": ["interview", "daily_outfit", "practice_rest", "relaxed_static", "soft_light"],
                    "setup_avoid": ["explosive_dance", "fragmented_short_shots"],
                },
                "childhood_growth": {
                    "name": "童年 VS 成年舞台",
                    "setup_preferred": ["childhood_archive", "early_youth", "quiet_child_gaze", "recognizable_face"],
                    "setup_avoid": ["child_running", "child_shouting", "identity_unrecognizable", "heavy_fake_vintage"],
                },
            },
            "admission": {
                "required": [
                    "two_independent_source_families",
                    "same_subject",
                    "setup_before_reveal",
                    "clear_emotion_scene_outfit_or_lighting_contrast",
                    "reveal_has_multiple_pose_or_gaze_peaks",
                    "human_frame_complete",
                ],
                "forbidden": [
                    "single_source_family",
                    "weak_a_b_contrast",
                    "reveal_without_action_peak",
                    "severe_face_occlusion_or_blur",
                    "reveal_before_setup",
                ],
            },
            "timeline_structure": [
                {"section": "setup_a", "range": [0.0, 0.38], "tag": "build_emotion"},
                {"section": "pre_bridge_extend", "range": [0.38, 0.46], "tag": "emotion_rising"},
                {"section": "contrast_bridge", "range": [0.46, 0.58], "tag": "only_main_transition"},
                {"section": "reveal_b", "range": [0.58, 0.84], "tag": "climax_drop"},
                {"section": "memory_lock", "range": [0.84, 1.0], "tag": "outro_freeze"},
            ],
            "segment_rules": {
                "setup_common": {
                    "shot_priority": ["half_body", "medium_closeup", "limited_medium_wide"],
                    "avoid": ["extreme_closeup", "explosive_action"],
                },
                "setup_daily": {
                    "expression": ["relaxed", "quiet", "natural_dialogue", "look_away", "thoughtful"],
                    "action": ["small_hand_motion", "seated", "slow_raise_hand"],
                },
                "setup_childhood": {
                    "expression": ["innocent", "quiet_gaze", "naive"],
                    "action": ["slow_stand", "light_raise_hand", "look_forward"],
                    "min_average_shot": 1.3,
                },
                "reveal": {
                    "shot_priority": ["closeup", "medium_closeup", "half_body", "limited_full_body"],
                    "expression": ["sharp", "determined", "stage_attack", "direct_gaze"],
                    "action": ["open_shoulder", "raise_hand", "dance_pose_hit", "body_extension_peak"],
                },
                "memory_lock": ["stable_stage_pose", "direct_gaze_closeup", "slow_zoom_hold"],
                "anchor_pairs": {
                    "childhood_growth": {"a_end": "child_look_forward", "b_start": "adult_stare_camera"},
                    "daily_interview": {"a_end": "look_up_camera", "b_start": "stage_peak_pose"},
                },
            },
            "shot_length_distribution": {
                "global_range": [0.65, 1.8],
                "daily_setup": [{"range": [1.2, 1.8], "weight": 0.7}, {"range": [0.65, 1.2], "weight": 0.3}],
                "childhood_setup": [{"range": [1.3, 1.8], "weight": 0.75}, {"range": [0.65, 1.3], "weight": 0.25}],
                "reveal": [{"range": [0.65, 1.2], "weight": 0.7}, {"range": [1.2, 1.8], "weight": 0.3}],
                "bridge_range": [0.58, 0.68],
            },
            "bgm_cut_density": {
                "setup_daily": {"beat_gap": [2, 3], "average_duration": [1.4, 1.8]},
                "setup_childhood": {"beat_gap": [3, 4], "average_duration": [1.5, 1.8]},
                "pre_bridge": "slight_density_rise",
                "reveal": {"beat_gap": [1, 1], "average_duration": [0.7, 1.1]},
                "memory_lock": "stop_frequent_cutting",
            },
            "execution": {
                "camera": {
                    "setup_daily": {"mode": "slow_push_or_breathing_zoom", "strength": 4},
                    "setup_childhood": {"mode": "very_slow_stable_push", "strength": 3, "rotation": False, "shake": False},
                    "bridge": {"effect": "zoom_spin_flash"},
                    "reveal": {"mode": "medium_push_pull", "strength": 6, "mild_shake": True},
                },
                "transition": {
                    "allowed": ["hard_cut", "zoom_spin_flash"],
                    "forbidden": ["crossfade", "soft_wash", "luma_fade", "multi_bridge"],
                    "main_transition_count": 1,
                },
                "render": {
                    "setup_daily": {"saturation_offset": -8, "contrast_offset": -5},
                    "setup_childhood": {"saturation_offset": -10, "temperature": 8, "film_grain": "light"},
                    "reveal": {"contrast_offset": 24, "sharpen": 42},
                    "preserve_a_b_difference": True,
                },
            },
            "failure_cases": [
                {"case": "cross_interleave", "reason": "breaks_two_part_narrative"},
                {"case": "multiple_main_transitions", "reason": "weakens_single_emotional_turn"},
                {"case": "high_energy_setup", "reason": "releases_emotion_too_early"},
                {"case": "flattened_color_difference", "reason": "removes_visual_contrast"},
                {"case": "broken_pose_or_gaze_anchor", "reason": "creates_disconnected_time_jump"},
                {"case": "unrecognizable_childhood_subject", "reason": "breaks_growth_identity_story"},
            ],
            "fallback": {
                "preserve_two_part_structure_first": True,
                "setup_under_three_clips": "extend_existing_setup_and_reduce_bridge_intensity",
                "no_two_sources": "high_energy_outfit_change",
                "active_template_priority": ["high_energy_outfit_change", "god_face_beat"],
            },
            "quality_checks": {
                "pre": ["two_source_family", "source_order_a_before_b", "subject_consistent", "reveal_action_peak_available"],
                "post": ["only_one_bridge", "no_cross_interleave", "bridge_duration_0_58_to_0_68", "shot_duration_0_65_to_1_8", "setup_saturation_below_reveal", "disable_captions"],
                "childhood_soft": ["setup_average_shot_gte_1_3", "prefer_gaze_anchor_pair"],
                "manual_or_multimodal_only": ["same_subject", "childhood_identity_recognizable", "pose_or_gaze_anchor_quality", "a_b_saturation_relation"],
            },
        },
        "style_spec_part2": {
            "version": "contrast-special.part2.v1",
            "source": "user_provided_semantic_feature_and_hyperframes_solution",
            "architecture": [
                "material_parsing",
                "feature_production",
                "feature_storage",
                "shot_matching",
                "template_execution",
                "hyperframes_composition",
            ],
            "asset_hierarchy": ["video", "shot", "clip_segment", "sample_frame"],
            "feature_contract": {
                "identity": ["people_count", "face_orientation", "face_identity_embedding"],
                "semantic_labels": [
                    "expression",
                    "action",
                    "energy_score",
                    "clothing_type",
                    "clothing_color",
                    "body_completeness",
                    "subject_salience",
                    "stage_score",
                    "quality_defects",
                ],
                "geometry": [
                    "face_bbox",
                    "body_bbox",
                    "pose_keypoints",
                    "gaze",
                    "shot_size",
                    "subject_center",
                ],
                "vectors": [
                    "semantic_embedding",
                    "pose_embedding",
                    "motion_embedding",
                    "composition_embedding",
                    "color_embedding",
                ],
                "traceability": [
                    "video_id",
                    "shot_id",
                    "segment_id",
                    "timestamp_ms",
                    "preview_url",
                    "model_versions",
                    "confidence",
                ],
            },
            "sampling": {
                "mode": "adaptive",
                "dense_when": ["high_motion", "shot_boundary", "expression_change", "beat_nearby"],
                "sparse_when": ["static_hold", "low_visual_change"],
                "must_keep": ["dance_apex", "pose_hit", "bridge_anchor", "best_face_frame"],
                "endpoint_windows": {"shot_tail_seconds": 0.3, "shot_head_seconds": 0.3},
            },
            "retrieval_pipeline": [
                "compile_template_slot",
                "structured_hard_filter",
                "candidate_pool",
                "endpoint_vector_scoring",
                "diversity_and_quality_rerank",
                "segment_selection",
                "timeline_placement",
                "post_render_validation",
            ],
            "setup_slot": {
                "hard_constraints": {
                    "people_count": [1],
                    "max_energy_score": 0.4,
                    "min_human_complete_score": 0.85,
                    "min_quality_score": 0.65,
                    "expression_any": ["neutral", "cold_face", "quiet_gaze", "relaxed"],
                    "forbid_action": ["dance_apex", "explosive_dance", "jump", "run"],
                },
                "soft_preferences": ["stable_subject", "medium_closeup", "half_body", "gaze_anchor_available"],
            },
            "reveal_slot": {
                "hard_constraints": {
                    "people_count": [1],
                    "min_energy_score": 0.7,
                    "min_human_complete_score": 0.85,
                    "min_quality_score": 0.7,
                    "action_any": ["dance_apex", "pose_hit", "hair_whip_turn", "body_extension_peak"],
                },
                "soft_preferences": ["direct_gaze", "closeup", "medium_closeup", "stage_lighting"],
            },
            "bridge_matching": {
                "mode": "identity_preserving_contrast",
                "hard_gates": ["same_identity_when_embedding_available", "human_complete", "quality_pass"],
                "weights": {
                    "energy_contrast": 0.30,
                    "color_contrast": 0.25,
                    "expression_contrast": 0.20,
                    "gaze_continuity": 0.15,
                    "composition_continuity": 0.10,
                },
                "endpoint_rule": "compare_setup_tail_with_reveal_head",
                "outputs": ["contrast_score", "continuity_score", "transition_score", "score_breakdown", "pending_features"],
            },
            "storage_contract": {
                "structured_store": "postgresql_or_local_adapter",
                "vector_store": "qdrant_or_local_adapter",
                "query_order": ["structured_filter", "vector_subgraph_search"],
                "never_store_vector_without": ["frame_id", "timestamp_ms", "preview_url", "model_version"],
            },
            "hyperframes_contract": {
                "responsibility": ["single_a_to_b_bridge", "visual_layer_composition", "independent_bgm_track", "final_render"],
                "not_responsible_for": ["material_understanding", "candidate_filtering", "identity_decision", "anchor_pair_search"],
                "input": ["selected_segments", "media_in_out", "source_role", "bridge_match", "bridge_time", "bridge_duration", "bgm"],
                "scene_policy": {
                    "setup_internal": "hard_cut_on_base_video_track",
                    "reveal_internal": "hard_cut_on_base_video_track",
                    "a_to_b": "exactly_one_zoom_spin_flash",
                    "captions": False,
                    "info_panels": False,
                    "intro_outro_cards": False,
                },
                "composition_rules": [
                    "standalone_root_without_template",
                    "paused_registered_gsap_timeline",
                    "muted_playsinline_video",
                    "separate_audio_element",
                    "finite_deterministic_animation",
                    "no_manual_media_playback",
                    "transition_owns_scene_exit",
                ],
            },
            "implementation_phases": {
                "phase1": ["adaptive_sampling", "structured_labels", "template_hard_filter", "pose_embedding"],
                "phase2": ["identity_embedding", "composition_embedding", "color_embedding", "bridge_endpoint_match"],
                "phase3": ["clip_segment_aggregation", "post_render_rearrangement", "human_feedback_reranking"],
            },
        },
    },
}


def _apply_outfit_switch_product_contract() -> None:
    profile = TEMPLATE_PROFILES.get("high_energy_outfit_change")
    if not profile:
        return
    constraints = profile.setdefault("hard_numeric_constraints", {})
    constraints.update(
        {
            "source_family_count": [2, 6],
            "recommended_source_family_count": [3, 6],
            "action_group_count": [1, 4],
            "stage_per_action": [2, 4],
            "posture_similarity_threshold": 0.75,
            "posture_similarity_fallback_threshold": 0.6,
            "outfit_diff_threshold": 0.3,
            "min_switch_interval_sec": 2.2,
            "allowed_transitions": ["hard_cut", "flash_white", "flash_black", "whip_flash", "instant_zoom", "snap_zoom"],
            "forbidden_transitions": ["crossfade", "soft_wash", "luma_fade", "long_mask_reveal", "long_soft_dissolve"],
        }
    )
    profile["knowledge_version"] = "idol-stage-outfit-switch.product-skill.v1"
    profile["product_skill_contract"] = {
        "skill_id": "idol_stage_outfit_switch",
        "version": "idol-stage-outfit-switch.product-skill.v1",
        "positioning": "Same-idol stage outfit switch: match pose/action peaks, maximize outfit difference, switch on beat, preserve motion continuity.",
        "upstream_required_labels": ["human_skeleton", "skeleton_vector", "outfit_feature", "outfit_signature", "motion_peak", "motion_direction_vector"],
        "structured_annotation": {
            "task": "full_frame_struct_annotation",
            "schema": "codex.full_frame_struct_annotation.v1",
            "sample_strategy": "all_frame",
            "annotation_modules": ["human_skeleton", "outfit_feature", "motion_peak"],
            "threshold_filter": {
                "keypoint_avg_score_min": 0.6,
                "occlusion_max": 0.45,
            },
            "frame_schema": {
                "identity": ["clip_id", "timestamp", "frame_index", "main_idol_face_hash", "confidence_global"],
                "human_skeleton": ["keypoints_2d", "keypoint_score_avg", "skeleton_vector", "human_roi_ratio", "occlusion_ratio"],
                "outfit_feature": ["main_color_hsv", "color_embedding", "shape_embedding", "accessory_embedding", "hair_feature", "outfit_signature"],
                "motion_peak": ["is_motion_peak", "motion_amplitude", "motion_direction_vector", "peak_type", "frame_range_peak_window"],
                "quality": ["quality_tag", "filter_score"],
            },
            "planner_consumption": [
                "filter invalid skeleton, occluded frames, and extreme long shots",
                "select motion_peak frames as switch candidates",
                "compute pose_similarity by cosine(skeleton_vector_a, skeleton_vector_b)",
                "compute outfit_diff_score from outfit_signature/color/vector distance",
                "score candidate switch pairs and build timeline",
            ],
        },
        "material_filter": {
            "hard_constraints": {
                "min_source_families": 2,
                "recommended_source_families": [3, 6],
                "same_identity_face_similarity_gte": 0.85,
                "face_visible_ratio_gte": 0.7,
                "person_area_ratio_gte": 0.25,
                "face_blur_score_gte": 0.6,
                "occlusion_ratio_lte": 0.4,
            },
            "blocked_assets": ["static_wide_empty_stage", "audience_shot", "background_only", "extreme_long_shot", "severe_face_blur", "heavy_face_occlusion"],
            "codex_call": {
                "task": "full_frame_struct_annotation",
                "annotation_modules": ["human_skeleton", "outfit_feature", "motion_peak"],
                "output_format": "frame_sequence_json",
                "threshold_filter": {"keypoint_avg_score_min": 0.6, "occlusion_max": 0.45},
            },
        },
        "pose_matching": {
            "excellent_pose_similarity_gte": 0.75,
            "usable_pose_similarity_gte": 0.6,
            "reject_pose_similarity_lt": 0.6,
            "peak_frame_window": [-3, 3],
            "motion_vector_conflict": "downweight_or_reject",
            "codex_call": {"task": "pose_matching", "output": ["peak_frame_list", "pose_similarity_matrix", "motion_vector"]},
        },
        "outfit_difference": {
            "outfit_diff_score_gte": 0.3,
            "features": ["clothing_hsv_distance", "silhouette_type", "accessory_presence", "stage_lighting_background", "hair_makeup_style"],
            "business_rule": "Pose should match while outfit/stage styling changes visibly.",
            "codex_call": {"task": "outfit_feature_extract", "output": ["outfit_diff_score", "outfit_signature", "outfit_color"]},
        },
        "switch_point_rules": {
            "preferred": ["strong_downbeat", "dance_pose_hit", "action_peak_frame", "large_body_occlusion", "turn_back_or_hand_cover"],
            "forbidden": ["slow_walk", "static_face_closeup", "slow_pan_without_action_peak"],
            "frame_alignment_tolerance": 3,
        },
        "candidate_scoring_formula": {
            "total": "pose_similarity*40 + outfit_diff_score*25 + subject_integral_score*20 + composition_consist_score*15",
            "excellent_gte": 75,
            "backup_gte": 60,
            "reject_lt": 60,
        },
        "transition_policy": {
            "hard_cut": "pose_similarity>=0.7",
            "flash_white": "strong_downbeat_and_high_energy_switch; duration=0.2",
            "flash_black": "turn_back_or_dark_pose_bridge",
            "push_pull_bridge": "same_direction_camera_motion_and_close_composition",
            "whip_blur": "high_energy_fast_switch_only",
            "fallback": ["hard_cut_for_good_match", "short_flash_for_medium_match", "soft_black_white_for_poor_match"],
        },
        "timeline_structure": [
            {"section": "opening_setup", "range_sec": [0, 4], "rule": "establish first outfit, no immediate switch"},
            {"section": "first_switch", "range_sec": [4, 8], "rule": "first excellent switch point"},
            {"section": "climax_switches", "range_sec": [8, 16], "rule": "2-3 high-difference outfit switches"},
            {"section": "ending_memory", "range_sec": [16, 22], "rule": "final outfit pose hold 0.5-1.0s, no new switch"},
        ],
        "fallback_strategy": {
            "pose_insufficient": ["lower_pose_threshold_to_0_6", "use_short_flash_to_cover_gap", "fallback_to_god_face_beat_if_still_insufficient"],
            "outfit_difference_insufficient": ["reduce_switch_count", "increase_zoom_or_luminance_difference", "avoid_dense_switching"],
            "only_two_sources": ["single_switch_only", "extend_before_after_segments", "disable_climax_multi_switch"],
            "quality_or_body_incomplete": ["remove_wide_or_occluded_clips", "reduce_total_switches"],
        },
        "harness_scoring_system": {
            "version": "idol-stage-outfit-switch.harness.v1",
            "dimensions": {
                "action_match_score": {"points": 25, "rule": "pose similarity and motion vector continuity at switch points"},
                "outfit_difference_score": {"points": 20, "rule": "adjacent switch outfits are visually distinct"},
                "beat_transform_alignment": {"points": 20, "rule": "switch points align to downbeats and action peaks"},
                "body_completeness": {"points": 15, "rule": "no severe occlusion, face blur, or extreme long shot at switch"},
                "transition_cleanliness": {"points": 10, "rule": "no long flashy transition abuse"},
                "source_diversity": {"points": 10, "rule": "uses multiple stage sources without single-source repetition"},
                "frame_annotation_quality": {"points": 15, "rule": "skeleton recall, motion peak coverage, outfit clustering, and bad-frame detection are usable"},
            },
            "rating": {"S": [90, 100], "A": [70, 89], "B": [50, 69], "C": [0, 49]},
        },
    }


_apply_outfit_switch_product_contract()


ALIASES = {
    "divine_beat": "god_face_beat",
    "korean_cool_white": "korean_cold_white",
    "cinematic": "cinema_mood",
    "beat_flash_beauty": "god_face_beat",
    "cool_white_beauty_hold": "korean_cold_white",
    "slow_mood_beauty": "cinema_mood",
    "sweet_intro_hold": "sweet",
    "stage": "high_energy_outfit_change",
    "stage_beat_cut": "high_energy_outfit_change",
    "monochrome_to_color_beauty": "monochrome_beauty_reveal",
    "contrast_two_video": "contrast_special",
}


def template_profile_for(name_or_profile: str | None) -> dict[str, Any] | None:
    if not name_or_profile:
        return None
    key = ALIASES.get(name_or_profile, name_or_profile)
    profile = TEMPLATE_PROFILES.get(key)
    return deepcopy(profile) if profile else None


def apply_template_profile(style: dict[str, Any], template_name: str | None = None) -> dict[str, Any]:
    result = dict(style)
    profile = template_profile_for(template_name or result.get("template") or result.get("edit_profile"))
    if not profile:
        return result
    camera = profile["camera"]
    transition = profile["transition"]
    shot_range = camera.get("shot_duration_range") or []
    if len(shot_range) == 2:
        result["min_shot_duration"] = float(shot_range[0])
        result["max_shot_duration"] = float(shot_range[1])
        result["avg_shot_duration"] = round((float(shot_range[0]) + float(shot_range[1])) / 2, 2)
    result["template_profile"] = profile
    result["template_profile_id"] = profile["template_id"]
    result["template_profile_name"] = profile["template_name"]
    result["effect_intensity"] = _intensity_from_strength(max(camera.get("strength", 3), transition.get("strength", 3)))
    result["transition_style"] = transition.get("preferred", result.get("transition_style", []))
    result["render_profile"] = profile.get("render", {})
    if profile.get("template_id") == "god_face_beat":
        result["color_grade"] = result["render_profile"].get("filter", "god_face_beat_universal_stage_color_grading")
    result["template_constraints"] = profile.get("constraints", [])
    result["disable_captions"] = True
    result["execution_constraints"] = _execution_constraints(profile, result)
    return result


def template_profile_catalog() -> list[dict[str, Any]]:
    profiles: list[dict[str, Any]] = []
    for template_id in PHASE_ONE_TEMPLATE_IDS:
        profile = TEMPLATE_PROFILES[template_id]
        item = deepcopy(profile)
        item["execution_constraints"] = _execution_constraints(item, {"recommended_duration": None, "cut_density": None})
        profiles.append(item)
    return profiles


def _intensity_from_strength(strength: int | float) -> str:
    if float(strength) >= 8:
        return "strong"
    if float(strength) <= 3:
        return "subtle"
    return "medium"


def _execution_constraints(profile: dict[str, Any], style: dict[str, Any]) -> dict[str, Any]:
    template_id = str(profile.get("template_id") or "")
    camera = profile.get("camera") or {}
    transition = profile.get("transition") or {}
    render = profile.get("render") or {}
    constraints = profile.get("constraints") or []
    visual_layers = _visual_layer_policy(template_id)
    return {
        "template_id": template_id,
        "select_assets": {
            "preferred": _preferred_assets(template_id),
            "avoid": _avoid_assets(template_id),
            "material_fit": profile.get("material_fit") or [],
        },
        "timeline": {
            "cut_density": style.get("cut_density"),
            "shot_duration_range": camera.get("shot_duration_range"),
            "recommended_duration": style.get("recommended_duration"),
            "structure": style.get("structure_template") or _default_structure(template_id),
            "source_policy": style.get("source_policy") or _source_policy(template_id),
        },
        "camera": {
            "mode": camera.get("mode"),
            "strength": camera.get("strength"),
            "motion_blur": bool(camera.get("motion_blur")),
            "subject_lock": camera.get("subject_lock", "face_or_upper_body"),
            "keyframes": camera.get("keyframes") or [],
        },
        "transition": {
            "type": transition.get("type"),
            "duration_range": transition.get("duration_range"),
            "strength": transition.get("strength"),
            "preferred": transition.get("preferred") or [],
            "avoid": transition.get("avoid") or [],
            "allowed": (profile.get("hard_numeric_constraints") or {}).get("allowed_transitions") or transition.get("preferred") or [],
            "forbidden": (profile.get("hard_numeric_constraints") or {}).get("forbidden_transitions") or transition.get("avoid") or [],
            "light_overlay": bool(transition.get("light_overlay")),
        },
        "render": render,
        "hard_numeric_constraints": profile.get("hard_numeric_constraints") or {},
        "asset_weight_rules": profile.get("asset_weight_rules") or [],
        "validation_gates": profile.get("validation_gates") or {},
        "shot_ratio_config": profile.get("shot_ratio_config") or (profile.get("hard_numeric_constraints") or {}).get("shot_ratio_config") or {},
        "slow_motion": {
            "allowed_only_after_turning_points": True,
            "max_consecutive": 2,
            "allowed_subjects": ["face", "upper_body", "pose_hold", "stage_highlight"],
            "forbidden_sections": ["opening", "transition_gap", "wide_running"],
            "speed_ranges": {
                "lyrical_soft": [0.5, 0.7],
                "impact_highlight": [0.3, 0.4],
            },
        },
        "quality_gate_priority": [
            "human_frame_completeness",
            "face_clarity",
            "blur_overexposure_underexposure",
            "style_asset_weighting",
            "shot_duration",
            "transition_whitelist",
            "lighting_color_grade",
        ],
        "human_frame_completeness": {
            "global_rule": GLOBAL_COMPLETENESS_CONSTRAINT,
            "style_profile": STYLE_COMPLETENESS_PROFILES.get(template_id, {
                "human_completeness_strict": True,
                "face_complete_threshold": 0.8,
                "body_complete_threshold": 0.65,
                "allow_partial_face": False,
            }),
        },
        "visual_layers": visual_layers,
        "hard_rules": [
            "human_frame_completeness",
            "disable_captions",
            "do_not_occlude_face",
            "match_timeline_duration_to_bgm_when_audio_duration_exists",
            *constraints,
        ],
        "explainability": {
            "why_this_template": _why_template(template_id),
            "what_it_controls": [
                "asset selection",
                "shot length",
                "camera keyframes",
                "transition family and duration",
                "render/color profile",
                "slow-motion legality",
                "visual packaging layers",
            ],
        },
    }


def _preferred_assets(template_id: str) -> list[str]:
    mapping = {
        "god_face_beat": ["facial_expression_hit", "closeup", "pose_hit", "high_motion_beat"],
        "korean_cold_white": ["pure_white_clothing", "cold_no_smile", "profile", "lonely_back", "soft_motion"],
        "cinema_mood": ["face_close_up", "environment_scene", "full_body_back", "strong_light_shadow"],
        "high_energy_outfit_change": ["multi_stage_same_action", "pose_hit", "same_shot_size", "center_aligned_body", "outfit_contrast"],
        "divine_beat": ["closeup", "face_detail", "pose_hit", "strong_action_peak"],
        "korean_cool_white": ["stable_closeup", "medium_closeup", "clean_background", "soft_motion"],
        "cinematic": ["environment_portrait", "medium_closeup", "wide_context", "slow_motion"],
        "sweet": ["smile", "cute_action", "soft_closeup", "daily_moment"],
        "stage": ["dance_peak", "half_body", "group_center", "beat_hit"],
        "progressive_idol_beauty": ["same_subject_sequence", "age_or_style_contrast", "consistent_face_angle"],
        "monochrome_beauty_reveal": ["center_face", "low_saturation_opening", "clear_reveal_frame"],
        "contrast_special": ["source_a_setup", "source_b_reveal", "before_after_pair", "contrast_bridge_frame"],
    }
    return mapping.get(template_id, ["clear_face", "stable_subject"])


def _avoid_assets(template_id: str) -> list[str]:
    common = ["blurred_face", "face_occluded", "subject_too_small"]
    mapping = {
        "god_face_beat": ["static_soft_shot", "wide_empty", "gentle_plain_smile", "weak_beat_gap"],
        "korean_cold_white": ["big_laugh", "explosive_dance", "impact_pose", "non_white_clothing", "flash"],
        "cinema_mood": ["consecutive_short_cuts", "strobe", "shake_zoom", "cold_white_skin_grade"],
        "high_energy_outfit_change": ["single_stage_only", "crossfade", "soft_transition", "large_camera_move", "same_outfit_repeat", "misaligned_pose"],
        "divine_beat": ["long_static_hold", "weak_beat_gap"],
        "korean_cool_white": ["glitch", "large_flash", "violent_camera"],
        "cinematic": ["overcut", "strobe", "cartoon_transition"],
        "sweet": ["harsh_flash", "high_contrast_danger_mood"],
        "stage": ["slow_empty_gap", "weak_action", "unmatched_beat"],
        "progressive_idol_beauty": ["large_position_jump", "skin_tone_mismatch"],
        "monochrome_beauty_reveal": ["random_color_jump", "busy_transition"],
        "contrast_special": ["single_source_dominance", "no_contrast_between_uploads"],
    }
    return [*common, *mapping.get(template_id, [])]


def _default_structure(template_id: str) -> list[dict[str, Any]]:
    if template_id == "contrast_special":
        return [
            {"section": "setup_a", "range": [0.0, 0.34]},
            {"section": "contrast_bridge", "range": [0.34, 0.46]},
            {"section": "reveal_b", "range": [0.46, 0.84]},
            {"section": "memory_lock", "range": [0.84, 1.0]},
        ]
    if template_id == "monochrome_beauty_reveal":
        return [
            {"section": "atmosphere_setup", "range": [0.0, 0.15]},
            {"section": "clarity_reveal", "range": [0.15, 0.35]},
            {"section": "beauty_hold", "range": [0.35, 0.75]},
            {"section": "memory_freeze", "range": [0.75, 1.0]},
        ]
    return [
        {"section": "opening", "range": [0.0, 0.18]},
        {"section": "build", "range": [0.18, 0.48]},
        {"section": "drop", "range": [0.48, 0.82]},
        {"section": "outro", "range": [0.82, 1.0]},
    ]


def _source_policy(template_id: str) -> dict[str, Any]:
    if template_id == "contrast_special":
        return {
            "requires_source_families": 2,
            "family_a_role": "setup",
            "family_b_role": "reveal",
            "max_family_share": 0.62,
        }
    return {"max_source_share": 0.42, "avoid_consecutive_same_source": True}


def _visual_layer_policy(template_id: str) -> dict[str, Any]:
    common = {
        "captions": False,
        "light_layers": True,
        "info_panel": True,
        "intro_outro": True,
        "complex_css_animation": True,
        "lottie_mount": True,
        "gsap_timeline": True,
        "three_mount": template_id in {"stage", "high_energy_outfit_change", "god_face_beat", "divine_beat", "contrast_special"},
    }
    if template_id in {"progressive_idol_beauty", "contrast_special"}:
        common["split_screen"] = True
        common["before_after_wipe"] = True
    else:
        common["split_screen"] = False
        common["before_after_wipe"] = False
    return common


def _why_template(template_id: str) -> str:
    mapping = {
        "god_face_beat": "hard-gated impact closeup edit; requires 75% high-impact shots, short beat-locked cuts, and flash/zoom transitions only",
        "korean_cold_white": "strict cold-white mood edit; requires white-clothing complete shots, soft slow motion, and forbids flash or aggressive camera",
        "cinema_mood": "retro cinematic narrative edit; enforces long shots plus 40/30/30 face/environment/body balance and BGM-adaptive pacing",
        "high_energy_outfit_change": "same-action outfit-change edit; requires at least 2 stage families, uses single-switch fallback for 2 sources and multi-switch planning for 3-6 sources",
        "divine_beat": "fast closeup beat edit; uses short shots, flash/zoom transitions, and strong face-first selection",
        "korean_cool_white": "stable cool-white portrait edit; uses longer shots, soft transitions, and low camera strength",
        "cinematic": "atmospheric film edit; uses long takes, environment context, masks/fades, and low saturation",
        "sweet": "soft recommendation edit; uses gentle motion, warm/peach render, and low-intensity transitions",
        "stage": "high-energy stage edit; uses dense beat cuts, fast push/whip motion, and high transition strength",
        "progressive_idol_beauty": "progressive comparison edit; uses consistent zoom logic and split-screen/color matching",
        "monochrome_beauty_reveal": "black-white to color reveal; uses stable face center, clarity rise, and reveal-only sparkle",
        "contrast_special": "two-source contrast edit; forces A setup, bridge, B reveal, and source-family balance",
    }
    return mapping.get(template_id, "generic clear-subject edit constraints")
