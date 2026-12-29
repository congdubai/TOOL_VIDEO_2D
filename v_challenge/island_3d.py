"""Stylized Cartoon 3D Desert Island renderer (flat-shaded, crisp black outlines) reusing v3d.camera3d."""

from __future__ import annotations

import math
from typing import Any

import cairo
import numpy as np
from PIL import Image

import style as style_lib
from v3d.camera3d import Camera3D, evaluate_camera_3d
from v_challenge.chibi_crowd import render_chibi_sprite

_INK = (0.09, 0.10, 0.14)
_SPRITE_CAIRO_CACHE: dict[int, cairo.ImageSurface] = {}


def _pil_to_cairo_surface(im: Image.Image) -> cairo.ImageSurface:
    key = id(im)
    cached = _SPRITE_CAIRO_CACHE.get(key)
    if cached is not None:
        return cached
    rgba = im if im.mode == "RGBA" else im.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.uint8)
    # Premultiply RGBA -> BGRA for Cairo FORMAT_ARGB32 on little-endian
    a = arr[:, :, 3].astype(np.uint16)
    bgra = np.empty_like(arr)
    bgra[:, :, 0] = ((arr[:, :, 2].astype(np.uint16) * a + 127) // 255).astype(np.uint8)
    bgra[:, :, 1] = ((arr[:, :, 1].astype(np.uint16) * a + 127) // 255).astype(np.uint8)
    bgra[:, :, 2] = ((arr[:, :, 0].astype(np.uint16) * a + 127) // 255).astype(np.uint8)
    bgra[:, :, 3] = arr[:, :, 3]
    buf = bytearray(bgra.tobytes())
    surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, rgba.width, rgba.height)
    if len(_SPRITE_CAIRO_CACHE) > 512:
        _SPRITE_CAIRO_CACHE.clear()
    _SPRITE_CAIRO_CACHE[key] = surf
    return surf


def _shade(rgb: tuple[float, float, float], factor: float) -> tuple[float, float, float]:
    return (
        max(0.0, min(1.0, rgb[0] * factor)),
        max(0.0, min(1.0, rgb[1] * factor)),
        max(0.0, min(1.0, rgb[2] * factor)),
    )


def _draw_poly_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    pts3d: list[tuple[float, float, float]],
    fill_rgb: tuple[float, float, float],
    *,
    alpha: float = 1.0,
    outline_w: float = 2.4,
) -> bool:
    arr = np.asarray(pts3d, dtype=np.float64)
    pts2d_arr, depths = cam.project_points(arr)
    if float(np.min(depths)) <= 0.25:
        return False
    ctx.new_path()
    ctx.move_to(float(pts2d_arr[0, 0]), float(pts2d_arr[0, 1]))
    for i in range(1, len(pts2d_arr)):
        ctx.line_to(float(pts2d_arr[i, 0]), float(pts2d_arr[i, 1]))
    ctx.close_path()
    ctx.set_source_rgba(fill_rgb[0], fill_rgb[1], fill_rgb[2], alpha)
    if outline_w > 0.0:
        ctx.fill_preserve()
        ctx.set_source_rgba(_INK[0], _INK[1], _INK[2], alpha)
        ctx.set_line_width(outline_w)
        ctx.stroke()
    else:
        ctx.fill()
    return True


def _ellipse_ring_3d(
    cx: float,
    y: float,
    cz: float,
    rx: float,
    rz: float,
    segs: int = 28,
    wobble_seed: float = 0.0,
) -> list[tuple[float, float, float]]:
    pts: list[tuple[float, float, float]] = []
    for i in range(segs):
        a = (i / segs) * 2.0 * math.pi
        w = 1.0 + 0.05 * math.sin(a * 3.0 + wobble_seed) + 0.03 * math.cos(a * 5.0 - wobble_seed)
        pts.append((cx + math.cos(a) * rx * w, y, cz + math.sin(a) * rz * w))
    return pts


def _draw_slab_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    cx: float,
    y_bot: float,
    y_top: float,
    cz: float,
    rx_bot: float,
    rz_bot: float,
    rx_top: float,
    rz_top: float,
    top_rgb: tuple[float, float, float],
    side_rgb: tuple[float, float, float],
    *,
    segs: int = 28,
    wobble_seed: float = 0.0,
    outline_w: float = 2.6,
) -> None:
    bot = _ellipse_ring_3d(cx, y_bot, cz, rx_bot, rz_bot, segs=segs, wobble_seed=wobble_seed)
    top = _ellipse_ring_3d(cx, y_top, cz, rx_top, rz_top, segs=segs, wobble_seed=wobble_seed)

    # Front-facing skirt quads (z > cz roughly, sorted back-to-front by camera depth)
    quads: list[tuple[float, list[tuple[float, float, float]], float]] = []
    for i in range(segs):
        j = (i + 1) % segs
        mid = (
            (bot[i][0] + bot[j][0] + top[i][0] + top[j][0]) * 0.25,
            (y_bot + y_top) * 0.5,
            (bot[i][2] + bot[j][2] + top[i][2] + top[j][2]) * 0.25,
        )
        cp = cam.world_to_camera(np.array(mid, dtype=np.float64))
        depth = float(-cp[2])
        # Subtle directional shade based on normal X
        nx = (mid[0] - cx) / max(0.1, rx_bot)
        shade_f = 0.90 + 0.14 * (-nx)
        quads.append((depth, [bot[i], bot[j], top[j], top[i]], shade_f))
    quads.sort(key=lambda it: it[0], reverse=True)
    for _, q, sf in quads:
        _draw_poly_3d(ctx, cam, q, _shade(side_rgb, sf), outline_w=0.0)
    # Crisp bottom rim outline along front arc
    front_bot = [p for p in bot if p[2] >= cz - rz_bot * 0.15]
    if len(front_bot) >= 2:
        pts2d, depths = cam.project_points(np.asarray(front_bot, dtype=np.float64))
        if float(np.min(depths)) > 0.25:
            ctx.new_path()
            ctx.move_to(float(pts2d[0, 0]), float(pts2d[0, 1]))
            for k in range(1, len(pts2d)):
                ctx.line_to(float(pts2d[k, 0]), float(pts2d[k, 1]))
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(outline_w)
            ctx.stroke()

    _draw_poly_3d(ctx, cam, top, top_rgb, outline_w=outline_w)


