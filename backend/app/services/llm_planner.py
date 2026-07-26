import json
from collections import defaultdict
from typing import Any

from app.config import settings
from app.models.timeline_schema import TimelinePlan
from app.services.contrast_matcher import rank_contrast_anchor_pairs
from app.services.frame_struct_annotation import build_outfit_switch_groups_from_annotations
from app.services.motion_transition_catalog import build_camera_instruction, build_transition_instruction
from app.services.skill_registry import build_tracks, select_skills


CAPTIONS = ["这一秒入坑", "", "镜头感拉满", "", "神颜名场面", "", "谁懂这一帧", ""]


MAX_CLIP_REUSE_COUNT = 2


def build_local_timeline(
    reference_style: dict,
    candidate_clips: list[dict],
    beats: dict,
    target_duration: int = 30,
) -> dict:
    clips = _ranked_clip_order_for_style(candidate_clips, reference_style)
    if not clips:
        return _enrich_timeline(
            TimelinePlan(target_duration=target_duration, timeline=[]).model_dump(),
            reference_style,
            candidate_clips,
            beats,
        )
    if (reference_style.get("template_profile_id") or reference_style.get("template")) == "god_face_beat":
        god_face_timeline = _build_god_face_beat_timeline(reference_style, clips, beats, target_duration)
        if god_face_timeline:
            return _enrich_timeline(god_face_timeline, reference_style, candidate_clips, beats)
    if (reference_style.get("template_profile_id") or reference_style.get("template")) == "high_energy_outfit_change":
        outfit_timeline = _build_outfit_change_timeline(reference_style, clips, beats, target_duration)
        if outfit_timeline:
            return _enrich_timeline(outfit_timeline, reference_style, candidate_clips, beats)
    if (
        reference_style.get("edit_profile") == "contrast_two_video"
        or (reference_style.get("template_profile_id") or reference_style.get("template")) == "contrast_special"
    ):
        contrast_timeline = _build_contrast_timeline(reference_style, clips, beats, target_duration)
        if contrast_timeline:
            return _enrich_timeline(contrast_timeline, reference_style, candidate_clips, beats)

    hero_clips = _hero_clip_pool(clips)
    beat_times = [0.0, *beats.get("beats", [])]
    strong_beats = [float(b) for b in beats.get("strong_beats", [])]
    avg_len = float(reference_style.get("avg_shot_duration", 1.2) or 1.2)
    min_len = _min_clip_length(reference_style)
    max_len = _max_clip_length(reference_style)
    timeline = []
    current = 0.0
    clip_index = 0
    used_keys: dict[tuple[str, float, float], int] = defaultdict(int)
    recent_sources: list[str] = []
    recent_effects: list[str] = []
    recent_transitions: list[str] = []
    recent_slow_motion_count = 0
    max_items = _max_timeline_items(reference_style, target_duration)

    while current < target_duration and clip_index < len(clips) * 4 and len(timeline) < max_items:
        next_beats = [float(b) for b in beat_times if float(b) > current + min_len]
        role = _timeline_role(current, target_duration)
        music_section = _music_section(current, target_duration, beats)
        strong_candidates = [beat for beat in strong_beats if current + min_len <= beat <= current + max_len]
        if strong_candidates and (music_section == "drop" or role in {"transform_hit", "climax", "ending"}):
            end_at = strong_candidates[0]
        else:
            end_at = next_beats[0] if next_beats else min(target_duration, current + avg_len)
        desired = max(min_len, min(max_len, end_at - current))
        chosen = _choose_clip_for_role(clips, hero_clips, role, clip_index, used_keys, recent_sources, reference_style)
        clip_index += 1
        if _clip_use_count(used_keys, chosen) >= MAX_CLIP_REUSE_COUNT:
            break
        source_duration = max(0.6, float(chosen["end"]) - float(chosen["start"]))
        used = min(desired, source_duration)
        beat_hit = _is_strong_beat(end_at, strong_beats)
        speed = _speed_for_clip(chosen, role, beat_hit, reference_style)
        transition = _transition_for_clip(chosen, reference_style, beat_hit, role, len(timeline), music_section, recent_transitions)
        effect = _effect_for_clip(chosen, role, beat_hit, len(timeline), reference_style, music_section, recent_effects)
        speed, effect, slow_motion = _apply_slow_motion_policy(
            clip=chosen,
            role=role,
            beat_hit=beat_hit,
            music_section=music_section,
            current=current,
            base_speed=speed,
            effect=effect,
            reference_style=reference_style,
            recent_slow_motion_count=recent_slow_motion_count,
        )
        used = min(used, max_len * speed)
        used = max(min(source_duration, min_len * speed), used)
        caption = _caption_for_item(len(timeline), role, reference_style)
        output_duration = used / speed
        visual_change_strength = _visual_change_strength(effect, transition, beat_hit, music_section)
        template_profile = reference_style.get("template_profile")
        camera_instruction = build_camera_instruction(effect, output_duration, len(timeline), template_profile)
        transition_instruction = build_transition_instruction(transition, len(timeline), template_profile) if transition != "hard_cut" and timeline else {}
        timeline.append(
            {
                "source": chosen["source"],
                "start": chosen["start"],
                "end": round(float(chosen["start"]) + used, 2),
                "speed": speed,
                "effect": effect,
                "transition": transition,
                "camera_instruction": camera_instruction,
                "transition_instruction": transition_instruction,
                "slow_motion": slow_motion,
                "caption": caption,
                "beat_align": True,
                "beat_hit": beat_hit,
                "music_section": music_section,
                "output_start": round(current, 3),
                "output_end": round(current + output_duration, 3),
                "visual_change_strength": visual_change_strength,
                "role": role,
                "shot_size": chosen.get("shot_size", "unknown"),
                "subject_position": chosen.get("subject_position", "unknown"),
                "crop_center": chosen.get("crop_center"),
                "subject_frame": chosen.get("subject_frame") or {},
                "subject_fit_mode": _subject_fit_mode(chosen),
                "face_count": int(chosen.get("face_count") or 0),
                "brightness": chosen.get("brightness"),
                "saturation": chosen.get("saturation"),
            }
        )
        _record_clip_use(used_keys, chosen)
        recent_sources = _push_recent(recent_sources, str(chosen["source"]), 3)
        recent_effects = _push_recent(recent_effects, effect, 3)
        recent_transitions = _push_recent(recent_transitions, transition, 3)
        recent_slow_motion_count = recent_slow_motion_count + 1 if slow_motion.get("enabled") else 0
        current += output_duration

    return _enrich_timeline(
        TimelinePlan(
            title="这一秒直接入坑",
            style="饭圈颜值向智能剪辑",
            target_duration=min(target_duration, round(current, 2)),
            color_grade=reference_style.get("color_grade", "cool_white_soft"),
            timeline=timeline,
        ).model_dump(),
        reference_style,
        candidate_clips,
        beats,
    )


def _build_god_face_beat_timeline(
    reference_style: dict,
    clips: list[dict],
    beats: dict,
    target_duration: int,
) -> dict[str, Any] | None:
    if not clips:
        return None
    beat_times = sorted({0.0, *[float(b) for b in beats.get("beats", [])], *[float(b) for b in beats.get("strong_beats", [])]})
    strong_beats = [float(b) for b in beats.get("strong_beats", [])]
    if len(beat_times) < 4:
        beat_times = [round(index * 0.45, 3) for index in range(0, max(24, target_duration * 3))]
    if not strong_beats:
        strong_beats = [beat for index, beat in enumerate(beat_times) if index % 4 == 0 and beat > 0]

    slots = [
        {"name": "opening", "role": "opening_hook", "section": "intro", "max_count": 2, "durations": [(0.3, 0.5, 0.75), (0.5, 0.8, 0.25)]},
        {"name": "build_up", "role": "setup", "section": "build", "max_count": max(2, min(5, int(target_duration * 0.18 / 0.62))), "durations": [(0.5, 0.8, 0.7), (0.3, 0.5, 0.3)]},
        {"name": "drop_climax", "role": "climax", "section": "drop", "max_count": max(4, min(16, int(target_duration * 0.46 / 0.48))), "durations": [(0.3, 0.6, 0.8), (0.6, 0.8, 0.2)]},
        {"name": "outro", "role": "ending", "section": "outro", "max_count": 1, "durations": [(1.0, 1.35, 1.0)]},
    ]

    timeline: list[dict[str, Any]] = []
    current = 0.0
    used_keys: set[tuple[str, float, float]] = set()
    recent_effects: list[str] = []
    recent_transitions: list[str] = []
    template_profile = reference_style.get("template_profile")

    for slot in slots:
        for slot_index in range(int(slot["max_count"])):
            if current >= target_duration:
                break
            is_outro = slot["name"] == "outro"
            duration = _god_face_slot_duration(slot["durations"], slot_index)
            if is_outro:
                duration = min(max(1.0, duration), max(1.0, target_duration - current))
            else:
                next_beat = _god_face_next_timing(current, duration, beat_times, strong_beats, slot["section"])
                duration = max(0.3, min(0.9, next_beat - current))
            chosen = _choose_god_face_clip_for_slot(clips, slot["name"], slot_index, used_keys)
            source_duration = max(0.6, float(chosen["end"]) - float(chosen["start"]))
            used = min(source_duration, duration)
            if is_outro:
                used = min(source_duration, max(1.0, used))
            beat_hit = _is_strong_beat(current + used, strong_beats) or slot["section"] == "drop"
            role = str(slot["role"])
            music_section = str(slot["section"])
            speed = 1.0 if is_outro else _speed_for_clip(chosen, role, beat_hit, reference_style)
            effect = _god_face_slot_effect(slot["name"], beat_hit, slot_index, recent_effects)
            transition = _god_face_slot_transition(slot["name"], beat_hit, len(timeline), recent_transitions)
            output_duration = used / speed
            camera_instruction = build_camera_instruction(effect, output_duration, len(timeline), template_profile)
            transition_instruction = build_transition_instruction(transition, len(timeline), template_profile) if transition != "hard_cut" and timeline else {}
            timeline.append(
                {
                    "source": chosen["source"],
                    "start": chosen["start"],
                    "end": round(float(chosen["start"]) + used, 2),
                    "speed": speed,
                    "effect": effect,
                    "transition": transition,
                    "camera_instruction": camera_instruction,
                    "transition_instruction": transition_instruction,
                    "slow_motion": _slow_motion_meta(False, "god_face_slot_planner_prefers_clean_beat_cut"),
                    "caption": "",
                    "beat_align": True,
                    "beat_hit": beat_hit,
                    "music_section": music_section,
                    "output_start": round(current, 3),
                    "output_end": round(current + output_duration, 3),
                    "visual_change_strength": _visual_change_strength(effect, transition, beat_hit, music_section),
                    "role": role,
                    "slot": slot["name"],
                    "slot_score": round(_god_face_slot_clip_score(chosen, slot["name"]), 2),
                    "shot_size": chosen.get("shot_size", "unknown"),
                    "subject_position": chosen.get("subject_position", "unknown"),
                    "crop_center": chosen.get("crop_center"),
                    "subject_frame": chosen.get("subject_frame") or {},
                    "subject_fit_mode": _subject_fit_mode(chosen),
                    "face_count": int(chosen.get("face_count") or 0),
                    "brightness": chosen.get("brightness"),
                    "saturation": chosen.get("saturation"),
                }
            )
            used_keys.add(_clip_key(chosen))
            recent_effects = _push_recent(recent_effects, effect, 3)
            recent_transitions = _push_recent(recent_transitions, transition, 3)
            current += output_duration
            if current >= target_duration:
                break

    return TimelinePlan(
        title="神颜卡点",
        style="god_face_beat_slot_scored_edit",
        target_duration=min(target_duration, round(current, 2)),
        color_grade=reference_style.get("color_grade", "god_face_beat_universal_stage_color_grading"),
        timeline=timeline,
    ).model_dump()


