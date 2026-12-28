"""Vẽ phụ đề tiếng Việt có dấu (viền chữ + nền mờ + tự ngắt dòng) và xuất .ass tùy chọn."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

import config
from timeline import TimelineConfig

_OVERLAY_CACHE: dict[tuple[str, int, int], Image.Image] = {}


def _load_subtitle_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Nạp font hỗ trợ tiếng Việt từ assets/fonts/ hoặc font hệ thống Windows."""
    if config.FONTS_DIR.exists():
        for ext in ("*.ttf", "*.otf"):
            fonts = sorted(config.FONTS_DIR.glob(ext))
            if fonts:
                return ImageFont.truetype(str(fonts[0]), size=font_size)

    for fallback in (
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ):
        if fallback.exists():
            return ImageFont.truetype(str(fallback), size=font_size)

    return ImageFont.load_default()


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    """Tự ngắt dòng theo độ rộng khung hình, giữ nguyên từ tiếng Việt có dấu."""
    words = text.strip().split()
    if not words:
        return []

    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font, stroke_width=config.SUBTITLE_STROKE_WIDTH)
        if (bbox[2] - bbox[0]) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    # Tránh rớt 1 chữ đơn lẻ ở dòng cuối bằng cách kéo 1 từ từ dòng trước xuống nếu vừa khung
    if len(lines) >= 2 and len(lines[-1].split()) == 1:
        prev_words = lines[-2].split()
        if len(prev_words) >= 3:
            moved = f"{prev_words[-1]} {lines[-1]}"
            bbox_m = draw.textbbox((0, 0), moved, font=font, stroke_width=config.SUBTITLE_STROKE_WIDTH)
            if (bbox_m[2] - bbox_m[0]) <= max_width:
                lines[-2] = " ".join(prev_words[:-1])
                lines[-1] = moved
    return lines


def render_subtitle_overlay(
    text: str,
    frame_w: int,
    frame_h: int,
    settings: dict[str, Any] | None = None,
) -> Image.Image:
    """Tạo lớp ảnh RGBA chứa hộp phụ đề (tối đa 2 dòng mặc định, cỡ chữ 42-48px ở 1080p)."""
    cfg = settings or {}
    raw_fs = int(cfg.get("font_size") or max(20, int(round(frame_h * (44.0 / 1080.0)))))
    font_size = max(14, int(round(raw_fs * (frame_h / 1080.0))) if frame_h != 1080 and cfg.get("font_size") else raw_fs)
    max_lines = max(1, int(cfg.get("max_lines", 2)))
    stroke_w = max(0, int(cfg.get("outline_width", config.SUBTITLE_STROKE_WIDTH)))
    text_color = cfg.get("font_color") or cfg.get("color") or config.SUBTITLE_TEXT_COLOR
    stroke_color = cfg.get("outline_color", config.SUBTITLE_STROKE_COLOR)
    bg_opacity = cfg.get("bg_opacity")
    bg_color = cfg.get("bg_color", config.SUBTITLE_BG_COLOR)
    if bg_opacity is not None:
        op_i = max(0, min(255, int(round(float(bg_opacity) * 255))))
        bg_color = (18, 18, 24, op_i)
    position = str(cfg.get("position", "bottom")).lower()
    align = str(cfg.get("align", "center")).lower()
    bottom_margin = cfg.get("bottom_margin")
    max_width_ratio = float(cfg.get("max_width_ratio", cfg.get("max_width", config.SUBTITLE_MAX_WIDTH_RATIO)))
    if max_width_ratio > 1.5:
        max_width_ratio = max_width_ratio / max(1, frame_w)
    shadow_on = bool(cfg.get("shadow", True))

    cache_key = (
        text, frame_w, frame_h, font_size, max_lines, position, align,
        str(text_color), str(stroke_color), stroke_w, str(bg_color),
        round(max_width_ratio, 3), str(bottom_margin), shadow_on,
    )
    if cache_key in _OVERLAY_CACHE:
        return _OVERLAY_CACHE[cache_key]

    overlay = Image.new("RGBA", (frame_w, frame_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    max_text_w = int(round(frame_w * max(0.3, min(0.95, max_width_ratio))))
    curr_fs = font_size
    font = _load_subtitle_font(curr_fs)
    lines = _wrap_text(draw, text, font, max_text_w)
    # Giảm nhẹ cỡ chữ nếu vượt quá max_lines (tối đa 2 dòng) để không bị cắt mất nội dung
    while len(lines) > max_lines and curr_fs > 24:
        curr_fs -= 3
        font = _load_subtitle_font(curr_fs)
        lines = _wrap_text(draw, text, font, max_text_w)
    if not lines:
        _OVERLAY_CACHE[cache_key] = overlay
        return overlay

    line_heights: list[int] = []
    line_widths: list[int] = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font, stroke_width=stroke_w)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(bbox[3] - bbox[1])

    line_gap = max(6, int(round(curr_fs * 0.28)))
    total_text_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)
    max_line_w = max(line_widths)

    pad_x = max(18, int(round(curr_fs * 0.65)))
    pad_y = max(10, int(round(curr_fs * 0.35)))
    box_w = min(frame_w - 40, max_line_w + pad_x * 2)
    box_h = total_text_h + pad_y * 2

    margin_v = int(round(float(bottom_margin) * (frame_h / 1080.0))) if bottom_margin is not None else int(round(frame_h * config.SUBTITLE_BOTTOM_MARGIN_RATIO))
    box_x0 = (frame_w - box_w) // 2
    if position == "top":
        box_y0 = margin_v
        box_y1 = box_y0 + box_h
    else:
        box_y1 = frame_h - margin_v
        box_y0 = box_y1 - box_h

    if not (isinstance(bg_color, (list, tuple)) and len(bg_color) >= 4 and int(bg_color[3]) <= 0):
        draw.rounded_rectangle(
            [box_x0, box_y0, box_x0 + box_w, box_y1],
            radius=max(10, int(round(curr_fs * 0.35))),
            fill=bg_color,
        )

    curr_y = box_y0 + pad_y
    for idx, line in enumerate(lines):
        lw = line_widths[idx]
        lh = line_heights[idx]
        if align == "left":
            tx = box_x0 + pad_x
        elif align == "right":
            tx = box_x0 + box_w - pad_x - lw
        else:
            tx = (frame_w - lw) // 2
        if shadow_on:
            draw.text((tx + 2, curr_y + 2), line, font=font, fill=(0, 0, 0, 140))
        draw.text(
            (tx, curr_y),
            line,
            font=font,
            fill=text_color,
            stroke_width=stroke_w,
            stroke_fill=stroke_color,
        )
        curr_y += lh + line_gap

    _OVERLAY_CACHE[cache_key] = overlay
    return overlay


