"""Sample-Based Timeline Engine: tính timeline bằng số audio samples thực tế với metadata trung thực."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


def build_sample_timeline(
    *,
    project_id: str,
    project_name: str,
    language: str,
    voice_id: str,
    engine: str,
    model_name: str = "",
    model_version: str = "",
    audio_file: str,
    sample_rate: int,
    sentence_entries: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Xây dựng timeline JSON hoàn toàn từ số samples thực tế của từng segment WAV."""
    segments: List[Dict[str, Any]] = []
    total_samples = 0
    pause_counter = 0

    for item in sentence_entries:
        start_sample = int(item["start_sample"])
        end_sample = int(item["end_sample"])
        if start_sample < 0 or end_sample < start_sample:
            raise ValueError(f"Sample range không hợp lệ ở câu {item['id']}: {start_sample}..{end_sample}")
        if segments and start_sample < segments[-1]["end_sample"]:
            raise ValueError(f"Phát hiện overlap không mong muốn tại câu {item['id']}")

        speech_dur = round((end_sample - start_sample) / sample_rate, 6)
        start_sec = round(start_sample / sample_rate, 6)
        end_sec = round(end_sample / sample_rate, 6)

        req_emo = item.get("requested_emotion", item.get("emotion", "neutral"))
        app_emo = item.get("applied_emotion", "neutral")
        emo_method = item.get("emotion_method", "none")
        req_spd = float(item.get("requested_speed", item.get("speed", 1.0)))
        app_spd = float(item.get("applied_speed", req_spd))
        spd_method = item.get("speed_method", "none")

        segments.append(
            {
                "id": item["id"],
                "index": int(item["index"]),
                "type": "speech",
                "text": item["original_text"],
                "spoken_text": item["spoken_text"],
                "model_name": item.get("model_name") or model_name or engine,
                "model_version": item.get("model_version") or model_version,
                "language": item.get("language") or language,
                "emotion": req_emo,
                "requested_emotion": req_emo,
                "applied_emotion": app_emo,
                "emotion_method": emo_method,
                "voice_id": item.get("voice_id") or voice_id,
                "style": item.get("style", "narrator"),
                "speed": app_spd,
                "requested_speed": req_spd,
                "applied_speed": app_spd,
                "speed_method": spd_method,
                "pause_duration": round(int(item.get("pause_samples", 0)) / sample_rate, 6) if sample_rate > 0 else 0.0,
                "warnings": list(item.get("warnings") or []),
                "start_sample": start_sample,
                "end_sample": end_sample,
                "start": start_sec,
                "end": end_sec,
                "duration": speech_dur,
                "audio_file": item["audio_file"],
            }
        )
        total_samples = end_sample

        pause_samples = int(item.get("pause_samples", 0))
        if pause_samples > 0:
            pause_counter += 1
            p_start = end_sample
            p_end = end_sample + pause_samples
            segments.append(
                {
                    "id": f"pause_{pause_counter:03d}",
                    "type": "silence",
                    "start_sample": p_start,
                    "end_sample": p_end,
                    "start": round(p_start / sample_rate, 6),
                    "end": round(p_end / sample_rate, 6),
                    "duration": round(pause_samples / sample_rate, 6),
                }
            )
            total_samples = p_end

    return {
        "schema_version": "1.0",
        "project_id": project_id,
        "project_name": project_name,
        "language": language,
        "voice_id": voice_id,
        "engine": engine,
        "model_name": model_name or engine,
        "model_version": model_version,
        "audio_file": audio_file,
        "sample_rate": int(sample_rate),
        "channels": 1,
        "total_samples": total_samples,
        "duration": round(total_samples / sample_rate, 6) if sample_rate > 0 else 0.0,
        "time_unit": "seconds",
        "timestamp_precision": "sentence_sample_exact",
        "segments": segments,
    }


def build_simple_timeline(full_timeline: Dict[str, Any]) -> Dict[str, Any]:
    """Tạo phiên bản timeline_simple.json đầy đủ speed/emotion thực tế và gọn nhẹ cho AI."""
    speech_only = [
        {
            "id": seg["id"],
            "index": seg["index"],
            "text": seg["text"],
            "start": seg["start"],
            "end": seg["end"],
            "duration": seg["duration"],
            "pause_duration": seg.get("pause_duration", 0.0),
            "voice_id": seg.get("voice_id", full_timeline.get("voice_id")),
            "requested_emotion": seg.get("requested_emotion", "neutral"),
            "applied_emotion": seg.get("applied_emotion", "neutral"),
            "emotion_method": seg.get("emotion_method", "none"),
            "requested_speed": seg.get("requested_speed", 1.0),
            "applied_speed": seg.get("applied_speed", 1.0),
            "speed_method": seg.get("speed_method", "none"),
            "warnings": seg.get("warnings", []),
        }
        for seg in full_timeline.get("segments", [])
        if seg.get("type") == "speech"
    ]
    return {
        "schema_version": full_timeline.get("schema_version", "1.0"),
        "project_id": full_timeline.get("project_id"),
        "project_name": full_timeline.get("project_name"),
        "language": full_timeline.get("language", "vi"),
        "engine": full_timeline.get("engine"),
        "model_name": full_timeline.get("model_name"),
        "model_version": full_timeline.get("model_version"),
        "duration": full_timeline.get("duration", 0.0),
        "sentences": speech_only,
    }


def save_timeline_files(
    full_timeline: Dict[str, Any],
    timeline_path: Path,
    simple_timeline_path: Path,
) -> None:
    timeline_path = Path(timeline_path)
    simple_timeline_path = Path(simple_timeline_path)
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(
        json.dumps(full_timeline, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    simple_timeline_path.write_text(
        json.dumps(build_simple_timeline(full_timeline), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
