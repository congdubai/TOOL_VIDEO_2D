"""3D cartoon room, flat-shaded outlined 3D props, and 2D character compositing in 3D space."""

from __future__ import annotations

import math
from typing import Any

import cairo
import numpy as np
from PIL import Image

import character
import config
import style as style_lib
from v3d.camera3d import Camera3D, evaluate_camera_3d
from v3d.scale_3d import HERO_HEIGHT_M, get_scale_spec_3d
from v4.svg_renderer import parse_color

SUPPORTED_3D_OBJECT_TYPES: tuple[str, ...] = (
    "box_3d",
    "pillar_3d",
    "table_3d",
    "desk_3d",
    "chair_3d",
    "sofa_3d",
    "bed_3d",
    "door_3d",
    "laptop_3d",
    "phone_3d",
    "plant_3d",
    "bookshelf_3d",
    "lamp_3d",
    "counter_3d",
    "shelf_3d",
    "tv_stand_3d",
    "bench_3d",
    "tree_3d",
    "streetlamp_3d",
    "shopping_cart_3d",
)

SUPPORTED_3D_INTERACTIONS: tuple[str, ...] = (
    "sit_at_desk",
    "use_computer",
    "sit_on_chair",
    "sit_on_sofa",
    "hold_phone",
    "hold_book",
    "read_book",
    "hold_cup",
    "drink_cup",
)

SUPPORTED_3D_POSES: tuple[str, ...] = (
    "idle",
    "static",
    "standing",
    "standing_talk",
    "talking",
    "walking",
    "slow_walk",
    "tired_walk",
    "sad_walk",
    "confident_walk",
    "start_walk",
    "stop_walk",
    "running",
    "walk_with_phone",
    "walk_with_book",
    "walk_with_cup",
    "waving",
    "hand_waving",
    "thinking",
    "pointing",
    "hands_on_hips",
    "crossed_arms",
    "shrug",
    "shrugging",
    "celebrating",
    "worried",
    "frustrated",
    "focused",
    "nodding",
    "head_shake",
    "looking_around",
    "looking_up",
    "looking_down",
    "sitting",
    "sitting_relaxed",
    "sitting_work",
    "sitting_talk",
    "sitting_phone",
    "sofa_relax",
    "sofa_watch_tv",
    "sofa_recline",
    "sofa_phone",
    "typing",
    "using_mouse",
    "writing",
    "holding_phone",
    "using_phone",
    "phone_call",
    "holding_book",
    "reading",
    "holding_cup",
    "drinking",
)

SUPPORTED_3D_EFFECTS: tuple[str, ...] = (
    "dust",
    "floating_particles",
    "sparkle",
    "sunlight_rays",
    "fog",
    "smoke",
    "steam",
    "clouds",
    "rain",
    "snow",
    "lens_streak",
)

_INK_RGB = (0.08, 0.09, 0.12)


def _rgb01(col_val: Any, default: tuple[float, float, float]) -> tuple[float, float, float]:
    parsed = parse_color(col_val, {}, None)
    if parsed is None:
        return default
    return (parsed[0] / 255.0, parsed[1] / 255.0, parsed[2] / 255.0)


def _shade(rgb: tuple[float, float, float], factor: float) -> tuple[float, float, float]:
    return (
        max(0.0, min(1.0, rgb[0] * factor)),
        max(0.0, min(1.0, rgb[1] * factor)),
        max(0.0, min(1.0, rgb[2] * factor)),
    )


def _poly_signed_area(pts2d: list[tuple[float, float]]) -> float:
    area = 0.0
    n = len(pts2d)
    for i in range(n):
        x0, y0 = pts2d[i]
        x1, y1 = pts2d[(i + 1) % n]
        area += x0 * y1 - x1 * y0
    return area * 0.5


def _draw_quad_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    corners_3d: list[tuple[float, float, float]],
    fill_rgb: tuple[float, float, float],
    *,
    alpha: float = 1.0,
    outline_w: float = 2.6,
    cull_backface: bool = False,
) -> bool:
    arr = np.asarray(corners_3d, dtype=np.float64)
    pts2d_arr, depths = cam.project_points(arr)
    if float(np.min(depths)) <= 0.18:
        return False
    pts2d = [(float(p[0]), float(p[1])) for p in pts2d_arr]
    if cull_backface and _poly_signed_area(pts2d) >= 0.0:
        return False
    ctx.new_path()
    ctx.move_to(pts2d[0][0], pts2d[0][1])
    for px, py in pts2d[1:]:
        ctx.line_to(px, py)
    ctx.close_path()
    ctx.set_source_rgba(fill_rgb[0], fill_rgb[1], fill_rgb[2], alpha)
    if outline_w > 0.0:
        ctx.fill_preserve()
        ctx.set_source_rgba(_INK_RGB[0], _INK_RGB[1], _INK_RGB[2], alpha)
        ctx.set_line_width(outline_w)
        ctx.stroke()
    else:
        ctx.fill()
    return True


def _box_faces_world(
    cx: float,
    y0: float,
    cz: float,
    w: float,
    h: float,
    d: float,
    yaw_deg: float = 0.0,
) -> list[tuple[str, list[tuple[float, float, float]], float]]:
    """Return 6 faces of an oriented 3D box with bottom centered at (cx, y0, cz)."""
    hw, hd = w * 0.5, d * 0.5
    yr = math.radians(yaw_deg)
    cy, sy = math.cos(yr), math.sin(yr)

    def _p(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        rx = lx * cy + lz * sy
        rz = -lx * sy + lz * cy
        return (cx + rx, y0 + ly, cz + rz)

    # 8 corners: bottom (0..3) & top (4..7)
    b0 = _p(-hw, 0.0, -hd)
    b1 = _p(hw, 0.0, -hd)
    b2 = _p(hw, 0.0, hd)
    b3 = _p(-hw, 0.0, hd)
    t0 = _p(-hw, h, -hd)
    t1 = _p(hw, h, -hd)
    t2 = _p(hw, h, hd)
    t3 = _p(-hw, h, hd)

    # CCW outward winding when viewed from outside (in screen coords where Y is down, visible faces have signed area < 0)
    return [
        ("top", [t0, t3, t2, t1], 1.12),
        ("front", [b3, b2, t2, t3], 1.00),
        ("back", [b1, b0, t0, t1], 0.84),
        ("right", [b2, b1, t1, t2], 0.88),
        ("left", [b0, b3, t3, t0], 0.82),
        ("bottom", [b3, b2, b1, b0], 0.70),
    ]


def _draw_box_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    cx: float,
    y0: float,
    cz: float,
    w: float,
    h: float,
    d: float,
    base_rgb: tuple[float, float, float],
    *,
    yaw_deg: float = 0.0,
    outline_w: float = 2.6,
) -> None:
    faces = _box_faces_world(cx, y0, cz, w, h, d, yaw_deg=yaw_deg)
    # Sort faces back-to-front by average camera depth
    sortable: list[tuple[float, list[tuple[float, float, float]], float]] = []
    for _name, pts, sh in faces:
        cam_pts = cam.world_to_camera(np.asarray(pts, dtype=np.float64))
        avg_depth = float(np.mean(-cam_pts[:, 2]))
        sortable.append((avg_depth, pts, sh))
    sortable.sort(key=lambda it: it[0], reverse=True)
    for _d, pts, sh in sortable:
        _draw_quad_3d(ctx, cam, pts, _shade(base_rgb, sh), outline_w=outline_w, cull_backface=True)


def _draw_floor_shadow_3d(
    ctx: cairo.Context,
    cam: Camera3D,
    cx: float,
    cz: float,
    rx: float,
    rz: float,
    *,
    alpha: float = 0.22,
    y_bias: float = 0.004,
    light_dx: float = 0.0,
    light_dz: float = 0.0,
) -> None:
    segs = 20
    # Directional soft two-tone shadow: outer halo shifted along light direction + inner dark contact core
    for scale_r, sh_a, ox, oz in (
        (1.08, alpha * 0.48, light_dx, light_dz),
        (0.76, alpha * 0.72, light_dx * 0.45, light_dz * 0.45),
        (0.55, alpha * 1.00, 0.0, 0.0),
    ):
        pts3d = [
            (cx + ox + math.cos(2.0 * math.pi * i / segs) * rx * scale_r, y_bias, cz + oz + math.sin(2.0 * math.pi * i / segs) * rz * scale_r)
            for i in range(segs)
        ]
        pts2d_arr, depths = cam.project_points(np.asarray(pts3d, dtype=np.float64))
        if float(np.min(depths)) <= 0.18:
            continue
        ctx.new_path()
        ctx.move_to(float(pts2d_arr[0, 0]), float(pts2d_arr[0, 1]))
        for i in range(1, segs):
            ctx.line_to(float(pts2d_arr[i, 0]), float(pts2d_arr[i, 1]))
        ctx.close_path()
        ctx.set_source_rgba(0.06, 0.07, 0.10, sh_a)
        ctx.fill()


def _draw_foot_contact_shadow_2d(
    ctx: cairo.Context,
    foot_xy: tuple[float, float],
    scale: float,
) -> None:
    """Draw soft multi-ring contact shadow directly under a single shoe sole (darkest at sole, fading outward)."""
    fx, fy = foot_xy
    rx = 22.0 * scale
    ry = 6.5 * scale
    for mult, a in ((1.35, 0.10), (1.00, 0.18), (0.68, 0.30)):
        ctx.save()
        ctx.translate(fx, fy + 2.0 * scale)
        ctx.scale(rx * mult, ry * mult)
        ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0.05, 0.06, 0.09, a)
        ctx.fill()


