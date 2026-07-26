from pydantic import BaseModel, Field


class ProjectState(BaseModel):
    project_id: str
    aspect_ratio: str = "9:16"
    videos: list[str] = Field(default_factory=list)
    bgm: str | None = None
    reference: str | None = None
    reference_style: dict | None = None
    frame_analysis: list[dict] = Field(default_factory=list)
    completeness_summary: dict | None = None
    semantic_review: dict | None = None
    candidate_clips: list[dict] = Field(default_factory=list)
    beats: dict | None = None
    timeline: dict | None = None
    output: str | None = None
    enhanced_output: str | None = None
    render_history: list[dict] = Field(default_factory=list)
    status: str = "created"
    progress: int = 0


class ProjectRequest(BaseModel):
    project_id: str


class RagStageContextRequest(BaseModel):
    project_id: str
    stage: str = "candidate_selection"
    style_template: str | None = None
    target_duration: int | None = None


class TimelineRequest(BaseModel):
    project_id: str
    style_template: str = "contrast_special"
    aspect_ratio: str = "9:16"
    target_duration: int | None = None
    intent_text: str = ""
    use_llm: bool = True


class RenderRequest(BaseModel):
    project_id: str
    keep_original_audio: bool = False
    cleanup_sources: bool = True
    archive_history: bool = True


class EnhanceRequest(BaseModel):
    project_id: str
    mode: str = "ffmpeg_hq"
    preset: str = "idol_stage_hq"


class ContextCompressRequest(BaseModel):
    project_id: str
    feedback: str | None = None


class HarnessRunRequest(BaseModel):
    project_id: str
    style_templates: list[str] = Field(default_factory=list)
    target_duration: int | None = None


class HarnessPreviewRequest(BaseModel):
    project_id: str
    style_templates: list[str] = Field(default_factory=list)
    target_duration: int = 12
    render: bool = True


class HarnessScoreRequest(BaseModel):
    project_id: str
    run_id: str
    human_score: float | None = None
    liked: list[str] = Field(default_factory=list)
    disliked: list[str] = Field(default_factory=list)
    winner: bool = False
    notes: str = ""


class HarnessPromoteRequest(BaseModel):
    project_id: str
    run_id: str | None = None
    target_duration: int | None = None


class FrameAnalyzeRequest(BaseModel):
    frame_dir: str
    project_id: str | None = None
    sample_limit: int = 12
    use_ai: bool = False


class CodexExpressionExportRequest(BaseModel):
    project_id: str
    limit: int = 24
    review_mode: str = "expression"


class CodexExpressionLabel(BaseModel):
    frame_id: str
    expression_tags: list[str] = Field(default_factory=list)
    expression_score: float = 0.0
    beauty_impact_score: float = 0.0
    highlight_score: float = 0.0
    highlight_reason: str = ""
    semantic_rank: str = ""
    usable_for_styles: list[str] = Field(default_factory=list)
    gaze: str = ""
    action_name: str = ""
    action_tags: list[str] = Field(default_factory=list)
    pose_score: float = 0.0
    view_bucket: str = ""
    outfit_signature: str = ""
    outfit_color: str = ""
    shot_size_override: str = ""
    alignment_anchor: list[float] = Field(default_factory=list)
    notes: str = ""


class CodexExpressionImportRequest(BaseModel):
    project_id: str
    labels: list[CodexExpressionLabel] = Field(default_factory=list)


class CriticRequest(BaseModel):
    project_id: str
    apply_revision: bool = True
    render_after: bool = False
