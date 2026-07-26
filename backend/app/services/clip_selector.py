from collections import Counter, defaultdict

from app.services.human_frame_completeness import frame_passes_completeness


def select_candidate_clips(frame_rows: list[dict], max_per_video: int = 16) -> list[dict]:
    by_video: dict[str, list[dict]] = defaultdict(list)
    for row in frame_rows:
        by_video[row["video"]].append(row)

    selected: list[dict] = []
    min_per_video = _min_candidates_per_video(len(by_video), max_per_video)
    for video, rows in by_video.items():
        rows = sorted(rows, key=lambda r: r["timestamp"])
        candidates = _strict_candidates_for_video(video, rows)
        if len(candidates) < min_per_video:
            candidates = _merge_candidates(
                candidates,
                _fallback_candidates_for_video(video, rows, limit=max(min_per_video, min(8, max_per_video))),
            )
        selected.extend(sorted(candidates, key=_candidate_selection_score, reverse=True)[:max_per_video])

    return _interleave_by_source(selected)


def _min_candidates_per_video(source_count: int, max_per_video: int) -> int:
    if source_count <= 1:
        return 0
    if source_count == 2:
        return min(max_per_video, 6)
    return min(max_per_video, 4)


def _strict_candidates_for_video(video: str, rows: list[dict]) -> list[dict]:
    thresholds = _adaptive_thresholds(rows)
    groups: list[list[dict]] = []
    current: list[dict] = []
    for row in rows:
        valid = (
            (row["face_detected"] or _row_has_context_value(row))
            and (frame_passes_completeness(row) or _context_frame_usable(row))
            and _row_balanced_score(row) >= thresholds["balanced_score"]
            and thresholds["brightness_min"] <= row["brightness"] <= thresholds["brightness_max"]
            and row["sharpness_score"] >= thresholds["sharpness"]
        )
        if valid:
            current.append(row)
        elif current:
            groups.append(current)
            current = []
    if current:
        groups.append(current)

    candidates: list[dict] = []
    for group in groups:
        start = max(0.0, group[0]["timestamp"] - 0.2)
        end = group[-1]["timestamp"] + 0.8
        duration = end - start
        if duration < 0.8:
            end = start + 0.8
            duration = 0.8
        if duration > 3.0:
            best = max(group, key=lambda r: r["highlight_score"])
            start = max(0.0, best["timestamp"] - 0.6)
            end = start + 1.6
            duration = 1.6
        candidates.append(_candidate_from_group(video, start, end, duration, group))
    return candidates


def _fallback_candidates_for_video(video: str, rows: list[dict], limit: int) -> list[dict]:
    usable_rows = [
        row
        for row in rows
        if (row.get("face_detected") or _row_has_context_value(row))
        and (_relaxed_frame_usable(row) or _context_frame_usable(row))
        and 20 <= row.get("brightness", 0) <= 245
        and row.get("sharpness_score", 0) >= 0.2
    ]

    fallback: list[dict] = []
    for row in _diverse_rows(sorted(usable_rows, key=_row_balanced_score, reverse=True), limit=limit):
        start = max(0.0, float(row["timestamp"]) - 0.2)
        end = start + 1.4
        clip = _candidate_from_group(video, start, end, 1.4, [row])
        clip["highlight_score"] = round(max(4.2, row.get("highlight_score", 0), _row_balanced_score(row) * 0.72), 2)
        clip["source_balance_score"] = round(_row_balanced_score(row), 2)
        clip["selection_policy"] = "source_minimum_floor"
        clip["recommended_usage"] = "fallback"
        clip["reason"] = "素材均衡兜底片段：该视频高分镜头较少，但仍会进入候选，避免只使用第一段素材"
        fallback.append(clip)
    return fallback


def _interleave_by_source(candidates: list[dict]) -> list[dict]:
    by_source: dict[str, list[dict]] = defaultdict(list)
    for candidate in sorted(candidates, key=lambda c: c["highlight_score"], reverse=True):
        by_source[candidate["source"]].append(candidate)

    ordered_sources = sorted(by_source)
    interleaved: list[dict] = []
    while any(by_source.values()):
        for source in ordered_sources:
            if by_source[source]:
                interleaved.append(by_source[source].pop(0))
    return interleaved


