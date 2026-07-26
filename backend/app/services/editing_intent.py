from __future__ import annotations

import re
from typing import Any


FACE_KEYWORDS = [
    "\u7a81\u51fa\u8138",
    "\u4eba\u8138",
    "\u7279\u5199",
    "\u795e\u989c",
    "\u989c\u503c",
    "\u8138\u90e8",
]
LOW_FLASH_KEYWORDS = [
    "\u5c11\u95ea",
    "\u4e0d\u8981\u592a\u95ea",
    "\u522b\u592a\u95ea",
    "\u4e0d\u95ea",
    "\u5c11\u4e00\u70b9\u95ea",
    "\u4e0d\u8981\u592a\u82b1",
    "\u522b\u592a\u82b1",
]
ENERGY_KEYWORDS = [
    "\u66f4\u71c3",
    "\u71c3",
    "\u5361\u70b9",
    "\u9f13\u70b9",
    "\u8282\u594f\u5f3a",
    "\u9ad8\u80fd",
]
CLEAN_KEYWORDS = [
    "\u6162\u4e00\u70b9",
    "\u8212\u7f13",
    "\u9ad8\u7ea7",
    "\u5e72\u51c0",
    "\u4e0d\u8981\u4e71",
    "\u522b\u4e71",
]
BGM_MATCH_KEYWORDS = [
    "\u8ddfbgm\u4e00\u6837",
    "\u8ddf\u97f3\u4e50\u4e00\u6837",
    "\u7b49\u957f",
    "\u97f3\u4e50\u591a\u957f",
    "bgm\u591a\u957f",
]
CUSTOM_DURATION_KEYWORDS = [
    "\u81ea\u5b9a\u4e49\u65f6\u957f",
    "\u6309\u6211\u8bbe\u7f6e",
    "\u6309\u6ed1\u6746",
    "\u622a\u53d6",
]
STAGE_COLOR_KEYWORDS = [
    "\u821e\u53f0\u8272",
    "\u821e\u53f0\u611f",
    "\u901a\u900f",
    "\u80a4\u8272",
    "\u4e0d\u8981\u810f",
]
FIRST_VERSE_KEYWORDS = [
    "\u5531\u5b8c\u7b2c\u4e00\u904d",
    "\u7b2c\u4e00\u904d",
    "\u4e00\u904d\u5373\u53ef",
    "\u5531\u5b8c\u4e00\u904d",
]
BEFORE_FIRST_LYRIC_KEYWORDS = [
    "\u7b2c\u4e00\u53e5\u6b4c\u8bcd\u524d",
    "\u6b4c\u8bcd\u524d",
    "\u5f00\u5531\u524d",
    "\u4eba\u58f0\u524d",
]
SECOND_VIDEO_MOTION_KEYWORDS = [
    "\u7b2c\u4e8c\u6bb5\u89c6\u9891",
    "\u7b2c\u4e8c\u4e2a\u89c6\u9891",
    "\u540e\u534a\u6bb5",
    "b\u6bb5",
]
SPEED_RAMP_KEYWORDS = ["\u53d8\u901f", "\u52a0\u901f", "\u901f\u5ea6\u53d8\u5316"]
ZOOM_IN_KEYWORDS = ["\u955c\u5934\u62c9\u8fd1", "\u62c9\u8fd1", "\u653e\u5927", "\u63a8\u8fd1"]
DIRECT_USE_KEYWORDS = ["\u76f4\u63a5\u4f7f\u7528", "\u76f4\u63a5\u7528", "\u5b8c\u6574\u4fdd\u7559", "\u4e0d\u9700\u8981\u526a\u8f91", "\u4e0d\u526a", "\u539f\u7247\u4fdd\u7559"]
REFERENCE_ONLY_KEYWORDS = ["\u53ea\u4f5c\u53c2\u8003", "\u4ec5\u4f5c\u53c2\u8003", "\u53ea\u53c2\u8003"]
EXCLUDE_SOURCE_KEYWORDS = ["\u4e0d\u4f7f\u7528", "\u4e0d\u8981\u7528", "\u522b\u7528", "\u6392\u9664"]
START_PLACEMENT_KEYWORDS = ["\u653e\u5f00\u5934", "\u653e\u5728\u5f00\u5934", "\u4f5c\u4e3a\u5f00\u5934", "\u524d\u9762", "\u5f00\u573a"]
END_PLACEMENT_KEYWORDS = ["\u653e\u6700\u540e", "\u653e\u5728\u6700\u540e", "\u653e\u7ed3\u5c3e", "\u4f5c\u4e3a\u7ed3\u5c3e", "\u6700\u540e", "\u7ed3\u5c3e"]
MIDDLE_PLACEMENT_KEYWORDS = ["\u653e\u4e2d\u95f4", "\u4e2d\u95f4", "\u8fc7\u6e21\u6bb5"]


