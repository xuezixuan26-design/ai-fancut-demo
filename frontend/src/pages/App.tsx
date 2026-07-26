import { useEffect, useState } from "react";
import { Activity, Film, Music, PlusCircle, Sparkles, Wand2 } from "lucide-react";
import { configuredApiBase, defaultApiBase, getJson, getProject, postJson, saveApiBase, uploadFiles } from "../api/client";
import { CodexWorkspace } from "../components/CodexWorkspace";
import { EngineeringPanel } from "../components/EngineeringPanel";
import { HighlightClips } from "../components/HighlightClips";
import { SkillLibrary } from "../components/SkillLibrary";
import { StyleSelector } from "../components/StyleSelector";
import { TimelinePreview } from "../components/TimelinePreview";
import { UploadPanel } from "../components/UploadPanel";
import { VideoPreview } from "../components/VideoPreview";

type Project = {
  project_id: string;
  aspect_ratio?: string;
  videos: string[];
  bgm?: string;
  reference?: string;
  reference_style?: Record<string, unknown>;
  completeness_summary?: CompletenessSummary;
  semantic_review?: SemanticReview;
  candidate_clips: Clip[];
  beats?: Record<string, unknown>;
  timeline?: Record<string, unknown>;
  output?: string;
  enhanced_output?: string;
  render_history?: RenderHistoryItem[];
  status: string;
  progress: number;
};

type RenderHistoryItem = {
  version?: number;
  created_at?: string;
  video_url?: string;
  style_template?: string;
  score?: number;
  target_duration?: number;
  aspect_ratio?: string;
  timeline_items?: number;
  source_family_usage?: Record<string, number>;
  music_picture_score?: number;
};

type Clip = {
  source: string;
  start: number;
  end: number;
  highlight_score: number;
  face_ratio: number;
  sharpness_score: number;
  composition_score: number;
  atmosphere_score: number;
  recommended_usage: string;
  reason: string;
};

type CompletenessSummary = {
  total_frames?: number;
  complete_frames?: number;
  rejected_frames?: number;
  rejected_rate?: number;
  candidate_clip_count?: number;
  top_reject_reasons?: [string, number][];
};

type SemanticReview = {
  status?: string;
  ready?: boolean;
  frame_count?: number;
  reviewed_frame_count?: number;
  candidate_clip_count?: number;
  contact_sheet_url?: string;
  manifest_url?: string;
  message?: string;
  planner_uses_codex_labels?: boolean;
};

type EnhanceCapabilities = {
  topaz?: {
    available: boolean;
    hint?: string;
  };
};

const DONE_STATUSES = new Set(["done", "render_failed"]);
const ENHANCE_DONE_STATUSES = new Set(["enhanced", "enhance_failed"]);
const PROJECT_STORAGE_KEY = "ai-fancut-project-id";
const FALLBACK_LOCAL_API = "http://127.0.0.1:8000";
const ASPECT_RATIOS = [
  { value: "9:16", label: "竖屏 9:16" },
  { value: "16:9", label: "横屏 16:9" },
  { value: "4:3", label: "经典 4:3" },
];
const MIN_OUTPUT_SECONDS = 2;
const MAX_OUTPUT_SECONDS = 30;

