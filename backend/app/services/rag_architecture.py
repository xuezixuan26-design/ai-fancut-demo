from __future__ import annotations

from collections import Counter
from typing import Any

from app.services.experience_knowledge import build_task_condition, query_experiences
from app.services.render_capability import render_capability_catalog
from app.services.template_profile_catalog import template_profile_for
from app.utils.file_utils import project_dir
from app.utils.json_utils import read_json, write_json


RAG_ARCHITECTURE_VERSION = "ai-fancut.multi-stage-rag.v1"

RAG_PRIORITY_ORDER = [
    "system_hard_constraints",
    "render_capability_boundaries",
    "subject_integrity_and_material_legality",
    "explicit_user_preferences",
    "template_profile_rules",
    "rag_case_experience_soft_preferences",
    "general_skill_guidance",
    "fallback_strategy",
]

RAG_HYBRID_WEIGHTS = {
    "structured_match": 0.35,
    "visual_similarity": 0.25,
    "music_structure_match": 0.15,
    "text_semantic_similarity": 0.10,
    "historical_quality": 0.15,
}

RAG_COLLECTIONS = [
    {
        "collection": "RuleBase",
        "storage": ["TEMPLATE_PROFILES", "render_capability_catalog", "timeline_quality hard checks"],
        "content": [
            "template native profiles and style specs",
            "renderer capability boundaries",
            "subject integrity thresholds",
            "transition/effect allowlists and denylists",
            "aspect ratio, duration, and material admission rules",
        ],
        "write_policy": "manual_only",
        "auto_learning": False,
        "authority": "hard_constraint",
    },
    {
        "collection": "SkillBase",
        "storage": ["skill_registry.json", "frame_to_edit_skills.json", "template style_spec_doc"],
        "content": [
            "visual feature definitions",
            "shot and action-peak editing knowledge",
            "music-section decision cards",
            "style-specific material fit guides",
        ],
        "write_policy": "human_curated_with_programmatic_suggestions",
        "auto_learning": "limited_review_required",
        "authority": "professional_guidance",
    },
    {
        "collection": "SuccessCaseBase",
        "storage": ["experience_items.json where feedback_type=accept"],
        "content": [
            "accepted project fingerprints",
            "BGM structure and material feature summary",
            "final timeline decisions",
            "effective transitions, effects, and color choices",
        ],
        "write_policy": "controlled_auto_ingest_after_positive_feedback",
        "auto_learning": True,
        "authority": "soft_preference",
    },
    {
        "collection": "FailCaseBase",
        "storage": ["experience_items.json where feedback_type=reject or partial_modify"],
        "content": [
            "rejected or heavily modified project snapshots",
            "timeline defect tags",
            "before/after decision diff",
            "repair and avoidance strategy",
        ],
        "write_policy": "controlled_auto_ingest_after_rejection_or_large_edit",
        "auto_learning": True,
        "authority": "critic_evidence",
    },
    {
        "collection": "SessionMemoryBase",
        "storage": ["storage/projects/{project_id}/rag_session_memory.json"],
        "content": [
            "current project fingerprint",
            "stage retrieval traces",
            "selected candidate pools",
            "latest timeline and critic defects",
            "previous RAG results in the same task",
        ],
        "write_policy": "ephemeral_project_scope",
        "auto_learning": False,
        "authority": "short_term_context",
    },
]

RAG_STAGE_PROFILES = {
    "material_analysis": {
        "goal": "interpret frames and clips into reusable editing features",
        "query_focus": ["template_id", "material_tag_distribution", "shot_size_distribution", "subject_integrity"],
        "collections": ["RuleBase", "SkillBase", "SessionMemoryBase"],
        "output": "feature extraction priorities and material admission hints",
    },
    "candidate_selection": {
        "goal": "select legal and style-fit candidate shots before timeline planning",
        "query_focus": ["template_id", "candidate_pool_stats", "BGM structure", "renderer"],
        "collections": ["RuleBase", "SkillBase", "SuccessCaseBase", "FailCaseBase", "SessionMemoryBase"],
        "output": "candidate ranking preferences, avoid decisions, and template fit notes",
    },
    "segment_planning": {
        "goal": "plan opening/build/drop/outro independently",
        "query_focus": ["music_section", "energy_curve", "shot_density", "visual_lift"],
        "collections": ["SkillBase", "SuccessCaseBase", "FailCaseBase", "SessionMemoryBase"],
        "output": "section decision cards and section-specific soft preferences",
    },
    "timeline_generation": {
        "goal": "generate a timeline inside the legal solution set",
        "query_focus": ["template rules", "candidate availability", "case decisions", "render feasibility"],
        "collections": ["RuleBase", "SuccessCaseBase", "FailCaseBase", "SessionMemoryBase"],
        "output": "soft-ranked timeline decisions with hard constraint guardrails",
    },
    "critic_revision": {
        "goal": "retrieve fixes for the concrete defects found in the first timeline",
        "query_focus": ["defect_tags", "quality_report", "template_id", "music_picture"],
        "collections": ["RuleBase", "FailCaseBase", "SkillBase", "SessionMemoryBase"],
        "output": "repair actions and risk notes for timeline revision",
    },
    "feedback_learning": {
        "goal": "route human feedback into positive or negative case memory",
        "query_focus": ["human_score", "winner", "liked", "disliked", "timeline_diff"],
        "collections": ["SuccessCaseBase", "FailCaseBase"],
        "output": "controlled case ingestion record",
    },
}


