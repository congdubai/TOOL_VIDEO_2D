"""Stylized Cartoon 3D Multi-Zone Desert Island (3.5x scale, flat-shaded, black outlines, animated actions)."""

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


def _eval_progress(val: Any, u: float, default: float = 1.0) -> float:
    if isinstance(val, (list, tuple)) and len(val) >= 2:
        p0, p1 = float(val[0]), float(val[1])
        return max(0.0, min(1.0, p0 + (p1 - p0) * u))
    if val is None:
        return default
    return max(0.0, min(1.0, float(val)))


def _clip_poly_near(pts_cam: np.ndarray, near_z: float = 0.45) -> np.ndarray:
    """Clip a 3D polygon in camera space against z <= -near_z so huge overflowing terrain renders cleanly."""
    if len(pts_cam) == 0:
        return pts_cam
    # Inside means depth = -z >= near_z  (i.e. z <= -near_z)
    out: list[np.ndarray] = []
    n = len(pts_cam)
    for i in range(n):
        a = pts_cam[i]
        b = pts_cam[(i + 1) % n]
        da = -a[2] - near_z
        db = -b[2] - near_z
        if da >= 0.0:
            out.append(a)
            if db < 0.0:
                t = da / max(1e-6, da - db)
                out.append(a + (b - a) * t)
        elif db >= 0.0:
            t = da / max(1e-6, da - db)
            out.append(a + (b - a) * t)
    return np.asarray(out, dtype=np.float64) if out else np.empty((0, 3), dtype=np.float64)


def _draw_poly_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    pts3d: list[tuple[float, float, float]],
    fill_rgb: tuple[float, float, float],
    *,
    alpha: float = 1.0,
    outline_w: float = 2.4,
    clip_near: bool = True,
) -> bool:
    arr = np.asarray(pts3d, dtype=np.float64)
    cam_pts = cam.world_to_camera(arr)
    if clip_near:
        cam_pts = _clip_poly_near(cam_pts, near_z=0.45)
        if len(cam_pts) < 3:
            return False
    else:
        if float(np.min(-cam_pts[:, 2])) <= 0.35:
            return False
    depths = np.maximum(-cam_pts[:, 2], 0.35)
    f = cam.focal_px
    sx = cam.width * 0.5 + (cam_pts[:, 0] / depths) * f
    sy = cam.height * 0.5 - (cam_pts[:, 1] / depths) * f
    ctx.new_path()
    ctx.move_to(float(sx[0]), float(sy[0]))
    for i in range(1, len(sx)):
        ctx.line_to(float(sx[i]), float(sy[i]))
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
    segs: int = 36,
    wobble_seed: float = 0.0,
) -> list[tuple[float, float, float]]:
    pts: list[tuple[float, float, float]] = []
    for i in range(segs):
        a = (i / segs) * 2.0 * math.pi
        w = 1.0 + 0.055 * math.sin(a * 3.0 + wobble_seed) + 0.03 * math.cos(a * 5.0 - wobble_seed)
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
    segs: int = 36,
    wobble_seed: float = 0.0,
    outline_w: float = 2.6,
) -> None:
    bot = _ellipse_ring_3d(cx, y_bot, cz, rx_bot, rz_bot, segs=segs, wobble_seed=wobble_seed)
    top = _ellipse_ring_3d(cx, y_top, cz, rx_top, rz_top, segs=segs, wobble_seed=wobble_seed)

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
        nx = (mid[0] - cx) / max(0.1, rx_bot)
        shade_f = 0.90 + 0.14 * (-nx)
        quads.append((depth, [bot[i], bot[j], top[j], top[i]], shade_f))
    quads.sort(key=lambda it: it[0], reverse=True)
    for _, q, sf in quads:
        _draw_poly_3d(ctx, cam, q, _shade(side_rgb, sf), outline_w=0.0)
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
    ring = _ellipse_ring_3d(x, y + 0.015, z, rx, rz, segs=14)
    _draw_poly_3d(ctx, cam, ring, (0.06, 0.08, 0.12), alpha=alpha, outline_w=0.0)


def _draw_bush_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, r: float = 0.65) -> None:
    """Organic multi-lobed 3-tone leafy bush with scalloped foliage silhouette (no primitive 3-circle blobs!)."""
    p = cam.project_point((x, y + r * 0.42, z))
    if not p or p[2] <= 0.5:
        return
    _draw_shadow_disc_3d(ctx, cam, x + 0.10, y, z + 0.06, r * 1.25, r * 0.65, alpha=0.20)
    sx, sy, depth = p
    rp = max(7.0, r * cam.focal_px / depth)
    sw = max(1.8, min(3.0, rp * 0.075))

    def _scallop_bush(ox: float, oy: float, rx_b: float, ry_b: float, col: tuple[float, float, float], stroke: bool) -> None:
        ctx.new_path()
        ctx.move_to(sx + ox - rx_b, sy + oy + ry_b * 0.35)
        ctx.curve_to(sx + ox - rx_b * 1.12, sy + oy - ry_b * 0.25, sx + ox - rx_b * 0.65, sy + oy - ry_b * 0.78, sx + ox - rx_b * 0.32, sy + oy - ry_b * 0.55)
        ctx.curve_to(sx + ox - rx_b * 0.22, sy + oy - ry_b * 1.12, sx + ox + rx_b * 0.24, sy + oy - ry_b * 1.12, sx + ox + rx_b * 0.34, sy + oy - ry_b * 0.55)
        ctx.curve_to(sx + ox + rx_b * 0.68, sy + oy - ry_b * 0.78, sx + ox + rx_b * 1.12, sy + oy - ry_b * 0.22, sx + ox + rx_b, sy + oy + ry_b * 0.35)
        ctx.curve_to(sx + ox + rx_b * 0.65, sy + oy + ry_b * 0.56, sx + ox - rx_b * 0.65, sy + oy + ry_b * 0.56, sx + ox - rx_b, sy + oy + ry_b * 0.35)
        ctx.close_path()
        ctx.set_source_rgb(*col)
        if stroke:
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(sw)
            ctx.stroke()
        else:
            ctx.fill()

    # 3 layered foliage tones: deep shadow base -> mid lush green -> sunlit upper leaf crown
    _scallop_bush(0.0, rp * 0.06, rp * 1.12, rp * 0.86, (0.14, 0.46, 0.20), True)
    _scallop_bush(-rp * 0.04, -rp * 0.05, rp * 0.92, rp * 0.68, (0.22, 0.64, 0.26), False)
    _scallop_bush(-rp * 0.10, -rp * 0.20, rp * 0.62, rp * 0.44, (0.36, 0.78, 0.32), False)
    # Leafy notch accents & tiny berry cluster
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(max(1.2, sw * 0.65))
    for lx, ly in ((-rp * 0.42, -rp * 0.05), (rp * 0.32, -rp * 0.14), (0.0, rp * 0.10)):
        ctx.move_to(sx + lx - rp * 0.10, sy + ly)
        ctx.curve_to(sx + lx, sy + ly - rp * 0.12, sx + lx + rp * 0.08, sy + ly - rp * 0.08, sx + lx + rp * 0.12, sy + ly)
        ctx.stroke()
    for bx, by in ((-rp * 0.30, -rp * 0.18), (-rp * 0.20, -rp * 0.12), (rp * 0.28, -rp * 0.02)):
        ctx.arc(sx + bx, sy + by, max(1.8, rp * 0.075), 0, 2.0 * math.pi)
        ctx.set_source_rgb(0.95, 0.36, 0.32)
        ctx.fill()