export default function App() {
  const [projectId, setProjectId] = useState<string>("");
  const [videos, setVideos] = useState<File[]>([]);
  const [bgm, setBgm] = useState<File[]>([]);
  const [reference, setReference] = useState<File[]>([]);
  const [style, setStyle] = useState("contrast_special");
  const [aspectRatio, setAspectRatio] = useState("9:16");
  const [targetDuration, setTargetDuration] = useState(12);
  const [intentText, setIntentText] = useState("更突出人脸，少一点闪白，跟 BGM 一样长");
  const [keepSourceFiles, setKeepSourceFiles] = useState(true);
  const [project, setProject] = useState<Project | null>(null);
  const [capabilities, setCapabilities] = useState<EnhanceCapabilities | null>(null);
  const [log, setLog] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [apiBaseInput, setApiBaseInput] = useState(configuredApiBase() || FALLBACK_LOCAL_API);
  const [apiStatus, setApiStatus] = useState<string>("");

  useEffect(() => {
    loadCapabilities();
  }, []);

  function loadCapabilities() {
    getJson("/api/enhance/capabilities")
      .then((data) => setCapabilities(data))
      .catch(() => setCapabilities({ topaz: { available: false, hint: "无法读取高清修复能力" } }));
  }

  function applyApiBase(value = apiBaseInput) {
    saveApiBase(value);
    setApiBaseInput(configuredApiBase() || FALLBACK_LOCAL_API);
    setProject(null);
    setProjectId("");
    setCapabilities(null);
    setLog((items) => [`已切换后端：${configuredApiBase() || "同域 /api"}`, ...items]);
    loadCapabilities();
  }

  async function testApiBase() {
    const normalized = apiBaseInput.trim().replace(/\/+$/, "");
    try {
      const res = await fetch(`${normalized || defaultApiBase()}/health`);
      if (!res.ok) throw new Error(res.statusText);
      const data = await res.json();
      setApiStatus(`可用：${data.app || "backend"}`);
    } catch (error) {
      setApiStatus(`不可用：${error instanceof Error ? error.message : String(error)}`);
    }
  }

  useEffect(() => {
    const rememberedId = window.localStorage.getItem(PROJECT_STORAGE_KEY);
    const loader = rememberedId ? getProject(rememberedId) : getJson("/api/project/latest");
    loader
      .then((data: Project) => {
        setProject(data);
        setProjectId(data.project_id);
        setAspectRatio(data.aspect_ratio || "9:16");
        window.localStorage.setItem(PROJECT_STORAGE_KEY, data.project_id);
        setLog((items) => [`已恢复项目：${data.project_id}`, ...items]);
      })
      .catch(() => undefined);
  }, []);

  async function refresh(id = projectId) {
    if (!id) return null;
    const data = await getProject(id);
    setProject(data);
    setProjectId(data.project_id);
    setAspectRatio(data.aspect_ratio || "9:16");
    window.localStorage.setItem(PROJECT_STORAGE_KEY, data.project_id);
    return data as Project;
  }

  async function handleNewProject() {
    setBusy(true);
    try {
      const data = (await postJson("/api/project", {})) as Project;
      setProject(data);
      setProjectId(data.project_id);
      setAspectRatio(data.aspect_ratio || "9:16");
      setVideos([]);
      setBgm([]);
      setReference([]);
      window.localStorage.setItem(PROJECT_STORAGE_KEY, data.project_id);
      setLog([`已新建项目：${data.project_id}`]);
    } catch (error) {
      setLog((items) => [`新建项目失败：${error instanceof Error ? error.message : String(error)}`, ...items]);
    } finally {
      setBusy(false);
    }
  }

  async function runStep<T>(label: string, action: () => Promise<T>): Promise<T> {
    setLog((items) => [`${label}...`, ...items]);
    const data = await action();
    setLog((items) => [`${label} 完成`, ...items]);
    return data;
  }

  async function waitForRender(id: string) {
    for (;;) {
      await new Promise((resolve) => window.setTimeout(resolve, 1800));
      const data = await refresh(id);
      if (!data) continue;
      if (DONE_STATUSES.has(data.status)) {
        if (data.status === "render_failed") {
          const renderError = typeof data.timeline?.render_error === "string" ? data.timeline.render_error : "请查看项目 timeline.render_error";
          throw new Error(`渲染失败：${renderError}`);
        }
        return data;
      }
    }
  }

  async function waitForEnhance(id: string) {
    for (;;) {
      await new Promise((resolve) => window.setTimeout(resolve, 1800));
      const data = await refresh(id);
      if (!data) continue;
      if (ENHANCE_DONE_STATUSES.has(data.status)) {
        if (data.status === "enhance_failed") {
          const enhanceError = typeof data.timeline?.enhance_error === "string" ? data.timeline.enhance_error : "请检查 Topaz 或高清修复配置";
          throw new Error(`高清修复失败：${enhanceError}`);
        }
        return data;
      }
    }
  }

  async function handleGenerate() {
    setBusy(true);
    try {
      if (!videos.length) throw new Error("每次生成都需要重新选择本轮素材视频，避免复用旧项目素材");
      if (!bgm.length) throw new Error("每次生成都需要重新选择本轮 BGM，避免复用旧项目音频");

      let id = "";
      setProject(null);
      setProjectId("");
      window.localStorage.removeItem(PROJECT_STORAGE_KEY);
      setLog((items) => ["已为本次生成创建独立项目，不复用任何历史素材或音频", ...items]);

      const uploaded = await runStep("上传本轮素材视频", () => uploadFiles("/api/upload/videos", videos, undefined, { replace: true }));
      id = uploaded.project_id;
      setProjectId(id);
      window.localStorage.setItem(PROJECT_STORAGE_KEY, id);

      if (bgm.length) await runStep("上传 BGM", () => uploadFiles("/api/upload/bgm", bgm, id));
      if (reference.length) await runStep("上传参考视频", () => uploadFiles("/api/upload/reference", reference, id));
      await runStep("分析参考风格", () => postJson("/api/analyze/reference", { project_id: id }));
      const materialResult = (await runStep("分析素材高光", () => postJson("/api/analyze/materials", { project_id: id }))) as { semantic_review?: SemanticReview };
      if (materialResult.semantic_review?.ready) {
        setLog((items) => ["Codex semantic scoring pack ready", ...items]);
      }
      await refresh(id);
      await runStep("分析 BGM 节拍", () => postJson("/api/analyze/bgm", { project_id: id }));
      await runStep("生成剪辑 timeline", () =>
        postJson("/api/generate/timeline", {
          project_id: id,
          style_template: style,
          aspect_ratio: aspectRatio,
          target_duration: targetDuration,
          intent_text: intentText,
          use_llm: true,
        })
      );
      await runStep("启动输出视频任务", () =>
        postJson("/api/render", { project_id: id, keep_original_audio: false, cleanup_sources: !keepSourceFiles })
      );
      await waitForRender(id);
      setLog((items) => ["输出视频完成", ...items]);
    } catch (error) {
      setLog((items) => [`失败：${error instanceof Error ? error.message : String(error)}`, ...items]);
    } finally {
      setBusy(false);
    }
  }

  async function handleEnhance(mode: "topaz" | "ffmpeg_hq") {
    const id = project?.project_id || projectId;
    if (!id) return;
    if (mode === "topaz" && !capabilities?.topaz?.available) {
      setLog((items) => ["失败：未检测到 Topaz，请先安装 Topaz Video AI 或配置 TOPAZ_COMMAND_TEMPLATE", ...items]);
      return;
    }
    setBusy(true);
    try {
      await runStep(mode === "topaz" ? "启动 Topaz 高清修复" : "启动内置高清修复", () =>
        postJson("/api/enhance", { project_id: id, mode, preset: "idol_stage_hq" })
      );
      await waitForEnhance(id);
      setLog((items) => ["高清修复完成", ...items]);
    } catch (error) {
      setLog((items) => [`失败：${error instanceof Error ? error.message : String(error)}`, ...items]);
    } finally {
      setBusy(false);
    }
  }

  const renderError = typeof project?.timeline?.render_error === "string" ? project.timeline.render_error : undefined;
  const enhanceError = typeof project?.timeline?.enhance_error === "string" ? project.timeline.enhance_error : undefined;

  return (
    <main>
      <header className="hero">
        <div>
          <span className="eyebrow">
            <Sparkles size={16} />
            AI Fancut MVP
          </span>
          <h1>颜值向饭圈卡点混剪 Demo</h1>
          <p>上传人物素材和 BGM，自动寻找高光镜头、贴合节拍生成竖屏混剪。</p>
        </div>
        <div className="statusBox">
          <strong>{project?.status || "ready"}</strong>
          <div className="progress">
            <span style={{ width: `${project?.progress || 0}%` }} />
          </div>
          <small>{projectId || "新项目将在首次上传时创建"}</small>
        </div>
      </header>

      <section className="demoApiPanel">
        <div>
          <strong>Demo 后端地址</strong>
          <small>现场演示可填 Cloudflare Tunnel 地址；留空则使用 Vercel 构建时配置。</small>
        </div>
        <input value={apiBaseInput} placeholder="https://xxxx.trycloudflare.com 或 http://127.0.0.1:8000" onChange={(event) => setApiBaseInput(event.target.value)} />
        <button className="secondary" onClick={() => applyApiBase()}>
          应用
        </button>
        <button className="secondary" onClick={testApiBase}>
          测试
        </button>
        <span>{apiStatus || configuredApiBase() || "同域 /api"}</span>
      </section>

      <section className="workflow">
        <UploadPanel title="Step 1 上传素材视频" accept=".mp4,.mov,.m4v" multiple files={videos} onChange={setVideos} />
        <UploadPanel title="Step 2 上传 BGM / 可从视频提取背景音" accept=".mp3,.wav,.m4a,.aac,.flac,.mp4,.mov,.m4v" files={bgm} onChange={setBgm} />
        <UploadPanel title="Step 3 上传参考饭圈视频（可选）" accept=".mp4,.mov,.m4v" files={reference} onChange={setReference} />
        <StyleSelector value={style} onChange={setStyle} />
        <section className="panel">
          <div className="panelHeader">
            <h2>输出比例</h2>
          </div>
          <div className="segmented aspectSegmented">
            {ASPECT_RATIOS.map((ratio) => (
              <button key={ratio.value} className={aspectRatio === ratio.value ? "active" : ""} onClick={() => setAspectRatio(ratio.value)}>
                {ratio.label}
              </button>
            ))}
          </div>
        </section>
        <section className="panel durationPanel">
          <div className="panelHeader">
            <h2>输出时长</h2>
            <strong>{targetDuration}s</strong>
          </div>
          <input
            type="range"
            min={MIN_OUTPUT_SECONDS}
            max={MAX_OUTPUT_SECONDS}
            step={1}
            value={targetDuration}
            onChange={(event) => setTargetDuration(Number(event.target.value))}
          />
          <div className="durationInputRow">
            <input
              type="number"
              min={MIN_OUTPUT_SECONDS}
              max={MAX_OUTPUT_SECONDS}
              value={targetDuration}
              onChange={(event) => {
                const next = Number(event.target.value);
                if (Number.isFinite(next)) {
                  setTargetDuration(Math.min(MAX_OUTPUT_SECONDS, Math.max(MIN_OUTPUT_SECONDS, Math.round(next))));
                }
              }}
            />
            <span>秒</span>
          </div>
          <small>按本次素材截取成片时长；素材不足时会自动压到可用镜头长度。</small>
        </section>
        <section className="panel intentPanel">
          <div className="panelHeader">
            <h2>剪辑需求</h2>
          </div>
          <textarea
            value={intentText}
            rows={4}
            placeholder="例如：更突出人脸，少一点闪白，跟 BGM 一样长"
            onChange={(event) => setIntentText(event.target.value)}
          />
          <small>Agent 会把这段需求解析成镜头选择、节拍密度、转场强度、调色和时长策略。</small>
        </section>
      </section>

      <section className="actionBand">
        <button className="primary" disabled={busy} onClick={handleGenerate}>
          <Wand2 size={18} />
          {busy ? "生成中" : "Step 5 点击生成"}
        </button>
        <button className="secondary" disabled={busy} onClick={handleNewProject}>
          <PlusCircle size={18} />
          新建项目
        </button>
        <button className="secondary" disabled={!projectId || busy} onClick={() => refresh()}>
          <Activity size={18} />
          刷新项目
        </button>
        <label className="toggleOption">
          <input type="checkbox" checked={keepSourceFiles} onChange={(event) => setKeepSourceFiles(event.target.checked)} />
          <span>保留源素材，便于 CapCut 二次执行</span>
        </label>
        <div className="badges">
          <span>
            <Film size={14} />
            {project?.videos?.length || videos.length} videos
          </span>
          <span>
            <Music size={14} />
            {project?.bgm || bgm[0]?.name || "BGM"}
          </span>
        </div>
      </section>

      {project && (
        <VideoPreview
          projectId={project.project_id}
          status={project.status}
          progress={project.progress}
          output={project.output}
          enhancedOutput={project.enhanced_output}
          renderHistory={project.render_history || []}
          renderError={renderError}
          enhanceError={enhanceError}
          busy={busy}
          topazAvailable={Boolean(capabilities?.topaz?.available)}
          topazHint={capabilities?.topaz?.hint}
          aspectRatio={project.aspect_ratio || aspectRatio}
          onEnhance={handleEnhance}
        />
      )}

      {project?.semantic_review && (
        <section className="semanticReviewPanel">
          <div>
            <strong>Codex Semantic Scoring</strong>
            <small>{project.semantic_review.status || "not prepared"}</small>
          </div>
          <span>
            {project.semantic_review.reviewed_frame_count || 0}/{project.semantic_review.frame_count || 0} reviewed
          </span>
          {project.semantic_review.contact_sheet_url ? (
            <a href={`${configuredApiBase()}${project.semantic_review.contact_sheet_url}`} target="_blank" rel="noreferrer">
              Open contact sheet
            </a>
          ) : null}
          {project.semantic_review.manifest_url ? (
            <a href={`${configuredApiBase()}${project.semantic_review.manifest_url}`} target="_blank" rel="noreferrer">
              Open manifest
            </a>
          ) : null}
        </section>
      )}

      <section className="results">
        <div className="logPanel">
          <h2>处理进度</h2>
          {log.length === 0 ? <p>等待开始</p> : log.map((item, index) => <p key={`${item}-${index}`}>{item}</p>)}
        </div>
        {project?.reference_style && <pre className="jsonPanel">{JSON.stringify(project.reference_style, null, 2)}</pre>}
      </section>

      <CodexWorkspace projectId={project?.project_id || projectId} busy={busy} currentIntent={intentText} onApplyIntent={setIntentText} />
      <EngineeringPanel projectId={project?.project_id || projectId} busy={busy} />
      <SkillLibrary />
      {project?.timeline && <AgentDecisionPanel timeline={project.timeline} />}
      {project?.completeness_summary && <CompletenessSummaryPanel summary={project.completeness_summary} />}
      {project?.candidate_clips && <HighlightClips clips={project.candidate_clips} />}
      {project?.timeline && <TimelinePreview timeline={project.timeline as never} />}
    </main>
  );
}

