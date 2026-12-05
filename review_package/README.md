# AI Fancut Demo 评审包

## 1. Demo 定位

AI Fancut Demo 是一个面向饭圈/舞台视频的 AI 剪辑 Agent 原型。

它验证的不是简单“上传素材生成视频”，而是：

> 将垂类剪辑经验 Skill 化，通过素材分析、BGM 节拍分析、RAG 知识召回、Timeline Planner、Harness 质检和 FFmpeg 渲染，生成可解释、可质检、可迭代的短视频成片。

第一期聚焦三个模板：

- 反差转场
- 神颜卡点
- 舞台变装

## 2. 建议评审顺序

1. 先看[舞台变装选镜案例](../examples/README.md)，可直接重放合成标注并查看候选选择结果。
2. 查看 [Agent 流程图](./slides_assets/03_agent_orchestration.svg)和 [Skill 结构图](./slides_assets/06_skill_structure.svg)。
3. 如需用自有素材生成成片，按下文启动完整应用。可参考[录屏脚本](./docs/recording_script.md)走通演示流程。

## 3. 本地运行方式

前端：

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

后端：

```bash
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

访问：

```text
http://127.0.0.1:5173/
```

后端健康检查：

```text
http://127.0.0.1:8000/health
```

## 4. Demo 用户路径

1. 上传本轮视频素材。
2. 上传本轮 BGM。
3. 选择模板：反差转场 / 神颜卡点 / 舞台变装。
4. 拖动输出时长。
5. 点击生成。
6. 预览或下载成片。
7. 查看 Timeline / Harness / Skill 信息。

重要说明：

每次点击生成都会创建独立项目，不复用历史素材、BGM、timeline 或输出结果。

## 5. 当前能力

- 支持本轮素材和 BGM 上传。
- 支持三类模板入口。
- 支持输出比例选择。
- 支持输出时长拖动控制。
- 支持素材解析和候选镜头生成。
- 支持 BGM 节拍分析。
- 支持基于 Skill 的 Timeline 生成。
- 支持 Harness 质量评估。
- 支持 FFmpeg 渲染输出 mp4。
- 支持渲染历史版本。

## 6. 当前边界

- Demo 阶段对素材质量较敏感，糊脸、过曝、远景过多会影响成片。
- 视觉语义识别仍在增强中，高阶表情、动作峰值、变装关键帧识别还需要继续补齐。
- 复杂特效转场目前主要依赖 FFmpeg，后续会结合 HyperFrames 提升视觉表现力。
- Harness 已能评分和诊断，后续会继续增强自动修复闭环。

## 7. 近期计划

- 接入 HyperFrames 做复杂特效转场、舞台包装和卡点视觉层级。
- 继续丰富反差转场、神颜卡点、舞台变装三类模板知识库。
- 升级视觉语义标签，识别挑眉、回眸、舞台发力帧、变装关键帧等。
- 强化 Harness，从评分诊断升级为自动重排、自动调参、经验沉淀。