def _draw_cave_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, scale: float = 1.0) -> None:
    """Organic irregular rocky mountain cliff with moss ridge, stone strata, and deep 2-layer cave mouth."""
    p_base = cam.project_point((x, y, z))
    if not p_base or p_base[2] <= 0.6:
        return
    sx, sy, depth = p_base
    u = max(14.0, scale * cam.focal_px / depth)
    w = u * 4.4
    h = u * 3.1
    sw = max(2.2, min(3.4, u * 0.09))

    # Irregular jagged craggy rock mountain silhouette (NOT a flat trapezoid!)
    ctx.new_path()
    ctx.move_to(sx - w * 0.56, sy)
    ctx.line_to(sx - w * 0.46, sy - h * 0.54)
    ctx.line_to(sx - w * 0.30, sy - h * 0.78)
    ctx.line_to(sx - w * 0.10, sy - h * 0.96)
    ctx.line_to(sx + w * 0.12, sy - h * 1.00)
    ctx.line_to(sx + w * 0.34, sy - h * 0.80)
    ctx.line_to(sx + w * 0.48, sy - h * 0.50)
    ctx.line_to(sx + w * 0.56, sy)
    ctx.close_path()
    ctx.set_source_rgb(0.46, 0.49, 0.55)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(sw)
    ctx.stroke()

    # Left sunlit rocky facet plane
    ctx.new_path()
    ctx.move_to(sx - w * 0.54, sy - sw * 0.5)
    ctx.line_to(sx - w * 0.45, sy - h * 0.54)
    ctx.line_to(sx - w * 0.29, sy - h * 0.77)
    ctx.line_to(sx - w * 0.10, sy - h * 0.94)
    ctx.line_to(sx - w * 0.16, sy - h * 0.56)
    ctx.line_to(sx - w * 0.28, sy - sw * 0.5)
    ctx.close_path()
    ctx.set_source_rgb(0.58, 0.62, 0.68)
    ctx.fill()

    # Right deep shadow rocky facet plane
    ctx.new_path()
    ctx.move_to(sx + w * 0.12, sy - h * 0.98)
    ctx.line_to(sx + w * 0.33, sy - h * 0.79)
    ctx.line_to(sx + w * 0.47, sy - h * 0.50)
    ctx.line_to(sx + w * 0.54, sy - sw * 0.5)
    ctx.line_to(sx + w * 0.26, sy - sw * 0.5)
    ctx.line_to(sx + w * 0.20, sy - h * 0.58)
    ctx.close_path()
    ctx.set_source_rgb(0.36, 0.39, 0.45)
    ctx.fill()

    # Moss/grass tuft along upper rock ledge
    ctx.new_path()
    ctx.move_to(sx - w * 0.28, sy - h * 0.78)
    ctx.curve_to(sx - w * 0.12, sy - h * 0.98, sx + w * 0.14, sy - h * 1.02, sx + w * 0.28, sy - h * 0.80)
    ctx.curve_to(sx + w * 0.10, sy - h * 0.72, sx - w * 0.12, sy - h * 0.70, sx - w * 0.28, sy - h * 0.78)
    ctx.close_path()
    ctx.set_source_rgb(0.30, 0.62, 0.28)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(max(1.6, sw * 0.75))
    ctx.stroke()

    # Rugged 2-layer cave entrance (outer slate overhang + deep pitch-black interior depth!)
    ctx.new_path()
    ctx.move_to(sx - w * 0.22, sy)
    ctx.line_to(sx - w * 0.20, sy - h * 0.36)
    ctx.line_to(sx - w * 0.08, sy - h * 0.54)
    ctx.line_to(sx + w * 0.09, sy - h * 0.52)
    ctx.line_to(sx + w * 0.21, sy - h * 0.34)
    ctx.line_to(sx + w * 0.23, sy)
    ctx.close_path()
    ctx.set_source_rgb(0.18, 0.20, 0.27)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(sw)
    ctx.stroke()

    ctx.new_path()
    ctx.move_to(sx - w * 0.15, sy)
    ctx.line_to(sx - w * 0.13, sy - h * 0.30)
    ctx.line_to(sx - w * 0.04, sy - h * 0.44)
    ctx.line_to(sx + w * 0.07, sy - h * 0.42)
    ctx.line_to(sx + w * 0.15, sy - h * 0.28)
    ctx.line_to(sx + w * 0.16, sy)
    ctx.close_path()
    ctx.set_source_rgb(0.07, 0.08, 0.12)
    ctx.fill()

    # Stone crack lines
    ctx.set_source_rgba(0.20, 0.22, 0.28, 0.75)
    ctx.set_line_width(max(1.5, sw * 0.65))
    for (x0, y0, x1, y1) in ((-0.36, -0.44, -0.24, -0.34), (0.28, -0.58, 0.38, -0.46), (-0.18, -0.66, -0.06, -0.60)):
        ctx.move_to(sx + w * x0, sy + h * y0)
        ctx.line_to(sx + w * x1, sy + h * y1)
        ctx.stroke()


def _draw_tarp_shelter_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, scale: float = 1.0) -> None:
    """Large 3D blue canvas tarp stretched over 4 wooden corner poles with 2-tone fold shading."""
    w = 3.6 * scale
    d = 2.4 * scale
    h_side = 1.55 * scale
    h_peak = 2.15 * scale
    hw, hd = w * 0.5, d * 0.5
    _draw_shadow_disc_3d(ctx, cam, x, y, z + 0.15, hw * 1.15, hd * 1.05, alpha=0.20)
    pole_col = (0.56, 0.36, 0.20)
    # 4 corner wooden poles
    for px_p, pz_p in ((x - hw, z - hd), (x + hw, z - hd), (x - hw, z + hd), (x + hw, z + hd)):
        _draw_poly_3d(ctx, cam, [(px_p - 0.06, y, pz_p), (px_p + 0.06, y, pz_p), (px_p + 0.06, y + h_side, pz_p), (px_p - 0.06, y + h_side, pz_p)], pole_col, outline_w=2.0)
    # Blue 2-tone pitched tarp roof (back slope, left/right front slopes with ridge crease)
    blue_main = (0.24, 0.52, 0.88)
    blue_dark = (0.18, 0.42, 0.76)
    ridge_b = (x, y + h_peak, z - hd * 0.65)
    ridge_f = (x, y + h_peak, z + hd * 0.65)
    _draw_poly_3d(ctx, cam, [(x - hw - 0.15, y + h_side, z - hd), ridge_b, ridge_f, (x - hw - 0.15, y + h_side, z + hd)], blue_main, outline_w=2.4)
    _draw_poly_3d(ctx, cam, [ridge_b, (x + hw + 0.15, y + h_side, z - hd), (x + hw + 0.15, y + h_side, z + hd), ridge_f], blue_dark, outline_w=2.4)
    # Front triangular gable shadow under tarp
    _draw_poly_3d(ctx, cam, [(x - hw - 0.15, y + h_side, z + hd), (x + hw + 0.15, y + h_side, z + hd), ridge_f], (0.20, 0.46, 0.82), outline_w=2.2)