def build_rag_architecture_summary() -> dict[str, Any]:
    return {
        "schema": RAG_ARCHITECTURE_VERSION,
        "positioning": "RAG reranks and advises within the feasible solution set; it cannot override hard constraints.",
        "collections": RAG_COLLECTIONS,
        "stage_profiles": RAG_STAGE_PROFILES,
        "hybrid_retrieval": {
            "weights": RAG_HYBRID_WEIGHTS,
            "execution_order": ["hard_filter", "hybrid_score", "diversity_rerank"],
            "current_backend": "json_rule_hybrid",
            "target_backend": "postgres_structured_filters_plus_vector_store",
        },
        "priority_order": RAG_PRIORITY_ORDER,
    }


def build_project_fingerprint(
    project_id: str,
    style_template: str | None,
    candidate_clips: list[dict[str, Any]] | None = None,
    beats: dict[str, Any] | None = None,
    target_duration: int | None = None,
    render_engine: str = "ffmpeg",
) -> dict[str, Any]:
    clips = candidate_clips or []
    audio = beats or {}
    template = template_profile_for(style_template) or {}
    shot_counts = Counter(str(clip.get("shot_size") or "unknown") for clip in clips)
    source_families = Counter(_source_family(str(clip.get("source") or "")) for clip in clips if clip.get("source"))
    energies = [_motion_energy(clip) for clip in clips]
    segments = audio.get("segments") or []
    segment_counts = Counter(str(segment.get("seg_type") or "unknown") for segment in segments)
    condition = build_task_condition(clips, audio, render_engine)
    return {
        "schema": "ai-fancut.project-fingerprint.v1",
        "project_id": project_id,
        "template_id": template.get("template_id") or style_template,
        "template_name": template.get("template_name"),
        "target_duration": target_duration,
        "render_engine": render_engine,
        "material": {
            "clip_count": len(clips),
            "source_family_count": len(source_families),
            "source_families": dict(source_families),
            "shot_distribution": _ratio_dict(shot_counts),
            "avg_motion_energy": round(sum(energies) / max(1, len(energies)), 3),
            "high_energy_ratio": round(sum(1 for energy in energies if energy >= 0.7) / max(1, len(energies)), 3),
            "crop_center_coverage": round(sum(1 for clip in clips if clip.get("crop_center")) / max(1, len(clips)), 3),
        },
        "audio": {
            "bpm": audio.get("bpm"),
            "segment_count": len(segments),
            "segment_distribution": dict(segment_counts),
            "drop_onset_ms": (audio.get("structure_analysis") or {}).get("drop_onset_ms"),
            "confidence": (audio.get("structure_analysis") or {}).get("confidence"),
        },
        "task_condition": condition,
        "summary_vectors": {
            "visual_summary_vector": "pending_vector_store",
            "music_structure_vector": "pending_vector_store",
            "edit_goal_text_vector": "pending_vector_store",
        },
    }


