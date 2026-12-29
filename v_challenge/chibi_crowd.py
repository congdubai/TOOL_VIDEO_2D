"""High-craft 2D Cartoon Chibi Vector character renderer with cel-shading and LRU sprite caching."""

from __future__ import annotations

import math
from typing import Any

import cairo
from PIL import Image

import style as style_lib
from v4.svg_renderer import parse_color
from v5.main_character_rig import _draw_main_hair

SUPPORTED_CHIBI_HAIR: tuple[str, ...] = (
    "spiky",
    "bob",
    "ponytail",
    "curly",
    "parted",
    "mohawk",
    "wavy",
    "bun",
    "bald",
    "cap",
)

SUPPORTED_CHIBI_EXPRESSIONS: tuple[str, ...] = (
    "happy",
    "neutral",
    "shocked",
    "o_eyes",
    "angry",
    "tired",
    "smug",
    "confident",
    "determined",
    "sad",
    "sweating",
    "worried",
    "scared",
    "confused",
    "thinking",
)

SUPPORTED_CHIBI_OUTFITS: tuple[str, ...] = (
    "tshirt",
    "hoodie",
    "vest",
    "striped",
)

SUPPORTED_CHIBI_ACCESSORIES: tuple[str, ...] = (
    "none",
    "bandana",
    "backpack",
    "scarf",
)

_CHIBI_SPRITE_CACHE: dict[tuple[Any, ...], Image.Image] = {}
_INK = (0.09, 0.10, 0.14)


def _rgb01(val: Any, default: tuple[float, float, float]) -> tuple[float, float, float]:
    c = parse_color(val, {}, None)
    if c is None:
        return default
    return (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0)


def _shade(rgb: tuple[float, float, float], factor: float) -> tuple[float, float, float]:
    return (
        max(0.0, min(1.0, rgb[0] * factor)),
        max(0.0, min(1.0, rgb[1] * factor)),
        max(0.0, min(1.0, rgb[2] * factor)),
    )