function AgentDecisionPanel({ timeline }: { timeline: Record<string, unknown> }) {
  const intent = objectValue(timeline.editing_intent);
  const diagnosis = objectValue(timeline.material_diagnosis);
  const policy = objectValue(timeline.editing_policy);
  const transitionPolicy = objectValue(policy.transition_policy);
  const weights = objectValue(policy.shot_selection_weights);
  const timelinePolicy = objectValue(policy.timeline_policy);
  const assessment = objectValue(timeline.template_assessment);
  const harnessReport = objectValue(timeline.harness_iteration_report);
  const forbidden = arrayValue(transitionPolicy.forbidden);
  const allowed = arrayValue(transitionPolicy.allowed);
  const risks = arrayValue(diagnosis.risks);
  const fallbacks = arrayValue(policy.fallbacks);

  if (!Object.keys(intent).length && !Object.keys(diagnosis).length && !Object.keys(policy).length) {
    return null;
  }

  return (
    <section className="widePanel agentDecisionPanel">
      <div className="panelHeader">
        <h2>Agent 编排决策</h2>
        <span>{stringValue(timeline.duration_policy) || "duration policy pending"}</span>
      </div>
      <div className="agentDecisionGrid">
        <div className="agentDecisionCard">
          <span>需求理解</span>
          <strong>{stringValue(intent.primary_goal) || "auto"}</strong>
          <p>{stringValue(intent.raw_text) || "暂无剪辑需求"}</p>
          <div className="miniChips">
            <em>人脸优先：{stringValue(intent.face_priority) || "medium"}</em>
            <em>转场强度：{stringValue(intent.transition_intensity) || "medium"}</em>
            <em>节拍密度：{stringValue(intent.beat_density) || "auto"}</em>
          </div>
        </div>
        <div className="agentDecisionCard">
          <span>素材诊断</span>
          <strong>{stringValue(diagnosis.material_risk) || "not diagnosed"}</strong>
          <div className="metricMiniGrid">
            <label>
              <b>{numberPercent(diagnosis.closeup_ratio)}</b>
              <small>特写占比</small>
            </label>
            <label>
              <b>{numberPercent(diagnosis.sharp_ratio)}</b>
              <small>清晰占比</small>
            </label>
            <label>
              <b>{stringValue(diagnosis.strong_beat_count) || "0"}</b>
              <small>强拍数量</small>
            </label>
            <label>
              <b>{stringValue(diagnosis.audio_duration_sec) || "-"}</b>
              <small>BGM 秒数</small>
            </label>
          </div>
          <div className="miniChips">
            {(risks.length ? risks : ["no_material_risk"]).map((risk) => (
              <em key={String(risk)}>{String(risk)}</em>
            ))}
          </div>
        </div>
        <div className="agentDecisionCard">
          <span>执行策略</span>
          <strong>{stringValue(policy.duration_policy) || "match_bgm"}</strong>
          <div className="metricMiniGrid">
            <label>
              <b>{stringValue(weights.face_score) || "1.0"}</b>
              <small>人脸权重</small>
            </label>
            <label>
              <b>{stringValue(weights.codex_semantic_score) || "1.0"}</b>
              <small>语义权重</small>
            </label>
            <label>
              <b>{stringValue(weights.motion_score) || "1.0"}</b>
              <small>动作权重</small>
            </label>
            <label>
              <b>{stringValue(timelinePolicy.allow_repeat_clips) || "true"}</b>
              <small>重复补足</small>
            </label>
          </div>
          <div className="miniChips">
            {(allowed.length ? allowed : ["hard_cut"]).map((item) => (
              <em key={String(item)}>{String(item)}</em>
            ))}
          </div>
        </div>
        <div className="agentDecisionCard">
          <span>质检反馈</span>
          <strong>{stringValue(assessment.readiness) || "not reviewed"}</strong>
          <p>
            Harness: {stringValue(assessment.total_score) || "-"} / after {stringValue(harnessReport.after_score) || "-"}
          </p>
          <div className="miniChips warningChips">
            {(forbidden.length ? forbidden : ["no_forbidden_transition"]).slice(0, 8).map((item) => (
              <em key={String(item)}>{String(item)}</em>
            ))}
          </div>
        </div>
      </div>
      {fallbacks.length > 0 && (
        <div className="agentFallbackRow">
          <strong>自动兜底</strong>
          {fallbacks.map((item) => (
            <span key={String(item)}>{String(item)}</span>
          ))}
        </div>
      )}
    </section>
  );
}

function objectValue(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

function arrayValue(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

function stringValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : String(Math.round(value * 1000) / 1000);
  return String(value);
}

function numberPercent(value: unknown): string {
  const number = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(number)) return "-";
  return `${Math.round(number * 100)}%`;
}

function CompletenessSummaryPanel({ summary }: { summary: CompletenessSummary }) {
  return (
    <section className="panel">
      <div className="panelHeader">
        <h2>Human Frame Gate</h2>
      </div>
      <div className="metricGrid">
        <span>Frames: {summary.total_frames ?? 0}</span>
        <span>Passed: {summary.complete_frames ?? 0}</span>
        <span>Rejected: {summary.rejected_frames ?? 0}</span>
        <span>Candidate clips: {summary.candidate_clip_count ?? 0}</span>
      </div>
      <small>Reject rate: {Math.round((summary.rejected_rate ?? 0) * 100)}%</small>
      {(summary.top_reject_reasons || []).length > 0 && (
        <div className="compactList">
          {(summary.top_reject_reasons || []).map(([reason, count]) => (
            <span key={reason}>
              {reason}: {count}
            </span>
          ))}
        </div>
      )}
    </section>
  );
}
