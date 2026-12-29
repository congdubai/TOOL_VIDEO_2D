"""Procedural Vector Backgrounds for Challenge Style: beach, forest, cave, tent, campfire, sunburst."""

from __future__ import annotations

import math
from typing import Any

import cairo
from PIL import Image

import style as style_lib
from v4.svg_renderer import parse_color

SUPPORTED_CHALLENGE_BACKGROUNDS: tuple[str, ...] = (
    "beach",
    "forest",
    "cave",
    "tent",
    "campfire",
    "sunburst",
)

_BG_STATIC_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def _rgb01(val: Any, default: tuple[float, float, float]) -> tuple[float, float, float]:
    c = parse_color(val, {}, None)
    if c is None:
        return default
    return (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0)


def _draw_sunburst(ctx: cairo.Context, w: int, h: int, c1: tuple[float, float, float], c2: tuple[float, float, float], angle_off: float, rays: int = 16) -> None:
    ctx.set_source_rgb(*c1)
    ctx.paint()
    cx, cy = w * 0.5, h * 0.5
    rad = math.hypot(w, h) * 0.75
    step = (2.0 * math.pi) / (rays * 2)
    ctx.set_source_rgb(*c2)
    for i in range(rays):
        a0 = angle_off + i * 2 * step
        a1 = a0 + step
        ctx.move_to(cx, cy)
        ctx.line_to(cx + math.cos(a0) * rad, cy + math.sin(a0) * rad)
        ctx.line_to(cx + math.cos(a1) * rad, cy + math.sin(a1) * rad)
        ctx.close_path()
        ctx.fill()


def _draw_tent_shape(ctx: cairo.Context, cx: float, by: float, tw: float, th: float, col: tuple[float, float, float]) -> None:
    ink = (0.08, 0.09, 0.12)
    ctx.move_to(cx - tw * 0.5, by)
    ctx.line_to(cx, by - th)
    ctx.line_to(cx + tw * 0.5, by)
    ctx.close_path()
    ctx.set_source_rgb(*col)
    ctx.fill_preserve()
    ctx.set_source_rgb(*ink)
    ctx.set_line_width(4.0)
    ctx.stroke()
    # Tent doorway flap
    ctx.move_to(cx - tw * 0.16, by)
    ctx.line_to(cx, by - th * 0.58)
    ctx.line_to(cx + tw * 0.16, by)
    ctx.close_path()
    ctx.set_source_rgb(0.14, 0.16, 0.22)
    ctx.fill_preserve()
    ctx.set_source_rgb(*ink)
    ctx.set_line_width(3.0)
    ctx.stroke()


