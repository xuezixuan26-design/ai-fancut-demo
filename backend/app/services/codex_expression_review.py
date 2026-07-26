from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.models.schemas import ProjectState
from app.services.clip_selector import select_candidate_clips
from app.services.project_store import save_project
from app.utils.file_utils import project_asset_dir, project_dir
from app.utils.json_utils import write_json


EXPRESSION_TAGS = ["open_mouth", "frown", "blink", "cold_stare", "hair_whip_turn", "pose_hit"]
ACTION_TAGS = ["pose_hit", "hair_whip_turn", "hand_raise", "body_turn", "jump_hit", "floor_move", "dance_peak", "stable_pose"]
VIEW_BUCKETS = ["front_center", "left_or_side", "right_or_side", "back", "forty_five", "unknown"]


def expression_review_dir(project_id: str) -> Path:
    path = project_dir(project_id) / "codex_expression_review"
    path.mkdir(parents=True, exist_ok=True)
    return path


def expression_contact_sheet_path(project_id: str) -> Path:
    return expression_review_dir(project_id) / "contact_sheet.jpg"


def expression_manifest_path(project_id: str) -> Path:
    return expression_review_dir(project_id) / "manifest.json"


def export_codex_expression_pack(state: ProjectState, limit: int = 24, review_mode: str = "expression") -> dict[str, Any]:
    if not state.frame_analysis:
        raise ValueError("Please analyze materials before exporting a Codex expression pack.")

    mode = review_mode if review_mode in {"expression", "outfit_change"} else "expression"
    rows = _select_review_rows(state.frame_analysis, max(4, min(limit, 48)), mode)
    if not rows:
        raise ValueError("No reviewable face frames found.")

    out_dir = expression_review_dir(state.project_id)
    frame_items: list[dict[str, Any]] = []
    thumbs: list[np.ndarray] = []
    for index, row in enumerate(rows, start=1):
        frame = _read_video_frame(state.project_id, str(row["video"]), float(row["timestamp"]))
        if frame is None:
            continue
        thumb = _make_thumb(frame, index, row)
        frame_name = f"frame_{index:03d}.jpg"
        cv2.imwrite(str(out_dir / frame_name), thumb)
        thumbs.append(thumb)
        frame_id = _frame_id(row)
        frame_items.append(
            {
                "frame_id": frame_id,
                "index": index,
                "video": row["video"],
                "timestamp": row["timestamp"],
                "image": frame_name,
                "existing_scores": {
                    "highlight_score": row.get("highlight_score"),
                    "shot_size": row.get("shot_size"),
                    "motion_energy": row.get("motion_energy"),
                    "face_ratio": row.get("face_ratio"),
                    "human_frame_complete": row.get("human_frame_complete"),
                },
                "label_schema": {
                    "expression_tags": EXPRESSION_TAGS,
                    "expression_score": "0-10; S impact expression should be >=8",
                    "beauty_impact_score": "0-10; overall idol-edit visual impact judged by Codex",
                    "highlight_score": "0-10; final high moment score used to rank candidate clips",
                    "highlight_reason": "why this frame is or is not a highlight moment",
                    "semantic_rank": "S | A | B | reject",
                    "usable_for_styles": ["contrast_special", "god_face_beat", "high_energy_outfit_change"],
                    "gaze": "direct | side | down | closed | unknown",
                    "action_name": "short stable name shared by visually identical poses, e.g. hand_raise_pose, hair_whip_left, chest_hit",
                    "action_tags": ACTION_TAGS,
                    "pose_score": "0-10; same-action outfit-change anchor should be >=8",
                    "view_bucket": VIEW_BUCKETS,
                    "outfit_signature": "short outfit id such as black_suit, white_dress, red_stage",
                    "outfit_color": "dominant visible outfit color",
                    "shot_size_override": "closeup | medium_closeup | half_body | full_body | unknown",
                    "alignment_anchor": "[x,y] normalized anchor; use face/shoulder center if visible, otherwise leave empty",
                },
            }
        )

    contact_sheet = _tile_thumbs(thumbs)
    cv2.imwrite(str(expression_contact_sheet_path(state.project_id)), contact_sheet)
    manifest = {
        "schema": "ai-fancut.codex-expression-review.v1",
        "project_id": state.project_id,
        "review_mode": mode,
        "instructions": [
            "Review the contact sheet visually.",
            "For each numbered frame, label visible expression tags: open_mouth, frown, blink, cold_stare, hair_whip_turn, pose_hit.",
            "Set expression_score, beauty_impact_score, and highlight_score from 0 to 10. God-face beat S frames should be >=8.",
            "Add semantic_rank: S, A, B, or reject, and write a concrete highlight_reason.",
            "For outfit_change mode, also label action_name, action_tags, pose_score, view_bucket, outfit_signature, outfit_color, and optional alignment_anchor.",
            "Use the same action_name only when posture, view direction, and shot size visibly match.",
            "Use different outfit_signature values when clothing/styling is visibly different.",
            "Do not label frames where the face is incomplete or unreadable as high impact.",
            "Import labels through /api/codex/expression/import to enrich candidate clips without using a paid API.",
        ],
        "codex_review_prompt": _codex_review_prompt(mode),
        "contact_sheet": "contact_sheet.jpg",
        "frames": frame_items,
        "label_import_template": _label_import_template(frame_items),
    }
    write_json(expression_manifest_path(state.project_id), manifest)
    return {
        **manifest,
        "contact_sheet_url": f"/api/codex/expression/contact-sheet/{state.project_id}",
        "manifest_url": f"/api/codex/expression/manifest/{state.project_id}",
    }