def _draw_warehouse_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, scale: float = 1.0, label: str = "STORAGE") -> None:
    """Wooden stilt storage hut with sloped green roof and crisp signboard (inspired by reference KHO)."""
    w = 2.6 * scale
    d = 2.0 * scale
    stilt_h = 0.72 * scale
    wall_h = 1.45 * scale
    roof_h = 0.95 * scale
    hw, hd = w * 0.5, d * 0.5
    _draw_shadow_disc_3d(ctx, cam, x + 0.15, y, z + 0.12, hw * 1.15, hd * 1.05, alpha=0.22)
    wood_dark = (0.50, 0.34, 0.20)
    wood_wall = (0.80, 0.60, 0.36)
    wood_side = (0.68, 0.49, 0.28)
    roof_green = (0.48, 0.68, 0.28)
    # 4 wooden stilts
    for px_s, pz_s in ((x - hw * 0.85, z - hd * 0.8), (x + hw * 0.85, z - hd * 0.8), (x - hw * 0.85, z + hd * 0.8), (x + hw * 0.85, z + hd * 0.8)):
        _draw_poly_3d(ctx, cam, [(px_s - 0.08, y, pz_s), (px_s + 0.08, y, pz_s), (px_s + 0.08, y + stilt_h, pz_s), (px_s - 0.08, y + stilt_h, pz_s)], wood_dark, outline_w=2.0)
    # Side & front wooden walls
    y1, y2 = y + stilt_h, y + stilt_h + wall_h
    _draw_poly_3d(ctx, cam, [(x + hw, y1, z - hd), (x + hw, y1, z + hd), (x + hw, y2, z + hd), (x + hw, y2, z - hd)], wood_side, outline_w=2.4)
    _draw_poly_3d(ctx, cam, [(x - hw, y1, z + hd), (x + hw, y1, z + hd), (x + hw, y2, z + hd), (x - hw, y2, z + hd)], wood_wall, outline_w=2.4)
    # Vertical plank lines on front wall
    ctx.set_source_rgba(_INK[0], _INK[1], _INK[2], 0.38)
    ctx.set_line_width(1.6)
    for k in range(1, 6):
        px_l = x - hw + (w * k / 6.0)
        p0 = cam.project_point((px_l, y1, z + hd + 0.01))
        p1 = cam.project_point((px_l, y2, z + hd + 0.01))
        if p0 and p1 and p0[2] > 0.5:
            ctx.move_to(p0[0], p0[1])
            ctx.line_to(p1[0], p1[1])
            ctx.stroke()
    # Pitched green roof
    y_peak = y2 + roof_h
    _draw_poly_3d(ctx, cam, [(x - hw - 0.22, y2, z - hd - 0.15), (x, y_peak, z - hd - 0.15), (x, y_peak, z + hd + 0.15), (x - hw - 0.22, y2, z + hd + 0.15)], _shade(roof_green, 1.06), outline_w=2.4)
    _draw_poly_3d(ctx, cam, [(x, y_peak, z - hd - 0.15), (x + hw + 0.22, y2, z - hd - 0.15), (x + hw + 0.22, y2, z + hd + 0.15), (x, y_peak, z + hd + 0.15)], _shade(roof_green, 0.88), outline_w=2.4)
    _draw_poly_3d(ctx, cam, [(x - hw - 0.22, y2, z + hd + 0.15), (x + hw + 0.22, y2, z + hd + 0.15), (x, y_peak, z + hd + 0.15)], roof_green, outline_w=2.4)
    # Crisp white signboard on front wall
    _draw_poly_3d(ctx, cam, [(x - hw * 0.62, y1 + wall_h * 0.24, z + hd + 0.04), (x + hw * 0.62, y1 + wall_h * 0.24, z + hd + 0.04), (x + hw * 0.62, y1 + wall_h * 0.74, z + hd + 0.04), (x - hw * 0.62, y1 + wall_h * 0.74, z + hd + 0.04)], (0.99, 0.98, 0.94), outline_w=2.2)
    pc = cam.project_point((x, y1 + wall_h * 0.49, z + hd + 0.06))
    if pc and pc[2] > 0.6:
        fsz = max(9.0, min(28.0, 0.34 * scale * cam.focal_px / pc[2]))
        ctx.save()
        ctx.select_font_face("Arial", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(fsz)
        ext = ctx.text_extents(label)
        ctx.move_to(pc[0] - ext.width * 0.5 - ext.x_bearing, pc[1] + ext.height * 0.4)
        ctx.set_source_rgb(0.76, 0.22, 0.16)
        ctx.show_text(label)
        ctx.restore()


def _draw_rock_divider_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, count: int = 4) -> None:
    """Line of faceted boulders dividing Solo vs Crowd territory (inspired by reference split)."""
    for i in range(count):
        rz_i = z - 2.6 + i * 1.85
        rx_i = x + math.sin(i * 1.4) * 0.32
        _draw_rock_3d(ctx, cam, rx_i, y, rz_i, r=0.88 + (i % 2) * 0.16)


def _draw_palm_tree_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    x: float,
    y: float,
    z: float,
    height: float = 3.8,
    lean_x: float = 0.65,
    t: float = 0.0,
    wind: float = 1.0,
) -> None:
    """Organic curved palm tree with scalloped bark trunk, feathered notched fronds, and central leaf midribs."""
    _draw_shadow_disc_3d(ctx, cam, x + lean_x * 0.5, y, z + 0.2, 1.35, 0.62, alpha=0.18)
    sway = math.sin(t * (2.2 * wind) + x * 0.5) * (0.10 * wind) + (0.28 * (wind - 1.0))
    segs = 7
    prev_l = (x - 0.22, y, z)
    prev_r = (x + 0.22, y, z)
    top_pt = (x + lean_x + sway, y + height, z)
    for i in range(1, segs + 1):
        u = i / segs
        w_half = 0.22 * (1.0 - 0.52 * u)
        cx_s = x + (lean_x + sway) * (u ** 1.35)
        cy_s = y + height * u
        cur_l = (cx_s - w_half, cy_s, z)
        cur_r = (cx_s + w_half, cy_s, z)
        bark = (0.58, 0.39, 0.23) if i % 2 == 0 else (0.50, 0.33, 0.19)
        _draw_poly_3d(ctx, cam, [prev_l, prev_r, cur_r, cur_l], bark, outline_w=1.9)
        prev_l, prev_r = cur_l, cur_r

    tx, ty, tz = top_pt
    for dx_c, dy_c, dz_c in ((-0.18, -0.15, 0.14), (0.16, -0.17, 0.12), (0.0, -0.24, 0.18)):
        p = cam.project_point((tx + dx_c, ty + dy_c, tz + dz_c))
        if p and p[2] > 0.5:
            r_px = max(3.5, 0.16 * cam.focal_px / p[2])
            ctx.arc(p[0], p[1], r_px, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.42, 0.25, 0.13)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()

    # 6 feathered palm fronds with notched leaflets + central midrib (gân lá)!
    p_top = cam.project_point((tx, ty + 0.06, tz))
    if p_top and p_top[2] > 0.5:
        frond_angles = (-2.70, -2.08, -1.38, -0.52, 0.22, 0.96)
        for idx_f, ang in enumerate(frond_angles):
            a = ang + math.sin(t * (2.3 * wind) + idx_f) * (0.06 * wind)
            p_mid = cam.project_point((tx + math.cos(a) * 1.18, ty + 0.74, tz + math.sin(a) * 0.52))
            p_tip = cam.project_point((tx + math.cos(a) * 2.32, ty - 0.56, tz + math.sin(a) * 0.95))
            if not (p_mid and p_tip and p_mid[2] > 0.5 and p_tip[2] > 0.5):
                continue
            leaf_col = (0.34, 0.74, 0.28) if idx_f % 2 == 0 else (0.24, 0.62, 0.23)
            thick = max(6.0, 0.34 * cam.focal_px / p_mid[2])
            mx1, my1 = (p_top[0] + p_mid[0]) * 0.5, (p_top[1] + p_mid[1]) * 0.5
            mx2, my2 = (p_mid[0] + p_tip[0]) * 0.5, (p_mid[1] + p_tip[1]) * 0.5
            # Feathered silhouette with serrated leaflet notches along underside
            ctx.new_path()
            ctx.move_to(p_top[0], p_top[1])
            ctx.curve_to(p_mid[0], p_mid[1] - thick * 0.88, mx2, p_mid[1] - thick * 0.22, p_tip[0], p_tip[1])
            ctx.line_to(mx2 + (p_tip[0] - p_mid[0]) * 0.08, my2 + thick * 0.45)
            ctx.line_to(mx2, my2 + thick * 0.14)
            ctx.line_to(p_mid[0], p_mid[1] + thick * 0.64)
            ctx.line_to(mx1, my1 + thick * 0.22)
            ctx.line_to(mx1, my1 + thick * 0.52)
            ctx.line_to(p_top[0], p_top[1])
            ctx.close_path()
            ctx.set_source_rgb(*leaf_col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(max(1.6, min(2.8, thick * 0.13)))
            ctx.stroke()
            # Central midrib spine (gân lá)
            ctx.new_path()
            ctx.move_to(p_top[0], p_top[1])
            ctx.curve_to(p_mid[0], p_mid[1] - thick * 0.12, mx2, my2 - thick * 0.05, p_tip[0], p_tip[1])
            ctx.set_source_rgba(0.14, 0.40, 0.14, 0.78)
            ctx.set_line_width(max(1.2, thick * 0.09))
            ctx.stroke()


def _draw_tent_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    x: float,
    y: float,
    z: float,
    scale: float = 1.0,
    build_progress: float = 1.0,
) -> None:
    """Step-by-step animated 3D A-frame tent: 0..0.35 poles -> 0.35..0.85 canvas draping -> 0.85..1.0 finished!"""
    p = max(0.0, min(1.0, build_progress))
    if p <= 0.02:
        return
    w = 2.0 * scale
    h = 1.55 * scale
    d = 2.35 * scale
    hw, hd = w * 0.5, d * 0.5
    _draw_shadow_disc_3d(ctx, cam, x + 0.14, y, z + 0.10, w * 0.72 * min(1.0, p * 1.4), d * 0.62 * min(1.0, p * 1.4), alpha=0.22)

    # Step 1: Wooden A-frame poles & ridge pole
    pole_h = h * min(1.0, p / 0.35)
    pole_col = (0.54, 0.35, 0.20)
    for zp in (z - hd, z + hd):
        # Left & right A-frame sticks
        _draw_poly_3d(ctx, cam, [(x - hw - 0.06, y, zp), (x - hw + 0.06, y, zp), (x + 0.05, y + pole_h, zp), (x - 0.05, y + pole_h, zp)], pole_col, outline_w=2.0)
        _draw_poly_3d(ctx, cam, [(x + hw - 0.06, y, zp), (x + hw + 0.06, y, zp), (x + 0.05, y + pole_h, zp), (x - 0.05, y + pole_h, zp)], pole_col, outline_w=2.0)
    if p >= 0.25:
        _draw_poly_3d(ctx, cam, [(x - 0.06, y + pole_h - 0.06, z - hd), (x + 0.06, y + pole_h - 0.06, z - hd), (x + 0.06, y + pole_h + 0.06, z + hd), (x - 0.06, y + pole_h + 0.06, z + hd)], pole_col, outline_w=2.0)

    # Step 2: Orange canvas rising/draping over the wooden frame + fabric fold lines + guy-line ropes & pegs!
    if p > 0.32:
        cv = max(0.0, min(1.0, (p - 0.32) / 0.55))
        y_top = y + h * (0.28 + 0.72 * cv)
        canvas_main = (0.95, 0.47, 0.20)
        canvas_side = (0.80, 0.36, 0.15)
        canvas_dark = (0.14, 0.16, 0.24)
        _draw_poly_3d(ctx, cam, [(x + hw, y, z + hd), (x + hw, y, z - hd), (x, y_top, z - hd), (x, y_top, z + hd)], canvas_side, outline_w=2.4)
        _draw_poly_3d(ctx, cam, [(x - hw, y, z - hd), (x - hw, y, z + hd), (x, y_top, z + hd), (x, y_top, z - hd)], canvas_main, outline_w=2.4)
        # Diagonal fabric folds (nếp vải) on side slope
        ctx.set_source_rgba(0.62, 0.24, 0.08, 0.55)
        ctx.set_line_width(1.8)
        for fz in (-0.35, 0.25):
            pa = cam.project_point((x - hw * 0.15, y + (y_top - y) * 0.85, z + hd * fz))
            pb = cam.project_point((x - hw * 0.88, y + (y_top - y) * 0.15, z + hd * (fz + 0.18)))
            if pa and pb and pa[2] > 0.5:
                ctx.move_to(pa[0], pa[1])
                ctx.line_to(pb[0], pb[1])
                ctx.stroke()
        # Guy-line ropes & wooden pegs staked into the sand (dây buộc & cọc)
        ctx.set_source_rgb(0.86, 0.78, 0.58)
        ctx.set_line_width(1.8)
        for rx_s, rz_s, px_g in ((-hw, hd * 0.8, -hw - 0.52), (hw, hd * 0.8, hw + 0.52), (-hw, -hd * 0.8, -hw - 0.50)):
            pa = cam.project_point((x + rx_s * 0.82, y + (y_top - y) * 0.35, z + rz_s))
            pb = cam.project_point((x + px_g, y + 0.02, z + rz_s))
            if pa and pb and pa[2] > 0.5 and pb[2] > 0.5:
                ctx.move_to(pa[0], pa[1])
                ctx.line_to(pb[0], pb[1])
                ctx.stroke()
                ctx.arc(pb[0], pb[1], 3.0, 0, 2.0 * math.pi)
                ctx.set_source_rgb(0.46, 0.28, 0.14)
                ctx.fill()
                ctx.set_source_rgb(0.86, 0.78, 0.58)
        # Step 3: Front flap + dark entrance doorway + lashed rope knot at ridge apex
        if p >= 0.72:
            _draw_poly_3d(ctx, cam, [(x - hw, y, z + hd), (x + hw, y, z + hd), (x, y_top, z + hd)], _shade(canvas_main, 1.06), outline_w=2.4)
            _draw_poly_3d(ctx, cam, [(x - hw * 0.42, y, z + hd + 0.02), (x + hw * 0.42, y, z + hd + 0.02), (x, y_top * 0.68, z + hd + 0.02)], canvas_dark, outline_w=2.0)
            # Rolled flap highlight edge
            _draw_poly_3d(ctx, cam, [(x + hw * 0.38, y, z + hd + 0.04), (x + hw * 0.50, y, z + hd + 0.04), (x + hw * 0.10, y_top * 0.68, z + hd + 0.04), (x, y_top * 0.68, z + hd + 0.04)], (0.98, 0.64, 0.32), outline_w=1.8)


