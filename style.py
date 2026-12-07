"""Hệ thống phong cách chung (đọc style.json) + helper vẽ pycairo dùng chung cho nền, props, nhân vật."""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass
from typing import Any

import cairo
from PIL import Image

import config

RgbColor = tuple[int, int, int]
RgbaColor = tuple[int, int, int, int]

_STYLE_CACHE: tuple[str, StyleContext] | None = None


@dataclass(frozen=True)
class StyleContext:
    """Thông số phong cách hợp nhất từ style.json."""

    outline_main: float
    outline_detail: float
    outline_color: RgbaColor
    corner_radius: float
    shadow_darken: float
    highlight_lighten: float
    wobble_enabled: bool
    wobble_amplitude: float
    wobble_segment_len: float
    paper_grain_enabled: bool
    paper_grain_strength: float
    default_palette: str
    palettes: dict[str, dict[str, RgbColor]]
    time_of_day: dict[str, dict[str, Any]]
    style_hash: str

    def get_palette(self, name: str | None = None) -> dict[str, RgbColor]:
        key = name or self.default_palette
        if key not in self.palettes:
            key = self.default_palette
        return self.palettes[key]

    def get_time_settings(self, time_name: str = "day") -> dict[str, Any]:
        return self.time_of_day.get(time_name, self.time_of_day["day"])


def load_style(force_reload: bool = False) -> StyleContext:
    """Đọc style.json (có cache theo hash nội dung file để đổi style.json là ăn ngay)."""
    global _STYLE_CACHE
    raw_text = config.STYLE_FILE.read_text(encoding="utf-8")
    digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()[:12]

    if not force_reload and _STYLE_CACHE is not None and _STYLE_CACHE[0] == digest:
        return _STYLE_CACHE[1]

    data: dict[str, Any] = json.loads(raw_text)
    shading = data.get("shading", {})
    wobble = data.get("wobble", {})
    grain = data.get("paper_grain", {})

    palettes: dict[str, dict[str, RgbColor]] = {}
    for pname, pdict in data.get("palettes", {}).items():
        palettes[pname] = {
            k: (int(v[0]), int(v[1]), int(v[2])) for k, v in pdict.items()
        }

    oc = data.get("outline_color", [20, 22, 28, 255])
    ctx = StyleContext(
        outline_main=float(data.get("outline_main", 4.0)),
        outline_detail=float(data.get("outline_detail", 2.2)),
        outline_color=(int(oc[0]), int(oc[1]), int(oc[2]), int(oc[3])),
        corner_radius=float(data.get("corner_radius", 10.0)),
        shadow_darken=float(shading.get("shadow_darken", 0.16)),
        highlight_lighten=float(shading.get("highlight_lighten", 0.14)),
        wobble_enabled=bool(wobble.get("enabled", False)),
        wobble_amplitude=float(wobble.get("amplitude", 1.2)),
        wobble_segment_len=float(wobble.get("segment_len", 16.0)),
        paper_grain_enabled=bool(grain.get("enabled", True)),
        paper_grain_strength=float(grain.get("strength", 0.015)),
        default_palette=str(data.get("default_palette", "modern_comic")),
        palettes=palettes,
        time_of_day=dict(data.get("time_of_day", {})),
        style_hash=digest,
    )
    _STYLE_CACHE = (digest, ctx)
    return ctx


def shade_color(rgb: RgbColor, factor: float) -> RgbColor:
    """Làm tối (factor < 0) hoặc làm sáng (factor > 0) cho đổ bóng phẳng 1 bước."""
    if factor >= 0:
        return (
            min(255, int(round(rgb[0] + (255 - rgb[0]) * factor))),
            min(255, int(round(rgb[1] + (255 - rgb[1]) * factor))),
            min(255, int(round(rgb[2] + (255 - rgb[2]) * factor))),
        )
    k = max(0.0, 1.0 + factor)
    return (
        max(0, int(round(rgb[0] * k))),
        max(0, int(round(rgb[1] * k))),
        max(0, int(round(rgb[2] * k))),
    )


def set_source_rgb(ctx: cairo.Context, rgb: RgbColor, alpha: float = 1.0) -> None:
    ctx.set_source_rgba(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, alpha)


def set_outline_source(ctx: cairo.Context, style: StyleContext) -> None:
    r, g, b, a = style.outline_color
    ctx.set_source_rgba(r / 255.0, g / 255.0, b / 255.0, a / 255.0)


def rounded_rect_path(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    radius: float,
) -> None:
    """Tạo path hình chữ nhật bo góc chuẩn."""
    r = max(0.0, min(radius, w * 0.5, h * 0.5))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def draw_filled_outlined_rect(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_rgb: RgbColor,
    style: StyleContext,
    radius: float | None = None,
    detail: bool = False,
    shadow_strip: str | None = "bottom",
) -> None:
    """Vẽ hình chữ nhật bo góc tô phẳng + 1 bước bóng đậm + viền chuẩn style.json."""
    rad = style.corner_radius if radius is None else radius
    rounded_rect_path(ctx, x, y, w, h, rad)
    set_source_rgb(ctx, fill_rgb)
    ctx.fill_preserve()

    if shadow_strip in ("bottom", "right"):
        ctx.save()
        ctx.clip()
        sh_rgb = shade_color(fill_rgb, -style.shadow_darken)
        set_source_rgb(ctx, sh_rgb)
        if shadow_strip == "bottom":
            ctx.rectangle(x, y + h * 0.78, w, h * 0.24)
        else:
            ctx.rectangle(x + w * 0.80, y, w * 0.22, h)
        ctx.fill()
        ctx.restore()
        rounded_rect_path(ctx, x, y, w, h, rad)

    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_detail if detail else style.outline_main)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()


def draw_line(
    ctx: cairo.Context,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    style: StyleContext,
    detail: bool = False,
    seed: int = 0,
) -> None:
    """Vẽ đoạn thẳng hỗ trợ độ run nét (line wobble) từ style.json."""
    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_detail if detail else style.outline_main)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    if not style.wobble_enabled or style.wobble_amplitude <= 0.0:
        ctx.move_to(x1, y1)
        ctx.line_to(x2, y2)
        ctx.stroke()
        return

    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(math.ceil(dist / max(4.0, style.wobble_segment_len))))
    nx = -(y2 - y1) / max(1e-5, dist)
    ny = (x2 - x1) / max(1e-5, dist)
    rng = random.Random(seed)
    ctx.move_to(x1, y1)
    for i in range(1, steps):
        u = i / steps
        jitter = rng.uniform(-style.wobble_amplitude, style.wobble_amplitude)
        ctx.line_to(
            x1 + (x2 - x1) * u + nx * jitter,
            y1 + (y2 - y1) * u + ny * jitter,
        )
    ctx.line_to(x2, y2)
    ctx.stroke()


def surface_to_pil(surface: cairo.ImageSurface) -> Image.Image:
    """Chuyển Cairo ARGB32 surface (premultiplied BGRA) sang PIL RGBA (1 lần copy thay vì 2)."""
    return Image.frombuffer(
        "RGBA",
        (surface.get_width(), surface.get_height()),
        surface.get_data(),
        "raw",
        "BGRA",
    ).copy()