def _codex_review_prompt(mode: str) -> str:
    if mode == "outfit_change":
        return (
            "Please review this numbered idol-edit contact sheet and return strict JSON only. "
            "For each frame, identify reusable high-level editing labels: action_name, action_tags, pose_score, "
            "view_bucket, outfit_signature, outfit_color, shot_size_override, alignment_anchor, expression_tags, "
            "expression_score, beauty_impact_score, highlight_score, semantic_rank, highlight_reason, usable_for_styles, gaze, notes. "
            "Same action_name means posture/view/shot size match closely enough for "
            "same-action outfit-change cutting. Reject incomplete/unreadable faces by keeping scores low. "
            "Return {\"labels\":[...]} using the frame_id values from the manifest."
        )
    return (
        "Please review this numbered idol-edit contact sheet and return strict JSON only. "
        "For each frame, identify high-semantics beauty-cut labels: expression_tags from open_mouth, frown, "
        "blink, cold_stare, hair_whip_turn, pose_hit; expression_score 0-10; beauty_impact_score 0-10; "
        "highlight_score 0-10; semantic_rank S/A/B/reject; highlight_reason; usable_for_styles; gaze; "
        "action_tags; pose_score; view_bucket; shot_size_override; notes. Mark only clear, complete, high-impact frames as >=8. "
        "Return {\"labels\":[...]} using the frame_id values from the manifest."
    )


def _label_import_template(frame_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "frame_id": item["frame_id"],
            "expression_tags": [],
            "expression_score": 0,
            "beauty_impact_score": 0,
            "highlight_score": 0,
            "highlight_reason": "",
            "semantic_rank": "",
            "usable_for_styles": [],
            "gaze": "unknown",
            "action_name": "",
            "action_tags": [],
            "pose_score": 0,
            "view_bucket": "unknown",
            "outfit_signature": "",
            "outfit_color": "",
            "shot_size_override": "",
            "alignment_anchor": [],
            "notes": "",
        }
        for item in frame_items
    ]


