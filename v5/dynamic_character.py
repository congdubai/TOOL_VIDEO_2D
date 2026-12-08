"""Universal Code-Defined Character Rig (V5 Dynamic Character System).

Cho phép AI bên ngoài tự thiết kế nhân vật, hình dáng thân, trang phục và phụ kiện
hoàn toàn bằng JSON, SVG và vector primitives/Bezier curves mà không cần sửa mã Python.
"""
from __future__ import annotations

import io
import math
import re
from typing import Any

import cairo
from PIL import Image

import character as v4_char
import config
import style as style_lib
from v4 import svg_renderer
from v5.clothing import draw_torso_with_clothing, get_body_shape, normalize_clothing_style
from v5.npc_rig import _draw_cartoon_hand, _draw_npc_hair, _load_json as _load_mc_json
from v5.skeleton import SkeletonDimensions, draw_skeleton_debug_overlay, resolve_speed_multiplier, solve_skeleton

_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcQqZz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?")


def _parse_color(col: Any, fallback: tuple[float, float, float] = (0.15, 0.15, 0.15)) -> tuple[float, float, float]:
    if not col or not isinstance(col, str):
        return fallback
    s = col.strip()
    if s.startswith("#"):
        h = s.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) >= 6:
            return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)
    return fallback


def _trace_svg_d(ctx: cairo.Context, d_str: str) -> None:
    """Parse chuỗi SVG path d='...' cơ bản (M/m, L/l, H/h, V/v, C/c, Q/q, Z/z) sang Cairo path."""
    tokens = _PATH_TOKEN_RE.findall(d_str or "")
    idx = 0
    cmd = ""
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0

    def _is_num(pos: int) -> bool:
        return pos < len(tokens) and not tokens[pos].isalpha()

    def _next_f() -> float:
        nonlocal idx
        v = float(tokens[idx])
        idx += 1
        return v

    while idx < len(tokens):
        if tokens[idx].isalpha():
            cmd = tokens[idx]
            idx += 1
            if cmd in ("Z", "z"):
                ctx.close_path()
                cx, cy = sx, sy
                continue
        if not cmd:
            break

        if cmd in ("M", "m"):
            x, y = _next_f(), _next_f()
            if cmd == "m":
                x += cx
                y += cy
            ctx.move_to(x, y)
            cx, cy = x, y
            sx, sy = x, y
            cmd = "L" if cmd == "M" else "l"
            while _is_num(idx):
                nx, ny = _next_f(), _next_f()
                if cmd == "l":
                    nx += cx
                    ny += cy
                ctx.line_to(nx, ny)
                cx, cy = nx, ny
        elif cmd in ("L", "l"):
            while _is_num(idx):
                x, y = _next_f(), _next_f()
                if cmd == "l":
                    x += cx
                    y += cy
                ctx.line_to(x, y)
                cx, cy = x, y
        elif cmd in ("H", "h"):
            while _is_num(idx):
                x = _next_f() + (cx if cmd == "h" else 0.0)
                ctx.line_to(x, cy)
                cx = x
        elif cmd in ("V", "v"):
            while _is_num(idx):
                y = _next_f() + (cy if cmd == "v" else 0.0)
                ctx.line_to(cx, y)
                cy = y
        elif cmd in ("C", "c"):
            while _is_num(idx):
                x1, y1, x2, y2, x3, y3 = (_next_f() for _ in range(6))
                if cmd == "c":
                    x1, y1 = x1 + cx, y1 + cy
                    x2, y2 = x2 + cx, y2 + cy
                    x3, y3 = x3 + cx, y3 + cy
                ctx.curve_to(x1, y1, x2, y2, x3, y3)
                cx, cy = x3, y3
        elif cmd in ("Q", "q"):
            while _is_num(idx):
                qx, qy, x2, y2 = (_next_f() for _ in range(4))
                if cmd == "q":
                    qx, qy = qx + cx, qy + cy
                    x2, y2 = x2 + cx, y2 + cy
                c1x = cx + (2.0 / 3.0) * (qx - cx)
                c1y = cy + (2.0 / 3.0) * (qy - cy)
                c2x = x2 + (2.0 / 3.0) * (qx - x2)
                c2y = y2 + (2.0 / 3.0) * (qy - y2)
                ctx.curve_to(c1x, c1y, c2x, c2y, x2, y2)
                cx, cy = x2, y2
        else:
            idx += 1


