import { useEffect, useState } from "react";
import { BookOpen, ShieldCheck, Zap } from "lucide-react";
import { configuredApiBase, getJson } from "../api/client";

type Skill = {
  skill_id: string;
  skill_name: string;
  type: string;
  goal: string;
  applies_when?: string[];
  preferred_assets?: string[];
  tool_actions?: string[];
  constraints?: string[];
  evaluation?: string[];
};

const SHOWCASE_SKILLS: Skill[] = [
  {
    skill_id: "contrast_special_two_video",
    skill_name: "反差转场",
    type: "template",
    goal: "将两个素材源组织成 setup -> bridge -> reveal：前段建立素颜/日常/低能量基调，后段进入舞台冲击或高光爆发。",
    applies_when: ["两段视频存在造型、场景、能量或时间感反差", "用户要求前后顺序不变"],
    preferred_assets: ["第一段稳定清晰脸或氛围帧", "第二段舞台冲击动作帧", "中段可接闪黑或运动桥的帧"],
    tool_actions: ["source_family_lock", "contrast_bridge_planning", "beat_aligned_reveal"],
    constraints: ["两个视频前后顺序不变", "转场小于 1 秒", "强制保留 BGM 时长完整性"],
    evaluation: ["source_order_valid", "contrast_turn_before_midpoint", "reveal_energy_higher_than_setup"],
  },
  {
    skill_id: "god_face_beat",
    skill_name: "神颜卡点",
    type: "template",
    goal: "围绕清晰完整人脸、表情峰值、动作峰值和强拍对齐，生成冷开场、蓄力、高潮密集卡点、记忆点收尾。",
    applies_when: ["素材有人脸清晰近景", "BGM 强拍明确"],
    preferred_assets: ["冷脸凝视", "挑眉抬眼", "回眸", "pose hit", "动作峰值", "高清静态记忆帧"],
    tool_actions: ["frame_semantic_review", "slot_timeline_planner", "beat_peak_alignment"],
    constraints: ["开头不提前释放高潮帧", "高潮特写/近特写优先", "最后一镜保持记忆点"],
    evaluation: ["closeup_ratio", "face_completeness", "beat_hit_alignment", "ending_memory_frame"],
  },
  {
    skill_id: "idol_stage_outfit_switch",
    skill_name: "舞台变装",
    type: "template",
    goal: "用人体姿态、动作峰值和服装差异匹配多段舞台素材，在强拍上完成同动作不同造型的丝滑变装。",
    applies_when: ["至少两段不同造型素材", "同一爱豆主体"],
    preferred_assets: ["半身/全身舞台镜头", "pose 相似度高的动作峰值", "服装/灯光/造型差异明显"],
    tool_actions: ["full_frame_struct_annotation", "pose_matching", "outfit_diff_scoring", "hyperframes_transition_call"],
    constraints: ["pose 相似度不足时降级", "连续变装间隔不少于 2.2 秒", "不滥用长转场"],
    evaluation: ["pose_similarity", "outfit_diff_score", "switch_beat_alignment", "transition_cleanliness"],
  },
  {
    skill_id: "transition_skill_catalog",
    skill_name: "转场 Skill 目录",
    type: "technical",
    goal: "将闪白、遮罩揭晓、推拉衔接、模糊甩镜、黑白转彩色等转场标准化为可调用能力。",
    applies_when: ["需要根据节拍/动作/段落功能选择转场", "需要接入 HyperFrames 转场资产"],
    preferred_assets: ["强鼓点", "动作定点", "同方向运镜", "遮挡动作", "高光登场帧"],
    tool_actions: ["transition_skill_select", "hyperframes_asset_lookup", "renderer_overlay_insert"],
    constraints: ["慢歌禁用闪白/甩镜", "连续闪白限制", "动作方向冲突禁用推拉"],
    evaluation: ["beat_precision", "motion_consistency", "no_transition_overuse"],
  },
  {
    skill_id: "duration_integrity_policy",
    skill_name: "成片完整性优先",
    type: "policy",
    goal: "以 BGM 完整时长为最高优先级，画面排布必须铺满到 BGM 末尾前 2 秒，最后 2 秒固定黑屏淡出。",
    applies_when: ["任何模板生成视频", "素材质量不足但仍需完整成片"],
    preferred_assets: ["高分帧优先", "中分可用帧补齐", "低分但有效帧兜底"],
    tool_actions: ["ranked_frame_pool_fill", "tail_black_fade", "max_reuse_limit"],
    constraints: ["最终时长严格等于 BGM", "最后 2 秒不放画面素材", "单片段最多复用 2 次"],
    evaluation: ["duration_exact_match", "visual_duration_filled", "tail_black_fade_valid"],
  },
  {
    skill_id: "harness_rag_loop",
    skill_name: "Harness / RAG 闭环",
    type: "infra",
    goal: "用 Skill、知识库、项目记忆、Harness 评分和人工反馈形成可迭代的剪辑 Agent 编排闭环。",
    applies_when: ["需要解释为什么这么剪", "需要对比候选 timeline"],
    preferred_assets: ["skill_registry", "frame_to_edit_skills", "project_memory", "template_profile"],
    tool_actions: ["retrieve_planner_context", "run_harness", "critic_revision", "context_compress"],
    constraints: ["规则可追踪", "评分可定位", "失败可降级"],
    evaluation: ["template_score", "music_picture_score", "source_diversity", "issue_count"],
  },
];