def import_codex_expression_labels(state: ProjectState, labels: list[dict[str, Any]]) -> dict[str, Any]:
    label_map = {str(label.get("frame_id")): label for label in labels}
    if not label_map:
        raise ValueError("No labels provided.")

    updated = 0
    for row in state.frame_analysis:
        label = label_map.get(_frame_id(row))
        if not label:
            continue
        tags = [tag for tag in label.get("expression_tags", []) if tag in EXPRESSION_TAGS]
        action_tags = [tag for tag in label.get("action_tags", []) if tag in ACTION_TAGS]
        score = max(0.0, min(float(label.get("expression_score") or 0.0), 10.0))
        beauty_impact_score = max(0.0, min(float(label.get("beauty_impact_score") or 0.0), 10.0))
        codex_highlight_score = max(0.0, min(float(label.get("highlight_score") or 0.0), 10.0))
        pose_score = max(0.0, min(float(label.get("pose_score") or 0.0), 10.0))
        local_highlight_score = _local_highlight_score(row)
        action_name = str(label.get("action_name") or "").strip()
        view_bucket = str(label.get("view_bucket") or "").strip()
        outfit_signature = str(label.get("outfit_signature") or "").strip()
        row["codex_expression"] = {
            "expression_tags": tags,
            "expression_score": round(score, 2),
            "beauty_impact_score": round(beauty_impact_score, 2),
            "highlight_score": round(codex_highlight_score, 2),
            "local_highlight_score": local_highlight_score,
            "highlight_reason": label.get("highlight_reason") or "",
            "semantic_rank": label.get("semantic_rank") or "",
            "usable_for_styles": label.get("usable_for_styles") or [],
            "gaze": label.get("gaze") or "",
            "action_name": action_name,
            "action_tags": action_tags,
            "pose_score": round(pose_score, 2),
            "view_bucket": view_bucket,
            "outfit_signature": outfit_signature,
            "outfit_color": label.get("outfit_color") or "",
            "shot_size_override": label.get("shot_size_override") or "",
            "alignment_anchor": label.get("alignment_anchor") or [],
            "notes": label.get("notes") or "",
            "source": "codex_manual_visual_review",
        }
        row["expression_tags"] = tags
        row["expression_score"] = round(score, 2)
        row["beauty_impact_score"] = round(beauty_impact_score, 2)
        row["codex_highlight_score"] = round(codex_highlight_score, 2)
        row["highlight_reason"] = label.get("highlight_reason") or ""
        row["semantic_rank"] = label.get("semantic_rank") or ""
        row["usable_for_styles"] = label.get("usable_for_styles") or []
        row["action_tags"] = action_tags
        row["action_name"] = action_name
        row["pose_score"] = round(pose_score, 2)
        row["view_bucket"] = view_bucket
        row["outfit_signature"] = outfit_signature
        row["outfit_color"] = label.get("outfit_color") or ""
        if label.get("shot_size_override"):
            row["shot_size"] = label.get("shot_size_override")
        if label.get("alignment_anchor"):
            row["codex_alignment_anchor"] = label.get("alignment_anchor")
        final_highlight_score = local_highlight_score
        if codex_highlight_score > 0 or beauty_impact_score > 0:
            final_highlight_score = _codex_weighted_highlight_score(
                local_highlight_score,
                codex_highlight_score,
                beauty_impact_score,
                score,
                pose_score,
            )
            row["visual_tags"] = sorted(set([*(row.get("visual_tags") or []), "codex_scored_highlight"]))
        if score >= 8 or any(tag in tags for tag in ["open_mouth", "frown", "cold_stare", "hair_whip_turn", "pose_hit"]):
            row["visual_tags"] = sorted(set([*(row.get("visual_tags") or []), "codex_high_impact_expression"]))
            final_highlight_score = round(min(10.0, final_highlight_score + 0.5), 2)
        if pose_score >= 8 or any(tag in action_tags for tag in ["pose_hit", "hair_whip_turn", "dance_peak"]):
            row["visual_tags"] = sorted(set([*(row.get("visual_tags") or []), "codex_action_anchor"]))
            final_highlight_score = round(min(10.0, final_highlight_score + 0.4), 2)
        row["highlight_score"] = final_highlight_score
        updated += 1

    state.candidate_clips = select_candidate_clips(state.frame_analysis)
    state.semantic_review = {
        "status": "semantic_labels_imported",
        "ready": True,
        "reviewed_frame_count": updated,
        "candidate_clip_count": len(state.candidate_clips),
        "expression_tag_counts": _tag_counts(state.frame_analysis),
        "codex_highlight_summary": _codex_highlight_summary(state.frame_analysis),
        "action_tag_counts": _action_tag_counts(state.frame_analysis),
        "action_group_counts": _action_group_counts(state.frame_analysis),
        "message": "Codex semantic labels imported and candidate clips recomputed.",
    }
    state.status = "semantic_review_imported"
    state.progress = max(state.progress, 62)
    save_project(state)
    write_json(project_dir(state.project_id) / "frame_analysis.json", state.frame_analysis)
    write_json(project_dir(state.project_id) / "candidate_clips.json", state.candidate_clips)
    write_json(project_dir(state.project_id) / "semantic_review.json", state.semantic_review)
    write_json(expression_review_dir(state.project_id) / "labels.json", {"labels": labels})
    return {
        "schema": "ai-fancut.codex-expression-labels-applied.v1",
        "project_id": state.project_id,
        "updated_frames": updated,
        "candidate_clip_count": len(state.candidate_clips),
        "expression_tag_counts": _tag_counts(state.frame_analysis),
        "codex_highlight_summary": _codex_highlight_summary(state.frame_analysis),
        "action_tag_counts": _action_tag_counts(state.frame_analysis),
        "action_group_counts": _action_group_counts(state.frame_analysis),
    }