def apply_subtitle(
    frame_img: Image.Image,
    subtitle: str | None,
    settings: dict[str, Any] | None = None,
) -> Image.Image:
    """Dán phụ đề lên khung hình nếu có nội dung và không bị tắt."""
    if not subtitle or not subtitle.strip():
        return frame_img
    cfg = settings or {}
    if cfg.get("enabled") is False or cfg.get("burn_in") is False:
        return frame_img

    overlay = render_subtitle_overlay(subtitle.strip(), frame_img.width, frame_img.height, settings=cfg)
    composed = Image.alpha_composite(frame_img.convert("RGBA"), overlay)
    return composed.convert("RGB")


def _parse_ts_sec(ts: str) -> float:
    cleaned = ts.strip().replace(",", ".")
    parts = cleaned.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(cleaned)


def parse_srt_text(raw: str) -> list[dict[str, Any]]:
    """Parse nội dung chuỗi .srt hoặc .vtt sang danh sách {start, end, text}."""
    cues: list[dict[str, Any]] = []
    blocks = re.split(r"\r?\n\s*\r?\n", raw.lstrip("\ufeff").strip())
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if not lines or lines[0].upper().startswith("WEBVTT"):
            continue
        ts_idx = 0
        if "-->" not in lines[0] and len(lines) > 1 and "-->" in lines[1]:
            ts_idx = 1
        if "-->" not in lines[ts_idx]:
            continue
        t_left, t_right = lines[ts_idx].split("-->", 1)
        start = _parse_ts_sec(t_left.strip().split()[0])
        end = _parse_ts_sec(t_right.strip().split()[0])
        text = " ".join(lines[ts_idx + 1 :]).strip()
        if text and end > start:
            cues.append({"start": start, "end": end, "text": text})
    return cues


def parse_srt_or_vtt(path: Path) -> list[dict[str, Any]]:
    """Đọc phụ đề từ file .srt hoặc .vtt sang danh sách {start, end, text}."""
    return parse_srt_text(Path(path).read_text(encoding="utf-8-sig"))


