"""Kiểm tra tính hợp lệ của timeline JSON theo schema và bất biến vật lý."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from voice_config import SCHEMAS_DIR


def validate_timeline_data(data: Dict[str, Any]) -> List[str]:
    """Kiểm tra cấu trúc và tính nhất quán sample-based của timeline.json. Trả về danh sách lỗi."""
    errors: List[str] = []
    required_top = [
        "schema_version",
        "project_id",
        "project_name",
        "language",
        "voice_id",
        "engine",
        "audio_file",
        "sample_rate",
        "channels",
        "total_samples",
        "duration",
        "time_unit",
        "segments",
    ]
    for k in required_top:
        if k not in data:
            errors.append(f"Thiếu trường bắt buộc: {k}")

    if errors:
        return errors

    sr = data["sample_rate"]
    if not isinstance(sr, int) or sr <= 0:
        errors.append("sample_rate phải là số nguyên dương.")
        return errors

    prev_end = 0
    for idx, seg in enumerate(data.get("segments", [])):
        for sk in ("id", "type", "start_sample", "end_sample", "start", "end", "duration"):
            if sk not in seg:
                errors.append(f"Segment #{idx} thiếu trường '{sk}'.")
        if "start_sample" in seg and "end_sample" in seg:
            s0 = seg["start_sample"]
            s1 = seg["end_sample"]
            if s0 < 0 or s1 < s0:
                errors.append(f"Segment {seg.get('id')}: start_sample/end_sample không hợp lệ ({s0}..{s1}).")
            if s0 < prev_end:
                errors.append(f"Segment {seg.get('id')}: bị overlap với segment trước ({s0} < {prev_end}).")
            prev_end = s1
        if seg.get("type") == "speech" and not (seg.get("text") or "").strip():
            errors.append(f"Segment {seg.get('id')}: speech nhưng text rỗng.")

    if data.get("segments") and data["total_samples"] != prev_end:
        errors.append(f"total_samples ({data['total_samples']}) không khớp end_sample cuối ({prev_end}).")

    expected_dur = round(data["total_samples"] / sr, 6)
    if abs(float(data["duration"]) - expected_dur) > 1e-4:
        errors.append(f"duration ({data['duration']}) không khớp total_samples/sample_rate ({expected_dur}).")

    return errors


def validate_timeline_file(path: Path) -> List[str]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_timeline_data(data)


def load_timeline_schema() -> Dict[str, Any]:
    return json.loads((SCHEMAS_DIR / "timeline_schema.json").read_text(encoding="utf-8"))