def retrieve_stage_rag_context(
    project_id: str,
    stage: str,
    style_template: str | None = None,
    candidate_clips: list[dict[str, Any]] | None = None,
    beats: dict[str, Any] | None = None,
    target_duration: int | None = None,
    render_engine: str = "ffmpeg",
    defects: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    stage_profile = RAG_STAGE_PROFILES.get(stage, RAG_STAGE_PROFILES["candidate_selection"])
    fingerprint = build_project_fingerprint(project_id, style_template, candidate_clips, beats, target_duration, render_engine)
    experience = query_experiences(style_template, fingerprint.get("task_condition") or {})
    positive = [item for item in experience.get("matches") or [] if item.get("feedback_type") == "accept"]
    negative = [item for item in experience.get("matches") or [] if item.get("feedback_type") != "accept"]
    context = {
        "schema": "ai-fancut.stage-rag-context.v1",
        "architecture_version": RAG_ARCHITECTURE_VERSION,
        "project_id": project_id,
        "stage": stage,
        "stage_profile": stage_profile,
        "project_fingerprint": fingerprint,
        "hard_filters": _hard_filter_summary(style_template),
        "soft_evidence": {
            "success_cases": _case_digest(positive),
            "fail_cases": _case_digest(negative),
            "experience_constraints": experience.get("constraints") or {},
            "evidence_count": experience.get("evidence_count", 0),
        },
        "critic_query": _defect_query(defects or []),
        "hybrid_policy": {
            "weights": RAG_HYBRID_WEIGHTS,
            "priority_order": RAG_PRIORITY_ORDER,
            "rag_authority": "soft_preference_only",
        },
        "retrieval_notes": _stage_notes(stage, positive, negative),
    }
    _append_session_memory(project_id, context)
    return context


def _hard_filter_summary(style_template: str | None) -> dict[str, Any]:
    profile = template_profile_for(style_template) or {}
    render = render_capability_catalog()
    return {
        "template_id": profile.get("template_id") or style_template,
        "template_constraints": (profile.get("constraints") or [])[:12],
        "template_material_fit": (profile.get("material_fit") or [])[:8],
        "render_engine": render.get("engine"),
        "render_schema": render.get("schema"),
        "render_policy": "unsupported effects must be downgraded before render",
    }


def _case_digest(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    digest = []
    for item in items[:5]:
        decision = item.get("original_decision") or {}
        digest.append(
            {
                "exp_id": item.get("exp_id"),
                "template_id": item.get("template_id"),
                "feedback_type": item.get("feedback_type"),
                "match_score": item.get("match_score"),
                "condition_similarity": item.get("condition_similarity"),
                "transition_type": decision.get("transition_type", [])[:5],
                "effect_type": decision.get("effect_type", [])[:5],
                "error_category": item.get("error_category", [])[:6],
            }
        )
    return digest


def _defect_query(defects: list[dict[str, Any]]) -> dict[str, Any]:
    tags = []
    severities = Counter()
    for defect in defects:
        kind = str(defect.get("kind") or defect.get("reason") or defect.get("type") or "")
        if kind and kind not in tags:
            tags.append(kind)
        severity = str(defect.get("severity") or "unknown")
        severities[severity] += 1
    return {
        "defect_tags": tags[:12],
        "severity_distribution": dict(severities),
        "query_text": " ".join(tags[:12]),
    }


def _stage_notes(stage: str, positive: list[dict[str, Any]], negative: list[dict[str, Any]]) -> list[str]:
    notes = [
        "Run RuleBase hard filters before applying RAG preferences.",
        "Use retrieved cases to rerank legal choices, not to create new legal choices.",
    ]
    if stage == "critic_revision":
        notes.append("Prioritize FailCaseBase evidence and defect-specific repair actions.")
    if positive:
        notes.append("Positive cases can raise preferred transition/effect scores.")
    if negative:
        notes.append("Negative cases should lower repeated risky decisions for the same condition.")
    return notes


def _append_session_memory(project_id: str, context: dict[str, Any]) -> None:
    path = project_dir(project_id) / "rag_session_memory.json"
    memory = read_json(path, default=[]) or []
    memory.append(
        {
            "schema": "ai-fancut.rag-session-memory-item.v1",
            "stage": context.get("stage"),
            "template_id": (context.get("project_fingerprint") or {}).get("template_id"),
            "material": (context.get("project_fingerprint") or {}).get("material", {}),
            "audio": (context.get("project_fingerprint") or {}).get("audio", {}),
            "evidence_count": ((context.get("soft_evidence") or {}).get("evidence_count") or 0),
            "critic_query": context.get("critic_query") or {},
            "retrieval_notes": context.get("retrieval_notes") or [],
        }
    )
    write_json(path, memory[-20:])


def _ratio_dict(counter: Counter[str]) -> dict[str, float]:
    total = max(1, sum(counter.values()))
    return {key: round(value / total, 3) for key, value in counter.items()}


def _motion_energy(clip: dict[str, Any]) -> float:
    value = clip.get("motion_energy")
    if isinstance(value, (int, float)):
        return max(0.0, min(1.0, float(value)))
    return {"low": 0.2, "medium": 0.52, "high": 0.86}.get(str(value), 0.45)


def _source_family(source: str) -> str:
    if "_" in source:
        return source.split("_", 1)[1]
    return source
