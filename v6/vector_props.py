"""Vector Interactive Props dựng bằng pycairo đồng nhất nét mực & màu sắc với nhân vật V5/V6."""

from __future__ import annotations

from typing import Any

import cairo
from PIL import Image

import style as style_lib

VECTOR_PROP_DEFAULTS: dict[str, dict[str, Any]] = {
    "vector_bed": {
        "width": 460,
        "height": 260,
        "pivot": [0.5, 1.0],
        "seat_anchor": [0.46, 0.56],
        "surface_anchor": [0.52, 0.52],
        "ground_contact": [0.5, 0.96],
    },
    "vector_chair": {
        "width": 170,
        "height": 220,
        "pivot": [0.5, 1.0],
        "seat_anchor": [0.54, 0.56],
        "ground_contact": [0.5, 0.96],
    },
    "vector_table": {
        "width": 250,
        "height": 200,
        "pivot": [0.5, 1.0],
        "surface_anchor": [0.5, 0.30],
        "ground_contact": [0.5, 0.96],
    },
}


def get_vector_prop_metadata(prop_kind: str) -> dict[str, Any]:
    return dict(VECTOR_PROP_DEFAULTS.get(prop_kind, VECTOR_PROP_DEFAULTS["vector_chair"]))


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -1.5708, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, 1.5708)
    ctx.arc(x + r, y + h - r, r, 1.5708, 3.1416)
    ctx.arc(x + r, y + r, r, 3.1416, 4.7124)
    ctx.close_path()


def _fill_and_outline(ctx: cairo.Context, fill_rgb: tuple[float, float, float], outline_w: float = 4.0) -> None:
    ctx.set_source_rgb(*fill_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.10, 0.11, 0.14)
    ctx.set_line_width(outline_w)
    ctx.stroke()