def repair_god_face_timeline(
    timeline: dict[str, Any],
    candidate_clips: list[dict],
    beats: dict,
    target_duration: int | float,
) -> dict[str, Any]:
    template_id = str((timeline.get("template_profile") or {}).get("template_id") or (timeline.get("style_fingerprint") or {}).get("template_profile_id") or "")
    if template_id != "god_face_beat" and timeline.get("style") != "god_face_beat_slot_scored_edit":
        return timeline
    repaired = dict(timeline)
    items = [dict(item) for item in repaired.get("timeline", []) or []]
    if not items:
        return repaired

    actions: list[str] = []
    forbidden_transitions = {"crossfade", "soft_wash", "luma_fade", "fade", "fade_in_out", "slow_wipe"}
    for item in items:
        if str(item.get("transition") or "") in forbidden_transitions:
            item["transition"] = "hard_cut"
            item["transition_instruction"] = {}
            actions.append("replace_forbidden_soft_transition")

    drop_items = _god_face_items_by_slot_or_range(items, "drop_climax", 0.4, 0.86)
    close_ratio = _god_face_item_shot_ratio(drop_items, {"closeup", "medium_closeup"})
    if drop_items and close_ratio < 0.6:
        replacements = _god_face_replacement_pool(candidate_clips, {"closeup", "medium_closeup"})
        used = {_clip_key(item) for item in items}
        for item in drop_items:
            if item.get("shot_size") in {"closeup", "medium_closeup"}:
                continue
            replacement = _next_repair_clip(replacements, used)
            if not replacement:
                break
            _copy_clip_identity(item, replacement)
            item["slot_score"] = round(_god_face_slot_clip_score(replacement, "drop_climax"), 2)
            used.add(_clip_key(replacement))
            actions.append("replace_drop_wide_shot_with_closeup")

    strong_beats = [float(value) for value in beats.get("strong_beats", [])]
    if len(strong_beats) < 2:
        for item in drop_items:
            if item.get("effect") in {"zoom_punch", "snap_zoom", "beat_shake", "whip_push"}:
                item["effect"] = "slow_zoom_in"
                item["camera_instruction"] = build_camera_instruction("slow_zoom_in", _timeline_item_output_duration(item), len(items), repaired.get("template_profile"))
                item["visual_change_strength"] = _visual_change_strength("slow_zoom_in", str(item.get("transition") or "hard_cut"), False, "build")
                actions.append("weaken_pulse_zoom_for_weak_bgm")

    outro_items = _god_face_items_by_slot_or_range(items, "outro", 0.86, 1.0)
    last = outro_items[-1] if outro_items else items[-1]
    if _timeline_item_output_duration(last) < 1.0 or last.get("shot_size") not in {"closeup", "medium_closeup", "half_body"}:
        replacement = _next_repair_clip(_god_face_replacement_pool(candidate_clips, {"closeup", "medium_closeup", "half_body"}, prefer_static=True), set())
        if replacement:
            _copy_clip_identity(last, replacement)
        start = float(last.get("output_start") or max(0.0, float(target_duration) - 1.15))
        last["end"] = round(float(last.get("start", 0)) + min(max(1.0, float(last.get("end", 0)) - float(last.get("start", 0))), 1.35), 2)
        last["speed"] = 1.0
        last["effect"] = "beauty_freeze"
        last["transition"] = "hard_cut"
        last["transition_instruction"] = {}
        last["slot"] = "outro"
        last["role"] = "ending"
        last["music_section"] = "outro"
        last["output_start"] = round(start, 3)
        last["output_end"] = round(start + max(1.0, _timeline_item_output_duration(last)), 3)
        last["camera_instruction"] = build_camera_instruction("beauty_freeze", _timeline_item_output_duration(last), len(items), repaired.get("template_profile"))
        actions.append("force_clean_outro_memory_frame")

    repaired["timeline"] = _reflow_output_times(items)
    repaired["color_grade"] = repaired.get("color_grade") or "god_face_beat_universal_stage_color_grading"
    if actions:
        repaired["auto_repair"] = {
            "template_id": "god_face_beat",
            "status": "applied",
            "actions": _unique(actions),
            "strategy": "god_face_failure_repair_mvp",
        }
    else:
        repaired["auto_repair"] = {"template_id": "god_face_beat", "status": "not_needed", "actions": []}
    return repaired


def _god_face_items_by_slot_or_range(items: list[dict[str, Any]], slot: str, start_ratio: float, end_ratio: float) -> list[dict[str, Any]]:
    by_slot = [item for item in items if item.get("slot") == slot]
    if by_slot:
        return by_slot
    total = max((float(item.get("output_end") or 0) for item in items), default=0.0)
    if total <= 0:
        return []
    start_at = total * start_ratio
    end_at = total * end_ratio
    return [
        item
        for item in items
        if start_at <= (float(item.get("output_start") or 0) + float(item.get("output_end") or 0)) / 2 < end_at
    ]


def _god_face_item_shot_ratio(items: list[dict[str, Any]], shot_sizes: set[str]) -> float:
    if not items:
        return 0.0
    return sum(1 for item in items if item.get("shot_size") in shot_sizes) / len(items)


def _god_face_replacement_pool(candidate_clips: list[dict], shot_sizes: set[str], prefer_static: bool = False) -> list[dict]:
    pool = [clip for clip in candidate_clips if clip.get("shot_size") in shot_sizes and clip.get("recommended_usage") != "fallback" and bool(clip.get("human_frame_complete", True))]
    if prefer_static:
        pool = sorted(pool, key=lambda clip: (_god_face_action_score(clip, "outro"), _god_face_slot_clip_score(clip, "outro")), reverse=True)
    else:
        pool = sorted(pool, key=lambda clip: _god_face_slot_clip_score(clip, "drop_climax"), reverse=True)
    return pool


def _next_repair_clip(pool: list[dict], used: set[tuple[str, float, float]]) -> dict | None:
    for clip in pool:
        if _clip_key(clip) not in used:
            return clip
    return pool[0] if pool else None


def _copy_clip_identity(item: dict[str, Any], clip: dict[str, Any]) -> None:
    source_duration = max(0.6, float(clip.get("end", 0)) - float(clip.get("start", 0)))
    desired_duration = max(0.3, _timeline_item_output_duration(item))
    used = min(source_duration, desired_duration)
    item["source"] = clip.get("source")
    item["start"] = clip.get("start", 0)
    item["end"] = round(float(clip.get("start", 0)) + used, 2)
    item["shot_size"] = clip.get("shot_size", "unknown")
    item["subject_position"] = clip.get("subject_position", "unknown")
    item["crop_center"] = clip.get("crop_center")
    item["subject_frame"] = clip.get("subject_frame") or {}
    item["subject_fit_mode"] = _subject_fit_mode(clip)
    item["face_count"] = int(clip.get("face_count") or 0)
    item["brightness"] = clip.get("brightness")
    item["saturation"] = clip.get("saturation")


