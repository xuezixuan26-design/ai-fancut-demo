import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from app.models.schemas import ProjectState
from app.services.duration_policy import project_target_duration
from app.services.frame_struct_annotation import annotation_quality_report
from app.services.llm_planner import generate_timeline
from app.services.project_store import save_project
from app.services.reference_analyzer import default_style_template
from app.services.skill_retriever import apply_planner_context_to_style, retrieve_timeline_planner_context
from app.services.timeline_quality import build_timeline_quality_report
from app.services.video_renderer import render_video
from app.utils.file_utils import project_asset_dir, project_dir, safe_filename
from app.utils.json_utils import read_json, write_json


DEFAULT_HARNESS_STYLES = [
    "contrast_special",
    "high_energy_outfit_change",
    "god_face_beat",
]


def run_timeline_harness(
    state: ProjectState,
    style_templates: list[str] | None = None,
    target_duration: int | None = None,
) -> dict[str, Any]:
    styles = style_templates or DEFAULT_HARNESS_STYLES
    duration = project_target_duration(state, target_duration, fallback=20)
    beats = state.beats or _fallback_beats(duration)

    runs = []
    for style_name in styles:
        run_id = safe_filename(style_name)
        planner_context = retrieve_timeline_planner_context(
            state.project_id, style_name, candidate_clips=state.candidate_clips, beats=beats
        )
        style = apply_planner_context_to_style(default_style_template(style_name), planner_context)
        style["aspect_ratio"] = state.aspect_ratio
        timeline = generate_timeline(style, state.candidate_clips, beats, duration, use_llm=False)
        timeline["aspect_ratio"] = state.aspect_ratio
        quality = build_timeline_quality_report(timeline, state.videos)
        timeline["quality_report"] = quality
        template_assessment = _template_harness_assessment(style_name, timeline, quality, state, planner_context)
        timeline["template_assessment"] = template_assessment
        score = template_assessment["total_score"]
        evidence = _evidence_summary(state, style_name, timeline, quality, planner_context, rendered=False)
        runs.append(
            {
                "run_id": run_id,
                "style_template": style_name,
                "edit_profile": style.get("edit_profile"),
                "style_fingerprint": timeline.get("style_fingerprint", {}),
                "planner_constraints": planner_context.get("constraints", {}),
                "score": score,
                "template_assessment": template_assessment,
                "explanation": _run_explanation(style_name, score, quality, planner_context),
                "trajectory": _run_trajectory(style_name, planner_context, timeline, quality, evidence, rendered=False),
                "evidence": evidence,
                "version_manifest": _version_manifest(),
                "quality_report": quality,
                "edit_decisions": timeline.get("edit_decisions", {}),
                "effects": _unique_values(timeline, "effect"),
                "transitions": _unique_values(timeline, "transition"),
                "timeline_preview": timeline.get("timeline", [])[:8],
            }
        )

    runs = sorted(runs, key=lambda item: item["score"], reverse=True)
    comparison = _comparison_summary(runs)
    report = {
        "schema": "ai-fancut.harness-report.v1",
        "project_id": state.project_id,
        "created_at": _now_iso(),
        "harness_goal": "record_evaluate_reproduce_debug_agent_pipeline",
        "input_fingerprint": _input_fingerprint(state, styles, duration),
        "version_manifest": _version_manifest(),
        "target_duration": duration,
        "aspect_ratio": state.aspect_ratio,
        "run_count": len(runs),
        "recommended_style": runs[0]["style_template"] if runs else None,
        "comparison_summary": comparison,
        "runs": runs,
    }
    write_json(project_dir(state.project_id) / "harness_report.json", report)
    return report


def run_preview_harness(
    state: ProjectState,
    style_templates: list[str] | None = None,
    target_duration: int = 12,
    render: bool = True,
) -> dict[str, Any]:
    styles = style_templates or DEFAULT_HARNESS_STYLES
    duration = max(3, min(int(target_duration or 12), 30))
    beats = state.beats or _fallback_beats(duration)
    source_dir = project_asset_dir("raw_videos", state.project_id)
    bgm_path = None
    if state.bgm:
        candidate = project_asset_dir("bgm", state.project_id) / state.bgm
        bgm_path = candidate if candidate.exists() else None
    preview_dir = project_asset_dir("outputs", state.project_id) / "harness_previews"
    preview_dir.mkdir(parents=True, exist_ok=True)

    previous_scores = _score_index(state.project_id)
    runs = []
    for style_name in styles:
        run_id = safe_filename(style_name)
        planner_context = retrieve_timeline_planner_context(
            state.project_id, style_name, candidate_clips=state.candidate_clips, beats=beats
        )
        style = apply_planner_context_to_style(default_style_template(style_name), planner_context)
        style["aspect_ratio"] = state.aspect_ratio
        full_timeline = generate_timeline(style, state.candidate_clips, beats, duration, use_llm=False)
        timeline = _limit_timeline(full_timeline, duration)
        timeline["aspect_ratio"] = state.aspect_ratio
        quality = build_timeline_quality_report(timeline, state.videos)
        template_assessment = _template_harness_assessment(style_name, timeline, quality, state, planner_context)
        timeline["template_assessment"] = template_assessment
        score = template_assessment["total_score"]
        human = previous_scores.get(run_id)
        if human and human.get("human_score") is not None:
            score = round(score * 0.7 + float(human["human_score"]) * 10 * 0.3, 2)

        preview_url = None
        output_file = None
        existing_output = preview_dir / f"{run_id}_preview.mp4"
        if render:
            output_path = existing_output
            render_video(state.project_id, timeline, source_dir, bgm_path, output_path, keep_original_audio=False)
            output_file = str(output_path)
            preview_url = f"/api/harness/preview/{state.project_id}/{output_path.name}"
        elif existing_output.exists():
            output_file = str(existing_output)
            preview_url = f"/api/harness/preview/{state.project_id}/{existing_output.name}"

        evidence = _evidence_summary(state, style_name, timeline, quality, planner_context, rendered=bool(output_file))
        runs.append(
            {
                "run_id": run_id,
                "style_template": style_name,
                "edit_profile": style.get("edit_profile"),
                "style_fingerprint": timeline.get("style_fingerprint", {}),
                "planner_constraints": planner_context.get("constraints", {}),
                "score": score,
                "model_score": template_assessment["total_score"],
                "template_assessment": template_assessment,
                "explanation": _run_explanation(style_name, score, quality, planner_context),
                "trajectory": _run_trajectory(style_name, planner_context, timeline, quality, evidence, rendered=bool(output_file)),
                "evidence": evidence,
                "version_manifest": _version_manifest(),
                "human_feedback": human,
                "quality_report": quality,
                "edit_decisions": timeline.get("edit_decisions", {}),
                "effects": _unique_values(timeline, "effect"),
                "transitions": _unique_values(timeline, "transition"),
                "timeline_preview": timeline.get("timeline", [])[:8],
                "preview_file": output_file,
                "preview_url": preview_url,
            }
        )

    runs = sorted(runs, key=lambda item: item["score"], reverse=True)
    comparison = _comparison_summary(runs)
    report = {
        "schema": "ai-fancut.preview-harness-report.v1",
        "project_id": state.project_id,
        "created_at": _now_iso(),
        "harness_goal": "record_evaluate_reproduce_debug_agent_pipeline",
        "input_fingerprint": _input_fingerprint(state, styles, duration),
        "version_manifest": _version_manifest(),
        "target_duration": duration,
        "aspect_ratio": state.aspect_ratio,
        "rendered": bool(render),
        "run_count": len(runs),
        "recommended_style": runs[0]["style_template"] if runs else None,
        "comparison_summary": comparison,
        "runs": runs,
        "operation": [
            "Generate several candidate timelines from reusable skills/templates.",
            "Render each candidate as a short preview under storage/outputs/{project_id}/harness_previews.",
            "Score by repeat risk, source diversity, crop stability, warnings, and optional human feedback.",
        ],
    }
    write_json(project_dir(state.project_id) / "harness_preview_report.json", report)
    write_json(project_dir(state.project_id) / "harness_report.json", report)
    return report