def _paint_svg_on_cairo(ctx: cairo.Context, svg_text: str, x: float, y: float, w: float, h: float) -> None:
    """Render chuỗi SVG an toàn bằng v4.svg_renderer và vẽ vào Cairo context tại (x, y, w, h)."""
    pw = max(16, int(round(w)))
    ph = max(16, int(round(h)))
    pil_img = svg_renderer.render_svg_to_pil(svg_text, pw, ph)
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    buf.seek(0)
    img_surf = cairo.ImageSurface.create_from_png(buf)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(w / max(1.0, img_surf.get_width()), h / max(1.0, img_surf.get_height()))
    ctx.set_source_surface(img_surf, 0, 0)
    ctx.paint()
    ctx.restore()


def _draw_vector_layer(ctx: cairo.Context, layer: dict[str, Any], default_stroke: tuple[float, float, float]) -> None:
    """Vẽ một vector primitive hoặc SVG layer vào Cairo context."""
    ltype = str(layer.get("type", "path")).lower()
    if ltype == "svg" or ("svg" in layer and isinstance(layer["svg"], str)):
        _paint_svg_on_cairo(
            ctx,
            str(layer["svg"]),
            float(layer.get("x", -50.0)),
            float(layer.get("y", 0.0)),
            float(layer.get("width", 100.0)),
            float(layer.get("height", 100.0)),
        )
        return

    fill_col = layer.get("fill")
    stroke_col = layer.get("stroke")
    sw = float(layer.get("stroke_width", 2.4))

    ctx.new_path()
    if ltype == "path":
        _trace_svg_d(ctx, str(layer.get("d", "")))
    elif ltype == "rect":
        rx = float(layer.get("x", 0.0))
        ry = float(layer.get("y", 0.0))
        rw = float(layer.get("width", 10.0))
        rh = float(layer.get("height", 10.0))
        rad = float(layer.get("rx", 0.0))
        if rad > 0.0:
            r = min(rad, rw * 0.5, rh * 0.5)
            ctx.move_to(rx + r, ry)
            ctx.line_to(rx + rw - r, ry)
            ctx.arc(rx + rw - r, ry + r, r, -math.pi * 0.5, 0.0)
            ctx.line_to(rx + rw, ry + rh - r)
            ctx.arc(rx + rw - r, ry + rh - r, r, 0.0, math.pi * 0.5)
            ctx.line_to(rx + r, ry + rh)
            ctx.arc(rx + r, ry + rh - r, r, math.pi * 0.5, math.pi)
            ctx.line_to(rx, ry + r)
            ctx.arc(rx + r, ry + r, r, math.pi, 1.5 * math.pi)
            ctx.close_path()
        else:
            ctx.rectangle(rx, ry, rw, rh)
    elif ltype == "circle":
        ctx.arc(float(layer.get("cx", 0.0)), float(layer.get("cy", 0.0)), float(layer.get("r", 3.0)), 0.0, 6.2832)
    elif ltype == "ellipse":
        ctx.save()
        ctx.translate(float(layer.get("cx", 0.0)), float(layer.get("cy", 0.0)))
        ctx.scale(max(0.5, float(layer.get("rx", 5.0))), max(0.5, float(layer.get("ry", 5.0))))
        ctx.arc(0.0, 0.0, 1.0, 0.0, 6.2832)
        ctx.restore()
    elif ltype in ("polygon", "polyline"):
        pts = layer.get("points", [])
        if pts:
            ctx.move_to(float(pts[0][0]), float(pts[0][1]))
            for pt in pts[1:]:
                ctx.line_to(float(pt[0]), float(pt[1]))
            if ltype == "polygon":
                ctx.close_path()
    elif ltype == "line":
        ctx.move_to(float(layer.get("x1", 0.0)), float(layer.get("y1", 0.0)))
        ctx.line_to(float(layer.get("x2", 0.0)), float(layer.get("y2", 0.0)))
    elif ltype == "bezier":
        pts = layer.get("points", [])
        if len(pts) >= 4:
            ctx.move_to(float(pts[0][0]), float(pts[0][1]))
            ctx.curve_to(
                float(pts[1][0]), float(pts[1][1]),
                float(pts[2][0]), float(pts[2][1]),
                float(pts[3][0]), float(pts[3][1]),
            )

    if fill_col and str(fill_col).lower() != "none":
        ctx.set_source_rgb(*_parse_color(fill_col, (0.5, 0.5, 0.5)))
        if stroke_col and str(stroke_col).lower() != "none":
            ctx.fill_preserve()
        else:
            ctx.fill()
    if stroke_col and str(stroke_col).lower() != "none":
        ctx.set_source_rgb(*_parse_color(stroke_col, default_stroke))
        ctx.set_line_width(sw)
        ctx.stroke()
    elif not fill_col:
        ctx.set_source_rgb(*default_stroke)
        ctx.set_line_width(sw)
        ctx.stroke()