def _reflow_output_times(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    current = 0.0
    for item in items:
        duration = _timeline_item_output_duration(item)
        item["output_start"] = round(current, 3)
        item["output_end"] = round(current + duration, 3)
        current += duration
    return items


def _timeline_item_output_duration(item: dict[str, Any]) -> float:
    if item.get("output_start") is not None and item.get("output_end") is not None:
        try:
            return max(0.05, float(item["output_end"]) - float(item["output_start"]))
        except (TypeError, ValueError):
            pass
    try:
        source_duration = max(0.05, float(item.get("end", 0)) - float(item.get("start", 0)))
        speed = max(0.2, float(item.get("speed", 1.0) or 1.0))
        return source_duration / speed
    except (TypeError, ValueError):
        return 0.5


def _unique(items: list[str]) -> list[str]:
    values: list[str] = []
    for item in items:
        if item not in values:
            values.append(item)
    return values


def _source_balanced_order(candidate_clips: list[dict]) -> list[dict]:
    by_source: dict[str, list[dict]] = defaultdict(list)
    for clip in candidate_clips:
        by_source[str(clip.get("source"))].append(clip)
    for source in by_source:
        by_source[source] = sorted(by_source[source], key=lambda c: c.get("highlight_score", 0), reverse=True)

    ordered_sources = sorted(by_source)
    ordered: list[dict] = []
    while any(by_source.values()):
        for source in ordered_sources:
            if by_source[source]:
                ordered.append(by_source[source].pop(0))
    return ordered


def _god_face_slot_duration(distribution: list[tuple[float, float, float]], index: int) -> float:
    if not distribution:
        return 0.55
    # Deterministic weighted cycling keeps renders reproducible while honoring the preferred ranges.
    expanded: list[tuple[float, float]] = []
    for low, high, weight in distribution:
        expanded.extend([(low, high)] * max(1, int(round(weight * 10))))
    low, high = expanded[index % len(expanded)]
    return round((low + high) / 2, 3)


def _god_face_next_timing(
    current: float,
    fallback_duration: float,
    beat_times: list[float],
    strong_beats: list[float],
    section: str,
) -> float:
    min_gap = 0.28 if section == "drop" else 0.42
    max_gap = 0.82 if section == "drop" else 0.9
    candidates = strong_beats if section == "drop" else beat_times
    for beat in candidates:
        gap = beat - current
        if min_gap <= gap <= max_gap:
            return beat
    return current + fallback_duration


def _choose_god_face_clip_for_slot(
    clips: list[dict],
    slot: str,
    offset: int,
    used_keys: set[tuple[str, float, float]],
) -> dict:
    legal = [clip for clip in clips if _god_face_slot_legal(clip, slot)]
    pool = legal or clips
    ranked = sorted(pool, key=lambda clip: _god_face_slot_clip_score(clip, slot), reverse=True)
    for index in range(len(ranked)):
        clip = ranked[(offset + index) % len(ranked)]
        if _clip_key(clip) not in used_keys:
            return clip
    return ranked[offset % len(ranked)]


def _god_face_slot_legal(clip: dict, slot: str) -> bool:
    if not bool(clip.get("human_frame_complete", True)):
        return False
    shot = str(clip.get("shot_size") or "")
    usage = str(clip.get("recommended_usage") or "")
    expression_tags = _god_face_expression_tags(clip)
    motion = str(clip.get("motion_energy") or "")
    if "mistake_frame" in expression_tags:
        return False
    if slot == "opening":
        return shot in {"closeup", "medium_closeup"} and not (expression_tags & {"burst_expression", "dance_apex", "pose_hit"}) and usage not in {"fallback"}
    if slot == "build_up":
        return shot in {"closeup", "medium_closeup", "half_body"} and not (expression_tags & {"burst_expression", "dance_apex"}) and usage not in {"fallback"}
    if slot == "drop_climax":
        return shot in {"closeup", "medium_closeup", "half_body"} and usage not in {"fallback"} and motion != "low"
    if slot == "outro":
        return shot in {"closeup", "medium_closeup", "half_body"} and motion in {"low", "medium", "unknown"} and usage not in {"fallback"}
    return True


def _god_face_slot_clip_score(clip: dict, slot: str) -> float:
    expression = _god_face_expression_score(clip, slot)
    face = _god_face_face_complete_score(clip)
    shot = _god_face_shot_match_score(clip, slot)
    action = _god_face_action_score(clip, slot)
    quality = _god_face_quality_score(clip)
    center = _god_face_center_score(clip)
    return expression * 35 + face * 20 + shot * 15 + action * 15 + quality * 10 + center * 5


def _god_face_expression_tags(clip: dict) -> set[str]:
    tags = set(str(value) for value in (clip.get("expression_tags") or []) if value)
    tags.update(str(value) for value in (clip.get("visual_tags") or []) if value)
    usage = str(clip.get("recommended_usage") or "")
    if usage == "beauty_hold":
        tags.add("neutral_stare")
    if usage == "beat_cut":
        tags.add("burst_expression")
    return tags


def _god_face_expression_score(clip: dict, slot: str) -> float:
    tags = _god_face_expression_tags(clip)
    semantic = min(1.0, float(clip.get("expression_score") or clip.get("beauty_impact_score") or 0) / 10)
    if slot == "opening":
        base = 1.0 if tags & {"cold_face", "neutral_stare", "look_back", "cold_stare"} else 0.62
        if tags & {"burst_expression", "dance_apex", "pose_hit"}:
            base -= 0.45
    elif slot == "build_up":
        base = 1.0 if tags & {"raised_eyebrow", "micro_expression_change", "head_turn", "raise_hand"} else 0.58
        if tags & {"burst_expression", "dance_apex"}:
            base -= 0.38
    elif slot == "drop_climax":
        base = 1.0 if tags & {"burst_expression", "dance_apex", "pose_hit", "raised_eyebrow", "hair_whip_turn"} else 0.58
    else:
        base = 1.0 if tags & {"cold_face", "neutral_stare", "static_pose", "beauty_hold"} else 0.64
    return max(0.0, min(1.0, base * 0.75 + semantic * 0.25))


def _god_face_face_complete_score(clip: dict) -> float:
    frame = clip.get("subject_frame") or {}
    value = clip.get("face_complete_score") or frame.get("face_complete_score")
    if value is not None:
        try:
            return max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            pass
    face_ratio = min(1.0, float(clip.get("face_ratio") or 0) / 0.18)
    return max(0.35, min(1.0, face_ratio))


def _god_face_shot_match_score(clip: dict, slot: str) -> float:
    shot = str(clip.get("shot_size") or "")
    if slot in {"opening", "outro"}:
        return 1.0 if shot == "closeup" else 0.86 if shot == "medium_closeup" else 0.45 if shot == "half_body" else 0.05
    if slot == "drop_climax":
        return 1.0 if shot in {"closeup", "medium_closeup"} else 0.72 if shot == "half_body" else 0.05
    return 1.0 if shot in {"medium_closeup", "half_body", "closeup"} else 0.2


def _god_face_action_score(clip: dict, slot: str) -> float:
    tags = _god_face_expression_tags(clip)
    motion = str(clip.get("motion_energy") or "")
    usage = str(clip.get("recommended_usage") or "")
    if slot == "drop_climax":
        if tags & {"dance_apex", "gesture_hit", "pose_hit", "hair_whip_turn"} or usage == "beat_cut":
            return 1.0
        return 0.75 if motion == "high" else 0.42
    if slot == "build_up":
        if tags & {"head_turn", "raise_hand", "raised_eyebrow"}:
            return 1.0
        return 0.68 if motion in {"medium", "low"} else 0.35
    if slot == "outro":
        return 1.0 if motion in {"low", "unknown"} or usage == "beauty_hold" else 0.42
    return 0.75 if motion in {"low", "medium", "unknown"} else 0.45


def _god_face_quality_score(clip: dict) -> float:
    sharpness = min(1.0, float(clip.get("sharpness_score") or 0) / 10)
    highlight = min(1.0, float(clip.get("highlight_score") or 0) / 10)
    atmosphere = min(1.0, float(clip.get("atmosphere_score") or 0) / 10)
    return max(0.0, min(1.0, sharpness * 0.45 + highlight * 0.35 + atmosphere * 0.2))


def _god_face_center_score(clip: dict) -> float:
    position = str(clip.get("subject_position") or "")
    composition = min(1.0, float(clip.get("composition_score") or 0) / 10)
    if position in {"center", "near_center", "upper_center"}:
        return max(0.82, composition)
    return composition * 0.75


def _god_face_slot_effect(slot: str, beat_hit: bool, index: int, recent_effects: list[str]) -> str:
    if slot == "opening":
        return _avoid_recent(["slow_zoom_in", "soft_glow"], recent_effects)
    if slot == "build_up":
        return _avoid_recent(["slow_zoom_in", "drift_zoom", "soft_glow"], recent_effects)
    if slot == "drop_climax":
        return _avoid_recent(["zoom_punch", "snap_zoom", "beat_shake", "whip_push"], recent_effects) if beat_hit else _avoid_recent(["zoom_punch", "snap_zoom"], recent_effects)
    return _avoid_recent(["beauty_freeze", "slow_zoom_in", "soft_glow"], recent_effects)


def _god_face_slot_transition(slot: str, beat_hit: bool, index: int, recent_transitions: list[str]) -> str:
    if index == 0:
        return "hard_cut"
    if slot == "drop_climax" and beat_hit:
        return _avoid_recent(["flash_white", "zoom_burst", "whip_flash", "shake_zoom"], recent_transitions)
    return "hard_cut"


def _build_outfit_change_timeline(
    reference_style: dict,
    clips: list[dict],
    beats: dict,
    target_duration: int,
) -> dict[str, Any] | None:
    groups = _outfit_action_groups(clips)
    if len(groups) < 1:
        return None

    beat_times = [0.0, *[float(b) for b in beats.get("strong_beats") or beats.get("beats") or []]]
    if len(beat_times) < 4:
        beat_times = [round(index * 0.4, 3) for index in range(0, max(24, target_duration * 3))]

    timeline: list[dict[str, Any]] = []
    current = 0.0
    template_profile = reference_style.get("template_profile")
    available_families = len({_source_family(str(clip.get("source"))) for clip in clips if clip.get("source")})
    max_groups = 1 if available_families <= 2 else 4
    selected_groups = groups[:max_groups]

    for group_index, group in enumerate(selected_groups):
        group_clips = group["clips"][:4]
        if len(group_clips) < 2:
            continue
        shot_duration = min(4.5, max(1.15, target_duration * 0.42)) if available_families <= 2 else 0.82 if group_index < 2 else 0.72
        shot_duration = min(4.5 if available_families <= 2 else 1.4, max(0.6, shot_duration))
        for stage_index, clip in enumerate(group_clips):
            if current >= target_duration:
                break
            next_beat = _next_beat_after(beat_times, current, shot_duration)
            duration = min(shot_duration, max(0.6, next_beat - current if next_beat > current else shot_duration))
            source_duration = max(0.2, float(clip["end"]) - float(clip["start"]))
            used = min(duration, source_duration, 4.5 if available_families <= 2 else 1.4)
            pose_similarity = float(clip.get("pose_similarity") or group.get("posture_similarity_proxy") or 0.75)
            outfit_diff = float(clip.get("outfit_diff_score") or group.get("outfit_diff_proxy") or _outfit_diff_proxy(clip, group_clips[stage_index - 1] if stage_index > 0 else None))
            switch_score = float(clip.get("switch_candidate_score") or group.get("switch_candidate_score") or _outfit_switch_score(pose_similarity, outfit_diff, clip))
            transition = _outfit_switch_transition(
                pose_similarity=pose_similarity,
                switch_score=switch_score,
                is_first=not timeline,
                stage_index=stage_index,
                group_index=group_index,
                selected_group_count=len(selected_groups),
            )
            effect = "micro_align"
            output_duration = used
            timeline.append(
                {
                    "source": clip["source"],
                    "source_family": _source_family(str(clip.get("source"))),
                    "start": clip["start"],
                    "end": round(float(clip["start"]) + used, 2),
                    "speed": 1.0,
                    "effect": effect,
                    "transition": transition,
                    "camera_instruction": build_camera_instruction(effect, output_duration, len(timeline), template_profile),
                    "transition_instruction": build_transition_instruction(transition, len(timeline), template_profile) if transition != "hard_cut" and timeline else {},
                    "slow_motion": _slow_motion_meta(False, "outfit_change_forbids_slow_motion"),
                    "caption": "",
                    "beat_align": True,
                    "beat_hit": True,
                    "music_section": "drop" if group_index >= 2 else "build",
                    "output_start": round(current, 3),
                    "output_end": round(current + output_duration, 3),
                    "visual_change_strength": 0.72,
                    "role": "outfit_change_anchor",
                    "shot_size": clip.get("shot_size", "unknown"),
                    "subject_position": clip.get("subject_position", "unknown"),
                    "crop_center": clip.get("crop_center"),
                    "subject_frame": clip.get("subject_frame") or {},
                    "subject_fit_mode": _subject_fit_mode(clip),
                    "face_count": int(clip.get("face_count") or 0),
                    "brightness": clip.get("brightness"),
                    "saturation": clip.get("saturation"),
                    "outfit_change": {
                        "group_id": group_index + 1,
                        "action_name": group["action_name"],
                        "stage_index": stage_index + 1,
                        "anchor_frame": clip.get("start"),
                        "alignment_proxy": group["alignment_proxy"],
                        "pose_similarity": round(pose_similarity, 3),
                        "outfit_diff_score": round(outfit_diff, 3),
                        "switch_candidate_score": round(switch_score, 2),
                        "switch_quality": "excellent" if switch_score >= 75 else "backup" if switch_score >= 60 else "weak",
                        "degraded_single_switch": available_families <= 2,
                        "crop_scale": 1.02,
                        "position_offset": _alignment_offset(clip),
                        "annotation_driven": bool(group.get("annotation_driven") or clip.get("frame_annotation")),
                        "frame_index": clip.get("frame_index"),
                        "peak_type": ((clip.get("frame_annotation") or {}).get("motion_peak") or {}).get("peak_type"),
                    },
                }
            )
            current += output_duration
        current = min(float(target_duration), current + (2.2 if available_families > 2 else 0.6))

    if timeline and current < float(target_duration) - 0.05:
        timeline, current = _extend_outfit_timeline_to_target(timeline, clips, current, float(target_duration), template_profile)

    return TimelinePlan(
        title="高能舞台·卡点变装",
        style="same-action multi-stage outfit change",
        target_duration=min(target_duration, round(current, 2)),
        color_grade=reference_style.get("color_grade", "stage_outfit_change_unify"),
        timeline=timeline,
    ).model_dump()


def _extend_outfit_timeline_to_target(
    timeline: list[dict[str, Any]],
    clips: list[dict],
    current: float,
    target_duration: float,
    template_profile: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], float]:
    if not timeline or current >= target_duration:
        return timeline, current

    last = timeline[-1]
    last_family = str(last.get("source_family") or _source_family(str(last.get("source") or "")))
    filler_pool = [
        clip
        for clip in clips
        if _source_family(str(clip.get("source"))) == last_family and bool(clip.get("human_frame_complete", True))
    ] or [clip for clip in clips if bool(clip.get("human_frame_complete", True))]
    filler_pool = sorted(filler_pool, key=_template_outfit_score, reverse=True)
    if not filler_pool:
        last["output_end"] = round(target_duration, 3)
        return timeline, target_duration

    use_counts: dict[tuple[str, float, float], int] = defaultdict(int)
    for item in timeline:
        _record_clip_use(use_counts, item)

    repeat_index = 0
    while current < target_duration - 0.05 and repeat_index < 24:
        remaining = target_duration - current
        if remaining < 0.35:
            last["output_end"] = round(target_duration, 3)
            current = target_duration
            break
        available_pool = [clip for clip in filler_pool if _clip_use_count(use_counts, clip) < MAX_CLIP_REUSE_COUNT]
        if not available_pool:
            last["output_end"] = round(target_duration, 3)
            current = target_duration
            break
        clip = available_pool[repeat_index % len(available_pool)]
        source_duration = max(0.35, float(clip.get("end", 0)) - float(clip.get("start", 0)))
        used = min(source_duration, remaining, 1.6 if remaining > 1.6 else remaining)
        effect = "slow_zoom_in" if remaining >= 0.8 else "beauty_freeze"
        item = {
            "source": clip["source"],
            "source_family": _source_family(str(clip.get("source"))),
            "start": clip.get("start", 0),
            "end": round(float(clip.get("start", 0)) + used, 2),
            "speed": 1.0,
            "effect": effect,
            "transition": "hard_cut",
            "camera_instruction": build_camera_instruction(effect, used, len(timeline), template_profile),
            "transition_instruction": {},
            "slow_motion": _slow_motion_meta(False, "outfit_change_memory_fill"),
            "caption": "",
            "beat_align": False,
            "beat_hit": False,
            "music_section": "outro",
            "output_start": round(current, 3),
            "output_end": round(current + used, 3),
            "visual_change_strength": 0.28,
            "role": "ending_memory_fill",
            "shot_size": clip.get("shot_size", "unknown"),
            "subject_position": clip.get("subject_position", "unknown"),
            "crop_center": clip.get("crop_center"),
            "subject_frame": clip.get("subject_frame") or {},
            "subject_fit_mode": _subject_fit_mode(clip),
            "face_count": int(clip.get("face_count") or 0),
            "brightness": clip.get("brightness"),
            "saturation": clip.get("saturation"),
            "outfit_change": {
                "group_id": last.get("outfit_change", {}).get("group_id", 1),
                "action_name": "ending_memory",
                "stage_index": int(last.get("outfit_change", {}).get("stage_index") or 1),
                "pose_similarity": float(last.get("outfit_change", {}).get("pose_similarity") or 0.75),
                "outfit_diff_score": float(last.get("outfit_change", {}).get("outfit_diff_score") or 0.3),
                "switch_candidate_score": float(last.get("outfit_change", {}).get("switch_candidate_score") or 60),
                "switch_quality": "memory_fill",
                "repeated_fill": repeat_index > 0,
                "degraded_single_switch": last.get("outfit_change", {}).get("degraded_single_switch", False),
            },
        }
        timeline.append(item)
        _record_clip_use(use_counts, clip)
        last = item
        current += used
        repeat_index += 1
    return timeline, min(current, target_duration)