def save_harness_score(
    project_id: str,
    run_id: str,
    human_score: float | None = None,
    liked: list[str] | None = None,
    disliked: list[str] | None = None,
    winner: bool = False,
    notes: str = "",
) -> dict[str, Any]:
    score_path = project_dir(project_id) / "harness_scores.json"
    existing = read_json(score_path) or {"schema": "ai-fancut.harness-scores.v1", "project_id": project_id, "scores": []}
    scores = [item for item in existing.get("scores", []) if item.get("run_id") != run_id]
    if human_score is not None:
        human_score = max(0.0, min(float(human_score), 10.0))
    entry = {
        "run_id": run_id,
        "human_score": human_score,
        "liked": liked or [],
        "disliked": disliked or [],
        "winner": bool(winner),
        "notes": notes,
    }
    scores.append(entry)
    existing["scores"] = scores
    write_json(score_path, existing)
    report = _apply_score_to_report(project_id, entry)
    if report:
        existing["updated_report"] = report
    from app.services.experience_knowledge import record_harness_experience

    experience = record_harness_experience(project_id, entry)
    if experience:
        existing["experience_item"] = experience
    return existing


def promote_harness_run(
    state: ProjectState,
    run_id: str | None = None,
    target_duration: int | None = None,
) -> dict[str, Any]:
    report = read_json(project_dir(state.project_id) / "harness_report.json") or {}
    runs = report.get("runs") or []
    if not runs:
        raise ValueError("Harness report has no runs to promote.")

    selected = _select_promote_run(runs, run_id or report.get("recommended_style"))
    style_name = str(selected.get("style_template") or selected.get("run_id"))
    duration = project_target_duration(state, target_duration or report.get("target_duration"), fallback=20)
    beats = state.beats or _fallback_beats(duration)
    planner_context = retrieve_timeline_planner_context(
        state.project_id, style_name, candidate_clips=state.candidate_clips, beats=beats
    )
    style = apply_planner_context_to_style(default_style_template(style_name), planner_context)
    style["aspect_ratio"] = state.aspect_ratio
    timeline = generate_timeline(style, state.candidate_clips, beats, duration, use_llm=False)
    timeline["aspect_ratio"] = state.aspect_ratio
    if beats.get("audio_duration_sec"):
        timeline["target_duration"] = float(beats["audio_duration_sec"])
        timeline["duration_policy"] = "match_bgm_audio_duration"
    timeline["planner_context"] = planner_context
    timeline["quality_report"] = build_timeline_quality_report(timeline, state.videos)
    timeline["template_assessment"] = _template_harness_assessment(
        style_name,
        timeline,
        timeline["quality_report"],
        state,
        planner_context,
    )
    timeline["promoted_from_harness"] = {
        "run_id": selected.get("run_id") or selected.get("style_template"),
        "style_template": style_name,
        "score": selected.get("score"),
        "model_score": selected.get("model_score"),
        "human_feedback": selected.get("human_feedback"),
        "comparison_winner": report.get("recommended_style"),
    }

    state.reference_style = style
    state.timeline = timeline
    state.status = "timeline_promoted"
    state.progress = max(state.progress, 82)
    save_project(state)
    write_json(project_dir(state.project_id) / "timeline.json", timeline)
    write_json(project_dir(state.project_id) / "promoted_harness_timeline.json", timeline)
    return {
        "schema": "ai-fancut.harness-promote.v1",
        "project_id": state.project_id,
        "promoted_style": style_name,
        "target_duration": duration,
        "timeline_items": len(timeline.get("timeline", [])),
        "quality_report": timeline.get("quality_report"),
        "timeline": timeline,
    }


