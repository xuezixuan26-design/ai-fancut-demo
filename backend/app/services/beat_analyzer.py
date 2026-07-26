from pathlib import Path
import hashlib
import tempfile

from typing import Any

from app.utils.ffmpeg_utils import run_ffmpeg


VIDEO_AUDIO_EXTS = {".mp4", ".mov", ".m4v"}


def analyze_bgm(bgm_path: Path, target_duration: int | None = None) -> dict:
    energy_curve: list[list[float]] = []
    analysis_method = "fallback_uniform_beats"
    try:
        import librosa
        import numpy as np

        with _audio_source(bgm_path) as audio_path:
            y, sr = librosa.load(str(audio_path), sr=None, mono=True)
            detected_duration_sec = max(1.0, float(librosa.get_duration(y=y, sr=sr)))
            detected_duration = int(max(1, round(detected_duration_sec)))
            effective_duration = int(target_duration or detected_duration)
            tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
            beat_times = [round(float(t), 3) for t in beats if 0 <= float(t) <= effective_duration]
            if not beat_times:
                beat_times = [round(i * 0.5, 3) for i in range(1, effective_duration * 2)]
            strong_beats = beat_times[::4] or beat_times[::2]
            tempo_value = float(tempo[0] if hasattr(tempo, "__len__") else tempo)
            rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
            rms_times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=512)
            peak = float(np.percentile(rms, 95)) if len(rms) else 0.0
            if peak > 0:
                energy_curve = [
                    [round(float(time), 3), round(min(1.0, float(value) / peak), 4)]
                    for time, value in zip(rms_times, rms)
                    if float(time) <= effective_duration
                ][:: max(1, int(sr / 512 / 8))]
            analysis_method = "librosa_rms_structure_heuristic_v1"
    except Exception:
        effective_duration = int(target_duration or 30)
        detected_duration_sec = float(effective_duration)
        tempo_value = 120.0
        beat_times = [round(i * 0.5, 3) for i in range(1, effective_duration * 2)]
        strong_beats = beat_times[::4]

    structure = _infer_music_structure(
        duration_sec=float(target_duration or detected_duration_sec),
        beat_times=beat_times,
        strong_beats=strong_beats,
        energy_curve=energy_curve,
    )
    audio_hash = _file_hash(bgm_path)
    return {
        "schema": "ai-fancut.audio-knowledge.v1",
        "audio_id": audio_hash,
        "file_hash": audio_hash,
        "tempo": round(tempo_value, 2),
        "bpm": round(tempo_value, 2),
        "beats": beat_times,
        "strong_beats": strong_beats,
        "beat_list": [
            {"time_ms": int(round(time * 1000)), "is_strong": _near(time, strong_beats)}
            for time in beat_times
        ],
        "target_duration": effective_duration,
        "audio_duration_sec": round(float(target_duration or detected_duration_sec), 3),
        "duration_ms": int(round(float(target_duration or detected_duration_sec) * 1000)),
        "energy_curve": energy_curve,
        "segments": structure["segments"],
        "key_point_markers": structure["key_point_markers"],
        "structure_analysis": {
            "method": analysis_method,
            "confidence": structure["confidence"],
            "model_backed": False,
            "pending_features": ["music_structure_transformer", "vocal_activity_detection", "emotion_turn_model"],
        },
    }


def query_audio_structure(audio_knowledge: dict[str, Any], target_time_ms: int) -> dict[str, Any]:
    """Return deterministic editing guidance for one point on the music timeline."""
    target_ms = max(0, int(target_time_ms))
    segments = audio_knowledge.get("segments") or []
    segment = next(
        (item for item in segments if int(item.get("start_ms", 0)) <= target_ms < int(item.get("end_ms", 0))),
        segments[-1] if segments else {},
    )
    marker_window_ms = 120
    markers = [
        marker
        for marker in audio_knowledge.get("key_point_markers") or []
        if abs(int(marker.get("time_ms", -999999)) - target_ms) <= marker_window_ms
    ]
    return {
        "schema": "ai-fancut.audio-query.v1",
        "target_time_ms": target_ms,
        "segment": segment,
        "nearby_markers": markers,
        "is_key_point": bool(markers),
        "recommended_edit": {
            "shot_duration_range": segment.get("preferred_shot_duration_range", [0.8, 1.4]),
            "preferred_transition": segment.get("preferred_transition", ["hard_cut"]),
            "avoid_transition": segment.get("avoid_transition", []),
            "suitable_effect": segment.get("suitable_effect", {}),
        },
        "analysis_confidence": (audio_knowledge.get("structure_analysis") or {}).get("confidence", 0.0),
    }