def _draw_room_shell(ctx: cairo.Context, cam: Camera3D, room_cfg: dict[str, Any]) -> None:
    rw = float(room_cfg.get("width", 7.4))
    rd = float(room_cfg.get("depth", 5.6))
    rh = float(room_cfg.get("height", 3.3))
    hx, hz = rw * 0.5, rd * 0.5

    if bool(room_cfg.get("outdoor", False)):
        tod = str(room_cfg.get("time_of_day", "day")).strip().lower()
        is_eve = tod in ("evening", "sunset", "dusk", "night")
        default_sky = (0.24, 0.27, 0.38) if is_eve else (0.62, 0.78, 0.88)
        sky_rgb = _rgb01(room_cfg.get("sky_color"), default_sky)
        ground_rgb = _rgb01(room_cfg.get("floor_color"), (0.30, 0.33, 0.38) if is_eve else (0.42, 0.62, 0.38))
        ground_mode = str(room_cfg.get("ground_mode", "park")).strip().lower()
        # Flat stylized sky backdrop (warm dusk horizon gradient in evening)
        if is_eve:
            pat = cairo.LinearGradient(0, 0, 0, cam.height * 0.55)
            pat.add_color_stop_rgb(0.0, sky_rgb[0] * 0.72, sky_rgb[1] * 0.76, sky_rgb[2] * 0.92)
            pat.add_color_stop_rgb(0.65, sky_rgb[0], sky_rgb[1], sky_rgb[2])
            pat.add_color_stop_rgb(1.0, min(1.0, sky_rgb[0] + 0.32), min(1.0, sky_rgb[1] + 0.16), sky_rgb[2] * 0.85)
            ctx.set_source(pat)
        else:
            ctx.set_source_rgb(*sky_rgb)
        ctx.paint()
        if ground_mode == "street":
            sx = max(hx, 16.0)
            sz_b = -max(hz, 5.5)
            sz_f = max(hz, 8.5)
            # Full wide asphalt avenue (extends well beyond camera frustum even at high-angle pitch)
            road_rgb = _rgb01(room_cfg.get("floor_color"), (0.26, 0.29, 0.34) if is_eve else (0.36, 0.39, 0.43))
            _draw_quad_3d(ctx, cam, [(-sx, 0.0, sz_b), (sx, 0.0, sz_b), (sx, 0.0, sz_f), (-sx, 0.0, sz_f)], road_rgb, outline_w=0.0)
            # Far sidewalk (z from sz_b to -1.15) with raised curb + stone paving joints
            sw_rgb = (0.58, 0.55, 0.52) if is_eve else (0.76, 0.75, 0.72)
            curb_rgb = _shade(sw_rgb, 0.78)
            _draw_quad_3d(ctx, cam, [(-sx, 0.08, sz_b), (sx, 0.08, sz_b), (sx, 0.08, -1.15), (-sx, 0.08, -1.15)], sw_rgb, outline_w=1.8)
            _draw_quad_3d(ctx, cam, [(-sx, 0.0, -1.15), (sx, 0.0, -1.15), (sx, 0.08, -1.15), (-sx, 0.08, -1.15)], curb_rgb, outline_w=1.6)
            # Near sidewalk strip along foreground (z from 2.85 to sz_f)
            _draw_quad_3d(ctx, cam, [(-sx, 0.08, 2.85), (sx, 0.08, 2.85), (sx, 0.08, sz_f), (-sx, 0.08, sz_f)], sw_rgb, outline_w=1.8)
            _draw_quad_3d(ctx, cam, [(-sx, 0.0, 2.85), (sx, 0.0, 2.85), (sx, 0.08, 2.85), (-sx, 0.08, 2.85)], curb_rgb, outline_w=1.4)
            # Sidewalk tile lines (gives unmistakable 3D perspective & proves zero foot sliding)
            ctx.set_source_rgba(0.15, 0.14, 0.16, 0.24)
            ctx.set_line_width(1.4)
            for xi in range(-12, 13, 2):
                p0 = cam.project_point((float(xi), 0.084, -3.5))
                p1 = cam.project_point((float(xi), 0.084, -1.15))
                if p0 and p1:
                    ctx.move_to(p0[0], p0[1])
                    ctx.line_to(p1[0], p1[1])
                    ctx.stroke()
            # Pedestrian crosswalk zebra stripes on the right-center of avenue
            stripe_rgb = (0.86, 0.84, 0.78) if is_eve else (0.94, 0.94, 0.92)
            for zi in (-0.85, -0.35, 0.15, 0.65, 1.15, 1.65, 2.15):
                _draw_quad_3d(ctx, cam, [(2.15, 0.008, zi), (3.45, 0.008, zi), (3.45, 0.008, zi + 0.28), (2.15, 0.008, zi + 0.28)], stripe_rgb, outline_w=0.0)
            # Dashed yellow road center lane markings
            lane_rgb = (0.92, 0.76, 0.34) if is_eve else (0.94, 0.88, 0.56)
            for xi in (-9.5, -7.0, -4.5, -2.0, 0.4, 5.2, 7.7, 10.2):
                _draw_quad_3d(ctx, cam, [(xi - 0.65, 0.008, 0.78), (xi + 0.65, 0.008, 0.78), (xi + 0.65, 0.008, 0.94), (xi - 0.65, 0.008, 0.94)], lane_rgb, outline_w=0.0)
            # Row of stylized 3D flat-roof modern city buildings along far side of sidewalk (z = -6.2 .. -3.35)
            b_specs = (
                (-11.2, 3.4, 4.6, 2.6, (0.38, 0.44, 0.52) if is_eve else (0.56, 0.64, 0.72), (0.72, 0.36, 0.30)),
                (-7.4,  3.5, 5.4, 2.7, (0.48, 0.42, 0.38) if is_eve else (0.68, 0.62, 0.56), (0.30, 0.48, 0.52)),
                (-3.5,  3.6, 4.2, 2.6, (0.40, 0.46, 0.50) if is_eve else (0.58, 0.64, 0.68), (0.76, 0.52, 0.28)),
                (0.5,   3.8, 5.8, 2.8, (0.46, 0.43, 0.48) if is_eve else (0.64, 0.60, 0.66), (0.34, 0.50, 0.44)),
                (4.7,   3.5, 4.5, 2.6, (0.44, 0.39, 0.36) if is_eve else (0.66, 0.59, 0.54), (0.70, 0.38, 0.32)),
                (8.6,   3.6, 5.1, 2.7, (0.37, 0.43, 0.50) if is_eve else (0.54, 0.62, 0.70), (0.36, 0.46, 0.56)),
            )
            win_lit = (0.98, 0.84, 0.52) if is_eve else (0.74, 0.86, 0.94)
            win_dim = (0.24, 0.28, 0.36) if is_eve else (0.56, 0.70, 0.80)
            for b_idx, (bx, bw, bh, bd, bcol, awn_col) in enumerate(b_specs):
                bz_front = -3.35
                bz_center = bz_front - bd * 0.5
                bx_center = bx + bw * 0.5
                _draw_box_3d(ctx, cam, bx_center, 0.08, bz_center, bw, bh - 0.08, bd, bcol, outline_w=2.0)
                # Rooftop parapet rim
                _draw_box_3d(ctx, cam, bx_center, bh, bz_center, bw + 0.12, 0.16, bd + 0.08, _shade(bcol, 0.84), outline_w=1.6)
                # Ground-floor warm shopfront window + colored awning
                _draw_quad_3d(ctx, cam, [(bx + 0.32, 0.22, bz_front + 0.015), (bx + bw - 0.32, 0.22, bz_front + 0.015), (bx + bw - 0.32, 1.48, bz_front + 0.015), (bx + 0.32, 1.48, bz_front + 0.015)], win_lit, outline_w=1.6)
                _draw_quad_3d(ctx, cam, [(bx + 0.22, 1.56, bz_front + 0.015), (bx + bw - 0.22, 1.56, bz_front + 0.015), (bx + bw - 0.22, 1.38, bz_front + 0.34), (bx + 0.22, 1.38, bz_front + 0.34)], awn_col, outline_w=1.5)
                # Upper-story apartment/office windows (grid)
                rows = 2 if bh < 4.9 else 3
                cols = 3
                for r in range(rows):
                    wy0 = 2.02 + r * 1.02
                    wy1 = wy0 + 0.62
                    if wy1 > bh - 0.25:
                        continue
                    for c_i in range(cols):
                        wx0 = bx + 0.36 + c_i * ((bw - 0.72) / cols)
                        wx1 = wx0 + ((bw - 0.72) / cols) * 0.68
                        lit = ((b_idx + r * 2 + c_i) % 3 != 1)
                        _draw_quad_3d(ctx, cam, [(wx0, wy0, bz_front + 0.015), (wx1, wy0, bz_front + 0.015), (wx1, wy1, bz_front + 0.015), (wx0, wy1, bz_front + 0.015)], win_lit if lit else win_dim, outline_w=1.3)
        else:
            # Ground plane
            _draw_quad_3d(ctx, cam, [(-hx, 0.0, -hz), (hx, 0.0, -hz), (hx, 0.0, hz), (-hx, 0.0, hz)], ground_rgb, outline_w=2.2)
            # Park walkway strip + distant rolling hill silhouette
            _draw_quad_3d(ctx, cam, [(-hx, 0.004, -0.35), (hx, 0.004, -0.35), (hx, 0.004, 1.55), (-hx, 0.004, 1.55)], (0.78, 0.74, 0.65), outline_w=2.0)
            _draw_quad_3d(ctx, cam, [(-hx, 0.0, -hz), (hx, 0.0, -hz), (hx, 1.45, -hz), (-hx, 1.15, -hz)], (0.48, 0.66, 0.52), outline_w=1.8)
        return

    wall_rgb = _rgb01(room_cfg.get("wall_color"), (0.78, 0.75, 0.69))
    floor_rgb = _rgb01(room_cfg.get("floor_color"), (0.67, 0.56, 0.45))
    ceil_rgb = _rgb01(room_cfg.get("ceiling_color"), (0.87, 0.85, 0.80))
    rug_rgb = _rgb01(room_cfg.get("rug_color"), (0.44, 0.54, 0.57))
    trim_rgb = _shade(wall_rgb, 0.82)

    # Ceiling, back wall, side walls, floor (clamp front edge safely ahead of near plane even under camera yaw)
    hz_f = max(hz, min(hz + 4.5, float(cam.position[2]) - 0.90))
    _draw_quad_3d(ctx, cam, [(-hx, rh, -hz), (hx, rh, -hz), (hx, rh, hz_f), (-hx, rh, hz_f)], ceil_rgb, outline_w=0.0)
    _draw_quad_3d(ctx, cam, [(-hx, 0.0, -hz), (hx, 0.0, -hz), (hx, rh, -hz), (-hx, rh, -hz)], wall_rgb, outline_w=2.4)
    _draw_quad_3d(ctx, cam, [(-hx, 0.0, hz_f), (-hx, 0.0, -hz), (-hx, rh, -hz), (-hx, rh, hz_f)], _shade(wall_rgb, 0.88), outline_w=2.4)
    _draw_quad_3d(ctx, cam, [(hx, 0.0, -hz), (hx, 0.0, hz_f), (hx, rh, hz_f), (hx, rh, -hz)], _shade(wall_rgb, 0.91), outline_w=2.4)
    _draw_quad_3d(ctx, cam, [(-hx, 0.0, -hz), (hx, 0.0, -hz), (hx, 0.0, hz_f), (-hx, 0.0, hz_f)], floor_rgb, outline_w=2.4)

    # Subtle flat ambient-occlusion corner & ceiling/floor crease shading
    ao_w = 0.24
    _draw_quad_3d(ctx, cam, [(-hx, 0.0, -hz + 0.004), (-hx + ao_w, 0.0, -hz + 0.004), (-hx + ao_w, rh, -hz + 0.004), (-hx, rh, -hz + 0.004)], (0.08, 0.08, 0.10), alpha=0.08, outline_w=0.0)
    _draw_quad_3d(ctx, cam, [(hx - ao_w, 0.0, -hz + 0.004), (hx, 0.0, -hz + 0.004), (hx, rh, -hz + 0.004), (hx - ao_w, rh, -hz + 0.004)], (0.08, 0.08, 0.10), alpha=0.08, outline_w=0.0)
    _draw_quad_3d(ctx, cam, [(-hx, 0.002, -hz), (hx, 0.002, -hz), (hx, 0.002, -hz + 0.28), (-hx, 0.002, -hz + 0.28)], (0.08, 0.08, 0.10), alpha=0.07, outline_w=0.0)

    # Subtle perspective floorboard grid lines (gives clear spatial depth & lets user verify zero foot sliding)
    ctx.set_source_rgba(0.12, 0.10, 0.09, 0.20)
    ctx.set_line_width(1.5)
    for xi in range(-int(hx), int(hx) + 1):
        p0 = cam.project_point((float(xi), 0.001, -hz))
        p1 = cam.project_point((float(xi), 0.001, hz))
        if p0 and p1:
            ctx.move_to(p0[0], p0[1])
            ctx.line_to(p1[0], p1[1])
            ctx.stroke()
    z_step = 0.8
    zv = -hz + z_step
    while zv < hz - 0.1:
        p0 = cam.project_point((-hx, 0.001, zv))
        p1 = cam.project_point((hx, 0.001, zv))
        if p0 and p1:
            ctx.move_to(p0[0], p0[1])
            ctx.line_to(p1[0], p1[1])
            ctx.stroke()
        zv += z_step

    # Baseboard along back & side walls
    bb_h = 0.14
    _draw_quad_3d(ctx, cam, [(-hx, 0.0, -hz + 0.01), (hx, 0.0, -hz + 0.01), (hx, bb_h, -hz + 0.01), (-hx, bb_h, -hz + 0.01)], trim_rgb, outline_w=1.8)
    _draw_quad_3d(ctx, cam, [(-hx + 0.01, 0.0, hz), (-hx + 0.01, 0.0, -hz), (-hx + 0.01, bb_h, -hz), (-hx + 0.01, bb_h, hz)], _shade(trim_rgb, 0.90), outline_w=1.8)
    _draw_quad_3d(ctx, cam, [(hx - 0.01, 0.0, -hz), (hx - 0.01, 0.0, hz), (hx - 0.01, bb_h, hz), (hx - 0.01, bb_h, -hz)], _shade(trim_rgb, 0.92), outline_w=1.8)

    # Flat cartoon rug in room center
    if room_cfg.get("rug", True):
        rx, rz = min(hx * 0.62, 2.2), min(hz * 0.56, 1.45)
        _draw_quad_3d(ctx, cam, [(-rx, 0.003, -rz), (rx, 0.003, -rz), (rx, 0.003, rz), (-rx, 0.003, rz)], rug_rgb, outline_w=2.2)
        _draw_quad_3d(ctx, cam, [(-rx + 0.14, 0.004, -rz + 0.14), (rx - 0.14, 0.004, -rz + 0.14), (rx - 0.14, 0.004, rz - 0.14), (-rx + 0.14, 0.004, rz - 0.14)], _shade(rug_rgb, 1.08), outline_w=1.2)

    # Back-wall window (modern architectural window with sky & mullions)
    if room_cfg.get("window", True):
        wx0 = float(room_cfg.get("window_x0", -2.25))
        wx1 = float(room_cfg.get("window_x1", -0.35))
        wy0 = float(room_cfg.get("window_y0", 1.05))
        wy1 = float(room_cfg.get("window_y1", 2.55))
        wz = -hz + 0.015
        _draw_quad_3d(ctx, cam, [(wx0 - 0.08, wy0 - 0.08, wz), (wx1 + 0.08, wy0 - 0.08, wz), (wx1 + 0.08, wy1 + 0.08, wz), (wx0 - 0.08, wy1 + 0.08, wz)], (0.24, 0.28, 0.34), outline_w=2.4)
        _draw_quad_3d(ctx, cam, [(wx0, wy0, wz + 0.004), (wx1, wy0, wz + 0.004), (wx1, wy1, wz + 0.004), (wx0, wy1, wz + 0.004)], (0.58, 0.74, 0.84), outline_w=2.0)
        # Window mullions
        wmx = (wx0 + wx1) * 0.5
        wmy = (wy0 + wy1) * 0.5
        for p_a, p_b in (((wmx, wy0, wz + 0.008), (wmx, wy1, wz + 0.008)), ((wx0, wmy, wz + 0.008), (wx1, wmy, wz + 0.008))):
            pa = cam.project_point(p_a)
            pb = cam.project_point(p_b)
            if pa and pb:
                ctx.set_source_rgb(0.90, 0.92, 0.94)
                ctx.set_line_width(4.0)
                ctx.move_to(pa[0], pa[1])
                ctx.line_to(pb[0], pb[1])
                ctx.stroke()
        # Curtains flanking the window (flat cartoon fabric with black outline)
        if room_cfg.get("curtains", True):
            curt_col = _rgb01(room_cfg.get("curtain_color"), (0.46, 0.56, 0.62))
            _draw_quad_3d(ctx, cam, [(wx0 - 0.12, wy1 + 0.12, wz + 0.012), (wx1 + 0.12, wy1 + 0.12, wz + 0.012), (wx1 + 0.12, wy1 + 0.17, wz + 0.012), (wx0 - 0.12, wy1 + 0.17, wz + 0.012)], (0.34, 0.25, 0.18), outline_w=1.8)
            _draw_quad_3d(ctx, cam, [(wx0 - 0.08, wy0 - 0.10, wz + 0.014), (wx0 + 0.28, wy0 - 0.10, wz + 0.014), (wx0 + 0.22, wy1 + 0.10, wz + 0.014), (wx0 - 0.12, wy1 + 0.10, wz + 0.014)], curt_col, outline_w=2.2)
            _draw_quad_3d(ctx, cam, [(wx1 - 0.28, wy0 - 0.10, wz + 0.014), (wx1 + 0.08, wy0 - 0.10, wz + 0.014), (wx1 + 0.12, wy1 + 0.10, wz + 0.014), (wx1 - 0.22, wy1 + 0.10, wz + 0.014)], curt_col, outline_w=2.2)
        # Warm golden sunlight patch cast from window onto floor & wall (single directional light toward front-right +X, +Z)
        _draw_quad_3d(ctx, cam, [(wx0 + 0.10, 0.005, -hz + 0.05), (wx1 + 0.10, 0.005, -hz + 0.05), (wx1 + 1.15, 0.005, -hz + 2.65), (wx0 + 0.95, 0.005, -hz + 2.65)], (1.0, 0.94, 0.74), alpha=0.23, outline_w=0.0)
        _draw_quad_3d(ctx, cam, [(wx0 + 0.05, 0.02, -hz + 0.02), (wx1, 0.02, -hz + 0.02), (wx1 + 0.15, wy0, wz + 0.002), (wx0, wy0, wz + 0.002)], (1.0, 0.94, 0.76), alpha=0.11, outline_w=0.0)

    # Wall clock on back wall (between window and painting, flat cartoon dial + black outline)
    if room_cfg.get("clock", True):
        _clk_x = float(room_cfg.get("clock_x", 0.25))
        _clk_y = float(room_cfg.get("clock_y", 2.28))
        clk_p = cam.project_point((_clk_x, _clk_y, -hz + 0.018))
        clk_r_p = cam.project_point((_clk_x + 0.22, _clk_y, -hz + 0.018))
        if clk_p and clk_r_p:
            cr_px = max(12.0, abs(clk_r_p[0] - clk_p[0]))
            ctx.arc(clk_p[0], clk_p[1], cr_px, 0.0, 2.0 * math.pi)
            ctx.set_source_rgb(0.32, 0.36, 0.42)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK_RGB)
            ctx.set_line_width(2.4)
            ctx.stroke()
            ctx.arc(clk_p[0], clk_p[1], cr_px * 0.82, 0.0, 2.0 * math.pi)
            ctx.set_source_rgb(0.97, 0.95, 0.90)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK_RGB)
            ctx.set_line_width(1.6)
            ctx.stroke()
            ctx.set_source_rgb(*_INK_RGB)
            ctx.set_line_width(2.2)
            ctx.move_to(clk_p[0], clk_p[1])
            ctx.line_to(clk_p[0], clk_p[1] - cr_px * 0.56)
            ctx.move_to(clk_p[0], clk_p[1])
            ctx.line_to(clk_p[0] + cr_px * 0.42, clk_p[1] + cr_px * 0.16)
            ctx.stroke()

    # Framed wall painting on right side of back wall
    if room_cfg.get("painting", True):
        px0, px1 = 0.85, 2.15
        py0, py1 = 1.45, 2.35
        pz = -hz + 0.015
        _draw_quad_3d(ctx, cam, [(px0, py0, pz), (px1, py0, pz), (px1, py1, pz), (px0, py1, pz)], (0.36, 0.28, 0.22), outline_w=2.4)
        _draw_quad_3d(ctx, cam, [(px0 + 0.08, py0 + 0.08, pz + 0.004), (px1 - 0.08, py0 + 0.08, pz + 0.004), (px1 - 0.08, py1 - 0.08, pz + 0.004), (px0 + 0.08, py1 - 0.08, pz + 0.004)], (0.86, 0.82, 0.74), outline_w=1.6)
        _draw_quad_3d(ctx, cam, [(px0 + 0.12, py0 + 0.10, pz + 0.007), (px1 - 0.12, py0 + 0.10, pz + 0.007), (px0 + 0.72, py0 + 0.55, pz + 0.007), (px0 + 0.35, py0 + 0.42, pz + 0.007)], (0.42, 0.56, 0.50), outline_w=1.4)