def _draw_bezier_limb(
    ctx: cairo.Context,
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    width: float,
    color_rgb: tuple[float, float, float],
    smooth: bool = True,
) -> None:
    """Vẽ chi tay/chân mềm mại bằng đường cong Bezier bám chính xác 3 khớp p0 -> p1 -> p2."""
    ctx.set_source_rgb(*color_rgb)
    ctx.set_line_width(width)
    ctx.move_to(*p0)
    if smooth:
        m01 = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5)
        m12 = ((p1[0] + p2[0]) * 0.5, (p1[1] + p2[1]) * 0.5)
        ctx.line_to(*m01)
        ctx.curve_to(p1[0], p1[1], p1[0], p1[1], *m12)
        ctx.line_to(*p2)
    else:
        ctx.line_to(*p1)
        ctx.line_to(*p2)
    ctx.stroke()


def draw_dynamic_character(
    *,
    char_id: str,
    design: dict[str, Any],
    pose: str = "static",
    expression: str = "neutral",
    t: float = 0.0,
    scale: float = 1.0,
    facing: str = "front",
    distance_px: float = 0.0,
    scene_u: float = 0.0,
    prev_pose: str | None = None,
    pose_blend: float = 1.0,
    speaking: bool = False,
    hold: dict[str, str] | None = None,
    mouth_open_override: float | None = None,
    is_sitting: bool = False,
    idle_config: dict[str, Any] | None = None,
    joint_overrides: dict[str, float] | None = None,
    shirt_color_override: str | None = None,
    debug_skeleton: bool = False,
    walk_speed: float | str | None = None,
    ik_targets: dict[str, tuple[float, float]] | None = None,
    l_hand_gesture: str | None = None,
    r_hand_gesture: str | None = None,
) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
    """Vẽ nhân vật được định nghĩa hoàn toàn bằng JSON/SVG/procedural vector trên Universal Rig."""
    del char_id, speaking
    expressions = _load_mc_json("expressions.json")

    body_cfg = design.get("body", {})
    head_cfg = design.get("head", {})
    limb_cfg = design.get("limbs", {})
    accessories = design.get("accessories", [])
    height_scale = float(design.get("height_scale", 1.0))

    icfg = idle_config or {}
    is_static = (pose == "static") or (icfg.get("idle_enabled") is False)
    blink_enabled = bool(icfg.get("blink_enabled", True)) and not is_static
    blink_interval = float(icfg.get("blink_interval", 3.9))

    eff_scale = scale * height_scale
    base_h = config.CHARACTER_BASE_HEIGHT * eff_scale
    s = base_h / 380.0
    w = max(260, int(round(base_h * 1.45)))
    h = max(300, int(round(base_h * 1.50)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    cx = w * 0.5
    ground_y = h * 0.88
    is_locomotion = pose in ("walking", "running")

    # Trích xuất 5 anchor từ body.anchors (mặc định tính theo body_shape)
    torso_len_u = float(body_cfg.get("torso_length", 96.0))
    c_style = normalize_clothing_style(body_cfg.get("clothing_style", "tshirt"))
    b_shape = str(body_cfg.get("body_shape", "standard"))
    b_spec = get_body_shape(b_shape, c_style)

    anchors_cfg = body_cfg.get("anchors", {})
    neck_a = anchors_cfg.get("neck", [0.0, 0.0])
    l_sh_a = anchors_cfg.get("l_shoulder", [-b_spec.shoulder_dx, torso_len_u * 0.18])
    r_sh_a = anchors_cfg.get("r_shoulder", [b_spec.shoulder_dx, torso_len_u * 0.18])
    l_hip_a = anchors_cfg.get("l_hip", [-b_spec.hip_dx, torso_len_u])
    r_hip_a = anchors_cfg.get("r_hip", [b_spec.hip_dx, torso_len_u])

    sh_dx_u = max(abs(float(l_sh_a[0]) - float(neck_a[0])), abs(float(r_sh_a[0]) - float(neck_a[0])))
    sh_y_avg = (float(l_sh_a[1]) + float(r_sh_a[1])) * 0.5 - float(neck_a[1])
    hip_y_avg = (float(l_hip_a[1]) + float(r_hip_a[1])) * 0.5 - float(neck_a[1])
    torso_len_u = max(48.0, hip_y_avg)
    sh_up_u = max(20.0, torso_len_u - sh_y_avg)
    hip_dx_u = 12.0 if is_locomotion else max(abs(float(l_hip_a[0])), abs(float(r_hip_a[0])))

    dims = SkeletonDimensions(
        torso_len=torso_len_u * s,
        shoulder_dx=sh_dx_u * s,
        shoulder_up=sh_up_u * s,
        hip_dx=hip_dx_u * s,
        upper_arm_len=float(limb_cfg.get("upper_arm_len", 46.0)) * s,
        forearm_len=float(limb_cfg.get("forearm_len", 44.0)) * s,
        thigh_len=float(limb_cfg.get("thigh_len", 56.0)) * s,
        shin_len=float(limb_cfg.get("shin_len", 56.0)) * s,
        shoe_sole_offset=8.0 * s,
        head_offset=float(head_cfg.get("offset", 58.0)) * s,
    )

    speed_mult = resolve_speed_multiplier(walk_speed, default=1.45)
    skel = solve_skeleton(
        pose=pose,
        t=t,
        scale=eff_scale,
        cx=cx,
        ground_y=ground_y,
        dims=dims,
        distance_px=distance_px,
        scene_u=scene_u,
        prev_pose=prev_pose,
        pose_blend=pose_blend,
        is_static=is_static,
        is_sitting_override=is_sitting,
        joint_overrides=joint_overrides,
        walk_speed=speed_mult,
        ik_targets=ik_targets,
    )

    if is_locomotion and not joint_overrides and not ik_targets:
        adj = dict(skel.angles)
        if distance_px > 1.0:
            stride_px = max(38.0, 88.0 * eff_scale) if pose == "walking" else max(54.0, 122.0 * eff_scale)
            phase = (distance_px / stride_px) * math.pi
        else:
            hz = (1.95 if pose == "walking" else 2.75) * (speed_mult / 1.45)
            phase = 2.0 * math.pi * hz * t
        adj["torso"] = float(adj["torso"]) + 2.5 * math.sin(phase)
        skel = solve_skeleton(
            pose=pose,
            t=t,
            scale=eff_scale,
            cx=cx,
            ground_y=ground_y,
            dims=dims,
            distance_px=distance_px,
            scene_u=scene_u,
            prev_pose=prev_pose,
            pose_blend=pose_blend,
            is_static=is_static,
            is_sitting_override=is_sitting,
            joint_overrides=adj,
            walk_speed=speed_mult,
            ik_targets=ik_targets,
        )

    render_facing = "right" if facing == "left" else facing
    outline_rgb = _parse_color(body_cfg.get("stroke", "#111111"), (0.07, 0.07, 0.07))
    limb_rgb = _parse_color(limb_cfg.get("color", "#111111"), outline_rgb)
    shoe_rgb = _parse_color(limb_cfg.get("shoe_color", "#292929"), (0.16, 0.16, 0.16))
    smooth_limbs = str(limb_cfg.get("style", "bezier")).lower() == "bezier"
    arm_w = float(limb_cfg.get("arm_width", 8.5)) * s
    leg_w = float(limb_cfg.get("leg_width", 9.0)) * s
    hand_style = str(limb_cfg.get("hand_style", "cartoon"))
    shoe_style = str(limb_cfg.get("shoe_style", "oval"))

    # 1. Bóng đổ dưới chân
    sh_scale = max(0.35, 1.0 - 0.55 * skel.jump_norm)
    ctx.save()
    ctx.translate(cx, ground_y + 4 * s)
    ctx.scale(84 * s * sh_scale, 10 * s * sh_scale)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgba(0.6, 0.6, 0.6, 0.25 * sh_scale)
    ctx.fill()

    # 2. Chân Bezier mềm mại + Giày
    def _draw_leg(hip_pt: tuple[float, float], knee_pt: tuple[float, float], foot_pt: tuple[float, float], side_dir: float) -> tuple[float, float]:
        _draw_bezier_limb(ctx, hip_pt, knee_pt, foot_pt, leg_w, limb_rgb, smooth=smooth_limbs)
        ctx.save()
        ctx.translate(foot_pt[0] + side_dir * 4 * s, foot_pt[1] + 4 * s)
        if shoe_style == "boot":
            ctx.scale(side_dir * s, s)
            ctx.move_to(-12, -12)
            ctx.line_to(10, -12)
            ctx.line_to(18, 8)
            ctx.line_to(-14, 8)
            ctx.close_path()
        else:
            ctx.scale(15 * s, 7.5 * s)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*shoe_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(3.2 * s)
        ctx.stroke()
        return (foot_pt[0], foot_pt[1] + dims.shoe_sole_offset)

    l_shoe_dir = -1.0 if render_facing == "front" else 1.0
    l_foot_pt = _draw_leg(skel.l_hip, skel.l_knee, skel.l_foot, l_shoe_dir)
    r_foot_pt = _draw_leg(skel.r_hip, skel.r_knee, skel.r_foot, 1.0)

    # 3. Tay trái (vẽ sau thân khi đi/chạy)
    _draw_bezier_limb(ctx, skel.l_shoulder, skel.l_elbow, skel.l_hand, arm_w, limb_rgb, smooth=smooth_limbs)

    skin_rgb = _parse_color(head_cfg.get("skin_color", "#FFFFFF"), (1.0, 1.0, 1.0))
    cheeks_enabled = bool(head_cfg.get("cheeks", True))
    cheek_rgb = _parse_color(head_cfg.get("cheek_color", "#F5B1BC"), (0.96, 0.69, 0.74))
    hand_svg = limb_cfg.get("hand_svg")

    def _draw_hand_pt(pt: tuple[float, float], kind: str, side_sign: float) -> None:
        if hand_svg:
            ctx.save()
            ctx.translate(pt[0], pt[1])
            ctx.scale(side_sign * s, s)
            _paint_svg_on_cairo(ctx, str(hand_svg), -16.0, -24.0, 32.0, 40.0)
            ctx.restore()
        elif hand_style == "round":
            ctx.save()
            ctx.translate(pt[0], pt[1])
            ctx.scale(12 * s, 13 * s)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*skin_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(3.4 * s)
            ctx.stroke()
        else:
            _draw_cartoon_hand(ctx, pt[0], pt[1], s * 0.85, kind, side_sign, outline_rgb, skin_rgb)

    default_r = "pointing" if pose in ("pointing", "thinking", "observing") else ("waving" if pose in ("hand_waving", "waving") else ("open_palm" if pose in ("shrug", "shrugging", "celebrating") else ("holding" if (hold and hold.get("hand", "r") == "r") or pose in ("holding_phone", "holding_book", "phone_call") else "relaxed")))
    default_l = "open_palm" if pose in ("shrug", "shrugging", "celebrating") else ("holding" if (hold and hold.get("hand") == "l") else "relaxed")
    r_hand_kind = r_hand_gesture or str(limb_cfg.get("r_hand_gesture", "") or "") or default_r
    l_hand_kind = l_hand_gesture or str(limb_cfg.get("l_hand_gesture", "") or "") or default_l
    if is_locomotion:
        _draw_hand_pt(skel.l_hand, l_hand_kind, -1.0)
    else:
        _draw_bezier_limb(ctx, skel.r_shoulder, skel.r_elbow, skel.r_hand, arm_w, limb_rgb, smooth=smooth_limbs)

    # 4. Thân + Trang phục (SVG / Path / Procedural Layers hoặc Preset)
    torso_rad = math.radians(skel.angles["torso"])
    primary_rgb = _parse_color(shirt_color_override or body_cfg.get("fill", "#3b82f6"), (0.23, 0.51, 0.96))
    clothing_layers = body_cfg.get("clothing_layers", [])

    if body_cfg.get("torso_svg"):
        ctx.save()
        ctx.translate(skel.neck[0], skel.neck[1])
        ctx.rotate(torso_rad)
        ctx.scale(s, s)
        _paint_svg_on_cairo(
            ctx,
            str(body_cfg["torso_svg"]),
            float(body_cfg.get("svg_x", -50.0)),
            float(body_cfg.get("svg_y", 0.0)),
            float(body_cfg.get("svg_width", 100.0)),
            float(body_cfg.get("svg_height", torso_len_u + 8.0)),
        )
        for layer in clothing_layers:
            _draw_vector_layer(ctx, layer, outline_rgb)
        ctx.restore()
    elif body_cfg.get("torso_path"):
        ctx.save()
        ctx.translate(skel.neck[0], skel.neck[1])
        ctx.rotate(torso_rad)
        ctx.scale(s, s)
        _trace_svg_d(ctx, str(body_cfg["torso_path"]))
        ctx.set_source_rgb(*primary_rgb)
        ctx.fill()

        ctx.save()
        _trace_svg_d(ctx, str(body_cfg["torso_path"]))
        ctx.clip()
        if body_cfg.get("cel_shade", True):
            ctx.rectangle(10.0, -5.0, 60.0, torso_len_u + 20.0)
            ctx.set_source_rgba(0.0, 0.0, 0.0, 0.14)
            ctx.fill()
        for layer in clothing_layers:
            if layer.get("clip_to_torso", True):
                _draw_vector_layer(ctx, layer, outline_rgb)
        ctx.restore()

        for layer in clothing_layers:
            if not layer.get("clip_to_torso", True):
                _draw_vector_layer(ctx, layer, outline_rgb)

        _trace_svg_d(ctx, str(body_cfg["torso_path"]))
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(float(body_cfg.get("stroke_width", 4.0)))
        ctx.stroke()
        ctx.restore()
    else:
        draw_torso_with_clothing(
            ctx,
            neck_xy=skel.neck,
            torso_rad=torso_rad,
            s=s,
            torso_len_units=torso_len_u,
            body_shape=b_shape,
            clothing_style=c_style,
            primary_rgb=primary_rgb,
            outline_rgb=outline_rgb,
            outline_w=float(body_cfg.get("stroke_width", 4.0)),
            tie_rgb=_parse_color(body_cfg.get("accent_color", "#c82d32"), (0.78, 0.18, 0.20)),
        )
        if clothing_layers:
            ctx.save()
            ctx.translate(skel.neck[0], skel.neck[1])
            ctx.rotate(torso_rad)
            ctx.scale(s, s)
            for layer in clothing_layers:
                _draw_vector_layer(ctx, layer, outline_rgb)
            ctx.restore()

    # 5. Tay phải (khi đi/chạy) & Bàn tay
    if is_locomotion:
        _draw_bezier_limb(ctx, skel.r_shoulder, skel.r_elbow, skel.r_hand, arm_w, limb_rgb, smooth=smooth_limbs)
    else:
        _draw_hand_pt(skel.l_hand, l_hand_kind, -1.0)
    _draw_hand_pt(skel.r_hand, r_hand_kind, 1.0)

    # 6. Đầu, Tóc, Biểu cảm & Phụ kiện gắn đầu
    head_cx, head_cy = skel.head_center
    head_rot_rad = math.radians(skel.angles["torso"] + skel.angles["head"])
    rx = float(head_cfg.get("rx", 65.0)) * s
    ry = float(head_cfg.get("ry", 62.0)) * s
    skin_rgb = _parse_color(head_cfg.get("skin_color", "#ffffff"), (1.0, 1.0, 1.0))

    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.rotate(head_rot_rad)
    ctx.translate(-head_cx, -head_cy)

    if head_cfg.get("head_svg"):
        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.scale(s, s)
        _paint_svg_on_cairo(ctx, str(head_cfg["head_svg"]), -rx / s, -ry / s, (2.0 * rx) / s, (2.0 * ry) / s)
        ctx.restore()
    else:
        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.scale(rx, ry)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()

        if head_cfg.get("shadow", True):
            ctx.save()
            ctx.clip()
            ctx.save()
            ctx.translate(head_cx, head_cy)
            ctx.scale(rx, ry)
            ctx.arc(-0.22, -0.14, 1.05, 0, 6.2832)
            ctx.rectangle(-1.4, -1.4, 2.8, 2.8)
            ctx.restore()
            ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            ctx.set_source_rgba(0.86, 0.88, 0.92, 0.45)
            ctx.fill()
            ctx.restore()

        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.scale(rx, ry)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.5 * s)
        ctx.stroke()

    if head_cfg.get("hair_svg"):
        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.scale(s, s)
        _paint_svg_on_cairo(
            ctx,
            str(head_cfg["hair_svg"]),
            float(head_cfg.get("hair_x", -80.0)),
            float(head_cfg.get("hair_y", -95.0)),
            float(head_cfg.get("hair_w", 160.0)),
            float(head_cfg.get("hair_h", 110.0)),
        )
        ctx.restore()
    else:
        hair_style = str(head_cfg.get("hair_style", "spiky_crop"))
        hair_rgb = _parse_color(head_cfg.get("hair_color", "#4b3621"), (0.29, 0.21, 0.13))
        _draw_npc_hair(ctx, head_cx, head_cy, rx, ry, s, hair_style, hair_rgb, outline_rgb, render_facing)

    # Biểu cảm khuôn mặt
    if render_facing != "back":
        eyes_cfg = head_cfg.get("eyes", {})
        iris_rgb = _parse_color(eyes_cfg.get("iris_color", "#111111"), (0.067, 0.067, 0.067))
        has_glasses = bool(eyes_cfg.get("glasses", False))
        ep = expressions.get(expression, expressions.get("neutral", {}))
        view_shift = 12.0 * s if render_facing == "right" else (7.0 * s if render_facing == "three_quarter" else 0.0)

        is_blinking = False
        if blink_enabled:
            b_cycle = t % max(0.5, blink_interval)
            is_blinking = b_cycle >= max(0.0, blink_interval - 0.14)

        eye_rx = 16.0 * s
        eye_ry = 17.5 * s
        lid_drop = 0.42 if expression in ("confident", "skeptical") else (0.55 if expression in ("tired", "bored") else (0.30 if expression == "angry" else 0.0))
        pupil_dx = float(ep.get("eye_dx", 0.0)) * s + (view_shift * 0.25)
        pupil_dy = float(ep.get("eye_dy", 0.0)) * s

        for side in (-1.0, 1.0):
            ex = head_cx + view_shift + side * 26.0 * s
            ey = head_cy + 2.0 * s
            if is_blinking:
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(4.0 * s)
                ctx.move_to(ex - eye_rx * 0.7, ey)
                ctx.line_to(ex + eye_rx * 0.7, ey)
                ctx.stroke()
                continue
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(eye_rx, eye_ry)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill_preserve()
            ctx.save()
            ctx.clip()
            px, py = ex + pupil_dx, ey + pupil_dy
            ctx.arc(px, py, 7.2 * s, 0, 6.2832)
            ctx.set_source_rgb(*iris_rgb)
            ctx.fill()
            ctx.arc(px, py, 4.0 * s, 0, 6.2832)
            ctx.set_source_rgb(*outline_rgb)
            ctx.fill()
            ctx.arc(px - 2.2 * s, py - 2.2 * s, 1.8 * s, 0, 6.2832)
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill()
            if lid_drop > 0.05:
                lid_y = ey - eye_ry + (eye_ry * 2.0 * lid_drop)
                ctx.rectangle(ex - eye_rx - 4, ey - eye_ry - 4, eye_rx * 2 + 8, lid_y - (ey - eye_ry) + 4)
                ctx.set_source_rgb(*skin_rgb)
                ctx.fill()
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(3.6 * s)
                ctx.move_to(ex - eye_rx, lid_y)
                ctx.line_to(ex + eye_rx, lid_y)
                ctx.stroke()
            ctx.restore()
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(eye_rx, eye_ry)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(3.6 * s)
            ctx.stroke()
            if has_glasses:
                ctx.save()
                ctx.translate(ex, ey)
                ctx.scale(eye_rx * 1.15, eye_ry * 1.15)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(2.8 * s)
                ctx.stroke()

        # Má hồng định vị theo kích thước (rx, ry) và hướng nhìn của từng nhân vật
        if cheeks_enabled:
            for side in (-1.0, 1.0):
                chx = head_cx + view_shift + side * (rx * 0.48)
                chy = head_cy + (ry * 0.24)
                ctx.save()
                ctx.translate(chx, chy)
                ctx.scale(rx * 0.17, ry * 0.095)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgba(cheek_rgb[0], cheek_rgb[1], cheek_rgb[2], 0.85)
                ctx.fill()

        # Miệng cơ bản
        mx, my = head_cx + view_shift, head_cy + 34.0 * s
        mouth_kind = ep.get("mouth", "smile_gentle")
        if mouth_open_override is not None and mouth_open_override > 0.08 and not is_static:
            mouth_kind = "talk"
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0 * s)
        if mouth_kind in ("smile_gentle", "smile_wide"):
            w_m = 15.0 * s if mouth_kind == "smile_wide" else 12.0 * s
            ctx.move_to(mx - w_m, my)
            ctx.curve_to(mx - w_m * 0.3, my + 12.0 * s, mx + w_m * 0.3, my + 12.0 * s, mx + w_m, my)
            ctx.stroke()
        elif mouth_kind in ("open_o", "open_wide_o", "laugh_open", "talk"):
            ctx.save()
            ctx.translate(mx, my + 4.0 * s)
            ctx.scale(12.0 * s, 10.0 * s)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(0.24, 0.05, 0.05)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.stroke()
        else:
            ctx.move_to(mx - 10.0 * s, my + 2.0 * s)
            ctx.line_to(mx + 10.0 * s, my + 2.0 * s)
            ctx.stroke()

    # Phụ kiện gắn đầu (mũ, vương miện, tai nghe...)
    for acc in accessories:
        if str(acc.get("attach", "head")) == "head":
            ctx.save()
            ctx.translate(head_cx, head_cy)
            ctx.scale(s, s)
            _draw_vector_layer(ctx, acc, outline_rgb)
            ctx.restore()

    ctx.restore()  # hết head_rot_rad

    if debug_skeleton:
        draw_skeleton_debug_overlay(ctx, skel, s)

    img = style_lib.surface_to_pil(surf)

    if hold and hold.get("prop"):
        target_hand = skel.l_hand if hold.get("hand", "r") == "l" else skel.r_hand
        prop_layer = v4_char._draw_held_prop(w, h, target_hand, str(hold["prop"]), eff_scale, style_lib.load_style())
        img.alpha_composite(prop_layer)

    anchors = {
        "l_hand": skel.l_hand,
        "r_hand": skel.r_hand,
        "head": (head_cx, head_cy),
        "hip": skel.hip_origin,
        "torso": (skel.neck[0], (skel.neck[1] + skel.hip_origin[1]) * 0.5),
        "l_foot": l_foot_pt,
        "r_foot": r_foot_pt,
        "foot": (cx, ground_y),
    }

    if facing == "left":
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        anchors = {k: (w - v[0], v[1]) for k, v in anchors.items()}

    return img, anchors

