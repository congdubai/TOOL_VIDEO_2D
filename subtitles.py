"""Vẽ phụ đề tiếng Việt có dấu (viền chữ + nền mờ + tự ngắt dòng) và xuất .ass tùy chọn."""

from __future__ import annotations

from pathlib import Path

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
    return lines


def render_subtitle_overlay(text: str, frame_w: int, frame_h: int) -> Image.Image:
    """Tạo lớp ảnh RGBA chứa hộp phụ đề tiếng Việt (có cache theo nội dung + kích thước)."""
    cache_key = (text, frame_w, frame_h)
    if cache_key in _OVERLAY_CACHE:
        return _OVERLAY_CACHE[cache_key]

    overlay = Image.new("RGBA", (frame_w, frame_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    font_size = max(18, int(round(frame_h * config.SUBTITLE_FONT_SIZE_RATIO)))
    font = _load_subtitle_font(font_size)
    max_text_w = int(round(frame_w * config.SUBTITLE_MAX_WIDTH_RATIO))

    lines = _wrap_text(draw, text, font, max_text_w)
    if not lines:
        _OVERLAY_CACHE[cache_key] = overlay
        return overlay

    stroke_w = config.SUBTITLE_STROKE_WIDTH
    line_heights: list[int] = []
    line_widths: list[int] = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font, stroke_width=stroke_w)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(bbox[3] - bbox[1])

    line_gap = max(6, int(round(font_size * 0.28)))
    total_text_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)
    max_line_w = max(line_widths)

    pad_x = max(18, int(round(font_size * 0.65)))
    pad_y = max(10, int(round(font_size * 0.35)))
    box_w = max_line_w + pad_x * 2
    box_h = total_text_h + pad_y * 2

    bottom_margin = int(round(frame_h * config.SUBTITLE_BOTTOM_MARGIN_RATIO))
    box_x0 = (frame_w - box_w) // 2
    box_y1 = frame_h - bottom_margin
    box_y0 = box_y1 - box_h

    draw.rounded_rectangle(
        [box_x0, box_y0, box_x0 + box_w, box_y1],
        radius=max(10, int(round(font_size * 0.35))),
        fill=config.SUBTITLE_BG_COLOR,
    )

    curr_y = box_y0 + pad_y
    for idx, line in enumerate(lines):
        lw = line_widths[idx]
        lh = line_heights[idx]
        tx = (frame_w - lw) // 2
        draw.text(
            (tx, curr_y),
            line,
            font=font,
            fill=config.SUBTITLE_TEXT_COLOR,
            stroke_width=stroke_w,
            stroke_fill=config.SUBTITLE_STROKE_COLOR,
        )
        curr_y += lh + line_gap

    _OVERLAY_CACHE[cache_key] = overlay
    return overlay


def apply_subtitle(frame_img: Image.Image, subtitle: str | None) -> Image.Image:
    """Dán phụ đề lên khung hình nếu cảnh có trường subtitle."""
    if not subtitle or not subtitle.strip():
        return frame_img

    overlay = render_subtitle_overlay(subtitle.strip(), frame_img.width, frame_img.height)
    composed = Image.alpha_composite(frame_img.convert("RGBA"), overlay)
    return composed.convert("RGB")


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