def _adaptive_thresholds(rows: list[dict]) -> dict[str, float]:
    usable_rows = [row for row in rows if row.get("face_detected") or _row_has_context_value(row)]
    balanced_scores = sorted([_row_balanced_score(row) for row in usable_rows], reverse=True)
    sharpness_values = sorted([float(row.get("sharpness_score") or 0) for row in usable_rows])
    top_score = balanced_scores[0] if balanced_scores else 0.0
    median_sharpness = sharpness_values[len(sharpness_values) // 2] if sharpness_values else 0.0
    return {
        "balanced_score": max(4.1, min(5.8, top_score - 1.6)),
        "sharpness": max(0.35, min(2.2, median_sharpness * 0.72 if median_sharpness else 2.2)),
        "brightness_min": 28.0,
        "brightness_max": 238.0,
    }


def _row_balanced_score(row: dict) -> float:
    highlight = float(row.get("highlight_score") or 0)
    codex = max(
        float(row.get("codex_highlight_score") or 0),
        float(row.get("beauty_impact_score") or 0),
        float(row.get("expression_score") or 0) * 0.92,
        float(row.get("pose_score") or 0) * 0.95,
    )
    action_bonus = 0.0
    action_tags = set(row.get("action_tags") or [])
    expression_tags = set(row.get("expression_tags") or [])
    visual_tags = set(row.get("visual_tags") or [])
    context_bonus = 0.0
    if row.get("motion_energy") == "high" or "high_motion" in visual_tags:
        action_bonus += 0.8
    if action_tags & {"pose_hit", "raise_hand", "hand_forward", "arms_open", "turn", "motion_peak"}:
        action_bonus += 1.2
    if expression_tags & {"pose_hit", "hair_whip_turn"}:
        action_bonus += 0.7
    if row.get("shot_size") in {"half_body", "full_body", "medium_closeup"}:
        action_bonus += 0.7
    if row.get("shot_size") in {"full_body", "wide", "long_shot", "unknown"}:
        context_bonus += 0.9
    if visual_tags & {"stage_color_pop", "black_or_dark_frame", "flash_or_white_frame", "high_motion"}:
        context_bonus += 0.8
    if row.get("scene_role") in {"opening", "transition", "supporting", "beat_cut"}:
        context_bonus += 0.45
    quality = min(1.0, max(0.0, float(row.get("sharpness_score") or 0) / 3.2)) * 1.2
    quality += min(1.0, max(0.0, float(row.get("face_ratio") or 0) / 0.18)) * 0.7
    stage_quality = (
        float(row.get("stage_lighting_score") or 0) * 0.18
        + float(row.get("center_score") or 0) * 0.12
        + float(row.get("stability_score") or 0) * 0.12
    )
    return round(max(highlight, codex) * 0.58 + quality + action_bonus + context_bonus + stage_quality, 3)


def _candidate_selection_score(candidate: dict) -> float:
    score = float(candidate.get("source_balance_score") or candidate.get("highlight_score") or 0)
    score += float(candidate.get("pose_score") or 0) * 0.22
    if candidate.get("recommended_usage") == "fallback":
        score -= 0.25
    if candidate.get("shot_size") in {"half_body", "full_body", "medium_closeup"}:
        score += 0.5
    if candidate.get("recommended_usage") in {"atmosphere", "transition", "establishing"}:
        score += 0.55
    if set(candidate.get("action_tags") or []) & {"pose_hit", "raise_hand", "hand_forward", "arms_open", "turn", "motion_peak"}:
        score += 0.9
    return round(score, 3)


def _relaxed_frame_usable(row: dict) -> bool:
    if frame_passes_completeness(row):
        return True
    check = row.get("human_frame_completeness") or {}
    face_score = float(check.get("face_complete_score") or 0)
    body_score = float(check.get("body_complete_score") or 0)
    if row.get("shot_size") in {"half_body", "full_body"} and body_score >= 0.45:
        return True
    return face_score >= 0.45 and body_score >= 0.35


def _row_has_context_value(row: dict) -> bool:
    visual_tags = set(row.get("visual_tags") or [])
    return (
        row.get("shot_size") in {"full_body", "wide", "long_shot", "unknown"}
        or row.get("motion_energy") == "high"
        or bool(visual_tags & {"stage_color_pop", "black_or_dark_frame", "flash_or_white_frame", "high_motion"})
        or float(row.get("stage_lighting_score") or 0) >= 5.5
    )


def _context_frame_usable(row: dict) -> bool:
    if not _row_has_context_value(row):
        return False
    brightness = float(row.get("brightness") or 0)
    sharpness = float(row.get("sharpness_score") or 0)
    return 18 <= brightness <= 248 and sharpness >= 0.12


def _merge_candidates(primary: list[dict], fallback: list[dict]) -> list[dict]:
    merged: list[dict] = []
    seen: set[tuple[str, float, float]] = set()
    for candidate in [*primary, *fallback]:
        key = (str(candidate.get("source")), round(float(candidate.get("start") or 0), 2), round(float(candidate.get("end") or 0), 2))
        if key in seen:
            continue
        merged.append(candidate)
        seen.add(key)
    return merged


def _candidate_from_group(video: str, start: float, end: float, duration: float, group: list[dict]) -> dict:
    avg = lambda key: sum(float(r.get(key, 0)) for r in group) / len(group)
    score = avg("highlight_score")
    face_ratio = avg("face_ratio")
    crop_center = _avg_center(group)
    subject_frame = _group_subject_frame(group)
    if subject_frame.get("center"):
        crop_center = (round(float(subject_frame["center"][0]), 4), round(float(subject_frame["center"][1]), 4))
    shot_size = _majority(group, "shot_size", "unknown")
    subject_position = _majority(group, "subject_position", "unknown")
    visual_tags = _merged_tags(group)
    expression_tags = _merged_expression_tags(group)
    expression_score = avg("expression_score")
    beauty_impact_score = avg("beauty_impact_score")
    codex_highlight_score = avg("codex_highlight_score")
    action_tags = _merged_list(group, "action_tags")
    action_name = _majority_non_empty(group, "action_name")
    view_bucket = _majority_non_empty(group, "view_bucket")
    outfit_signature = _majority_non_empty(group, "outfit_signature")
    outfit_color = _majority_non_empty(group, "outfit_color")
    pose_score = avg("pose_score")
    source_balance_score = sum(_row_balanced_score(row) for row in group) / len(group)
    usage = _recommended_usage(score, face_ratio, shot_size, visual_tags, group)
    return {
        "source": video,
        "start": round(start, 2),
        "end": round(end, 2),
        "duration": round(duration, 2),
        "highlight_score": round(score, 2),
        "source_balance_score": round(source_balance_score, 2),
        "face_ratio": round(face_ratio, 4),
        "human_frame_complete": all(frame_passes_completeness(row) for row in group),
        "human_frame_completeness": _group_completeness(group),
        "crop_center": crop_center,
        "subject_frame": subject_frame,
        "face_count": max(int(row.get("face_count") or 0) for row in group),
        "sharpness_score": round(avg("sharpness_score"), 2),
        "brightness": round(avg("brightness"), 2),
        "saturation": round(avg("saturation"), 2),
        "composition_score": round(avg("center_score"), 2),
        "atmosphere_score": round((avg("brightness_score") + avg("stability_score") + avg("stage_lighting_score")) / 3, 2),
        "shot_size": shot_size,
        "subject_position": subject_position,
        "motion_energy": _majority(group, "motion_energy", "unknown"),
        "stage_lighting_score": round(avg("stage_lighting_score"), 2),
        "visual_tags": visual_tags,
        "expression_tags": expression_tags,
        "expression_score": round(expression_score, 2),
        "beauty_impact_score": round(beauty_impact_score, 2),
        "codex_highlight_score": round(codex_highlight_score, 2),
        "semantic_rank": _majority_non_empty(group, "semantic_rank"),
        "highlight_reasons": _merged_list(group, "highlight_reason")[:3],
        "usable_for_styles": _merged_list(group, "usable_for_styles"),
        "action_tags": action_tags,
        "action_name": action_name,
        "pose_score": round(pose_score, 2),
        "view_bucket": view_bucket,
        "outfit_signature": outfit_signature,
        "outfit_color": outfit_color,
        "scene_role": _majority(group, "scene_role", "supporting"),
        "recommended_usage": usage,
        "reason": group[0].get("reason", "高光候选片段"),
    }


def _recommended_usage(score: float, face_ratio: float, shot_size: str, visual_tags: list[str], group: list[dict]) -> str:
    if score >= 8.2 and (face_ratio >= 0.12 or shot_size == "closeup"):
        return "opening"
    if "flash_or_white_frame" in visual_tags:
        return "transition"
    if shot_size in {"wide", "long_shot", "unknown"} and ("stage_color_pop" in visual_tags or _avg_group(group, "stage_lighting_score") >= 5.5):
        return "establishing"
    if shot_size == "full_body" and any(row.get("motion_energy") == "high" for row in group):
        return "full_body_action"
    if shot_size in {"full_body", "wide", "long_shot", "unknown"}:
        return "atmosphere"
    if "high_motion" in visual_tags or any(row.get("scene_role") == "beat_cut" for row in group):
        return "beat_cut"
    if shot_size in {"closeup", "medium_closeup"}:
        return "beauty_hold"
    return "supporting"


def _avg_group(group: list[dict], key: str) -> float:
    return sum(float(row.get(key) or 0) for row in group) / max(1, len(group))


def _majority(group: list[dict], key: str, fallback: str) -> str:
    values = [str(row.get(key) or fallback) for row in group]
    return Counter(values).most_common(1)[0][0] if values else fallback


def _merged_tags(group: list[dict]) -> list[str]:
    tags: list[str] = []
    for row in group:
        for tag in row.get("visual_tags", []):
            if tag not in tags:
                tags.append(tag)
    return tags


def _merged_expression_tags(group: list[dict]) -> list[str]:
    return _merged_list(group, "expression_tags")


def _merged_list(group: list[dict], key: str) -> list[str]:
    values: list[str] = []
    for row in group:
        for value in row.get(key, []):
            if value not in values:
                values.append(value)
    return values


def _majority_non_empty(group: list[dict], key: str) -> str:
    values = [str(row.get(key) or "") for row in group if row.get(key)]
    return Counter(values).most_common(1)[0][0] if values else ""


def _avg_center(group: list[dict]) -> tuple[float, float] | None:
    centers = [row.get("face_center") for row in group if row.get("face_center")]
    if not centers:
        return None
    x = sum(float(center[0]) for center in centers) / len(centers)
    y = sum(float(center[1]) for center in centers) / len(centers)
    return (round(x, 4), round(y, 4))


def _group_completeness(group: list[dict]) -> dict:
    checks = [row.get("human_frame_completeness") or {} for row in group]
    if not checks:
        return {"complete": False, "face_complete_score": 0.0, "body_complete_score": 0.0, "reject_reasons": ["missing_check"]}
    face_score = sum(float(check.get("face_complete_score") or 0) for check in checks) / len(checks)
    body_score = sum(float(check.get("body_complete_score") or 0) for check in checks) / len(checks)
    reasons: list[str] = []
    for check in checks:
        for reason in check.get("reject_reasons") or []:
            if reason not in reasons:
                reasons.append(reason)
    return {
        "complete": all(bool(check.get("complete")) for check in checks),
        "face_complete_score": round(face_score, 3),
        "body_complete_score": round(body_score, 3),
        "reject_reasons": reasons,
    }


def _group_subject_frame(group: list[dict]) -> dict:
    frames = [row.get("subject_frame") or {} for row in group if row.get("subject_frame")]
    if not frames:
        return {"mode": "center_default", "face_count": 0, "bbox": [0.18, 0.08, 0.82, 0.96], "center": [0.5, 0.52], "is_group": False}
    x1 = min(float(frame.get("bbox", [0.18, 0.08, 0.82, 0.96])[0]) for frame in frames)
    y1 = min(float(frame.get("bbox", [0.18, 0.08, 0.82, 0.96])[1]) for frame in frames)
    x2 = max(float(frame.get("bbox", [0.18, 0.08, 0.82, 0.96])[2]) for frame in frames)
    y2 = max(float(frame.get("bbox", [0.18, 0.08, 0.82, 0.96])[3]) for frame in frames)
    face_count = max(int(frame.get("face_count") or 0) for frame in frames)
    is_group = any(bool(frame.get("is_group")) for frame in frames) or face_count >= 2
    mode = "group_safe" if is_group else "single_subject"
    return {
        "mode": mode,
        "face_count": face_count,
        "bbox": [round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)],
        "center": [round((x1 + x2) / 2, 4), round((y1 + y2) / 2, 4)],
        "is_group": is_group,
    }


def _diverse_rows(rows: list[dict], limit: int) -> list[dict]:
    rows_by_time = sorted(rows, key=lambda r: r.get("timestamp", 0))
    if len(rows_by_time) <= limit:
        return rows_by_time
    bucket_size = max(1, len(rows_by_time) // limit)
    selected = []
    for index in range(0, len(rows_by_time), bucket_size):
        bucket = rows_by_time[index : index + bucket_size]
        if not bucket:
            continue
        selected.append(max(bucket, key=_row_balanced_score))
        if len(selected) >= limit:
            break
    return selected