def _draw_shadow_disc_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    x: float,
    y: float,
    z: float,
    rx: float,
    rz: float,
    alpha: float = 0.20,
) -> None:
    ring = _ellipse_ring_3d(x, y + 0.01, z, rx, rz, segs=16)
    _draw_poly_3d(ctx, cam, ring, (0.06, 0.08, 0.12), alpha=alpha, outline_w=0.0)


def _draw_palm_tree_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    x: float,
    y: float,
    z: float,
    height: float = 3.2,
    lean_x: float = 0.55,
    t: float = 0.0,
) -> None:
    _draw_shadow_disc_3d(ctx, cam, x + lean_x * 0.5, y, z + 0.2, 1.15, 0.55, alpha=0.18)

    # Curved 3D segmented trunk
    sway = math.sin(t * 1.8 + x * 0.7) * 0.08
    segs = 6
    prev_l = (x - 0.18, y, z)
    prev_r = (x + 0.18, y, z)
    top_pt = (x + lean_x + sway, y + height, z)
    for i in range(1, segs + 1):
        u = i / segs
        w_half = 0.18 * (1.0 - 0.48 * u)
        cx_s = x + (lean_x + sway) * (u ** 1.35)
        cy_s = y + height * u
        cur_l = (cx_s - w_half, cy_s, z)
        cur_r = (cx_s + w_half, cy_s, z)
        bark = (0.56, 0.37, 0.22) if i % 2 == 0 else (0.50, 0.32, 0.18)
        _draw_poly_3d(ctx, cam, [prev_l, prev_r, cur_r, cur_l], bark, outline_w=2.0)
        prev_l, prev_r = cur_l, cur_r

    tx, ty, tz = top_pt
    # Coconuts clustered under crown
    for dx_c, dy_c, dz_c in ((-0.16, -0.14, 0.12), (0.14, -0.16, 0.10), (0.0, -0.22, 0.16)):
        p = cam.project_point((tx + dx_c, ty + dy_c, tz + dz_c))
        if p:
            r_px = max(3.5, 0.15 * cam.focal_px / p[2])
            ctx.arc(p[0], p[1], r_px, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.42, 0.25, 0.13)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()

    # 6 arching fuller 3D palm fronds
    frond_angles = (-2.6, -1.9, -0.9, -0.2, 0.55, 1.35)
    for idx_f, ang in enumerate(frond_angles):
        a = ang + math.sin(t * 2.1 + idx_f) * 0.05
        fx1 = tx + math.cos(a) * 0.78
        fz1 = tz + math.sin(a) * 0.44
        fy1 = ty + 0.42
        fx2 = tx + math.cos(a) * 1.62
        fz2 = tz + math.sin(a) * 0.78
        fy2 = ty - 0.22
        perp_x = -math.sin(a) * 0.30
        perp_z = math.cos(a) * 0.20
        leaf_col = (0.20, 0.68, 0.30) if idx_f % 2 == 0 else (0.16, 0.58, 0.26)
        _draw_poly_3d(
            ctx,
            cam,
            [
                (tx, ty + 0.06, tz),
                (fx1 + perp_x, fy1 + 0.10, fz1 + perp_z),
                (fx2, fy2, fz2),
                (fx1 - perp_x, fy1 - 0.06, fz1 - perp_z),
            ],
            leaf_col,
            outline_w=2.0,
        )