def _draw_campfire_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    x: float,
    y: float,
    z: float,
    t: float = 0.0,
    lit_progress: float = 1.0,
) -> None:
    lp = max(0.0, min(1.0, lit_progress))
    if lp <= 0.02:
        return
    _draw_shadow_disc_3d(ctx, cam, x, y, z, 0.68, 0.48, alpha=0.22)
    for i in range(8):
        a = (i / 8.0) * 2.0 * math.pi
        p = cam.project_point((x + math.cos(a) * 0.48, y + 0.09, z + math.sin(a) * 0.36))
        if p and p[2] > 0.5:
            r = max(3.5, 0.13 * cam.focal_px / p[2])
            ctx.arc(p[0], p[1], r, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.46, 0.48, 0.52)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()
    _draw_poly_3d(ctx, cam, [(x - 0.38, y + 0.05, z - 0.12), (x + 0.38, y + 0.16, z + 0.12), (x + 0.38, y + 0.27, z + 0.12), (x - 0.38, y + 0.16, z - 0.12)], (0.46, 0.28, 0.16), outline_w=2.0)
    _draw_poly_3d(ctx, cam, [(x - 0.36, y + 0.16, z + 0.14), (x + 0.36, y + 0.05, z - 0.14), (x + 0.36, y + 0.16, z - 0.14), (x - 0.36, y + 0.27, z + 0.14)], (0.38, 0.22, 0.12), outline_w=2.0)

    if lp > 0.30:
        f_scale = min(1.0, (lp - 0.30) / 0.55)
        p = cam.project_point((x, y + 0.20, z))
        if p and p[2] > 0.5:
            f_h = max(12.0, (0.88 * f_scale + 0.10 * math.sin(t * 14.0)) * cam.focal_px / p[2])
            f_w = f_h * 0.50
            fx, fy = p[0], p[1]
            sway = math.sin(t * 11.0) * f_w * 0.15
            # Warm radial ambient fire glow cast onto surrounding sand & scene!
            glow_r = f_h * 2.4
            rg = cairo.RadialGradient(fx, fy - f_h * 0.3, f_w * 0.2, fx, fy - f_h * 0.2, glow_r)
            rg.add_color_stop_rgba(0.0, 1.0, 0.62, 0.18, 0.34 * f_scale)
            rg.add_color_stop_rgba(0.5, 1.0, 0.46, 0.12, 0.14 * f_scale)
            rg.add_color_stop_rgba(1.0, 1.0, 0.40, 0.10, 0.0)
            ctx.set_source(rg)
            ctx.arc(fx, fy - f_h * 0.2, glow_r, 0, 2.0 * math.pi)
            ctx.fill()
            # Rising glowing ember sparks
            for k in range(4):
                eu = ((t * 1.15 + k * 0.27) % 1.0)
                ex_s = fx + math.sin(eu * 6.0 + k * 2.1) * f_w * 0.85
                ey_s = fy - f_h * (0.65 + eu * 1.25)
                ctx.arc(ex_s, ey_s, max(1.6, f_w * 0.075 * (1.0 - eu * 0.5)), 0, 2.0 * math.pi)
                ctx.set_source_rgba(1.0, 0.88, 0.28, 0.92 * (1.0 - eu))
                ctx.fill()
            # Crisp white curved cartoon smoke wisps (reference style!)
            for k in range(3):
                su = ((t * 0.65 + k * 0.33) % 1.0)
                sy_w = fy - f_h * (1.05 + su * 1.05)
                sx_w = fx + (k - 1) * f_w * 0.55 + math.sin(su * 4.5 + k) * f_w * 0.22
                rw = f_w * (0.24 + su * 0.14)
                ctx.set_source_rgba(0.98, 0.99, 1.0, 0.88 * (1.0 - su))
                ctx.set_line_width(max(2.0, f_w * 0.07))
                ctx.arc(sx_w, sy_w, rw, math.pi * 0.65, math.pi * 1.45)
                ctx.stroke()
            # 3-layer cartoon flame (outer deep orange-red -> mid bright orange -> inner golden yellow)
            ctx.new_path()
            ctx.move_to(fx - f_w, fy)
            ctx.curve_to(fx - f_w * 1.18, fy - f_h * 0.58, fx + sway, fy - f_h * 0.92, fx + sway, fy - f_h)
            ctx.curve_to(fx + f_w * 0.92, fy - f_h * 0.68, fx + f_w * 1.16, fy - f_h * 0.36, fx + f_w, fy)
            ctx.close_path()
            ctx.set_source_rgb(0.94, 0.30, 0.10)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.2)
            ctx.stroke()
            # Mid bright orange flame
            ctx.new_path()
            ctx.move_to(fx - f_w * 0.72, fy)
            ctx.curve_to(fx - f_w * 0.76, fy - f_h * 0.45, fx + sway * 0.7, fy - f_h * 0.76, fx + sway * 0.7, fy - f_h * 0.80)
            ctx.curve_to(fx + f_w * 0.68, fy - f_h * 0.50, fx + f_w * 0.74, fy - f_h * 0.24, fx + f_w * 0.72, fy)
            ctx.close_path()
            ctx.set_source_rgb(0.99, 0.58, 0.16)
            ctx.fill()
            # Inner golden yellow core
            ctx.new_path()
            ctx.move_to(fx - f_w * 0.44, fy)
            ctx.curve_to(fx - f_w * 0.42, fy - f_h * 0.34, fx + sway * 0.45, fy - f_h * 0.52, fx + sway * 0.45, fy - f_h * 0.56)
            ctx.curve_to(fx + f_w * 0.42, fy - f_h * 0.34, fx + f_w * 0.44, fy - f_h * 0.18, fx + f_w * 0.44, fy)
            ctx.close_path()
            ctx.set_source_rgb(1.0, 0.88, 0.30)
            ctx.fill()


