from fastapi import APIRouter, HTTPException

from app.models.schemas import TimelineRequest
from app.services.aspect_ratio import normalize_aspect_ratio
from app.services.duration_policy import project_audio_duration, project_target_duration, visual_duration_before_black_tail
from app.services.editing_intent import parse_editing_intent
from app.services.editing_policy import build_editing_policy
from app.services.harness import assess_timeline_template
from app.services.llm_planner import generate_timeline, repair_god_face_timeline
from app.services.material_diagnosis import diagnose_materials
from app.services.project_store import get_project, save_project
from app.services.reference_analyzer import default_style_template
from app.services.skill_retriever import apply_planner_context_to_style, retrieve_timeline_planner_context
from app.services.skill_registry import build_tracks, load_skills
from app.services.source_usage_planner import apply_source_usage_policy
from app.services.template_profile_catalog import apply_template_profile
from app.services.timeline_quality import build_timeline_quality_report
from app.utils.file_utils import project_asset_dir, project_dir
from app.utils.json_utils import write_json

router = APIRouter(tags=["timeline"])


@router.get("/skills")
def skills():
    return {"skills": load_skills()}


@router.post("/generate/timeline")
def create_timeline(req: TimelineRequest):
    try:
        state = get_project(req.project_id)
        aspect_ratio = normalize_aspect_ratio(req.aspect_ratio or state.aspect_ratio)
        state.aspect_ratio = aspect_ratio
        style = apply_template_profile(state.reference_style or default_style_template(req.style_template), req.style_template)
        style["aspect_ratio"] = aspect_ratio
        style["source_order"] = list(state.videos)
        planner_context = retrieve_timeline_planner_context(
            req.project_id,
            req.style_template,
            candidate_clips=state.candidate_clips,
            beats=state.beats or {},
        )
        style = apply_planner_context_to_style(style, planner_context)
        editing_intent = parse_editing_intent(req.intent_text)
        material_diagnosis = diagnose_materials(state.candidate_clips, state.beats or {})
        editing_policy = build_editing_policy(
            editing_intent,
            material_diagnosis,
            style.get("template_profile") or {},
        )
        style["editing_intent"] = editing_intent
        style["material_diagnosis"] = material_diagnosis
        style["editing_policy"] = editing_policy
        audio_duration = project_audio_duration(state)
        target_duration = float(audio_duration or project_target_duration(state, req.target_duration, style))
        visual_duration = visual_duration_before_black_tail(target_duration, 2.0)
        planner_duration = max(1, int(round(visual_duration)))
        beats = state.beats or {"beats": [i * 0.5 for i in range(1, int(target_duration) * 2)], "strong_beats": [i * 2 for i in range(1, max(2, int(target_duration) // 2))], "target_duration": target_duration, "audio_duration_sec": target_duration}
        timeline = generate_timeline(style, state.candidate_clips, beats, planner_duration, req.use_llm)
        timeline["aspect_ratio"] = aspect_ratio
        timeline["target_duration"] = float(target_duration)
        timeline["visual_duration"] = round(float(visual_duration), 3)
        timeline["duration_policy"] = "priority0_match_full_bgm_tail_2s_black_fade"
        timeline["tail_black_fade"] = {
            "enabled": True,
            "duration": 2.0,
            "start": round(float(visual_duration), 3),
            "end": round(float(target_duration), 3),
            "priority": 0,
            "rule": "No visual clips may occupy the final 2 seconds.",
        }
        timeline["editing_intent"] = editing_intent
        timeline["material_diagnosis"] = material_diagnosis
        timeline["editing_policy"] = editing_policy
        timeline["planner_context"] = planner_context
        timeline["semantic_review"] = _semantic_review_usage(state)
        before_quality = build_timeline_quality_report(timeline, state.videos)
        before_assessment = assess_timeline_template(req.style_template, timeline, before_quality, state, planner_context)
        timeline["quality_report"] = before_quality
        timeline["template_assessment"] = before_assessment
        timeline = repair_god_face_timeline(timeline, state.candidate_clips, beats, visual_duration)
        timeline = apply_source_usage_policy(
            timeline,
            editing_intent.get("source_usage_requests") or [],
            state.videos,
            project_asset_dir("raw_videos", state.project_id),
            style,
            beats,
        )
        timeline = _fill_visual_duration_from_ranked_pool(timeline, state.candidate_clips, visual_duration, beats)
        timeline["target_duration"] = float(target_duration)
        timeline["visual_duration"] = round(float(visual_duration), 3)
        timeline["duration_policy"] = "priority0_match_full_bgm_tail_2s_black_fade"
        timeline["tail_black_fade"] = {
            "enabled": True,
            "duration": 2.0,
            "start": round(float(visual_duration), 3),
            "end": round(float(target_duration), 3),
            "priority": 0,
            "rule": "No visual clips may occupy the final 2 seconds.",
        }
        after_quality = build_timeline_quality_report(timeline, state.videos)
        after_assessment = assess_timeline_template(req.style_template, timeline, after_quality, state, planner_context)
        timeline["editing_intent"] = editing_intent
        timeline["material_diagnosis"] = material_diagnosis
        timeline["editing_policy"] = editing_policy
        timeline["planner_context"] = planner_context
        timeline["semantic_review"] = _semantic_review_usage(state)
        timeline["quality_report"] = after_quality
        timeline["template_assessment"] = after_assessment
        timeline["harness_iteration_report"] = _harness_iteration_report(before_assessment, after_assessment, timeline)
        state.reference_style = style
        state.timeline = timeline
        state.status = "timeline_generated"
        state.progress = max(state.progress, 78)
        save_project(state)
        write_json(project_dir(state.project_id) / "timeline.json", timeline)
        return timeline
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _semantic_review_usage(state) -> dict:
    rows = state.frame_analysis or []
    reviewed_rows = [row for row in rows if row.get("codex_expression")]
    expression_hits = sum(1 for row in reviewed_rows if row.get("expression_tags"))
    action_hits = sum(1 for row in reviewed_rows if row.get("action_name") or row.get("action_tags"))
    return {
        "status": (state.semantic_review or {}).get("status", "not_prepared"),
        "reviewed_frame_count": len(reviewed_rows),
        "total_frame_count": len(rows),
        "reviewed_frame_ratio": round(len(reviewed_rows) / max(1, len(rows)), 3),
        "expression_hit_count": expression_hits,
        "action_hit_count": action_hits,
        "planner_uses_codex_labels": bool(reviewed_rows),
        "contact_sheet_url": (state.semantic_review or {}).get("contact_sheet_url"),
        "manifest_url": (state.semantic_review or {}).get("manifest_url"),
    }


def _fill_visual_duration_from_ranked_pool(
    timeline: dict,
    candidate_clips: list[dict],
    visual_duration: float,
    beats: dict,
) -> dict:
    items = [dict(item) for item in timeline.get("timeline") or []]
    current = _timeline_visual_duration({"timeline": items}) or 0.0
    if current >= visual_duration - 0.05:
        timeline["timeline"] = _trim_items_to_visual_duration(items, visual_duration)
        timeline["tracks"] = build_tracks(timeline["timeline"], timeline.get("applied_skills") or [], beats, float(timeline.get("target_duration") or visual_duration))
        return timeline

    counts: dict[tuple[str, float, float], int] = {}
    for item in items:
        key = _clip_key(item)
        counts[key] = counts.get(key, 0) + 1

    ranked_pool = sorted(candidate_clips or [], key=_ranked_pool_score, reverse=True)
    fill_actions = []
    pool_index = 0
    while current < visual_duration - 0.05 and ranked_pool and pool_index < len(ranked_pool) * 2:
        available = [clip for clip in ranked_pool if counts.get(_clip_key(clip), 0) < 2]
        if not available:
            break
        clip = available[pool_index % len(available)]
        key = _clip_key(clip)
        source_duration = max(0.25, float(clip.get("end", 0)) - float(clip.get("start", 0)))
        remaining = visual_duration - current
        used = min(source_duration, remaining, 1.8 if remaining > 1.8 else remaining)
        if used < 0.1:
            break
        item = {
            "source": clip.get("source"),
            "start": float(clip.get("start", 0)),
            "end": round(float(clip.get("start", 0)) + used, 2),
            "speed": 1.0,
            "effect": "slow_zoom_in" if clip.get("recommended_usage") in {"atmosphere", "establishing"} else "micro_push",
            "transition": "hard_cut",
            "caption": "",
            "beat_align": False,
            "beat_hit": False,
            "music_section": "fill",
            "output_start": round(current, 3),
            "output_end": round(current + used, 3),
            "visual_change_strength": 0.22,
            "role": "duration_completion_fill",
            "shot_size": clip.get("shot_size", "unknown"),
            "subject_position": clip.get("subject_position", "unknown"),
            "crop_center": clip.get("crop_center"),
            "subject_frame": clip.get("subject_frame") or {},
            "subject_fit_mode": clip.get("subject_fit_mode") or "smart_crop",
            "face_count": int(clip.get("face_count") or 0),
            "duration_fill": {
                "priority": 0,
                "reason": "fill_visual_duration_before_tail_black",
                "source_rank_score": round(_ranked_pool_score(clip), 3),
                "reuse_count_after": counts.get(key, 0) + 1,
            },
        }
        items.append(item)
        counts[key] = counts.get(key, 0) + 1
        fill_actions.append({"source": key[0], "start": key[1], "end": key[2], "used": round(used, 3)})
        current += used
        pool_index += 1

    if current < visual_duration - 0.05 and items:
        items[-1]["output_end"] = round(visual_duration, 3)
        fill_actions.append({"type": "extend_last_item", "to": round(visual_duration, 3)})

    timeline["timeline"] = _trim_items_to_visual_duration(items, visual_duration)
    timeline["duration_completion"] = {
        "priority": 0,
        "visual_duration_required": round(visual_duration, 3),
        "visual_duration_after": _timeline_visual_duration({"timeline": timeline["timeline"]}),
        "strategy": "high_to_low_ranked_frame_pool_then_extend_last",
        "max_reuse_per_clip": 2,
        "actions": fill_actions[:20],
    }
    timeline["tracks"] = build_tracks(timeline["timeline"], timeline.get("applied_skills") or [], beats, float(timeline.get("target_duration") or visual_duration))
    return timeline


def _trim_items_to_visual_duration(items: list[dict], visual_duration: float) -> list[dict]:
    kept = []
    for item in items:
        start = float(item.get("output_start") or 0)
        end = float(item.get("output_end") or start)
        if start >= visual_duration:
            continue
        copied = dict(item)
        if end > visual_duration:
            copied["output_end"] = round(visual_duration, 3)
            duration = max(0.05, visual_duration - start)
            source_start = float(copied.get("start") or 0)
            speed = max(0.2, float(copied.get("speed") or 1.0))
            copied["end"] = round(source_start + duration * speed, 2)
        kept.append(copied)
    return kept


def _clip_key(clip: dict) -> tuple[str, float, float]:
    return (str(clip.get("source")), round(float(clip.get("start", 0)), 2), round(float(clip.get("end", 0)), 2))


def _ranked_pool_score(clip: dict) -> float:
    score = float(clip.get("source_balance_score") or clip.get("highlight_score") or 0)
    score += float(clip.get("pose_score") or 0) * 0.25
    if clip.get("recommended_usage") in {"atmosphere", "establishing", "full_body_action", "beat_cut"}:
        score += 1.2
    if clip.get("recommended_usage") == "fallback":
        score -= 0.2
    return score


def _timeline_visual_duration(timeline: dict) -> float | None:
    items = timeline.get("timeline") or []
    if not items:
        return None
    output_ends = []
    for item in items:
        try:
            output_ends.append(float(item.get("output_end") or 0))
        except (TypeError, ValueError):
            continue
    if output_ends and max(output_ends) > 0:
        return round(max(output_ends), 3)
    total = 0.0
    for item in items:
        try:
            total += max(0.05, float(item["end"]) - float(item["start"])) / max(0.2, float(item.get("speed", 1.0) or 1.0))
        except (KeyError, TypeError, ValueError):
            continue
    return round(total, 3) if total > 0 else None


def _harness_iteration_report(before: dict, after: dict, timeline: dict) -> dict:
    before_score = float(before.get("total_score") or 0)
    after_score = float(after.get("total_score") or 0)
    remaining = []
    for item in after.get("dimensions") or []:
        if float(item.get("score") or 0) < 78:
            remaining.append(
                {
                    "id": item.get("id"),
                    "score": item.get("score"),
                    "status": item.get("status"),
                    "label": item.get("label"),
                }
            )
    return {
        "schema": "ai-fancut.harness-iteration-report.v1",
        "template_id": after.get("template_id"),
        "before_score": round(before_score, 2),
        "after_score": round(after_score, 2),
        "delta": round(after_score - before_score, 2),
        "improved": after_score >= before_score,
        "before_readiness": before.get("readiness"),
        "after_readiness": after.get("readiness"),
        "repair_actions": (timeline.get("auto_repair") or {}).get("actions", []),
        "repair_status": (timeline.get("auto_repair") or {}).get("status", "not_run"),
        "remaining_issues": remaining[:6],
    }