def _fallback_beats(duration: int) -> dict[str, Any]:
    return {
        "beats": [round(i * 0.5, 3) for i in range(1, duration * 2)],
        "strong_beats": [round(i * 2.0, 3) for i in range(1, max(2, duration // 2))],
        "target_duration": duration,
    }


def _select_promote_run(runs: list[dict[str, Any]], run_id: str | None) -> dict[str, Any]:
    if run_id:
        for run in runs:
            if str(run.get("run_id") or run.get("style_template")) == str(run_id) or str(run.get("style_template")) == str(run_id):
                return run
    return runs[0]


def _score_timeline(quality: dict[str, Any]) -> float:
    score = 100.0
    score += float(quality.get("timeline_source_diversity") or 0) * 12
    score += float(quality.get("timeline_source_family_diversity") or 0) * 10
    score += float(quality.get("crop_center_coverage") or 0) * 8
    score -= float(quality.get("top_source_share") or 0) * 18
    score -= float(quality.get("top_source_family_share") or 0) * 14
    score -= float(quality.get("consecutive_repeat_count") or 0) * 3
    score -= float(quality.get("effect_repeat_count") or 0) * 2
    score -= float(quality.get("transition_repeat_count") or 0) * 1.5
    score += (float(quality.get("music_picture_score") or 100) - 100) * 0.45
    score -= len(((quality.get("slow_motion") or {}).get("violations") or [])) * 6
    score -= len(quality.get("warnings") or []) * 4
    return round(max(0.0, score), 2)


def _template_harness_assessment(
    style_name: str,
    timeline: dict[str, Any],
    quality: dict[str, Any],
    state: ProjectState,
    planner_context: dict[str, Any],
) -> dict[str, Any]:
    template_id = str(style_name or (timeline.get("template_profile") or {}).get("template_id") or "")
    generic_score = _score_timeline(quality)
    if template_id == "contrast_special":
        dimensions = _contrast_dimensions(timeline, quality)
        focus = "A/B contrast turn, single bridge, source-family order, reveal lift"
    elif template_id == "high_energy_outfit_change":
        dimensions = _outfit_change_dimensions(timeline, quality, state)
        focus = "multi-stage outfit switching, pose/action proxy consistency, hard beat cuts"
    elif template_id == "god_face_beat":
        dimensions = _god_face_dimensions(timeline, quality)
        focus = "face-first impact, short beat-locked shots, strong visual memory points"
    else:
        dimensions = _generic_dimensions(quality)
        focus = "generic timeline quality"

    weighted = sum(float(item["score"]) * float(item["weight"]) for item in dimensions)
    weight_sum = sum(float(item["weight"]) for item in dimensions) or 1.0
    template_score = weighted / weight_sum
    total_score = round(_clamp_score(generic_score * 0.35 + template_score * 0.65), 2)
    gate = _harness_gate(template_id, dimensions, quality)
    next_actions = _assessment_next_actions(dimensions, gate, planner_context)
    return {
        "schema": "ai-fancut.harness-template-assessment.v1",
        "template_id": template_id,
        "template_focus": focus,
        "total_score": total_score,
        "generic_score": generic_score,
        "template_score": round(template_score, 2),
        "readiness": _readiness(total_score, gate),
        "hard_gates": gate,
        "dimensions": dimensions,
        "next_actions": next_actions,
        "authority": "Harness reranks and explains candidates; hard template/render rules still win.",
    }


def assess_timeline_template(
    style_template: str,
    timeline: dict[str, Any],
    quality: dict[str, Any],
    state: ProjectState,
    planner_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return _template_harness_assessment(style_template, timeline, quality, state, planner_context or {})


def _contrast_dimensions(timeline: dict[str, Any], quality: dict[str, Any]) -> list[dict[str, Any]]:
    items = timeline.get("timeline", []) or []
    template_quality = quality.get("template_quality") or {}
    music = quality.get("music_picture") or {}
    bridge_count = int(template_quality.get("bridge_count") or 0)
    family_diversity = float(quality.get("timeline_source_family_diversity") or 0)
    top_family_share = float(quality.get("top_source_family_share") or 0)
    duration_violations = len(template_quality.get("shot_duration_violations") or [])
    bridge_ok = bridge_count == 1 and bool(template_quality.get("bridge_duration_compliant"))
    order_ok = not bool(template_quality.get("cross_interleave_indexes"))
    bridge_match = timeline.get("contrast_bridge_match") or {}
    bridge_score = float(bridge_match.get("transition_score") or bridge_match.get("contrast_score") or 0)
    if bridge_score <= 0:
        bridge_score = 1.0 if bridge_ok else 0.35
    return [
        _dimension("single_bridge", "single contrast bridge", 100 if bridge_ok else max(0, 55 - abs(bridge_count - 1) * 25), 0.24, {"bridge_count": bridge_count, "bridge_duration_compliant": bridge_ok}),
        _dimension("ab_order", "A setup before B reveal", 100 if order_ok else 35, 0.18, {"cross_interleave_indexes": template_quality.get("cross_interleave_indexes") or []}),
        _dimension("source_balance", "two source families stay visible", _score_range(family_diversity, 0.5, 1.0) * 0.55 + _inverse_score(top_family_share, 0.62, 0.9) * 0.45, 0.18, {"family_diversity": family_diversity, "top_family_share": top_family_share}),
        _dimension("bridge_anchor", "transition anchor contrast strength", _clamp_score(bridge_score * 100), 0.16, {"bridge_match": bridge_match}),
        _dimension("reveal_lift", "visual lift after the turn", _clamp_score(float(music.get("drop_visual_change_avg") or 0) * 100), 0.14, {"drop_visual_change_avg": music.get("drop_visual_change_avg")}),
        _dimension("shot_duration", "contrast shot duration contract", max(0, 100 - duration_violations * 18), 0.10, {"duration_violations": duration_violations, "item_count": len(items)}),
    ]


def _outfit_change_dimensions(timeline: dict[str, Any], quality: dict[str, Any], state: ProjectState) -> list[dict[str, Any]]:
    items = timeline.get("timeline", []) or []
    transitions = [str(item.get("transition") or "hard_cut") for item in items]
    forbidden = {"crossfade", "soft_wash", "luma_fade", "long_mask_reveal", "long_soft_dissolve"}
    allowed = {"hard_cut", "flash_white", "flash_black", "whip_flash", "instant_zoom", "snap_zoom", ""}
    forbidden_count = sum(1 for value in transitions if value in forbidden)
    allowed_ratio = sum(1 for value in transitions if value in allowed) / max(1, len(transitions))
    family_count = len({str(item.get("source_family") or item.get("source") or "") for item in items if item.get("source")})
    available_family_count = int(quality.get("available_source_families") or 0)
    body_items = [item for item in items if str(item.get("shot_size") or "") in {"half_body", "full_body", "medium_closeup", "user_original"}]
    body_complete = len(body_items) / max(1, len(items))
    switch_meta = [item.get("outfit_change") or {} for item in items if item.get("outfit_change")]
    pose_values = [_safe_float(meta.get("pose_similarity"), 0.0) for meta in switch_meta]
    outfit_values = [_safe_float(meta.get("outfit_diff_score"), 0.0) for meta in switch_meta]
    switch_scores = [_safe_float(meta.get("switch_candidate_score"), 0.0) for meta in switch_meta]
    energy = _avg_visual_change(items)
    music = quality.get("music_picture") or {}
    beat_score = _clamp_score(float(music.get("strong_beat_hit_rate") or 0) * 100) * 0.65 + min(100.0, energy * 100) * 0.35
    action_match = _clamp_score((_avg(pose_values) or 0.0) * 100) if pose_values else _clamp_score((_avg(switch_scores) or 0.0))
    outfit_diff = _clamp_score((_avg(outfit_values) or 0.0) * 100) if outfit_values else _score_range(max(family_count, available_family_count), 2.0, 4.0)
    transition_clean = max(0, allowed_ratio * 100 - forbidden_count * 25)
    annotation_report = annotation_quality_report(state.candidate_clips or [])
    annotation_score = _outfit_annotation_quality_score(annotation_report)
    return [
        _dimension("action_match_score", "pose similarity and motion continuity at outfit switch points", action_match, 0.22, {"pose_similarity_avg": round(_avg(pose_values) or 0, 3), "switch_score_avg": round(_avg(switch_scores) or 0, 2), "switch_count": len(switch_meta)}),
        _dimension("outfit_difference_score", "adjacent switch outfits/stages are visually distinct", outfit_diff, 0.18, {"outfit_diff_avg": round(_avg(outfit_values) or 0, 3), "timeline_family_count": family_count, "available_family_count": available_family_count}),
        _dimension("beat_transform_alignment", "switches align to strong beats and action peaks", beat_score, 0.18, {"strong_beat_hit_rate": music.get("strong_beat_hit_rate"), "avg_visual_change_strength": round(energy, 3)}),
        _dimension("body_completeness", "switch frames keep body/face usable and avoid extreme long shots", body_complete * 100, 0.12, {"body_complete_ratio": round(body_complete, 3), "item_count": len(items)}),
        _dimension("transition_cleanliness", "clean match-cut transition policy without long flashy abuse", transition_clean, 0.08, {"allowed_ratio": round(allowed_ratio, 3), "forbidden_transition_count": forbidden_count, "transitions": transitions[:12]}),
        _dimension("source_diversity", "uses multiple stage sources without single-source repetition", _score_range(max(family_count, available_family_count), 2.0, 4.0), 0.07, {"timeline_family_count": family_count, "available_family_count": available_family_count}),
        _dimension("frame_annotation_quality", "Codex frame labels include usable skeleton, outfit, motion peak and bad-frame signals", annotation_score, 0.15, annotation_report),
    ]


def _god_face_dimensions(timeline: dict[str, Any], quality: dict[str, Any]) -> list[dict[str, Any]]:
    items = timeline.get("timeline", []) or []
    music = quality.get("music_picture") or {}
    drop_items = _section_items(items, 0.4, 0.86)
    outro_items = _section_items(items, 0.86, 1.0) or items[-1:]
    close_ratio = _shot_ratio(drop_items or items, {"closeup", "medium_closeup"})
    face_complete_proxy = _face_completeness_proxy(items, quality)
    duration_fit = _duration_fit_ratio(drop_items or items, 0.3, 0.8)
    allowed = {"flash_white", "whip_flash", "zoom_burst", "shake_zoom", "flash_zoom", "hard_cut", ""}
    forbidden = {"crossfade", "soft_wash", "luma_fade", "fade", "fade_in_out", "slow_wipe"}
    transitions = [str(item.get("transition") or "") for item in items]
    forbidden_count = sum(1 for value in transitions if value in forbidden)
    transition_score = max(0.0, 100 - forbidden_count * 35 - sum(1 for value in transitions if value not in allowed and value not in forbidden) * 8)
    pulse_score = _god_face_pulse_zoom_score(items)
    color_score = _god_face_color_safety_score(timeline, quality)
    climax_density = duration_fit * 65 + _clamp_score(float(music.get("drop_visual_change_avg") or 0) * 100) * 0.35
    ending_score = _god_face_ending_score(outro_items)
    visual_impact = _avg_visual_change(items)
    return [
        _dimension("closeup_ratio", "drop closeup / medium-closeup compliance", _score_range(close_ratio, 0.45, 0.70), 0.15, {"drop_closeup_ratio": round(close_ratio, 3), "drop_item_count": len(drop_items)}),
        _dimension("face_completeness", "complete unobstructed face proxy", face_complete_proxy * 100, 0.15, {"face_completeness_proxy": round(face_complete_proxy, 3), "crop_center_coverage": quality.get("crop_center_coverage"), "pending": "face_complete_score labels"}),
        _dimension("beat_hit_alignment", "strong beats align with visual peaks", _clamp_score(float(music.get("strong_beat_hit_rate") or 0) * 100) * 0.65 + visual_impact * 35, 0.15, {"strong_beat_hit_rate": music.get("strong_beat_hit_rate"), "avg_visual_change_strength": round(visual_impact, 3), "pending": "expression/action peak labels"}),
        _dimension("pulse_zoom_usage", "pulse zoom only on climax downbeats", pulse_score, 0.10, {"pulse_like_count": _pulse_like_count(items), "drop_item_count": len(drop_items), "pending": "beat-level pulse timing"}),
        _dimension("color_grading_safety", "face-safe luminous stage grade", color_score, 0.10, {"color_grade": timeline.get("color_grade"), "render_profile": (timeline.get("render_profile") or {}).get("filter"), "pending": "skin_color_shift/overexposed/dark_crush labels"}),
        _dimension("climax_density", "dense but layered drop rhythm", climax_density, 0.10, {"drop_duration_fit_ratio": round(duration_fit, 3), "drop_visual_change_avg": music.get("drop_visual_change_avg")}),
        _dimension("ending_memory_frame", "clean long memory-frame ending", ending_score, 0.10, {"outro_item_count": len(outro_items), "last_duration": _item_output_duration(outro_items[-1]) if outro_items else 0}),
        _dimension("forbidden_transition_count", "no soft fades or slow transitions", transition_score, 0.15, {"forbidden_transition_count": forbidden_count, "transitions": transitions[:12]}),
    ]


def _outfit_annotation_quality_score(report: dict[str, Any]) -> float:
    if report.get("status") == "missing":
        return 35.0
    skeleton = float(report.get("skeleton_recall_proxy") or 0)
    peak = float(report.get("motion_peak_ratio") or 0)
    outfit_count = float(report.get("outfit_signature_count") or 0)
    bad_ratio = float(report.get("bad_frame_detection_proxy") or 0)
    peak_score = _score_range(peak, 0.03, 0.22) / 100
    outfit_score = min(1.0, outfit_count / 3)
    bad_frame_score = min(1.0, bad_ratio / 0.35) if bad_ratio > 0 else 0.5
    return _clamp_score((skeleton * 0.35 + peak_score * 0.25 + outfit_score * 0.25 + bad_frame_score * 0.15) * 100)


def _section_items(items: list[dict[str, Any]], start_ratio: float, end_ratio: float) -> list[dict[str, Any]]:
    if not items:
        return []
    total = max((float(item.get("output_end") or 0) for item in items), default=0.0)
    if total <= 0:
        total = sum(_item_output_duration(item) for item in items)
    if total <= 0:
        return []
    start_at = total * start_ratio
    end_at = total * end_ratio
    selected = []
    cursor = 0.0
    for item in items:
        item_start = float(item.get("output_start") if item.get("output_start") is not None else cursor)
        item_end = float(item.get("output_end") if item.get("output_end") is not None else item_start + _item_output_duration(item))
        cursor = item_end
        midpoint = (item_start + item_end) / 2
        if start_at <= midpoint < end_at:
            selected.append(item)
    return selected


def _face_completeness_proxy(items: list[dict[str, Any]], quality: dict[str, Any]) -> float:
    if not items:
        return 0.0
    explicit = []
    for item in items:
        frame = item.get("subject_frame") or {}
        value = item.get("face_complete_score") or frame.get("face_complete_score")
        if value is not None:
            try:
                explicit.append(float(value))
            except (TypeError, ValueError):
                pass
    if explicit:
        return max(0.0, min(1.0, sum(explicit) / len(explicit)))
    close_ratio = _shot_ratio(items, {"closeup", "medium_closeup"})
    crop = float(quality.get("crop_center_coverage") or 0)
    return max(0.0, min(1.0, close_ratio * 0.55 + crop * 0.45))


def _pulse_like_count(items: list[dict[str, Any]]) -> int:
    pulse_effects = {"zoom_punch", "snap_zoom", "beat_shake", "whip_push", "slowmo_beat_freeze"}
    return sum(1 for item in items if str(item.get("effect") or "") in pulse_effects)


def _god_face_pulse_zoom_score(items: list[dict[str, Any]]) -> float:
    if not items:
        return 0.0
    drop_items = _section_items(items, 0.4, 0.86)
    intro_outro = [item for item in items if item not in drop_items]
    pulse_count = _pulse_like_count(items)
    drop_pulse_count = _pulse_like_count(drop_items)
    outside_pulse_count = _pulse_like_count(intro_outro)
    if pulse_count == 0:
        return 45.0
    drop_ratio = drop_pulse_count / max(1, pulse_count)
    density = min(1.0, drop_pulse_count / max(1, len(drop_items) * 0.55))
    return max(0.0, min(100.0, drop_ratio * 65 + density * 35 - outside_pulse_count * 18))


def _god_face_color_safety_score(timeline: dict[str, Any], quality: dict[str, Any]) -> float:
    warnings = " ".join(str(item).lower() for item in quality.get("warnings") or [])
    penalty = 0.0
    for token in ["overexpose", "dark", "color", "skin", "saturation"]:
        if token in warnings:
            penalty += 10
    grade = str(timeline.get("color_grade") or (timeline.get("render_profile") or {}).get("filter") or "")
    preset_bonus = 8 if "god_face_beat_universal_stage_color_grading" in grade else 0
    return max(0.0, min(100.0, 82 + preset_bonus - penalty))


def _god_face_ending_score(outro_items: list[dict[str, Any]]) -> float:
    if not outro_items:
        return 0.0
    last = outro_items[-1]
    duration = _item_output_duration(last)
    shot_size = str(last.get("shot_size") or "")
    effect = str(last.get("effect") or "")
    transition = str(last.get("transition") or "")
    score = 0.0
    score += _score_range(duration, 0.55, 1.0) * 45
    score += 30 if shot_size in {"closeup", "medium_closeup"} else 12 if shot_size == "half_body" else 0
    score += 18 if effect in {"slow_zoom_in", "breathing_zoom", "beauty_freeze", "soft_glow", "slight_zoom"} else 6
    score += 7 if transition in {"", "hard_cut", "flash_white"} else -10
    return max(0.0, min(100.0, score))


def _generic_dimensions(quality: dict[str, Any]) -> list[dict[str, Any]]:
    music = quality.get("music_picture") or {}
    return [
        _dimension("music_picture", "music-picture relation", float(quality.get("music_picture_score") or 0), 0.35, music),
        _dimension("source_diversity", "source diversity", float(quality.get("timeline_source_diversity") or 0) * 100, 0.25, {"timeline_source_diversity": quality.get("timeline_source_diversity")}),
        _dimension("crop_stability", "subject crop stability", float(quality.get("crop_center_coverage") or 0) * 100, 0.20, {"crop_center_coverage": quality.get("crop_center_coverage")}),
        _dimension("repeat_control", "repeat control", _inverse_score(float(quality.get("effect_repeat_count") or 0) + float(quality.get("transition_repeat_count") or 0), 0.0, 5.0), 0.20, {"effect_repeat_count": quality.get("effect_repeat_count"), "transition_repeat_count": quality.get("transition_repeat_count")}),
    ]


def _dimension(
    dim_id: str,
    label: str,
    score: float,
    weight: float,
    evidence: dict[str, Any],
) -> dict[str, Any]:
    score_value = round(_clamp_score(score), 2)
    return {
        "id": dim_id,
        "label": label,
        "score": score_value,
        "weight": weight,
        "status": "pass" if score_value >= 82 else "review" if score_value >= 62 else "weak",
        "evidence": evidence,
    }


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _avg(values: list[float]) -> float | None:
    clean = [float(value) for value in values if value is not None]
    return sum(clean) / len(clean) if clean else None


def _harness_gate(template_id: str, dimensions: list[dict[str, Any]], quality: dict[str, Any]) -> dict[str, Any]:
    failures = []
    warnings = list(quality.get("warnings") or [])[:8]
    by_id = {item["id"]: item for item in dimensions}
    if template_id == "contrast_special":
        if by_id.get("single_bridge", {}).get("score", 0) < 82:
            failures.append("contrast_special_requires_exactly_one_valid_bridge")
        if by_id.get("ab_order", {}).get("score", 0) < 82:
            failures.append("setup_and_reveal_order_is_broken")
    elif template_id == "high_energy_outfit_change":
        if by_id.get("source_diversity", {}).get("score", 0) < 62:
            failures.append("not_enough_stage_or_outfit_variety")
        if by_id.get("transition_cleanliness", {}).get("score", 0) < 62:
            failures.append("outfit_change_uses_soft_or_forbidden_transitions")
        if by_id.get("action_match_score", {}).get("score", 0) < 50:
            failures.append("outfit_change_pose_matching_is_weak")
    elif template_id == "god_face_beat":
        if by_id.get("closeup_ratio", {}).get("score", 0) < 62:
            failures.append("god_face_requires_more_closeup_material")
        if by_id.get("beat_hit_alignment", {}).get("score", 0) < 55:
            failures.append("beat_locked_visual_hits_are_weak")
        if by_id.get("forbidden_transition_count", {}).get("score", 0) < 82:
            failures.append("god_face_forbids_soft_or_slow_transitions")
        if by_id.get("ending_memory_frame", {}).get("score", 0) < 62:
            failures.append("god_face_needs_clean_memory_frame_ending")
    return {
        "status": "blocked" if failures else "pass_with_review" if warnings else "pass",
        "failures": failures,
        "warnings": warnings,
    }


def _assessment_next_actions(
    dimensions: list[dict[str, Any]],
    gate: dict[str, Any],
    planner_context: dict[str, Any],
) -> list[str]:
    actions = []
    for item in sorted(dimensions, key=lambda value: float(value.get("score") or 0))[:3]:
        if float(item.get("score") or 0) >= 78:
            continue
        actions.append(f"improve_{item['id']}")
    if gate.get("failures"):
        actions.extend([f"fix_{failure}" for failure in gate["failures"][:3]])
    constraints = planner_context.get("constraints") or {}
    if constraints.get("experience_avoid_transitions"):
        actions.append("avoid_transitions_from_negative_experience")
    return _unique(actions)[:6]


def _readiness(score: float, gate: dict[str, Any]) -> str:
    if gate.get("status") == "blocked":
        return "blocked"
    if score >= 88:
        return "ready"
    if score >= 74:
        return "usable_with_review"
    return "needs_iteration"


def _unique_values(timeline: dict[str, Any], key: str) -> list[str]:
    values = []
    for item in timeline.get("timeline", []) or []:
        value = str(item.get(key, ""))
        if value and value not in values:
            values.append(value)
    return values


def _unique(items: list[str]) -> list[str]:
    values = []
    for item in items:
        if item not in values:
            values.append(item)
    return values


def _run_explanation(
    style_name: str,
    score: float,
    quality: dict[str, Any],
    planner_context: dict[str, Any],
) -> dict[str, Any]:
    music = quality.get("music_picture") or {}
    positives = []
    negatives = []
    if quality.get("timeline_source_diversity", 0) >= 0.8:
        positives.append("素材覆盖较均衡")
    if quality.get("crop_center_coverage", 0) >= 0.85:
        positives.append("主体裁切信息完整")
    if music.get("strong_beat_hit_rate", 0) >= 0.7:
        positives.append("强拍有明确视觉变化")
    if music.get("drop_visual_change_avg", 0) >= 0.6:
        positives.append("drop 段视觉抬升明显")
    if planner_context.get("constraints"):
        positives.append("已应用 frame-to-edit 检索约束")

    if quality.get("top_source_share", 0) > 0.42:
        negatives.append("单一素材占比偏高")
    if quality.get("effect_repeat_count", 0) > 0:
        negatives.append("存在连续效果重复")
    if quality.get("transition_repeat_count", 0) > 0:
        negatives.append("存在连续转场重复")
    if music.get("weak_section_overcut_count", 0) > 1:
        negatives.append("弱段强效果偏多")
    if music.get("strong_beat_hit_rate", 1) < 0.55:
        negatives.append("强拍视觉反馈不足")

    return {
        "style_template": style_name,
        "score_note": _score_note(score),
        "why_good": positives[:5],
        "why_risky": negatives[:5],
        "music_picture": {
            "score": quality.get("music_picture_score"),
            "strong_beat_hit_rate": music.get("strong_beat_hit_rate"),
            "drop_visual_change_avg": music.get("drop_visual_change_avg"),
            "weak_section_overcut_count": music.get("weak_section_overcut_count"),
        },
        "selected_constraints": {
            "opening_strategy": (planner_context.get("constraints") or {}).get("opening_strategy"),
            "cut_strategy": (planner_context.get("constraints") or {}).get("cut_strategy"),
            "motion_strategy": (planner_context.get("constraints") or {}).get("motion_strategy"),
        },
    }


def _run_trajectory(
    style_name: str,
    planner_context: dict[str, Any],
    timeline: dict[str, Any],
    quality: dict[str, Any],
    evidence: dict[str, Any],
    rendered: bool,
) -> list[dict[str, Any]]:
    constraints = planner_context.get("constraints") or {}
    items = timeline.get("timeline", []) or []
    return [
        _trace_step(
            1,
            "input_sample",
            "Need candidate edit variants before choosing a final vertical-domain edit.",
            "load_project_assets",
            {
                "candidate_clip_count": evidence["inputs"]["candidate_clip_count"],
                "source_count": evidence["inputs"]["source_count"],
                "target_duration": timeline.get("target_duration"),
                "aspect_ratio": timeline.get("aspect_ratio"),
            },
            ["project_state", "candidate_clips", "beats"],
        ),
        _trace_step(
            2,
            "skill_retrieval",
            "Retrieve reusable editing constraints and prior preference signals for this style.",
            "retrieve_timeline_planner_context",
            {
                "style_template": style_name,
                "constraint_keys": sorted(constraints.keys())[:12],
                "harness_scores_seen": (planner_context.get("sources") or {}).get("harness_scores"),
                "has_prior_report": (planner_context.get("sources") or {}).get("harness_report"),
            },
            ["skill_registry", "frame_skills", "project_memory", "harness_scores"],
        ),
        _trace_step(
            3,
            "timeline_planning",
            "Generate a timeline from selected clips, BGM beats, style constraints, aspect ratio, and slow-motion policy.",
            "generate_timeline",
            {
                "timeline_items": len(items),
                "effects": _unique_values(timeline, "effect")[:8],
                "transitions": _unique_values(timeline, "transition")[:8],
                "slow_motion": (quality.get("slow_motion") or {}),
            },
            ["timeline", "style_fingerprint", "edit_decisions"],
        ),
        _trace_step(
            4,
            "evidence_verification",
            "Verify the edit can be explained by measurable evidence instead of only final output impression.",
            "build_timeline_quality_report",
            {
                "warnings": quality.get("warnings", []),
                "music_picture": quality.get("music_picture", {}),
                "source_usage": quality.get("source_usage", {}),
                "source_family_usage": quality.get("source_family_usage", {}),
                "crop_center_coverage": quality.get("crop_center_coverage"),
            },
            ["quality_report", "music_picture", "slow_motion_report"],
        ),
        _trace_step(
            5,
            "scoring",
            "Score candidates for regression comparison and later human override.",
            "score_timeline",
            {
                "model_score_inputs": evidence["score_inputs"],
                "score_formula": "diversity + crop + music_picture - repeats - warnings - slow_motion_violations",
            },
            ["quality_report", "score"],
        ),
        _trace_step(
            6,
            "render_or_replay",
            "Render preview when requested; otherwise keep deterministic timeline for replay/debug.",
            "render_video" if rendered else "skip_render",
            {"rendered": rendered},
            ["preview_file", "timeline_preview"],
        ),
    ]


def _trace_step(
    index: int,
    name: str,
    thought: str,
    action: str,
    observation: dict[str, Any],
    evidence_refs: list[str],
) -> dict[str, Any]:
    return {
        "step": index,
        "name": name,
        "thought": thought,
        "action": action,
        "observation": observation,
        "evidence_refs": evidence_refs,
        "status": "ok",
    }


def _evidence_summary(
    state: ProjectState,
    style_name: str,
    timeline: dict[str, Any],
    quality: dict[str, Any],
    planner_context: dict[str, Any],
    rendered: bool,
) -> dict[str, Any]:
    music = quality.get("music_picture") or {}
    slow = quality.get("slow_motion") or {}
    return {
        "style_template": style_name,
        "inputs": {
            "project_id": state.project_id,
            "aspect_ratio": timeline.get("aspect_ratio") or state.aspect_ratio,
            "source_count": len(state.videos),
            "candidate_clip_count": len(state.candidate_clips or []),
            "has_bgm": bool(state.bgm),
            "has_reference": bool(state.reference),
        },
        "retrieval": {
            "sources": planner_context.get("sources") or {},
            "constraints": planner_context.get("constraints") or {},
        },
        "timeline": {
            "target_duration": timeline.get("target_duration"),
            "item_count": len(timeline.get("timeline", []) or []),
            "effects": _unique_values(timeline, "effect"),
            "transitions": _unique_values(timeline, "transition"),
            "slow_clip_indexes": slow.get("slow_clip_indexes", []),
        },
        "verification": {
            "warnings": quality.get("warnings", []),
            "music_picture_score": quality.get("music_picture_score"),
            "strong_beat_hit_rate": music.get("strong_beat_hit_rate"),
            "drop_visual_change_avg": music.get("drop_visual_change_avg"),
            "slow_motion_violations": slow.get("violations", []),
            "template_assessment": timeline.get("template_assessment") or {},
        },
        "score_inputs": {
            "timeline_source_diversity": quality.get("timeline_source_diversity"),
            "timeline_source_family_diversity": quality.get("timeline_source_family_diversity"),
            "crop_center_coverage": quality.get("crop_center_coverage"),
            "top_source_share": quality.get("top_source_share"),
            "top_source_family_share": quality.get("top_source_family_share"),
            "effect_repeat_count": quality.get("effect_repeat_count"),
            "transition_repeat_count": quality.get("transition_repeat_count"),
            "warning_count": len(quality.get("warnings") or []),
            "slow_motion_violation_count": len(slow.get("violations") or []),
        },
        "rendered": rendered,
    }


def _version_manifest() -> dict[str, Any]:
    return {
        "schema": "ai-fancut.harness-version.v1",
        "harness": "trajectory-evidence-v1",
        "planner": "local_timeline_planner_with_slow_motion_policy_v1",
        "quality_verifier": "timeline_quality_music_picture_slow_motion_v1",
        "renderer": "ffmpeg_segment_renderer_v2",
        "scoring": "model_score_with_human_override_v1",
    }


def _input_fingerprint(state: ProjectState, styles: list[str], duration: int) -> str:
    payload = {
        "project_id": state.project_id,
        "aspect_ratio": state.aspect_ratio,
        "videos": state.videos,
        "bgm": state.bgm,
        "reference": state.reference,
        "candidate_clip_count": len(state.candidate_clips or []),
        "beats_count": len((state.beats or {}).get("beats", [])),
        "strong_beats_count": len((state.beats or {}).get("strong_beats", [])),
        "styles": styles,
        "duration": duration,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _score_note(score: float) -> str:
    if score >= 95:
        return "recommended"
    if score >= 84:
        return "usable_with_review"
    return "needs_iteration"


def _comparison_summary(runs: list[dict[str, Any]]) -> dict[str, Any]:
    if not runs:
        return {"winner": None, "main_differences": [], "next_actions": []}
    winner = runs[0]
    differences = []
    for run in runs[1:4]:
        differences.append(
            {
                "style_template": run.get("style_template"),
                "score_delta": round(float(winner.get("score", 0)) - float(run.get("score", 0)), 2),
                "winner_advantage": _advantage(winner, run),
            }
        )
    next_actions = []
    winner_quality = winner.get("quality_report") or {}
    if winner_quality.get("effect_repeat_count", 0):
        next_actions.append("降低连续效果重复")
    if (winner_quality.get("music_picture") or {}).get("drop_visual_change_avg", 1) < 0.6:
        next_actions.append("提高 drop 段视觉变化")
    if winner_quality.get("top_source_share", 0) > 0.42:
        next_actions.append("增加素材轮换冷却")
    return {
        "winner": winner.get("style_template"),
        "winner_score": winner.get("score"),
        "main_differences": differences,
        "next_actions": next_actions or ["保留当前候选作为主版本，再做人工评分确认"],
    }


def _advantage(winner: dict[str, Any], other: dict[str, Any]) -> list[str]:
    win_q = winner.get("quality_report") or {}
    other_q = other.get("quality_report") or {}
    reasons = []
    if win_q.get("music_picture_score", 0) > other_q.get("music_picture_score", 0):
        reasons.append("音乐画面关系更强")
    if win_q.get("effect_repeat_count", 0) < other_q.get("effect_repeat_count", 0):
        reasons.append("效果重复更少")
    if win_q.get("top_source_share", 1) < other_q.get("top_source_share", 1):
        reasons.append("素材使用更均衡")
    if win_q.get("crop_center_coverage", 0) > other_q.get("crop_center_coverage", 0):
        reasons.append("主体裁切更稳定")
    return reasons or ["综合分更高"]


def _limit_timeline(timeline: dict[str, Any], target_duration: int) -> dict[str, Any]:
    copied = dict(timeline)
    limited = []
    elapsed = 0.0
    for raw in timeline.get("timeline", []) or []:
        item = dict(raw)
        try:
            start = float(item.get("start", 0))
            end = float(item.get("end", start + 0.1))
            speed = max(0.2, min(4.0, float(item.get("speed", 1.0) or 1.0)))
        except (TypeError, ValueError):
            continue
        source_duration = max(0.05, end - start)
        output_duration = source_duration / speed
        if elapsed + output_duration > target_duration:
            remaining = max(0.25, target_duration - elapsed)
            item["end"] = round(start + remaining * speed, 3)
            limited.append(item)
            break
        limited.append(item)
        elapsed += output_duration
        if elapsed >= target_duration:
            break
    copied["timeline"] = limited
    copied["target_duration"] = target_duration
    return copied


def _duration_fit_ratio(items: list[dict[str, Any]], min_duration: float, max_duration: float) -> float:
    if not items:
        return 0.0
    fit = 0
    for item in items:
        duration = _item_output_duration(item)
        if min_duration <= duration <= max_duration:
            fit += 1
    return fit / len(items)


def _item_output_duration(item: dict[str, Any]) -> float:
    if item.get("output_start") is not None and item.get("output_end") is not None:
        return max(0.0, float(item.get("output_end") or 0) - float(item.get("output_start") or 0))
    speed = max(0.2, float(item.get("speed", 1.0) or 1.0))
    return max(0.0, float(item.get("end", 0) or 0) - float(item.get("start", 0) or 0)) / speed


def _shot_ratio(items: list[dict[str, Any]], shot_sizes: set[str]) -> float:
    if not items:
        return 0.0
    return sum(1 for item in items if str(item.get("shot_size") or "") in shot_sizes) / len(items)


def _avg_visual_change(items: list[dict[str, Any]]) -> float:
    if not items:
        return 0.0
    values = [float(item.get("visual_change_strength") or 0) for item in items]
    return max(0.0, min(1.0, sum(values) / len(values)))


def _score_range(value: float, weak_at: float, strong_at: float) -> float:
    if strong_at == weak_at:
        return 100.0 if value >= strong_at else 0.0
    normalized = (float(value) - weak_at) / (strong_at - weak_at)
    return _clamp_score(normalized * 100)


def _inverse_score(value: float, good_at: float, bad_at: float) -> float:
    if bad_at == good_at:
        return 100.0 if value <= good_at else 0.0
    normalized = 1.0 - ((float(value) - good_at) / (bad_at - good_at))
    return _clamp_score(normalized * 100)


def _clamp_score(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def _score_index(project_id: str) -> dict[str, dict[str, Any]]:
    score_doc = read_json(project_dir(project_id) / "harness_scores.json") or {}
    return {str(item.get("run_id")): item for item in score_doc.get("scores", [])}


def _apply_score_to_report(project_id: str, entry: dict[str, Any]) -> dict[str, Any] | None:
    report_path = project_dir(project_id) / "harness_report.json"
    report = read_json(report_path)
    if not report or not report.get("runs"):
        return None

    for run in report.get("runs", []):
        if str(run.get("run_id") or run.get("style_template")) != str(entry.get("run_id")):
            continue
        run["human_feedback"] = entry
        if entry.get("human_score") is not None:
            model_score = float(run.get("model_score", run.get("score", 0)) or 0)
            human_score = float(entry["human_score"]) * 10
            run["score"] = round(model_score * 0.65 + human_score * 0.35, 2)
        if entry.get("winner"):
            run["score"] = max(float(run.get("score", 0) or 0), 101.0)

    report["runs"] = sorted(report.get("runs", []), key=lambda item: float(item.get("score", 0) or 0), reverse=True)
    report["recommended_style"] = report["runs"][0].get("style_template") if report["runs"] else None
    write_json(report_path, report)
    preview_report_path = project_dir(project_id) / "harness_preview_report.json"
    if preview_report_path.exists():
        write_json(preview_report_path, report)
    return report