def load_subtitle_cues(doc: dict[str, Any], base_dir: Path | None = None) -> list[dict[str, Any]]:
    """Nạp danh sách cue phụ đề theo thứ tự ưu tiên: inline subtitles -> subtitle_file -> audio_timeline."""
    root = base_dir or config.BASE_DIR
    if isinstance(doc.get("subtitles"), list) and doc["subtitles"]:
        out_cues: list[dict[str, Any]] = []
        for c in doc["subtitles"]:
            if isinstance(c, dict) and c.get("text"):
                item: dict[str, Any] = {"start": float(c["start"]), "end": float(c["end"]), "text": str(c["text"]).strip()}
                if isinstance(c.get("words"), list) and c["words"]:
                    item["words"] = [
                        {"text": str(w.get("text", w.get("word", ""))).strip(), "start": float(w["start"]), "end": float(w["end"])}
                        for w in c["words"]
                        if isinstance(w, dict) and str(w.get("text", w.get("word", ""))).strip()
                    ]
                out_cues.append(item)
        return out_cues

    sub_file = doc.get("subtitle_file")
    if sub_file:
        p = Path(str(sub_file))
        resolved = p if p.is_absolute() else (root / p)
        if not resolved.exists() and not p.is_absolute():
            resolved = config.BASE_DIR / p
        if resolved.exists():
            return parse_srt_or_vtt(resolved)

    tl_file = doc.get("audio_timeline")
    if tl_file:
        p = Path(str(tl_file))
        resolved = p if p.is_absolute() else (root / p)
        if not resolved.exists() and not p.is_absolute():
            resolved = config.BASE_DIR / p
        if resolved.exists():
            data = json.loads(resolved.read_text(encoding="utf-8"))
            items = data.get("segments") or data.get("sentences") or []
            cues = []
            for it in items:
                if it.get("type", "speech") != "speech":
                    continue
                txt = str(it.get("text") or "").strip()
                if txt:
                    cues.append({"start": float(it["start"]), "end": float(it["end"]), "text": txt})
            return cues
    tl_inline = doc.get("timeline_data") or doc.get("_timeline_data")
    if isinstance(tl_inline, dict):
        items = tl_inline.get("segments") or tl_inline.get("sentences") or []
        cues = []
        for it in items:
            if isinstance(it, dict) and it.get("type", "speech") == "speech" and str(it.get("text") or "").strip():
                item: dict[str, Any] = {"start": float(it["start"]), "end": float(it["end"]), "text": str(it["text"]).strip()}
                if isinstance(it.get("words"), list) and it["words"]:
                    item["words"] = [
                        {"text": str(w.get("text", w.get("word", ""))).strip(), "start": float(w["start"]), "end": float(w["end"])}
                        for w in it["words"]
                        if isinstance(w, dict) and str(w.get("text", w.get("word", ""))).strip()
                    ]
                cues.append(item)
        if cues:
            return cues
    return []


def get_subtitle_cue_at_time(cues: list[dict[str, Any]], global_t: float) -> dict[str, Any] | None:
    """Lấy toàn bộ cue (kèm words[] nếu có) khớp timestamp global_t."""
    for c in cues:
        if float(c["start"]) <= global_t <= float(c["end"]):
            return c
    return None


def get_subtitle_at_time(cues: list[dict[str, Any]], global_t: float) -> str | None:
    """Lấy câu phụ đề khớp chính xác timestamp global_t."""
    for c in cues:
        if float(c["start"]) <= global_t <= float(c["end"]):
            return str(c["text"])
    return None


def export_srt_from_cues(cues: list[dict[str, Any]], output_path: Path) -> Path:
    """Xuất file .srt UTF-8 chuẩn từ danh sách cues hoặc scenes."""
    def _fmt(sec: float) -> str:
        ms_tot = max(0, int(round(sec * 1000)))
        h, rem = divmod(ms_tot, 3_600_000)
        m, rem = divmod(rem, 60_000)
        s, ms = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    blocks: list[str] = []
    for idx, c in enumerate(cues, start=1):
        txt = str(c.get("text") or "").strip()
        if txt:
            blocks.append(f"{idx}\n{_fmt(float(c['start']))} --> {_fmt(float(c['end']))}\n{txt}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")
    return output_path


def _format_ass_time(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100)))
    h = cs_total // 360000
    m = (cs_total % 360000) // 6000
    s = (cs_total % 6000) // 100
    cs = cs_total % 100
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def export_ass(timeline: TimelineConfig, output_path: Path) -> Path:
    """Xuất file phụ đề .ass (tùy chọn) tương thích tiếng Việt UTF-8."""
    header = "\n".join(
        [
            "[Script Info]",
            f"Title: {timeline.title}",
            "ScriptType: v4.00+",
            f"PlayResX: {timeline.width}",
            f"PlayResY: {timeline.height}",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            "Style: Default,Segoe UI,42,&H00FFFFFF,&H000000FF,&H00120C0A,&H961A100C,1,0,0,0,100,100,0,0,3,3,0,2,40,40,55,1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    )
    events: list[str] = []
    for scene in timeline.scenes:
        if scene.subtitle and scene.subtitle.strip():
            text = scene.subtitle.strip().replace("\n", "\\N")
            events.append(
                f"Dialogue: 0,{_format_ass_time(scene.start)},{_format_ass_time(scene.end)},Default,,0,0,0,,{text}"
            )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n" + "\n".join(events) + "\n", encoding="utf-8-sig")
    return output_path