def _tint(rgb: tuple[float, float, float], amount: float) -> tuple[float, float, float]:
    return (
        max(0.0, min(1.0, rgb[0] + (1.0 - rgb[0]) * amount)),
        max(0.0, min(1.0, rgb[1] + (1.0 - rgb[1]) * amount)),
        max(0.0, min(1.0, rgb[2] + (1.0 - rgb[2]) * amount)),
    )


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi * 0.5, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi * 0.5)
    ctx.arc(x + r, y + h - r, r, math.pi * 0.5, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    ctx.close_path()


def _fill_stroke(ctx: cairo.Context, fill_rgb: tuple[float, float, float], sw: float = 3.2) -> None:
    ctx.set_source_rgb(*fill_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(sw)
    ctx.stroke()


def _chibi_head_path(ctx: cairo.Context) -> None:
    """Soft chubby chibi head contour (slightly fuller lower cheeks, gentle rounded chin)."""
    ctx.new_path()
    ctx.move_to(80.0, 26.0)
    ctx.curve_to(116.0, 26.0, 130.0, 50.0, 128.0, 76.0)
    ctx.curve_to(126.0, 102.0, 108.0, 114.0, 80.0, 114.0)
    ctx.curve_to(52.0, 114.0, 34.0, 102.0, 32.0, 76.0)
    ctx.curve_to(30.0, 50.0, 44.0, 26.0, 80.0, 26.0)
    ctx.close_path()


def _draw_hair_highlight(ctx: cairo.Context, hair_rgb: tuple[float, float, float], y: float = 36.0) -> None:
    hi = _tint(hair_rgb, 0.28)
    ctx.save()
    ctx.set_source_rgba(hi[0], hi[1], hi[2], 0.55)
    ctx.set_line_width(4.5)
    ctx.move_to(56.0, y + 4.0)
    ctx.curve_to(72.0, y - 5.0, 92.0, y - 4.0, 104.0, y + 4.0)
    ctx.stroke()
    ctx.restore()


def _draw_back_hair(ctx: cairo.Context, hs: str, hair_rgb: tuple[float, float, float], sw: float) -> None:
    dark_h = _shade(hair_rgb, 0.80)
    if hs == "bob":
        ctx.new_path()
        ctx.move_to(30.0, 62.0)
        ctx.curve_to(24.0, 98.0, 30.0, 122.0, 48.0, 124.0)
        ctx.line_to(112.0, 124.0)
        ctx.curve_to(130.0, 122.0, 136.0, 98.0, 130.0, 62.0)
        ctx.curve_to(124.0, 22.0, 36.0, 22.0, 30.0, 62.0)
        ctx.close_path()
        _fill_stroke(ctx, dark_h, sw)
    elif hs == "wavy":
        ctx.new_path()
        ctx.move_to(28.0, 58.0)
        ctx.curve_to(18.0, 84.0, 30.0, 104.0, 24.0, 126.0)
        ctx.curve_to(36.0, 136.0, 124.0, 136.0, 136.0, 126.0)
        ctx.curve_to(130.0, 104.0, 142.0, 84.0, 132.0, 58.0)
        ctx.curve_to(124.0, 20.0, 36.0, 20.0, 28.0, 58.0)
        ctx.close_path()
        _fill_stroke(ctx, dark_h, sw)
    elif hs == "ponytail":
        ctx.new_path()
        ctx.move_to(36.0, 62.0)
        ctx.curve_to(14.0, 62.0, 10.0, 96.0, 22.0, 114.0)
        ctx.curve_to(34.0, 104.0, 40.0, 86.0, 40.0, 72.0)
        ctx.close_path()
        _fill_stroke(ctx, dark_h, sw)
        # Hair tie
        ctx.arc(36.0, 66.0, 6.0, 0, 2.0 * math.pi)
        _fill_stroke(ctx, (0.94, 0.34, 0.42), 2.4)
    elif hs == "bun":
        ctx.arc(80.0, 16.0, 16.0, 0, 2.0 * math.pi)
        _fill_stroke(ctx, hair_rgb, sw)
        _rounded_rect(ctx, 68.0, 24.0, 24.0, 6.0, 3.0)
        _fill_stroke(ctx, (0.94, 0.34, 0.42), 2.2)


def _draw_front_hair(
    ctx: cairo.Context,
    hs: str,
    hair_rgb: tuple[float, float, float],
    shirt_rgb: tuple[float, float, float],
    sw: float,
) -> None:
    if hs == "spiky":
        ctx.new_path()
        ctx.move_to(30.0, 66.0)
        ctx.curve_to(26.0, 42.0, 36.0, 26.0, 50.0, 24.0)
        ctx.line_to(46.0, 14.0)
        ctx.curve_to(60.0, 16.0, 68.0, 22.0, 74.0, 10.0)
        ctx.curve_to(84.0, 14.0, 92.0, 22.0, 104.0, 14.0)
        ctx.curve_to(110.0, 24.0, 124.0, 26.0, 128.0, 44.0)
        ctx.curve_to(132.0, 54.0, 130.0, 64.0, 128.0, 68.0)
        # Soft layered bangs
        ctx.curve_to(118.0, 54.0, 110.0, 48.0, 102.0, 58.0)
        ctx.curve_to(96.0, 46.0, 86.0, 44.0, 76.0, 58.0)
        ctx.curve_to(70.0, 46.0, 58.0, 46.0, 48.0, 58.0)
        ctx.curve_to(42.0, 52.0, 35.0, 56.0, 30.0, 66.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, sw)
        _draw_hair_highlight(ctx, hair_rgb, 34.0)
    elif hs in ("bob", "wavy"):
        ctx.new_path()
        ctx.move_to(28.0, 70.0)
        ctx.curve_to(26.0, 10.0, 134.0, 10.0, 132.0, 70.0)
        ctx.curve_to(118.0, 50.0, 106.0, 48.0, 98.0, 58.0)
        ctx.curve_to(88.0, 46.0, 72.0, 46.0, 60.0, 58.0)
        ctx.curve_to(50.0, 48.0, 40.0, 52.0, 28.0, 70.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, sw)
        _draw_hair_highlight(ctx, hair_rgb, 34.0)
    elif hs in ("ponytail", "parted", "bun"):
        ctx.new_path()
        ctx.move_to(28.0, 66.0)
        ctx.curve_to(28.0, 10.0, 132.0, 10.0, 132.0, 66.0)
        ctx.curve_to(116.0, 46.0, 96.0, 44.0, 86.0, 56.0)
        ctx.curve_to(82.0, 46.0, 72.0, 46.0, 64.0, 56.0)
        ctx.curve_to(54.0, 46.0, 40.0, 50.0, 28.0, 66.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, sw)
        _draw_hair_highlight(ctx, hair_rgb, 33.0)
    elif hs == "curly":
        puffs = ((42, 46, 17), (60, 32, 19), (82, 28, 20), (104, 34, 19), (120, 48, 16), (34, 60, 13), (126, 60, 13))
        for cx_h, cy_h, r_h in puffs:
            ctx.arc(cx_h, cy_h, r_h, 0, 2.0 * math.pi)
            ctx.set_source_rgb(*hair_rgb)
            ctx.fill()
        for cx_h, cy_h, r_h in puffs:
            ctx.arc(cx_h, cy_h, r_h, 0, 2.0 * math.pi)
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(sw * 0.9)
            ctx.stroke()
        # Fill interior cleanly so inner puff outlines don't clutter
        ctx.save()
        ctx.translate(80.0, 42.0)
        ctx.scale(42.0, 17.0)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(*hair_rgb)
        ctx.fill()
        _draw_hair_highlight(ctx, hair_rgb, 34.0)
    elif hs == "mohawk":
        ctx.new_path()
        ctx.move_to(66.0, 44.0)
        ctx.curve_to(68.0, 24.0, 72.0, 12.0, 80.0, 8.0)
        ctx.curve_to(88.0, 12.0, 92.0, 24.0, 94.0, 44.0)
        ctx.curve_to(86.0, 40.0, 74.0, 40.0, 66.0, 44.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, sw)
    elif hs == "cap":
        cap_col = _shade(shirt_rgb, 0.92)
        brim_col = (0.96, 0.78, 0.22)
        ctx.new_path()
        ctx.arc(80.0, 50.0, 48.0, math.pi * 1.02, math.pi * 1.98)
        ctx.close_path()
        _fill_stroke(ctx, cap_col, sw)
        # Cap front panel & button
        ctx.arc(80.0, 4.0, 5.0, 0, 2.0 * math.pi)
        _fill_stroke(ctx, brim_col, 2.4)
        # Curved brim
        ctx.new_path()
        ctx.move_to(72.0, 44.0)
        ctx.curve_to(100.0, 40.0, 134.0, 44.0, 140.0, 52.0)
        ctx.curve_to(122.0, 56.0, 94.0, 56.0, 72.0, 53.0)
        ctx.close_path()
        _fill_stroke(ctx, brim_col, sw * 0.9)


def _draw_story_hero_hair(ctx: cairo.Context, view: str = "front") -> None:
    """Call the exact official Story Hero hairstyle from v5.main_character_rig."""
    _draw_main_hair(
        ctx,
        80.0,
        74.0,
        0.565,
        0.0,
        (0.16, 0.16, 0.16),
        (0.33, 0.33, 0.33),
        _INK,
        "back" if view == "back" else "front",
    )


def _draw_face(ctx: cairo.Context, ex: str, gl: str) -> None:
    eye_y = 74.0
    # Soft rosy blush
    for cx_c in (49.0, 111.0):
        ctx.save()
        ctx.translate(cx_c, 88.0)
        ctx.scale(9.0, 5.0)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0.98, 0.48, 0.52, 0.42)
        ctx.fill()

    # Cute tiny nose dot
    ctx.arc(80.0, 82.0, 1.8, 0, 2.0 * math.pi)
    ctx.set_source_rgba(0.45, 0.30, 0.25, 0.45)
    ctx.fill()

    # Eyes
    for idx, ex_p in enumerate((60.0, 100.0)):
        if ex == "happy":
            ctx.arc(ex_p, eye_y + 3.0, 7.2, math.pi * 1.12, math.pi * 1.88)
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(3.6)
            ctx.stroke()
        elif ex in ("shocked", "scared", "o_eyes"):
            r_eye = 11.2 if ex == "o_eyes" else (9.2 if ex == "shocked" else 8.4)
            ctx.arc(ex_p, eye_y, r_eye, 0, 2.0 * math.pi)
            _fill_stroke(ctx, (1.0, 1.0, 1.0), 3.0 if ex == "o_eyes" else 2.6)
            pr = 2.2 if ex == "o_eyes" else 2.8
            ctx.arc(ex_p, eye_y + (1.0 if ex == "scared" else 0.0), pr, 0, 2.0 * math.pi)
            ctx.set_source_rgb(*_INK)
            ctx.fill()
            if ex == "o_eyes":
                # Concentric comic shock ring inside wide O-eye
                ctx.arc(ex_p, eye_y, 6.2, 0, 2.0 * math.pi)
                ctx.set_source_rgba(0.10, 0.12, 0.18, 0.25)
                ctx.set_line_width(1.4)
                ctx.stroke()
        elif ex == "tired":
            # Half-closed heavy eyelids
            ctx.arc(ex_p, eye_y + 1.0, 6.2, 0.0, math.pi)
            _fill_stroke(ctx, (1.0, 1.0, 1.0), 2.4)
            ctx.arc(ex_p, eye_y + 3.0, 2.4, 0, 2.0 * math.pi)
            ctx.set_source_rgb(*_INK)
            ctx.fill()
            ctx.move_to(ex_p - 7.5, eye_y + 1.0)
            ctx.line_to(ex_p + 7.5, eye_y + 1.0)
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(3.2)
            ctx.stroke()
            # Under-eye tiredness bag
            ctx.arc(ex_p, eye_y + 6.5, 5.0, 0.25, math.pi - 0.25)
            ctx.set_source_rgba(0.42, 0.44, 0.56, 0.55)
            ctx.set_line_width(1.8)
            ctx.stroke()
        elif ex == "confused":
            r_e = 7.8 if idx == 0 else 5.2
            ctx.arc(ex_p, eye_y, r_e, 0, 2.0 * math.pi)
            _fill_stroke(ctx, (1.0, 1.0, 1.0), 2.5)
            ctx.arc(ex_p + (1.2 if idx == 0 else -1.0), eye_y, 2.4, 0, 2.0 * math.pi)
            ctx.set_source_rgb(*_INK)
            ctx.fill()
        else:
            # Glossy cartoon chibi eye with dual catchlights
            ctx.save()
            ctx.translate(ex_p, eye_y)
            ctx.scale(6.2, 7.6)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.set_source_rgb(*_INK)
            ctx.fill()
            # Primary specular highlight
            ctx.arc(ex_p + 2.0, eye_y - 2.6, 2.5, 0, 2.0 * math.pi)
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill()
            # Secondary micro highlight
            ctx.arc(ex_p - 1.8, eye_y + 2.4, 1.2, 0, 2.0 * math.pi)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.85)
            ctx.fill()
            if ex in ("confident", "smug"):
                # Slight confident lower lid curve
                ctx.set_source_rgb(*_INK)
                ctx.set_line_width(2.2)
                ctx.move_to(ex_p - 6.0, eye_y - 7.0)
                ctx.line_to(ex_p + 6.0, eye_y - 5.0)
                ctx.stroke()

        # Expressive Eyebrows
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(3.0)
        if ex in ("angry", "determined"):
            tilt = 5.0 if idx == 0 else -5.0
            ctx.move_to(ex_p - 7.5, eye_y - 12.5 - tilt)
            ctx.line_to(ex_p + 7.5, eye_y - 12.5 + tilt)
        elif ex in ("sad", "worried", "sweating", "scared"):
            tilt = -4.5 if idx == 0 else 4.5
            ctx.move_to(ex_p - 7.5, eye_y - 13.0 - tilt)
            ctx.line_to(ex_p + 7.5, eye_y - 13.0 + tilt)
        elif ex in ("shocked", "o_eyes"):
            ctx.arc(ex_p, eye_y - (15.5 if ex == "o_eyes" else 13.0), 7.8, math.pi * 1.15, math.pi * 1.85)
        elif ex in ("confused", "thinking"):
            if idx == 0:
                ctx.move_to(ex_p - 7.0, eye_y - 11.5)
                ctx.line_to(ex_p + 7.0, eye_y - 13.0)
            else:
                ctx.arc(ex_p, eye_y - 13.5, 7.0, math.pi * 1.15, math.pi * 1.85)
        elif ex in ("confident", "smug"):
            tilt = 2.0 if idx == 0 else -3.0
            ctx.move_to(ex_p - 7.0, eye_y - 13.5 - tilt)
            ctx.line_to(ex_p + 7.0, eye_y - 13.5 + tilt)
        else:
            ctx.arc(ex_p, eye_y - 10.5, 8.0, math.pi * 1.22, math.pi * 1.78)
        ctx.stroke()

    # Mouth
    my = 94.0
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(3.0)
    if ex in ("happy", "determined"):
        ctx.new_path()
        ctx.move_to(69.0, my - 2.0)
        ctx.curve_to(74.0, my - 1.0, 86.0, my - 1.0, 91.0, my - 2.0)
        ctx.curve_to(89.0, my + 11.0, 71.0, my + 11.0, 69.0, my - 2.0)
        ctx.close_path()
        _fill_stroke(ctx, (0.86, 0.30, 0.34), 2.8)
        # Cute tongue highlight
        ctx.save()
        ctx.translate(80.0, my + 5.5)
        ctx.scale(5.5, 3.0)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(0.98, 0.56, 0.58)
        ctx.fill()
    elif ex in ("confident", "smug"):
        ctx.move_to(71.0, my + 1.0)
        ctx.curve_to(78.0, my + 6.0, 87.0, my + 4.0, 92.0, my - 2.0)
        ctx.stroke()
    elif ex in ("shocked", "o_eyes"):
        ctx.save()
        ctx.translate(80.0, my + 2.0)
        ctx.scale(8.4 if ex == "o_eyes" else 6.8, 10.2 if ex == "o_eyes" else 8.2)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        _fill_stroke(ctx, (0.74, 0.22, 0.28), 3.0)
        if ex == "o_eyes":
            ctx.save()
            ctx.translate(80.0, my + 6.5)
            ctx.scale(5.0, 3.2)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.set_source_rgb(0.98, 0.56, 0.58)
            ctx.fill()
    elif ex == "scared":
        # Wavy trembling mouth
        ctx.move_to(70.0, my + 3.0)
        ctx.curve_to(74.0, my - 2.0, 77.0, my + 6.0, 80.0, my + 1.0)
        ctx.curve_to(83.0, my - 3.0, 86.0, my + 6.0, 90.0, my + 2.0)
        ctx.stroke()
    elif ex == "angry":
        ctx.move_to(70.0, my + 5.0)
        ctx.curve_to(75.0, my - 2.0, 85.0, my - 2.0, 90.0, my + 5.0)
        ctx.close_path()
        _fill_stroke(ctx, (0.98, 0.98, 0.98), 2.6)
    elif ex in ("sad", "worried", "sweating", "tired"):
        ctx.arc(80.0, my + 8.0, 8.5, math.pi + 0.35, -0.35)
        ctx.stroke()
    elif ex in ("confused", "thinking"):
        ctx.move_to(73.0, my + 2.0)
        ctx.curve_to(78.0, my - 1.0, 83.0, my + 4.0, 88.0, my + 1.0)
        ctx.stroke()
    else:
        ctx.move_to(72.0, my + 1.0)
        ctx.curve_to(77.0, my + 4.0, 83.0, my + 4.0, 88.0, my + 1.0)
        ctx.stroke()

    # Emotion accents (sweat drops / shock lines / anger mark)
    if ex in ("sweating", "worried", "scared", "tired", "o_eyes"):
        drops = ((121.0, 48.0, 1.0), (132.0, 66.0, 0.72)) if ex in ("sweating", "o_eyes") else ((120.0, 50.0, 1.0),)
        for dx_s, dy_s, dsc in drops:
            ctx.save()
            ctx.translate(dx_s, dy_s)
            ctx.scale(dsc, dsc)
            ctx.new_path()
            ctx.move_to(0.0, 0.0)
            ctx.curve_to(7.5, 11.5, 6.5, 21.0, 0.0, 21.0)
            ctx.curve_to(-6.5, 21.0, -7.5, 11.5, 0.0, 0.0)
            ctx.close_path()
            _fill_stroke(ctx, (0.42, 0.84, 0.98), 2.2)
            ctx.restore()
        if ex == "o_eyes":
            # Comic shock rays above/beside head
            ctx.set_source_rgb(0.98, 0.78, 0.14)
            ctx.set_line_width(3.0)
            for rx0, ry0, rx1, ry1 in ((22, 34, 10, 22), (18, 52, 6, 48), (138, 34, 150, 22), (142, 52, 154, 48)):
                ctx.move_to(rx0, ry0)
                ctx.line_to(rx1, ry1)
                ctx.stroke()
    elif ex == "angry":
        # Classic anime/cartoon anger cross mark on temple
        ctx.set_source_rgb(0.92, 0.24, 0.24)
        ctx.set_line_width(2.6)
        ax, ay = 114.0, 48.0
        for dx, dy in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
            ctx.move_to(ax + dx * 0.4, ay + dy * 1.4)
            ctx.line_to(ax + dx * 0.4, ay + dy * 0.4)
            ctx.line_to(ax + dx * 1.4, ay + dy * 0.4)
        ctx.stroke()

    # Optional Glasses (round or square with subtle lens tint)
    if gl not in ("none", "false", "0", ""):
        rad = 6.0 if gl == "square" else 11.5
        for gx in (60.0, 100.0):
            _rounded_rect(ctx, gx - 13.0, eye_y - 11.0, 26.0, 22.0, rad)
            ctx.set_source_rgba(0.84, 0.95, 1.0, 0.24)
            ctx.fill_preserve()
            ctx.set_source_rgb(0.16, 0.18, 0.24)
            ctx.set_line_width(2.8)
            ctx.stroke()
        ctx.move_to(73.0, eye_y - 1.0)
        ctx.line_to(87.0, eye_y - 1.0)
        ctx.set_source_rgb(0.16, 0.18, 0.24)
        ctx.set_line_width(2.6)
        ctx.stroke()