def _draw_resource_3d(ctx: cairo.Context, cam: Camera3D, kind: str, x: float, y: float, z: float, t: float = 0.0, jump: bool = False) -> None:
    jy = abs(math.sin(t * 5.2 + x)) * 0.55 if jump else 0.0
    p = cam.project_point((x, y + 0.16 + jy, z))
    if not p or p[2] <= 0.5:
        return
    sx, sy, depth = p
    unit = max(6.0, 0.25 * cam.focal_px / depth)
    if kind == "firewood_3d":
        # Detailed stacked logs with bark grain lines & cream oval cut cross-sections with wood rings!
        for idx_l, (dx_l, dy_l) in enumerate(((-unit * 0.15, 0.0), (unit * 0.15, 0.0), (0.0, -unit * 0.58))):
            lx0 = sx - unit * 1.35 + dx_l
            ly0 = sy + dy_l - unit * 0.42
            lw, lh = unit * 2.55, unit * 0.66
            ctx.new_path()
            ctx.rectangle(lx0, ly0, lw, lh)
            ctx.set_source_rgb(0.52, 0.33, 0.18) if idx_l % 2 == 0 else ctx.set_source_rgb(0.45, 0.28, 0.15)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()
            # Bark grain lines
            ctx.set_source_rgba(0.26, 0.15, 0.08, 0.65)
            ctx.set_line_width(1.2)
            ctx.move_to(lx0 + lw * 0.14, ly0 + lh * 0.38)
            ctx.line_to(lx0 + lw * 0.72, ly0 + lh * 0.38)
            ctx.stroke()
            # Cream cut cross-section oval + inner growth ring on right end
            ctx.save()
            ctx.translate(lx0 + lw, ly0 + lh * 0.5)
            ctx.scale(lh * 0.36, lh * 0.50)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.set_source_rgb(0.88, 0.74, 0.52)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.6)
            ctx.stroke()
            ctx.arc(lx0 + lw, ly0 + lh * 0.5, max(1.5, lh * 0.16), 0, 2.0 * math.pi)
            ctx.set_source_rgba(0.58, 0.40, 0.22, 0.75)
            ctx.set_line_width(1.1)
            ctx.stroke()
    elif kind == "coconut_3d":
        for dx_c, dy_c in ((-unit * 0.52, 0.0), (unit * 0.52, 0.0), (0.0, -unit * 0.68)):
            rc = unit * 0.56
            ctx.save()
            ctx.translate(sx + dx_c, sy + dy_c)
            ctx.scale(rc * 1.08, rc * 0.94)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.set_source_rgb(0.45, 0.27, 0.14)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()
            # 3-dot shell detail
            ctx.set_source_rgb(0.24, 0.14, 0.07)
            for ox, oy in ((-rc * 0.22, -rc * 0.16), (rc * 0.18, -rc * 0.16), (0.0, rc * 0.14)):
                ctx.arc(sx + dx_c + ox, sy + dy_c + oy, max(1.2, rc * 0.12), 0, 2.0 * math.pi)
                ctx.fill()
    elif kind == "fish_3d":
        # Detailed cartoon fish with dorsal fin, forked tail, pectoral fin, gill curve & glossy eye!
        ctx.save()
        ctx.translate(sx, sy)
        if jump:
            ctx.rotate(math.cos(t * 5.2 + x) * 0.35)
        # Dorsal fin
        ctx.move_to(-unit * 0.15, -unit * 0.42)
        ctx.curve_to(unit * 0.05, -unit * 0.92, unit * 0.52, -unit * 0.85, unit * 0.56, -unit * 0.36)
        ctx.close_path()
        ctx.set_source_rgb(0.18, 0.58, 0.84)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.6)
        ctx.stroke()
        # Forked tail fin
        ctx.move_to(unit * 0.82, 0.0)
        ctx.line_to(unit * 1.52, -unit * 0.58)
        ctx.line_to(unit * 1.30, 0.0)
        ctx.line_to(unit * 1.52, unit * 0.58)
        ctx.close_path()
        ctx.set_source_rgb(0.18, 0.58, 0.84)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.7)
        ctx.stroke()
        # Organic fish body
        ctx.new_path()
        ctx.move_to(-unit * 1.05, 0.0)
        ctx.curve_to(-unit * 0.72, -unit * 0.62, unit * 0.50, -unit * 0.62, unit * 0.92, 0.0)
        ctx.curve_to(unit * 0.50, unit * 0.62, -unit * 0.72, unit * 0.62, -unit * 1.05, 0.0)
        ctx.close_path()
        ctx.set_source_rgb(0.28, 0.74, 0.94)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.9)
        ctx.stroke()
        # Belly highlight & gill arc
        ctx.move_to(-unit * 0.65, unit * 0.22)
        ctx.curve_to(-unit * 0.15, unit * 0.44, unit * 0.42, unit * 0.38, unit * 0.62, unit * 0.14)
        ctx.set_source_rgba(0.84, 0.96, 1.0, 0.75)
        ctx.set_line_width(max(1.5, unit * 0.14))
        ctx.stroke()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.5)
        ctx.arc(-unit * 0.18, 0.0, unit * 0.28, -0.8, 0.8)
        ctx.stroke()
        # Eye
        ctx.arc(-unit * 0.55, -unit * 0.10, max(2.2, unit * 0.15), 0, 2.0 * math.pi)
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.fill()
        ctx.arc(-unit * 0.58, -unit * 0.10, max(1.3, unit * 0.085), 0, 2.0 * math.pi)
        ctx.set_source_rgb(*_INK)
        ctx.fill()
        ctx.restore()


def _draw_rock_3d(ctx: cairo.Context, cam: Camera3D, x: float, y: float, z: float, r: float = 0.75) -> None:
    _draw_shadow_disc_3d(ctx, cam, x + 0.10, y, z + 0.08, r * 1.15, r * 0.72, alpha=0.18)
    _draw_slab_3d(
        ctx, cam, x, y, y + r * 0.74, z,
        r, r * 0.76, r * 0.66, r * 0.50,
        (0.62, 0.66, 0.70), (0.48, 0.52, 0.58),
        segs=7, wobble_seed=x * 2.3, outline_w=2.2,
    )


