from __future__ import annotations

from typing import Any

from app.services.face_analyzer import FaceResult


GLOBAL_COMPLETENESS_CONSTRAINT: dict[str, Any] = {
    "constraint_id": "human_frame_completeness",
    "constraint_name": "human frame completeness check",
    "priority": "highest",
    "rule": "Reject frames where the idol subject is not fully inside the frame before candidate selection.",
    "reject_conditions": [
        "face_bbox_touches_frame_edge",
        "head_region_missing_or_too_close_to_top_edge",
        "half_face_or_tiny_partial_face_only",
        "upper_body_or_subject_anchor_too_close_to_frame_edge",
        "face_too_small_for_closeup_candidate",
        "likely_obscured_or_unreliable_face_detection",
    ],
    "action": "discard_before_candidate_pool",
}


STYLE_COMPLETENESS_PROFILES: dict[str, dict[str, Any]] = {
    "god_face_beat": {
        "human_completeness_strict": True,
        "face_complete_threshold": 0.9,
        "body_complete_threshold": 0.7,
        "allow_partial_face": False,
        "allow_cut_head": False,
        "allow_cut_shoulder": False,
    },
    "divine_beat": {
        "human_completeness_strict": True,
        "face_complete_threshold": 0.9,
        "body_complete_threshold": 0.7,
        "allow_partial_face": False,
        "allow_cut_head": False,
        "allow_cut_shoulder": False,
    },
    "korean_cold_white": {
        "human_completeness_strict": True,
        "face_complete_threshold": 0.85,
        "body_complete_threshold": 0.75,
        "allow_partial_face": False,
        "allow_cut_body": False,
        "allow_obscured_face": False,
    },
    "korean_cool_white": {
        "human_completeness_strict": True,
        "face_complete_threshold": 0.85,
        "body_complete_threshold": 0.75,
        "allow_partial_face": False,
        "allow_cut_body": False,
        "allow_obscured_face": False,
    },
    "cinema_mood": {
        "human_completeness_strict": "medium",
        "face_complete_threshold": 0.8,
        "body_complete_threshold": 0.65,
        "allow_partial_face": False,
        "allow_cut_body_edge": "occasionally",
        "allow_environment_framing": True,
    },
    "cinematic": {
        "human_completeness_strict": "medium",
        "face_complete_threshold": 0.8,
        "body_complete_threshold": 0.65,
        "allow_partial_face": False,
        "allow_cut_body_edge": "occasionally",
        "allow_environment_framing": True,
    },
    "high_energy_outfit_change": {
        "human_completeness_strict": True,
        "face_complete_threshold": 0.9,
        "body_complete_threshold": 0.85,
        "allow_partial_face": False,
        "allow_cut_head": False,
        "allow_cut_shoulder": False,
        "allow_cut_torso": False,
    },
}


def analyze_human_frame_completeness(face: FaceResult, frame_width: int, frame_height: int) -> dict[str, Any]:
    if not face.detected or not face.bbox:
        return _result(False, 0.0, 0.0, ["no_reliable_face_detected"])

    x, y, width, height = face.bbox
    right = x + width
    bottom = y + height
    x_margin = min(x, max(0, frame_width - right)) / max(1, frame_width)
    y_top_margin = y / max(1, frame_height)
    y_bottom_margin = max(0, frame_height - bottom) / max(1, frame_height)
    face_ratio = face.ratio
    center_x, center_y = face.center or (0.5, 0.5)

    reject_reasons: list[str] = []
    face_complete_score = 1.0
    body_complete_score = 1.0

    if x <= 1 or right >= frame_width - 1:
        reject_reasons.append("face_bbox_touches_left_or_right_edge")
        face_complete_score -= 0.55
    if y <= 1:
        reject_reasons.append("face_bbox_touches_top_edge")
        face_complete_score -= 0.55
    if y_top_margin < 0.018:
        reject_reasons.append("head_region_too_close_to_top_edge")
        face_complete_score -= 0.28
    if x_margin < 0.018:
        reject_reasons.append("face_too_close_to_side_edge")
        face_complete_score -= 0.28
    if face_ratio < 0.012:
        reject_reasons.append("face_too_small_or_partial")
        face_complete_score -= 0.35
    if face.confidence and face.confidence < 0.5:
        reject_reasons.append("low_face_detection_confidence")
        face_complete_score -= 0.2

    if center_x < 0.08 or center_x > 0.92:
        reject_reasons.append("subject_anchor_too_close_to_horizontal_edge")
        body_complete_score -= 0.35
    if center_y < 0.08:
        reject_reasons.append("subject_anchor_too_close_to_top_edge")
        body_complete_score -= 0.35
    if y_bottom_margin < 0.02 and face_ratio < 0.08:
        reject_reasons.append("upper_body_likely_cut_by_bottom_edge")
        body_complete_score -= 0.25

    face_complete_score = round(max(0.0, min(1.0, face_complete_score)), 3)
    body_complete_score = round(max(0.0, min(1.0, body_complete_score)), 3)
    complete = face_complete_score >= 0.8 and body_complete_score >= 0.65 and not _has_hard_reject(reject_reasons)
    return _result(complete, face_complete_score, body_complete_score, reject_reasons)


def frame_passes_completeness(row: dict[str, Any]) -> bool:
    check = row.get("human_frame_completeness") or {}
    return bool(row.get("human_frame_complete")) and float(check.get("face_complete_score") or 0) >= 0.8


def _has_hard_reject(reasons: list[str]) -> bool:
    hard = {
        "face_bbox_touches_left_or_right_edge",
        "face_bbox_touches_top_edge",
        "face_too_small_or_partial",
        "subject_anchor_too_close_to_horizontal_edge",
    }
    return any(reason in hard for reason in reasons)


def _result(complete: bool, face_score: float, body_score: float, reasons: list[str]) -> dict[str, Any]:
    return {
        "complete": complete,
        "face_complete_score": round(face_score, 3),
        "body_complete_score": round(body_score, 3),
        "reject_reasons": reasons,
        "constraint_id": GLOBAL_COMPLETENESS_CONSTRAINT["constraint_id"],
    }