def render_vector_prop(
    prop_kind: str,
    width_px: int,
    height_px: int,
    *,
    part: str = "full",
    flip_x: bool = False,
) -> Image.Image:
    """Render prop vector RGBA sắc nét; hỗ trợ part='full'|'rear'|'front' để che khuất tự nhiên."""
    w = max(32, int(width_px))
    h = max(32, int(height_px))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    base = VECTOR_PROP_DEFAULTS.get(prop_kind, VECTOR_PROP_DEFAULTS["vector_chair"])
    bw, bh = float(base["width"]), float(base["height"])
    ctx.save()
    if flip_x:
        ctx.translate(w, 0)
        ctx.scale(-w / bw, h / bh)
    else:
        ctx.scale(w / bw, h / bh)

    wood_dark = (0.48, 0.30, 0.18)
    wood_mid = (0.66, 0.44, 0.27)
    wood_light = (0.78, 0.56, 0.36)
    sheet_white = (0.96, 0.96, 0.98)
    blanket = (0.89, 0.55, 0.42)
    blanket_dark = (0.76, 0.42, 0.31)
    cushion = (0.88, 0.62, 0.32)

    if prop_kind == "vector_bed":
        if part in ("full", "rear"):
            # Bóng tiếp xúc sàn
            ctx.save()
            ctx.translate(230, 246)
            ctx.scale(210, 12)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(0.06, 0.07, 0.10, 0.28)
            ctx.fill()

            # Chân giường + đầu giường gỗ
            _rounded_rect(ctx, 26, 200, 22, 46, 5)
            _fill_and_outline(ctx, wood_dark, 4.0)
            _rounded_rect(ctx, 412, 200, 22, 46, 5)
            _fill_and_outline(ctx, wood_dark, 4.0)
            _rounded_rect(ctx, 20, 46, 28, 168, 8)
            _fill_and_outline(ctx, wood_mid, 4.2)
            _rounded_rect(ctx, 412, 122, 24, 92, 7)
            _fill_and_outline(ctx, wood_mid, 4.2)

            # Khung giường + nệm + gối
            _rounded_rect(ctx, 44, 134, 372, 42, 14)
            _fill_and_outline(ctx, sheet_white, 4.0)
            _rounded_rect(ctx, 56, 108, 86, 30, 12)
            _fill_and_outline(ctx, (0.99, 0.98, 0.95), 3.8)
            _rounded_rect(ctx, 36, 168, 388, 40, 8)
            _fill_and_outline(ctx, wood_light, 4.2)

        if part in ("full", "front"):
            # Lớp chăn/mép nệm phía trước kèm highlight semi-flat tinh tế
            _rounded_rect(ctx, 185, 136, 234, 52, 14)
            _fill_and_outline(ctx, blanket, 3.8)
            _rounded_rect(ctx, 194, 141, 214, 10, 5)
            ctx.set_source_rgba(1.0, 0.88, 0.80, 0.45)
            ctx.fill()
            _rounded_rect(ctx, 185, 136, 26, 52, 8)
            _fill_and_outline(ctx, blanket_dark, 3.4)

    elif prop_kind == "vector_chair":
        # Bóng tiếp xúc sàn
        ctx.save()
        ctx.translate(85, 210)
        ctx.scale(62, 10)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.30)
        ctx.fill()

        # 4 chân ghế + tựa lưng gỗ
        _rounded_rect(ctx, 36, 130, 14, 80, 4)
        _fill_and_outline(ctx, wood_dark, 3.8)
        _rounded_rect(ctx, 120, 130, 14, 80, 4)
        _fill_and_outline(ctx, wood_dark, 3.8)
        _rounded_rect(ctx, 28, 28, 16, 108, 6)
        _fill_and_outline(ctx, wood_mid, 4.0)
        _rounded_rect(ctx, 26, 26, 28, 42, 8)
        _fill_and_outline(ctx, wood_light, 4.0)

        # Mặt ghế + đệm ngồi
        _rounded_rect(ctx, 32, 118, 108, 18, 7)
        _fill_and_outline(ctx, wood_mid, 4.0)
        _rounded_rect(ctx, 40, 108, 94, 14, 7)
        _fill_and_outline(ctx, cushion, 3.8)

    elif prop_kind == "vector_table":
        if part in ("full", "rear"):
            # Bóng tiếp xúc sàn + chân bàn trụ giữa
            ctx.save()
            ctx.translate(125, 190)
            ctx.scale(78, 10)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(0.06, 0.07, 0.10, 0.30)
            ctx.fill()

            _rounded_rect(ctx, 114, 74, 22, 112, 5)
            _fill_and_outline(ctx, wood_dark, 4.0)
            _rounded_rect(ctx, 64, 178, 122, 14, 6)
            _fill_and_outline(ctx, wood_dark, 4.0)

        if part in ("full", "front"):
            # Mặt bàn gỗ semi-flat có bevel highlight + cốc cà phê & đĩa lót (z>=110 che chân)
            _rounded_rect(ctx, 14, 58, 222, 22, 8)
            _fill_and_outline(ctx, wood_light, 3.8)
            _rounded_rect(ctx, 20, 61, 210, 6, 3)
            ctx.set_source_rgba(1.0, 0.96, 0.88, 0.45)
            ctx.fill()
            _rounded_rect(ctx, 22, 74, 206, 10, 4)
            _fill_and_outline(ctx, wood_mid, 3.4)

            # Đĩa lót & cốc cà phê trên mặt bàn
            _rounded_rect(ctx, 142, 52, 38, 6, 3)
            _fill_and_outline(ctx, (0.90, 0.92, 0.95), 2.8)
            _rounded_rect(ctx, 148, 30, 26, 24, 5)
            _fill_and_outline(ctx, (0.98, 0.98, 0.99), 3.2)
            ctx.arc(176, 42, 6, -1.57, 1.57)
            ctx.set_source_rgb(0.10, 0.11, 0.14)
            ctx.set_line_width(3.0)
            ctx.stroke()

    ctx.restore()
    return style_lib.surface_to_pil(surf)

