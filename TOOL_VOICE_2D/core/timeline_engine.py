"""Sample-Based Timeline Engine: tính timeline bằng số audio samples thực tế."""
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
    audio_file: str,
    sample_rate: int,
    sentence_entries: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Xây dựng timeline JSON hoàn toàn từ số samples thực tế của từng segment WAV.

    `sentence_entries` cần có:
      - `id`, `index`, `original_text`, `spoken_text`, `emotion`, `style`, `speed`,
        `audio_file` (đường dẫn tương đối), `start_sample`, `end_sample`, `pause_samples`.
    """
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

        segments.append(
            {
                "id": item["id"],
                "index": int(item["index"]),
                "type": "speech",
                "text": item["original_text"],
                "spoken_text": item["spoken_text"],
                "emotion": item.get("emotion", "neutral"),
                "style": item.get("style", "narrator"),
                "speed": float(item.get("speed", 1.0)),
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
    """Tạo phiên bản timeline_simple.json gọn nhẹ cho AI đạo diễn hình ảnh TOOL_VIDEO_2D."""
    speech_only = [
        {
            "id": seg["id"],
            "index": seg["index"],
            "text": seg["text"],
            "start": seg["start"],
            "end": seg["end"],
            "duration": seg["duration"],
            "emotion": seg.get("emotion", "neutral"),
        }
        for seg in full_timeline.get("segments", [])
        if seg.get("type") == "speech"
    ]
    return {
        "schema_version": full_timeline.get("schema_version", "1.0"),
        "project_id": full_timeline.get("project_id"),
        "project_name": full_timeline.get("project_name"),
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