def parse_editing_intent(text: str | None) -> dict[str, Any]:
    raw = (text or "").strip()
    normalized = raw.lower().replace(" ", "")
    intent: dict[str, Any] = {
        "schema": "ai-fancut.editing-intent.v1",
        "raw_text": raw,
        "primary_goal": "auto",
        "face_priority": "medium",
        "transition_intensity": "medium",
        "beat_density": "auto",
        "duration_policy": "match_bgm",
        "requested_duration_sec": None,
        "music_cut_policy": "auto",
        "bridge_timing": "auto",
        "reveal_motion": {},
        "source_usage_requests": [],
        "color_policy": "auto",
        "must_have": [],
        "avoid": [],
        "notes": raw,
    }

    def add_once(key: str, value: str) -> None:
        if value not in intent[key]:
            intent[key].append(value)

    if _has_any(normalized, FACE_KEYWORDS):
        intent["primary_goal"] = "face_highlight"
        intent["face_priority"] = "high"
        add_once("must_have", "closeup_peak")

    if _has_any(normalized, LOW_FLASH_KEYWORDS):
        intent["transition_intensity"] = "low"
        add_once("avoid", "too_many_flash")
        add_once("avoid", "strong_spin_transition")

    if _has_any(normalized, ENERGY_KEYWORDS):
        intent["beat_density"] = "high"
        add_once("must_have", "beat_hit_visual_change")

    if _has_any(normalized, CLEAN_KEYWORDS):
        if intent["beat_density"] == "auto":
            intent["beat_density"] = "medium"
        if intent["transition_intensity"] == "medium":
            intent["transition_intensity"] = "low"
        intent["color_policy"] = "clean_beauty"
        add_once("avoid", "visual_fatigue")

    if _has_any(normalized, BGM_MATCH_KEYWORDS):
        intent["duration_policy"] = "match_bgm"

    requested_duration = _duration_seconds(normalized)
    if requested_duration:
        intent["duration_policy"] = "custom"
        intent["requested_duration_sec"] = requested_duration

    if _has_any(normalized, CUSTOM_DURATION_KEYWORDS):
        intent["duration_policy"] = "custom"

    if _has_any(normalized, FIRST_VERSE_KEYWORDS):
        intent["music_cut_policy"] = "first_verse_only"
        add_once("must_have", "bgm_ends_after_first_verse")

    if _has_any(normalized, BEFORE_FIRST_LYRIC_KEYWORDS):
        intent["bridge_timing"] = "before_first_lyric"
        add_once("must_have", "contrast_turn_before_first_lyric")

    if _has_any(normalized, SECOND_VIDEO_MOTION_KEYWORDS):
        reveal_motion = dict(intent.get("reveal_motion") or {})
        if _has_any(normalized, SPEED_RAMP_KEYWORDS):
            reveal_motion["speed_ramp"] = "increase_for_second_video"
            add_once("must_have", "second_video_speed_ramp")
        if _has_any(normalized, ZOOM_IN_KEYWORDS):
            reveal_motion["zoom"] = "stronger_push_in_for_second_video"
            add_once("must_have", "second_video_zoom_in")
        intent["reveal_motion"] = reveal_motion

    if _has_any(normalized, STAGE_COLOR_KEYWORDS):
        intent["color_policy"] = "stage_adaptive_skin_protected"
        add_once("avoid", "dirty_skin_tone")

    intent["source_usage_requests"] = _source_usage_requests(raw, normalized)

    return intent


def _has_any(text: str, keywords: list[str]) -> bool:
    return any(keyword.lower().replace(" ", "") in text for keyword in keywords)


