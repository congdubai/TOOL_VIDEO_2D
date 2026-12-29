"""V4 Full-Bleed Multi-Layer 2D Cartoon Environments (Eye-level cinematic framing, zero miniature islands)."""

from __future__ import annotations

import math
from typing import Any

import cairo
import numpy as np
from PIL import Image

import style as style_lib
from v_challenge.art_assets import (
    draw_pro_bush,
    draw_pro_campfire,
    draw_pro_coconuts,
    draw_pro_firewood_pile,
    draw_pro_fish,
    draw_pro_palm_tree,
    draw_pro_rock,
    draw_pro_tent,
)
from v_challenge.chibi_crowd import render_chibi_sprite

SUPPORTED_V4_ENVIRONMENTS: tuple[str, ...] = (
    "beach_wide",
    "jungle",
    "cave_interior",
    "campsite",
    "beach_storm",
    "fish_tug_closeup",
    "reaction_closeup",
)


def _eval_camera_25d(scene: dict[str, Any], local_t: float, scene_dur: float) -> tuple[float, float, float, float, float]:
    """Evaluate 2.5D parallax camera (pan_x, pan_y, zoom, pivot_x, pivot_y) in 1920x1080 space."""
    cam = scene.get("camera_25d")
    if not isinstance(cam, dict):
        return (0.0, 0.0, 1.0, 960.0, 540.0)
    u = max(0.0, min(1.0, local_t / max(0.01, scene_dur)))
    # Smooth ease-in-out cubic
    ue = u * u * (3.0 - 2.0 * u)
    px_rng = cam.get("pan_x") or [0.0, 0.0]
    py_rng = cam.get("pan_y") or [0.0, 0.0]
    zm_rng = cam.get("zoom") or [1.0, 1.0]
    piv = cam.get("pivot") or [0.5, 0.65]
    pan_x = float(px_rng[0]) + (float(px_rng[1]) - float(px_rng[0])) * ue if isinstance(px_rng, (list, tuple)) else float(px_rng)
    pan_y = float(py_rng[0]) + (float(py_rng[1]) - float(py_rng[0])) * ue if isinstance(py_rng, (list, tuple)) else float(py_rng)
    zoom = float(zm_rng[0]) + (float(zm_rng[1]) - float(zm_rng[0])) * ue if isinstance(zm_rng, (list, tuple)) else float(zm_rng)
    shake = float(cam.get("shake", 0.0))
    if shake > 0.0:
        pan_x += math.sin(local_t * 47.0) * shake
        pan_y += math.cos(local_t * 53.0) * shake * 0.7
    return (pan_x, pan_y, zoom, float(piv[0]) * 1920.0, float(piv[1]) * 1080.0)


def _apply_parallax_ctx(
    ctx: cairo.Context,
    cam: tuple[float, float, float, float, float],
    pan_mult: float,
    zoom_mult: float,
) -> None:
    """Apply 2.5D depth-plane transform around pivot in 1920x1080 coordinates."""
    pan_x, pan_y, zoom, piv_x, piv_y = cam
    z_eff = 1.0 + (zoom - 1.0) * zoom_mult
    if abs(pan_x * pan_mult) < 1e-3 and abs(pan_y * pan_mult) < 1e-3 and abs(z_eff - 1.0) < 1e-4:
        return
    ctx.translate(piv_x + pan_x * pan_mult, piv_y + pan_y * pan_mult)
    ctx.scale(z_eff, z_eff)
    ctx.translate(-piv_x, -piv_y)


def _draw_comic_speed_lines(ctx: cairo.Context, w: float, h: float, t: float, cx: float = 960.0, cy: float = 540.0, color: tuple[float, float, float] = (1.0, 1.0, 1.0), alpha: float = 0.34, count: int = 36) -> None:
    """Crisp anime/cartoon radial speed lines framing high-energy action."""
    ctx.save()
    ctx.set_source_rgba(color[0], color[1], color[2], alpha)
    rad_out = math.hypot(w, h) * 0.72
    for i in range(count):
        ang = (i / count) * 2.0 * math.pi + math.sin(t * 14.0 + i * 1.7) * 0.018
        r_in = 340.0 + ((i * 73 + int(t * 18) * 19) % 210)
        half_w = 0.012 + (i % 3) * 0.005
        ctx.new_path()
        ctx.move_to(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in)
        ctx.line_to(cx + math.cos(ang - half_w) * rad_out, cy + math.sin(ang - half_w) * rad_out)
        ctx.line_to(cx + math.cos(ang + half_w) * rad_out, cy + math.sin(ang + half_w) * rad_out)
        ctx.close_path()
        ctx.fill()
    ctx.restore()


def _draw_dust_puff(ctx: cairo.Context, x: float, y: float, sc: float, t: float, phase: float = 0.0) -> None:
    """Cartoon comic dust puff (for running feet / falling / tug-of-war struggle)."""
    pulse = 0.85 + 0.25 * math.sin(t * 9.0 + phase)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(sc * pulse, sc * pulse)
    for dx, dy, r in ((-18, 4, 15), (0, -6, 19), (20, 4, 14), (8, 8, 12)):
        ctx.arc(dx, dy, r, 0, 2.0 * math.pi)
        ctx.set_source_rgba(0.96, 0.93, 0.84, 0.86)
        ctx.fill()
    ctx.restore()

_INK = (0.10, 0.11, 0.15)
_SPR_CAIRO_CACHE: dict[int, cairo.ImageSurface] = {}