def _select_review_rows(rows: list[dict], limit: int, mode: str) -> list[dict]:
    by_video: dict[str, list[dict]] = {}
    for row in rows:
        by_video.setdefault(str(row.get("video") or "unknown"), []).append(row)

    reviewable: list[dict] = []
    for group in by_video.values():
        strict = [
            row
            for row in group
            if row.get("face_detected")
            and row.get("human_frame_complete", True)
            and (
                row.get("shot_size") in {"closeup", "medium_closeup", "half_body"}
                if mode == "expression"
                else row.get("shot_size") in {"medium_closeup", "half_body", "full_body"}
            )
        ]
        relaxed = [
            row
            for row in group
            if (row.get("face_detected") or _review_row_has_context_value(row))
            and _review_row_relaxed_usable(row, mode)
        ]
        reviewable.extend(strict or relaxed)

    reviewable = reviewable or [row for row in rows if row.get("face_detected")]
    return _balanced_review_rows(reviewable, limit, mode)


def _balanced_review_rows(rows: list[dict], limit: int, mode: str) -> list[dict]:
    if not rows:
        return []
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(str(row.get("video") or "unknown"), []).append(row)
    if len(groups) <= 1:
        return sorted(rows, key=lambda row: _review_score(row, mode), reverse=True)[:limit]

    for video, group in groups.items():
        groups[video] = sorted(group, key=lambda row: _review_score(row, mode), reverse=True)

    selected: list[dict] = []
    selected_keys: set[str] = set()
    per_source = max(1, limit // len(groups))
    for video in sorted(groups):
        for row in groups[video][:per_source]:
            key = _frame_id(row)
            if key not in selected_keys and len(selected) < limit:
                selected.append(row)
                selected_keys.add(key)

    leftovers = sorted(
        [row for group in groups.values() for row in group if _frame_id(row) not in selected_keys],
        key=lambda row: _review_score(row, mode),
        reverse=True,
    )
    for row in leftovers:
        if len(selected) >= limit:
            break
        selected.append(row)
        selected_keys.add(_frame_id(row))

    return selected[:limit]


def _review_row_relaxed_usable(row: dict[str, Any], mode: str) -> bool:
    if _review_row_has_context_value(row):
        return 18 <= float(row.get("brightness") or 0) <= 248 and float(row.get("sharpness_score") or 0) >= 0.12
    if mode == "outfit_change" and row.get("shot_size") in {"medium_closeup", "half_body", "full_body"}:
        return 18 <= float(row.get("brightness") or 0) <= 248 and float(row.get("sharpness_score") or 0) >= 0.15
    return row.get("shot_size") in {"closeup", "medium_closeup", "half_body"} and float(row.get("sharpness_score") or 0) >= 0.2


def _review_row_has_context_value(row: dict[str, Any]) -> bool:
    visual_tags = set(row.get("visual_tags") or [])
    return (
        row.get("shot_size") in {"full_body", "wide", "long_shot", "unknown"}
        or row.get("motion_energy") == "high"
        or bool(visual_tags & {"stage_color_pop", "black_or_dark_frame", "flash_or_white_frame", "high_motion"})
        or float(row.get("stage_lighting_score") or 0) >= 5.5
    )


def _local_highlight_score(row: dict[str, Any]) -> float:
    existing = row.get("pre_codex_highlight_score")
    if existing is None:
        codex_meta = row.get("codex_expression") or {}
        existing = codex_meta.get("local_highlight_score")
    if existing is None:
        existing = row.get("highlight_score") or 0
        row["pre_codex_highlight_score"] = round(float(existing), 2)
    return round(float(existing), 2)


def _codex_weighted_highlight_score(
    local_score: float,
    codex_highlight_score: float,
    beauty_impact_score: float,
    expression_score: float,
    pose_score: float,
) -> float:
    semantic_score = max(codex_highlight_score, beauty_impact_score, expression_score * 0.92, pose_score * 0.88)
    if semantic_score <= 0:
        return round(local_score, 2)
    # Codex owns the high-semantics judgment, while local score still protects quality and framing.
    return round(min(10.0, semantic_score * 0.72 + local_score * 0.28), 2)


def _review_score(row: dict[str, Any], mode: str) -> float:
    if mode == "outfit_change":
        score = float(row.get("highlight_score") or 0) * 0.95
        score += float(row.get("pose_score") or 0) * 1.25
        score += float(row.get("face_ratio") or 0) * 8
        score += min(float(row.get("sharpness_score") or 0), 4.0) * 0.32
    else:
        score = float(row.get("highlight_score") or 0) * 1.4
        score += float(row.get("face_ratio") or 0) * 18
        score += float(row.get("sharpness_score") or 0) * 0.6
    if row.get("motion_energy") == "high":
        score += 4.0 if mode == "outfit_change" else 2.5
    if row.get("shot_size") in {"closeup", "medium_closeup"}:
        score += 2
    if mode == "outfit_change" and row.get("shot_size") in {"half_body", "full_body"}:
        score += 5
    action_tags = set(row.get("action_tags") or [])
    if mode == "outfit_change" and action_tags & {"pose_hit", "raise_hand", "hand_forward", "arms_open", "turn", "motion_peak"}:
        score += 4
    return score


def _read_video_frame(project_id: str, video_name: str, timestamp: float) -> np.ndarray | None:
    path = project_asset_dir("raw_videos", project_id) / video_name
    if not path.exists():
        return None
    cap = cv2.VideoCapture(str(path))
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, timestamp) * 1000)
        ok, frame = cap.read()
        return frame if ok else None
    finally:
        cap.release()


