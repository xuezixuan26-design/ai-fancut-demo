# Fancut project walkthrough

Fancut is an independent prototype for editing fan and stage videos. It turns a request and source footage into a timeline that the renderer can execute. The three showcase workflows are **contrast transitions**, **cut-to-beat close-ups**, and **stage outfit changes**.

| Stage | What the prototype does |
| --- | --- |
| Analyse | Extracts candidate shots and music beats. The outfit workflow can consume structured annotations for pose, motion peaks and clothing. |
| Plan | Applies editing rules to choose footage and generate a timeline. The outfit planner uses music beats as timing targets. |
| Render and review | Renders the timeline with FFmpeg and MoviePy. The evaluation harness reports issues such as weak pose matching or unsuitable transitions. |

## Worked example: choosing outfit-change candidates

Run from the repository root with Python 3.10 or later:

```bash
python3 examples/outfit_selection.py
```

The example passes three synthetic frame annotations to the same [candidate selector](../backend/app/services/frame_struct_annotation.py) used by the app. It requires no API key, media files or additional packages. You can also read the [generated JSON](./outfit_selection_output.json) directly.

| Candidate | Annotation | Selection |
| --- | --- | --- |
| Stage A, 1.4 s | Raised hand, red jacket, low occlusion | Selected |
| Stage B, 2.2 s | Matching raised-hand pose, blue jacket, low occlusion | Selected |
| Stage C, 3.1 s | Raised hand, green jacket, high occlusion | Rejected by the occlusion filter despite the highest input score |

The example isolates candidate selection. Its scores are ranking heuristics on synthetic input. Beat timing is handled downstream by the [timeline planner](../backend/app/services/llm_planner.py), and the [evaluation harness](../backend/app/services/harness.py) reviews timeline quality. For a rendered video, follow the [full setup instructions](../README.md#快速开始) and use your own footage and music.