def _pil_to_cairo(im: Image.Image) -> cairo.ImageSurface:
    key = id(im)
    c = _SPR_CAIRO_CACHE.get(key)
    if c is not None:
        return c
    rgba = im if im.mode == "RGBA" else im.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.uint8)
    a = arr[:, :, 3].astype(np.uint16)
    bgra = np.empty_like(arr)
    bgra[:, :, 0] = ((arr[:, :, 2].astype(np.uint16) * a + 127) // 255).astype(np.uint8)
    bgra[:, :, 1] = ((arr[:, :, 1].astype(np.uint16) * a + 127) // 255).astype(np.uint8)
    bgra[:, :, 2] = ((arr[:, :, 0].astype(np.uint16) * a + 127) // 255).astype(np.uint8)
    bgra[:, :, 3] = arr[:, :, 3]
    surf = cairo.ImageSurface.create_for_data(bytearray(bgra.tobytes()), cairo.FORMAT_ARGB32, rgba.width, rgba.height)
    if len(_SPR_CAIRO_CACHE) > 512:
        _SPR_CAIRO_CACHE.clear()
    _SPR_CAIRO_CACHE[key] = surf
    return surf


def _draw_fluffy_cloud(ctx: cairo.Context, x: float, y: float, sc: float, rgb: tuple[float, float, float], alpha: float = 0.92) -> None:
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(sc, sc)
    ctx.new_path()
    ctx.move_to(-84, 14)
    ctx.curve_to(-96, -12, -62, -32, -40, -18)
    ctx.curve_to(-32, -52, 24, -56, 38, -22)
    ctx.curve_to(64, -34, 96, -10, 84, 14)
    ctx.close_path()
    ctx.set_source_rgba(rgb[0], rgb[1], rgb[2], alpha)
    ctx.fill()
    ctx.restore()


def _draw_distant_headland(ctx: cairo.Context, w: float, hor_y: float, storm: bool = False, sunset: bool = False) -> None:
    """Far misty coastal mountains & headlands stretching along horizon."""
    col1 = (0.16, 0.22, 0.30) if storm else ((0.46, 0.34, 0.44) if sunset else (0.34, 0.62, 0.78))
    col2 = (0.12, 0.17, 0.24) if storm else ((0.36, 0.28, 0.38) if sunset else (0.24, 0.52, 0.68))
    # Far mountain chain
    ctx.new_path()
    ctx.move_to(-20, hor_y)
    ctx.curve_to(w * 0.08, hor_y - 95, w * 0.18, hor_y - 115, w * 0.30, hor_y - 32)
    ctx.curve_to(w * 0.38, hor_y - 68, w * 0.48, hor_y - 45, w * 0.56, hor_y)
    ctx.close_path()
    ctx.set_source_rgba(col1[0], col1[1], col1[2], 0.65)
    ctx.fill()
    # Right distant coastal headland
    ctx.new_path()
    ctx.move_to(w * 0.68, hor_y)
    ctx.curve_to(w * 0.78, hor_y - 80, w * 0.90, hor_y - 105, w + 20, hor_y - 48)
    ctx.line_to(w + 20, hor_y)
    ctx.close_path()
    ctx.set_source_rgba(col2[0], col2[1], col2[2], 0.72)
    ctx.fill()


def _draw_sweeping_beach_base(
    ctx: cairo.Context,
    w: float,
    h: float,
    t: float,
    *,
    storm: bool = False,
    sunset: bool = False,
) -> float:
    """Full-bleed eye-level tropical beach stretching naturally off both sides of screen (returns horizon Y)."""
    hor_y = h * 0.37
    # 1. Sky gradient
    sky = cairo.LinearGradient(0, 0, 0, hor_y)
    if storm:
        sky.add_color_stop_rgb(0.0, 0.10, 0.14, 0.22)
        sky.add_color_stop_rgb(0.55, 0.18, 0.24, 0.34)
        sky.add_color_stop_rgb(1.0, 0.28, 0.35, 0.44)
    elif sunset:
        sky.add_color_stop_rgb(0.0, 0.20, 0.24, 0.46)
        sky.add_color_stop_rgb(0.45, 0.76, 0.38, 0.36)
        sky.add_color_stop_rgb(0.82, 0.96, 0.62, 0.34)
        sky.add_color_stop_rgb(1.0, 0.99, 0.84, 0.56)
    else:
        sky.add_color_stop_rgb(0.0, 0.18, 0.58, 0.92)
        sky.add_color_stop_rgb(0.60, 0.46, 0.78, 0.96)
        sky.add_color_stop_rgb(1.0, 0.76, 0.92, 0.99)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, w, hor_y + 4)
    ctx.fill()

    # Sun & atmospheric halo
    if not storm:
        sun_x = w * (0.72 if sunset else 0.80)
        sun_y = hor_y - (46 if sunset else 160)
        for rr, aa in ((135, 0.14), (92, 0.24), (58, 1.0)):
            ctx.arc(sun_x, sun_y, rr, 0, 2.0 * math.pi)
            ctx.set_source_rgba(1.0, 0.90 if not sunset else 0.76, 0.42 if not sunset else 0.28, aa)
            ctx.fill()

    # Clouds (layered multi-lobe)
    c_rgb = (0.34, 0.40, 0.48) if storm else ((0.98, 0.78, 0.64) if sunset else (1.0, 0.99, 0.97))
    for cx_f, cy_f, csc in ((0.14, 0.14, 1.35), (0.42, 0.10, 1.10), (0.66, 0.17, 1.25), (0.90, 0.12, 1.05)):
        cx = ((cx_f + t * 0.004) % 1.15 - 0.07) * w
        _draw_fluffy_cloud(ctx, cx, cy_f * h, csc, c_rgb, alpha=0.88 if not storm else 0.95)

    # Distant misty headland mountains
    _draw_distant_headland(ctx, w, hor_y, storm=storm, sunset=sunset)

    # 2. Vast ocean band with layered depth & crisp wave ripples
    sea_bot = h * 0.59
    sea = cairo.LinearGradient(0, hor_y, 0, sea_bot)
    if storm:
        sea.add_color_stop_rgb(0.0, 0.10, 0.20, 0.30)
        sea.add_color_stop_rgb(1.0, 0.14, 0.30, 0.40)
    elif sunset:
        sea.add_color_stop_rgb(0.0, 0.18, 0.34, 0.54)
        sea.add_color_stop_rgb(0.55, 0.30, 0.48, 0.60)
        sea.add_color_stop_rgb(1.0, 0.24, 0.56, 0.64)
    else:
        sea.add_color_stop_rgb(0.0, 0.08, 0.46, 0.78)
        sea.add_color_stop_rgb(0.55, 0.12, 0.62, 0.84)
        sea.add_color_stop_rgb(1.0, 0.24, 0.76, 0.88)
    ctx.set_source(sea)
    ctx.rectangle(0, hor_y, w, sea_bot - hor_y + 40)
    ctx.fill()

    # Horizontal ocean wave ripples (more turbulent in storm!)
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.46 if storm else 0.34)
    for row_i in range(6):
        ry = hor_y + 18 + row_i * ((sea_bot - hor_y - 26) / 5.5)
        ctx.set_line_width(1.6 + row_i * 0.35)
        for xi in range(0, int(w), 175):
            wx = xi + (row_i * 63) % 130 + math.sin(t * (3.2 if storm else 1.8) + row_i + xi * 0.01) * (16 if storm else 8)
            wlen = 46 + row_i * 12
            ctx.move_to(wx, ry)
            if storm:
                ctx.curve_to(wx + wlen * 0.35, ry - 7, wx + wlen * 0.65, ry + 5, wx + wlen, ry - 2)
            else:
                ctx.line_to(wx + wlen, ry)
            ctx.stroke()

    # 3. Natural sweeping S-curved wet-sand shoreline + scalloped white ocean foam (extending off both edges!)
    foam_shift = math.sin(t * (3.0 if storm else 2.0)) * (12.0 if storm else 6.0)
    # Turquoise shallow surf edge
    ctx.new_path()
    ctx.move_to(-20, h * 0.56 + foam_shift)
    ctx.curve_to(w * 0.28, h * 0.52 - foam_shift, w * 0.62, h * 0.62 + foam_shift, w + 20, h * 0.55)
    ctx.line_to(w + 20, h)
    ctx.line_to(-20, h)
    ctx.close_path()
    ctx.set_source_rgba(0.92, 0.98, 1.0, 0.88 if not storm else 0.78)
    ctx.fill()

    # Wet sand strip
    ctx.new_path()
    ctx.move_to(-20, h * 0.58 + foam_shift * 0.6)
    ctx.curve_to(w * 0.28, h * 0.54 - foam_shift * 0.6, w * 0.62, h * 0.64 + foam_shift * 0.6, w + 20, h * 0.57)
    ctx.line_to(w + 20, h)
    ctx.line_to(-20, h)
    ctx.close_path()
    wet_col = (0.58, 0.50, 0.36) if storm else ((0.76, 0.56, 0.38) if sunset else (0.82, 0.70, 0.46))
    ctx.set_source_rgb(*wet_col)
    ctx.fill()

    # Main warm dry sandy beach plateau stretching full-bleed across the entire lower frame!
    sand_grad = cairo.LinearGradient(0, h * 0.58, 0, h)
    if storm:
        sand_grad.add_color_stop_rgb(0.0, 0.64, 0.56, 0.42)
        sand_grad.add_color_stop_rgb(1.0, 0.52, 0.45, 0.34)
    elif sunset:
        sand_grad.add_color_stop_rgb(0.0, 0.90, 0.68, 0.44)
        sand_grad.add_color_stop_rgb(1.0, 0.78, 0.54, 0.34)
    else:
        sand_grad.add_color_stop_rgb(0.0, 0.96, 0.86, 0.60)
        sand_grad.add_color_stop_rgb(1.0, 0.90, 0.76, 0.48)
    ctx.new_path()
    ctx.move_to(-20, h * 0.61)
    ctx.curve_to(w * 0.28, h * 0.57, w * 0.62, h * 0.67, w + 20, h * 0.60)
    ctx.line_to(w + 20, h + 10)
    ctx.line_to(-20, h + 10)
    ctx.close_path()
    ctx.set_source(sand_grad)
    ctx.fill()

    # Subtle sand dune ripples, speckles, tiny pebbles & footprints across the wide beach
    ctx.set_source_rgba(0.68, 0.54, 0.30, 0.36)
    for i in range(44):
        hv = (i * 2654435761 + 19) & 0x7FFFFFFF
        sx = (hv % 1000) / 1000.0 * w
        sy = h * (0.63 + ((hv >> 10) % 340) / 1000.0)
        rw = 8.0 + (sy / h - 0.60) * 44.0
        ctx.save()
        ctx.translate(sx, sy)
        ctx.scale(rw, rw * 0.22)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.fill()

    # Tiny pebbles & seashells
    for i in range(16):
        hv = (i * 1103515245 + 77) & 0x7FFFFFFF
        px = (hv % 1000) / 1000.0 * w
        py = h * (0.66 + ((hv >> 9) % 300) / 1000.0)
        pr = 3.5 + (py / h - 0.65) * 14.0
        ctx.arc(px, py, pr, 0, 2.0 * math.pi)
        ctx.set_source_rgb(0.56, 0.54, 0.50) if i % 3 != 0 else ctx.set_source_rgb(0.96, 0.90, 0.82)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.2)
        ctx.stroke()

    return hor_y