def _infer_music_structure(
    duration_sec: float,
    beat_times: list[float],
    strong_beats: list[float],
    energy_curve: list[list[float]],
) -> dict[str, Any]:
    duration = max(1.0, float(duration_sec))
    drop_at = _drop_onset(duration, strong_beats, energy_curve)
    intro_end = min(drop_at * 0.42, duration * 0.2)
    intro_end = max(min(duration * 0.24, 2.0), intro_end)
    outro_start = max(drop_at + 0.8, duration * 0.84)
    outro_start = min(duration, outro_start)
    boundaries = [0.0, intro_end, drop_at, outro_start, duration]
    segment_types = ["intro", "build", "drop", "outro"]
    segments = []
    policies = {
        "intro": ([1.2, 2.0], ["hard_cut", "crossfade"], ["strobe_white", "shake_zoom"]),
        "build": ([1.0, 1.8], ["hard_cut", "soft_wash"], ["strobe_white"]),
        "drop": ([0.35, 0.9], ["hard_cut", "zoom_spin_flash", "flash_white"], ["crossfade"]),
        "outro": ([1.0, 1.8], ["hard_cut", "crossfade"], ["strobe_white", "shake_zoom"]),
    }
    for index, seg_type in enumerate(segment_types):
        start, end = boundaries[index], boundaries[index + 1]
        values = [value for time, value in energy_curve if start <= time < end]
        average = sum(values) / len(values) if values else _fallback_energy(seg_type)
        shot_range, preferred, avoid = policies[seg_type]
        segments.append(
            {
                "seg_type": seg_type,
                "start_ms": int(round(start * 1000)),
                "end_ms": int(round(end * 1000)),
                "avg_energy": round(float(average), 4),
                "energy_curve": [[int(round(t * 1000)), value] for t, value in energy_curve if start <= t < end],
                "has_vocal": None,
                "vocal_in_ms": None,
                "vocal_out_ms": None,
                "drum_pattern": "full_drum" if seg_type == "drop" else "light_drum" if seg_type == "build" else "unknown",
                "is_emotion_turn_point": seg_type == "drop",
                "suitable_effect": {
                    "slow_motion": seg_type in {"intro", "outro"},
                    "outfit_switch": seg_type == "drop",
                    "reveal_transition": seg_type == "drop",
                    "freeze_frame": seg_type in {"drop", "outro"},
                },
                "preferred_shot_duration_range": shot_range,
                "preferred_transition": preferred,
                "avoid_transition": avoid,
            }
        )
    markers = [
        {
            "time_ms": int(round(drop_at * 1000)),
            "marker_type": "drop_onset",
            "semantic_desc": "Energy-rise boundary aligned to the nearest strong beat.",
        }
    ]
    build_beats = [beat for beat in beat_times if intro_end <= beat < drop_at]
    if build_beats:
        markers.insert(
            0,
            {
                "time_ms": int(round(build_beats[-1] * 1000)),
                "marker_type": "build_last_beat",
                "semantic_desc": "Last detected beat before the inferred drop.",
            },
        )
    return {"segments": segments, "key_point_markers": markers, "confidence": 0.62 if energy_curve else 0.28}


def _drop_onset(duration: float, strong_beats: list[float], energy_curve: list[list[float]]) -> float:
    lower, upper = duration * 0.28, duration * 0.68
    candidate = duration * 0.46
    if energy_curve:
        window = max(2, min(8, len(energy_curve) // 20))
        best_delta = -1.0
        for index in range(window, len(energy_curve) - window):
            time = float(energy_curve[index][0])
            if not lower <= time <= upper:
                continue
            before = sum(point[1] for point in energy_curve[index - window:index]) / window
            after = sum(point[1] for point in energy_curve[index:index + window]) / window
            if after - before > best_delta:
                best_delta = after - before
                candidate = time
    nearby = [beat for beat in strong_beats if lower <= float(beat) <= upper]
    return min(nearby, key=lambda beat: abs(float(beat) - candidate)) if nearby else candidate


def _near(value: float, values: list[float], tolerance: float = 0.04) -> bool:
    return any(abs(float(value) - float(other)) <= tolerance for other in values)


def _fallback_energy(seg_type: str) -> float:
    return {"intro": 0.24, "build": 0.48, "drop": 0.82, "outro": 0.38}[seg_type]


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return hashlib.sha256(str(path).encode("utf-8")).hexdigest()


class _audio_source:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.temp_dir: tempfile.TemporaryDirectory | None = None
        self.audio_path = path

    def __enter__(self) -> Path:
        if self.path.suffix.lower() not in VIDEO_AUDIO_EXTS:
            return self.path
        self.temp_dir = tempfile.TemporaryDirectory()
        self.audio_path = Path(self.temp_dir.name) / "bgm_audio.wav"
        run_ffmpeg(["-i", str(self.path), "-vn", "-ac", "1", "-ar", "44100", str(self.audio_path)])
        return self.audio_path

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.temp_dir:
            self.temp_dir.cleanup()