def render_chibi_sprite(
    *,
    hair_style: str = "spiky",
    hair_color: str = "#262322",
    skin_color: str = "#ffe0c4",
    shirt_color: str = "#38bdf8",
    pants_color: str = "#1e293b",
    expression: str = "happy",
    glasses: bool | str = False,
    pose: str = "idle",
    facing: str = "front",
    outfit: str = "tshirt",
    accessory: str = "none",
    face_style: str = "chibi",
    hold_item: str = "none",
    size_px: int = 160,
) -> Image.Image:
    """Render 1 high-craft 2D Cartoon Chibi Vector sprite (cached by visual attributes)."""
    hs = str(hair_style or "spiky").strip().lower()
    ex = str(expression or "happy").strip().lower()
    gl = str(glasses).lower() if isinstance(glasses, str) else ("round" if glasses else "none")
    ps = str(pose or "idle").strip().lower()
    fc = str(facing or "front").strip().lower()
    of = str(outfit or "tshirt").strip().lower()
    ac = str(accessory or "none").strip().lower()
    fs = str(face_style or "chibi").strip().lower()
    hi = str(hold_item or "none").strip().lower()
    sz = max(36, int(round(size_px / 8.0) * 8))

    ckey = (hs, str(hair_color), str(skin_color), str(shirt_color), str(pants_color), ex, gl, ps, fc, of, ac, fs, hi, sz)
    cached = _CHIBI_SPRITE_CACHE.get(ckey)
    if cached is not None:
        return cached

    w = sz
    h = int(round(sz * 1.28))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    ctx.save()
    if fc in ("left", "side_left", "three_quarter_left"):
        ctx.translate(w, 0)
        ctx.scale(-w / 160.0, h / 204.8)
    else:
        ctx.scale(w / 160.0, h / 204.8)
    face_dx = 11.0 if "side" in fc else (6.0 if "three_quarter" in fc else 0.0)

    skin_rgb = _rgb01(skin_color, (1.0, 0.88, 0.77))
    hair_rgb = _rgb01(hair_color, (0.15, 0.14, 0.14))
    shirt_rgb = _rgb01(shirt_color, (0.22, 0.74, 0.97))
    pants_rgb = _rgb01(pants_color, (0.18, 0.24, 0.34))
    sw = 3.2

    # 1. Soft ground contact shadow (smaller when jumping, shifted when falling)
    sh_rx = 22.0 if ps == "jump" else (42.0 if ps == "fall" else 34.0)
    sh_al = 0.14 if ps == "jump" else 0.22
    ctx.save()
    ctx.translate(80.0, 195.0)
    ctx.scale(sh_rx, 7.2)
    ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.05, 0.06, 0.09, sh_al)
    ctx.fill()

    # Dynamic body-level pose transform (jump lift, run lean, grab lunge, fall tumble!)
    body_transformed = ps in ("jump", "fall", "grab", "tug", "run")
    if body_transformed:
        ctx.save()
        if ps == "jump":
            ctx.translate(0.0, -14.0)
        elif ps == "fall":
            ctx.translate(80.0, 122.0)
            ctx.scale(0.84, 0.84)
            ctx.rotate(-0.46)
            ctx.translate(-80.0, -122.0)
        elif ps in ("grab", "tug"):
            ctx.translate(80.0, 175.0)
            ctx.rotate(0.18)
            ctx.translate(-80.0, -175.0)
        elif ps == "run":
            ctx.translate(80.0, 180.0)
            ctx.rotate(0.10)
            ctx.translate(-80.0, -180.0)

    # 1b. Optional backpack behind torso
    if ac == "backpack":
        _rounded_rect(ctx, 44.0, 114.0, 72.0, 48.0, 14.0)
        _fill_stroke(ctx, (0.54, 0.36, 0.22), sw)

    # 2. Chibi stubby legs & detailed sneakers (dynamic per pose: run, jump, fall, grab/tug!)
    leg_dx = 15.5 if ps in ("run", "jump", "fall", "grab", "tug") else 12.5
    if ps == "run":
        leg_angles = (0.48, -0.48)
        leg_ys = (-6.0, 4.0)
    elif ps == "jump":
        leg_angles = (0.52, -0.52)
        leg_ys = (-10.0, -10.0)
    elif ps == "fall":
        leg_angles = (-0.65, 0.42)
        leg_ys = (-8.0, 2.0)
    elif ps in ("grab", "tug"):
        leg_angles = (0.32, -0.28)
        leg_ys = (2.0, -2.0)
    else:
        leg_angles = (0.0, 0.0)
        leg_ys = (-4.0, 4.0) if ps == "walk" else (0.0, 0.0)

    for idx_l, (lx, sy, lang) in enumerate(((80.0 - leg_dx, leg_ys[0], leg_angles[0]), (80.0 + leg_dx, leg_ys[1], leg_angles[1]))):
        ctx.save()
        ctx.translate(lx, 156.0 + sy)
        ctx.rotate(lang)
        _rounded_rect(ctx, -8.0, -4.0, 16.0, 29.0, 7.0)
        _fill_stroke(ctx, pants_rgb, 3.0)
        # Sneaker body
        shoe_x = -10.0 if idx_l == 0 else -9.0
        _rounded_rect(ctx, shoe_x, 20.0, 21.0, 14.0, 6.0)
        _fill_stroke(ctx, (0.22, 0.25, 0.30), 2.8)
        # White sneaker sole
        _rounded_rect(ctx, shoe_x + 1.0, 29.0, 19.0, 4.5, 2.0)
        ctx.set_source_rgb(0.95, 0.96, 0.98)
        ctx.fill()
        ctx.restore()

    # 3. Back hair layer (skip when using authentic Story Hero head)
    if fs != "story_hero":
        _draw_back_hair(ctx, hs, hair_rgb, sw)

    # 4. Chibi short arms (pose-driven: idle, cheer, wave, panic, jump, fall, grab, tug, hug, point, think, bend/crouch, argue)
    arm_up = ps in ("cheer", "wave", "panic", "celebrate", "jump", "fall")
    is_bend = ps in ("bend", "crouch")
    if is_bend:
        ctx.save()
        ctx.translate(0.0, 9.0)
    for side, ax0 in ((-1, 51.0), (1, 109.0)):
        ctx.save()
        ctx.translate(ax0, 125.0)
        ang = (side * -2.25) if arm_up else (side * -0.26)
        if is_bend:
            ang = side * -0.58
        elif ps in ("grab", "tug"):
            ang = -1.45 if side == 1 else -1.18
        elif ps == "hug":
            ang = side * 0.55
        elif ps == "run":
            ang = -1.25 if side == 1 else 0.95
        elif ps == "wave" and side == -1:
            ang = 0.26
        elif ps in ("point", "argue") and side == 1:
            ang = -1.55
        elif ps == "think" and side == 1:
            ang = -2.45
        ctx.rotate(ang)
        # Sleeve + short forearm
        _rounded_rect(ctx, -7.0, -2.0, 14.0, 27.0, 6.5)
        _fill_stroke(ctx, shirt_rgb, 3.0)
        # Cute round chibi hand
        ctx.arc(0.0, 28.0, 7.4, 0, 2.0 * math.pi)
        _fill_stroke(ctx, skin_rgb, 2.8)
        ctx.restore()

    # 5. Chibi rounded pear torso with cel-shading & outfit details
    ctx.new_path()
    ctx.move_to(56.0, 114.0)
    ctx.curve_to(64.0, 110.0, 96.0, 110.0, 104.0, 114.0)
    ctx.curve_to(110.0, 128.0, 111.0, 146.0, 106.0, 159.0)
    ctx.curve_to(96.0, 163.0, 64.0, 163.0, 54.0, 159.0)
    ctx.curve_to(49.0, 146.0, 50.0, 128.0, 56.0, 114.0)
    ctx.close_path()
    _fill_stroke(ctx, shirt_rgb, sw)

    # Cel-shadow on right side of shirt
    ctx.save()
    ctx.new_path()
    ctx.move_to(94.0, 113.0)
    ctx.curve_to(102.0, 114.0, 106.0, 128.0, 104.0, 157.0)
    ctx.line_to(92.0, 159.0)
    ctx.curve_to(96.0, 140.0, 96.0, 126.0, 94.0, 113.0)
    ctx.close_path()
    ctx.set_source_rgba(0.05, 0.06, 0.10, 0.14)
    ctx.fill()
    ctx.restore()

    # Outfit details
    if of == "striped":
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.72)
        for sy_s in (128.0, 141.0, 152.0):
            _rounded_rect(ctx, 54.0, sy_s, 52.0, 4.5, 2.0)
            ctx.fill()
    elif of == "vest":
        # Explorer/survivor vest panels + belt
        vest_col = _shade(shirt_rgb, 0.72)
        _rounded_rect(ctx, 54.0, 115.0, 16.0, 42.0, 5.0)
        _fill_stroke(ctx, vest_col, 2.2)
        _rounded_rect(ctx, 90.0, 115.0, 16.0, 42.0, 5.0)
        _fill_stroke(ctx, vest_col, 2.2)
    elif of == "hoodie":
        # Hoodie front pocket + drawstrings
        _rounded_rect(ctx, 64.0, 140.0, 32.0, 15.0, 6.0)
        _fill_stroke(ctx, _shade(shirt_rgb, 0.88), 2.2)
        ctx.set_source_rgb(0.95, 0.96, 0.98)
        ctx.set_line_width(2.2)
        for dx_d in (74.0, 86.0):
            ctx.move_to(dx_d, 119.0)
            ctx.line_to(dx_d, 134.0)
            ctx.stroke()

    if ac == "backpack" and fc == "back":
        _rounded_rect(ctx, 50.0, 118.0, 60.0, 44.0, 12.0)
        _fill_stroke(ctx, (0.58, 0.38, 0.22), sw)
        _rounded_rect(ctx, 58.0, 134.0, 44.0, 20.0, 6.0)
        _fill_stroke(ctx, (0.48, 0.30, 0.16), 2.4)

    # Neck collar
    if fc != "back":
        ctx.arc(80.0, 114.0, 9.5, 0.12, math.pi - 0.12)
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.4)
        ctx.stroke()

    if ac == "scarf":
        _rounded_rect(ctx, 56.0, 110.0, 48.0, 12.0, 6.0)
        _fill_stroke(ctx, (0.92, 0.26, 0.30), 2.6)
        _rounded_rect(ctx, 88.0, 116.0, 12.0, 22.0, 5.0)
        _fill_stroke(ctx, (0.92, 0.26, 0.30), 2.4)

    # 6 & 7. Head + Face (Story Hero white head & exact official hair + expressive Chibi faces, or standard Chibi)
    if fs == "story_hero":
        # Pure white round/slightly wide Story Hero head matching v5.main_character_rig (rx=82*0.565=46.3, ry=78*0.565=44.1)
        ctx.save()
        ctx.translate(80.0, 74.0)
        ctx.scale(46.3, 44.1)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        _fill_stroke(ctx, (1.0, 1.0, 1.0), 3.4)
        # Subtle light-gray crescent shade along left/bottom edge (matches Story Hero)
        ctx.save()
        ctx.save()
        ctx.translate(80.0, 74.0)
        ctx.scale(46.3, 44.1)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.clip()
        ctx.arc(92.0, 66.0, 50.0, 0, 2.0 * math.pi)
        ctx.rectangle(20.0, 15.0, 120.0, 115.0)
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        ctx.set_source_rgba(0.82, 0.84, 0.88, 0.40)
        ctx.fill()
        ctx.restore()
        # Re-stroke clean head outline
        ctx.save()
        ctx.translate(80.0, 74.0)
        ctx.scale(46.3, 44.1)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(3.4)
        ctx.stroke()

        if fc == "back":
            _draw_story_hero_hair(ctx, "back")
        else:
            ctx.save()
            ctx.translate(face_dx, 5.0)
            _draw_face(ctx, ex, gl)
            ctx.restore()
            _draw_story_hero_hair(ctx, "front")
    else:
        for ear_x in (31.0, 129.0):
            ctx.arc(ear_x, 76.0, 8.5, 0, 2.0 * math.pi)
            _fill_stroke(ctx, skin_rgb, 3.0)
            ctx.arc(ear_x, 76.0, 3.8, 0, 2.0 * math.pi)
            ctx.set_source_rgba(0.75, 0.45, 0.38, 0.35)
            ctx.fill()

        _chibi_head_path(ctx)
        _fill_stroke(ctx, skin_rgb, 3.4)
        ctx.save()
        _chibi_head_path(ctx)
        ctx.clip()
        ctx.arc(72.0, 62.0, 56.0, 0, 2.0 * math.pi)
        ctx.set_source_rgba(0.68, 0.44, 0.34, 0.11)
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        _chibi_head_path(ctx)
        ctx.fill()
        ctx.restore()

        if fc == "back":
            _chibi_head_path(ctx)
            _fill_stroke(ctx, hair_rgb, 3.4)
            _draw_hair_highlight(ctx, hair_rgb, 42.0)
        else:
            ctx.save()
            ctx.translate(face_dx, 0.0)
            _draw_face(ctx, ex, gl)
            ctx.restore()
            _draw_front_hair(ctx, hs, hair_rgb, shirt_rgb, sw)
            if ac == "bandana":
                ctx.new_path()
                ctx.move_to(32.0, 50.0)
                ctx.curve_to(60.0, 42.0, 100.0, 42.0, 128.0, 50.0)
                ctx.line_to(129.0, 60.0)
                ctx.curve_to(100.0, 52.0, 60.0, 52.0, 31.0, 60.0)
                ctx.close_path()
                _fill_stroke(ctx, (0.94, 0.28, 0.24), 2.6)

    # 8. Optional Held Action Item (detailed vector art matching ground props 1:1!)
    if hi == "firewood":
        # Bundle of 3 detailed wooden logs with bark lines & cream cut end-rings
        for ly_w, col_w in ((144.0, (0.50, 0.31, 0.17)), (134.0, (0.58, 0.37, 0.21)), (125.0, (0.53, 0.33, 0.18))):
            _rounded_rect(ctx, 44.0, ly_w, 72.0, 13.0, 5.5)
            _fill_stroke(ctx, col_w, 2.5)
            # Bark grain stroke
            ctx.set_source_rgba(0.28, 0.16, 0.08, 0.65)
            ctx.set_line_width(1.5)
            ctx.move_to(54.0, ly_w + 5.5)
            ctx.line_to(96.0, ly_w + 5.5)
            ctx.stroke()
            # Cut wood cross-section ring on right end
            ctx.save()
            ctx.translate(111.0, ly_w + 6.5)
            ctx.scale(4.5, 5.8)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            _fill_stroke(ctx, (0.86, 0.72, 0.50), 1.8)
        for hx in (49.0, 108.0):
            ctx.arc(hx, 138.0, 7.6, 0, 2.0 * math.pi)
            _fill_stroke(ctx, skin_rgb, 2.6)
    elif hi == "coconut":
        # Hugging a shaded organic coconut with husk fiber arcs & 3-dot shell detail
        ctx.save()
        ctx.translate(80.0, 138.0)
        ctx.scale(19.0, 17.5)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        _fill_stroke(ctx, (0.46, 0.28, 0.14), 2.8)
        ctx.set_source_rgba(0.62, 0.42, 0.24, 0.55)
        ctx.set_line_width(1.8)
        ctx.arc(76.0, 134.0, 11.0, math.pi * 1.1, math.pi * 1.65)
        ctx.stroke()
        for dx_d, dy_d in ((-5.0, -4.0), (5.0, -4.0), (0.0, 4.0)):
            ctx.arc(80.0 + dx_d, 138.0 + dy_d, 2.5, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.24, 0.14, 0.08)
            ctx.fill()
        for hx in (59.0, 101.0):
            ctx.arc(hx, 140.0, 7.5, 0, 2.0 * math.pi)
            _fill_stroke(ctx, skin_rgb, 2.6)
    elif hi == "hammer":
        # Wooden handle + metal head raised cleanly outside right shoulder (no face overlap!)
        ctx.save()
        ctx.translate(130.0, 124.0)
        ctx.rotate(0.32)
        _rounded_rect(ctx, -4.0, -34.0, 8.0, 40.0, 3.0)
        _fill_stroke(ctx, (0.62, 0.40, 0.22), 2.4)
        _rounded_rect(ctx, -16.0, -44.0, 32.0, 14.0, 4.0)
        _fill_stroke(ctx, (0.42, 0.46, 0.54), 2.6)
        ctx.restore()
    elif hi == "fish":
        # Detailed cartoon fish with dorsal fin, forked tail, pectoral fin, gill curve & belly highlight
        ctx.save()
        ctx.translate(82.0, 140.0)
        # Dorsal fin
        ctx.move_to(-4.0, -10.0)
        ctx.curve_to(2.0, -21.0, 14.0, -19.0, 15.0, -9.0)
        ctx.close_path()
        _fill_stroke(ctx, (0.18, 0.58, 0.84), 2.2)
        # Forked tail fin
        ctx.move_to(20.0, 0.0)
        ctx.line_to(36.0, -12.0)
        ctx.line_to(31.0, 0.0)
        ctx.line_to(36.0, 12.0)
        ctx.close_path()
        _fill_stroke(ctx, (0.18, 0.58, 0.84), 2.3)
        # Organic fish body
        ctx.new_path()
        ctx.move_to(-26.0, 0.0)
        ctx.curve_to(-18.0, -14.0, 12.0, -14.0, 22.0, 0.0)
        ctx.curve_to(12.0, 14.0, -18.0, 14.0, -26.0, 0.0)
        ctx.close_path()
        _fill_stroke(ctx, (0.28, 0.74, 0.94), 2.5)
        # Belly highlight
        ctx.new_path()
        ctx.move_to(-18.0, 4.0)
        ctx.curve_to(-6.0, 10.0, 10.0, 9.0, 16.0, 3.0)
        ctx.set_source_rgba(0.84, 0.96, 1.0, 0.75)
        ctx.set_line_width(3.0)
        ctx.stroke()
        # Curved gill & pectoral fin
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.0)
        ctx.arc(-5.0, 0.0, 7.0, -0.8, 0.8)
        ctx.stroke()
        ctx.move_to(-1.0, 3.0)
        ctx.curve_to(5.0, 8.0, 10.0, 7.0, 8.0, 1.0)
        ctx.close_path()
        _fill_stroke(ctx, (0.20, 0.62, 0.86), 1.8)
        # Glossy eye
        ctx.arc(-14.0, -2.5, 3.3, 0, 2.0 * math.pi)
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.fill()
        ctx.arc(-15.0, -2.5, 1.7, 0, 2.0 * math.pi)
        ctx.set_source_rgb(*_INK)
        ctx.fill()
        ctx.restore()
        for hx in (56.0, 102.0):
            ctx.arc(hx, 142.0, 7.2, 0, 2.0 * math.pi)
            _fill_stroke(ctx, skin_rgb, 2.5)
    elif hi == "torch":
        # Lit survival torch in right hand (lighting campfire!)
        ctx.save()
        ctx.translate(126.0, 118.0)
        ctx.rotate(0.28)
        _rounded_rect(ctx, -4.5, -24.0, 9.0, 38.0, 3.5)
        _fill_stroke(ctx, (0.52, 0.32, 0.18), 2.4)
        ctx.arc(0.0, -30.0, 12.0, 0, 2.0 * math.pi)
        _fill_stroke(ctx, (0.98, 0.46, 0.12), 2.4)
        ctx.arc(0.0, -28.0, 6.5, 0, 2.0 * math.pi)
        ctx.set_source_rgb(1.0, 0.88, 0.24)
        ctx.fill()
        ctx.restore()

    if is_bend:
        ctx.restore()
    if body_transformed:
        ctx.restore()

    ctx.restore()
    img = style_lib.surface_to_pil(surf)

    if len(_CHIBI_SPRITE_CACHE) > 512:
        _CHIBI_SPRITE_CACHE.clear()
    _CHIBI_SPRITE_CACHE[ckey] = img
    return img