def _char_size_at_y(y_norm: float, h: int, scale: float = 1.0) -> int:
    """Unified perspective size for BOTH Main Hero and crowd/supporting characters (1:1 equal height at same Y!)."""
    depth_u = max(0.0, min(1.0, (y_norm - 0.60) / 0.32))
    base_px = (144.0 + 116.0 * depth_u) * scale * (h / 1080.0)
    return max(48, int(round(base_px / 8.0) * 8))


def _composite_v4_characters(
    ctx: cairo.Context,
    scene: dict[str, Any],
    w: int,
    h: int,
    local_t: float,
    scene_dur: float,
    *,
    default_crowd_rect: tuple[float, float, float, float] = (0.30, 0.98, 0.64, 0.91),
    cam_25d: tuple[float, float, float, float, float] = (0.0, 0.0, 1.0, 960.0, 540.0),
) -> None:
    """Depth-sort and composite naturally spaced 3-row crowd + Hero with 2.5D parallax & out-of-phase lively motion."""
    items: list[tuple[float, Image.Image, float, float, float]] = []
    u = max(0.0, min(1.0, local_t / max(0.01, scene_dur)))
    sx_w, sy_h = w / 1920.0, h / 1080.0

    # 1. Naturally spaced crowd (supports crisp 3-row staggered layout with zero face overlap!)
    crowd = scene.get("crowd")
    if isinstance(crowd, dict):
        req_count = max(1, min(300, int(crowd.get("count", 24))))
        max_vis = int(crowd.get("max_visible", 27))
        count = min(req_count, max_vis) if not crowd.get("dense", False) else req_count
        seed = int(crowd.get("seed", 42))
        x0 = float(crowd.get("x_min", default_crowd_rect[0]))
        x1 = float(crowd.get("x_max", default_crowd_rect[1]))
        y0 = float(crowd.get("y_min", default_crowd_rect[2]))
        y1 = float(crowd.get("y_max", default_crowd_rect[3]))
        poses = crowd.get("poses") or ["run", "jump", "grab", "panic", "point", "cheer", "fall"]
        hairs = crowd.get("hair_styles") or ["parted", "ponytail", "curly", "cap", "wavy", "bob", "spiky", "bun", "mohawk"]
        hair_cols = crowd.get("hair_colors") or ["#24201f", "#4a2e1f", "#8a5228", "#1e293b", "#6b2d1a", "#a16207"]
        skins = crowd.get("skin_colors") or ["#ffe0c4", "#f9d2b4", "#e4b087", "#fff0e2"]
        shirts = crowd.get("shirt_colors") or ["#38bdf8", "#f43f5e", "#22c55e", "#8b5cf6", "#ec4899", "#14b8a6", "#f97316"]
        outfits = crowd.get("outfits") or ["tshirt", "hoodie", "striped", "vest"]
        exprs = crowd.get("expressions") or ["angry", "shocked", "o_eyes", "sweating", "determined", "scared"]
        surge = crowd.get("surge_towards")  # Optional [target_x, target_y, factor]
        force_3row = str(crowd.get("layout", "")).lower() == "three_row" or int(crowd.get("rows", 0)) == 3

        if force_3row:
            rows = 3
            cols = max(4, int(math.ceil(count / 3.0)))
            row_ys = (y0, (y0 + y1) * 0.50, y1)
            row_scales = (0.78, 0.89, 1.00)
        else:
            cols = max(5, int(math.ceil(math.sqrt(count * 1.9))))
            rows = max(3, int(math.ceil(count / cols)))
            row_ys = tuple(y0 + (r + 0.5) / rows * (y1 - y0) for r in range(rows))
            row_scales = tuple(0.84 + 0.16 * (r / max(1, rows - 1)) for r in range(rows))

        idx = 0
        for r in range(rows):
            ry = row_ys[r]
            r_sc = row_scales[r]
            # Stagger odd row by half a column step so faces peek cleanly between front heads!
            col_step = (x1 - x0) / max(1, cols)
            row_offset = col_step * 0.48 if r % 2 == 1 else 0.0
            for c in range(cols):
                if idx >= count:
                    break
                hv = (idx * 2654435761 + seed * 97) & 0x7FFFFFFF
                # Small jitter only so faces never overlap!
                jx = ((hv % 100) / 100.0 - 0.5) * col_step * (0.20 if force_3row else 0.40)
                jy = (((hv >> 8) % 100) / 100.0 - 0.5) * ((y1 - y0) / rows) * (0.14 if force_3row else 0.32)
                xn = x0 + (c + 0.5) * col_step + row_offset + jx
                yn = max(y0, min(y1, ry + jy))
                if xn > x1 + 0.03:
                    idx += 1
                    continue
                if isinstance(surge, (list, tuple)) and len(surge) >= 3:
                    stx, sty, sfac = float(surge[0]), float(surge[1]), float(surge[2])
                    # Individual speed variation per person
                    sp_u = min(1.0, u * (0.75 + (hv % 50) / 100.0))
                    xn += (stx - xn) * sfac * sp_u
                    yn += (sty - yn) * sfac * 0.45 * sp_u
                px, py = xn * 1920.0, yn * 1080.0
                sp_sz = _char_size_at_y(yn, h, scale=r_sc * float(crowd.get("scale", 1.0)))
                vid = (idx * 7 + (hv % 13)) % 24
                pose_i = poses[vid % len(poses)]
                freq = 5.2 + (vid % 5) * 0.75
                ph = (hv % 37) * 0.27
                bob = 0.0
                dx_osc = 0.0
                if pose_i == "jump":
                    bob = abs(math.sin(local_t * freq + ph)) * (sp_sz * 0.14)
                elif pose_i in ("run", "grab", "tug", "panic", "cheer", "wave"):
                    bob = abs(math.sin(local_t * freq + ph)) * (sp_sz * 0.065)
                    dx_osc = math.sin(local_t * freq * 0.8 + ph) * (sp_sz * 0.03)
                elif pose_i == "fall":
                    dx_osc = math.sin(local_t * 11.0 + ph) * (sp_sz * 0.02)

                # Face towards surge target if surging, else varied 3/4 angles
                if isinstance(surge, (list, tuple)) and len(surge) >= 2:
                    fc_i = "three_quarter" if float(surge[0]) >= xn else "three_quarter_left"
                else:
                    fc_i = "three_quarter_left" if vid % 2 == 1 else "three_quarter"

                spr = render_chibi_sprite(
                    hair_style=hairs[vid % len(hairs)],
                    hair_color=hair_cols[(vid // 2) % len(hair_cols)],
                    skin_color=skins[(vid // 3) % len(skins)],
                    shirt_color=shirts[vid % len(shirts)],
                    expression=exprs[(vid + r * 3) % len(exprs)],
                    glasses=("round" if vid % 5 == 0 else ("square" if vid % 7 == 0 else False)),
                    pose=pose_i,
                    facing=fc_i,
                    outfit=outfits[vid % len(outfits)],
                    size_px=sp_sz,
                )
                # Subtle per-row 2.5D parallax multiplier
                p_mult = 0.90 + 0.16 * (r / max(1, rows - 1))
                items.append((py, spr, px + dx_osc / max(0.1, sx_w), py - bob / max(0.1, sy_h), p_mult))
                idx += 1

    # 2. Individual foreground characters (Main Hero & interacting allies)
    for cidx, ch in enumerate(list(scene.get("chibis") or scene.get("characters") or [])):
        if not isinstance(ch, dict):
            continue
        pos = ch.get("position") or [ch.get("x", 0.5), ch.get("y", 0.84)]
        x0, y0 = float(pos[0]), float(pos[1])
        mt = ch.get("move_to")
        if isinstance(mt, (list, tuple)) and len(mt) >= 2:
            x0 += (float(mt[0]) - x0) * u
            y0 += (float(mt[1]) - y0) * u
        px, py = x0 * 1920.0, y0 * 1080.0
        is_hero = ch.get("id") == "main_character"
        sc_c = float(ch.get("scale", 1.0))
        sp_sz = int(round(float(ch.get("size_px", 0)) * sy_h)) if ch.get("size_px") else _char_size_at_y(y0, h, scale=sc_c)
        pose = str(ch.get("pose", "idle")).lower()
        ph = cidx * 1.15
        bob = 0.0
        dx_osc = 0.0
        if pose == "jump":
            bob = abs(math.sin(local_t * 6.8 + ph)) * (sp_sz * 0.14)
        elif pose in ("tug", "grab"):
            dx_osc = math.sin(local_t * 14.0 + ph) * (sp_sz * 0.045)
            bob = abs(math.sin(local_t * 7.0 + ph)) * (sp_sz * 0.03)
        elif pose in ("cheer", "run", "walk", "panic"):
            bob = abs(math.sin(local_t * 6.4 + ph)) * (sp_sz * 0.045)
        elif ch.get("vibrate"):
            dx_osc = math.sin(local_t * 42.0 + ph) * (sp_sz * 0.015)

        spr = render_chibi_sprite(
            hair_style=str(ch.get("hair_style", "spiky")),
            hair_color=str(ch.get("hair_color", "#262322")),
            skin_color=str(ch.get("skin_color", "#ffffff" if is_hero else "#ffe0c4")),
            shirt_color=str(ch.get("shirt_color", "#f4b400" if is_hero else "#38bdf8")),
            pants_color=str(ch.get("pants_color", "#1e293b")),
            expression=str(ch.get("expression", "happy")),
            glasses=ch.get("glasses", False),
            pose=pose,
            facing=str(ch.get("facing", "front")),
            outfit=str(ch.get("outfit", "tshirt")),
            accessory=str(ch.get("accessory", "none")),
            face_style=str(ch.get("face_style", "story_hero" if is_hero else "chibi")),
            hold_item=str(ch.get("hold_item", "none")),
            size_px=sp_sz,
        )
        items.append((py, spr, px + dx_osc / max(0.1, sx_w), py - bob / max(0.1, sy_h), 1.04))

    items.sort(key=lambda it: it[0])
    for _, spr, px1920, py1080, p_mult in items:
        ctx.save()
        ctx.scale(sx_w, sy_h)
        _apply_parallax_ctx(ctx, cam_25d, p_mult, 0.92 + 0.12 * p_mult)
        # Convert sprite surface cleanly in 1920x1080 space
        ctx.scale(1.0 / sx_w, 1.0 / sy_h)
        s_surf = _pil_to_cairo(spr)
        ctx.set_source_surface(s_surf, round(px1920 * sx_w - spr.width * 0.5), round(py1080 * sy_h - spr.height * 0.94))
        ctx.paint()
        ctx.restore()


def render_v4_environment_frame(
    setting: str,
    scene: dict[str, Any],
    local_t: float,
    scene_dur: float,
    out_w: int,
    out_h: int,
) -> Image.Image:
    """Render 1 full-bleed 5-depth-layer 2D Vector environment (beach_wide, jungle, cave_interior, campsite, beach_storm)."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # Work in canonical 1920x1080 coordinate space scaled cleanly to output resolution
    sx, sy = out_w / 1920.0, out_h / 1080.0
    cam_25d = _eval_camera_25d(scene, local_t, scene_dur)
    ctx.save()
    ctx.scale(sx, sy)
    W, H = 1920.0, 1080.0
    st = setting.strip().lower()

    if st == "beach_wide":
        # Layer 1-2: Far sky + beach with 2.5D midground parallax
        ctx.save()
        _apply_parallax_ctx(ctx, cam_25d, 0.72, 0.78)
        _draw_sweeping_beach_base(ctx, W, H, local_t, storm=False, sunset=False)
        # Mid-background coastal treeline on left & far right (framing the sweeping bay!)
        draw_pro_palm_tree(ctx, 130, 660, scale=1.08, variant=0, t=local_t)
        draw_pro_palm_tree(ctx, 290, 635, scale=0.88, variant=1, t=local_t)
        draw_pro_palm_tree(ctx, 1790, 650, scale=1.02, variant=2, t=local_t)
        draw_pro_rock(ctx, 90, 685, scale=1.15, variant=0, moss=True)
        draw_pro_bush(ctx, 210, 682, scale=1.05, variant=0)
        draw_pro_bush(ctx, 355, 668, scale=0.90, variant=1)
        draw_pro_rock(ctx, 1810, 680, scale=1.10, variant=1)
        draw_pro_bush(ctx, 1690, 675, scale=0.95, variant=2)
        # Optional spotlight fish (larger & flopping dynamically when scene has fish_spot!)
        fspot = scene.get("fish_spot")
        if isinstance(fspot, dict):
            fx = float(fspot.get("x", 0.52)) * W
            fy = float(fspot.get("y", 0.80)) * H
            fsc = float(fspot.get("scale", 1.75))
            flop_y = abs(math.sin(local_t * 9.5)) * 22.0
            flop_r = math.sin(local_t * 14.0) * 0.28
            # Golden comic spotlight ring under the prized fish!
            ctx.save()
            ctx.translate(fx, fy + 16)
            ctx.scale(68 * fsc * 0.55, 18 * fsc * 0.55)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(1.0, 0.90, 0.24, 0.42)
            ctx.fill()
            draw_pro_fish(ctx, fx, fy - flop_y, scale=fsc, rot=flop_r)
        else:
            draw_pro_fish(ctx, 1460, 675 - abs(math.sin(local_t * 5.0)) * 28.0, scale=0.95, rot=-0.25)
        ctx.restore()

        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur, default_crowd_rect=(0.30, 0.94, 0.66, 0.89), cam_25d=cam_25d)
        ctx.save()
        ctx.scale(sx, sy)
        # Layer 4: Foreground framing leaves moving FASTER (1.55x parallax!) for vivid 2.5D depth
        ctx.save()
        _apply_parallax_ctx(ctx, cam_25d, 1.55, 1.32)
        draw_pro_bush(ctx, 48, 1075, scale=1.55, variant=2, tint_dark=0.72)
        draw_pro_bush(ctx, 1875, 1075, scale=1.60, variant=0, tint_dark=0.68)
        ctx.restore()
        if scene.get("speed_lines"):
            _draw_comic_speed_lines(ctx, W, H, local_t, alpha=0.22)

    elif st == "jungle":
        # 1. Atmospheric misty rainforest canopy backdrop
        bg = cairo.LinearGradient(0, 0, 0, H)
        bg.add_color_stop_rgb(0.0, 0.14, 0.36, 0.28)
        bg.add_color_stop_rgb(0.45, 0.22, 0.50, 0.34)
        bg.add_color_stop_rgb(1.0, 0.16, 0.34, 0.20)
        ctx.set_source(bg)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()

        # 2. Far misty jungle trunks & silhouettes
        ctx.set_source_rgba(0.10, 0.26, 0.20, 0.55)
        for tx in (140, 390, 680, 960, 1260, 1540, 1810):
            ctx.rectangle(tx, 0, 38 + (tx % 24), H * 0.72)
            ctx.fill()

        # 3. Diagonal volumetric golden sunbeams piercing the rainforest canopy!
        for bx, bw in ((340, 150), (790, 210), (1320, 170)):
            ctx.new_path()
            ctx.move_to(bx, 0)
            ctx.line_to(bx + bw, 0)
            ctx.line_to(bx + bw + 340, H)
            ctx.line_to(bx + 260, H)
            ctx.close_path()
            ray_g = cairo.LinearGradient(bx, 0, bx + 280, H)
            ray_g.add_color_stop_rgba(0.0, 1.0, 0.96, 0.72, 0.24)
            ray_g.add_color_stop_rgba(1.0, 1.0, 0.94, 0.64, 0.02)
            ctx.set_source(ray_g)
            ctx.fill()

        # 4. Midground lush forest floor + winding dirt trail + mossy rocks & hanging vines
        fl = cairo.LinearGradient(0, H * 0.62, 0, H)
        fl.add_color_stop_rgb(0.0, 0.26, 0.56, 0.24)
        fl.add_color_stop_rgb(1.0, 0.18, 0.42, 0.18)
        ctx.new_path()
        ctx.move_to(-20, H * 0.66)
        ctx.curve_to(W * 0.30, H * 0.60, W * 0.70, H * 0.68, W + 20, H * 0.62)
        ctx.line_to(W + 20, H + 10)
        ctx.line_to(-20, H + 10)
        ctx.close_path()
        ctx.set_source(fl)
        ctx.fill()

        # Winding earthy forest path
        ctx.new_path()
        ctx.move_to(W * 0.34, H * 0.65)
        ctx.curve_to(W * 0.44, H * 0.74, W * 0.54, H * 0.86, W * 0.62, H + 10)
        ctx.line_to(W * 0.22, H + 10)
        ctx.curve_to(W * 0.26, H * 0.84, W * 0.28, H * 0.72, W * 0.34, H * 0.65)
        ctx.close_path()
        ctx.set_source_rgb(0.62, 0.48, 0.32)
        ctx.fill()

        # Midground palms, ferns, flowering shrubs, mossy boulders & harvestable resources!
        draw_pro_palm_tree(ctx, 210, 740, scale=1.22, variant=0, t=local_t)
        draw_pro_palm_tree(ctx, 1690, 735, scale=1.18, variant=1, t=local_t)
        draw_pro_rock(ctx, 360, 745, scale=1.15, variant=1, moss=True)
        draw_pro_bush(ctx, 180, 775, scale=1.25, variant=0)
        draw_pro_bush(ctx, 510, 730, scale=1.10, variant=1)
        draw_pro_bush(ctx, 1460, 735, scale=1.15, variant=1)
        draw_pro_rock(ctx, 1580, 770, scale=1.25, variant=0, moss=True)
        draw_pro_firewood_pile(ctx, 620, 865, scale=1.35)
        draw_pro_coconuts(ctx, 1260, 865, scale=1.35)

        # Hanging jungle vines from top canopy
        ctx.set_source_rgb(0.16, 0.44, 0.18)
        ctx.set_line_width(6.0)
        for vx, vh in ((280, 310), (1120, 250), (1620, 340)):
            ctx.move_to(vx, 0)
            ctx.curve_to(vx + 36, vh * 0.45, vx - 28, vh * 0.78, vx + 16, vh)
            ctx.stroke()

        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur)
        ctx.save()
        ctx.scale(sx, sy)
        # Foreground dark silhouetted jungle ferns framing left & right edges
        draw_pro_bush(ctx, 70, 1085, scale=2.10, variant=0, tint_dark=0.52)
        draw_pro_bush(ctx, 1860, 1085, scale=2.15, variant=0, tint_dark=0.52)

    elif st == "cave_interior":
        # 1. Bright sunny beach visible OUTSIDE the cave entrance!
        _draw_sweeping_beach_base(ctx, W, H, local_t, storm=False, sunset=False)
        draw_pro_palm_tree(ctx, 840, 625, scale=0.68, variant=0, t=local_t)
        draw_pro_palm_tree(ctx, 1140, 620, scale=0.62, variant=1, t=local_t)

        # 2. Rugged rocky cave interior walls framing the entire screen (even-odd arch cutout!)
        ctx.new_path()
        ctx.rectangle(-10, -10, W + 20, H + 20)
        # Organic irregular cave opening silhouette in center-back
        ctx.move_to(560, 675)
        ctx.line_to(585, 440)
        ctx.line_to(680, 290)
        ctx.line_to(855, 225)
        ctx.line_to(1080, 235)
        ctx.line_to(1255, 315)
        ctx.line_to(1345, 465)
        ctx.line_to(1365, 675)
        ctx.close_path()
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cave_g = cairo.RadialGradient(960, 480, 220, 960, 520, 1120)
        cave_g.add_color_stop_rgb(0.0, 0.30, 0.34, 0.42)
        cave_g.add_color_stop_rgb(0.55, 0.18, 0.20, 0.28)
        cave_g.add_color_stop_rgb(1.0, 0.09, 0.10, 0.16)
        ctx.set_source(cave_g)
        ctx.fill()
        ctx.set_fill_rule(cairo.FILL_RULE_WINDING)

        # 3. Stratified cave floor + sunlit daylight pool pouring inward from cave mouth!
        fl_g = cairo.LinearGradient(0, 665, 0, H)
        fl_g.add_color_stop_rgb(0.0, 0.38, 0.39, 0.44)
        fl_g.add_color_stop_rgb(1.0, 0.16, 0.18, 0.24)
        ctx.set_source(fl_g)
        ctx.rectangle(0, 665, W, H - 665)
        ctx.fill()

        # Daylight shaft pouring onto cave floor
        ctx.new_path()
        ctx.move_to(560, 675)
        ctx.line_to(1365, 675)
        ctx.line_to(1560, H)
        ctx.line_to(380, H)
        ctx.close_path()
        shaft = cairo.LinearGradient(960, 675, 960, H)
        shaft.add_color_stop_rgba(0.0, 1.0, 0.94, 0.72, 0.32)
        shaft.add_color_stop_rgba(1.0, 1.0, 0.92, 0.66, 0.04)
        ctx.set_source(shaft)
        ctx.fill()

        # Subterranean shallow turquoise cave water pool with animated ripples
        ctx.save()
        ctx.translate(1310, 860)
        ctx.scale(260, 58)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0.20, 0.66, 0.78, 0.78)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.6)
        ctx.stroke()
        ctx.set_source_rgba(0.84, 0.98, 1.0, 0.65)
        ctx.set_line_width(2.2)
        r_rip = 42.0 + (local_t * 28.0) % 70.0
        ctx.save()
        ctx.translate(1310, 860)
        ctx.scale(r_rip * 2.2, r_rip * 0.45)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.stroke()

        # Jagged stalactites hanging from upper cave ceiling
        for sx_t, sw_t, sh_t in ((260, 74, 210), (490, 56, 175), (710, 44, 130), (1180, 52, 155), (1440, 68, 225), (1690, 82, 240)):
            ctx.new_path()
            ctx.move_to(sx_t - sw_t * 0.5, 0)
            ctx.line_to(sx_t - sw_t * 0.14, sh_t * 0.72)
            ctx.line_to(sx_t, sh_t)
            ctx.line_to(sx_t + sw_t * 0.18, sh_t * 0.66)
            ctx.line_to(sx_t + sw_t * 0.5, 0)
            ctx.close_path()
            ctx.set_source_rgb(0.22, 0.24, 0.32)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.8)
            ctx.stroke()

        draw_pro_rock(ctx, 310, 830, scale=1.65, variant=1, moss=True)
        draw_pro_rock(ctx, 1640, 845, scale=1.55, variant=0, moss=True)

        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur)
        ctx.save()
        ctx.scale(sx, sy)
        # Foreground dark rock silhouettes framing bottom corners
        draw_pro_rock(ctx, 110, 1085, scale=2.2, variant=0)
        draw_pro_rock(ctx, 1810, 1085, scale=2.2, variant=1)

    elif st == "campsite":
        _draw_sweeping_beach_base(ctx, W, H, local_t, storm=False, sunset=True)
        # Lush sunset palm grove & rocky bluff behind campsite
        draw_pro_palm_tree(ctx, 180, 670, scale=1.18, variant=0, t=local_t)
        draw_pro_palm_tree(ctx, 390, 645, scale=0.95, variant=1, t=local_t)
        draw_pro_palm_tree(ctx, 1560, 650, scale=1.02, variant=2, t=local_t)
        draw_pro_palm_tree(ctx, 1780, 675, scale=1.22, variant=0, t=local_t)
        draw_pro_rock(ctx, 150, 705, scale=1.35, variant=1, moss=True)
        draw_pro_bush(ctx, 290, 695, scale=1.15, variant=0)
        draw_pro_bush(ctx, 1650, 695, scale=1.15, variant=1)
        draw_pro_rock(ctx, 1790, 715, scale=1.30, variant=0)

        # Detailed Hero Campsite Props: A-frame Tent + Firewood + Coconuts + Roaring Campfire with warm glow!
        draw_pro_tent(ctx, 560, 825, scale=1.42, build_progress=1.0)
        draw_pro_firewood_pile(ctx, 1340, 860, scale=1.35)
        draw_pro_coconuts(ctx, 840, 875, scale=1.25)
        draw_pro_campfire(ctx, 1110, 865, scale=1.30, t=local_t, lit_progress=1.0)

        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur)
        ctx.save()
        ctx.scale(sx, sy)
        # Foreground dark framing foliage
        draw_pro_bush(ctx, 55, 1080, scale=1.75, variant=0, tint_dark=0.50)
        draw_pro_bush(ctx, 1865, 1080, scale=1.75, variant=2, tint_dark=0.50)

    elif st == "beach_storm":
        _draw_sweeping_beach_base(ctx, W, H, local_t, storm=True, sunset=False)
        # Jagged glowing lightning bolt splitting the storm sky!
        lx = 1280.0
        ctx.new_path()
        ctx.move_to(lx, 0)
        ctx.line_to(lx - 48, 145)
        ctx.line_to(lx + 18, 165)
        ctx.line_to(lx - 58, 365)
        ctx.line_to(lx - 22, 375)
        ctx.line_to(lx - 72, 490)
        ctx.set_source_rgba(1.0, 0.96, 0.64, 0.35)
        ctx.set_line_width(22.0)
        ctx.stroke_preserve()
        ctx.set_source_rgba(1.0, 0.99, 0.88, 0.95)
        ctx.set_line_width(6.5)
        ctx.stroke()

        # Windswept bent palm trees & rocky shoreline
        draw_pro_palm_tree(ctx, 160, 675, scale=1.18, variant=0, t=local_t, wind=2.6)
        draw_pro_palm_tree(ctx, 360, 650, scale=0.92, variant=1, t=local_t, wind=2.6)
        draw_pro_palm_tree(ctx, 1730, 665, scale=1.12, variant=2, t=local_t, wind=2.6)
        draw_pro_rock(ctx, 120, 705, scale=1.30, variant=0)
        draw_pro_bush(ctx, 270, 700, scale=1.10, variant=2, tint_dark=0.68)
        draw_pro_tent(ctx, 520, 825, scale=1.28, build_progress=1.0)
        draw_pro_campfire(ctx, 820, 865, scale=1.05, t=local_t, lit_progress=0.85)

        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur, default_crowd_rect=(0.54, 0.95, 0.68, 0.88))
        ctx.save()
        ctx.scale(sx, sy)
        # Foreground framing + heavy diagonal rain streaks + ground splash rings + sweeping wind gusts!
        draw_pro_bush(ctx, 45, 1080, scale=1.65, variant=2, tint_dark=0.45)
        draw_pro_bush(ctx, 1875, 1080, scale=1.65, variant=0, tint_dark=0.45)

        ctx.set_source_rgba(0.82, 0.92, 1.0, 0.56)
        ctx.set_line_width(2.4)
        for ri in range(95):
            hv = (ri * 2654435761 + 29) & 0x7FFFFFFF
            rx0 = ((hv % 1200) / 1000.0 * W - local_t * 420.0) % (W + 220) - 110
            ry0 = (((hv >> 10) % 1000) / 1000.0 * H + local_t * 1250.0) % (H + 140) - 70
            rlen = 46.0 + (ri % 3) * 20.0
            ctx.move_to(rx0, ry0)
            ctx.line_to(rx0 - rlen * 0.38, ry0 + rlen)
            ctx.stroke()

        # Ground rain splash rings on wet beach sand
        ctx.set_source_rgba(0.88, 0.95, 1.0, 0.45)
        ctx.set_line_width(1.8)
        for sp_i in range(18):
            hv = (sp_i * 1103515245 + 11) & 0x7FFFFFFF
            spx = (hv % 1000) / 1000.0 * W
            spy = H * (0.68 + ((hv >> 10) % 280) / 1000.0)
            rad = 6.0 + ((local_t * 24.0 + sp_i * 5.0) % 14.0)
            ctx.save()
            ctx.translate(spx, spy)
            ctx.scale(rad * 1.6, rad * 0.42)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.stroke()

        # Sweeping white wind-gust streaks
        ctx.set_source_rgba(0.92, 0.96, 1.0, 0.30)
        ctx.set_line_width(3.2)
        for wi in range(5):
            wy = H * (0.20 + wi * 0.15)
            wx = ((wi * 420.0 - local_t * 980.0) % (W + 460)) - 230
            ctx.move_to(wx, wy)
            ctx.curve_to(wx + 110, wy - 16, wx + 220, wy + 16, wx + 320, wy - 6)
            ctx.stroke()

    elif st == "fish_tug_closeup":
        # Close-up 2.5D action cut: golden beach sand + surf + GIANT flopping fish being tugged + dust puffs + speed lines!
        ctx.save()
        _apply_parallax_ctx(ctx, cam_25d, 0.65, 0.72)
        _draw_sweeping_beach_base(ctx, W, H, local_t, storm=False, sunset=False)
        draw_pro_palm_tree(ctx, 110, 625, scale=1.12, variant=0, t=local_t)
        draw_pro_palm_tree(ctx, 1810, 620, scale=1.15, variant=2, t=local_t)
        ctx.restore()

        # Composite rivals tugging left & right + falling background rival
        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur, cam_25d=cam_25d)
        ctx.save()
        ctx.scale(sx, sy)

        # Giant shiny fish right in the center of the tug-of-war (vibrating left-right as they pull!)
        ctx.save()
        _apply_parallax_ctx(ctx, cam_25d, 1.08, 1.08)
        tug_dx = math.sin(local_t * 22.0) * 18.0
        tug_dy = math.cos(local_t * 15.0) * 8.0
        tug_rot = math.sin(local_t * 18.0) * 0.16
        fx, fy = 960.0 + tug_dx, 748.0 + tug_dy
        # Action burst glow behind fish
        ctx.arc(fx, fy, 132.0 + math.sin(local_t * 16.0) * 14.0, 0, 2.0 * math.pi)
        ctx.set_source_rgba(1.0, 0.92, 0.30, 0.32)
        ctx.fill()
        draw_pro_fish(ctx, fx, fy, scale=2.95, rot=tug_rot)
        # Water splash droplets flying off the fish
        ctx.set_source_rgba(0.62, 0.92, 1.0, 0.90)
        for di in range(6):
            ang = -math.pi * 0.85 + di * 0.34 + math.sin(local_t * 8.0 + di) * 0.12
            dist = 115.0 + ((local_t * 160.0 + di * 37.0) % 75.0)
            ctx.arc(fx + math.cos(ang) * dist, fy + math.sin(ang) * dist, 8.5, 0, 2.0 * math.pi)
            ctx.fill()
        # Comic dust clouds kicking up under tugging feet!
        _draw_dust_puff(ctx, 640.0, 865.0, 1.45, local_t, 0.0)
        _draw_dust_puff(ctx, 1280.0, 865.0, 1.45, local_t, 1.8)
        _draw_dust_puff(ctx, 1490.0, 810.0, 1.10, local_t, 3.1)
        ctx.restore()

        # Foreground parallax leaves + comic radial speed lines
        ctx.save()
        _apply_parallax_ctx(ctx, cam_25d, 1.55, 1.32)
        draw_pro_bush(ctx, 35, 1085, scale=1.95, variant=0, tint_dark=0.58)
        draw_pro_bush(ctx, 1885, 1085, scale=1.95, variant=2, tint_dark=0.58)
        ctx.restore()
        _draw_comic_speed_lines(ctx, W, H, local_t, cx=960.0, cy=650.0, color=(1.0, 0.98, 0.85), alpha=0.38, count=40)

    elif st == "reaction_closeup":
        # High-energy radial sunburst background + comic shock rays + giant reaction face close-up!
        bg_cfg = scene.get("background") if isinstance(scene.get("background"), dict) else {}
        c1 = (0.86, 0.16, 0.22) if bg_cfg.get("theme") == "red" else (0.10, 0.22, 0.44)
        c2 = (0.98, 0.34, 0.20) if bg_cfg.get("theme") == "red" else (0.15, 0.34, 0.62)
        ctx.set_source_rgb(*c1)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()
        rays = 20
        step = (2.0 * math.pi) / (rays * 2)
        rad = math.hypot(W, H) * 0.78
        ctx.set_source_rgb(*c2)
        for i in range(rays):
            a0 = local_t * 0.45 + i * 2 * step
            a1 = a0 + step
            ctx.move_to(W * 0.5, H * 0.52)
            ctx.line_to(W * 0.5 + math.cos(a0) * rad, H * 0.52 + math.sin(a0) * rad)
            ctx.line_to(W * 0.5 + math.cos(a1) * rad, H * 0.52 + math.sin(a1) * rad)
            ctx.close_path()
            ctx.fill()
        _draw_comic_speed_lines(ctx, W, H, local_t, cx=W * 0.5, cy=H * 0.52, color=(1.0, 1.0, 1.0), alpha=0.22, count=32)
        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur, cam_25d=cam_25d)
        ctx.save()
        ctx.scale(sx, sy)

    ctx.restore()
    return style_lib.surface_to_pil(surf)