def _draw_prop_3d(ctx: cairo.Context, cam: Camera3D, obj: dict[str, Any]) -> None:
    otype = str(obj.get("type", "box_3d")).strip().lower()
    pos = obj.get("position") or [obj.get("x", 0.0), obj.get("y", 0.0), obj.get("z", 0.0)]
    cx, cy, cz = float(pos[0]), float(pos[1]), float(pos[2])
    yaw = float(obj.get("yaw", obj.get("rotation_y", 0.0)))
    sz = obj.get("size")

    if otype == "box_3d":
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (0.7, 0.7, 0.7)
        col = _rgb01(obj.get("color", obj.get("fill")), (0.68, 0.52, 0.36))
        _draw_box_3d(ctx, cam, cx, cy, cz, w, h, d, col, yaw_deg=yaw)

    elif otype == "pillar_3d":
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (0.45, 3.2, 0.45)
        col = _rgb01(obj.get("color", obj.get("fill")), (0.56, 0.60, 0.66))
        _draw_box_3d(ctx, cam, cx, cy, cz, w, h, d, col, yaw_deg=yaw)

    elif otype == "table_3d":
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (1.35, 0.74, 0.75)
        wood = _rgb01(obj.get("color", obj.get("fill")), (0.62, 0.44, 0.29))
        leg_col = _shade(wood, 0.76)
        top_t = 0.07
        leg_w = 0.07
        leg_h = max(0.1, h - top_t)
        ox, oz = w * 0.5 - leg_w * 0.85, d * 0.5 - leg_w * 0.85
        yr = math.radians(yaw)
        cs, sn = math.cos(yr), math.sin(yr)
        legs = []
        for lx, lz in ((-ox, -oz), (ox, -oz), (ox, oz), (-ox, oz)):
            wx = cx + lx * cs + lz * sn
            wz = cz - lx * sn + lz * cs
            dp = float(-cam.world_to_camera(np.array([wx, cy + leg_h * 0.5, wz]))[2])
            legs.append((dp, wx, wz))
        legs.sort(key=lambda it: it[0], reverse=True)
        for _dp, wx, wz in legs:
            _draw_box_3d(ctx, cam, wx, cy, wz, leg_w, leg_h, leg_w, leg_col, yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx, cy + leg_h, cz, w, top_t, d, wood, yaw_deg=yaw, outline_w=2.6)
        # Small coaster + coffee cup on table_3d
        if obj.get("show_decor", True):
            _draw_box_3d(ctx, cam, cx - w * 0.20, cy + h, cz + d * 0.05, 0.22, 0.025, 0.16, (0.86, 0.88, 0.90), yaw_deg=yaw + 8.0, outline_w=1.8)
            _draw_box_3d(ctx, cam, cx + w * 0.18, cy + h, cz - d * 0.06, 0.075, 0.095, 0.075, (0.95, 0.92, 0.84), yaw_deg=yaw, outline_w=1.8)

    elif otype == "bookshelf_3d":
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (1.1, 1.95, 0.38)
        wood = _rgb01(obj.get("color", obj.get("fill")), (0.55, 0.37, 0.24))
        _draw_box_3d(ctx, cam, cx, cy, cz, w, h, d, wood, yaw_deg=yaw, outline_w=2.6)
        # Colored book blocks embedded on front face
        book_cols = [(0.74, 0.40, 0.36), (0.34, 0.52, 0.68), (0.76, 0.66, 0.46), (0.38, 0.58, 0.48)]
        for si in range(3):
            sy = cy + 0.28 + si * 0.52
            _draw_box_3d(ctx, cam, cx, sy, cz + d * 0.08, w * 0.86, 0.04, d * 0.86, _shade(wood, 1.15), yaw_deg=yaw, outline_w=1.8)
            for bi in range(4):
                bx = cx - w * 0.30 + bi * (w * 0.19)
                _draw_box_3d(ctx, cam, bx, sy + 0.04, cz + d * 0.10, w * 0.14, 0.28 + (bi % 2) * 0.06, d * 0.72, book_cols[(si + bi) % len(book_cols)], yaw_deg=yaw, outline_w=1.8)
        # Small decorative clock / vase on top of bookshelf
        _draw_box_3d(ctx, cam, cx - w * 0.25, cy + h, cz, 0.14, 0.18, 0.12, (0.84, 0.62, 0.34), yaw_deg=yaw, outline_w=2.0)
        _draw_box_3d(ctx, cam, cx + w * 0.24, cy + h, cz, 0.16, 0.12, 0.12, (0.42, 0.68, 0.56), yaw_deg=yaw, outline_w=2.0)

    elif otype == "plant_3d":
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (0.48, 1.02, 0.48)
        pot_h = h * 0.34
        # Terracotta pot + upper rim
        _draw_box_3d(ctx, cam, cx, cy, cz, w * 0.66, pot_h * 0.82, d * 0.66, (0.74, 0.44, 0.31), yaw_deg=yaw, outline_w=2.4)
        _draw_box_3d(ctx, cam, cx, cy + pot_h * 0.80, cz, w * 0.76, pot_h * 0.20, d * 0.76, (0.80, 0.50, 0.36), yaw_deg=yaw, outline_w=2.4)
        # Rounded cartoon foliage leaves (projected 2D leaf lobes + black outlines, zero cubes)
        leaf_col = _rgb01(obj.get("color"), (0.35, 0.66, 0.46))
        leaf_hi = _shade(leaf_col, 1.14)
        leaf_lo = _shade(leaf_col, 0.84)
        base_p = cam.project_point((cx, cy + pot_h * 0.98, cz))
        top_p = cam.project_point((cx, cy + h, cz))
        side_p = cam.project_point((cx + w * 0.5, cy + pot_h + (h - pot_h) * 0.45, cz))
        if base_p and top_p and side_p:
            px_b, py_b, _ = base_p
            _px_t, py_t, _ = top_p
            span_y = max(24.0, py_b - py_t)
            span_x = max(20.0, abs(side_p[0] - px_b) * 1.15)
            # Stems
            ctx.set_source_rgb(0.22, 0.44, 0.28)
            ctx.set_line_width(3.0)
            for dx_s, dy_s in ((-0.45, -0.58), (0.0, -0.78), (0.45, -0.55)):
                ctx.move_to(px_b, py_b)
                ctx.line_to(px_b + dx_s * span_x, py_b + dy_s * span_y)
                ctx.stroke()
            # Overlapping cartoon oval leaves (back darker, front brighter)
            lobes = [
                (-0.46, -0.62, -0.55, 0.38, 0.62, leaf_lo),
                (0.46, -0.60, 0.55, 0.38, 0.62, leaf_lo),
                (-0.26, -0.82, -0.28, 0.36, 0.66, leaf_col),
                (0.26, -0.80, 0.28, 0.36, 0.66, leaf_col),
                (0.0, -0.88, 0.0, 0.38, 0.72, leaf_hi),
                (-0.34, -0.46, -0.78, 0.34, 0.54, leaf_hi),
                (0.34, -0.44, 0.78, 0.34, 0.54, leaf_hi),
            ]
            for ox_l, oy_l, rot_l, rx_l, ry_l, col_l in lobes:
                ctx.save()
                ctx.translate(px_b + ox_l * span_x, py_b + oy_l * span_y)
                ctx.rotate(rot_l)
                ctx.scale(rx_l * span_x, ry_l * span_y * 0.52)
                ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
                ctx.restore()
                ctx.set_source_rgb(*col_l)
                ctx.fill_preserve()
                ctx.set_source_rgb(*_INK_RGB)
                ctx.set_line_width(2.4)
                ctx.stroke()

    elif otype == "lamp_3d":
        h = float(sz[1]) if isinstance(sz, (list, tuple)) and len(sz) >= 2 else 1.75
        _draw_box_3d(ctx, cam, cx, cy, cz, 0.34, 0.06, 0.34, (0.28, 0.31, 0.36), yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx, cy + 0.06, cz, 0.05, h - 0.42, 0.05, (0.36, 0.40, 0.46), yaw_deg=yaw, outline_w=2.0)
        _draw_box_3d(ctx, cam, cx, cy + h - 0.36, cz, 0.42, 0.34, 0.42, (0.94, 0.85, 0.64), yaw_deg=yaw, outline_w=2.4)

    elif otype == "desk_3d":
        def_w, def_h, def_d = get_scale_spec_3d("desk_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        wood = _rgb01(obj.get("color", obj.get("fill")), (0.66, 0.46, 0.30))
        leg_col = _shade(wood, 0.72)
        top_t = 0.065
        leg_w = 0.075
        leg_h = max(0.2, h - top_t)
        # Left legs & right drawer pedestal
        ox, oz = w * 0.5 - leg_w * 0.85, d * 0.5 - leg_w * 0.85
        _draw_box_3d(ctx, cam, cx - ox, cy, cz - oz, leg_w, leg_h, leg_w, leg_col, yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx - ox, cy, cz + oz, leg_w, leg_h, leg_w, leg_col, yaw_deg=yaw, outline_w=2.2)
        ped_w = min(0.42, w * 0.32)
        ped_x = cx + w * 0.5 - ped_w * 0.55
        _draw_box_3d(ctx, cam, ped_x, cy, cz, ped_w, leg_h, d * 0.88, _shade(wood, 0.86), yaw_deg=yaw, outline_w=2.4)
        # Two drawer fronts + handles (tay nắm) on pedestal
        for dy_dr in (0.14, 0.42):
            _draw_box_3d(ctx, cam, ped_x, cy + dy_dr, cz + d * 0.445, ped_w * 0.82, 0.20, 0.02, _shade(wood, 0.95), yaw_deg=yaw, outline_w=1.8)
            _draw_box_3d(ctx, cam, ped_x, cy + dy_dr + 0.09, cz + d * 0.465, 0.11, 0.024, 0.025, (0.28, 0.30, 0.34), yaw_deg=yaw, outline_w=1.4)
        # Desktop surface
        _draw_box_3d(ctx, cam, cx, cy + leg_h, cz, w, top_t, d, wood, yaw_deg=yaw, outline_w=2.6)
        # Small coaster + coffee cup on table_3d
        if obj.get("show_decor", True):
            _draw_box_3d(ctx, cam, cx - w * 0.20, cy + h, cz + d * 0.05, 0.22, 0.025, 0.16, (0.86, 0.88, 0.90), yaw_deg=yaw + 8.0, outline_w=1.8)
            _draw_box_3d(ctx, cam, cx + w * 0.18, cy + h, cz - d * 0.06, 0.075, 0.095, 0.075, (0.95, 0.92, 0.84), yaw_deg=yaw, outline_w=1.8)
        # 3D Laptop on desktop (facing left toward seated character)
        if obj.get("show_laptop", True):
            lap_x = cx - w * 0.14
            lap_y = cy + h
            _draw_box_3d(ctx, cam, lap_x, lap_y, cz, 0.36, 0.025, 0.28, (0.28, 0.32, 0.38), yaw_deg=yaw, outline_w=2.0)
            _draw_box_3d(ctx, cam, lap_x + 0.17, lap_y + 0.025, cz, 0.03, 0.26, 0.28, (0.22, 0.26, 0.32), yaw_deg=yaw, outline_w=2.0)
            _draw_quad_3d(
                ctx, cam,
                [(lap_x + 0.152, lap_y + 0.05, cz - 0.11), (lap_x + 0.152, lap_y + 0.05, cz + 0.11),
                 (lap_x + 0.152, lap_y + 0.25, cz + 0.11), (lap_x + 0.152, lap_y + 0.25, cz - 0.11)],
                (0.54, 0.82, 0.96), outline_w=1.4,
            )
        # Small mug & muted sage notebook + pen holder on far side of desk (no bright yellow near character)
        if obj.get("show_cup", True):
            _draw_box_3d(ctx, cam, cx + w * 0.30, cy + h, cz - d * 0.16, 0.08, 0.10, 0.08, (0.94, 0.92, 0.86), yaw_deg=yaw, outline_w=1.8)
            _draw_box_3d(ctx, cam, cx + w * 0.14, cy + h, cz + d * 0.18, 0.22, 0.025, 0.16, (0.50, 0.64, 0.56), yaw_deg=yaw + 12.0, outline_w=1.8)
            _draw_box_3d(ctx, cam, cx + w * 0.36, cy + h, cz + d * 0.14, 0.07, 0.11, 0.07, (0.36, 0.54, 0.66), yaw_deg=yaw, outline_w=1.8)

    elif otype == "chair_3d":
        def_w, def_h, def_d = get_scale_spec_3d("chair_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        seat_h = float(obj.get("seat_height", get_scale_spec_3d("chair_3d").seat_m))
        col = _rgb01(obj.get("color", obj.get("fill")), (0.34, 0.46, 0.58))
        leg_col = (0.24, 0.27, 0.32)
        ox, oz = w * 0.40, d * 0.40
        for lx, lz in ((-ox, -oz), (ox, -oz), (ox, oz), (-ox, oz)):
            _draw_box_3d(ctx, cam, cx + lx, cy, cz + lz, 0.045, seat_h - 0.04, 0.045, leg_col, yaw_deg=yaw, outline_w=2.0)
            _draw_box_3d(ctx, cam, cx + lx, cy, cz + lz, 0.062, 0.025, 0.062, (0.18, 0.20, 0.24), yaw_deg=yaw, outline_w=1.6)
        # Chair side stretchers (thanh giằng chân ghế)
        _draw_box_3d(ctx, cam, cx, cy + 0.14, cz + oz, w * 0.76, 0.03, 0.03, leg_col, yaw_deg=yaw, outline_w=1.6)
        _draw_box_3d(ctx, cam, cx, cy + 0.14, cz - oz, w * 0.76, 0.03, 0.03, leg_col, yaw_deg=yaw, outline_w=1.6)
        # Seat cushion
        _draw_box_3d(ctx, cam, cx, cy + seat_h - 0.05, cz, w, 0.07, d, col, yaw_deg=yaw, outline_w=2.4)
        # Backrest (on left side by default so character faces right toward desk)
        back_side = str(obj.get("facing", "right")).lower()
        bx = cx - w * 0.42 if back_side == "right" else (cx + w * 0.42 if back_side == "left" else cx)
        bz = cz - d * 0.42 if back_side == "front" else cz
        bw = 0.08 if back_side in ("right", "left") else w
        bd = d if back_side in ("right", "left") else 0.08
        _draw_box_3d(ctx, cam, bx, cy + seat_h + 0.02, bz, bw, max(0.32, h - seat_h), bd, _shade(col, 0.92), yaw_deg=yaw, outline_w=2.4)

    elif otype == "sofa_3d":
        def_w, def_h, def_d = get_scale_spec_3d("sofa_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        seat_h = float(obj.get("seat_height", get_scale_spec_3d("sofa_3d").seat_m))
        fabric = _rgb01(obj.get("color", obj.get("fill")), (0.78, 0.40, 0.30))
        arm_w = 0.22
        back_d = 0.22
        # Wooden legs
        for lx, lz in ((-w * 0.44, -d * 0.38), (w * 0.44, -d * 0.38), (w * 0.44, d * 0.38), (-w * 0.44, d * 0.38)):
            _draw_box_3d(ctx, cam, cx + lx, cy, cz + lz, 0.07, 0.12, 0.07, (0.34, 0.24, 0.18), yaw_deg=yaw, outline_w=2.0)
        # Backrest
        _draw_box_3d(ctx, cam, cx, cy + 0.12, cz - d * 0.5 + back_d * 0.5, w, h - 0.12, back_d, _shade(fabric, 0.88), yaw_deg=yaw, outline_w=2.6)
        # Base & seat cushions
        _draw_box_3d(ctx, cam, cx, cy + 0.12, cz + back_d * 0.35, w - arm_w * 1.6, seat_h - 0.12, d - back_d * 0.65, fabric, yaw_deg=yaw, outline_w=2.6)
        # Left & right armrests
        arm_h = seat_h + 0.22
        _draw_box_3d(ctx, cam, cx - w * 0.5 + arm_w * 0.5, cy + 0.12, cz + 0.04, arm_w, arm_h - 0.12, d * 0.92, _shade(fabric, 0.94), yaw_deg=yaw, outline_w=2.4)
        _draw_box_3d(ctx, cam, cx + w * 0.5 - arm_w * 0.5, cy + 0.12, cz + 0.04, arm_w, arm_h - 0.12, d * 0.92, _shade(fabric, 0.94), yaw_deg=yaw, outline_w=2.4)
        # Two muted cartoon throw pillows (no bright yellow near character)
        _draw_box_3d(ctx, cam, cx + w * 0.28, cy + seat_h, cz - d * 0.16, 0.34, 0.30, 0.14, (0.85, 0.81, 0.73), yaw_deg=yaw - 10.0, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx + w * 0.14, cy + seat_h, cz - d * 0.19, 0.28, 0.26, 0.12, (0.48, 0.60, 0.66), yaw_deg=yaw + 8.0, outline_w=2.0)

    elif otype == "bed_3d":
        def_w, def_h, def_d = get_scale_spec_3d("bed_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        mat_h = float(obj.get("mattress_height", get_scale_spec_3d("bed_3d").seat_m))
        _draw_box_3d(ctx, cam, cx, cy, cz, w, mat_h * 0.70, d, (0.55, 0.38, 0.25), yaw_deg=yaw, outline_w=2.6)
        _draw_box_3d(ctx, cam, cx - w * 0.46, cy, cz, w * 0.08, h, d, (0.48, 0.32, 0.20), yaw_deg=yaw, outline_w=2.6)
        _draw_box_3d(ctx, cam, cx + w * 0.03, cy + mat_h * 0.70, cz, w * 0.90, mat_h * 0.30, d * 0.94, (0.94, 0.93, 0.90), yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx + w * 0.12, cy + mat_h * 0.74, cz, w * 0.68, mat_h * 0.30, d * 0.96, (0.76, 0.50, 0.40), yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx - w * 0.34, cy + mat_h, cz, w * 0.18, 0.14, d * 0.62, (0.97, 0.96, 0.93), yaw_deg=yaw, outline_w=2.0)

    elif otype == "door_3d":
        def_w, def_h, def_d = get_scale_spec_3d("door_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        _draw_box_3d(ctx, cam, cx, cy, cz, w + 0.10, h + 0.06, d, (0.42, 0.28, 0.18), yaw_deg=yaw, outline_w=2.6)
        _draw_box_3d(ctx, cam, cx, cy, cz + 0.015, w, h, d, (0.64, 0.46, 0.30), yaw_deg=yaw, outline_w=2.4)
        _draw_box_3d(ctx, cam, cx + w * 0.36, cy + h * 0.46, cz + d * 0.55, 0.08, 0.04, 0.05, (0.86, 0.72, 0.36), yaw_deg=yaw, outline_w=1.8)

    elif otype == "laptop_3d":
        def_w, def_h, def_d = get_scale_spec_3d("laptop_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        _draw_box_3d(ctx, cam, cx, cy, cz, w, 0.035, d, (0.30, 0.34, 0.40), yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx, cy + 0.035, cz - d * 0.46, w, h - 0.035, 0.035, (0.24, 0.28, 0.34), yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx, cy + 0.065, cz - d * 0.435, w * 0.88, (h - 0.075) * 0.88, 0.01, (0.56, 0.82, 0.95), yaw_deg=yaw, outline_w=1.4)

    elif otype == "phone_3d":
        def_w, def_h, def_d = get_scale_spec_3d("phone_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        _draw_box_3d(ctx, cam, cx, cy, cz, w, h, d, (0.18, 0.22, 0.28), yaw_deg=yaw, outline_w=2.0)
        _draw_box_3d(ctx, cam, cx, cy + h * 0.12, cz + d * 0.4, w * 0.78, h * 0.76, 0.005, (0.60, 0.86, 0.96), yaw_deg=yaw, outline_w=1.2)

    elif otype == "counter_3d":
        def_w, def_h, def_d = get_scale_spec_3d("counter_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        base_col = _rgb01(obj.get("color", obj.get("fill")), (0.48, 0.34, 0.24))
        top_col = _shade(base_col, 1.24)
        _draw_box_3d(ctx, cam, cx, cy, cz, w, h - 0.07, d, base_col, yaw_deg=yaw, outline_w=2.6)
        _draw_box_3d(ctx, cam, cx, cy + h - 0.07, cz, w + 0.08, 0.07, d + 0.08, top_col, yaw_deg=yaw, outline_w=2.6)
        variant = str(obj.get("variant", "cafe")).strip().lower()
        if variant == "checkout":
            # Cash register + conveyor belt strip
            _draw_box_3d(ctx, cam, cx - w * 0.22, cy + h, cz, w * 0.42, 0.03, d * 0.65, (0.24, 0.27, 0.31), yaw_deg=yaw, outline_w=1.8)
            _draw_box_3d(ctx, cam, cx + w * 0.22, cy + h, cz, 0.32, 0.24, 0.28, (0.34, 0.38, 0.44), yaw_deg=yaw, outline_w=2.0)
            _draw_box_3d(ctx, cam, cx + w * 0.22, cy + h + 0.24, cz - 0.04, 0.26, 0.18, 0.04, (0.58, 0.84, 0.94), yaw_deg=yaw, outline_w=1.6)
        else:
            # Cafe espresso machine + glass pastry case
            _draw_box_3d(ctx, cam, cx + w * 0.22, cy + h, cz - 0.05, 0.44, 0.40, 0.34, (0.36, 0.40, 0.46), yaw_deg=yaw, outline_w=2.2)
            _draw_box_3d(ctx, cam, cx - w * 0.24, cy + h, cz, 0.56, 0.32, 0.36, (0.82, 0.90, 0.94), yaw_deg=yaw, outline_w=2.0)

    elif otype == "shelf_3d":
        def_w, def_h, def_d = get_scale_spec_3d("shelf_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        frame_col = _rgb01(obj.get("color", obj.get("fill")), (0.82, 0.85, 0.88))
        _draw_box_3d(ctx, cam, cx, cy, cz - d * 0.42, w, h, 0.06, _shade(frame_col, 0.88), yaw_deg=yaw, outline_w=2.4)
        prod_cols = [(0.82, 0.36, 0.34), (0.38, 0.66, 0.48), (0.88, 0.68, 0.32), (0.36, 0.54, 0.78)]
        for tier in range(4):
            ty = cy + 0.14 + tier * ((h - 0.34) / 3.0)
            _draw_box_3d(ctx, cam, cx, ty, cz, w, 0.045, d, frame_col, yaw_deg=yaw, outline_w=2.0)
            for pi in range(5):
                px = cx - w * 0.38 + pi * (w * 0.19)
                _draw_box_3d(ctx, cam, px, ty + 0.045, cz + 0.04, w * 0.14, 0.22 + (pi % 2) * 0.05, d * 0.58, prod_cols[(tier + pi) % len(prod_cols)], yaw_deg=yaw, outline_w=1.8)

    elif otype == "tv_stand_3d":
        def_w, def_h, def_d = get_scale_spec_3d("tv_stand_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        wood = _rgb01(obj.get("color", obj.get("fill")), (0.54, 0.39, 0.27))
        cab_h = h * 0.38
        _draw_box_3d(ctx, cam, cx, cy + 0.08, cz, w, cab_h, d, wood, yaw_deg=yaw, outline_w=2.4)
        # TV stand neck + flat screen
        _draw_box_3d(ctx, cam, cx, cy + 0.08 + cab_h, cz, 0.14, 0.12, 0.10, (0.24, 0.27, 0.32), yaw_deg=yaw, outline_w=2.0)
        tv_y = cy + 0.20 + cab_h
        tv_h = max(0.50, h - cab_h - 0.20)
        _draw_box_3d(ctx, cam, cx, tv_y, cz, w * 0.84, tv_h, 0.06, (0.18, 0.21, 0.26), yaw_deg=yaw, outline_w=2.4)
        _draw_box_3d(ctx, cam, cx, tv_y + 0.05, cz + 0.032, w * 0.78, tv_h - 0.10, 0.01, (0.44, 0.62, 0.74), yaw_deg=yaw, outline_w=1.4)

    elif otype == "bench_3d":
        def_w, def_h, def_d = get_scale_spec_3d("bench_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        seat_h = float(obj.get("seat_height", get_scale_spec_3d("bench_3d").seat_m))
        wood = _rgb01(obj.get("color", obj.get("fill")), (0.64, 0.44, 0.28))
        iron = (0.24, 0.27, 0.31)
        for lx in (-w * 0.42, w * 0.42):
            _draw_box_3d(ctx, cam, cx + lx, cy, cz, 0.07, seat_h, d * 0.84, iron, yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx, cy + seat_h - 0.05, cz + 0.04, w, 0.07, d * 0.86, wood, yaw_deg=yaw, outline_w=2.4)
        _draw_box_3d(ctx, cam, cx, cy + seat_h + 0.08, cz - d * 0.36, w, max(0.32, h - seat_h - 0.06), 0.07, _shade(wood, 0.92), yaw_deg=yaw, outline_w=2.4)

    elif otype == "tree_3d":
        def_w, def_h, def_d = get_scale_spec_3d("tree_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        trunk_h = h * 0.48
        _draw_box_3d(ctx, cam, cx, cy, cz, w * 0.18, trunk_h, d * 0.18, (0.48, 0.34, 0.24), yaw_deg=yaw, outline_w=2.4)
        leaf_col = _rgb01(obj.get("color"), (0.34, 0.64, 0.42))
        base_p = cam.project_point((cx, cy + trunk_h * 0.92, cz))
        top_p = cam.project_point((cx, cy + h, cz))
        side_p = cam.project_point((cx + w * 0.55, cy + trunk_h + (h - trunk_h) * 0.45, cz))
        if base_p and top_p and side_p:
            px_b, py_b, _ = base_p
            span_y = max(36.0, py_b - top_p[1])
            span_x = max(56.0, abs(side_p[0] - px_b) * 1.45)
            for ox_l, oy_l, rx_l, ry_l, col_l in (
                (-0.46, -0.34, 0.50, 0.40, _shade(leaf_col, 0.85)),
                (0.46, -0.34, 0.50, 0.40, _shade(leaf_col, 0.88)),
                (0.0, -0.64, 0.62, 0.48, leaf_col),
                (-0.18, -0.48, 0.44, 0.34, _shade(leaf_col, 1.12)),
            ):
                ctx.save()
                ctx.translate(px_b + ox_l * span_x, py_b + oy_l * span_y)
                ctx.scale(rx_l * span_x, ry_l * span_y)
                ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
                ctx.restore()
                ctx.set_source_rgb(*col_l)
                ctx.fill_preserve()
                ctx.set_source_rgb(*_INK_RGB)
                ctx.set_line_width(2.6)
                ctx.stroke()

    elif otype == "streetlamp_3d":
        def_w, def_h, def_d = get_scale_spec_3d("streetlamp_3d").to_meters()
        h = float(sz[1]) if isinstance(sz, (list, tuple)) and len(sz) >= 2 else def_h
        pole = (0.24, 0.27, 0.32)
        _draw_box_3d(ctx, cam, cx, cy, cz, 0.26, 0.14, 0.26, pole, yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx, cy + 0.14, cz, 0.07, h - 0.42, 0.07, pole, yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx, cy + h - 0.30, cz, 0.30, 0.28, 0.30, (0.96, 0.90, 0.68), yaw_deg=yaw, outline_w=2.4)

    elif otype == "shopping_cart_3d":
        def_w, def_h, def_d = get_scale_spec_3d("shopping_cart_3d").to_meters()
        w, h, d = (float(sz[0]), float(sz[1]), float(sz[2])) if isinstance(sz, (list, tuple)) and len(sz) >= 3 else (def_w, def_h, def_d)
        metal = (0.64, 0.69, 0.75)
        # 4 wheels + vertical frame struts connecting tray to basket
        for lx, lz in ((-w * 0.38, -d * 0.38), (w * 0.38, -d * 0.38), (w * 0.38, d * 0.38), (-w * 0.38, d * 0.38)):
            _draw_box_3d(ctx, cam, cx + lx, cy, cz + lz, 0.08, 0.10, 0.08, (0.20, 0.22, 0.26), yaw_deg=yaw, outline_w=1.8)
            _draw_box_3d(ctx, cam, cx + lx, cy + 0.10, cz + lz, 0.04, h * 0.42, 0.04, metal, yaw_deg=yaw, outline_w=1.8)
        _draw_box_3d(ctx, cam, cx, cy + 0.12, cz, w * 0.86, 0.05, d * 0.86, metal, yaw_deg=yaw, outline_w=2.0)
        _draw_box_3d(ctx, cam, cx, cy + h * 0.45, cz, w, h * 0.45, d, (0.76, 0.80, 0.84), yaw_deg=yaw, outline_w=2.2)
        _draw_box_3d(ctx, cam, cx - w * 0.48, cy + h * 0.88, cz, 0.06, 0.06, d * 0.94, (0.82, 0.32, 0.30), yaw_deg=yaw, outline_w=2.0)


def _prop_shadow_radii(obj: dict[str, Any]) -> tuple[float, float]:
    sz = obj.get("size")
    if isinstance(sz, (list, tuple)) and len(sz) >= 3:
        return (float(sz[0]) * 0.56, float(sz[2]) * 0.56)
    otype = str(obj.get("type", "box_3d")).lower()
    sp = get_scale_spec_3d(otype)
    if otype in SUPPORTED_3D_OBJECT_TYPES and otype not in ("box_3d", "pillar_3d"):
        w_m, _h_m, d_m = sp.to_meters()
        return (w_m * 0.56, d_m * 0.56)
    return (0.38, 0.38)


def _eval_char_3d_pos(ch: dict[str, Any], local_t: float, scene_dur: float) -> tuple[tuple[float, float, float], float, float]:
    """Return ((x, y, z), distance_m, dx_world)."""
    raw_p = ch.get("position_3d") or ch.get("position") or [0.0, 0.0, 0.0]
    p0 = (float(raw_p[0]), float(raw_p[1]) if len(raw_p) >= 3 else 0.0, float(raw_p[2]) if len(raw_p) >= 3 else 0.0)
    mt = ch.get("move_to_3d") or ch.get("move_to")
    if isinstance(mt, (list, tuple)) and len(mt) >= 3:
        p1 = (float(mt[0]), float(mt[1]), float(mt[2]))
        mdur = max(0.01, float(ch.get("move_duration", scene_dur)))
        mstart = float(ch.get("move_start", 0.0))
        mu = max(0.0, min(1.0, (local_t - mstart) / mdur))
        cur = (
            p0[0] + (p1[0] - p0[0]) * mu,
            p0[1] + (p1[1] - p0[1]) * mu,
            p0[2] + (p1[2] - p0[2]) * mu,
        )
        dist_m = math.hypot(cur[0] - p0[0], cur[2] - p0[2])
        return cur, dist_m, (p1[0] - p0[0])
    return p0, 0.0, 0.0


def render_3d_world_canvas(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    out_w: int,
    out_h: int,
    local_t: float,
    global_t: float,
    u: float,
    dialogue_state: Any = None,
) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
    """Render 3D room + 3D props + depth-sorted 2D characters into an RGBA canvas (out_w, out_h)."""
    del global_t
    scene_dur = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
    cam_cfg = scene.get("camera_3d") if isinstance(scene.get("camera_3d"), dict) else (scene.get("camera") if isinstance(scene.get("camera"), dict) else {})

    # Estimate primary character world position for camera preset framing (wide / medium / close_up)
    focus_pos_3d: tuple[float, float, float] | None = None
    raw_chars = scene.get("characters", []) or []
    if raw_chars and isinstance(raw_chars[0], dict):
        fp, _, _ = _eval_char_3d_pos(raw_chars[0], local_t, scene_dur)
        focus_pos_3d = fp
    cam = evaluate_camera_3d(cam_cfg, u, out_w, out_h, focus_pos_3d=focus_pos_3d)

    room_cfg = scene.get("room_3d") if isinstance(scene.get("room_3d"), dict) else {}

    # 1. Draw 3D room shell + all floor contact shadows on a Cairo surface
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgb(0.14, 0.17, 0.22)
    ctx.paint()

    _draw_room_shell(ctx, cam, room_cfg)

    objs_3d: list[dict[str, Any]] = []
    objs_3d_by_id: dict[str, dict[str, Any]] = {}
    for key in ("objects_3d", "objects"):
        raw_list = scene.get(key)
        if isinstance(raw_list, list):
            for o in raw_list:
                if isinstance(o, dict) and str(o.get("type", "")).lower() in SUPPORTED_3D_OBJECT_TYPES:
                    objs_3d.append(o)
                    if o.get("id"):
                        objs_3d_by_id[str(o["id"])] = o

    # Auto-add a matching chair_3d when a character uses sit_at_desk / use_computer without an explicit chair_3d nearby
    has_explicit_chair = any(str(o.get("type", "")).lower() == "chair_3d" for o in objs_3d)
    for ch in scene.get("characters", []) or []:
        if not isinstance(ch, dict):
            continue
        inter = str(ch.get("interaction") or "").strip().lower()
        iw = str(ch.get("interact_with") or "")
        if inter in ("sit_at_desk", "use_computer") and iw in objs_3d_by_id and not has_explicit_chair:
            d_obj = objs_3d_by_id[iw]
            dp = d_obj.get("position") or [0.0, 0.0, 0.0]
            dsz = d_obj.get("size") or list(get_scale_spec_3d("desk_3d").to_meters())
            auto_ch = {
                "id": f"__auto_chair_{iw}",
                "type": "chair_3d",
                "position": [float(dp[0]) - float(dsz[0]) * 0.56, float(dp[1]), float(dp[2]) - 0.04],
                "facing": "right",
                "color": "#455a6e",
            }
            objs_3d.append(auto_ch)
            objs_3d_by_id[auto_ch["id"]] = auto_ch

    # Directional floor shadows for 3D objects (light from back-left window -> cast toward +X, +Z)
    for o in objs_3d:
        pos = o.get("position") or [o.get("x", 0.0), o.get("y", 0.0), o.get("z", 0.0)]
        srx, srz = _prop_shadow_radii(o)
        _draw_floor_shadow_3d(ctx, cam, float(pos[0]), float(pos[2]), srx, srz, alpha=0.20, light_dx=0.16, light_dz=0.12)
        if str(o.get("type", "")).lower() in ("table_3d", "desk_3d"):
            # Extra under-table / under-desk darker ambient shadow
            _draw_floor_shadow_3d(ctx, cam, float(pos[0]), float(pos[2]), srx * 0.85, srz * 0.82, alpha=0.16, y_bias=0.0045)

    # Prepare 2D characters in 3D space + their floor shadows
    char_items: list[dict[str, Any]] = []
    char_centers: dict[str, tuple[float, float]] = {}
    _HERO_M_TO_PX = float(config.CHARACTER_BASE_HEIGHT) / HERO_HEIGHT_M
    f_px = cam.focal_px

    _top_chars_3d = v4_doc.get("characters") if isinstance(v4_doc.get("characters"), dict) else {}
    for _raw_ch in scene.get("characters", []) or []:
        if not isinstance(_raw_ch, dict):
            continue
        cid = str(_raw_ch.get("id", "main_character"))
        ch = {**_top_chars_3d[cid], **_raw_ch} if (cid in _top_chars_3d and isinstance(_top_chars_3d[cid], dict)) else _raw_ch
        inter = str(ch.get("interaction") or "").strip().lower()
        iw = str(ch.get("interact_with") or "")
        target_3d = objs_3d_by_id.get(iw) if iw else None

        wpos, dist_m, travel_dx = _eval_char_3d_pos(ch, local_t, scene_dur)
        pose = str(ch.get("pose", "idle"))
        expr = str(ch.get("expression", "neutral"))
        facing = str(ch.get("facing", "right" if travel_dx >= 0.0 else "left"))
        is_sitting = pose in (
            "sitting", "sitting_relaxed", "sitting_work", "sitting_talk", "sitting_phone",
            "sofa_relax", "sofa_watch_tv", "sofa_recline", "sofa_phone", "typing", "using_mouse", "writing",
        )
        resolved_hold = ch.get("hold")
        l_gest = ch.get("l_hand_gesture")
        r_gest = ch.get("r_hand_gesture")
        ik_world_3d: dict[str, tuple[float, float, float]] = {}
        depth_bias = 0.0

        # Resolve 3D furniture interactions (sit_at_desk, sit_on_chair, sit_on_sofa, hold_*)
        if inter in ("sit_at_desk", "use_computer") and target_3d is not None:
            dp = target_3d.get("position") or [0.0, 0.0, 0.0]
            dsz = target_3d.get("size") or list(get_scale_spec_3d("desk_3d").to_meters())
            wpos = (float(dp[0]) - float(dsz[0]) * 0.56, float(dp[1]), float(dp[2]) + 0.02)
            is_sitting = True
            if "pose" not in ch:
                pose = "typing"
            if "facing" not in ch:
                facing = "right"
            # Keyboard on top of desk_3d laptop
            kb_x = float(dp[0]) - float(dsz[0]) * 0.18
            kb_y = float(dp[1]) + float(dsz[1]) + 0.03
            kb_z = float(dp[2])
            ik_world_3d["l_hand"] = (kb_x - 0.05, kb_y, kb_z - 0.04)
            ik_world_3d["r_hand"] = (kb_x + 0.04, kb_y, kb_z + 0.04)
            l_gest = l_gest or "keyboard_rest"
            r_gest = r_gest or "keyboard_press"
            # Render seated character slightly in front of desk & chair so hands sit on top of keyboard cleanly
            depth_bias = -0.14
        elif inter == "sit_on_chair" and target_3d is not None:
            cp = target_3d.get("position") or [0.0, 0.0, 0.0]
            wpos = (float(cp[0]) + 0.03, float(cp[1]), float(cp[2]) + 0.04)
            is_sitting = True
            if "pose" not in ch:
                pose = "sitting_relaxed"
            depth_bias = -0.12
        elif inter == "sit_on_sofa" and target_3d is not None:
            sp = target_3d.get("position") or [0.0, 0.0, 0.0]
            ssz = target_3d.get("size") or list(get_scale_spec_3d("sofa_3d").to_meters())
            seat_x_off = float(ch.get("seat_offset_x", -0.25))
            wpos = (float(sp[0]) + seat_x_off, float(sp[1]), float(sp[2]) + float(ssz[2]) * 0.22)
            is_sitting = True
            if "pose" not in ch:
                pose = "sofa_relax"
            if "facing" not in ch:
                facing = "right"
            depth_bias = -0.26
        elif inter in ("hold_phone", "hold_book", "read_book", "hold_cup", "drink_cup"):
            item_map = {"hold_phone": "phone", "hold_book": "book", "read_book": "book", "hold_cup": "coffee_mug", "drink_cup": "coffee_mug"}
            if resolved_hold is None:
                resolved_hold = {"right": item_map[inter], "hand": "both" if inter == "read_book" else "right"}
            if "pose" not in ch:
                pose = {"hold_phone": "holding_phone", "hold_book": "holding_book", "read_book": "reading", "hold_cup": "holding_cup", "drink_cup": "drinking"}[inter]

        if resolved_hold is None:
            _pose_default_hold = {
                "holding_phone": {"right": "phone"}, "using_phone": {"right": "phone"}, "phone_call": {"right": "phone"},
                "sitting_phone": {"right": "phone"}, "sofa_phone": {"right": "phone"}, "walk_with_phone": {"right": "phone"},
                "holding_book": {"right": "book"}, "reading": {"right": "book"}, "walk_with_book": {"right": "book"},
                "holding_cup": {"right": "coffee_mug"}, "drinking": {"right": "coffee_mug"}, "walk_with_cup": {"right": "coffee_mug"},
            }
            resolved_hold = _pose_default_hold.get(pose)

        proj = cam.project_point(wpos)
        if proj is None:
            continue
        fx, fy, depth = proj

        user_scale = float(ch.get("scale", 1.0))
        proj_scale = max(0.25, min(2.8, user_scale * (HERO_HEIGHT_M * f_px / depth) / float(config.CHARACTER_BASE_HEIGHT)))
        dist_px = dist_m * _HERO_M_TO_PX * proj_scale

        # Convert any 3D IK targets (e.g. desk keyboard) into character patch-local coordinates
        ik_local: dict[str, tuple[float, float]] = {}
        if ik_world_3d:
            base_h = config.CHARACTER_BASE_HEIGHT * proj_scale
            pw = max(260, int(round(base_h * 1.45)))
            ph = max(300, int(round(base_h * 1.50)))
            pcx, pgy = pw * 0.5, ph * 0.88
            for tk, w3 in ik_world_3d.items():
                tp = cam.project_point(w3)
                if tp is not None:
                    lx = pcx + (tp[0] - fx)
                    if facing == "left":
                        lx = pw - lx
                    ly = pgy + (tp[1] - fy)
                    ik_local[tk] = (lx, ly)

        _mouth_ov_3d = None
        _speaking_3d = bool(ch.get("speaking", False))
        _expr_3d = expr
        if dialogue_state is not None:
            _dl_k3 = str(ch.get("instance_id") or cid)
            if _dl_k3 not in dialogue_state.mouth_open_by_char:
                _dl_k3 = cid
            if _dl_k3 in dialogue_state.mouth_open_by_char:
                _mouth_ov_3d = dialogue_state.mouth_open_by_char[_dl_k3]
                _speaking_3d = _mouth_ov_3d > 0.08
            if _dl_k3 in dialogue_state.emotion_by_char:
                _expr_3d = dialogue_state.emotion_by_char[_dl_k3]

        _prev_pose_3d = None
        _pose_blend_3d = 1.0
        _joints_3d: dict[str, float] | None = None
        _gaze_3d: tuple[float, float] | None = None
        _idle_3d = ch.get("idle_config")
        _sc_style_3d = str(scene.get("style") or v4_doc.get("style") or "story").strip().lower()
        if _sc_style_3d == "film" or ch.get("actions") or ch.get("look_at"):
            from v_film.acting import resolve_character_acting
            _cpos_3d = {}
            for _oc3 in scene.get("characters", []) or []:
                if isinstance(_oc3, dict):
                    _ok3 = str(_oc3.get("instance_id") or _oc3.get("id") or "")
                    _op3 = _oc3.get("position") or [0.0, 0.0, 0.0]
                    if _ok3 and isinstance(_op3, (list, tuple)) and len(_op3) >= 3:
                        _cpos_3d[_ok3] = (float(_op3[0]), float(_op3[2]))
            _act3 = resolve_character_acting(
                v4_doc=v4_doc,
                scene=scene,
                ch=ch,
                char_id=str(ch.get("instance_id") or cid),
                local_t=local_t,
                base_pose=pose,
                base_facing=facing,
                base_expression=_expr_3d,
                is_sitting=is_sitting,
                is_speaking=_speaking_3d,
                mouth_open=float(_mouth_ov_3d or 0.0),
                active_speaker=dialogue_state.active_speaker if dialogue_state is not None else None,
                speaker_emotion=(
                    dialogue_state.emotion_by_char.get(dialogue_state.active_speaker)
                    if (dialogue_state is not None and dialogue_state.active_speaker)
                    else None
                ),
                char_positions=_cpos_3d,
            )
            pose = _act3.pose
            _prev_pose_3d = _act3.prev_pose
            _pose_blend_3d = _act3.pose_blend
            facing = _act3.facing
            _expr_3d = _act3.expression
            _joints_3d = _act3.joint_overrides or None
            _gaze_3d = _act3.gaze_vector
            if _act3.l_hand_gesture is not None:
                l_gest = _act3.l_hand_gesture
            if _act3.r_hand_gesture is not None:
                r_gest = _act3.r_hand_gesture
            _idle_3d = _act3.idle_config

        char_rgba = character.draw_character(
            char_id=cid,
            pose=pose,
            t=local_t,
            position=(fx, fy),
            scale=proj_scale,
            facing=facing,
            expression=_expr_3d,
            distance_px=dist_px,
            scene_u=u,
            prev_pose=_prev_pose_3d,
            pose_blend=_pose_blend_3d,
            speaking=_speaking_3d,
            hold=resolved_hold,
            mouth_open_override=_mouth_ov_3d,
            is_sitting=is_sitting,
            idle_config=_idle_3d,
            joint_overrides=_joints_3d,
            ik_targets=ik_local or None,
            l_hand_gesture=str(l_gest) if l_gest else None,
            r_hand_gesture=str(r_gest) if r_gest else None,
            gaze_vector=_gaze_3d,
            shirt_color_override=ch.get("shirt_color"),
            npc_config=ch.get("npc_config") or {k: ch[k] for k in ("age_group", "hair_style", "hair_color", "skin_color", "cheek_color", "iris_color", "glasses", "cheeks", "height_scale", "outfit_style", "body_shape") if k in ch},
            role=ch.get("role"),
            clothing_style=ch.get("clothing_style") or ch.get("outfit_style"),
            limb_visibility={"shadow": False},  # Per-foot contact shadows drawn on floor below!
        )
        # Per-foot contact shadow following each shoe sole during standing/walking
        if not is_sitting:
            anc = character.get_character_world_anchors(char_rgba, (fx, fy))
            if "l_foot" in anc and "r_foot" in anc:
                _draw_foot_contact_shadow_2d(ctx, anc["l_foot"], proj_scale)
                _draw_foot_contact_shadow_2d(ctx, anc["r_foot"], proj_scale)
            else:
                _draw_floor_shadow_3d(ctx, cam, wpos[0], wpos[2], 0.34, 0.20, alpha=0.22)
        else:
            _draw_floor_shadow_3d(ctx, cam, wpos[0], wpos[2], 0.30, 0.18, alpha=0.18)
        char_centers[cid] = (fx, fy - 140.0 * proj_scale)
        char_items.append({
            "kind": "character",
            "depth": depth + depth_bias,
            "rgba": char_rgba,
            "foot_xy": (fx, fy),
        })

    canvas_rgba = style_lib.surface_to_pil(surf)

    # 2. Sort 3D props and 2D characters back-to-front by camera depth so occlusion is exact
    render_queue: list[dict[str, Any]] = []
    for o in objs_3d:
        pos = o.get("position") or [o.get("x", 0.0), o.get("y", 0.0), o.get("z", 0.0)]
        cam_p = cam.world_to_camera(np.array([float(pos[0]), float(pos[1]), float(pos[2])], dtype=np.float64))
        depth_o = float(-cam_p[2])
        if depth_o > 0.18:
            render_queue.append({"kind": "prop_3d", "depth": depth_o, "obj": o})
    render_queue.extend(char_items)
    render_queue.sort(key=lambda it: it["depth"], reverse=True)

    # 3. Composite sorted entities (batch consecutive 3D props on a fresh cairo surface for speed)
    prop_batch: list[dict[str, Any]] = []

    def _flush_props() -> None:
        nonlocal prop_batch
        if not prop_batch:
            return
        psurf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
        pctx = cairo.Context(psurf)
        pctx.set_line_cap(cairo.LINE_CAP_ROUND)
        pctx.set_line_join(cairo.LINE_JOIN_ROUND)
        for po in prop_batch:
            _draw_prop_3d(pctx, cam, po)
        canvas_rgba.alpha_composite(style_lib.surface_to_pil(psurf))
        prop_batch = []

    for item in render_queue:
        if item["kind"] == "prop_3d":
            prop_batch.append(item["obj"])
        else:
            _flush_props()
            ch_im = item["rgba"]
            fx, fy = item["foot_xy"]
            ax, ay = ch_im.info.get("anchor", (ch_im.width // 2, int(ch_im.height * 0.88)))
            canvas_rgba.alpha_composite(ch_im, dest=(int(round(fx - ax)), int(round(fy - ay))))
    _flush_props()

    return canvas_rgba, char_centers

