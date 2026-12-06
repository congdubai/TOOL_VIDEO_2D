"""Xuất phụ đề SRT, VTT và TXT từ timeline audio thực tế (dùng original_text)."""
from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any, Dict, List


def _format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _format_vtt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def _wrap_line(text: str, max_line_length: int) -> str:
    if max_line_length <= 0 or len(text) <= max_line_length:
        return text
    return "\n".join(textwrap.wrap(text, width=max_line_length, break_long_words=False))


def export_srt(timeline: Dict[str, Any], out_path: Path, max_line_length: int = 48) -> Path:
    """Xuất file phụ đề SRT UTF-8 từ các segment speech trong timeline."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    blocks: List[str] = []
    cue_idx = 0
    for seg in timeline.get("segments", []):
        if seg.get("type") != "speech":
            continue
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        cue_idx += 1
        start_ts = _format_srt_ts(float(seg["start"]))
        end_ts = _format_srt_ts(float(seg["end"]))
        wrapped = _wrap_line(text, max_line_length)
        blocks.append(f"{cue_idx}\n{start_ts} --> {end_ts}\n{wrapped}")

    out_path.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")
    return out_path


def export_vtt(timeline: Dict[str, Any], out_path: Path, max_line_length: int = 48) -> Path:
    """Xuất file phụ đề WebVTT UTF-8."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["WEBVTT", ""]
    for seg in timeline.get("segments", []):
        if seg.get("type") != "speech":
            continue
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        start_ts = _format_vtt_ts(float(seg["start"]))
        end_ts = _format_vtt_ts(float(seg["end"]))
        wrapped = _wrap_line(text, max_line_length)
        lines.append(f"{start_ts} --> {end_ts}\n{wrapped}\n")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def export_plain_txt(timeline: Dict[str, Any], out_path: Path) -> Path:
    """Xuất văn bản thuần (original_text, không chứa thẻ cảm xúc)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        (seg.get("text") or "").strip()
        for seg in timeline.get("segments", [])
        if seg.get("type") == "speech" and (seg.get("text") or "").strip()
    ]
    out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return out_path