def _make_thumb(frame: np.ndarray, index: int, row: dict[str, Any]) -> np.ndarray:
    h, w = frame.shape[:2]
    target_w = 260
    target_h = 360
    scale = target_h / max(1, h)
    resized = cv2.resize(frame, (max(1, int(w * scale)), target_h))
    if resized.shape[1] >= target_w:
        x0 = max(0, (resized.shape[1] - target_w) // 2)
        thumb = resized[:, x0 : x0 + target_w]
    else:
        pad = target_w - resized.shape[1]
        thumb = cv2.copyMakeBorder(resized, 0, 0, pad // 2, pad - pad // 2, cv2.BORDER_CONSTANT, value=(18, 22, 24))
    cv2.rectangle(thumb, (0, 0), (78, 34), (0, 0, 0), -1)
    cv2.putText(thumb, f"{index:02d}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(thumb, f"{row.get('timestamp')}s", (88, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return thumb


def _tile_thumbs(thumbs: list[np.ndarray]) -> np.ndarray:
    if not thumbs:
        return np.zeros((360, 260, 3), dtype=np.uint8)
    cols = 4
    rows = (len(thumbs) + cols - 1) // cols
    h, w = thumbs[0].shape[:2]
    pad = 10
    sheet = np.full((rows * h + (rows + 1) * pad, cols * w + (cols + 1) * pad, 3), 245, dtype=np.uint8)
    for index, thumb in enumerate(thumbs):
        r = index // cols
        c = index % cols
        y = pad + r * (h + pad)
        x = pad + c * (w + pad)
        sheet[y : y + h, x : x + w] = thumb
    return sheet


def _frame_id(row: dict[str, Any]) -> str:
    return f"{row.get('video')}@{float(row.get('timestamp') or 0):.2f}"


def _tag_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = {tag: 0 for tag in EXPRESSION_TAGS}
    for row in rows:
        for tag in row.get("expression_tags") or []:
            if tag in counts:
                counts[tag] += 1
    return counts


def _codex_highlight_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    reviewed = [row for row in rows if row.get("codex_expression")]
    scored = [row for row in reviewed if float(row.get("codex_highlight_score") or 0) > 0 or float(row.get("beauty_impact_score") or 0) > 0]
    ranks: dict[str, int] = {}
    for row in reviewed:
        rank = str(row.get("semantic_rank") or "unranked")
        ranks[rank] = ranks.get(rank, 0) + 1
    top = sorted(
        [
            {
                "frame_id": _frame_id(row),
                "highlight_score": row.get("highlight_score"),
                "codex_highlight_score": row.get("codex_highlight_score"),
                "beauty_impact_score": row.get("beauty_impact_score"),
                "semantic_rank": row.get("semantic_rank"),
                "highlight_reason": row.get("highlight_reason"),
            }
            for row in scored
        ],
        key=lambda item: float(item.get("highlight_score") or 0),
        reverse=True,
    )[:8]
    return {
        "reviewed_frame_count": len(reviewed),
        "codex_scored_frame_count": len(scored),
        "semantic_rank_counts": ranks,
        "top_codex_highlights": top,
    }


def _action_tag_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = {tag: 0 for tag in ACTION_TAGS}
    for row in rows:
        for tag in row.get("action_tags") or []:
            if tag in counts:
                counts[tag] += 1
    return counts


def _action_group_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        action_name = str(row.get("action_name") or "")
        if action_name:
            counts[action_name] = counts.get(action_name, 0) + 1
    return counts
