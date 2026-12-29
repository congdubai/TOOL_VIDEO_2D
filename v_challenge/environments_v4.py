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
)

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
) -> None:
    """Depth-sort and composite naturally spaced crowd + Hero at 1:1 equal perspective height."""
    items: list[tuple[float, Image.Image, float, float]] = []
    u = max(0.0, min(1.0, local_t / max(0.01, scene_dur)))

    # 1. Naturally spaced crowd (1:1 same height as Main Hero, generous breathing room, continuing off-screen!)
    crowd = scene.get("crowd")
    if isinstance(crowd, dict):
        req_count = max(1, min(300, int(crowd.get("count", 100))))
        # Cap on-screen visible crowd density to spacious natural groups so characters never pile up cramped
        max_vis = int(crowd.get("max_visible", 24))
        count = min(req_count, max_vis) if not crowd.get("dense", False) else req_count
        seed = int(crowd.get("seed", 42))
        x0 = float(crowd.get("x_min", default_crowd_rect[0]))
        x1 = float(crowd.get("x_max", default_crowd_rect[1]))
        y0 = float(crowd.get("y_min", default_crowd_rect[2]))
        y1 = float(crowd.get("y_max", default_crowd_rect[3]))
        poses = crowd.get("poses") or ["cheer", "wave", "run", "idle", "point", "panic"]
        hairs = crowd.get("hair_styles") or ["parted", "ponytail", "curly", "cap", "wavy", "bob", "spiky", "bun"]
        hair_cols = crowd.get("hair_colors") or ["#24201f", "#4a2e1f", "#8a5228", "#1e293b", "#6b2d1a", "#a16207"]
        skins = crowd.get("skin_colors") or ["#ffe0c4", "#f9d2b4", "#e4b087", "#fff0e2"]
        shirts = crowd.get("shirt_colors") or ["#38bdf8", "#f43f5e", "#22c55e", "#8b5cf6", "#ec4899", "#14b8a6", "#f97316"]
        outfits = crowd.get("outfits") or ["tshirt", "hoodie", "striped"]
        exprs = crowd.get("expressions") or ["happy", "confident", "shocked", "worried", "angry"]
        cols = max(5, int(math.ceil(math.sqrt(count * 1.9))))
        rows = max(3, int(math.ceil(count / cols)))
        idx = 0
        for r in range(rows):
            ry = y0 + (r + 0.5) / rows * (y1 - y0)
            row_offset = (0.5 / cols) * (x1 - x0) if r % 2 == 1 else 0.0
            for c in range(cols):
                if idx >= count:
                    break
                hv = (idx * 2654435761 + seed * 97) & 0x7FFFFFFF
                jx = ((hv % 100) / 100.0 - 0.5) * ((x1 - x0) / cols) * 0.42
                jy = (((hv >> 8) % 100) / 100.0 - 0.5) * ((y1 - y0) / rows) * 0.35
                xn = x0 + (c + 0.5) / cols * (x1 - x0) + row_offset + jx
                yn = max(y0, min(y1, ry + jy))
                if xn > x1 + 0.03:
                    idx += 1
                    continue
                px, py = xn * w, yn * h
                sp_sz = _char_size_at_y(yn, h, scale=1.0)
                vid = hv % 20
                pose_i = poses[vid % len(poses)]
                bob = abs(math.sin(local_t * (4.5 + (vid % 4) * 0.5) + (hv % 29) * 0.3)) * (sp_sz * 0.05) if pose_i in ("cheer", "run", "panic", "wave") else 0.0
                spr = render_chibi_sprite(
                    hair_style=hairs[vid % len(hairs)],
                    hair_color=hair_cols[(vid // 2) % len(hair_cols)],
                    skin_color=skins[(vid // 3) % len(skins)],
                    shirt_color=shirts[vid % len(shirts)],
                    expression=exprs[(vid // 2) % len(exprs)],
                    glasses=("round" if vid % 5 == 0 else ("square" if vid % 7 == 0 else False)),
                    pose=pose_i,
                    facing=("three_quarter_left" if vid % 2 == 1 else "three_quarter"),
                    outfit=outfits[vid % len(outfits)],
                    size_px=sp_sz,
                )
                items.append((py, spr, px, py - bob))
                idx += 1

    # 2. Individual foreground characters (Main Hero & interacting allies — exact same _char_size_at_y!)
    for ch in list(scene.get("chibis") or scene.get("characters") or []):
        if not isinstance(ch, dict):
            continue
        pos = ch.get("position") or [ch.get("x", 0.5), ch.get("y", 0.84)]
        x0, y0 = float(pos[0]), float(pos[1])
        mt = ch.get("move_to")
        if isinstance(mt, (list, tuple)) and len(mt) >= 2:
            x0 += (float(mt[0]) - x0) * u
            y0 += (float(mt[1]) - y0) * u
        px, py = x0 * w, y0 * h
        is_hero = ch.get("id") == "main_character"
        sc_c = float(ch.get("scale", 1.0))
        sp_sz = _char_size_at_y(y0, h, scale=sc_c)
        pose = str(ch.get("pose", "idle")).lower()
        bob = abs(math.sin(local_t * 6.0)) * (sp_sz * 0.035) if pose in ("cheer", "run", "walk", "panic") else 0.0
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
        items.append((py, spr, px, py - bob))

    items.sort(key=lambda it: it[0])
    for _, spr, px, py in items:
        s_surf = _pil_to_cairo(spr)
        ctx.set_source_surface(s_surf, round(px - spr.width * 0.5), round(py - spr.height * 0.94))
        ctx.paint()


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
    ctx.save()
    ctx.scale(sx, sy)
    W, H = 1920.0, 1080.0
    st = setting.strip().lower()

    if st == "beach_wide":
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
        draw_pro_fish(ctx, 1460, 675 - abs(math.sin(local_t * 5.0)) * 28.0, scale=0.95, rot=-0.25)

        ctx.restore()
        _composite_v4_characters(ctx, scene, out_w, out_h, local_t, scene_dur, default_crowd_rect=(0.30, 0.94, 0.66, 0.89))
        ctx.save()
        ctx.scale(sx, sy)
        # Foreground framing layer (bottom-left & bottom-right coastal grass tufts -> puts viewer INSIDE the scene!)
        draw_pro_bush(ctx, 48, 1075, scale=1.55, variant=2, tint_dark=0.72)
        draw_pro_bush(ctx, 1875, 1075, scale=1.60, variant=0, tint_dark=0.68)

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

    ctx.restore()
    return style_lib.surface_to_pil(surf)