def _default_world_environment_props() -> list[dict[str, Any]]:
    """Rich multi-zone 3D island environment (palm grove, rocky hill + cave, bushes, rocks) — no pre-built camp!"""
    return [
        # Rocky Hill & Cave zone (back-right)
        {"type": "cave_3d", "position": [7.5, 0.55, -7.8], "scale": 1.35},
        # Lush Palm Grove (center-left & center-back)
        {"type": "palm_3d", "position": [-14.2, 0.0, -3.5], "height": 4.2, "lean_x": -0.85},
        {"type": "palm_3d", "position": [-10.8, 0.55, -5.8], "height": 4.8, "lean_x": -0.55},
        {"type": "palm_3d", "position": [-7.4, 0.55, -7.2], "height": 5.0, "lean_x": 0.45},
        {"type": "palm_3d", "position": [-3.6, 0.55, -8.4], "height": 5.2, "lean_x": -0.35},
        {"type": "palm_3d", "position": [0.6, 0.55, -7.6], "height": 4.7, "lean_x": 0.65},
        {"type": "palm_3d", "position": [3.8, 0.55, -6.4], "height": 4.3, "lean_x": 0.75},
        {"type": "palm_3d", "position": [13.5, 0.0, -4.6], "height": 4.0, "lean_x": 0.80},
        {"type": "palm_3d", "position": [17.2, 0.0, -1.8], "height": 3.7, "lean_x": 0.65},
        {"type": "palm_3d", "position": [-17.6, 0.0, 1.2], "height": 3.6, "lean_x": -0.70},
        # Leafy Cartoon Bushes scattered across zones
        {"type": "bush_3d", "position": [-15.8, 0.0, 1.8], "radius": 0.85},
        {"type": "bush_3d", "position": [-9.6, 0.55, -3.2], "radius": 0.90},
        {"type": "bush_3d", "position": [-5.2, 0.55, -3.8], "radius": 0.95},
        {"type": "bush_3d", "position": [-0.8, 0.55, -3.6], "radius": 0.88},
        {"type": "bush_3d", "position": [3.6, 0.55, -3.4], "radius": 0.82},
        {"type": "bush_3d", "position": [11.8, 0.0, -3.6], "radius": 0.85},
        {"type": "bush_3d", "position": [18.4, 0.0, 2.2], "radius": 0.78},
        {"type": "bush_3d", "position": [-16.8, 0.0, 5.8], "radius": 0.72},
        # Multi-layer Beach & Hill Rocks
        {"type": "rock_3d", "position": [-17.4, 0.0, 4.6], "radius": 0.95},
        {"type": "rock_3d", "position": [-8.2, 0.0, 5.4], "radius": 0.75},
        {"type": "rock_3d", "position": [2.2, 0.0, 4.2], "radius": 0.82},
        {"type": "rock_3d", "position": [4.6, 0.55, -5.8], "radius": 1.05},
        {"type": "rock_3d", "position": [11.2, 0.55, -6.2], "radius": 1.15},
        {"type": "rock_3d", "position": [19.5, 0.0, 4.8], "radius": 0.90},
    ]