function apiLabel() {
  const base = configuredApiBase();
  return base ? `API: ${base}` : "API: same-origin";
}

export function SkillLibrary() {
  const [skills, setSkills] = useState<Skill[]>(SHOWCASE_SKILLS);
  const [error, setError] = useState("");
  const [source, setSource] = useState<"api" | "showcase">("showcase");

  useEffect(() => {
    let mounted = true;
    getJson("/api/skills")
      .then((data) => {
        if (!mounted) return;
        const apiSkills = data.skills || [];
        setSkills(apiSkills.length ? apiSkills : SHOWCASE_SKILLS);
        setSource(apiSkills.length ? "api" : "showcase");
        setError("");
      })
      .catch((err) => {
        if (!mounted) return;
        setSkills(SHOWCASE_SKILLS);
        setSource("showcase");
        setError(err instanceof Error ? err.message : String(err));
      });
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <section className="widePanel">
      <div className="panelHeader">
        <h2>饭圈颜值向 Skill Library</h2>
        <span className="pill">
          <BookOpen size={14} />
          {skills.length || 0} skills
        </span>
      </div>
      <p className="mutedText">
        {source === "api" ? "已连接后端 Skill Registry" : "展示版内置 Skill Library"}
        {" / "}
        {apiLabel()}
        {error ? ` / 后端读取失败：${error}` : ""}
      </p>
      <div className="libraryGrid">
        {skills.slice(0, 12).map((skill) => (
          <article className="libraryCard" key={skill.skill_id}>
            <div className="libraryTop">
              <strong>{skill.skill_name}</strong>
              <span>{skill.type}</span>
            </div>
            <p>{skill.goal}</p>
            <small>{skill.applies_when?.slice(0, 2).join(" / ")}</small>
            {skill.constraints?.length ? (
              <div className="toolLine">
                <ShieldCheck size={13} />
                {skill.constraints.slice(0, 2).join(" / ")}
              </div>
            ) : null}
            <div className="toolLine">
              <Zap size={13} />
              {(skill.tool_actions || []).slice(0, 3).join(" / ") || "timeline planning"}
            </div>
            {skill.evaluation?.length ? <small>测评：{skill.evaluation.slice(0, 3).join(" / ")}</small> : null}
          </article>
        ))}
      </div>
    </section>
  );
}