def _draw_tent_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, scale: float = 1.0) -> None:
    w = 1.65 * scale
    h = 1.25 * scale
    d = 1.95 * scale
    _draw_shadow_disc_3d(ctx, cam, x + 0.12, y, z + 0.08, w * 0.70, d * 0.62, alpha=0.22)
    hw, hd = w * 0.5, d * 0.5
    canvas_main = (0.94, 0.46, 0.22)
    canvas_side = (0.80, 0.36, 0.16)
    canvas_dark = (0.16, 0.18, 0.26)

    # Back-to-front sloped tent faces
    _draw_poly_3d(ctx, cam, [(x + hw, y, z + hd), (x + hw, y, z - hd), (x, y + h, z - hd), (x, y + h, z + hd)], canvas_side, outline_w=2.4)
    _draw_poly_3d(ctx, cam, [(x - hw, y, z - hd), (x - hw, y, z + hd), (x, y + h, z + hd), (x, y + h, z - hd)], canvas_main, outline_w=2.4)
    # Front triangle + dark doorway
    _draw_poly_3d(ctx, cam, [(x - hw, y, z + hd), (x + hw, y, z + hd), (x, y + h, z + hd)], _shade(canvas_main, 1.06), outline_w=2.4)
    _draw_poly_3d(ctx, cam, [(x - hw * 0.42, y, z + hd + 0.02), (x + hw * 0.42, y, z + hd + 0.02), (x, y + h * 0.68, z + hd + 0.02)], canvas_dark, outline_w=2.0)