def _duration_seconds(text: str) -> int | None:
    match = re.search(r"(\d{1,3})(?:s|\u79d2)", text)
    if not match:
        return None
    value = int(match.group(1))
    return value if 2 <= value <= 180 else None


def _source_usage_requests(raw_text: str, normalized: str) -> list[dict[str, Any]]:
    requests: list[dict[str, Any]] = []
    if not normalized:
        return requests
    for source_index in _mentioned_source_indices(normalized):
        window = _source_context_window(normalized, source_index)
        mode = ""
        if _has_any(window, DIRECT_USE_KEYWORDS):
            mode = "use_directly"
        elif _has_any(window, REFERENCE_ONLY_KEYWORDS):
            mode = "reference_only"
        elif _has_any(window, EXCLUDE_SOURCE_KEYWORDS):
            mode = "exclude"
        if not mode:
            continue
        requests.append(
            {
                "source_index": source_index,
                "mode": mode,
                "placement": _source_placement(window),
                "trim": _source_trim_policy(window),
                "allow_transition": True,
                "allow_color_grade": True,
                "allow_speed_change": False if mode == "use_directly" else None,
                "raw_context": window,
                "raw_text": raw_text,
            }
        )
    return requests


def _mentioned_source_indices(text: str) -> list[int]:
    indices: list[int] = []
    ordinal_map = {
        "\u4e00": 1,
        "\u4e8c": 2,
        "\u4e24": 2,
        "\u4e09": 3,
        "\u56db": 4,
        "\u4e94": 5,
        "\u516d": 6,
        "\u4e03": 7,
        "\u516b": 8,
        "\u4e5d": 9,
        "\u5341": 10,
    }
    for match in re.finditer(r"\u7b2c(\d{1,2})(?:\u6bb5|\u4e2a)?(?:\u7d20\u6750|\u89c6\u9891)?", text):
        indices.append(int(match.group(1)))
    for char, value in ordinal_map.items():
        if re.search(rf"\u7b2c{char}(?:\u6bb5|\u4e2a)?(?:\u7d20\u6750|\u89c6\u9891)?", text):
            indices.append(value)
    return sorted(set(index for index in indices if 1 <= index <= 20))


def _source_context_window(text: str, source_index: int) -> str:
    markers = [f"\u7b2c{source_index}", f"\u7b2c{_chinese_ordinal(source_index)}"]
    positions = [text.find(marker) for marker in markers if text.find(marker) >= 0]
    if not positions:
        return text
    start = min(positions)
    other_starts = [
        match.start()
        for match in re.finditer(r"\u7b2c(?:\d{1,2}|[\u4e00\u4e8c\u4e24\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341])", text)
        if match.start() > start
    ]
    end = min(other_starts) if other_starts else min(len(text), start + 80)
    return text[start:end]


def _source_placement(window: str) -> str:
    if _has_any(window, START_PLACEMENT_KEYWORDS):
        return "start"
    if _has_any(window, END_PLACEMENT_KEYWORDS):
        return "end"
    if _has_any(window, MIDDLE_PLACEMENT_KEYWORDS):
        return "middle"
    return "preserve_upload_order"


def _source_trim_policy(window: str) -> dict[str, Any]:
    range_match = re.search(r"\u4ece?(\d{1,3})(?:s|\u79d2)\u5230(\d{1,3})(?:s|\u79d2)", window)
    if range_match:
        return {"mode": "range", "start": int(range_match.group(1)), "end": int(range_match.group(2))}
    first_match = re.search(r"(?:\u524d|\u5f00\u5934)(\d{1,3})(?:s|\u79d2)", window)
    if first_match:
        return {"mode": "head", "duration": int(first_match.group(1))}
    duration_match = re.search(r"(?:\u53ea\u7528|\u7528|保留|截取)(\d{1,3})(?:s|\u79d2)", window)
    if duration_match:
        return {"mode": "head", "duration": int(duration_match.group(1))}
    return {"mode": "full"}


def _chinese_ordinal(index: int) -> str:
    values = {1: "\u4e00", 2: "\u4e8c", 3: "\u4e09", 4: "\u56db", 5: "\u4e94", 6: "\u516d", 7: "\u4e03", 8: "\u516b", 9: "\u4e5d", 10: "\u5341"}
    return values.get(index, str(index))