def render_challenge_background(
    setting: str,
    out_w: int,
    out_h: int,
    local_t: float,
    cfg: dict[str, Any] | None = None,
) -> Image.Image:
    """Render Challenge procedural vector background (cached static + animated water/fire/rays)."""
    st = str(setting or "beach").strip().lower()
    if st not in SUPPORTED_CHALLENGE_BACKGROUNDS:
        st = "beach"
    c = cfg or {}

    if st == "sunburst":
        c1 = _rgb01(c.get("color1"), (0.10, 0.18, 0.34))
        c2 = _rgb01(c.get("color2"), (0.14, 0.26, 0.46))
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
        ctx = cairo.Context(surf)
        _draw_sunburst(ctx, out_w, out_h, c1, c2, local_t * 0.22, rays=int(c.get("rays", 18)))
        return style_lib.surface_to_pil(surf)

    ckey = (st, out_w, out_h, str(c.get("accent", "")))
    base = _BG_STATIC_CACHE.get(ckey)
    if base is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
        ctx = cairo.Context(surf)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.scale(out_w / 1920.0, out_h / 1080.0)
        ink = (0.08, 0.10, 0.13)

        if st == "beach":
            # Bright tropical sky + sun + distant island + ocean + golden sand + palm trees
            pat = cairo.LinearGradient(0, 0, 0, 620)
            pat.add_color_stop_rgb(0.0, 0.24, 0.68, 0.94)
            pat.add_color_stop_rgb(1.0, 0.72, 0.90, 0.98)
            ctx.set_source(pat)
            ctx.rectangle(0, 0, 1920, 620)
            ctx.fill()
            ctx.arc(1540, 175, 76, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.99, 0.86, 0.36)
            ctx.fill()
            # Ocean
            ctx.set_source_rgb(0.14, 0.56, 0.82)
            ctx.rectangle(0, 500, 1920, 200)
            ctx.fill()
            # Sand shore
            ctx.move_to(0, 660)
            ctx.curve_to(640, 615, 1280, 695, 1920, 650)
            ctx.line_to(1920, 1080)
            ctx.line_to(0, 1080)
            ctx.close_path()
            ctx.set_source_rgb(0.95, 0.83, 0.56)
            ctx.fill_preserve()
            ctx.set_source_rgb(0.98, 0.96, 0.90)
            ctx.set_line_width(14.0)
            ctx.stroke()
            # Two palm trees framing edges
            for px_t, lean in ((155, 45), (1760, -55)):
                ctx.move_to(px_t, 760)
                ctx.curve_to(px_t + lean * 0.4, 520, px_t + lean * 0.8, 340, px_t + lean, 240)
                ctx.set_source_rgb(*ink)
                ctx.set_line_width(30.0)
                ctx.stroke()
                ctx.move_to(px_t, 760)
                ctx.curve_to(px_t + lean * 0.4, 520, px_t + lean * 0.8, 340, px_t + lean, 240)
                ctx.set_source_rgb(0.56, 0.38, 0.24)
                ctx.set_line_width(22.0)
                ctx.stroke()
                tx, ty = px_t + lean, 240
                for ang_f in (-2.4, -1.6, -0.8, 0.1, 0.9):
                    ctx.save()
                    ctx.translate(tx, ty)
                    ctx.rotate(ang_f)
                    ctx.scale(92.0, 22.0)
                    ctx.arc(0.55, 0, 0.55, 0, 2.0 * math.pi)
                    ctx.restore()
                    ctx.set_source_rgb(0.24, 0.66, 0.36)
                    ctx.fill_preserve()
                    ctx.set_source_rgb(*ink)
                    ctx.set_line_width(3.2)
                    ctx.stroke()

        elif st == "forest":
            # Sunlit forest: soft green-gold sky, layered tree silhouettes, mossy grass floor
            ctx.set_source_rgb(0.66, 0.86, 0.76)
            ctx.rectangle(0, 0, 1920, 740)
            ctx.fill()
            # Distant trees
            for tx_b in range(80, 1920, 175):
                ctx.rectangle(tx_b - 18, 280, 36, 460)
                ctx.set_source_rgb(0.32, 0.46, 0.38)
                ctx.fill()
                ctx.arc(tx_b, 260, 115, 0, 2.0 * math.pi)
                ctx.set_source_rgb(0.26, 0.52, 0.38)
                ctx.fill()
            # Grass ground
            ctx.set_source_rgb(0.38, 0.64, 0.36)
            ctx.rectangle(0, 680, 1920, 400)
            ctx.fill()
            ctx.move_to(0, 680)
            ctx.line_to(1920, 680)
            ctx.set_source_rgb(*ink)
            ctx.set_line_width(4.0)
            ctx.stroke()
            # Foreground hero trees on left & right
            for tx_f in (170, 1750):
                ctx.rectangle(tx_f - 28, 260, 56, 520)
                ctx.set_source_rgb(0.46, 0.31, 0.20)
                ctx.fill_preserve()
                ctx.set_source_rgb(*ink)
                ctx.set_line_width(4.5)
                ctx.stroke()
                for ox_c, oy_c, r_c, col_c in ((-45, 220, 88, (0.20, 0.54, 0.34)), (45, 225, 84, (0.22, 0.58, 0.36)), (0, 155, 102, (0.26, 0.64, 0.40))):
                    ctx.arc(tx_f + ox_c, oy_c, r_c, 0, 2.0 * math.pi)
                    ctx.set_source_rgb(*col_c)
                    ctx.fill_preserve()
                    ctx.set_source_rgb(*ink)
                    ctx.set_line_width(4.0)
                    ctx.stroke()

        elif st == "cave":
            # Rocky cavern with stalactites, glowing blue crystals & rocky floor
            ctx.set_source_rgb(0.11, 0.12, 0.17)
            ctx.paint()
            # Cave back arch light
            ctx.arc(960, 560, 430, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.16, 0.20, 0.28)
            ctx.fill()
            # Ceiling stalactites
            ctx.move_to(0, 0)
            for sx_c, sy_c in ((0, 190), (190, 260), (340, 120), (540, 290), (760, 140), (960, 220), (1180, 130), (1390, 280), (1600, 140), (1780, 250), (1920, 180)):
                ctx.line_to(sx_c, sy_c)
            ctx.line_to(1920, 0)
            ctx.close_path()
            ctx.set_source_rgb(0.20, 0.22, 0.28)
            ctx.fill_preserve()
            ctx.set_source_rgb(*ink)
            ctx.set_line_width(4.5)
            ctx.stroke()
            # Rocky floor
            ctx.set_source_rgb(0.24, 0.25, 0.30)
            ctx.rectangle(0, 740, 1920, 340)
            ctx.fill()
            # Glowing crystals
            for cx_cr, cy_cr, h_cr in ((230, 770, 130), (1660, 760, 145), (1560, 780, 90)):
                ctx.move_to(cx_cr - 26, cy_cr)
                ctx.line_to(cx_cr - 8, cy_cr - h_cr)
                ctx.line_to(cx_cr + 16, cy_cr - h_cr * 0.85)
                ctx.line_to(cx_cr + 30, cy_cr)
                ctx.close_path()
                ctx.set_source_rgb(0.28, 0.82, 0.96)
                ctx.fill_preserve()
                ctx.set_source_rgb(*ink)
                ctx.set_line_width(3.6)
                ctx.stroke()

        elif st == "tent":
            # Daytime mountain campsite with pitched tents
            ctx.set_source_rgb(0.56, 0.82, 0.96)
            ctx.rectangle(0, 0, 1920, 680)
            ctx.fill()
            # Mountains
            ctx.move_to(0, 680)
            for mx, my in ((280, 360), (590, 560), (960, 290), (1380, 540), (1690, 350), (1920, 680)):
                ctx.line_to(mx, my)
            ctx.close_path()
            ctx.set_source_rgb(0.38, 0.50, 0.62)
            ctx.fill_preserve()
            ctx.set_source_rgb(*ink)
            ctx.set_line_width(4.0)
            ctx.stroke()
            # Grass meadow
            ctx.set_source_rgb(0.42, 0.68, 0.38)
            ctx.rectangle(0, 660, 1920, 420)
            ctx.fill()
            _draw_tent_shape(ctx, 470, 750, 460, 310, (0.94, 0.45, 0.24))
            _draw_tent_shape(ctx, 1460, 760, 420, 285, (0.24, 0.66, 0.86))

        elif st == "campfire":
            # Dusk/night campsite with stars, tent silhouette & wooden logs
            ctx.set_source_rgb(0.08, 0.11, 0.20)
            ctx.rectangle(0, 0, 1920, 700)
            ctx.fill()
            for sx_s, sy_s in ((180, 110), (420, 180), (670, 90), (920, 160), (1210, 100), (1490, 175), (1740, 115)):
                ctx.arc(sx_s, sy_s, 4.5, 0, 2.0 * math.pi)
                ctx.set_source_rgb(0.98, 0.94, 0.72)
                ctx.fill()
            ctx.set_source_rgb(0.20, 0.28, 0.24)
            ctx.rectangle(0, 680, 1920, 400)
            ctx.fill()
            _draw_tent_shape(ctx, 360, 730, 360, 240, (0.76, 0.36, 0.24))
            # Firewood logs in center
            ctx.save()
            ctx.translate(960, 825)
            for rot_l in (-0.25, 0.25):
                ctx.save()
                ctx.rotate(rot_l)
                ctx.rectangle(-75, -13, 150, 26)
                ctx.set_source_rgb(0.46, 0.28, 0.18)
                ctx.fill_preserve()
                ctx.set_source_rgb(*ink)
                ctx.set_line_width(3.4)
                ctx.stroke()
                ctx.restore()
            ctx.restore()

        base = style_lib.surface_to_pil(surf)
        _BG_STATIC_CACHE[ckey] = base

    # Animated accents (campfire flames, beach wave foam)
    if st == "campfire":
        out = base.copy()
        surf_a = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
        ctx_a = cairo.Context(surf_a)
        ctx_a.scale(out_w / 1920.0, out_h / 1080.0)
        flick = math.sin(local_t * 9.0) * 14.0
        # Warm glow halo
        ctx_a.arc(960, 780, 260 + flick * 0.6, 0, 2.0 * math.pi)
        ctx_a.set_source_rgba(0.98, 0.62, 0.18, 0.18)
        ctx_a.fill()
        # Outer orange flame
        ctx_a.move_to(900, 815)
        ctx_a.curve_to(895, 725, 935 + flick, 680, 960 + flick * 0.5, 645)
        ctx_a.curve_to(995, 685, 1025, 735, 1020, 815)
        ctx_a.close_path()
        ctx_a.set_source_rgb(0.96, 0.44, 0.14)
        ctx_a.fill_preserve()
        ctx_a.set_source_rgb(0.08, 0.09, 0.12)
        ctx_a.set_line_width(3.5)
        ctx_a.stroke()
        # Inner yellow flame
        ctx_a.move_to(926, 812)
        ctx_a.curve_to(925, 755, 950 - flick * 0.4, 720, 960 - flick * 0.3, 695)
        ctx_a.curve_to(980, 725, 995, 760, 994, 812)
        ctx_a.close_path()
        ctx_a.set_source_rgb(0.99, 0.84, 0.24)
        ctx_a.fill()
        out.alpha_composite(style_lib.surface_to_pil(surf_a))
        return out

    return base.copy()