def _draw_campfire_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, t: float = 0.0) -> None:
    _draw_shadow_disc_3d(ctx, cam, x, y, z, 0.58, 0.42, alpha=0.22)
    # Stone ring
    for i in range(8):
        a = (i / 8.0) * 2.0 * math.pi
        p = cam.project_point((x + math.cos(a) * 0.42, y + 0.08, z + math.sin(a) * 0.32))
        if p:
            r = max(3.0, 0.11 * cam.focal_px / p[2])
            ctx.arc(p[0], p[1], r, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.46, 0.48, 0.52)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()
    # Crossed logs
    _draw_poly_3d(ctx, cam, [(x - 0.34, y + 0.04, z - 0.10), (x + 0.34, y + 0.14, z + 0.10), (x + 0.34, y + 0.24, z + 0.10), (x - 0.34, y + 0.14, z - 0.10)], (0.46, 0.28, 0.16), outline_w=2.0)
    _draw_poly_3d(ctx, cam, [(x - 0.32, y + 0.14, z + 0.12), (x + 0.32, y + 0.04, z - 0.12), (x + 0.32, y + 0.14, z - 0.12), (x - 0.32, y + 0.24, z + 0.12)], (0.38, 0.22, 0.12), outline_w=2.0)
    # Animated flame
    p = cam.project_point((x, y + 0.18, z))
    if p:
        f_h = max(14.0, (0.68 + 0.08 * math.sin(t * 14.0)) * cam.focal_px / p[2])
        f_w = f_h * 0.48
        fx, fy = p[0], p[1]
        sway = math.sin(t * 11.0) * f_w * 0.14
        # Outer orange flame
        ctx.new_path()
        ctx.move_to(fx - f_w, fy)
        ctx.curve_to(fx - f_w * 1.1, fy - f_h * 0.55, fx + sway, fy - f_h * 0.9, fx + sway, fy - f_h)
        ctx.curve_to(fx + f_w * 0.9, fy - f_h * 0.65, fx + f_w * 1.1, fy - f_h * 0.35, fx + f_w, fy)
        ctx.close_path()
        ctx.set_source_rgb(0.98, 0.44, 0.12)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.0)
        ctx.stroke()
        # Inner yellow flame
        ctx.new_path()
        ctx.move_to(fx - f_w * 0.52, fy)
        ctx.curve_to(fx - f_w * 0.5, fy - f_h * 0.4, fx + sway * 0.6, fy - f_h * 0.6, fx + sway * 0.6, fy - f_h * 0.65)
        ctx.curve_to(fx + f_w * 0.5, fy - f_h * 0.4, fx + f_w * 0.5, fy - f_h * 0.2, fx + f_w * 0.52, fy)
        ctx.close_path()
        ctx.set_source_rgb(1.0, 0.86, 0.24)
        ctx.fill()


def _draw_resource_3d(ctx: cairo.Context, cam: Camera3D, kind: str, x: float, y: float, z: float) -> None:
    p = cam.project_point((x, y + 0.14, z))
    if not p:
        return
    sx, sy, depth = p
    unit = max(6.0, 0.22 * cam.focal_px / depth)
    if kind == "firewood_3d":
        for dy_l in (0.0, -unit * 0.55):
            ctx.rectangle(sx - unit * 1.3, sy + dy_l - unit * 0.4, unit * 2.6, unit * 0.65)
            ctx.set_source_rgb(0.54, 0.35, 0.20)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()
    elif kind == "coconut_3d":
        for dx_c, dy_c in ((-unit * 0.5, 0.0), (unit * 0.5, 0.0), (0.0, -unit * 0.65)):
            ctx.arc(sx + dx_c, sy + dy_c, unit * 0.55, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.45, 0.27, 0.14)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()
    elif kind == "fish_3d":
        ctx.save()
        ctx.translate(sx, sy)
        # Tail
        ctx.move_to(unit * 0.8, 0.0)
        ctx.line_to(unit * 1.45, -unit * 0.55)
        ctx.line_to(unit * 1.45, unit * 0.55)
        ctx.close_path()
        ctx.set_source_rgb(0.24, 0.66, 0.88)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # Body
        ctx.scale(unit * 1.0, unit * 0.52)
        ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(0.32, 0.76, 0.96)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # Cute fish eye
        ctx.arc(sx - unit * 0.45, sy - unit * 0.10, max(2.0, unit * 0.14), 0, 2.0 * math.pi)
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.fill()
        ctx.arc(sx - unit * 0.48, sy - unit * 0.10, max(1.2, unit * 0.08), 0, 2.0 * math.pi)
        ctx.set_source_rgb(*_INK)
        ctx.fill()


