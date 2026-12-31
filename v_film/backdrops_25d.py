"""Rich 2.5D Cinematic Vector Backdrops for 'style': 'film' (cafe, bedroom, street).

Designed strictly for Cinematic Story (2.5D) when `cinematic_25d` is enabled:
- Warm modern architecture (flat roofs, large glass windows, wood/concrete/balconies, foliage)
- Rich atmospheric depth layers (sky/exterior, interior architecture, soft lamp bokeh)
- Cached in RAM by (set_id, time_of_day, out_w, out_h) for 10+ FPS Full HD rendering
- Zero effect on 'story' or 'challenge' styles.
"""

from __future__ import annotations

import math
from typing import Any

import cairo
from PIL import Image

import style as style_lib

_BACKDROP_CACHE: dict[tuple[str, str, int, int], Image.Image] = {}

_INK = (0.11, 0.12, 0.16)


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = max(0.0, min(r, w * 0.5, h * 0.5))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi * 0.5, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi * 0.5)
    ctx.arc(x + r, y + h - r, r, math.pi * 0.5, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    ctx.close_path()


def _soft_glow(ctx: cairo.Context, cx: float, cy: float, r: float, rgb: tuple[float, float, float], alpha: float) -> None:
    pat = cairo.RadialGradient(cx, cy, r * 0.06, cx, cy, r)
    pat.add_color_stop_rgba(0.0, rgb[0], rgb[1], rgb[2], alpha)
    pat.add_color_stop_rgba(0.45, rgb[0], rgb[1], rgb[2], alpha * 0.42)
    pat.add_color_stop_rgba(1.0, rgb[0], rgb[1], rgb[2], 0.0)
    ctx.set_source(pat)
    ctx.arc(cx, cy, r, 0.0, 2.0 * math.pi)
    ctx.fill()


def _draw_cafe_backdrop(ctx: cairo.Context, w: int, h: int, tod: str) -> None:
    horizon_y = h * 0.72
    lw = max(2.2, w * 0.0018)

    # 1. Warm plaster upper wall + wood wainscoting lower wall
    wall_grad = cairo.LinearGradient(0, 0, 0, horizon_y)
    if tod == "night":
        wall_grad.add_color_stop_rgb(0.0, 0.25, 0.22, 0.21)
        wall_grad.add_color_stop_rgb(1.0, 0.34, 0.29, 0.26)
    else:
        wall_grad.add_color_stop_rgb(0.0, 0.80, 0.74, 0.67)
        wall_grad.add_color_stop_rgb(1.0, 0.72, 0.64, 0.56)
    ctx.set_source(wall_grad)
    ctx.rectangle(0, 0, w, horizon_y)
    ctx.fill()

    # Wainscoting wood paneling along lower wall
    wain_y = h * 0.54
    ctx.set_source_rgb(0.46, 0.33, 0.23)
    ctx.rectangle(0, wain_y, w, horizon_y - wain_y)
    ctx.fill()
    ctx.set_source_rgb(0.36, 0.25, 0.17)
    ctx.rectangle(0, wain_y, w, h * 0.016)
    ctx.fill()
    ctx.set_source_rgba(0.18, 0.12, 0.08, 0.35)
    ctx.set_line_width(lw * 0.8)
    for xi in range(0, w, max(48, w // 22)):
        ctx.move_to(xi, wain_y + h * 0.016)
        ctx.line_to(xi, horizon_y)
        ctx.stroke()

    # Wooden ceiling beams
    ctx.set_source_rgb(0.33, 0.23, 0.16)
    ctx.rectangle(0, 0, w, h * 0.055)
    ctx.fill()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(lw)
    ctx.move_to(0, h * 0.055)
    ctx.line_to(w, h * 0.055)
    ctx.stroke()

    # 2. Large modern black-framed cafe window (left-center) looking out at soft afternoon street & trees
    wx, wy, ww, wh = w * 0.08, h * 0.11, w * 0.48, h * 0.46
    sky_g = cairo.LinearGradient(wx, wy, wx, wy + wh)
    if tod == "night":
        sky_g.add_color_stop_rgb(0.0, 0.11, 0.15, 0.24)
        sky_g.add_color_stop_rgb(1.0, 0.22, 0.24, 0.34)
    else:
        sky_g.add_color_stop_rgb(0.0, 0.56, 0.72, 0.84)
        sky_g.add_color_stop_rgb(0.65, 0.84, 0.78, 0.68)
        sky_g.add_color_stop_rgb(1.0, 0.92, 0.80, 0.64)
    ctx.save()
    _rounded_rect(ctx, wx, wy, ww, wh, 8.0)
    ctx.clip()
    ctx.set_source(sky_g)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.fill()
    # Distant modern flat-roof buildings outside window
    for bx, bw, bh, bcol in (
        (wx + ww * 0.04, ww * 0.20, wh * 0.62, (0.46, 0.52, 0.58)),
        (wx + ww * 0.27, ww * 0.24, wh * 0.74, (0.54, 0.56, 0.60)),
        (wx + ww * 0.54, ww * 0.22, wh * 0.58, (0.48, 0.54, 0.59)),
        (wx + ww * 0.78, ww * 0.20, wh * 0.68, (0.52, 0.52, 0.56)),
    ):
        ctx.set_source_rgb(*bcol)
        ctx.rectangle(bx, wy + wh - bh, bw, bh)
        ctx.fill()
    # Soft sunlit foliage silhouettes outside window
    for tx, ty, tr in ((wx + ww * 0.16, wy + wh * 0.84, ww * 0.11), (wx + ww * 0.82, wy + wh * 0.80, ww * 0.13)):
        ctx.set_source_rgb(0.32, 0.48, 0.36)
        ctx.arc(tx, ty, tr, 0, 2 * math.pi)
        ctx.fill()
    # Warm sun glare diagonal through glass
    ctx.set_source_rgba(1.0, 0.93, 0.76, 0.18)
    ctx.move_to(wx + ww * 0.10, wy)
    ctx.line_to(wx + ww * 0.36, wy)
    ctx.line_to(wx + ww * 0.18, wy + wh)
    ctx.line_to(wx - ww * 0.06, wy + wh)
    ctx.close_path()
    ctx.fill()
    ctx.restore()

    # Window black steel mullions & frame
    ctx.set_source_rgb(0.16, 0.18, 0.22)
    ctx.set_line_width(lw * 3.0)
    _rounded_rect(ctx, wx, wy, ww, wh, 8.0)
    ctx.stroke()
    ctx.set_line_width(lw * 1.8)
    for frac in (0.33, 0.67):
        ctx.move_to(wx + ww * frac, wy)
        ctx.line_to(wx + ww * frac, wy + wh)
        ctx.stroke()
    ctx.move_to(wx, wy + wh * 0.58)
    ctx.line_to(wx + ww, wy + wh * 0.58)
    ctx.stroke()

    # 3. Right side: chalkboard coffee menu + wooden bar shelf with cups & plants
    mx, my, mw, mh = w * 0.63, h * 0.13, w * 0.26, h * 0.24
    ctx.set_source_rgb(0.18, 0.21, 0.23)
    _rounded_rect(ctx, mx, my, mw, mh, 10.0)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.45, 0.31, 0.20)
    ctx.set_line_width(lw * 2.6)
    ctx.stroke()
    # Chalk menu lines (stylized clean bars)
    ctx.set_source_rgba(0.95, 0.91, 0.80, 0.65)
    ctx.set_line_width(lw * 1.4)
    for li in range(4):
        ly = my + mh * (0.24 + li * 0.19)
        ctx.move_to(mx + mw * 0.10, ly)
        ctx.line_to(mx + mw * (0.52 + (li % 2) * 0.12), ly)
        ctx.move_to(mx + mw * 0.78, ly)
        ctx.line_to(mx + mw * 0.90, ly)
        ctx.stroke()

    # Wooden floating shelf with jars & espresso cups
    sy = h * 0.44
    ctx.set_source_rgb(0.48, 0.33, 0.22)
    ctx.rectangle(w * 0.61, sy, w * 0.31, h * 0.022)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(lw)
    ctx.stroke()
    for bi, bcol in enumerate(((0.86, 0.82, 0.74), (0.72, 0.46, 0.34), (0.40, 0.56, 0.46), (0.88, 0.76, 0.52))):
        bx = w * (0.64 + bi * 0.065)
        bh = h * (0.065 + (bi % 2) * 0.02)
        ctx.set_source_rgb(*bcol)
        _rounded_rect(ctx, bx, sy - bh, w * 0.036, bh, 5.0)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(lw * 0.9)
        ctx.stroke()

    # 4. Warm hardwood floor with subtle sunlit pool
    floor_g = cairo.LinearGradient(0, horizon_y, 0, h)
    floor_g.add_color_stop_rgb(0.0, 0.56, 0.43, 0.32)
    floor_g.add_color_stop_rgb(1.0, 0.42, 0.31, 0.22)
    ctx.set_source(floor_g)
    ctx.rectangle(0, horizon_y, w, h - horizon_y)
    ctx.fill()
    ctx.set_source_rgba(0.18, 0.12, 0.08, 0.25)
    ctx.set_line_width(lw)
    for fi in range(1, 6):
        fy = horizon_y + (h - horizon_y) * (fi / 6.0)
        ctx.move_to(0, fy)
        ctx.line_to(w, fy)
        ctx.stroke()
    # Warm sunlight wash on floor from window + subtle vertical wood plank joints
    ctx.set_source_rgba(0.18, 0.12, 0.08, 0.18)
    ctx.set_line_width(lw * 0.85)
    for fi in range(6):
        fy0 = horizon_y + (h - horizon_y) * (fi / 6.0)
        fy1 = horizon_y + (h - horizon_y) * ((fi + 1) / 6.0)
        offset = (fi % 2) * (w * 0.07)
        for xi in range(1, 9):
            px = xi * (w * 0.125) + offset
            if 0 < px < w:
                ctx.move_to(px, fy0)
                ctx.line_to(px, fy1)
                ctx.stroke()
    # Soft diagonal warm light beam from window across cafe interior
    beam_g = cairo.LinearGradient(wx + ww * 0.2, wy, wx + ww * 0.8, h)
    beam_g.add_color_stop_rgba(0.0, 1.0, 0.90, 0.68, 0.14 if tod != "night" else 0.06)
    beam_g.add_color_stop_rgba(1.0, 1.0, 0.84, 0.58, 0.0)
    ctx.set_source(beam_g)
    ctx.move_to(wx + ww * 0.08, wy)
    ctx.line_to(wx + ww * 0.92, wy)
    ctx.line_to(wx + ww * 1.18, h)
    ctx.line_to(wx + ww * 0.16, h)
    ctx.close_path()
    ctx.fill()
    # Framed cozy cafe art print between window and menu board
    ax, ay, aw, ah = w * 0.575, h * 0.16, w * 0.042, h * 0.14
    ctx.set_source_rgb(0.92, 0.88, 0.80)
    _rounded_rect(ctx, ax, ay, aw, ah, 4.0)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.28, 0.20, 0.14)
    ctx.set_line_width(lw * 1.5)
    ctx.stroke()
    ctx.set_source_rgb(0.76, 0.44, 0.30)
    ctx.arc(ax + aw * 0.5, ay + ah * 0.45, aw * 0.26, 0, 2 * math.pi)
    ctx.fill()

    # 5. Hanging warm Edison pendant lamps with soft golden glow halos
    for lx, cord_h in ((w * 0.28, h * 0.15), (w * 0.54, h * 0.18), (w * 0.80, h * 0.14)):
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(lw * 1.1)
        ctx.move_to(lx, h * 0.055)
        ctx.line_to(lx, cord_h)
        ctx.stroke()
        _soft_glow(ctx, lx, cord_h + h * 0.035, h * 0.16, (1.0, 0.84, 0.52), 0.36)
        ctx.set_source_rgb(0.20, 0.22, 0.26)
        ctx.move_to(lx - w * 0.022, cord_h + h * 0.03)
        ctx.line_to(lx + w * 0.022, cord_h + h * 0.03)
        ctx.line_to(lx + w * 0.010, cord_h)
        ctx.line_to(lx - w * 0.010, cord_h)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(lw)
        ctx.stroke()
        ctx.set_source_rgb(1.0, 0.92, 0.68)
        ctx.arc(lx, cord_h + h * 0.036, h * 0.012, 0, 2 * math.pi)
        ctx.fill()


def _draw_bedroom_backdrop(ctx: cairo.Context, w: int, h: int, tod: str) -> None:
    horizon_y = h * 0.72
    lw = max(2.2, w * 0.0018)
    is_night = tod != "day"

    # 1. Moody modern apartment wall (deep slate-navy at night, warm taupe by day)
    wg = cairo.LinearGradient(0, 0, 0, horizon_y)
    if is_night:
        wg.add_color_stop_rgb(0.0, 0.16, 0.20, 0.28)
        wg.add_color_stop_rgb(1.0, 0.22, 0.26, 0.35)
    else:
        wg.add_color_stop_rgb(0.0, 0.72, 0.74, 0.76)
        wg.add_color_stop_rgb(1.0, 0.66, 0.68, 0.70)
    ctx.set_source(wg)
    ctx.rectangle(0, 0, w, horizon_y)
    ctx.fill()

    # Subtle baseboard
    ctx.set_source_rgb(0.14, 0.17, 0.23) if is_night else ctx.set_source_rgb(0.54, 0.52, 0.50)
    ctx.rectangle(0, horizon_y - h * 0.028, w, h * 0.028)
    ctx.fill()

    # 2. Large modern night apartment window (center-left) with city skyline & warm bokeh lights
    wx, wy, ww, wh = w * 0.14, h * 0.10, w * 0.38, h * 0.44
    ctx.save()
    _rounded_rect(ctx, wx, wy, ww, wh, 6.0)
    ctx.clip()
    sg = cairo.LinearGradient(wx, wy, wx, wy + wh)
    if is_night:
        sg.add_color_stop_rgb(0.0, 0.06, 0.09, 0.18)
        sg.add_color_stop_rgb(1.0, 0.14, 0.20, 0.34)
    else:
        sg.add_color_stop_rgb(0.0, 0.50, 0.70, 0.86)
        sg.add_color_stop_rgb(1.0, 0.84, 0.82, 0.74)
    ctx.set_source(sg)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.fill()
    if is_night:
        # Crescent moon glow
        _soft_glow(ctx, wx + ww * 0.78, wy + wh * 0.24, wh * 0.22, (0.85, 0.90, 1.0), 0.32)
        ctx.set_source_rgb(0.95, 0.96, 0.88)
        ctx.arc(wx + ww * 0.78, wy + wh * 0.24, wh * 0.055, 0, 2 * math.pi)
        ctx.fill()
    # Modern flat-roof city skyline outside
    for bx, bw, bh in (
        (wx + ww * 0.02, ww * 0.20, wh * 0.56),
        (wx + ww * 0.24, ww * 0.22, wh * 0.70),
        (wx + ww * 0.48, ww * 0.24, wh * 0.52),
        (wx + ww * 0.74, ww * 0.24, wh * 0.64),
    ):
        ctx.set_source_rgb(0.10, 0.13, 0.20) if is_night else ctx.set_source_rgb(0.46, 0.52, 0.60)
        ctx.rectangle(bx, wy + wh - bh, bw, bh)
        ctx.fill()
        if is_night:
            # Tiny glowing apartment windows
            for r_i in range(4):
                for c_i in range(3):
                    if (r_i + c_i) % 2 == 0:
                        ctx.set_source_rgba(1.0, 0.86, 0.54, 0.72)
                        ctx.rectangle(bx + bw * (0.16 + c_i * 0.28), wy + wh - bh + bh * (0.16 + r_i * 0.20), bw * 0.16, bh * 0.09)
                        ctx.fill()
    ctx.restore()

    # Window frame & curtains
    ctx.set_source_rgb(0.12, 0.14, 0.18)
    ctx.set_line_width(lw * 2.8)
    _rounded_rect(ctx, wx, wy, ww, wh, 6.0)
    ctx.stroke()
    ctx.set_line_width(lw * 1.6)
    ctx.move_to(wx + ww * 0.5, wy)
    ctx.line_to(wx + ww * 0.5, wy + wh)
    ctx.stroke()
    # Soft side curtains
    for cx0 in (wx - w * 0.02, wx + ww - w * 0.045):
        ctx.set_source_rgb(0.26, 0.30, 0.40) if is_night else ctx.set_source_rgb(0.48, 0.54, 0.62)
        _rounded_rect(ctx, cx0, wy - h * 0.02, w * 0.065, wh + h * 0.08, 6.0)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(lw)
        ctx.stroke()

    # 3. Right wall: modern shelf with books + framed minimalist art + warm desk lamp glow
    ctx.set_source_rgb(0.36, 0.26, 0.19)
    ctx.rectangle(w * 0.60, h * 0.25, w * 0.26, h * 0.022)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(lw)
    ctx.stroke()
    for bi, bcol in enumerate(((0.68, 0.36, 0.32), (0.34, 0.52, 0.64), (0.78, 0.64, 0.36), (0.42, 0.56, 0.44))):
        ctx.set_source_rgb(*bcol)
        ctx.rectangle(w * (0.62 + bi * 0.032), h * 0.16, w * 0.024, h * 0.09)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(lw * 0.85)
        ctx.stroke()

    # Soft cool moonlight / daylight shaft falling from bedroom window onto floor
    moon_g = cairo.LinearGradient(wx + ww * 0.3, wy, wx + ww * 0.85, h)
    if is_night:
        moon_g.add_color_stop_rgba(0.0, 0.62, 0.76, 0.98, 0.13)
        moon_g.add_color_stop_rgba(1.0, 0.42, 0.56, 0.82, 0.0)
    else:
        moon_g.add_color_stop_rgba(0.0, 1.0, 0.94, 0.78, 0.16)
        moon_g.add_color_stop_rgba(1.0, 1.0, 0.90, 0.70, 0.0)
    ctx.set_source(moon_g)
    ctx.move_to(wx + ww * 0.08, wy)
    ctx.line_to(wx + ww * 0.95, wy)
    ctx.line_to(wx + ww * 1.25, h)
    ctx.line_to(wx + ww * 0.18, h)
    ctx.close_path()
    ctx.fill()

    # Framed minimalist night art poster on right wall beside shelf
    px_a, py_a, pw_a, ph_a = w * 0.885, h * 0.16, w * 0.075, h * 0.18
    ctx.set_source_rgb(0.28, 0.32, 0.42) if is_night else ctx.set_source_rgb(0.86, 0.84, 0.80)
    _rounded_rect(ctx, px_a, py_a, pw_a, ph_a, 5.0)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(lw * 1.4)
    ctx.stroke()
    ctx.set_source_rgb(0.88, 0.74, 0.42)
    ctx.arc(px_a + pw_a * 0.5, py_a + ph_a * 0.42, pw_a * 0.22, 0, 2 * math.pi)
    ctx.fill()

    # Warm amber desk-lamp glow pool on right side (where Hero discovers the contract!)
    _soft_glow(ctx, w * 0.76, h * 0.52, h * 0.38, (1.0, 0.78, 0.42), 0.42)

    # 4. Hardwood bedroom floor + cozy rug
    fg = cairo.LinearGradient(0, horizon_y, 0, h)
    if is_night:
        fg.add_color_stop_rgb(0.0, 0.24, 0.20, 0.18)
        fg.add_color_stop_rgb(1.0, 0.16, 0.13, 0.12)
    else:
        fg.add_color_stop_rgb(0.0, 0.58, 0.46, 0.36)
        fg.add_color_stop_rgb(1.0, 0.46, 0.36, 0.28)
    ctx.set_source(fg)
    ctx.rectangle(0, horizon_y, w, h - horizon_y)
    ctx.fill()
    # Rug
    ctx.set_source_rgb(0.28, 0.36, 0.42) if is_night else ctx.set_source_rgb(0.46, 0.56, 0.60)
    _rounded_rect(ctx, w * 0.18, horizon_y + h * 0.04, w * 0.56, h * 0.17, 16.0)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(lw)
    ctx.stroke()


def _draw_street_backdrop(ctx: cairo.Context, w: int, h: int, tod: str) -> None:
    horizon_y = h * 0.74
    lw = max(2.2, w * 0.0018)
    is_night = tod == "night"

    # 1. Atmospheric dusk / golden-hour / night sky
    sg = cairo.LinearGradient(0, 0, 0, horizon_y)
    if is_night:
        sg.add_color_stop_rgb(0.0, 0.07, 0.10, 0.18)
        sg.add_color_stop_rgb(1.0, 0.16, 0.21, 0.32)
    else:
        # Warm golden-hour dusk sky (soft, not harsh white)
        sg.add_color_stop_rgb(0.0, 0.28, 0.38, 0.54)
        sg.add_color_stop_rgb(0.55, 0.62, 0.52, 0.50)
        sg.add_color_stop_rgb(1.0, 0.86, 0.66, 0.48)
    ctx.set_source(sg)
    ctx.rectangle(0, 0, w, horizon_y)
    ctx.fill()

    # Distant modern skyline silhouettes
    for bx, bw, bh in (
        (0.0, 0.14, 0.42), (0.12, 0.18, 0.52), (0.28, 0.16, 0.38),
        (0.46, 0.20, 0.56), (0.64, 0.18, 0.45), (0.80, 0.22, 0.50),
    ):
        ctx.set_source_rgb(0.18, 0.22, 0.30) if not is_night else ctx.set_source_rgb(0.09, 0.12, 0.20)
        ctx.rectangle(w * bx, horizon_y - h * bh, w * bw, h * bh)
        ctx.fill()

    # 2. Modern flat-roof foreground street buildings (concrete, wood, large glass storefronts, balconies — NO triangle roofs!)
    buildings = [
        (0.00, 0.30, 0.54, (0.34, 0.38, 0.44), (0.98, 0.82, 0.54)),
        (0.32, 0.34, 0.48, (0.44, 0.36, 0.31), (0.96, 0.80, 0.50)),
        (0.68, 0.32, 0.58, (0.30, 0.36, 0.42), (0.94, 0.84, 0.58)),
    ]
    for bx_f, bw_f, bh_f, facade_col, glow_col in buildings:
        bx, bw, bh = w * bx_f, w * bw_f, h * bh_f
        by = horizon_y - bh
        ctx.set_source_rgb(*facade_col)
        ctx.rectangle(bx, by, bw, bh)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(lw * 1.2)
        ctx.stroke()
        # Roof parapet coping
        ctx.set_source_rgb(facade_col[0] * 0.78, facade_col[1] * 0.78, facade_col[2] * 0.78)
        ctx.rectangle(bx - 4, by, bw + 8, h * 0.022)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.stroke()
        # Upper modern balcony & glass windows
        for wi in range(2):
            gx = bx + bw * (0.12 + wi * 0.44)
            gy = by + bh * 0.16
            gw, gh = bw * 0.34, bh * 0.24
            ctx.set_source_rgb(0.20, 0.28, 0.36)
            _rounded_rect(ctx, gx, gy, gw, gh, 4.0)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(lw)
            ctx.stroke()
            # Balcony railing
            ctx.set_source_rgb(0.16, 0.18, 0.22)
            ctx.rectangle(gx - 4, gy + gh * 0.65, gw + 8, gh * 0.35)
            ctx.stroke()
        # Ground-floor warm glowing glass storefront
        sx, sy, sw, sh = bx + bw * 0.08, horizon_y - bh * 0.38, bw * 0.84, bh * 0.36
        _soft_glow(ctx, sx + sw * 0.5, sy + sh * 0.5, sw * 0.55, glow_col, 0.26)
        ctx.set_source_rgba(glow_col[0], glow_col[1], glow_col[2], 0.82)
        _rounded_rect(ctx, sx, sy, sw, sh, 6.0)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(lw * 1.3)
        ctx.stroke()
        # Awning over storefront
        ctx.set_source_rgb(0.56, 0.26, 0.24)
        ctx.rectangle(sx - 6, sy - h * 0.025, sw + 12, h * 0.032)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.stroke()

    # 3. Street trees & low hedges between buildings
    for tx in (w * 0.31, w * 0.67):
        ctx.set_source_rgb(0.30, 0.22, 0.16)
        ctx.rectangle(tx - w * 0.008, horizon_y - h * 0.22, w * 0.016, h * 0.22)
        ctx.fill()
        for ox, oy, r in ((-0.022, -0.22, 0.035), (0.022, -0.22, 0.035), (0.0, -0.26, 0.044)):
            ctx.set_source_rgb(0.24, 0.42, 0.30)
            ctx.arc(tx + w * ox, horizon_y + h * oy, w * r, 0, 2 * math.pi)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(lw)
            ctx.stroke()

    # 4. Warm modern streetlamps with golden bokeh glow
    for lx in (w * 0.18, w * 0.52, w * 0.86):
        ctx.set_source_rgb(0.16, 0.18, 0.22)
        ctx.rectangle(lx - w * 0.005, h * 0.24, w * 0.010, horizon_y - h * 0.24)
        ctx.fill()
        ctx.rectangle(lx - w * 0.026, h * 0.23, w * 0.052, h * 0.020)
        ctx.fill()
        _soft_glow(ctx, lx, h * 0.27, h * 0.22, (1.0, 0.84, 0.50), 0.42)
        ctx.set_source_rgb(1.0, 0.94, 0.72)
        ctx.arc(lx, h * 0.255, h * 0.016, 0, 2 * math.pi)
        ctx.fill()

    # 5. Sidewalk & wet dusk asphalt street with subtle warm reflections
    ctx.set_source_rgb(0.42, 0.41, 0.42) if not is_night else ctx.set_source_rgb(0.24, 0.25, 0.28)
    ctx.rectangle(0, horizon_y, w, h * 0.15)
    ctx.fill()
    ctx.set_source_rgb(0.22, 0.24, 0.28)
    ctx.rectangle(0, horizon_y + h * 0.15, w, h - (horizon_y + h * 0.15))
    ctx.fill()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(lw * 1.4)
    ctx.move_to(0, horizon_y + h * 0.15)
    ctx.line_to(w, horizon_y + h * 0.15)
    ctx.stroke()
    # Soft warm streetlight reflections on sidewalk/asphalt
    for lx in (w * 0.18, w * 0.52, w * 0.86):
        _soft_glow(ctx, lx, horizon_y + h * 0.19, w * 0.08, (1.0, 0.82, 0.46), 0.20)


def render_cinematic_backdrop_25d(
    set_id: str,
    out_w: int,
    out_h: int,
    time_of_day: str = "evening",
) -> Image.Image | None:
    """Return a cached Full HD RGBA 2.5D backdrop for supported Cinematic Story sets (cafe, bedroom, street)."""
    sid = str(set_id or "").strip().lower()
    if sid not in ("cafe", "bedroom", "street"):
        return None
    tod = str(time_of_day or "evening").strip().lower()
    key = (sid, tod, out_w, out_h)
    cached = _BACKDROP_CACHE.get(key)
    if cached is not None:
        return cached

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    if sid == "cafe":
        _draw_cafe_backdrop(ctx, out_w, out_h, tod)
    elif sid == "bedroom":
        _draw_bedroom_backdrop(ctx, out_w, out_h, tod)
    elif sid == "street":
        _draw_street_backdrop(ctx, out_w, out_h, tod)

    img = style_lib.surface_to_pil(surf)
    _BACKDROP_CACHE[key] = img
    return img

