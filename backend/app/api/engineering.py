from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.models.schemas import (
    CodexExpressionExportRequest,
    CodexExpressionImportRequest,
    ContextCompressRequest,
    CriticRequest,
    FrameAnalyzeRequest,
    HarnessPromoteRequest,
    HarnessPreviewRequest,
    HarnessRunRequest,
    HarnessScoreRequest,
    ProjectRequest,
    RagStageContextRequest,
)
from app.services.codex_expression_review import (
    export_codex_expression_pack,
    expression_contact_sheet_path,
    expression_manifest_path,
    import_codex_expression_labels,
)
from app.services.context_compressor import compress_project_context
from app.services.edit_critic import critique_project_edit, revise_timeline_from_critic
from app.services.frame_to_edit_analyzer import analyze_frame_directory
from app.services.harness import promote_harness_run, run_preview_harness, run_timeline_harness, save_harness_score
from app.services.hyperframes_exporter import (
    export_visual_layers_project,
    visual_asset_path,
    visual_export_path,
    visual_manifest_path,
)
from app.services.knowledge_base import build_knowledge_base_summary
from app.services.project_store import get_project
from app.services.project_store import save_project
from app.services.rag_architecture import build_rag_architecture_summary, retrieve_stage_rag_context
from app.utils.file_utils import project_asset_dir, project_dir
from app.utils.json_utils import read_json

router = APIRouter(tags=["engineering"])


@router.post("/context/compress")
def compress_context(req: ContextCompressRequest):
    try:
        state = get_project(req.project_id)
        return compress_project_context(state, req.feedback)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/context/summary/{project_id}")
def context_summary(project_id: str):
    summary = read_json(project_dir(project_id) / "context_summary.json")
    if not summary:
        raise HTTPException(status_code=404, detail="Context summary not found")
    return summary


@router.get("/kb/summary")
def kb_summary(compressed: bool = False):
    try:
        return build_knowledge_base_summary(compressed=compressed)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/rag/architecture")
def rag_architecture():
    return build_rag_architecture_summary()


@router.post("/rag/stage-context")
def rag_stage_context(req: RagStageContextRequest):
    try:
        state = get_project(req.project_id)
        style_template = (
            req.style_template
            or (state.reference_style or {}).get("template_profile_id")
            or (state.reference_style or {}).get("template")
            or (state.reference_style or {}).get("retrieved_preferred_style")
        )
        return retrieve_stage_rag_context(
            project_id=req.project_id,
            stage=req.stage,
            style_template=style_template,
            candidate_clips=state.candidate_clips,
            beats=state.beats or {},
            target_duration=req.target_duration,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/harness/run")
def run_harness(req: HarnessRunRequest):
    try:
        state = get_project(req.project_id)
        return run_timeline_harness(
            state,
            style_templates=req.style_templates or None,
            target_duration=req.target_duration,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/harness/preview-run")
def run_harness_preview(req: HarnessPreviewRequest):
    try:
        state = get_project(req.project_id)
        return run_preview_harness(
            state,
            style_templates=req.style_templates or None,
            target_duration=req.target_duration,
            render=req.render,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/harness/score")
def score_harness(req: HarnessScoreRequest):
    try:
        return save_harness_score(
            project_id=req.project_id,
            run_id=req.run_id,
            human_score=req.human_score,
            liked=req.liked,
            disliked=req.disliked,
            winner=req.winner,
            notes=req.notes,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/harness/promote")
def promote_harness(req: HarnessPromoteRequest):
    try:
        state = get_project(req.project_id)
        return promote_harness_run(
            state,
            run_id=req.run_id,
            target_duration=req.target_duration,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/harness/report/{project_id}")
def harness_report(project_id: str):
    report = read_json(project_dir(project_id) / "harness_report.json")
    if not report:
        raise HTTPException(status_code=404, detail="Harness report not found")
    return report


@router.get("/harness/preview/{project_id}/{filename}")
def harness_preview(project_id: str, filename: str):
    base = (project_asset_dir("outputs", project_id) / "harness_previews").resolve()
    path = (base / Path(filename).name).resolve()
    if base not in path.parents or not path.exists() or path.suffix.lower() != ".mp4":
        raise HTTPException(status_code=404, detail="Preview not found")
    return FileResponse(path, media_type="video/mp4")


@router.post("/hyperframes/export")
def export_hyperframes_visual_layers(req: ProjectRequest):
    try:
        state = get_project(req.project_id)
        return export_visual_layers_project(state)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/hyperframes/preview/{project_id}")
def hyperframes_preview(project_id: str):
    path = visual_export_path(project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Visual layer export not found")
    return FileResponse(path, media_type="text/html")


@router.get("/hyperframes/manifest/{project_id}")
def hyperframes_manifest(project_id: str):
    manifest = read_json(visual_manifest_path(project_id))
    if not manifest:
        raise HTTPException(status_code=404, detail="Visual layer manifest not found")
    return manifest


@router.get("/hyperframes/asset/{project_id}/{filename}")
def hyperframes_asset(project_id: str, filename: str):
    path = visual_asset_path(project_id, filename).resolve()
    allowed_bases = {
        project_asset_dir("raw_videos", project_id).resolve(),
        project_asset_dir("bgm", project_id).resolve(),
    }
    allowed_suffixes = {".mp4", ".mov", ".m4v", ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
    if not any(base in path.parents for base in allowed_bases) or not path.exists() or path.suffix.lower() not in allowed_suffixes:
        raise HTTPException(status_code=404, detail="Visual layer asset not found")
    return FileResponse(path)


@router.post("/critic/run")
def run_edit_critic(req: CriticRequest):
    try:
        state = get_project(req.project_id)
        return critique_project_edit(state)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/critic/revise")
def revise_from_critic(req: CriticRequest):
    try:
        state = get_project(req.project_id)
        report = critique_project_edit(state)
        result = revise_timeline_from_critic(state, report)
        if req.apply_revision:
            state.timeline = result["timeline"]
            state.status = "timeline_revised"
            state.progress = max(state.progress, 84)
            save_project(state)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/frames/analyze")
def analyze_frames(req: FrameAnalyzeRequest):
    try:
        return analyze_frame_directory(
            frame_dir=req.frame_dir,
            project_id=req.project_id,
            sample_limit=req.sample_limit,
            use_ai=req.use_ai,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/codex/expression/export")
def export_codex_expression(req: CodexExpressionExportRequest):
    try:
        state = get_project(req.project_id)
        return export_codex_expression_pack(state, req.limit, req.review_mode)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/codex/expression/contact-sheet/{project_id}")
def codex_expression_contact_sheet(project_id: str):
    path = expression_contact_sheet_path(project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Codex expression contact sheet not found")
    return FileResponse(path, media_type="image/jpeg")


@router.get("/codex/expression/manifest/{project_id}")
def codex_expression_manifest(project_id: str):
    manifest = read_json(expression_manifest_path(project_id))
    if not manifest:
        raise HTTPException(status_code=404, detail="Codex expression manifest not found")
    return manifest


@router.post("/codex/expression/import")
def import_codex_expression(req: CodexExpressionImportRequest):
    try:
        state = get_project(req.project_id)
        labels = [label.model_dump() for label in req.labels]
        return import_codex_expression_labels(state, labels)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