def _draw_rock_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, r: float = 0.55) -> None:
    _draw_shadow_disc_3d(ctx, cam, x + 0.08, y, z + 0.06, r * 1.1, r * 0.72, alpha=0.18)
    _draw_slab_3d(
        ctx,
        cam,
        x,
        y,
        y + r * 0.72,
        z,
        r,
        r * 0.75,
        r * 0.68,
        r * 0.52,
        (0.62, 0.66, 0.70),
        (0.48, 0.52, 0.58),
        segs=7,
        wobble_seed=x * 2.3,
        outline_w=2.2,
    )


def render_island_3d_frame(
    scene: dict[str, Any],
    local_t: float,
    scene_dur: float,
    out_w: int,
    out_h: int,
) -> Image.Image:
    """Render stylized 3D desert island with 3D props, Main Hero (Story face), and 100+ 2D Chibi crowd."""
    u = max(0.0, min(1.0, local_t / max(0.01, scene_dur)))
    cam_cfg = dict(scene.get("camera_3d") or scene.get("camera") or {})
    if "pos_start" not in cam_cfg and "position" not in cam_cfg and "preset" not in cam_cfg:
        cam_cfg["pos_start"] = [0.0, 4.6, 13.8]
        cam_cfg["pos_end"] = [0.4, 4.2, 12.6]
        cam_cfg["pitch_start"] = -16.5
        cam_cfg["pitch_end"] = -15.5
        cam_cfg["fov"] = 44.0
    cam = evaluate_camera_3d(cam_cfg, u, out_w, out_h)

    tod = str(scene.get("time_of_day", "day")).strip().lower()
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # 1. Sky gradient + sun + puffy cartoon clouds
    sky_grad = cairo.LinearGradient(0, 0, 0, out_h * 0.52)
    if tod == "sunset":
        sky_grad.add_color_stop_rgb(0.0, 0.24, 0.30, 0.56)
        sky_grad.add_color_stop_rgb(0.55, 0.92, 0.52, 0.34)
        sky_grad.add_color_stop_rgb(1.0, 0.99, 0.80, 0.48)
    elif tod == "storm":
        sky_grad.add_color_stop_rgb(0.0, 0.14, 0.19, 0.28)
        sky_grad.add_color_stop_rgb(1.0, 0.32, 0.40, 0.50)
    else:
        sky_grad.add_color_stop_rgb(0.0, 0.24, 0.66, 0.96)
        sky_grad.add_color_stop_rgb(1.0, 0.66, 0.88, 0.99)
    ctx.set_source(sky_grad)
    ctx.rectangle(0, 0, out_w, out_h)
    ctx.fill()

    if tod != "storm":
        sun_x = out_w * 0.82
        sun_y = out_h * (0.28 if tod == "sunset" else 0.16)
        ctx.arc(sun_x, sun_y, out_h * 0.085, 0, 2.0 * math.pi)
        ctx.set_source_rgba(1.0, 0.92, 0.54, 0.26)
        ctx.fill()
        ctx.arc(sun_x, sun_y, out_h * 0.055, 0, 2.0 * math.pi)
        ctx.set_source_rgb(1.0, 0.88, 0.34)
        ctx.fill()

    # Soft cartoon clouds drifting gently
    cloud_col = (0.76, 0.80, 0.86) if tod == "storm" else (1.0, 0.99, 0.97)
    for cx_f, cy_f, sc_c in ((0.24, 0.15, 0.95), (0.48, 0.11, 0.82), (0.70, 0.18, 0.72)):
        cx_c = ((cx_f + local_t * 0.004) % 1.12 - 0.06) * out_w
        cy_c = cy_f * out_h
        r0 = out_h * 0.036 * sc_c
        ctx.set_source_rgba(cloud_col[0], cloud_col[1], cloud_col[2], 0.90)
        for ox, oy, rr in ((-r0, r0 * 0.2, r0 * 0.75), (0.0, -r0 * 0.1, r0), (r0, r0 * 0.2, r0 * 0.8)):
            ctx.arc(cx_c + ox, cy_c + oy, rr, 0, 2.0 * math.pi)
            ctx.fill()

    # 2. 3D Ocean plane + animated stylized wave bands + shoreline foam
    horizon_p = cam.project_point((0.0, -0.35, -38.0))
    hor_y = float(horizon_p[1]) if horizon_p else out_h * 0.38
    ocean_grad = cairo.LinearGradient(0, hor_y, 0, out_h)
    if tod == "storm":
        ocean_grad.add_color_stop_rgb(0.0, 0.12, 0.26, 0.42)
        ocean_grad.add_color_stop_rgb(1.0, 0.08, 0.20, 0.34)
    elif tod == "sunset":
        ocean_grad.add_color_stop_rgb(0.0, 0.18, 0.42, 0.64)
        ocean_grad.add_color_stop_rgb(1.0, 0.10, 0.32, 0.56)
    else:
        ocean_grad.add_color_stop_rgb(0.0, 0.12, 0.54, 0.84)
        ocean_grad.add_color_stop_rgb(1.0, 0.08, 0.44, 0.76)
    ctx.set_source(ocean_grad)
    ctx.rectangle(0, hor_y, out_w, out_h - hor_y)
    ctx.fill()

    # Crisp horizon line
    ctx.move_to(0, hor_y)
    ctx.line_to(out_w, hor_y)
    ctx.set_source_rgba(_INK[0], _INK[1], _INK[2], 0.45)
    ctx.set_line_width(2.0)
    ctx.stroke()

    # Subtle animated wave dashes in 3D water
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.28)
    ctx.set_line_width(2.2)
    for wx, wz in ((-8.2, -5.5), (8.4, -4.5), (-9.0, 1.5), (9.2, 2.2), (-5.0, 6.2), (5.5, 6.6), (0.0, 7.2)):
        dx_w = math.sin(local_t * 2.2 + wx) * 0.25
        p0 = cam.project_point((wx - 0.7 + dx_w, -0.32, wz))
        p1 = cam.project_point((wx + 0.7 + dx_w, -0.32, wz))
        if p0 and p1:
            ctx.move_to(p0[0], p0[1])
            ctx.line_to(p1[0], p1[1])
            ctx.stroke()

    # 3. 3D Island Terrain (white foam ring -> sandy beach plateau -> inner green grassy knoll)
    foam_pulse = 1.0 + 0.018 * math.sin(local_t * 2.8)
    foam_ring = _ellipse_ring_3d(0.0, -0.28, 0.0, 7.55 * foam_pulse, 4.95 * foam_pulse, segs=32, wobble_seed=0.4)
    _draw_poly_3d(ctx, cam, foam_ring, (0.88, 0.97, 1.0), alpha=0.85, outline_w=0.0)

    # Sandy beach 3D slab
    _draw_slab_3d(
        ctx,
        cam,
        cx=0.0,
        y_bot=-0.30,
        y_top=0.0,
        cz=0.0,
        rx_bot=7.15,
        rz_bot=4.65,
        rx_top=6.85,
        rz_top=4.35,
        top_rgb=(0.96, 0.85, 0.58),
        side_rgb=(0.84, 0.70, 0.42),
        segs=32,
        wobble_seed=0.4,
        outline_w=2.8,
    )

    # Inner elevated lush green island knoll (gives 3D elevation)
    _draw_slab_3d(
        ctx,
        cam,
        cx=-0.35,
        y_bot=0.0,
        y_top=0.38,
        cz=-1.35,
        rx_bot=4.35,
        rz_bot=2.25,
        rx_top=3.75,
        rz_top=1.80,
        top_rgb=(0.44, 0.76, 0.34),
        side_rgb=(0.34, 0.62, 0.26),
        segs=24,
        wobble_seed=1.2,
        outline_w=2.4,
    )

    # 4. Collect all depth-sorted 3D props + 2D Chibi sprites (Hero + 100-person crowd)
    render_items: list[dict[str, Any]] = []

    # Default stylized island props (can be overridden by scene["island_props"])
    props = scene.get("island_props")
    if props is None:
        props = [
            {"type": "palm_3d", "position": [-3.6, 0.38, -2.0], "height": 3.4, "lean_x": -0.65},
            {"type": "palm_3d", "position": [-1.8, 0.38, -2.5], "height": 3.8, "lean_x": 0.45},
            {"type": "palm_3d", "position": [1.8, 0.38, -2.3], "height": 3.5, "lean_x": 0.70},
            {"type": "palm_3d", "position": [4.9, 0.0, -1.6], "height": 3.1, "lean_x": 0.55},
            {"type": "rock_3d", "position": [-5.2, 0.0, 0.8], "radius": 0.58},
            {"type": "rock_3d", "position": [5.4, 0.0, 1.4], "radius": 0.50},
            {"type": "tent_3d", "position": [-3.6, 0.0, 0.9], "scale": 1.0},
            {"type": "campfire_3d", "position": [-2.1, 0.0, 1.8]},
            {"type": "firewood_3d", "position": [-4.4, 0.0, 2.0]},
            {"type": "coconut_3d", "position": [-2.8, 0.0, 2.3]},
            {"type": "fish_3d", "position": [4.1, 0.0, 3.0]},
        ]

    for pr in props:
        pos = pr.get("position") or [0.0, 0.0, 0.0]
        cp = cam.world_to_camera(np.array([float(pos[0]), float(pos[1]), float(pos[2])], dtype=np.float64))
        d = float(-cp[2])
        if d > 0.3:
            render_items.append({"kind": "prop", "depth": d, "prop": pr})

    # Crowd of 100+ 2D Chibi sprites placed in 3D space on the island!
    crowd_cfg = scene.get("crowd")
    if isinstance(crowd_cfg, dict):
        count = max(1, min(300, int(crowd_cfg.get("count", 100))))
        seed = int(crowd_cfg.get("seed", 42))
        x_min = float(crowd_cfg.get("world_x_min", -0.4))
        x_max = float(crowd_cfg.get("world_x_max", 5.6))
        z_min = float(crowd_cfg.get("world_z_min", -1.4))
        z_max = float(crowd_cfg.get("world_z_max", 2.9))
        pose_d = str(crowd_cfg.get("pose", "cheer"))
        hairs = crowd_cfg.get("hair_styles") or ["parted", "ponytail", "curly", "cap", "wavy", "bob"]
        hair_cols = crowd_cfg.get("hair_colors") or ["#24201f", "#4a2e1f", "#8a5228", "#1e293b", "#6b2d1a"]
        skins = crowd_cfg.get("skin_colors") or ["#ffe0c4", "#f9d2b4", "#e4b087", "#fff0e2"]
        shirts = crowd_cfg.get("shirt_colors") or ["#38bdf8", "#f43f5e", "#22c55e", "#8b5cf6", "#ec4899", "#14b8a6"]
        outfits = crowd_cfg.get("outfits") or ["tshirt", "hoodie", "striped"]
        exprs = crowd_cfg.get("expressions") or ["happy", "confident", "shocked", "worried"]
        cols = max(5, int(math.ceil(math.sqrt(count * 1.45))))
        rows = max(2, int(math.ceil(count / cols)))
        idx = 0
        for r in range(rows):
            wz_base = z_min + (r + 0.5) / rows * (z_max - z_min)
            for c in range(cols):
                if idx >= count:
                    break
                hv = (idx * 2654435761 + seed * 97) & 0x7FFFFFFF
                jx = ((hv % 100) / 100.0 - 0.5) * ((x_max - x_min) / cols) * 0.72
                jz = (((hv >> 8) % 100) / 100.0 - 0.5) * ((z_max - z_min) / rows) * 0.65
                wx = x_min + (c + 0.5) / cols * (x_max - x_min) + jx
                wz = wz_base + jz
                # Keep inside island ellipse
                if (wx / 6.3) ** 2 + (wz / 3.9) ** 2 > 0.96:
                    wx *= 0.84
                    wz *= 0.84
                # Elevate slightly if standing on inner grass knoll
                wy = 0.38 if ((wx + 0.35) / 3.55) ** 2 + ((wz + 1.35) / 1.65) ** 2 < 1.0 else 0.0
                proj = cam.project_point((wx, wy, wz))
                if proj is not None:
                    sx, sy, depth = proj
                    vid = hv % 16  # 16 crowd templates -> high sprite + Cairo cache hit rate
                    sp_sz = max(36, int(round((0.92 * cam.focal_px / depth) / 16.0) * 16))
                    bob = abs(math.sin(local_t * 5.0 + (hv % 19) * 0.35)) * (sp_sz * 0.05) if pose_d in ("cheer", "run", "panic") else 0.0
                    spr = render_chibi_sprite(
                        hair_style=hairs[vid % len(hairs)],
                        hair_color=hair_cols[(vid // 2) % len(hair_cols)],
                        skin_color=skins[(vid // 3) % len(skins)],
                        shirt_color=shirts[vid % len(shirts)],
                        expression=exprs[(vid // 4) % len(exprs)],
                        glasses=(vid % 5 == 0),
                        pose=pose_d,
                        facing=("left" if (vid % 2 == 1) else "front"),
                        outfit=outfits[vid % len(outfits)],
                        size_px=sp_sz,
                    )
                    render_items.append({"kind": "sprite", "depth": depth, "sprite": spr, "xy": (sx, sy - bob)})
                idx += 1

    # Individual foreground 2D Chibi characters (e.g. Main Hero with authentic Story face!)
    chibis = list(scene.get("chibis") or scene.get("characters") or [])
    for ch in chibis:
        if not isinstance(ch, dict):
            continue
        wpos = ch.get("world_pos") or ch.get("position_3d") or [-3.2, 0.0, 2.2]
        wx, wy, wz = float(wpos[0]), float(wpos[1]), float(wpos[2])
        proj = cam.project_point((wx, wy, wz))
        if proj is None:
            continue
        sx, sy, depth = proj
        is_hero = ch.get("id") == "main_character"
        sc_c = float(ch.get("scale", 1.25 if is_hero else 1.0))
        sp_sz = max(48, int(round(1.05 * sc_c * cam.focal_px / depth)))
        pose = str(ch.get("pose", "cheer" if is_hero else "idle")).lower()
        bob = abs(math.sin(local_t * 5.5)) * (sp_sz * 0.04) if pose in ("cheer", "run", "walk", "panic") else 0.0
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
            size_px=sp_sz,
        )
        render_items.append({"kind": "sprite", "depth": depth, "sprite": spr, "xy": (sx, sy - bob)})

    # 5. Back-to-front depth-sorted compositing directly on 1 Cairo surface (zero full-frame copies!)
    render_items.sort(key=lambda it: it["depth"], reverse=True)
    for it in render_items:
        if it["kind"] == "prop":
            pr = it["prop"]
            pt = str(pr.get("type", "")).lower()
            pos = pr.get("position") or [0.0, 0.0, 0.0]
            px3, py3, pz3 = float(pos[0]), float(pos[1]), float(pos[2])
            if pt == "palm_3d":
                _draw_palm_tree_3d(ctx, cam, px3, py3, pz3, float(pr.get("height", 3.3)), float(pr.get("lean_x", 0.5)), local_t)
            elif pt == "tent_3d":
                _draw_tent_3d(ctx, cam, px3, py3, pz3, float(pr.get("scale", 1.0)))
            elif pt == "campfire_3d":
                _draw_campfire_3d(ctx, cam, px3, py3, pz3, local_t)
            elif pt == "rock_3d":
                _draw_rock_3d(ctx, cam, px3, py3, pz3, float(pr.get("radius", 0.55)))
            elif pt in ("firewood_3d", "coconut_3d", "fish_3d"):
                _draw_resource_3d(ctx, cam, pt, px3, py3, pz3)
        else:
            spr = it["sprite"]
            sx, sy = it["xy"]
            spr_surf = _pil_to_cairo_surface(spr)
            ctx.set_source_surface(spr_surf, round(sx - spr.width * 0.5), round(sy - spr.height * 0.94))
            ctx.paint()

    return style_lib.surface_to_pil(surf)
