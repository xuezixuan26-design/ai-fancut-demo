import { Images, MessageSquareText, Send, Wand2 } from "lucide-react";
import { useMemo, useState } from "react";
import { configuredApiBase, postJson } from "../api/client";

type Props = {
  projectId?: string;
  busy?: boolean;
  currentIntent: string;
  onApplyIntent: (value: string) => void;
};

type ExpressionPack = {
  contact_sheet_url?: string;
  manifest_url?: string;
  frames?: { frame_id: string; index: number; video: string; timestamp: number }[];
  instructions?: string[];
  codex_review_prompt?: string;
  label_import_template?: Record<string, unknown>[];
};

type ExpressionImportResult = {
  updated_frames?: number;
  candidate_clip_count?: number;
  expression_tag_counts?: Record<string, number>;
  action_group_counts?: Record<string, number>;
};

function apiUrl(path?: string) {
  if (!path) return "";
  return `${configuredApiBase()}${path}`;
}

export function CodexWorkspace({ projectId, busy, currentIntent, onApplyIntent }: Props) {
  const [working, setWorking] = useState(false);
  const [pack, setPack] = useState<ExpressionPack | null>(null);
  const [labelsJson, setLabelsJson] = useState("");
  const [codexDraft, setCodexDraft] = useState(currentIntent);
  const [result, setResult] = useState<ExpressionImportResult | null>(null);
  const [status, setStatus] = useState("");
  const disabled = busy || working || !projectId;

  const codexMessage = useMemo(() => {
    const contactSheet = pack?.contact_sheet_url ? apiUrl(pack.contact_sheet_url) : "先点击生成关键帧包";
    const manifest = pack?.manifest_url ? apiUrl(pack.manifest_url) : "先点击生成关键帧包";
    return [
      "请作为这个 AI 剪辑 Demo 的人工在环模型层，帮我完成剪辑语义判断。",
      "",
      `当前剪辑需求：${currentIntent || "暂无"}`,
      `Contact sheet：${contactSheet}`,
      `Manifest：${manifest}`,
      "",
      "请输出两部分：",
      "1. 可直接放入 demo「剪辑需求」输入框的精炼需求文本。",
      "2. 可导入工具的严格 JSON：{\"labels\":[...]}，frame_id 必须使用 manifest 里的值。",
      "",
      pack?.codex_review_prompt || "请重点标注高光帧、表情/动作峰值、适用模板、应避开的帧。",
    ].join("\n");
  }, [currentIntent, pack]);

  async function run<T>(action: () => Promise<T>) {
    setWorking(true);
    setStatus("");
    try {
      return await action();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : String(error));
      return null;
    } finally {
      setWorking(false);
    }
  }

  async function exportPack(reviewMode: "expression" | "outfit_change") {
    if (!projectId) return;
    const next = await run(() =>
      postJson("/api/codex/expression/export", {
        project_id: projectId,
        limit: reviewMode === "outfit_change" ? 32 : 28,
        review_mode: reviewMode,
      }) as Promise<ExpressionPack>,
    );
    if (!next) return;
    setPack(next);
    setLabelsJson(JSON.stringify({ labels: next.label_import_template || [] }, null, 2));
    setStatus(`已生成 Codex 标注包：${next.frames?.length || 0} 帧`);
  }

  async function importLabels() {
    if (!projectId) return;
    const parsed = JSON.parse(labelsJson || "{}") as { labels?: unknown[] } | unknown[];
    const labels = Array.isArray(parsed) ? parsed : parsed.labels || [];
    const imported = await run(() => postJson("/api/codex/expression/import", { project_id: projectId, labels }) as Promise<ExpressionImportResult>);
    if (!imported) return;
    setResult(imported);
    setStatus(`已导入 ${imported.updated_frames || 0} 个 Codex 标签，重新生成 timeline 后生效`);
  }

  async function copyCodexMessage() {
    await navigator.clipboard.writeText(codexMessage);
    setStatus("已复制给 Codex 的任务说明");
  }

  return (
    <section className="widePanel codexWorkspace">
      <div className="panelHeader">
        <div>
          <h2>Codex 协作窗口</h2>
          <small>把审美判断交给 Codex，把结构化结果提交回工具。</small>
        </div>
        <span>{projectId ? `Project ${projectId}` : "请先生成或恢复项目"}</span>
      </div>

      <div className="codexWorkflowSteps">
        <span>1 生成关键帧包</span>
        <span>2 发给 Codex 标注</span>
        <span>3 粘贴 JSON 导入</span>
        <span>4 重新生成 timeline</span>
      </div>

      <div className="codexWorkspaceGrid">
        <div className="codexPane">
          <h3>发给 Codex</h3>
          <div className="panelActions">
            <button className="iconButton" disabled={disabled} onClick={() => exportPack("expression")}>
              <Images size={16} />
              生成关键帧包
            </button>
            <button className="iconButton" disabled={disabled} onClick={() => exportPack("outfit_change")}>
              <Images size={16} />
              生成动作/变装包
            </button>
            <button className="iconButton" disabled={working} onClick={copyCodexMessage}>
              <MessageSquareText size={16} />
              复制给 Codex
            </button>
          </div>
          {pack ? (
            <div className="codexLinks">
              {pack.contact_sheet_url ? (
                <a href={apiUrl(pack.contact_sheet_url)} target="_blank" rel="noreferrer">
                  打开 contact sheet
                </a>
              ) : null}
              {pack.manifest_url ? (
                <a href={apiUrl(pack.manifest_url)} target="_blank" rel="noreferrer">
                  打开 manifest
                </a>
              ) : null}
              <span>{pack.frames?.length || 0} frames</span>
            </div>
          ) : null}
          <textarea readOnly value={codexMessage} />
        </div>

        <div className="codexPane">
          <h3>提交给工具</h3>
          <label>Codex 精炼后的剪辑需求</label>
          <textarea value={codexDraft} onChange={(event) => setCodexDraft(event.target.value)} />
          <button className="iconButton" disabled={!codexDraft.trim()} onClick={() => onApplyIntent(codexDraft)}>
            <Wand2 size={16} />
            应用到剪辑需求
          </button>

          <label>Codex 返回的 labels JSON</label>
          <textarea className="labelsJsonBox" value={labelsJson} onChange={(event) => setLabelsJson(event.target.value)} />
          <button className="iconButton" disabled={disabled || !labelsJson.trim()} onClick={importLabels}>
            <Send size={16} />
            导入 Codex 标注
          </button>
          {result ? (
            <p>
              已更新 {result.updated_frames || 0} 帧，候选镜头 {result.candidate_clip_count || 0} 个。
            </p>
          ) : null}
          {status ? <p>{status}</p> : null}
        </div>
      </div>
    </section>
  );
}