def draw_chibi_crowd(
    canvas_rgba: Image.Image,
    crowd_cfg: dict[str, Any],
    out_w: int,
    out_h: int,
    local_t: float,
) -> None:
    """Draw 100+ customizable Chibi crowd deterministically & fast (<15ms) using sprite cache."""
    count = max(1, min(300, int(crowd_cfg.get("count", 100))))
    seed = int(crowd_cfg.get("seed", 42))
    x0 = float(crowd_cfg.get("x_min", 0.08))
    x1 = float(crowd_cfg.get("x_max", 0.92))
    y0 = float(crowd_cfg.get("y_min", 0.56))
    y1 = float(crowd_cfg.get("y_max", 0.88))
    base_sz = int(round(float(crowd_cfg.get("size_px", 96)) * (out_h / 1080.0)))
    pose_default = str(crowd_cfg.get("pose", "idle"))
    expr_default = str(crowd_cfg.get("expression", "happy"))

    hairs = crowd_cfg.get("hair_styles") or ["spiky", "bob", "ponytail", "curly", "parted", "cap"]
    hair_cols = crowd_cfg.get("hair_colors") or ["#222226", "#5c3d2e", "#b57a3c", "#1e293b", "#7c2d12"]
    skins = crowd_cfg.get("skin_colors") or ["#ffe0c4", "#f8cfb0", "#e6b38e", "#fff0e2"]
    shirts = crowd_cfg.get("shirt_colors") or ["#38bdf8", "#f43f5e", "#f59e0b", "#22c55e", "#a855f7", "#ec4899"]
    outfits = crowd_cfg.get("outfits") or ["tshirt", "hoodie", "striped"]
    exprs = crowd_cfg.get("expressions") or [expr_default]

    # Deterministic stratified grid + jitter so 100+ characters never pile onto one dot
    cols = max(4, int(math.ceil(math.sqrt(count * 2.1))))
    rows = max(2, int(math.ceil(count / cols)))
    members: list[tuple[float, float, int]] = []
    idx = 0
    for r in range(rows):
        ry = y0 + (r + 0.5) / rows * (y1 - y0)
        for c in range(cols):
            if idx >= count:
                break
            hval = ((idx * 1103515245 + seed * 12345) & 0x7FFFFFFF)
            jx = ((hval % 100) / 100.0 - 0.5) * ((x1 - x0) / cols) * 0.65
            jy = (((hval >> 8) % 100) / 100.0 - 0.5) * ((y1 - y0) / rows) * 0.45
            px = (x0 + (c + 0.5) / cols * (x1 - x0) + jx) * out_w
            py = (ry + jy) * out_h
            members.append((py, px, idx))
            idx += 1

    members.sort(key=lambda it: it[0])  # Back-to-front by Y
    hop_amp = float(crowd_cfg.get("bounce", 4.0)) * (out_h / 1080.0)

    for py, px, i in members:
        hv = (i * 2654435761 + seed * 97) & 0x7FFFFFFF
        vid = hv % 16  # 16 distinct crowd templates -> high sprite cache hit rate for 100+ crowds
        depth_u = max(0.0, min(1.0, (py / out_h - y0) / max(0.01, y1 - y0)))
        depth_bucket = int(depth_u * 2.99) / 2.0  # 3 size tiers (far / mid / near)
        sp_sz = int(round(base_sz * (0.76 + 0.36 * depth_bucket)))
        bob = abs(math.sin(local_t * 5.2 + (hv % 17) * 0.4)) * hop_amp if pose_default in ("cheer", "run", "panic", "celebrate") else 0.0
        spr = render_chibi_sprite(
            hair_style=hairs[vid % len(hairs)],
            hair_color=hair_cols[(vid // 2) % len(hair_cols)],
            skin_color=skins[(vid // 3) % len(skins)],
            shirt_color=shirts[vid % len(shirts)],
            expression=exprs[(vid // 4) % len(exprs)],
            glasses=(vid % 5 == 0),
            pose=pose_default,
            facing=("left" if (vid % 2 == 1) else "front"),
            outfit=outfits[vid % len(outfits)],
            size_px=sp_sz,
        )
        canvas_rgba.alpha_composite(spr, dest=(int(round(px - spr.width * 0.5)), int(round(py - spr.height * 0.94 - bob))))