def render_island_3d_frame(
    scene: dict[str, Any],
    local_t: float,
    scene_dur: float,
    out_w: int,
    out_h: int,
) -> Image.Image:
    """Render 3.5x multi-zone stylized 3D desert island with animated actions, Hero (Story face), and spread 100+ crowd."""
    u = max(0.0, min(1.0, local_t / max(0.01, scene_dur)))
    cam_cfg = dict(scene.get("camera_3d") or scene.get("camera") or {})
    if "pos_start" not in cam_cfg and "position" not in cam_cfg and "preset" not in cam_cfg:
        # Wide island overview showing all 6 zones
        cam_cfg["pos_start"] = [0.0, 12.8, 37.5]
        cam_cfg["pos_end"] = [0.0, 11.5, 34.0]
        cam_cfg["pitch_start"] = -17.5
        cam_cfg["pitch_end"] = -16.5
        cam_cfg["fov"] = 45.0
    cam = evaluate_camera_3d(cam_cfg, u, out_w, out_h)

    tod = str(scene.get("time_of_day", "day")).strip().lower()
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # 1. Sky gradient + sun + puffy cartoon clouds
    sky_grad = cairo.LinearGradient(0, 0, 0, out_h * 0.54)
    if tod == "sunset":
        sky_grad.add_color_stop_rgb(0.0, 0.24, 0.30, 0.56)
        sky_grad.add_color_stop_rgb(0.55, 0.92, 0.52, 0.34)
        sky_grad.add_color_stop_rgb(1.0, 0.99, 0.80, 0.48)
    elif tod == "storm":
        sky_grad.add_color_stop_rgb(0.0, 0.14, 0.19, 0.28)
        sky_grad.add_color_stop_rgb(1.0, 0.32, 0.40, 0.50)
    else:
        sky_grad.add_color_stop_rgb(0.0, 0.22, 0.64, 0.95)
        sky_grad.add_color_stop_rgb(1.0, 0.64, 0.88, 0.99)
    ctx.set_source(sky_grad)
    ctx.rectangle(0, 0, out_w, out_h)
    ctx.fill()

    if tod != "storm":
        sun_x = out_w * 0.84
        sun_y = out_h * (0.26 if tod == "sunset" else 0.15)
        ctx.arc(sun_x, sun_y, out_h * 0.082, 0, 2.0 * math.pi)
        ctx.set_source_rgba(1.0, 0.92, 0.54, 0.26)
        ctx.fill()
        ctx.arc(sun_x, sun_y, out_h * 0.052, 0, 2.0 * math.pi)
        ctx.set_source_rgb(1.0, 0.88, 0.34)
        ctx.fill()

    cloud_col = (0.76, 0.80, 0.86) if tod == "storm" else (1.0, 0.99, 0.97)
    for cx_f, cy_f, sc_c in ((0.22, 0.13, 0.95), (0.50, 0.10, 0.82), (0.72, 0.17, 0.70)):
        cx_c = ((cx_f + local_t * 0.004) % 1.12 - 0.06) * out_w
        cy_c = cy_f * out_h
        r0 = out_h * 0.034 * sc_c
        ctx.set_source_rgba(cloud_col[0], cloud_col[1], cloud_col[2], 0.90)
        for ox, oy, rr in ((-r0, r0 * 0.2, r0 * 0.75), (0.0, -r0 * 0.1, r0), (r0, r0 * 0.2, r0 * 0.8)):
            ctx.arc(cx_c + ox, cy_c + oy, rr, 0, 2.0 * math.pi)
            ctx.fill()

    # 2. 3D Ocean plane + multi-layer animated waves
    horizon_p = cam.project_point((cam.position[0], -0.45, cam.position[2] - 80.0))
    hor_y = max(out_h * 0.14, min(out_h * 0.60, float(horizon_p[1]) if horizon_p else out_h * 0.34))
    ocean_grad = cairo.LinearGradient(0, hor_y, 0, out_h)
    if tod == "storm":
        ocean_grad.add_color_stop_rgb(0.0, 0.12, 0.26, 0.42)
        ocean_grad.add_color_stop_rgb(1.0, 0.08, 0.20, 0.34)
    elif tod == "sunset":
        ocean_grad.add_color_stop_rgb(0.0, 0.18, 0.42, 0.64)
        ocean_grad.add_color_stop_rgb(1.0, 0.10, 0.32, 0.56)
    else:
        ocean_grad.add_color_stop_rgb(0.0, 0.10, 0.52, 0.82)
        ocean_grad.add_color_stop_rgb(1.0, 0.06, 0.40, 0.72)
    ctx.set_source(ocean_grad)
    ctx.rectangle(0, hor_y, out_w, out_h - hor_y)
    ctx.fill()

    # Background horizon distant misty islands (adds rich foreground/midground/background depth!)
    ctx.set_source_rgba(0.16, 0.42, 0.62, 0.32 if tod != "storm" else 0.42)
    for hx_f, hw_f, hh_f in ((0.12, 0.18, 0.045), (0.86, 0.22, 0.055)):
        ctx.new_path()
        ctx.move_to(out_w * (hx_f - hw_f * 0.5), hor_y)
        ctx.curve_to(out_w * (hx_f - hw_f * 0.2), hor_y - out_h * hh_f, out_w * (hx_f + hw_f * 0.2), hor_y - out_h * hh_f * 0.9, out_w * (hx_f + hw_f * 0.5), hor_y)
        ctx.close_path()
        ctx.fill()

    ctx.move_to(0, hor_y)
    ctx.line_to(out_w, hor_y)
    ctx.set_source_rgba(_INK[0], _INK[1], _INK[2], 0.40)
    ctx.set_line_width(2.0)
    ctx.stroke()

    # Multi-band horizontal white ocean ripples (crisp 2D-style texture projected in 3D!)
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.36)
    ctx.set_line_width(2.2)
    for row_z in (-22.0, -16.0, -10.5, 16.5, 19.5):
        for xi in range(-28, 30, 7):
            wx = float(xi) + ((int(abs(row_z)) * 3) % 5)
            dx_w = math.sin(local_t * 2.2 + wx * 0.25 + row_z) * 0.55
            p0 = cam.project_point((wx - 1.5 + dx_w, -0.40, row_z))
            p1 = cam.project_point((wx + 1.5 + dx_w, -0.40, row_z))
            if p0 and p1 and p0[2] > 0.6 and p1[2] > 0.6:
                ctx.move_to(p0[0], p0[1])
                ctx.line_to(p1[0], p1[1])
                ctx.stroke()

    # 3. 3.5x Huge 3D Island Terrain (3 staggered shoreline foam/shallow water layers -> sand plateau -> lush palm grove meadow)
    for mult, col_w, a_w, ph in (
        (1.13, (0.20, 0.72, 0.86), 0.55, 0.0),
        (1.07, (0.58, 0.90, 0.98), 0.72, 1.4),
        (1.03, (0.94, 0.99, 1.00), 0.88, 2.7),
    ):
        pulse = 1.0 + 0.014 * math.sin(local_t * 2.6 + ph)
        ring = _ellipse_ring_3d(0.0, -0.36, 0.0, 24.0 * mult * pulse, 14.8 * mult * pulse, segs=44, wobble_seed=0.45)
        _draw_poly_3d(ctx, cam, ring, col_w, alpha=a_w, outline_w=0.0)

    # Main 3.5x Sandy Beach Plateau (rx=24.0, rz=14.8 -> overflows frame in medium/close-up shots!)
    _draw_slab_3d(
        ctx, cam, cx=0.0, y_bot=-0.38, y_top=0.0, cz=0.0,
        rx_bot=24.2, rz_bot=15.0, rx_top=23.4, rz_top=14.2,
        top_rgb=(0.96, 0.85, 0.58), side_rgb=(0.82, 0.68, 0.40),
        segs=44, wobble_seed=0.45, outline_w=2.8,
    )

    # Flat cartoon sand speckles projected in 3D (gives rich tactile sand texture like reference 2D!)
    ctx.set_source_rgba(0.78, 0.64, 0.36, 0.42)
    for sp_i in range(42):
        hv = (sp_i * 2654435761 + 17) & 0x7FFFFFFF
        ang = (hv % 360) * (math.pi / 180.0)
        rad = 0.22 + ((hv >> 9) % 72) / 100.0
        sx3 = math.cos(ang) * 20.5 * rad
        sz3 = math.sin(ang) * 12.2 * rad
        if ((sx3 + 2.5) / 13.6) ** 2 + ((sz3 + 5.4) / 6.0) ** 2 < 1.0:
            continue
        p = cam.project_point((sx3, 0.01, sz3))
        if p and p[2] > 0.6 and -40 <= p[0] <= out_w + 40 and 0 <= p[1] <= out_h + 40:
            rw = max(4.0, min(26.0, 0.36 * cam.focal_px / p[2]))
            ctx.save()
            ctx.translate(p[0], p[1])
            ctx.scale(rw, rw * 0.28)
            ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
            ctx.restore()
            ctx.fill()

    # Subtle cartoon footprints (dấu chân) & tiny beach pebbles on sandy plateau
    ctx.set_source_rgba(0.68, 0.54, 0.28, 0.48)
    for fp_i in range(9):
        fx3 = -13.2 + fp_i * 0.65
        fz3 = 4.6 - fp_i * 0.42 + (0.14 if fp_i % 2 == 0 else -0.14)
        p = cam.project_point((fx3, 0.012, fz3))
        if p and p[2] > 0.6 and 0 <= p[0] <= out_w and 0 <= p[1] <= out_h:
            rf = max(2.2, min(10.0, 0.14 * cam.focal_px / p[2]))
            ctx.save()
            ctx.translate(p[0], p[1])
            ctx.scale(rf * 1.4, rf * 0.55)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.fill()
    for pb_i in range(18):
        hv = (pb_i * 1103515245 + 31) & 0x7FFFFFFF
        px3 = ((hv % 400) / 10.0) - 20.0
        pz3 = (((hv >> 9) % 200) / 10.0) - 8.0
        if (px3 / 21.0) ** 2 + (pz3 / 12.0) ** 2 > 0.90:
            continue
        p = cam.project_point((px3, 0.015, pz3))
        if p and p[2] > 0.6 and 0 <= p[0] <= out_w and 0 <= p[1] <= out_h:
            rp = max(2.0, min(8.0, 0.11 * cam.focal_px / p[2]))
            ctx.arc(p[0], p[1], rp, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.56, 0.54, 0.50)
            ctx.fill()

    # Raised Lush Green Palm Grove Meadow (center-left to center-back)
    _draw_slab_3d(
        ctx, cam, cx=-2.5, y_bot=0.0, y_top=0.55, cz=-5.4,
        rx_bot=14.5, rz_bot=6.8, rx_top=13.2, rz_top=5.8,
        top_rgb=(0.44, 0.76, 0.34), side_rgb=(0.32, 0.60, 0.24),
        segs=32, wobble_seed=1.2, outline_w=2.4,
    )

    # 4. Depth-sorted 3D Props + 2D Chibi Sprites (Hero + spread 100+ Crowd)
    render_items: list[dict[str, Any]] = []

    base_env = _default_world_environment_props() if scene.get("include_default_island", True) else []
    extra_props = list(scene.get("island_props") or [])
    for pr in base_env + extra_props:
        pos = pr.get("position") or [0.0, 0.0, 0.0]
        cp = cam.world_to_camera(np.array([float(pos[0]), float(pos[1]), float(pos[2])], dtype=np.float64))
        d = float(-cp[2])
        if d > 0.45:
            render_items.append({"kind": "prop", "depth": d, "prop": pr})

    # Spread-out 100+ Crowd in 3D space (varied poses, staggered motion phases, wider spacing!)
    crowd_cfg = scene.get("crowd")
    if isinstance(crowd_cfg, dict):
        count = max(1, min(300, int(crowd_cfg.get("count", 100))))
        seed = int(crowd_cfg.get("seed", 42))
        x_min = float(crowd_cfg.get("world_x_min", 5.5))
        x_max = float(crowd_cfg.get("world_x_max", 19.5))
        z_min = float(crowd_cfg.get("world_z_min", -2.5))
        z_max = float(crowd_cfg.get("world_z_max", 7.8))
        poses = crowd_cfg.get("poses") or [str(crowd_cfg.get("pose", "cheer")), "run", "wave", "panic", "point", "idle"]
        hairs = crowd_cfg.get("hair_styles") or ["parted", "ponytail", "curly", "cap", "wavy", "bob", "spiky", "bun"]
        hair_cols = crowd_cfg.get("hair_colors") or ["#24201f", "#4a2e1f", "#8a5228", "#1e293b", "#6b2d1a", "#a16207"]
        skins = crowd_cfg.get("skin_colors") or ["#ffe0c4", "#f9d2b4", "#e4b087", "#fff0e2"]
        shirts = crowd_cfg.get("shirt_colors") or ["#38bdf8", "#f43f5e", "#22c55e", "#8b5cf6", "#ec4899", "#14b8a6", "#f97316"]
        outfits = crowd_cfg.get("outfits") or ["tshirt", "hoodie", "striped"]
        exprs = crowd_cfg.get("expressions") or ["happy", "confident", "shocked", "worried", "angry", "scared"]
        char_world_h = float(crowd_cfg.get("world_height", 1.95))
        cols = max(6, int(math.ceil(math.sqrt(count * 1.55))))
        rows = max(3, int(math.ceil(count / cols)))
        idx = 0
        for r in range(rows):
            wz_base = z_min + (r + 0.5) / rows * (z_max - z_min)
            for c in range(cols):
                if idx >= count:
                    break
                hv = (idx * 2654435761 + seed * 97) & 0x7FFFFFFF
                jx = ((hv % 100) / 100.0 - 0.5) * ((x_max - x_min) / cols) * 0.85
                jz = (((hv >> 8) % 100) / 100.0 - 0.5) * ((z_max - z_min) / rows) * 0.82
                wx = x_min + (c + 0.5) / cols * (x_max - x_min) + jx
                wz = wz_base + jz
                if (wx / 21.5) ** 2 + (wz / 13.0) ** 2 > 0.94:
                    wx *= 0.86
                    wz *= 0.86
                wy = 0.55 if ((wx + 2.5) / 12.8) ** 2 + ((wz + 5.4) / 5.5) ** 2 < 1.0 else 0.0
                proj = cam.project_point((wx, wy, wz))
                if proj is not None and proj[2] > 0.7:
                    sx, sy, depth = proj
                    # Cull off-screen crowd sprites cleanly for speed!
                    if -160 <= sx <= out_w + 160 and -160 <= sy <= out_h + 240:
                        vid = hv % 20  # 20 rich crowd templates
                        sp_sz = max(36, min(360, int(round((char_world_h * cam.focal_px / depth) / 16.0) * 16)))
                        pose_i = poses[vid % len(poses)]
                        # Staggered motion phase so everyone moves off-beat naturally!
                        phase = (hv % 31) * 0.27
                        bob = abs(math.sin(local_t * (4.4 + (vid % 4) * 0.55) + phase)) * (sp_sz * 0.055) if pose_i in ("cheer", "run", "panic", "wave") else 0.0
                        spr = render_chibi_sprite(
                            hair_style=hairs[vid % len(hairs)],
                            hair_color=hair_cols[(vid // 2) % len(hair_cols)],
                            skin_color=skins[(vid // 3) % len(skins)],
                            shirt_color=shirts[vid % len(shirts)],
                            expression=exprs[(vid // 2) % len(exprs)],
                            glasses=("round" if vid % 5 == 0 else ("square" if vid % 7 == 0 else False)),
                            pose=pose_i,
                            facing=("left" if (vid % 2 == 1) else "front"),
                            outfit=outfits[vid % len(outfits)],
                            size_px=sp_sz,
                        )
                        render_items.append({"kind": "sprite", "depth": depth, "sprite": spr, "xy": (sx, sy - bob)})
                idx += 1

    # Individual foreground 2D Chibi characters (Main Hero & 4-5 Close-up Crowd Stars!)
    chibis = list(scene.get("chibis") or scene.get("characters") or [])
    for ch in chibis:
        if not isinstance(ch, dict):
            continue
        p0 = ch.get("world_pos") or ch.get("position_3d") or [-13.0, 0.0, 4.0]
        p1 = ch.get("move_to_3d")
        if isinstance(p1, (list, tuple)) and len(p1) >= 3:
            wx = float(p0[0]) + (float(p1[0]) - float(p0[0])) * u
            wy = float(p0[1]) + (float(p1[1]) - float(p0[1])) * u
            wz = float(p0[2]) + (float(p1[2]) - float(p0[2])) * u
        else:
            wx, wy, wz = float(p0[0]), float(p0[1]), float(p0[2])
        proj = cam.project_point((wx, wy, wz))
        if proj is None or proj[2] <= 0.5:
            continue
        sx, sy, depth = proj
        is_hero = ch.get("id") == "main_character"
        sc_c = float(ch.get("scale", 1.0))
        # Use the exact same canonical world height (1.95m) as crowd characters so Main Hero matches everyone 1:1!
        min_h_frac = float(ch.get("min_screen_h", 0.0))
        proj_h = (1.95 * sc_c * cam.focal_px / depth)
        if min_h_frac > 0.0:
            proj_h = max(proj_h, out_h * min_h_frac)
        sp_sz = max(36, min(560, int(round(proj_h / 8.0) * 8)))
        pose = str(ch.get("pose", "cheer" if is_hero else "idle")).lower()
        bob = abs(math.sin(local_t * 6.0 + wx)) * (sp_sz * 0.04) if pose in ("cheer", "run", "walk", "panic") else 0.0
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
        render_items.append({"kind": "sprite", "depth": depth, "sprite": spr, "xy": (sx, sy - bob)})

    wind_strength = 2.4 if tod == "storm" else 1.0
    # 5. Back-to-front depth-sorted compositing directly on 1 Cairo surface
    render_items.sort(key=lambda it: it["depth"], reverse=True)
    for it in render_items:
        if it["kind"] == "prop":
            pr = it["prop"]
            pt = str(pr.get("type", "")).lower()
            pos = pr.get("position") or [0.0, 0.0, 0.0]
            px3, py3, pz3 = float(pos[0]), float(pos[1]), float(pos[2])
            if pt == "palm_3d":
                _draw_palm_tree_3d(ctx, cam, px3, py3, pz3, float(pr.get("height", 4.2)), float(pr.get("lean_x", 0.6)), local_t, wind=wind_strength)
            elif pt == "tent_3d":
                bp = _eval_progress(pr.get("build_progress"), u, default=1.0)
                _draw_tent_3d(ctx, cam, px3, py3, pz3, float(pr.get("scale", 1.0)), build_progress=bp)
            elif pt == "campfire_3d":
                lp = _eval_progress(pr.get("lit_progress"), u, default=1.0)
                _draw_campfire_3d(ctx, cam, px3, py3, pz3, local_t, lit_progress=lp)
            elif pt == "rock_3d":
                _draw_rock_3d(ctx, cam, px3, py3, pz3, float(pr.get("radius", 0.8)))
            elif pt == "bush_3d":
                _draw_bush_3d(ctx, cam, px3, py3, pz3, float(pr.get("radius", 0.75)))
            elif pt == "cave_3d":
                _draw_cave_3d(ctx, cam, px3, py3, pz3, float(pr.get("scale", 1.25)))
            elif pt == "tarp_shelter_3d":
                _draw_tarp_shelter_3d(ctx, cam, px3, py3, pz3, float(pr.get("scale", 1.0)))
            elif pt == "warehouse_3d":
                _draw_warehouse_3d(ctx, cam, px3, py3, pz3, float(pr.get("scale", 1.0)), str(pr.get("label", "STORAGE")))
            elif pt == "rock_divider_3d":
                _draw_rock_divider_3d(ctx, cam, px3, py3, pz3, int(pr.get("count", 4)))
            elif pt in ("firewood_3d", "coconut_3d", "fish_3d"):
                _draw_resource_3d(ctx, cam, pt, px3, py3, pz3, local_t, jump=bool(pr.get("jump", False)))
        else:
            spr = it["sprite"]
            sx, sy = it["xy"]
            spr_surf = _pil_to_cairo_surface(spr)
            ctx.set_source_surface(spr_surf, round(sx - spr.width * 0.5), round(sy - spr.height * 0.94))
            ctx.paint()

    # 6. Atmospheric Weather Layer: Storm Rain Streaks, Wind Gusts & Periodic Lightning Flash!
    if tod == "storm" or str(scene.get("weather", "")).lower() in ("rain", "storm"):
        # Diagonal animated rain streaks across 2 depth layers
        ctx.set_source_rgba(0.80, 0.90, 1.0, 0.52)
        ctx.set_line_width(2.0)
        for ri in range(65):
            hv = (ri * 2654435761 + 13) & 0x7FFFFFFF
            rx0 = ((hv % 1200) / 1000.0 * out_w - local_t * 360.0) % (out_w + 180) - 90
            ry0 = (((hv >> 10) % 1000) / 1000.0 * out_h + local_t * 1150.0) % (out_h + 120) - 60
            rlen = 36.0 + (ri % 3) * 16.0
            ctx.move_to(rx0, ry0)
            ctx.line_to(rx0 - rlen * 0.34, ry0 + rlen)
            ctx.stroke()
        # Sweeping wind-gust lines
        ctx.set_source_rgba(0.90, 0.95, 1.0, 0.28)
        ctx.set_line_width(2.6)
        for wi in range(5):
            wy = out_h * (0.18 + wi * 0.14)
            wx = ((wi * 380.0 - local_t * 920.0) % (out_w + 420)) - 210
            ctx.move_to(wx, wy)
            ctx.curve_to(wx + 90, wy - 12, wx + 180, wy + 12, wx + 260, wy - 4)
            ctx.stroke()
        # Periodic lightning bolt + brief sky flash
        l_phase = (local_t * 1.1) % 1.8
        if l_phase < 0.16:
            flash_a = (1.0 - l_phase / 0.16) * 0.28
            ctx.set_source_rgba(0.95, 0.98, 1.0, flash_a)
            ctx.rectangle(0, 0, out_w, out_h)
            ctx.fill()
            lx = out_w * 0.72
            ctx.new_path()
            ctx.move_to(lx, 0)
            ctx.line_to(lx - 26, out_h * 0.16)
            ctx.line_to(lx + 12, out_h * 0.18)
            ctx.line_to(lx - 34, out_h * 0.38)
            ctx.set_source_rgba(1.0, 0.98, 0.76, 0.92)
            ctx.set_line_width(5.5)
            ctx.stroke()

    return style_lib.surface_to_pil(surf)