def _outfit_action_groups(clips: list[dict]) -> list[dict[str, Any]]:
    annotation_groups = build_outfit_switch_groups_from_annotations(clips)
    if annotation_groups:
        return annotation_groups

    buckets: dict[tuple[str, str, str], dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for clip in clips:
        if not clip.get("human_frame_complete", True):
            continue
        if clip.get("shot_size") not in {"half_body", "full_body", "medium_closeup"}:
            continue
        action_bucket = _action_bucket(clip)
        view_bucket = _view_bucket(clip)
        shot_bucket = str(clip.get("shot_size") or "unknown")
        buckets[(action_bucket, view_bucket, shot_bucket)][_source_family(str(clip.get("source")))].append(clip)

    groups: list[dict[str, Any]] = []
    for (action_bucket, view_bucket, shot_bucket), by_family in buckets.items():
        if len(by_family) < 2:
            continue
        selected = []
        used_outfits: set[str] = set()
        for family, family_clips in sorted(by_family.items()):
            ranked_family = sorted(family_clips, key=_template_outfit_score, reverse=True)
            chosen = None
            for clip in ranked_family:
                outfit = str(clip.get("outfit_signature") or "")
                if not outfit or outfit not in used_outfits:
                    chosen = clip
                    if outfit:
                        used_outfits.add(outfit)
                    break
            selected.append(chosen or ranked_family[0])
        selected = sorted(selected, key=_template_outfit_score, reverse=True)
        groups.append(
            {
                "action_name": action_bucket,
                "clips": selected[:4],
                "source_family_count": len(by_family),
                "alignment_proxy": {"view": view_bucket, "shot_size": shot_bucket},
                "posture_similarity_proxy": round(min(0.98, 0.66 + min(len(by_family), 4) * 0.07), 3),
                "score": sum(_template_outfit_score(clip) for clip in selected[:4]),
            }
        )
    return sorted(groups, key=lambda group: group["score"], reverse=True)


def _outfit_diff_proxy(clip: dict[str, Any], previous: dict[str, Any] | None) -> float:
    if not previous:
        return 0.55
    current_signature = str(clip.get("outfit_signature") or "")
    previous_signature = str(previous.get("outfit_signature") or "")
    current_color = str(clip.get("outfit_color") or "")
    previous_color = str(previous.get("outfit_color") or "")
    score = 0.35
    if current_signature and previous_signature and current_signature != previous_signature:
        score += 0.35
    if current_color and previous_color and current_color != previous_color:
        score += 0.2
    if _source_family(str(clip.get("source"))) != _source_family(str(previous.get("source"))):
        score += 0.1
    return round(max(0.0, min(1.0, score)), 3)


def _outfit_switch_score(pose_similarity: float, outfit_diff: float, clip: dict[str, Any]) -> float:
    subject_integral = 1.0 if clip.get("human_frame_complete", True) else 0.45
    if clip.get("shot_size") in {"half_body", "full_body", "medium_closeup"}:
        subject_integral = max(subject_integral, 0.85)
    composition = 0.8 if clip.get("subject_position") in {"center", "upper_center"} else 0.62
    if clip.get("crop_center"):
        composition = max(composition, 0.78)
    return round(pose_similarity * 40 + outfit_diff * 25 + subject_integral * 20 + composition * 15, 2)


def _outfit_switch_transition(
    pose_similarity: float,
    switch_score: float,
    is_first: bool,
    stage_index: int,
    group_index: int,
    selected_group_count: int,
) -> str:
    if is_first:
        return "hard_cut"
    if pose_similarity >= 0.7 and switch_score >= 75:
        return "hard_cut"
    if switch_score >= 60:
        return "flash_white" if stage_index % 2 else "flash_black"
    if group_index == selected_group_count - 1 and stage_index > 0:
        return "whip_flash"
    return "flash_black"


def _template_outfit_score(clip: dict) -> float:
    score = _beauty_score(clip)
    score += float(clip.get("pose_score") or 0) * 1.1
    if clip.get("action_name"):
        score += 5.0
    if clip.get("outfit_signature"):
        score += 2.0
    if clip.get("motion_energy") == "high":
        score += 4.0
    if clip.get("recommended_usage") in {"beat_cut", "opening"}:
        score += 3.0
    if clip.get("shot_size") in {"half_body", "full_body"}:
        score += 2.0
    if clip.get("subject_position") in {"center", "upper_center"}:
        score += 1.5
    return score


def _action_bucket(clip: dict) -> str:
    if clip.get("action_name"):
        return str(clip.get("action_name"))
    tags = set(clip.get("visual_tags") or []) | set(clip.get("expression_tags") or []) | set(clip.get("action_tags") or [])
    if "pose_hit" in tags:
        return "pose_hit"
    if "hair_whip_turn" in tags:
        return "hair_whip_turn"
    if clip.get("recommended_usage") == "beat_cut" or clip.get("motion_energy") == "high":
        return "dance_peak"
    return "stable_pose"


def _view_bucket(clip: dict) -> str:
    if clip.get("view_bucket"):
        return str(clip.get("view_bucket"))
    position = str(clip.get("subject_position") or "")
    if "left" in position:
        return "left_or_side"
    if "right" in position:
        return "right_or_side"
    return "front_center"


def _alignment_offset(clip: dict) -> list[float]:
    center = clip.get("crop_center")
    if not center:
        return [0.0, 0.0]
    try:
        return [round(0.5 - float(center[0]), 3), round(0.48 - float(center[1]), 3)]
    except Exception:
        return [0.0, 0.0]


def _subject_fit_mode(clip: dict) -> str:
    subject_frame = clip.get("subject_frame") or {}
    face_count = int(clip.get("face_count") or subject_frame.get("face_count") or 0)
    bbox = subject_frame.get("bbox") or []
    if face_count >= 2 or subject_frame.get("is_group"):
        return "contain"
    try:
        x1, y1, x2, y2 = [float(value) for value in bbox[:4]]
    except (TypeError, ValueError):
        return "smart_crop"
    subject_width = max(0.0, x2 - x1)
    subject_height = max(0.0, y2 - y1)
    if subject_width >= 0.72 or subject_height >= 0.92:
        return "contain"
    return "smart_crop"


def _next_beat_after(beat_times: list[float], current: float, fallback: float) -> float:
    for beat in beat_times:
        if beat > current + 0.18:
            return beat
    return current + fallback


def _ranked_clip_order(candidate_clips: list[dict]) -> list[dict]:
    return sorted(candidate_clips, key=_beauty_score, reverse=True)


def _ranked_clip_order_for_style(candidate_clips: list[dict], reference_style: dict) -> list[dict]:
    profile_id = reference_style.get("template_profile_id") or reference_style.get("template")
    policy = reference_style.get("editing_policy") or {}
    return sorted(candidate_clips, key=lambda clip: _template_clip_score(clip, profile_id, policy), reverse=True)


def _hero_clip_pool(clips: list[dict]) -> list[dict]:
    hero = [
        clip
        for clip in clips
        if clip.get("shot_size") in {"closeup", "medium_closeup", "half_body"}
        and clip.get("recommended_usage") not in {"fallback"}
    ]
    return (hero or clips)[: max(3, min(8, len(clips)))]


def _template_clip_score(clip: dict, profile_id: str | None, policy: dict | None = None) -> float:
    base = _beauty_score(clip)
    codex_score = _codex_semantic_score(clip)
    tags = set(clip.get("visual_tags") or [])
    shot = str(clip.get("shot_size") or "")
    usage = str(clip.get("recommended_usage") or "")
    motion = str(clip.get("motion_energy") or "")
    complete = bool(clip.get("human_frame_complete", True))
    atmosphere = float(clip.get("atmosphere_score") or 0)
    context_usable = usage in {"atmosphere", "establishing", "full_body_action", "transition"} or shot in {"full_body", "wide", "long_shot", "unknown"}
    if not complete and not context_usable:
        return -999.0
    if profile_id == "god_face_beat":
        score = base + codex_score * 1.35
        expression_tags = set(clip.get("expression_tags") or [])
        expression_score = float(clip.get("expression_score") or 0)
        if expression_tags & {"open_mouth", "frown", "blink", "cold_stare", "hair_whip_turn", "pose_hit"}:
            score += 7.5
        score += expression_score * 0.8
        if shot in {"closeup", "medium_closeup"}:
            score += 4.5
        if usage in {"opening", "beat_cut"}:
            score += 4.0
        if motion == "high" or "high_motion" in tags:
            score += 3.5
        if usage == "beauty_hold":
            score += 1.0
        if shot == "full_body":
            score -= 3.0
        if motion in {"low", "unknown"} and usage not in {"opening"}:
            score -= 4.0
        return _apply_policy_clip_score(score, clip, codex_score, policy)
    if profile_id == "korean_cold_white":
        score = base + codex_score * 0.45
        if shot in {"medium_closeup", "half_body", "full_body"}:
            score += 2.0
        if motion in {"low", "medium"}:
            score += 2.5
        if usage == "beat_cut" or motion == "high" or "high_motion" in tags:
            score -= 7.0
        if "flash_or_white_frame" in tags:
            score -= 8.0
        return _apply_policy_clip_score(score, clip, codex_score, policy)
    if profile_id == "cinema_mood":
        score = base + codex_score * 0.55
        if shot in {"closeup", "medium_closeup"}:
            score += 2.0
        if shot in {"half_body", "full_body"}:
            score += 2.4
        if "black_or_dark_frame" in tags or "stage_color_pop" in tags:
            score += 1.4
        if usage in {"atmosphere", "establishing"}:
            score += 3.0
        score += atmosphere * 0.35
        if usage == "transition":
            score -= 2.5
        return _apply_policy_clip_score(score, clip, codex_score, policy)
    if profile_id == "high_energy_outfit_change":
        score = base + codex_score * 0.9
        if shot in {"half_body", "full_body", "medium_closeup"}:
            score += 3.5
        if usage == "full_body_action":
            score += 4.5
        if usage in {"atmosphere", "establishing"} and motion == "high":
            score += 2.0
        if motion == "high" or usage == "beat_cut":
            score += 5.0
        if str(clip.get("subject_position")) in {"center", "upper_center"}:
            score += 2.0
        if shot == "closeup":
            score -= 2.5
        if usage == "transition":
            score -= 4.0
        return _apply_policy_clip_score(score, clip, codex_score, policy)
    if profile_id == "contrast_special":
        score = base + codex_score * 0.55
        if shot in {"medium_closeup", "half_body", "full_body"}:
            score += 2.0
        if usage in {"atmosphere", "establishing", "transition"}:
            score += 2.6
        if shot in {"wide", "long_shot", "unknown"} and ("stage_color_pop" in tags or "black_or_dark_frame" in tags):
            score += 2.0
        if str(clip.get("subject_position")) in {"center", "upper_center"}:
            score += 1.6
        if motion == "high" or usage == "beat_cut":
            score += 1.8
        if usage == "transition":
            score -= 2.5
        return _apply_policy_clip_score(score, clip, codex_score, policy)
    return _apply_policy_clip_score(base, clip, codex_score, policy)


def _apply_policy_clip_score(score: float, clip: dict, codex_score: float, policy: dict | None) -> float:
    weights = (policy or {}).get("shot_selection_weights") or {}
    shot = str(clip.get("shot_size") or "")
    motion = str(clip.get("motion_energy") or "")
    usage = str(clip.get("recommended_usage") or "")
    face_weight = float(weights.get("face_score") or 1.0)
    motion_weight = float(weights.get("motion_score") or 1.0)
    sharp_weight = float(weights.get("sharpness_score") or 1.0)
    semantic_weight = float(weights.get("codex_semantic_score") or 1.0)
    if shot in {"closeup", "medium_closeup"}:
        score += 3.5 * max(0.0, face_weight - 1.0)
    if shot in {"full_body", "wide", "long_shot"} and face_weight > 1.0:
        score -= 2.0 * (face_weight - 1.0)
    if motion == "high" or usage == "beat_cut":
        score += 3.0 * max(0.0, motion_weight - 1.0)
    score += codex_score * max(0.0, semantic_weight - 1.0)
    score += _normalized_score(clip.get("sharpness_score")) * 2.0 * max(0.0, sharp_weight - 1.0)
    return score


def _normalized_score(value: Any) -> float:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    if number > 1:
        number = number / 10
    return max(0.0, min(1.0, number))


def _codex_semantic_score(clip: dict) -> float:
    codex_highlight = float(clip.get("codex_highlight_score") or 0)
    beauty_impact = float(clip.get("beauty_impact_score") or 0)
    expression = float(clip.get("expression_score") or 0)
    pose = float(clip.get("pose_score") or 0)
    rank = str(clip.get("semantic_rank") or "").lower()
    rank_bonus = {"s": 2.5, "a": 1.2, "b": 0.3, "reject": -8.0}.get(rank, 0.0)
    return max(codex_highlight, beauty_impact, expression * 0.9, pose * 0.85) + rank_bonus


def _build_contrast_timeline(
    reference_style: dict,
    clips: list[dict],
    beats: dict,
    target_duration: int,
) -> dict[str, Any] | None:
    family_groups = _clips_by_source_family(clips)
    if len(family_groups) < 2:
        return None

    ordered_families = _ordered_source_families(clips, reference_style.get("source_order") or [])
    setup_family = ordered_families[0]
    reveal_family = ordered_families[1]

    setup_clips = _contrast_setup_pool(family_groups[setup_family])
    reveal_clips = _contrast_reveal_pool(family_groups[reveal_family])
    bridge_matches = rank_contrast_anchor_pairs(setup_clips, reveal_clips)
    bridge_match = bridge_matches[0] if bridge_matches else {}
    if bridge_match:
        setup_clips, reveal_clips = _apply_contrast_anchor_pair(setup_clips, reveal_clips, bridge_match)
    strong_beats = sorted(float(b) for b in beats.get("strong_beats", []) if _is_number(b))
    beat_times = sorted({0.0, *[float(b) for b in beats.get("beats", []) if _is_number(b)], *strong_beats})
    timeline: list[dict[str, Any]] = []
    current = 0.0
    target = max(1.0, float(target_duration or reference_style.get("recommended_duration") or 12))
    bridge_at = _contrast_bridge_time(strong_beats, target, beats)
    setup_end = max(2.0, min(bridge_at, target - 1.5))
    reveal_start = setup_end
    reveal_end = target

    current = _append_contrast_section(
        timeline=timeline,
        pool=setup_clips,
        role="contrast_setup_a",
        current=current,
        end_limit=setup_end,
        min_duration=1.2,
        max_duration=1.8,
        transition="hard_cut",
        effect_cycle=["slow_zoom_in", "drift_zoom", "soft_glow"],
        speed=1.0,
        family_role="first_upload_setup",
        beats=beat_times,
        strong_beats=strong_beats,
        reference_style=reference_style,
    )
    current = round(current, 3)
    current = _append_contrast_section(
        timeline=timeline,
        pool=reveal_clips,
        role="contrast_reveal_stage",
        current=current,
        end_limit=max(current, reveal_end - 1.15),
        min_duration=0.65,
        max_duration=1.05,
        transition="zoom_spin_flash",
        effect_cycle=_contrast_reveal_effect_cycle(reference_style),
        speed=_contrast_reveal_speed(reference_style),
        family_role="second_upload_reveal",
        beats=beat_times,
        strong_beats=strong_beats,
        reference_style=reference_style,
    )
    if current < reveal_end:
        lock_clip = _first_unused_contrast_clip(reveal_clips, timeline) or (reveal_clips[0] if reveal_clips else None)
        if lock_clip:
            current = _append_contrast_item(
                timeline=timeline,
                chosen=lock_clip,
                role="contrast_memory_lock",
                current=current,
                duration=min(1.35, reveal_end - current),
                transition="hard_cut",
                effect="slow_motion_glow",
                speed=0.65,
                beat_hit=True,
                family_role="second_upload_final_hold",
                reference_style=reference_style,
                music_section="outro",
            )

    plan = TimelinePlan(
        title="Contrast Special",
        style="two part childhood to stage contrast transition",
        target_duration=min(target, round(current, 2)),
        color_grade=reference_style.get("color_grade", "contrast_split_beauty"),
        timeline=timeline,
    ).model_dump()
    plan["contrast_bridge_match"] = bridge_match
    plan["feature_contract_version"] = "contrast-special.part2.v1"
    return plan


def _append_contrast_section(
    timeline: list[dict[str, Any]],
    pool: list[dict[str, Any]],
    role: str,
    current: float,
    end_limit: float,
    min_duration: float,
    max_duration: float,
    transition: str,
    effect_cycle: list[str],
    speed: float,
    family_role: str,
    beats: list[float],
    strong_beats: list[float],
    reference_style: dict,
) -> float:
    index = 0
    unique_pool = _non_overlapping_unique_clips(pool) or pool
    max_iterations = max(1, len(unique_pool)) * max(4, int(max(1.0, end_limit - current) / max(0.25, min_duration)) + 2)
    while current < end_limit - 0.05 and unique_pool and index < max_iterations:
        remaining = max(0.0, end_limit - current)
        remaining_clips = max(1, min(len(unique_pool), max_iterations - index))
        balanced_duration = remaining / remaining_clips
        desired_max = max(min_duration, min(max_duration, balanced_duration if balanced_duration >= min_duration else max_duration))
        desired_end = _next_section_cut(current, end_limit, min_duration, desired_max, beats)
        duration = max(0.25, desired_end - current)
        chosen = unique_pool[index % len(unique_pool)]
        effect = effect_cycle[index % len(effect_cycle)]
        item_transition = "hard_cut" if not timeline else transition if index == 0 else "hard_cut"
        item_transition = _policy_safe_transition(item_transition, reference_style)
        current = _append_contrast_item(
            timeline=timeline,
            chosen=chosen,
            role=role,
            current=current,
            duration=duration,
            transition=item_transition,
            effect=effect,
            speed=speed,
            beat_hit=_is_strong_beat(desired_end, strong_beats),
            family_role=family_role,
            reference_style=reference_style,
            music_section="build" if "setup" in role else "drop",
        )
        index += 1
    return current


def _append_contrast_item(
    timeline: list[dict[str, Any]],
    chosen: dict[str, Any],
    role: str,
    current: float,
    duration: float,
    transition: str,
    effect: str,
    speed: float,
    beat_hit: bool,
    family_role: str,
    reference_style: dict,
    music_section: str,
) -> float:
    source_duration = max(0.25, float(chosen["end"]) - float(chosen["start"]))
    output_duration = min(max(0.12, duration), source_duration / max(speed, 0.2))
    used = min(source_duration, output_duration * speed)
    template_profile = reference_style.get("template_profile")
    safe_transition = _policy_safe_transition(transition, reference_style)
    timeline.append(
        {
            "source": chosen["source"],
            "source_family": _source_family(str(chosen.get("source"))),
            "source_role": family_role,
            "start": chosen["start"],
            "end": round(float(chosen["start"]) + used, 2),
            "speed": speed,
            "effect": effect,
            "transition": safe_transition,
            "camera_instruction": build_camera_instruction(effect, output_duration, len(timeline), template_profile),
            "transition_instruction": build_transition_instruction(safe_transition, len(timeline), template_profile) if safe_transition != "hard_cut" and timeline else {},
            "slow_motion": _slow_motion_meta(speed < 0.85, "contrast_reveal_memory_hold" if speed < 0.85 else "not_slow_motion"),
            "caption": "",
            "beat_align": True,
            "beat_hit": beat_hit,
            "music_section": music_section,
            "output_start": round(current, 3),
            "output_end": round(current + output_duration, 3),
            "visual_change_strength": _visual_change_strength(effect, safe_transition, beat_hit, music_section),
            "role": role,
            "shot_size": chosen.get("shot_size", "unknown"),
            "subject_position": chosen.get("subject_position", "unknown"),
            "crop_center": chosen.get("crop_center"),
            "subject_frame": chosen.get("subject_frame") or {},
            "subject_fit_mode": _subject_fit_mode(chosen),
            "face_count": int(chosen.get("face_count") or 0),
            "brightness": chosen.get("brightness"),
            "saturation": chosen.get("saturation"),
            "contrast_edit": {
                "structure": "two_part_before_after",
                "family_role": family_role,
                "transition_purpose": "time_jump_and_identity_contrast" if "bridge" in role else "setup_or_reveal",
                "keep_source_order": True,
                "knowledge_version": ((reference_style.get("retrieved_template_knowledge") or {}).get("version") or (template_profile or {}).get("knowledge_version")),
                "bridge_match": chosen.get("_contrast_bridge_match") or {},
            },
        }
    )
    return round(current + output_duration, 3)


def _contrast_reveal_speed(reference_style: dict) -> float:
    timeline_policy = ((reference_style.get("editing_policy") or {}).get("timeline_policy") or {})
    multiplier = _safe_float(timeline_policy.get("reveal_speed_multiplier"), 1.0)
    return round(max(0.7, min(1.45, 1.08 * multiplier)), 3)


def _contrast_reveal_effect_cycle(reference_style: dict) -> list[str]:
    timeline_policy = ((reference_style.get("editing_policy") or {}).get("timeline_policy") or {})
    if timeline_policy.get("reveal_zoom_mode") == "strong_push_in":
        return ["snap_zoom", "zoom_punch", "snap_zoom", "beat_shake"]
    return ["snap_zoom", "zoom_punch", "beat_shake"]


def _next_section_cut(current: float, end_limit: float, min_duration: float, max_duration: float, beats: list[float]) -> float:
    beat_candidates = [beat for beat in beats if current + min_duration <= beat <= current + max_duration and beat <= end_limit]
    if beat_candidates:
        return beat_candidates[0]
    return min(end_limit, current + max_duration)


def _contrast_bridge_time(strong_beats: list[float], target_duration: float, beats: dict[str, Any] | None = None) -> float:
    markers = (beats or {}).get("key_point_markers") or []
    drop_markers = [
        float(marker.get("time_ms", 0)) / 1000
        for marker in markers
        if marker.get("marker_type") == "drop_onset" and _is_number(marker.get("time_ms"))
    ]
    valid_drop_markers = [time for time in drop_markers if 0.2 <= time <= target_duration - 0.2]
    if valid_drop_markers:
        return valid_drop_markers[0]
    preferred = target_duration * 0.46
    candidates = [beat for beat in strong_beats if target_duration * 0.32 <= beat <= target_duration * 0.58]
    if candidates:
        return min(candidates, key=lambda beat: abs(beat - preferred))
    return preferred


def _apply_contrast_anchor_pair(
    setup_clips: list[dict[str, Any]],
    reveal_clips: list[dict[str, Any]],
    bridge_match: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    setup_key = str(bridge_match.get("setup_key") or "")
    reveal_key = str(bridge_match.get("reveal_key") or "")
    setup_anchor = next((clip for clip in setup_clips if _contrast_match_key(clip) == setup_key), None)
    reveal_anchor = next((clip for clip in reveal_clips if _contrast_match_key(clip) == reveal_key), None)
    if not setup_anchor or not reveal_anchor:
        return setup_clips, reveal_clips

    setup_anchor_time = float(setup_anchor.get("start") or 0)
    reveal_anchor_time = float(reveal_anchor.get("start") or 0)
    setup_selected = [clip for clip in setup_clips if float(clip.get("start") or 0) <= setup_anchor_time]
    reveal_selected = [clip for clip in reveal_clips if float(clip.get("start") or 0) >= reveal_anchor_time]
    if not setup_selected:
        setup_selected = [setup_anchor]
    if not reveal_selected:
        reveal_selected = [reveal_anchor]
    reveal_selected = [dict(clip) for clip in reveal_selected]
    reveal_selected[0]["_contrast_bridge_match"] = bridge_match
    return setup_selected, reveal_selected


def _contrast_match_key(clip: dict[str, Any]) -> str:
    return f"{clip.get('source')}::{float(clip.get('start') or 0):.3f}::{float(clip.get('end') or 0):.3f}"


def _ordered_source_families(clips: list[dict], source_order: list[str]) -> list[str]:
    families: list[str] = []
    available = {_source_family(str(clip.get("source") or "")) for clip in clips}
    for source in source_order:
        family = _source_family(str(source or ""))
        if family in available and family not in families:
            families.append(family)
    for clip in sorted(clips, key=lambda c: (str(c.get("source") or ""), float(c.get("start") or 0))):
        family = _source_family(str(clip.get("source") or ""))
        if family and family not in families:
            families.append(family)
    return families


def _contrast_setup_pool(clips: list[dict]) -> list[dict]:
    pool = sorted(clips, key=lambda clip: (_contrast_setup_score(clip), float(clip.get("start") or 0)), reverse=True)
    selected = _non_overlapping_unique_clips(pool or clips)[:6]
    return sorted(selected, key=lambda clip: (str(clip.get("source") or ""), float(clip.get("start") or 0)))


def _contrast_reveal_pool(clips: list[dict]) -> list[dict]:
    pool = sorted(clips, key=lambda clip: (_contrast_reveal_score(clip), float(clip.get("start") or 0)), reverse=True)
    selected = _non_overlapping_unique_clips(pool or clips)[:8]
    return sorted(selected, key=lambda clip: (str(clip.get("source") or ""), float(clip.get("start") or 0)))


def _non_overlapping_unique_clips(clips: list[dict[str, Any]], min_gap: float = 0.03) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for clip in clips:
        if not _clip_interval(clip):
            continue
        if _clip_overlaps_any(clip, selected, min_gap):
            continue
        selected.append(clip)
    return selected


def _first_unused_contrast_clip(clips: list[dict[str, Any]], timeline: list[dict[str, Any]]) -> dict[str, Any] | None:
    for clip in _non_overlapping_unique_clips(clips):
        if not _clip_overlaps_any(clip, timeline, 0.03):
            return clip
    return None


def _clip_overlaps_any(clip: dict[str, Any], others: list[dict[str, Any]], min_gap: float) -> bool:
    interval = _clip_interval(clip)
    if not interval:
        return True
    source, start, end = interval
    for other in others:
        other_interval = _clip_interval(other)
        if not other_interval:
            continue
        other_source, other_start, other_end = other_interval
        if source != other_source:
            continue
        if start < other_end + min_gap and end + min_gap > other_start:
            return True
    return False


def _clip_interval(clip: dict[str, Any]) -> tuple[str, float, float] | None:
    source = str(clip.get("source") or "")
    if not source:
        return None
    try:
        start = float(clip.get("start") or 0)
        end = float(clip.get("end") or start)
    except (TypeError, ValueError):
        return None
    if end <= start:
        return None
    return source, round(start, 3), round(end, 3)


def _contrast_setup_score(clip: dict) -> float:
    score = _beauty_score(clip)
    if clip.get("motion_energy") in {"low", "medium"}:
        score += 2.0
    if clip.get("shot_size") in {"medium_closeup", "half_body", "full_body"}:
        score += 1.2
    if clip.get("recommended_usage") == "transition":
        score -= 3.0
    return score


def _contrast_reveal_score(clip: dict) -> float:
    score = _beauty_score(clip) + _codex_semantic_score(clip) * 0.7
    if clip.get("motion_energy") == "high" or clip.get("recommended_usage") == "beat_cut":
        score += 3.5
    if clip.get("shot_size") in {"medium_closeup", "half_body"}:
        score += 1.5
    if clip.get("recommended_usage") == "transition":
        score -= 2.0
    return score


def _contrast_bridge_clip(setup_clips: list[dict], reveal_clips: list[dict]) -> dict:
    bridge_candidates = sorted(
        [*setup_clips[-2:], *reveal_clips[:3]],
        key=lambda clip: (
            1 if clip.get("motion_energy") == "high" else 0,
            _beauty_score(clip),
        ),
        reverse=True,
    )
    return bridge_candidates[0]


def _is_number(value: Any) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def _build_legacy_contrast_timeline(
    reference_style: dict,
    clips: list[dict],
    beats: dict,
    target_duration: int,
) -> dict[str, Any] | None:
    family_groups = _clips_by_source_family(clips)
    if len(family_groups) < 2:
        return None

    families = sorted(
        family_groups.items(),
        key=lambda item: sum(_beauty_score(clip) for clip in item[1]) / max(1, len(item[1])),
        reverse=True,
    )
    setup_family, reveal_family = families[-1][0], families[0][0]
    if setup_family == reveal_family and len(families) > 1:
        reveal_family = families[1][0]

    setup_clips = _hero_clip_pool(family_groups[setup_family]) or family_groups[setup_family]
    reveal_clips = _hero_clip_pool(family_groups[reveal_family]) or family_groups[reveal_family]
    beat_times = [0.0, *[float(b) for b in beats.get("beats", [])]]
    strong_beats = [float(b) for b in beats.get("strong_beats", [])]
    timeline: list[dict[str, Any]] = []
    current = 0.0
    recent_effects: list[str] = []
    recent_transitions: list[str] = []
    recent_slow_motion_count = 0
    max_items = min(24, max(10, int(target_duration / 0.85)))

    while current < target_duration and len(timeline) < max_items:
        source_duration = max(0.6, float(chosen["end"]) - float(chosen["start"]))
        used = min(desired, source_duration)
        beat_hit = _is_strong_beat(end_at, strong_beats) or role == "contrast_bridge"
        music_section = _music_section(current, target_duration, beats)
        effect = _contrast_effect(role, beat_hit, recent_effects)
        transition = _contrast_transition(role, beat_hit, len(timeline), recent_transitions)
        speed = 1.0
        if role == "contrast_reveal_b" and beat_hit:
            speed = 1.12
        if role == "contrast_memory_lock":
            speed = 0.6
        speed, effect, slow_motion = _apply_slow_motion_policy(
            clip=chosen,
            role="climax" if role in {"contrast_reveal_b", "contrast_memory_lock"} else "transform_hit" if role == "contrast_bridge" else "setup",
            beat_hit=beat_hit,
            music_section="drop" if role in {"contrast_bridge", "contrast_reveal_b"} else music_section,
            current=current,
            base_speed=speed,
            effect=effect,
            reference_style=reference_style,
            recent_slow_motion_count=recent_slow_motion_count,
        )
        output_duration = used / speed
        template_profile = reference_style.get("template_profile")
        timeline.append(
            {
                "source": chosen["source"],
                "source_family": _source_family(str(chosen.get("source"))),
                "start": chosen["start"],
                "end": round(float(chosen["start"]) + used, 2),
                "speed": speed,
                "effect": effect,
                "transition": transition,
                "camera_instruction": build_camera_instruction(effect, output_duration, len(timeline), template_profile),
                "transition_instruction": build_transition_instruction(transition, len(timeline), template_profile) if transition != "hard_cut" and timeline else {},
                "slow_motion": slow_motion,
                "caption": "",
                "beat_align": True,
                "beat_hit": beat_hit,
                "music_section": "drop" if role in {"contrast_bridge", "contrast_reveal_b"} else music_section,
                "output_start": round(current, 3),
                "output_end": round(current + output_duration, 3),
                "visual_change_strength": _visual_change_strength(effect, transition, beat_hit, "drop" if role != "contrast_setup_a" else "build"),
                "role": role,
                "shot_size": chosen.get("shot_size", "unknown"),
                "subject_position": chosen.get("subject_position", "unknown"),
                "crop_center": chosen.get("crop_center"),
                "subject_frame": chosen.get("subject_frame") or {},
                "subject_fit_mode": _subject_fit_mode(chosen),
                "face_count": int(chosen.get("face_count") or 0),
                "brightness": chosen.get("brightness"),
                "saturation": chosen.get("saturation"),
            }
        )
        recent_effects = _push_recent(recent_effects, effect, 3)
        recent_transitions = _push_recent(recent_transitions, transition, 3)
        recent_slow_motion_count = recent_slow_motion_count + 1 if slow_motion.get("enabled") else 0
        current += output_duration

    return TimelinePlan(
        title="Contrast Special",
        style="two source contrast edit",
        target_duration=min(target_duration, round(current, 2)),
        color_grade=reference_style.get("color_grade", "contrast_split_beauty"),
        timeline=timeline,
    ).model_dump()


def _clips_by_source_family(clips: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for clip in clips:
        groups[_source_family(str(clip.get("source", "")))].append(clip)
    for family in groups:
        groups[family] = sorted(groups[family], key=_beauty_score, reverse=True)
    return groups


def _source_family(source: str) -> str:
    if "_" in source:
        return source.split("_", 1)[1]
    return source


def _contrast_effect(role: str, beat_hit: bool, recent_effects: list[str]) -> str:
    if role == "contrast_setup_a":
        return _avoid_recent(["slow_zoom_in", "drift_zoom", "soft_glow"], recent_effects)
    if role == "contrast_bridge":
        return _avoid_recent(["zoom_punch", "snap_zoom", "whip_push"], recent_effects)
    if role == "contrast_reveal_b":
        return _avoid_recent(["snap_zoom", "zoom_punch", "beat_shake", "slowmo_beat_freeze"], recent_effects)
    return _avoid_recent(["slow_motion_glow", "breathing_zoom", "soft_glow"], recent_effects)


def _contrast_transition(role: str, beat_hit: bool, index: int, recent_transitions: list[str]) -> str:
    if index == 0:
        return "hard_cut"
    if role == "contrast_bridge":
        return _avoid_recent(["zoom_burst", "spin_blur", "whip_flash", "glow_flash"], recent_transitions)
    if role == "contrast_reveal_b" and beat_hit:
        return _avoid_recent(["zoom_burst", "shake_zoom", "spin_blur", "whip_flash"], recent_transitions)
    if role == "contrast_memory_lock":
        return _avoid_recent(["glow_flash", "soft_wash", "crossfade"], recent_transitions)
    return _avoid_recent(["soft_wash", "luma_fade", "hard_cut"], recent_transitions)


def _choose_clip_for_role(
    clips: list[dict],
    hero_clips: list[dict],
    role: str,
    offset: int,
    used_keys: set[tuple[str, float, float]],
    recent_sources: list[str],
    reference_style: dict,
) -> dict:
    profile_id = reference_style.get("template_profile_id") or reference_style.get("template")
    if profile_id == "cinema_mood":
        return _choose_cinema_mood_clip(clips, offset, used_keys, recent_sources)
    preferred_clips = _preferred_clip_pool(hero_clips or clips, reference_style)
    if role in {"opening_hook", "transform_hit", "ending"}:
        return _choose_from_pool(preferred_clips, offset, used_keys, recent_sources, allow_reuse=True)
    if role == "climax" and offset % 2 == 0:
        return _choose_from_pool(preferred_clips, offset, used_keys, recent_sources, allow_reuse=True)
    return _choose_unused_clip(clips, offset, used_keys)


def _choose_cinema_mood_clip(
    clips: list[dict],
    offset: int,
    used_keys: set[tuple[str, float, float]],
    recent_sources: list[str],
) -> dict:
    cycle = offset % 10
    if cycle in {0, 3, 6, 9}:
        preferred_sizes = {"closeup", "medium_closeup"}
    elif cycle in {1, 4, 7}:
        preferred_sizes = {"full_body", "half_body"}
    else:
        preferred_sizes = {"full_body", "half_body", "unknown"}
    pool = [clip for clip in clips if clip.get("shot_size") in preferred_sizes and str(clip.get("source")) not in recent_sources]
    if not pool:
        pool = [clip for clip in clips if clip.get("shot_size") in preferred_sizes]
    return _choose_from_pool(pool or clips, offset, used_keys, recent_sources, allow_reuse=False)


def _preferred_clip_pool(clips: list[dict], reference_style: dict) -> list[dict]:
    constraints = reference_style.get("frame_skill_constraints") or {}
    shot_priority = constraints.get("shot_priority") or []
    preferred_sizes = [value for value in shot_priority if value in {"closeup", "medium_closeup", "half_body", "full_body"}]
    if not preferred_sizes:
        return clips
    preferred = [clip for clip in clips if clip.get("shot_size") in preferred_sizes]
    if "center_or_near_center" in shot_priority:
        centered = [
            clip
            for clip in preferred
            if clip.get("subject_position") in {"center", "near_center", "upper_center"} or float(clip.get("composition_score", 0) or 0) >= 7
        ]
        preferred = centered or preferred
    return preferred or clips


def _choose_unused_clip(clips: list[dict], offset: int, used_keys: set[tuple[str, float, float]]) -> dict:
    for index in range(len(clips)):
        clip = clips[(offset + index) % len(clips)]
        if _clip_use_count(used_keys, clip) == 0:
            return clip
    return clips[offset % len(clips)]


def _choose_from_pool(
    clips: list[dict],
    offset: int,
    used_keys: set[tuple[str, float, float]],
    recent_sources: list[str],
    allow_reuse: bool,
) -> dict:
    fallback = clips[offset % len(clips)]
    for index in range(len(clips)):
        clip = clips[(offset + index) % len(clips)]
        source = str(clip.get("source"))
        if source in recent_sources:
            continue
        if _clip_available_for_use(clip, used_keys, allow_reuse):
            return clip
    for index in range(len(clips)):
        clip = clips[(offset + index) % len(clips)]
        if _clip_available_for_use(clip, used_keys, allow_reuse):
            return clip
    return fallback


def _beauty_score(clip: dict) -> float:
    score = float(clip.get("highlight_score", 0) or 0) * 1.45
    score += float(clip.get("face_ratio", 0) or 0) * 18
    score += float(clip.get("composition_score", 0) or 0) * 0.75
    score += float(clip.get("sharpness_score", 0) or 0) * 0.45
    score += float(clip.get("atmosphere_score", 0) or 0) * 0.25
    if clip.get("shot_size") in {"closeup", "medium_closeup"}:
        score += 2.2
    elif clip.get("shot_size") == "half_body":
        score += 1.1
    if clip.get("recommended_usage") in {"opening", "beauty_hold"}:
        score += 2.0
    if clip.get("recommended_usage") == "fallback":
        score -= 2.0
    return score


def _min_clip_length(reference_style: dict) -> float:
    if reference_style.get("min_shot_duration"):
        return float(reference_style["min_shot_duration"])
    if (reference_style.get("frame_skill_constraints") or {}).get("cut_strategy") == "stable_micro_progression":
        return 0.85
    if reference_style.get("edit_profile") == "monochrome_to_color_beauty":
        return 0.9
    if reference_style.get("cut_density") == "high" or reference_style.get("effect_intensity") == "strong":
        return 0.55
    if reference_style.get("motion_profile") == "slow_push":
        return 0.85
    return 0.7


def _max_clip_length(reference_style: dict) -> float:
    if reference_style.get("max_shot_duration"):
        return float(reference_style["max_shot_duration"])
    if (reference_style.get("frame_skill_constraints") or {}).get("cut_strategy") == "stable_micro_progression":
        return 2.6
    if reference_style.get("edit_profile") == "monochrome_to_color_beauty":
        return 2.4
    if reference_style.get("cut_density") == "high" or reference_style.get("climax_pattern") == "strong_beat_flash_zoom":
        return 1.75
    if reference_style.get("motion_profile") == "slow_push":
        return 2.8
    return 2.2


def _max_timeline_items(reference_style: dict, target_duration: float) -> int:
    profile_id = reference_style.get("template_profile_id") or reference_style.get("template")
    if profile_id in {"god_face_beat", "divine_beat", "stage", "high_energy_outfit_change"}:
        return min(30, max(14, int(target_duration / 0.85)))
    if profile_id in {"cinema_mood", "cinematic", "monochrome_beauty_reveal"}:
        return min(16, max(6, int(target_duration / 1.8)))
    if profile_id in {"korean_cold_white", "korean_cool_white", "sweet", "progressive_idol_beauty"}:
        return min(22, max(8, int(target_duration / 1.15)))
    if reference_style.get("cut_density") == "high":
        return min(30, max(12, int(target_duration / 0.9)))
    return min(24, max(8, int(target_duration / 1.1)))


def _enforce_clip_reuse_limit(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    counts: dict[tuple[str, float, float], int] = defaultdict(int)
    kept: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    for item in items:
        key = _clip_key(item)
        if counts[key] >= MAX_CLIP_REUSE_COUNT:
            removed.append({"source": key[0], "start": key[1], "end": key[2], "role": item.get("role")})
            continue
        counts[key] += 1
        kept.append(item)
    if removed:
        kept = _reflow_output_times(kept)
    return kept, {
        "max_reuse_per_clip": MAX_CLIP_REUSE_COUNT,
        "removed_count": len(removed),
        "removed": removed[:12],
    }


def _enrich_timeline(
    timeline_plan: dict[str, Any],
    reference_style: dict,
    candidate_clips: list[dict],
    beats: dict,
) -> dict[str, Any]:
    applied_skills = timeline_plan.get("applied_skills") or select_skills(reference_style, candidate_clips, beats)
    timeline_items = timeline_plan.get("timeline", [])
    timeline_items, reuse_report = _enforce_clip_reuse_limit(timeline_items)
    timeline_items = _enforce_slow_motion_policy(timeline_items)
    timeline_plan["timeline"] = timeline_items
    if reuse_report["removed_count"]:
        timeline_plan["clip_reuse_policy"] = reuse_report
    target_duration = float(timeline_plan.get("target_duration") or 0)
    if not target_duration:
        target_duration = float(beats.get("target_duration", 30))

    timeline_plan["applied_skills"] = applied_skills
    timeline_plan["tracks"] = timeline_plan.get("tracks") or build_tracks(timeline_items, applied_skills, beats, target_duration)
    timeline_plan["target_duration"] = target_duration
    timeline_plan["aspect_ratio"] = timeline_plan.get("aspect_ratio") or reference_style.get("aspect_ratio", "9:16")
    if reference_style.get("template_profile"):
        timeline_plan["template_profile"] = reference_style.get("template_profile")
    if reference_style.get("render_profile"):
        timeline_plan["render_profile"] = reference_style.get("render_profile")
    if reference_style.get("execution_constraints"):
        timeline_plan["execution_constraints"] = reference_style.get("execution_constraints")
    if reference_style.get("template_gate_report"):
        timeline_plan["template_gate_report"] = reference_style.get("template_gate_report")
    timeline_plan["style_fingerprint"] = _style_fingerprint(reference_style)
    timeline_plan["edit_decisions"] = _edit_decisions(timeline_items, reference_style)
    return timeline_plan


def _extract_json(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("LLM did not return JSON")
    return json.loads(text[start : end + 1])


def _style_fingerprint(reference_style: dict) -> dict[str, Any]:
    keys = [
        "template_profile_id",
        "template_profile_name",
        "opening_pattern",
        "climax_pattern",
        "motion_profile",
        "effect_intensity",
        "caption_frequency",
        "cut_density",
        "color_grade",
        "layout_profile",
        "aspect_ratio",
        "retrieved_preferred_style",
        "disable_captions",
    ]
    return {key: reference_style.get(key) for key in keys if reference_style.get(key) is not None}


def _template_gate_report(reference_style: dict, candidate_clips: list[dict]) -> dict[str, Any]:
    profile_id = reference_style.get("template_profile_id") or reference_style.get("template")
    total = max(1, len(candidate_clips))
    complete_count = sum(1 for clip in candidate_clips if clip.get("human_frame_complete", True))
    high_impact_count = sum(1 for clip in candidate_clips if _is_high_impact_clip(clip))
    closeup_count = sum(1 for clip in candidate_clips if clip.get("shot_size") in {"closeup", "medium_closeup"})
    body_count = sum(1 for clip in candidate_clips if clip.get("shot_size") in {"half_body", "full_body"})
    environment_proxy_count = sum(1 for clip in candidate_clips if clip.get("shot_size") in {"full_body", "unknown"} or "black_or_dark_frame" in (clip.get("visual_tags") or []))
    report = {
        "template_id": profile_id,
        "candidate_clip_count": len(candidate_clips),
        "human_complete_ratio": round(complete_count / total, 3),
        "high_impact_ratio": round(high_impact_count / total, 3),
        "face_closeup_ratio": round(closeup_count / total, 3),
        "body_or_full_ratio": round(body_count / total, 3),
        "environment_proxy_ratio": round(environment_proxy_count / total, 3),
        "blocked": False,
        "warnings": [],
    }
    if profile_id == "god_face_beat" and report["high_impact_ratio"] < 0.75:
        report["blocked"] = True
        report["message"] = "素材高光帧不足：神颜卡点风要求高冲击候选镜头占比 >= 75%。"
    if profile_id == "korean_cold_white":
        report["warnings"].append("white_clothing_ratio requires multimodal clothing detection; current gate records the rule but does not auto-block.")
        if report["human_complete_ratio"] < 0.85:
            report["blocked"] = True
            report["message"] = "人物主体完整镜头不足：韩系冷白风要求人物主体完整度 >= 0.85。"
    if profile_id == "cinema_mood":
        if report["environment_proxy_ratio"] < 0.3:
            report["warnings"].append("environment_scene_ratio below 30%; planner will prefer full-body/unknown/environment-like clips when possible.")
        if report["face_closeup_ratio"] < 0.35:
            report["warnings"].append("face closeup ratio may be below the 40% target.")
    if profile_id == "high_energy_outfit_change":
        source_family_count = len({_source_family(str(clip.get("source"))) for clip in candidate_clips})
        action_groups = _outfit_action_groups(candidate_clips)
        valid_group_count = len([group for group in action_groups if group.get("source_family_count", 0) >= 2])
        report.update(
            {
                "source_family_count": source_family_count,
                "matched_action_group_count": valid_group_count,
                "stage_per_action_min": min([group.get("source_family_count", 0) for group in action_groups], default=0),
                "alignment_error_threshold": 0.05,
                "posture_similarity_threshold": 0.75,
                "posture_similarity_fallback_threshold": 0.6,
                "outfit_diff_threshold": 0.3,
            }
        )
        if source_family_count < 2 or valid_group_count < 1:
            report["blocked"] = True
            report["error_code"] = "OUTFIT_CHANGE_MATCH_INSUFFICIENT"
            report["message"] = "可匹配的同动作舞台数量不足，无法生成变装效果。"
    if profile_id == "contrast_special":
        source_family_count = len({_source_family(str(clip.get("source"))) for clip in candidate_clips})
        report["source_family_count"] = source_family_count
        report["required_source_family_count"] = 2
        if source_family_count < 2:
            report["blocked"] = True
            report["error_code"] = "CONTRAST_TWO_SOURCE_REQUIRED"
            report["message"] = "反差专场至少需要两组独立素材：A 组铺垫在前，B 组舞台高光在后。"
        elif source_family_count > 2:
            report["warnings"].append("More than two source families were found; the contrast planner will use the first two families in upload order.")
    return report


def _is_high_impact_clip(clip: dict) -> bool:
    tags = set(clip.get("visual_tags") or [])
    expression_tags = set(clip.get("expression_tags") or [])
    return (
        bool(expression_tags & {"open_mouth", "frown", "blink", "cold_stare", "hair_whip_turn", "pose_hit"})
        or float(clip.get("expression_score") or 0) >= 8
        or clip.get("recommended_usage") in {"opening", "beat_cut"}
        or clip.get("motion_energy") == "high"
        or "high_motion" in tags
        or (clip.get("shot_size") in {"closeup", "medium_closeup"} and float(clip.get("highlight_score", 0) or 0) >= 7.2)
    )


def _edit_decisions(timeline_items: list[dict], reference_style: dict) -> dict[str, Any]:
    hero_items = [item for item in timeline_items if item.get("role") in {"opening_hook", "transform_hit", "climax"}]
    decisions = {
        "hook_source": timeline_items[0].get("source") if timeline_items else None,
        "hero_sources": sorted({str(item.get("source")) for item in hero_items if item.get("source")})[:5],
        "motion_strategy": reference_style.get("motion_profile", "slow_push"),
        "effect_strategy": reference_style.get("effect_intensity", "medium"),
        "caption_strategy": reference_style.get("caption_frequency", "low"),
        "climax_strategy": reference_style.get("climax_pattern", "beauty_flash_hold"),
        "music_strategy": "intro/build/drop/outro 分段，强拍集中冲击，普通拍减少重复闪白",
    }
    retrieved = _retrieved_skill_strategy(reference_style)
    if retrieved:
        decisions["retrieved_skill_strategy"] = retrieved
    return decisions


def generate_timeline(
    reference_style: dict,
    candidate_clips: list[dict],
    beats: dict,
    target_duration: int = 30,
    use_llm: bool = True,
) -> dict:
    gate_report = _template_gate_report(reference_style, candidate_clips)
    reference_style = {**reference_style, "template_gate_report": gate_report}
    if gate_report.get("blocked"):
        raise ValueError(str(gate_report.get("message") or "Template gate blocked timeline generation."))
    sources = {str(clip.get("source")) for clip in candidate_clips}
    if len(sources) > 1:
        return build_local_timeline(reference_style, candidate_clips, beats, target_duration)
    if not use_llm or not settings.openai_api_key:
        return build_local_timeline(reference_style, candidate_clips, beats, target_duration)

    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        payload = {
            "reference_style": reference_style,
            "candidate_clips": candidate_clips[:80],
            "beats": beats,
            "target_duration": target_duration,
            "slow_motion_policy": {
                "allowed_triggers": ["strong_beat", "melody_soft_turn", "emotion_turn", "dance_pose_hold", "face_closeup_highlight", "stage_highlight"],
                "max_consecutive": 2,
                "must_separate_with_normal_speed": True,
                "forbidden": ["opening", "transition_gap", "wide_shot", "long_running_movement"],
                "speed_ranges": {"lyrical_soft": "0.5-0.7", "beat_highlight": "0.3-0.4"},
                "forbidden_speed_ranges": ["<0.2", "0.8-0.9"],
                "subject_lock": ["face", "upper_body_closeup"],
                "camera_constraint": "slow_camera_only_no_whip_no_shake_no_fast_push_pull",
            },
        }
        prompt = f"""
你是一个饭圈颜值向剪辑师。请根据候选镜头、参考风格和 BGM 节拍生成 9:16 竖屏颜值向卡点混剪 timeline。只输出严格 JSON，不要解释文字。
要求：每个镜头 0.6-2.5 秒，切点贴合 beat，字幕少量，不改变人物脸部结构。
输入 JSON：{json.dumps(payload, ensure_ascii=False)}
"""
        aspect_ratio = str(reference_style.get("aspect_ratio") or "9:16")
        prompt = (
            f"你是一个饭圈颜值向剪辑师。请根据候选镜头、参考风格和 BGM 节拍生成 {aspect_ratio} 画幅的颜值向卡点混剪 timeline。"
            "只输出严格 JSON，不要解释文字。\n"
            f"要求：每个镜头 0.6-2.5 秒，切点贴合 beat，字幕少量，不改变人物脸部结构，裁切和运镜需要适配 {aspect_ratio} 画幅。\n"
            f"输入 JSON：{json.dumps(payload, ensure_ascii=False)}"
        )
        prompt += (
            "\nSlow motion hard policy: use slow motion only on rhythm or emotion turning points. "
            "Max 2 consecutive slow clips, with normal-speed separation afterward. "
            "Never slow down opening, transition gaps, wide shots, or long running movement. "
            "Allowed speeds are 0.5-0.7 for lyrical soft moments and 0.3-0.4 for beat highlights. "
            "Never use speeds below 0.2 or weak slow speeds 0.8-0.9. "
            "Slow motion must lock face or upper-body closeups and use slow camera movement only."
        )
        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.45,
        )
        data = _extract_json(response.choices[0].message.content or "{}")
        return _enrich_timeline(TimelinePlan(**data).model_dump(), reference_style, candidate_clips, beats)
    except Exception:
        return build_local_timeline(reference_style, candidate_clips, beats, target_duration)


def _timeline_role(current: float, target_duration: float) -> str:
    progress = current / max(1.0, target_duration)
    if current < 3:
        return "opening_hook"
    if progress < 0.35:
        return "setup"
    if progress < 0.48:
        return "pre_transform"
    if progress < 0.58:
        return "transform_hit"
    if progress < 0.86:
        return "climax"
    return "ending"


def _clip_key(clip: dict) -> tuple[str, float, float]:
    return (str(clip.get("source")), round(float(clip.get("start", 0)), 2), round(float(clip.get("end", 0)), 2))


def _clip_use_count(used_keys: Any, clip: dict) -> int:
    key = _clip_key(clip)
    if isinstance(used_keys, dict):
        return int(used_keys.get(key, 0))
    return 1 if key in used_keys else 0


def _clip_available_for_use(clip: dict, used_keys: Any, allow_reuse: bool) -> bool:
    count = _clip_use_count(used_keys, clip)
    if allow_reuse:
        return count < MAX_CLIP_REUSE_COUNT
    return count == 0


def _record_clip_use(used_keys: Any, clip: dict) -> None:
    key = _clip_key(clip)
    if isinstance(used_keys, dict):
        used_keys[key] = int(used_keys.get(key, 0)) + 1
    else:
        used_keys.add(key)


def _is_strong_beat(time_sec: float, strong_beats: list[float]) -> bool:
    return any(abs(time_sec - beat) <= 0.12 for beat in strong_beats)


def _music_section(current: float, target_duration: float, beats: dict[str, Any] | None = None) -> str:
    current_ms = int(round(current * 1000))
    for segment in (beats or {}).get("segments") or []:
        if int(segment.get("start_ms", 0)) <= current_ms < int(segment.get("end_ms", 0)):
            return str(segment.get("seg_type") or "unknown")
    progress = current / max(1.0, target_duration)
    if progress < 0.18:
        return "intro"
    if progress < 0.46:
        return "build"
    if progress < 0.82:
        return "drop"
    return "outro"


def _push_recent(items: list[str], value: str, limit: int) -> list[str]:
    return [*items, value][-limit:]


def _speed_for_clip(clip: dict, role: str, beat_hit: bool, reference_style: dict) -> float:
    intensity = reference_style.get("effect_intensity", "medium")
    if role == "opening_hook":
        return 1.0
    if role == "ending":
        return 1.0
    if role in {"transform_hit", "climax"} and beat_hit:
        return 1.16 if intensity == "strong" else 1.1
    if role == "pre_transform":
        return 1.04
    return 1.0


def _apply_slow_motion_policy(
    clip: dict,
    role: str,
    beat_hit: bool,
    music_section: str,
    current: float,
    base_speed: float,
    effect: str,
    reference_style: dict,
    recent_slow_motion_count: int,
) -> tuple[float, str, dict[str, Any]]:
    if (reference_style.get("template_profile_id") or reference_style.get("template")) == "high_energy_outfit_change":
        return 1.0, "micro_align", _slow_motion_meta(False, "outfit_change_forbids_slow_motion")
    if not _slow_motion_allowed(clip, role, beat_hit, music_section, current, recent_slow_motion_count):
        return _normalize_non_slow_speed(base_speed), effect, _slow_motion_meta(False, "not_allowed")

    intensity = reference_style.get("effect_intensity", "medium")
    edit_profile = reference_style.get("edit_profile", "")
    is_soft_style = intensity in {"subtle", "medium"} or edit_profile in {"slow_mood_beauty", "monochrome_to_color_beauty"}
    if beat_hit and (role in {"transform_hit", "climax"} or music_section == "drop") and intensity == "strong":
        return 0.35, "slowmo_beat_freeze", _slow_motion_meta(
            True,
            "beat_turning_point",
            speed_range="0.3-0.4",
            render_priority=["face_highlight", "hair_rim_light", "flash_or_sparkle", "1-2_frame_freeze_rebound"],
        )
    if role in {"transform_hit", "climax", "ending"} and is_soft_style:
        return 0.6, "slow_motion_glow", _slow_motion_meta(
            True,
            "lyrical_or_emotional_turn",
            speed_range="0.5-0.7",
            render_priority=["face_highlight", "hair_rim_light", "soft_glow", "light_background_blur"],
        )
    return _normalize_non_slow_speed(base_speed), effect, _slow_motion_meta(False, "trigger_not_strong_enough")


def _slow_motion_allowed(
    clip: dict,
    role: str,
    beat_hit: bool,
    music_section: str,
    current: float,
    recent_slow_motion_count: int,
) -> bool:
    if current < 3.0 or role in {"opening_hook", "setup", "pre_transform"}:
        return False
    if recent_slow_motion_count >= 2:
        return False
    if clip.get("recommended_usage") == "transition":
        return False
    shot_size = clip.get("shot_size")
    if shot_size not in {"closeup", "medium_closeup", "half_body"}:
        return False
    motion_energy = str(clip.get("motion_energy", "unknown"))
    if motion_energy == "high" and shot_size not in {"closeup", "medium_closeup"}:
        return False
    face_ratio = float(clip.get("face_ratio", 0) or 0)
    if face_ratio <= 0.015 and shot_size != "half_body":
        return False
    return beat_hit or role in {"transform_hit", "ending"} or music_section in {"drop", "outro"}


def _normalize_non_slow_speed(speed: float) -> float:
    if 0.8 <= speed < 1.0:
        return 1.0
    if 0.2 <= speed < 0.5:
        return 0.5
    return speed


def _slow_motion_meta(
    enabled: bool,
    trigger: str,
    speed_range: str | None = None,
    render_priority: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "enabled": enabled,
        "trigger": trigger,
        "speed_range": speed_range,
        "rules": {
            "max_consecutive_segments": 2,
            "forbidden_sections": ["opening", "transition_gap", "wide_running_movement"],
            "subject_lock": ["face", "upper_body_closeup"],
            "forbidden_speed_ranges": ["<0.2", "0.8-0.9"],
        },
        "render_priority": render_priority or [],
    }


def _enforce_slow_motion_policy(items: list[dict]) -> list[dict]:
    normalized: list[dict] = []
    consecutive_slow = 0
    for index, raw in enumerate(items):
        item = dict(raw)
        speed = _safe_float(item.get("speed", 1.0), 1.0)
        slow_meta = dict(item.get("slow_motion") or {})
        is_slow = bool(slow_meta.get("enabled")) or speed < 0.8
        if not is_slow:
            item["speed"] = _normalize_non_slow_speed(speed)
            item["slow_motion"] = slow_meta or _slow_motion_meta(False, "normal_speed")
            consecutive_slow = 0
            normalized.append(item)
            continue

        allowed = _timeline_item_slow_allowed(item, index, consecutive_slow)
        if not allowed:
            item["speed"] = 1.0
            item["slow_motion"] = _slow_motion_meta(False, "policy_sanitized")
            consecutive_slow = 0
            normalized.append(item)
            continue

        if speed < 0.2:
            speed = 0.35
        elif 0.4 < speed < 0.5:
            speed = 0.5
        elif 0.7 < speed < 1.0:
            speed = 0.6
        item["speed"] = speed
        item["slow_motion"] = {
            **_slow_motion_meta(True, slow_meta.get("trigger") or "turning_point", slow_meta.get("speed_range"), slow_meta.get("render_priority") or []),
            **slow_meta,
            "enabled": True,
        }
        if item.get("effect") in {"zoom_punch", "snap_zoom", "beat_shake", "whip_push"}:
            item["effect"] = "slowmo_beat_freeze" if speed <= 0.4 else "slow_motion_glow"
        consecutive_slow += 1
        normalized.append(item)
    return normalized


def _timeline_item_slow_allowed(item: dict, index: int, consecutive_slow: int) -> bool:
    if index == 0 or consecutive_slow >= 2:
        return False
    if item.get("role") in {"opening_hook", "setup", "pre_transform"} or item.get("music_section") == "intro":
        return False
    if item.get("shot_size") not in {"closeup", "medium_closeup", "half_body"}:
        return False
    return bool(item.get("beat_hit") or item.get("role") in {"transform_hit", "climax", "ending"} or item.get("music_section") in {"drop", "outro"})


def _safe_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _transition_for_clip(
    clip: dict,
    reference_style: dict,
    beat_hit: bool,
    role: str,
    index: int,
    music_section: str,
    recent_transitions: list[str],
) -> str:
    intensity = reference_style.get("effect_intensity", "medium")
    climax_pattern = reference_style.get("climax_pattern", "")
    constraints = reference_style.get("frame_skill_constraints") or {}
    experience_avoid = set(constraints.get("experience_avoid_transitions") or [])
    preferred_transitions = [
        value for value in (constraints.get("preferred_transitions") or []) if value not in experience_avoid
    ]
    preferred_transitions = [value for value in preferred_transitions if value != "hard_cut"]
    template_transition = (reference_style.get("template_profile") or {}).get("transition") or {}
    template_preferred = [value for value in template_transition.get("preferred", []) if value != "hard_cut"]
    template_avoid = set(template_transition.get("avoid", []))
    hard_constraints = (reference_style.get("template_profile") or {}).get("hard_numeric_constraints") or {}
    allowed_transitions = [value for value in hard_constraints.get("allowed_transitions", []) if value != "hard_cut"]
    forbidden_transitions = set(hard_constraints.get("forbidden_transitions", [])) | template_avoid | experience_avoid
    policy_transition = ((reference_style.get("editing_policy") or {}).get("transition_policy") or {})
    policy_forbidden = set(policy_transition.get("forbidden") or [])
    policy_allowed = [value for value in (policy_transition.get("allowed") or []) if value != "hard_cut"]
    forbidden_transitions |= policy_forbidden
    if policy_allowed:
        allowed_transitions = [
            value
            for value in (allowed_transitions or policy_allowed)
            if value in policy_allowed and value not in forbidden_transitions
        ] or [value for value in policy_allowed if value not in forbidden_transitions]
    if index == 0:
        return "hard_cut"
    if allowed_transitions:
        if music_section in {"intro", "outro"}:
            soft_allowed = [value for value in allowed_transitions if value not in {"shake_zoom", "spin_blur", "whip_pan", "zoom_burst", "whip_flash", "strobe_white"}]
            return _avoid_recent(soft_allowed or allowed_transitions, recent_transitions)
        return _avoid_recent([value for value in allowed_transitions if value not in forbidden_transitions] or allowed_transitions, recent_transitions)
    if preferred_transitions and role in {"transform_hit", "climax", "ending"}:
        options = [
            value
            for value in [*preferred_transitions, "zoom_burst", "spin_blur", "bloom_blur", "whip_pan", "soft_wash"]
            if value not in forbidden_transitions
        ]
        return _avoid_recent(options or ["hard_cut"], recent_transitions)
    if template_preferred:
        if music_section in {"intro", "outro"}:
            soft_options = [
                value
                for value in template_preferred
                if value not in {"strobe_white", "shake_zoom", "spin_blur", "whip_pan", "zoom_burst"} and value not in template_avoid
            ]
            if soft_options:
                return _avoid_recent(soft_options, recent_transitions)
        if beat_hit or role in {"transform_hit", "climax"}:
            return _avoid_recent([value for value in template_preferred if value not in forbidden_transitions] or ["hard_cut"], recent_transitions)
    if beat_hit and music_section == "drop":
        return _avoid_recent([value for value in ["zoom_burst", "shake_zoom", "spin_blur", "whip_pan", "bloom_blur", "glow_flash"] if value not in forbidden_transitions] or ["hard_cut"], recent_transitions)
    if reference_style.get("edit_profile") == "monochrome_to_color_beauty":
        return _avoid_recent(["luma_fade", "soft_wash", "crossfade", "glow_flash"], recent_transitions)
    if music_section in {"intro", "outro"} and role not in {"transform_hit"}:
        return _avoid_recent(["soft_wash", "luma_fade", "hard_cut"], recent_transitions)
    if role == "transform_hit":
        return _avoid_recent([value for value in ["zoom_burst", "rotate_flash", "bloom_blur", "whip_pan", "glow_flash"] if value not in forbidden_transitions] or ["hard_cut"], recent_transitions)
    if role == "climax" and beat_hit and intensity == "strong":
        return _avoid_recent([value for value in ["shake_zoom", "zoom_burst", "spin_blur", "whip_pan", "bloom_blur"] if value not in forbidden_transitions] or ["hard_cut"], recent_transitions)
    if role == "climax" and beat_hit and climax_pattern == "beauty_flash_hold":
        return _avoid_recent([value for value in ["glow_flash", "bloom_blur", "soft_wash"] if value not in forbidden_transitions] or ["hard_cut"], recent_transitions)
    if role == "pre_transform" and index % 4 == 0:
        return "hard_cut" if "luma_fade" in forbidden_transitions else "luma_fade"
    if beat_hit and "flash_white" in reference_style.get("transition_style", []):
        return "hard_cut" if "flash_white" in forbidden_transitions else "flash_white"
    if role == "ending" and "crossfade" in reference_style.get("transition_style", []):
        return "hard_cut" if "crossfade" in forbidden_transitions else "crossfade"
    if clip.get("recommended_usage") == "transition":
        return "hard_cut" if "flash_white" in forbidden_transitions else "flash_white"
    return "hard_cut"


def _policy_safe_transition(transition: str, reference_style: dict) -> str:
    if transition == "hard_cut":
        return transition
    policy_transition = ((reference_style.get("editing_policy") or {}).get("transition_policy") or {})
    forbidden = set(policy_transition.get("forbidden") or [])
    allowed = [value for value in (policy_transition.get("allowed") or []) if value]
    low_intensity = policy_transition.get("intensity") == "low"
    flash_like = "flash" in transition or "spin" in transition or transition in {"shake_zoom", "zoom_burst", "whip_flash"}
    if transition not in forbidden and not (low_intensity and flash_like):
        return transition
    for candidate in allowed:
        if candidate != transition and candidate not in forbidden and candidate != "hard_cut":
            return candidate
    return "hard_cut"


def _effect_for_clip(
    clip: dict,
    role: str,
    beat_hit: bool,
    index: int,
    reference_style: dict,
    music_section: str,
    recent_effects: list[str],
) -> str:
    motion_profile = reference_style.get("motion_profile", "slow_push")
    intensity = reference_style.get("effect_intensity", "medium")
    constraints = reference_style.get("frame_skill_constraints") or {}
    mapped_role = _frame_skill_role(role, music_section)
    mapped_effects = (constraints.get("effect_mapping") or {}).get(mapped_role, [])
    experience_avoid = set(constraints.get("experience_avoid_effects") or [])
    preferred_effects = [value for value in (constraints.get("preferred_effects") or []) if value not in experience_avoid]
    profile_id = reference_style.get("template_profile_id") or reference_style.get("template")
    if profile_id == "god_face_beat":
        if role in {"opening_hook", "transform_hit", "climax"} or beat_hit:
            return _avoid_recent(["snap_zoom", "zoom_punch", "whip_push", "beat_shake"], recent_effects)
        return _avoid_recent(["zoom_punch", "snap_zoom", "beat_shake"], recent_effects)
    if profile_id == "korean_cold_white":
        return _avoid_recent(["slow_zoom_in", "breathing_zoom", "drift_zoom", "soft_glow"], recent_effects)
    if profile_id == "cinema_mood":
        return _avoid_recent(["drift_zoom", "slow_zoom_in", "pan_left", "pan_right"], recent_effects)
    if beat_hit and music_section == "drop":
        return _avoid_recent(["zoom_punch", "snap_zoom", "whip_push", *mapped_effects, *preferred_effects], recent_effects)
    if mapped_effects:
        return _avoid_recent([*mapped_effects, *preferred_effects], recent_effects)
    if reference_style.get("edit_profile") == "monochrome_to_color_beauty":
        if music_section == "intro":
            return _avoid_recent(["mono_mystery", "soft_blur_reveal", "micro_push"], recent_effects)
        if music_section == "build":
            return _avoid_recent(["clarity_rise", "desaturate_to_color", "micro_push"], recent_effects)
        if music_section == "drop":
            return _avoid_recent(["cool_white_face_glow", "breathing_zoom", "hair_rim_light"], recent_effects)
        return _avoid_recent(["beauty_freeze", "cool_white_face_glow", "micro_push"], recent_effects)
    if music_section == "intro":
        return _avoid_recent(["slow_zoom_in", "drift_zoom", "soft_glow"], recent_effects)
    if music_section == "outro":
        return _avoid_recent(["drift_zoom", "slow_zoom_in", "soft_glow"], recent_effects)
    if role == "transform_hit":
        if intensity == "strong":
            return _avoid_recent(["snap_zoom", "zoom_punch", "whip_push"], recent_effects)
        return "zoom_punch"
    if role in {"opening_hook", "ending"}:
        if motion_profile == "gentle_drift":
            return "drift_zoom"
        return "slow_zoom_in" if index % 2 == 0 else "drift_zoom"
    if role == "climax" and beat_hit:
        if intensity == "strong":
            return _avoid_recent(["zoom_punch", "beat_shake", "whip_push", "snap_zoom"], recent_effects)
        return "zoom_punch" if intensity == "medium" else "soft_glow"
    if role in {"setup", "pre_transform"}:
        if motion_profile == "slow_push":
            return _avoid_recent(["slow_zoom_in", "drift_zoom", "soft_glow"], recent_effects)
        return _avoid_recent(["pan_left", "pan_right", "tilt_up", "drift_zoom"], recent_effects)
    if clip.get("shot_size") in {"closeup", "medium_closeup"}:
        return "soft_glow"
    return "slight_zoom"


def _avoid_recent(options: list[str], recent_values: list[str]) -> str:
    for option in options:
        if option not in recent_values:
            return option
    return options[0]


def _visual_change_strength(effect: str, transition: str, beat_hit: bool, music_section: str) -> float:
    effect_weight = {
        "mono_mystery": 0.35,
        "soft_blur_reveal": 0.35,
        "clarity_rise": 0.55,
        "desaturate_to_color": 0.6,
        "cool_white_face_glow": 0.45,
        "breathing_zoom": 0.4,
        "hair_rim_light": 0.45,
        "beauty_freeze": 0.5,
        "zoom_punch": 0.78,
        "snap_zoom": 0.85,
        "beat_shake": 0.9,
        "whip_push": 0.88,
        "slow_zoom_in": 0.32,
        "drift_zoom": 0.34,
        "soft_glow": 0.34,
        "slight_zoom": 0.22,
    }.get(effect, 0.3)
    transition_weight = {
        "hard_cut": 0.08,
        "crossfade": 0.2,
        "glow_flash": 0.28,
        "flash_white": 0.34,
        "flash_black": 0.28,
        "whip_flash": 0.38,
        "strobe_white": 0.42,
        "soft_wash": 0.32,
        "bloom_blur": 0.46,
        "whip_pan": 0.52,
        "luma_fade": 0.3,
        "zoom_burst": 0.56,
        "spin_blur": 0.58,
        "rotate_flash": 0.54,
        "shake_zoom": 0.6,
    }.get(transition, 0.12)
    beat_bonus = 0.12 if beat_hit else 0.0
    section_bonus = 0.08 if music_section == "drop" else 0.0
    return round(min(1.0, effect_weight + transition_weight + beat_bonus + section_bonus), 3)


def _frame_skill_role(role: str, music_section: str) -> str:
    if role == "opening_hook" or music_section == "intro":
        return "atmosphere_setup"
    if role in {"setup", "pre_transform"} or music_section == "build":
        return "reveal_transition"
    if role in {"transform_hit", "climax"} or music_section == "drop":
        return "core_visual_hold"
    return "memory_point"


def _retrieved_skill_strategy(reference_style: dict) -> dict[str, Any]:
    constraints = reference_style.get("frame_skill_constraints") or {}
    if not constraints:
        return {}
    return {
        "opening_strategy": constraints.get("opening_strategy"),
        "motion_strategy": constraints.get("motion_strategy"),
        "cut_strategy": constraints.get("cut_strategy"),
        "shot_priority": constraints.get("shot_priority"),
        "preferred_style_template": constraints.get("preferred_style_template"),
        "human_preference_strength": constraints.get("human_preference_strength"),
    }


def _caption_for_item(index: int, role: str, reference_style: dict) -> str:
    if reference_style.get("disable_captions") or (reference_style.get("execution_constraints") or {}).get("visual_layers", {}).get("captions") is False:
        return ""
    frequency = reference_style.get("caption_frequency", "low")
    if index == 0:
        return CAPTIONS[0]
    if frequency == "medium" and role in {"opening_hook", "transform_hit", "climax"} and index % 4 == 2:
        return CAPTIONS[index % len(CAPTIONS)]
    if frequency == "low" and index in {2, 6}:
        return CAPTIONS[index % len(CAPTIONS)]
    return ""
