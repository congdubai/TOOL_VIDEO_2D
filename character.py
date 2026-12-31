"""Nhân vật V3 vẽ hoàn toàn bằng code (pycairo) theo characters.json và style.json."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import cairo
from PIL import Image, ImageDraw, ImageFont

import config
import style as style_lib

_POSES_CACHE: dict[str, dict[str, float]] | None = None
_CHAR_CFG_CACHE: dict[str, dict[str, Any]] | None = None

_DEFAULT_ANGLES: dict[str, float] = {
    "torso": 0.0,
    "head": 0.0,
    "l_arm": 0.0,
    "l_elbow": 0.0,
    "r_arm": 0.0,
    "r_elbow": 0.0,
    "l_leg": 0.0,
    "l_knee": 0.0,
    "r_leg": 0.0,
    "r_knee": 0.0,
}

# Tham số biểu cảm: (eye_open, lid_top, brow_tilt_deg, brow_y_off, mouth_type, mouth_open, gaze_x)
_EXPRESSION_PARAMS: dict[str, dict[str, Any]] = {
    "neutral": {"eye_open": 0.85, "lid_top": 0.35, "brow_tilt": 0.0, "brow_y": 0.0, "mouth": "flat", "mouth_open": 0.0, "gaze_x": 0.15},
    "happy": {"eye_open": 0.90, "lid_top": 0.15, "brow_tilt": -6.0, "brow_y": -3.0, "mouth": "smile", "mouth_open": 0.0, "gaze_x": 0.15},
    "sad": {"eye_open": 0.72, "lid_top": 0.42, "brow_tilt": 14.0, "brow_y": 2.0, "mouth": "frown", "mouth_open": 0.0, "gaze_x": 0.0},
    "angry": {"eye_open": 0.78, "lid_top": 0.48, "brow_tilt": -18.0, "brow_y": 4.0, "mouth": "frown", "mouth_open": 0.15, "gaze_x": 0.2},
    "surprised": {"eye_open": 1.15, "lid_top": 0.0, "brow_tilt": -8.0, "brow_y": -7.0, "mouth": "open_o", "mouth_open": 0.85, "gaze_x": 0.0},
    "smug": {"eye_open": 0.70, "lid_top": 0.50, "brow_tilt": -10.0, "brow_y": 1.0, "mouth": "smirk", "mouth_open": 0.0, "gaze_x": 0.25},
    "tired": {"eye_open": 0.55, "lid_top": 0.62, "brow_tilt": 8.0, "brow_y": 3.0, "mouth": "flat", "mouth_open": 0.10, "gaze_x": -0.1},
    "worried": {"eye_open": 0.92, "lid_top": 0.20, "brow_tilt": 16.0, "brow_y": -2.0, "mouth": "wavy", "mouth_open": 0.15, "gaze_x": 0.1},
    "talking": {"eye_open": 0.85, "lid_top": 0.30, "brow_tilt": -4.0, "brow_y": -1.0, "mouth": "talk", "mouth_open": 0.55, "gaze_x": 0.15},
    "laughing": {"eye_open": 0.45, "lid_top": 0.10, "brow_tilt": -10.0, "brow_y": -4.0, "mouth": "laugh", "mouth_open": 0.85, "gaze_x": 0.0},
}


def load_poses() -> dict[str, dict[str, float]]:
    """Đọc bảng góc khớp từ poses.json (có cache)."""
    global _POSES_CACHE
    if _POSES_CACHE is None:
        raw = json.loads(config.POSES_FILE.read_text(encoding="utf-8"))
        _POSES_CACHE = {
            name: {k: float(v) for k, v in angles.items()}
            for name, angles in raw.items()
        }
    return _POSES_CACHE


def load_character_configs(force_reload: bool = False) -> dict[str, dict[str, Any]]:
    """Đọc toàn bộ cấu hình nhân vật từ characters.json."""
    global _CHAR_CFG_CACHE
    if _CHAR_CFG_CACHE is None or force_reload:
        raw = json.loads(config.CHARACTERS_FILE.read_text(encoding="utf-8"))
        _CHAR_CFG_CACHE = {str(item.get("id", k)): item for k, item in raw.items()}
    return _CHAR_CFG_CACHE


def _ease_in_out(t: float) -> float:
    clamped = max(0.0, min(1.0, t))
    return 0.5 * (1.0 - math.cos(math.pi * clamped))


def interpolate_pose(
    pose_a: dict[str, float],
    pose_b: dict[str, float],
    t: float,
) -> dict[str, float]:
    """Nội suy mượt từng góc khớp giữa 2 pose bằng cosine easing."""
    alpha = _ease_in_out(t)
    keys = set(_DEFAULT_ANGLES) | set(pose_a) | set(pose_b)
    return {
        k: pose_a.get(k, _DEFAULT_ANGLES.get(k, 0.0))
        + (pose_b.get(k, _DEFAULT_ANGLES.get(k, 0.0)) - pose_a.get(k, _DEFAULT_ANGLES.get(k, 0.0)))
        * alpha
        for k in keys
    }


def _compute_single_pose(
    pose: str,
    t: float,
    scale: float,
    distance_px: float,
    scene_u: float,
) -> tuple[dict[str, float], float, float]:
    """Tính (angles, vertical_offset_px, jump_norm) cho một pose đơn."""
    poses = load_poses()

    if pose == "walking":
        if distance_px > 1.0:
            stride_px = max(40.0, 95.0 * scale)
            phase = (distance_px / stride_px) * math.pi
        else:
            phase = 2.0 * math.pi * 1.35 * t
        blend = 0.5 * (1.0 + math.sin(phase))
        angles = interpolate_pose(poses["walk_a"], poses["walk_b"], blend)
        bob_y = -abs(math.cos(phase)) * (6.0 * scale)
        return angles, bob_y, 0.0

    if pose == "running":
        if distance_px > 1.0:
            stride_px = max(55.0, 125.0 * scale)
            phase = (distance_px / stride_px) * math.pi
        else:
            phase = 2.0 * math.pi * 2.35 * t
        blend = 0.5 * (1.0 + math.sin(phase))
        angles = interpolate_pose(poses["run_a"], poses["run_b"], blend)
        bob_y = -abs(math.cos(phase)) * (15.0 * scale)
        return angles, bob_y, 0.0

    if pose == "jumping":
        u = scene_u if 0.0 < scene_u < 1.0 else 0.5
        parabola = max(0.0, 4.0 * u * (1.0 - u))
        jump_y = -parabola * config.CHARACTER_JUMP_HEIGHT * scale
        angles = interpolate_pose(poses["jump_land"], poses["jump_air"], parabola)
        return angles, jump_y, parabola

    base = dict(poses.get(pose, poses["idle"]))
    for k, v in _DEFAULT_ANGLES.items():
        base.setdefault(k, v)

    if pose == "waving":
        wave = math.sin(2.0 * math.pi * 2.2 * t)
        base["r_arm"] += wave * 8.0
        base["r_elbow"] += wave * 20.0
    elif pose in ("talking", "standing_talk", "sitting_talk"):
        base["r_elbow"] += math.sin(2.0 * math.pi * 1.9 * t) * 12.0
        base["l_elbow"] += math.cos(2.0 * math.pi * 1.4 * t) * 8.0
    # Các tư thế tĩnh (idle, sitting, thinking, crossed_arms, phone_call...) giữ nguyên ổn định, không rung lắc

    return base, 0.0, 0.0


def _compute_pose_and_motion(
    pose: str,
    t: float,
    scale: float,
    distance_px: float,
    scene_u: float,
    prev_pose: str | None = None,
    pose_blend: float = 1.0,
    speaking: bool = False,
) -> tuple[dict[str, float], float, float]:
    """Trả về (angles, vertical_offset_px, jump_norm in [0, 1]), có nội suy mượt khi đổi pose."""
    angles, vert_off, jump_norm = _compute_single_pose(pose, t, scale, distance_px, scene_u)

    if prev_pose and prev_pose != pose and 0.0 <= pose_blend < 1.0:
        prev_ang, prev_v, prev_j = _compute_single_pose(prev_pose, t, scale, distance_px, scene_u)
        alpha = _ease_in_out(pose_blend)
        angles = interpolate_pose(prev_ang, angles, pose_blend)
        vert_off = prev_v + (vert_off - prev_v) * alpha
        jump_norm = prev_j + (jump_norm - prev_j) * alpha

    # Không nảy dọc vert_off khi speaking để tránh rung lắc thân người
    del speaking

    return angles, vert_off, jump_norm


def _bone_down(origin: tuple[float, float], length: float, angle_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_deg)
    return (origin[0] + length * math.sin(rad), origin[1] + length * math.cos(rad))


def _draw_head_pycairo(
    char_cfg: dict[str, Any],
    expression: str,
    t: float,
    target_h: float,
    st: style_lib.StyleContext,
    mouth_open_override: float | None = None,
    is_static: bool = False,
    blink_enabled: bool = True,
    blink_interval: float = 3.6,
) -> tuple[Image.Image, tuple[float, float]]:
    """Vẽ đầu + tóc/mũ + biểu cảm bằng pycairo đúng phong cách ảnh mẫu."""
    tier = char_cfg.get("tier", "main")
    head_cfg = char_cfg.get("head", {})
    face_cfg = char_cfg.get("face_style", {})
    hair_cfg = char_cfg.get("hair", {})
    hat_cfg = char_cfg.get("hat", {})

    skin_raw = head_cfg.get("skin_color", [255, 255, 255])
    skin_rgb: style_lib.RgbColor = (int(skin_raw[0]), int(skin_raw[1]), int(skin_raw[2]))

    w = max(80, int(round(target_h * 1.35)))
    h = max(80, int(round(target_h * 1.35)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    cx, cy = w * 0.50, h * 0.54
    rx = target_h * 0.44
    ry = target_h * 0.44
    line_w = max(2.5, st.outline_main * (target_h / 120.0))

    # 1. Hình tròn đầu trắng/kem + bóng phẳng 1 bước cho tier main
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    style_lib.set_source_rgb(ctx, skin_rgb)
    ctx.fill_preserve()

    if tier == "main":
        ctx.save()
        ctx.clip()
        sh_rgb = style_lib.shade_color(skin_rgb, -0.06)
        style_lib.set_source_rgb(ctx, sh_rgb)
        ctx.arc(cx - rx * 0.25, cy - ry * 0.15, rx * 1.08, 0, 6.2832)
        ctx.rectangle(cx - rx * 1.4, cy - ry * 1.4, rx * 2.8, ry * 2.8)
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        ctx.fill()
        ctx.restore()
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(rx, ry)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()

    style_lib.set_outline_source(ctx, st)
    ctx.set_line_width(line_w)
    ctx.stroke()

    # 2. Tóc (nếu có)
    hair_style = hair_cfg.get("style", "none")
    hair_raw = hair_cfg.get("color", [76, 80, 88])
    hair_rgb: style_lib.RgbColor = (int(hair_raw[0]), int(hair_raw[1]), int(hair_raw[2]))
    if hair_style == "slick_back":
        ctx.save()
        ctx.move_to(cx - rx * 0.96, cy - ry * 0.10)
        ctx.curve_to(cx - rx * 1.02, cy - ry * 0.96, cx - rx * 0.35, cy - ry * 1.24, cx + rx * 0.12, cy - ry * 1.18)
        ctx.curve_to(cx + rx * 0.72, cy - ry * 1.16, cx + rx * 1.02, cy - ry * 0.72, cx + rx * 0.96, cy - ry * 0.12)
        ctx.curve_to(cx + rx * 0.82, cy - ry * 0.62, cx + rx * 0.22, cy - ry * 0.72, cx - rx * 0.12, cy - ry * 0.66)
        ctx.curve_to(cx - rx * 0.56, cy - ry * 0.60, cx - rx * 0.85, cy - ry * 0.45, cx - rx * 0.96, cy - ry * 0.10)
        ctx.close_path()
        style_lib.set_source_rgb(ctx, hair_rgb)
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * 0.9)
        ctx.stroke()
        if tier == "main":
            ctx.set_line_width(line_w * 0.45)
            ctx.move_to(cx - rx * 0.55, cy - ry * 0.92)
            ctx.curve_to(cx - rx * 0.10, cy - ry * 1.02, cx + rx * 0.35, cy - ry * 0.96, cx + rx * 0.66, cy - ry * 0.76)
            ctx.stroke()
        ctx.restore()
    elif hair_style == "short_messy":
        ctx.save()
        ctx.move_to(cx - rx * 0.88, cy - ry * 0.28)
        ctx.line_to(cx - rx * 0.72, cy - ry * 1.05)
        ctx.line_to(cx - rx * 0.25, cy - ry * 0.88)
        ctx.line_to(cx + rx * 0.05, cy - ry * 1.12)
        ctx.line_to(cx + rx * 0.48, cy - ry * 0.90)
        ctx.line_to(cx + rx * 0.85, cy - ry * 0.98)
        ctx.line_to(cx + rx * 0.90, cy - ry * 0.25)
        ctx.curve_to(cx + rx * 0.45, cy - ry * 0.65, cx - rx * 0.45, cy - ry * 0.65, cx - rx * 0.88, cy - ry * 0.28)
        ctx.close_path()
        style_lib.set_source_rgb(ctx, hair_rgb)
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * 0.85)
        ctx.stroke()
        ctx.restore()

    # 3. Mắt & Lông mày (chớp mắt tự động mỗi ~3.6s)
    expr_p = _EXPRESSION_PARAMS.get(expression, _EXPRESSION_PARAMS["neutral"])
    if is_static or not blink_enabled:
        is_blinking = False
    else:
        interval = max(0.5, float(blink_interval))
        blink_cycle = t % interval
        is_blinking = (blink_cycle >= max(0.0, interval - 0.14))
    eye_open = 0.06 if is_blinking else float(expr_p["eye_open"])
    lid_top = float(expr_p["lid_top"])
    brow_tilt = float(expr_p["brow_tilt"])
    brow_y_off = float(expr_p["brow_y"]) * (target_h / 120.0)
    gaze_x = float(expr_p["gaze_x"])

    eye_style = face_cfg.get("eye_style", "heavy_lid")
    eye_y = cy - ry * 0.08
    eye_dx = rx * 0.34
    eye_cx_offset = rx * 0.08  # hơi lệch phải theo hướng nhìn mặc định

    for side in (-1, 1):
        ex = cx + eye_cx_offset + side * eye_dx
        erx = rx * 0.19
        ery = ry * 0.16 * max(0.15, eye_open)

        if eye_style == "dot" or tier == "extra":
            style_lib.set_outline_source(ctx, st)
            if is_blinking:
                ctx.set_line_width(line_w * 0.7)
                ctx.move_to(ex - erx * 0.6, eye_y)
                ctx.line_to(ex + erx * 0.6, eye_y)
                ctx.stroke()
            else:
                ctx.arc(ex, eye_y, max(2.2, rx * 0.08), 0, 6.2832)
                ctx.fill()
        else:
            # Mắt to kiểu cartoon + mí mắt (heavy_lid / oval)
            ctx.save()
            ctx.translate(ex, eye_y)
            ctx.scale(erx, ery)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            style_lib.set_source_rgb(ctx, (255, 255, 255))
            ctx.fill_preserve()

            if not is_blinking:
                ctx.save()
                ctx.clip()
                # Con ngươi
                px = ex + erx * gaze_x
                py = eye_y + ery * 0.05
                style_lib.set_outline_source(ctx, st)
                ctx.arc(px, py, erx * 0.34, 0, 6.2832)
                ctx.fill()

                # Mí mắt trên phẳng (tạo nét meme/deadpan đúng ảnh mẫu)
                if lid_top > 0.05:
                    lid_y = eye_y - ery + (2.0 * ery) * min(0.75, lid_top)
                    style_lib.set_source_rgb(ctx, skin_rgb)
                    ctx.rectangle(ex - erx * 1.2, eye_y - ery * 1.2, erx * 2.4, (lid_y - (eye_y - ery * 1.2)))
                    ctx.fill()
                    style_lib.set_outline_source(ctx, st)
                    ctx.set_line_width(line_w * 0.70)
                    ctx.move_to(ex - erx * 1.1, lid_y)
                    ctx.line_to(ex + erx * 1.1, lid_y)
                    ctx.stroke()
                ctx.restore()

            ctx.save()
            ctx.translate(ex, eye_y)
            ctx.scale(erx, ery)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            style_lib.set_outline_source(ctx, st)
            ctx.set_line_width(line_w * 0.65)
            ctx.stroke()

        # Lông mày
        bx = ex
        by = eye_y - ry * 0.25 + brow_y_off
        bw = erx * 1.15
        tilt_rad = math.radians(brow_tilt * (-side))
        dx_b = math.cos(tilt_rad) * bw
        dy_b = math.sin(tilt_rad) * bw
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * (0.95 if tier == "main" else 0.55))
        ctx.move_to(bx - dx_b, by - dy_b)
        ctx.line_to(bx + dx_b, by + dy_b)
        ctx.stroke()

    # 4. Miệng
    mx = cx + eye_cx_offset
    my = cy + ry * 0.38
    mw = rx * 0.30
    mouth_kind = expr_p["mouth"]
    if mouth_open_override is not None and mouth_open_override > 0.08 and not is_static:
        mouth_kind = "talk"
        mouth_open = min(1.0, max(0.15, mouth_open_override))
    elif expression == "talking" and not is_static:
        mouth_open = 0.25 + 0.55 * abs(math.sin(2.0 * math.pi * 3.8 * t))
    else:
        mouth_open = float(expr_p["mouth_open"])

    style_lib.set_outline_source(ctx, st)
    ctx.set_line_width(line_w * 0.78)
    if mouth_kind == "smile":
        ctx.move_to(mx - mw, my - mw * 0.15)
        ctx.curve_to(mx - mw * 0.3, my + mw * 0.55, mx + mw * 0.3, my + mw * 0.55, mx + mw, my - mw * 0.15)
        ctx.stroke()
    elif mouth_kind == "frown":
        ctx.move_to(mx - mw * 0.85, my + mw * 0.25)
        ctx.curve_to(mx - mw * 0.2, my - mw * 0.35, mx + mw * 0.2, my - mw * 0.35, mx + mw * 0.85, my + mw * 0.25)
        ctx.stroke()
    elif mouth_kind == "smirk":
        ctx.move_to(mx - mw * 0.6, my + mw * 0.08)
        ctx.curve_to(mx, my + mw * 0.18, mx + mw * 0.5, my, mx + mw * 0.85, my - mw * 0.28)
        ctx.stroke()
    elif mouth_kind == "wavy":
        ctx.move_to(mx - mw * 0.85, my)
        ctx.curve_to(mx - mw * 0.3, my - mw * 0.3, mx + mw * 0.3, my + mw * 0.3, mx + mw * 0.85, my)
        ctx.stroke()
    elif mouth_kind in ("open_o", "talk", "laugh"):
        mh = max(2.5, mw * (0.28 + 0.42 * mouth_open))
        ctx.save()
        ctx.translate(mx, my)
        ctx.scale(mw * (0.75 if mouth_kind == "laugh" else 0.48), mh)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        style_lib.set_source_rgb(ctx, (42, 32, 36))
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.stroke()
    else:
        ctx.move_to(mx - mw * 0.75, my)
        ctx.line_to(mx + mw * 0.75, my)
        ctx.stroke()

    # 5. Mũ lưỡi trai (nếu có)
    hat_style = hat_cfg.get("style", "none")
    if hat_style == "baseball_cap":
        hat_raw = hat_cfg.get("color", [54, 72, 104])
        hat_rgb: style_lib.RgbColor = (int(hat_raw[0]), int(hat_raw[1]), int(hat_raw[2]))
        ctx.save()
        ctx.move_to(cx - rx * 0.98, cy - ry * 0.32)
        ctx.curve_to(cx - rx * 0.98, cy - ry * 1.18, cx + rx * 0.95, cy - ry * 1.18, cx + rx * 0.96, cy - ry * 0.32)
        ctx.curve_to(cx + rx * 0.35, cy - ry * 0.52, cx - rx * 0.35, cy - ry * 0.52, cx - rx * 0.98, cy - ry * 0.32)
        ctx.close_path()
        style_lib.set_source_rgb(ctx, hat_rgb)
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * 0.95)
        ctx.stroke()
        # Lưỡi trai hướng phải
        ctx.move_to(cx - rx * 0.05, cy - ry * 0.44)
        ctx.curve_to(cx + rx * 0.65, cy - ry * 0.58, cx + rx * 1.38, cy - ry * 0.38, cx + rx * 1.30, cy - ry * 0.16)
        ctx.curve_to(cx + rx * 0.90, cy - ry * 0.18, cx + rx * 0.40, cy - ry * 0.30, cx - rx * 0.05, cy - ry * 0.44)
        ctx.close_path()
        style_lib.set_source_rgb(ctx, style_lib.shade_color(hat_rgb, -0.14))
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.stroke()
        ctx.restore()

    attach = (cx, cy + ry * 0.92)
    return style_lib.surface_to_pil(surf), attach


def _draw_torso_pycairo(
    char_cfg: dict[str, Any],
    target_h: float,
    st: style_lib.StyleContext,
) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
    """Vẽ thân áo (tshirt, hoodie, suit_tie, dress) bằng pycairo theo style.json."""
    tier = char_cfg.get("tier", "main")
    costume = char_cfg.get("costume", {})
    preset = costume.get("preset", "tshirt")
    p_raw = costume.get("primary_color", [246, 206, 78])
    s_raw = costume.get("secondary_color", [255, 255, 255])
    t_raw = costume.get("tie_color", [176, 54, 48])
    primary: style_lib.RgbColor = (int(p_raw[0]), int(p_raw[1]), int(p_raw[2]))
    secondary: style_lib.RgbColor = (int(s_raw[0]), int(s_raw[1]), int(s_raw[2]))
    tie_col: style_lib.RgbColor = (int(t_raw[0]), int(t_raw[1]), int(t_raw[2]))

    w = max(80, int(round(target_h * 1.35)))
    h = max(80, int(round(target_h * 1.25)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    cx = w * 0.50
    top_y = h * 0.12
    bot_y = h * 0.88
    sh_w = target_h * 0.34
    waist_w = target_h * (0.36 if preset == "dress" else 0.28)
    line_w = max(2.5, st.outline_main * (target_h / 110.0))

    ctx.move_to(cx - sh_w * 0.55, top_y)
    ctx.line_to(cx + sh_w * 0.55, top_y)
    ctx.curve_to(cx + sh_w * 1.15, top_y + target_h * 0.06, cx + waist_w * 1.05, bot_y - target_h * 0.2, cx + waist_w, bot_y)
    ctx.line_to(cx - waist_w, bot_y)
    ctx.curve_to(cx - waist_w * 1.05, bot_y - target_h * 0.2, cx - sh_w * 1.15, top_y + target_h * 0.06, cx - sh_w * 0.55, top_y)
    ctx.close_path()
    style_lib.set_source_rgb(ctx, primary)
    ctx.fill_preserve()

    if tier == "main":
        ctx.save()
        ctx.clip()
        style_lib.set_source_rgb(ctx, style_lib.shade_color(primary, -st.shadow_darken))
        ctx.rectangle(cx + waist_w * 0.42, top_y, sh_w, bot_y - top_y)
        ctx.fill()
        ctx.restore()
        ctx.move_to(cx - sh_w * 0.55, top_y)
        ctx.line_to(cx + sh_w * 0.55, top_y)
        ctx.curve_to(cx + sh_w * 1.15, top_y + target_h * 0.06, cx + waist_w * 1.05, bot_y - target_h * 0.2, cx + waist_w, bot_y)
        ctx.line_to(cx - waist_w, bot_y)
        ctx.curve_to(cx - waist_w * 1.05, bot_y - target_h * 0.2, cx - sh_w * 1.15, top_y + target_h * 0.06, cx - sh_w * 0.55, top_y)
        ctx.close_path()

    style_lib.set_outline_source(ctx, st)
    ctx.set_line_width(line_w)
    ctx.stroke()

    if preset == "suit_tie":
        ctx.move_to(cx - sh_w * 0.42, top_y)
        ctx.line_to(cx + sh_w * 0.42, top_y)
        ctx.line_to(cx, top_y + target_h * 0.52)
        ctx.close_path()
        style_lib.set_source_rgb(ctx, secondary)
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * 0.7)
        ctx.stroke()

        ctx.move_to(cx - 4, top_y + 4)
        ctx.line_to(cx + 4, top_y + 4)
        ctx.line_to(cx + 7, top_y + target_h * 0.44)
        ctx.line_to(cx, top_y + target_h * 0.54)
        ctx.line_to(cx - 7, top_y + target_h * 0.44)
        ctx.close_path()
        style_lib.set_source_rgb(ctx, tie_col)
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * 0.65)
        ctx.stroke()
    elif preset == "hoodie":
        if tier == "main":
            style_lib.draw_filled_outlined_rect(
                ctx, cx - waist_w * 0.62, bot_y - target_h * 0.30, waist_w * 1.24, target_h * 0.24,
                style_lib.shade_color(primary, -0.08), st, radius=6.0, detail=True, shadow_strip=None
            )
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * 0.65)
        ctx.move_to(cx - 8, top_y + 4)
        ctx.line_to(cx - 8, top_y + target_h * 0.28)
        ctx.move_to(cx + 8, top_y + 4)
        ctx.line_to(cx + 8, top_y + target_h * 0.28)
        ctx.stroke()
    else:
        ctx.arc(cx, top_y + 2, sh_w * 0.34, 0.15, math.pi - 0.15)
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(line_w * 0.7)
        ctx.stroke()

    anchors = {
        "neck": (cx, top_y + 2),
        "l_shoulder": (cx - sh_w * 0.88, top_y + target_h * 0.14),
        "r_shoulder": (cx + sh_w * 0.88, top_y + target_h * 0.14),
        "l_hip": (cx - waist_w * 0.52, bot_y - 4),
        "r_hip": (cx + waist_w * 0.52, bot_y - 4),
        "hip_center": (cx, bot_y - 4),
    }
    return style_lib.surface_to_pil(surf), anchors


def _rotate_around_pivot(
    img: Image.Image,
    angle_deg: float,
    pivot_xy: tuple[float, float],
) -> tuple[Image.Image, tuple[float, float]]:
    if abs(angle_deg) < 0.1:
        return img, pivot_xy
    w, h = img.size
    cx, cy = w * 0.5, h * 0.5
    rotated = img.rotate(-angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    nw, nh = rotated.size
    rad = math.radians(angle_deg)
    dx = pivot_xy[0] - cx
    dy = pivot_xy[1] - cy
    rx = dx * math.cos(rad) - dy * math.sin(rad) + nw * 0.5
    ry = dx * math.sin(rad) + dy * math.cos(rad) + nh * 0.5
    return rotated, (rx, ry)


def _draw_limbs_pycairo(
    width: int,
    height: int,
    segments: list[tuple[tuple[float, float], tuple[float, float]]],
    hands: list[tuple[float, float]],
    feet: list[tuple[float, float]],
    limb_w: float,
    limb_color: style_lib.RgbaColor,
    draw_gloves: bool = True,
    draw_shoes: bool = True,
) -> Image.Image:
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    r, g, b, a = [c / 255.0 for c in limb_color]
    ctx.set_source_rgba(r, g, b, a)
    ctx.set_line_width(limb_w)

    for p0, p1 in segments:
        ctx.move_to(p0[0], p0[1])
        ctx.line_to(p1[0], p1[1])
        ctx.stroke()

    if draw_gloves:
        hand_r = max(3.5, limb_w * 0.85)
        for hx, hy in hands:
            ctx.arc(hx, hy, hand_r, 0.0, 2.0 * math.pi)
            ctx.fill()

    if draw_shoes:
        shoe_rx = max(6.0, limb_w * 1.45)
        shoe_ry = max(3.5, limb_w * 0.72)
        for fx, fy in feet:
            ctx.save()
            ctx.translate(fx + shoe_rx * 0.35, fy - shoe_ry * 0.25)
            ctx.scale(shoe_rx, shoe_ry)
            ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
            ctx.restore()
            ctx.fill()

    return style_lib.surface_to_pil(surface)


def _create_ground_shadow(
    width: int,
    height: int,
    cx: float,
    ground_y: float,
    base_h: float,
    jump_norm: float,
) -> Image.Image:
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)
    scale_k = max(0.35, 1.0 - 0.58 * jump_norm)
    sr, sg, sb, sa = [c / 255.0 for c in config.CHARACTER_SHADOW_COLOR]
    ctx.save()
    ctx.translate(cx, ground_y + 2.0)
    ctx.scale(max(12.0, base_h * 0.18 * scale_k), max(4.0, base_h * 0.036 * scale_k))
    ctx.arc(0.0, 0.0, 1.0, 0.0, 2.0 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(sr, sg, sb, sa * scale_k)
    ctx.fill()
    return style_lib.surface_to_pil(surface)


def _draw_held_prop(
    width: int,
    height: int,
    hand_xy: tuple[float, float],
    prop_name: str,
    char_scale: float,
    st: style_lib.StyleContext,
    tilt_rad: float | None = None,
    thumb_swipe: float | None = None,
) -> Image.Image:
    """Vẽ đồ vật cầm tay (phone, coffee_mug/cup, pizza_slice, book, bag, pen, mic) bám theo tọa độ bàn tay."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surf)
    hx, hy = hand_xy
    s = max(0.5, char_scale)
    pname = str(prop_name or "").strip().lower()

    if pname in ("phone", "smartphone", "mobile"):
        pw, ph = 20.0 * s, 34.0 * s
        ctx.save()
        ctx.translate(hx, hy - 6.0 * s)
        ctx.rotate(tilt_rad if tilt_rad is not None else -0.18)
        style_lib.draw_filled_outlined_rect(ctx, -pw * 0.5, -ph * 0.55, pw, ph, (56, 62, 74), st, radius=4.5 * s, detail=True, shadow_strip=None)
        style_lib.draw_filled_outlined_rect(ctx, -pw * 0.36, -ph * 0.44, pw * 0.72, ph * 0.76, (164, 214, 246), st, radius=2.2 * s, detail=False, shadow_strip=None)
        sw_off = float(thumb_swipe) * 2.4 * s if thumb_swipe is not None else 0.0
        ctx.set_source_rgba(255 / 255.0, 255 / 255.0, 255 / 255.0, 0.78)
        ctx.rectangle(-pw * 0.24, -ph * 0.30 + sw_off * 0.5, pw * 0.48, 3.0 * s)
        ctx.rectangle(-pw * 0.24, -ph * 0.14 + sw_off * 0.5, pw * 0.38, 3.0 * s)
        ctx.fill()
        if thumb_swipe is not None:
            # Ngón cái lướt nhẹ trên màn hình khi cầm điện thoại bằng một tay
            ty = 2.0 * s + float(thumb_swipe) * 4.2 * s
            ctx.save()
            ctx.translate(-pw * 0.06, ty)
            ctx.rotate(-0.35)
            ctx.scale(5.2 * s, 3.0 * s)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill_preserve()
            style_lib.set_outline_source(ctx, st)
            ctx.set_line_width(max(1.6, 2.2 * s))
            ctx.stroke()
        ctx.restore()
    elif pname in ("coffee_mug", "cup", "mug", "tea_cup"):
        mw, mh = 22.0 * s, 24.0 * s
        # Quai cốc bên phải + thân cốc + miệng cà phê ấm
        ctx.arc(hx + mw * 0.48, hy - mh * 0.16, 6.5 * s, -1.45, 1.45)
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(3.4 * s)
        ctx.stroke()
        style_lib.draw_filled_outlined_rect(ctx, hx - mw * 0.5, hy - mh * 0.60, mw, mh, (248, 244, 236), st, radius=4.0 * s, detail=True, shadow_strip="right")
        style_lib.draw_filled_outlined_rect(ctx, hx - mw * 0.38, hy - mh * 0.54, mw * 0.76, 5.0 * s, (124, 78, 48), st, radius=2.0 * s, detail=False, shadow_strip=None)
    elif pname == "pizza_slice":
        ctx.move_to(hx, hy)
        ctx.line_to(hx + 28.0 * s, hy - 14.0 * s)
        ctx.line_to(hx + 22.0 * s, hy + 10.0 * s)
        ctx.close_path()
        style_lib.set_source_rgb(ctx, (246, 204, 88))
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(st.outline_detail)
        ctx.stroke()
    elif pname in ("book", "open_book", "notebook"):
        bw, bh = 38.0 * s, 30.0 * s
        ctx.save()
        ctx.translate(hx + 4.0 * s, hy - 8.0 * s)
        ctx.rotate(-0.16)
        # Bìa sách xanh dương + 2 trang giấy mở rõ nét
        style_lib.draw_filled_outlined_rect(ctx, -bw * 0.5, -bh * 0.5, bw, bh, (68, 118, 174), st, radius=3.5 * s, detail=True, shadow_strip=None)
        style_lib.draw_filled_outlined_rect(ctx, -bw * 0.42, -bh * 0.42, bw * 0.40, bh * 0.84, (248, 245, 236), st, radius=2.0 * s, detail=False, shadow_strip=None)
        style_lib.draw_filled_outlined_rect(ctx, bw * 0.02, -bh * 0.42, bw * 0.40, bh * 0.84, (242, 238, 226), st, radius=2.0 * s, detail=False, shadow_strip=None)
        ctx.set_source_rgba(0.18, 0.22, 0.28, 0.55)
        ctx.set_line_width(1.6 * s)
        for ly in (-0.22, -0.04, 0.14):
            ctx.move_to(-bw * 0.34, bh * ly)
            ctx.line_to(-bw * 0.10, bh * ly)
            ctx.move_to(bw * 0.10, bh * ly)
            ctx.line_to(bw * 0.34, bh * ly)
        ctx.stroke()
        ctx.restore()
    elif pname in ("bag", "briefcase", "tote"):
        bw, bh = 34.0 * s, 28.0 * s
        # Quai túi đặt ngay tại tâm nắm tay (hx, hy) để tay cầm đúng đỉnh quai túi
        ctx.arc(hx, hy + 6.0 * s, 8.0 * s, math.pi, 2.0 * math.pi)
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(3.2 * s)
        ctx.stroke()
        style_lib.draw_filled_outlined_rect(ctx, hx - bw * 0.5, hy + 6.0 * s, bw, bh, (156, 102, 62), st, radius=4.5 * s, detail=True, shadow_strip="right")
    elif pname == "pen":
        ctx.save()
        ctx.translate(hx, hy)
        ctx.rotate(-0.55)
        style_lib.draw_filled_outlined_rect(ctx, -2.5 * s, -20.0 * s, 5.0 * s, 26.0 * s, (48, 104, 178), st, radius=2.0 * s, detail=True, shadow_strip=None)
        ctx.restore()
    else:
        # Micro mặc định nếu truyền tên khác
        style_lib.draw_filled_outlined_rect(ctx, hx - 4 * s, hy - 18 * s, 8 * s, 24 * s, (60, 64, 74), st, radius=3 * s, detail=True, shadow_strip=None)
        ctx.arc(hx, hy - 22 * s, 8 * s, 0, 6.2832)
        style_lib.set_source_rgb(ctx, (160, 168, 180))
        ctx.fill_preserve()
        style_lib.set_outline_source(ctx, st)
        ctx.set_line_width(st.outline_detail)
        ctx.stroke()

    return style_lib.surface_to_pil(surf)


def draw_character(
    char_id: str = "hero",
    mode: str = "rig",
    pose: str = "idle",
    t: float = 0.0,
    position: tuple[float, float] = (0.0, 0.0),
    scale: float = 1.0,
    facing: str = "right",
    expression: str = "neutral",
    distance_px: float = 0.0,
    scene_u: float = 0.0,
    allow_draft_placeholder: bool = True,
    prev_pose: str | None = None,
    pose_blend: float = 1.0,
    speaking: bool = False,
    hold: dict[str, str] | None = None,
    mouth_open_override: float | None = None,
    is_sitting: bool = False,
    idle_config: dict[str, Any] | None = None,
    joint_overrides: dict[str, float] | None = None,
    shirt_color_override: str | None = None,
    npc_config: dict[str, Any] | None = None,
    role: str | None = None,
    debug_skeleton: bool = False,
    clothing_style: str | None = None,
    design: dict[str, Any] | None = None,
    walk_speed: float | str | None = None,
    ik_targets: dict[str, tuple[float, float]] | None = None,
    l_hand_gesture: str | None = None,
    r_hand_gesture: str | None = None,
    limb_visibility: dict[str, Any] | None = None,
    hand_lod: str = "auto",
    gaze_vector: tuple[float, float] | None = None,
) -> Image.Image:
    """Vẽ nhân vật V3/V5: HERO ('main_character'), Dynamic Code-Defined ('design'), và NPC ('npc_*')."""
    del mode, allow_draft_placeholder
    from v5.perf_cache import CHARACTER_FRAME_CACHE, stable_hash

    _DYNAMIC_TIME_POSES = {
        "walking", "sad_walk", "slow_walk", "tired_walk", "confident_walk",
        "walk_with_phone", "walk_with_book", "walk_with_cup", "walk_with_bag",
        "walk_carrying", "start_walk", "stop_walk", "idle_to_walk", "walk_to_idle",
        "running", "jumping", "standing_up", "waving", "hand_waving",
        "talking", "standing_talk", "sitting_talk", "typing", "using_mouse", "writing",
        "looking_around", "sitting_relaxed", "sofa_relax", "sleeping", "sleeping_on_back",
        "sleeping_on_side", "lying_with_phone", "reading", "holding_book", "drinking",
    }
    icfg = idle_config or {}
    is_static = (pose == "static") or (icfg.get("idle_enabled") is False)
    is_cacheable = (
        (pose not in _DYNAMIC_TIME_POSES or is_static)
        and (not prev_pose or prev_pose == pose or pose_blend >= 1.0)
        and not ik_targets
    )
    cache_key = None
    if is_cacheable:
        blink_en = bool(icfg.get("blink_enabled", True)) and not is_static
        default_intv = 3.6 if char_id == "main_character" else 3.9
        blink_intv = max(0.5, float(icfg.get("blink_interval", default_intv)))
        is_blinking = blink_en and ((t % blink_intv) >= max(0.0, blink_intv - 0.14))
        mouth_q = None if (is_static or mouth_open_override is None) else round(float(mouth_open_override), 2)
        if not is_static and expression == "talking" and mouth_q is None:
            is_cacheable = False
        if is_cacheable:
            cache_key = (
                char_id, pose, expression, round(float(scale), 3), facing,
                is_blinking, mouth_q, bool(is_sitting), shirt_color_override,
                clothing_style, bool(debug_skeleton), role,
                stable_hash(hold), stable_hash(joint_overrides),
                stable_hash(npc_config), stable_hash(design),
                l_hand_gesture, r_hand_gesture,
                stable_hash(limb_visibility), hand_lod,
                tuple(round(float(v), 2) for v in gaze_vector) if gaze_vector else None,
            )
            cached = CHARACTER_FRAME_CACHE.get(cache_key)
            if cached is not None:
                return cached

    def _finish(out_img: Image.Image) -> Image.Image:
        if cache_key is not None:
            CHARACTER_FRAME_CACHE.put(cache_key, out_img)
        return out_img

    if char_id != "main_character" and isinstance(design, dict) and (
        "body" in design or "head" in design or "limbs" in design or "accessories" in design
    ):
        from v5.dynamic_character import draw_dynamic_character

        img, anchors = draw_dynamic_character(
            char_id=char_id,
            design=design,
            pose=pose,
            expression=expression,
            t=t,
            scale=scale,
            facing=facing,
            distance_px=distance_px,
            scene_u=scene_u,
            prev_pose=prev_pose,
            pose_blend=pose_blend,
            speaking=speaking,
            hold=hold,
            mouth_open_override=mouth_open_override,
            is_sitting=is_sitting,
            idle_config=idle_config,
            joint_overrides=joint_overrides,
            shirt_color_override=shirt_color_override,
            debug_skeleton=debug_skeleton,
            walk_speed=walk_speed,
            ik_targets=ik_targets,
            l_hand_gesture=l_hand_gesture,
            r_hand_gesture=r_hand_gesture,
            limb_visibility=limb_visibility,
            hand_lod=hand_lod,
        )
        img.info["anchor"] = anchors["foot"]
        img.info["joints_local"] = anchors
        return _finish(img)

    if char_id == "main_character":
        from v5.main_character_rig import draw_main_character

        img, anchors = draw_main_character(
            pose=pose,
            expression=expression,
            t=t,
            scale=scale,
            facing=facing,
            distance_px=distance_px,
            scene_u=scene_u,
            prev_pose=prev_pose,
            pose_blend=pose_blend,
            speaking=speaking,
            hold=hold,
            mouth_open_override=mouth_open_override,
            is_sitting=is_sitting,
            idle_config=idle_config,
            joint_overrides=joint_overrides,
            shirt_color_override=shirt_color_override,
            clothing_style=clothing_style,
            debug_skeleton=debug_skeleton,
            walk_speed=walk_speed,
            ik_targets=ik_targets,
            l_hand_gesture=l_hand_gesture,
            r_hand_gesture=r_hand_gesture,
            limb_visibility=limb_visibility,
            hand_lod=hand_lod,
            gaze_vector=gaze_vector,
        )
        img.info["anchor"] = anchors["foot"]
        img.info["joints_local"] = anchors
        return _finish(img)

    if char_id.startswith("npc_") or role == "npc":
        from v5.npc_rig import draw_npc_character

        img, anchors = draw_npc_character(
            char_id=char_id,
            pose=pose,
            expression=expression,
            t=t,
            scale=scale,
            facing=facing,
            distance_px=distance_px,
            scene_u=scene_u,
            prev_pose=prev_pose,
            pose_blend=pose_blend,
            speaking=speaking,
            hold=hold,
            mouth_open_override=mouth_open_override,
            is_sitting=is_sitting,
            idle_config=idle_config,
            joint_overrides=joint_overrides,
            npc_config=npc_config,
            shirt_color_override=shirt_color_override,
            clothing_style=clothing_style,
            debug_skeleton=debug_skeleton,
            walk_speed=walk_speed,
            ik_targets=ik_targets,
            l_hand_gesture=l_hand_gesture,
            r_hand_gesture=r_hand_gesture,
            limb_visibility=limb_visibility,
            hand_lod=hand_lod,
            gaze_vector=gaze_vector,
        )
        img.info["anchor"] = anchors["foot"]
        img.info["joints_local"] = anchors
        return _finish(img)

    icfg = idle_config or {}
    is_static = (pose == "static") or (icfg.get("idle_enabled") is False)
    blink_enabled = bool(icfg.get("blink_enabled", True)) and not is_static
    blink_interval = float(icfg.get("blink_interval", 3.6))
    configs = load_character_configs()
    char_cfg = configs.get(char_id, configs["hero"])
    st = style_lib.load_style()

    char_scale = scale * float(char_cfg.get("scale", 1.0))
    base_h = config.CHARACTER_BASE_HEIGHT * char_scale
    out_w = max(220, int(round(base_h * 1.45)))
    out_h = max(260, int(round(base_h * 1.50)))
    cx = out_w * 0.5
    ground_y = out_h * 0.88

    angles, vert_off, jump_norm = _compute_pose_and_motion(
        pose=pose,
        t=t,
        scale=char_scale,
        distance_px=distance_px,
        scene_u=scene_u,
        prev_pose=prev_pose,
        pose_blend=pose_blend,
        speaking=speaking,
    )

    head_ratio = float(char_cfg.get("head", {}).get("height_ratio", 0.30))
    torso_ratio = 0.28
    head_target_h = max(32.0, base_h * head_ratio)
    torso_target_h = max(32.0, base_h * torso_ratio)

    torso_img, t_anchors = _draw_torso_pycairo(char_cfg, torso_target_h, st)
    head_img, head_attach = _draw_head_pycairo(
        char_cfg,
        expression,
        t,
        head_target_h,
        st,
        mouth_open_override=mouth_open_override,
        is_static=is_static,
        blink_enabled=blink_enabled,
        blink_interval=blink_interval,
    )

    hip_center = t_anchors["hip_center"]
    neck_local = t_anchors["neck"]
    l_sh_local = t_anchors["l_shoulder"]
    r_sh_local = t_anchors["r_shoulder"]
    l_hip_local = t_anchors["l_hip"]
    r_hip_local = t_anchors["r_hip"]

    upper_arm_len = base_h * 0.145
    forearm_len = base_h * 0.135
    thigh_len = base_h * 0.165
    shin_len = base_h * 0.160
    limb_cfg = char_cfg.get("limb_style", {})
    limb_w = max(2.2, float(limb_cfg.get("width", config.CHARACTER_LIMB_WIDTH)) * char_scale)
    l_col = limb_cfg.get("color", [20, 22, 28])
    limb_rgba: style_lib.RgbaColor = (int(l_col[0]), int(l_col[1]), int(l_col[2]), 255)
    use_gloves = bool(limb_cfg.get("gloves", True))
    use_shoes = bool(limb_cfg.get("shoes", True))

    leg_total_len = thigh_len + shin_len
    sitting_active = is_sitting or (pose in ("sitting", "sitting_talk"))
    if sitting_active and pose not in ("sitting", "sitting_talk"):
        sit_pose = load_poses().get("sitting", {})
        for lk in ("l_leg", "l_knee", "r_leg", "r_knee"):
            if lk in sit_pose:
                angles[lk] = sit_pose[lk]
    if sitting_active:
        hip_y = ground_y - shin_len * 0.96 + vert_off
    else:
        hip_y = ground_y - leg_total_len + vert_off
    hip_origin = (cx, hip_y)

    torso_rad = math.radians(angles["torso"])
    cos_t, sin_t = math.cos(torso_rad), math.sin(torso_rad)

    def torso_to_world(pt: tuple[float, float]) -> tuple[float, float]:
        dx = pt[0] - hip_center[0]
        dy = pt[1] - hip_center[1]
        return (
            hip_origin[0] + dx * cos_t - dy * sin_t,
            hip_origin[1] + dx * sin_t + dy * cos_t,
        )

    neck_world = torso_to_world(neck_local)
    l_sh = torso_to_world(l_sh_local)
    r_sh = torso_to_world(r_sh_local)
    l_hip = torso_to_world(l_hip_local)
    r_hip = torso_to_world(r_hip_local)

    l_arm_ang = angles["torso"] + angles["l_arm"]
    l_elbow = _bone_down(l_sh, upper_arm_len, l_arm_ang)
    l_hand = _bone_down(l_elbow, forearm_len, l_arm_ang + angles["l_elbow"])

    r_arm_ang = angles["torso"] + angles["r_arm"]
    r_elbow = _bone_down(r_sh, upper_arm_len, r_arm_ang)
    r_hand = _bone_down(r_elbow, forearm_len, r_arm_ang + angles["r_elbow"])

    l_leg_ang = angles["l_leg"]
    l_knee = _bone_down(l_hip, thigh_len, l_leg_ang)
    l_foot = _bone_down(l_knee, shin_len, l_leg_ang + angles["l_knee"])

    r_leg_ang = angles["r_leg"]
    r_knee = _bone_down(r_hip, thigh_len, r_leg_ang)
    r_foot = _bone_down(r_knee, shin_len, r_leg_ang + angles["r_knee"])

    canvas = _create_ground_shadow(out_w, out_h, cx, ground_y, base_h, jump_norm)

    back_limbs = _draw_limbs_pycairo(
        out_w,
        out_h,
        segments=[(l_sh, l_elbow), (l_elbow, l_hand), (l_hip, l_knee), (l_knee, l_foot), (r_hip, r_knee), (r_knee, r_foot)],
        hands=[l_hand],
        feet=[l_foot, r_foot],
        limb_w=limb_w,
        limb_color=limb_rgba,
        draw_gloves=use_gloves,
        draw_shoes=use_shoes,
    )
    canvas.alpha_composite(back_limbs)

    rot_torso, rot_torso_pivot = _rotate_around_pivot(torso_img, angles["torso"], hip_center)
    canvas.alpha_composite(
        rot_torso,
        dest=(int(round(hip_origin[0] - rot_torso_pivot[0])), int(round(hip_origin[1] - rot_torso_pivot[1]))),
    )

    front_arm = _draw_limbs_pycairo(
        out_w,
        out_h,
        segments=[(r_sh, r_elbow), (r_elbow, r_hand)],
        hands=[r_hand],
        feet=[],
        limb_w=limb_w,
        limb_color=limb_rgba,
        draw_gloves=use_gloves,
        draw_shoes=False,
    )
    canvas.alpha_composite(front_arm)

    rot_head, rot_head_pivot = _rotate_around_pivot(head_img, angles["torso"] + angles["head"], head_attach)
    canvas.alpha_composite(
        rot_head,
        dest=(int(round(neck_world[0] - rot_head_pivot[0])), int(round(neck_world[1] - rot_head_pivot[1]))),
    )

    if hold and hold.get("prop"):
        target_hand = l_hand if hold.get("hand", "r") == "l" else r_hand
        prop_layer = _draw_held_prop(out_w, out_h, target_hand, str(hold["prop"]), char_scale, st)
        canvas.alpha_composite(prop_layer)

    if facing == "left":
        canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        l_hand = (out_w - l_hand[0], l_hand[1])
        r_hand = (out_w - r_hand[0], r_hand[1])
        neck_world = (out_w - neck_world[0], neck_world[1])
        hip_origin = (out_w - hip_origin[0], hip_origin[1])

    canvas.info["anchor"] = (int(round(cx)), int(round(ground_y)))
    canvas.info["joints_local"] = {
        "l_hand": l_hand,
        "r_hand": r_hand,
        "head": (neck_world[0], neck_world[1] - head_target_h * 0.55),
        "hip": hip_origin,
        "foot": (cx, ground_y),
    }
    return canvas


def get_character_world_anchors(
    char_rgba: Image.Image,
    foot_xy: tuple[float, float],
) -> dict[str, tuple[float, float]]:
    """Chuyển tọa độ các khớp (l_hand, r_hand, head, hip, foot) sang tọa độ canvas thế giới."""
    ax, ay = char_rgba.info.get("anchor", (char_rgba.width // 2, int(char_rgba.height * 0.88)))
    ox = foot_xy[0] - ax
    oy = foot_xy[1] - ay
    joints = char_rgba.info.get("joints_local", {})
    return {k: (ox + float(v[0]), oy + float(v[1])) for k, v in joints.items()}


def resolve_position_px(
    pos: str | list[float],
    frame_w: int,
    frame_h: int,
    ground_y: float | None = None,
) -> tuple[float, float]:
    """Chuyển position ('left'/'center'/'right' hoặc [x, y]) + ground_y sang tọa độ pixel."""
    default_y = ground_y if ground_y is not None else 0.86
    if isinstance(pos, str):
        mapping = {
            "left": (0.22 * frame_w, default_y * frame_h),
            "center": (0.50 * frame_w, default_y * frame_h),
            "right": (0.78 * frame_w, default_y * frame_h),
        }
        return mapping.get(pos, mapping["center"])
    y_ratio = float(pos[1]) if (isinstance(pos, (list, tuple)) and len(pos) >= 2 and pos[1] is not None) else default_y
    return (float(pos[0]) * frame_w, y_ratio * frame_h)


def paste_character(
    frame_rgb: Image.Image,
    char_rgba: Image.Image,
    foot_xy: tuple[float, float],
) -> Image.Image:
    """Dán ảnh nhân vật RGBA lên khung hình nền tại tọa độ bàn chân foot_xy."""
    anchor_x, anchor_y = char_rgba.info.get(
        "anchor", (char_rgba.width // 2, int(char_rgba.height * 0.88))
    )
    paste_x = int(round(foot_xy[0] - anchor_x))
    paste_y = int(round(foot_xy[1] - anchor_y))

    frame_rgba = frame_rgb.convert("RGBA")
    frame_rgba.alpha_composite(char_rgba, dest=(paste_x, paste_y))
    return frame_rgba.convert("RGB")


def render_character_sheet(char_id: str, out_path: Path | None = None) -> Path:
    """Xuất bảng biểu cảm + pose chính của nhân vật để duyệt bằng mắt."""
    configs = load_character_configs(force_reload=True)
    if char_id not in configs:
        raise ValueError(f"Nhân vật '{char_id}' chưa có trong characters.json (hợp lệ: {', '.join(configs)}).")

    target = out_path or (config.OUTPUT_DIR / f"character_sheet_{char_id}.png")
    expressions = list(_EXPRESSION_PARAMS.keys())
    poses = ["idle", "talking", "sitting", "waving", "pointing", "walking"]

    cols = 5
    cell_w, cell_h = 260, 300
    pad = 16
    expr_rows = (len(expressions) + cols - 1) // cols
    pose_rows = (len(poses) + cols - 1) // cols
    total_rows = expr_rows + pose_rows

    sheet = Image.new(
        "RGB",
        (cols * cell_w + (cols + 1) * pad, total_rows * cell_h + (total_rows + 1) * pad + 36),
        (240, 242, 246),
    )
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    draw.text((pad, 10), f"CHARACTER SHEET: {char_id} (tier={configs[char_id].get('tier', 'main')})", fill=(20, 22, 28), font=font)

    for idx, expr in enumerate(expressions):
        r, c = idx // cols, idx % cols
        x = pad + c * (cell_w + pad)
        y = 36 + pad + r * (cell_h + pad)
        draw.rectangle([(x, y), (x + cell_w, y + cell_h)], fill=(255, 255, 255), outline=(180, 185, 195))
        ch_img = draw_character(char_id=char_id, pose="idle", expression=expr, t=0.2, scale=0.65)
        ch_img.thumbnail((cell_w - 20, cell_h - 40), Image.Resampling.LANCZOS)
        sheet.paste(ch_img, (x + (cell_w - ch_img.width) // 2, y + 10), ch_img)
        draw.text((x + 10, y + cell_h - 24), f"expr: {expr}", fill=(20, 22, 28), font=font)

    for idx, p in enumerate(poses):
        r, c = expr_rows + (idx // cols), idx % cols
        x = pad + c * (cell_w + pad)
        y = 36 + pad + r * (cell_h + pad)
        draw.rectangle([(x, y), (x + cell_w, y + cell_h)], fill=(255, 255, 255), outline=(180, 185, 195))
        ch_img = draw_character(char_id=char_id, pose=p, expression="neutral", t=0.4, scale=0.65)
        ch_img.thumbnail((cell_w - 20, cell_h - 40), Image.Resampling.LANCZOS)
        sheet.paste(ch_img, (x + (cell_w - ch_img.width) // 2, y + 10), ch_img)
        draw.text((x + 10, y + cell_h - 24), f"pose: {p}", fill=(20, 22, 28), font=font)

    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target, format="PNG")
    return target


def render_pose_sheet(char_id: str, out_path: Path | None = None) -> Path:
    """Xuất ảnh lưới toàn bộ 14+ hành động cố định của nhân vật để duyệt."""
    configs = load_character_configs(force_reload=True)
    if char_id not in configs:
        raise ValueError(f"Nhân vật '{char_id}' chưa có trong characters.json (hợp lệ: {', '.join(configs)}).")

    target = out_path or (config.OUTPUT_DIR / f"pose_sheet_{char_id}.png")
    all_poses: list[tuple[str, dict[str, str] | None]] = [
        ("idle", None),
        ("standing_talk", None),
        ("sitting", None),
        ("sitting_talk", None),
        ("phone_call", {"hand": "r", "prop": "phone"}),
        ("pointing", None),
        ("waving", None),
        ("shrug", None),
        ("facepalm", None),
        ("thinking", None),
        ("crossed_arms", None),
        ("walking", None),
        ("running", None),
        ("jumping", None),
    ]

    cols = 5
    cell_w, cell_h = 260, 300
    pad = 16
    rows = (len(all_poses) + cols - 1) // cols
    sheet = Image.new(
        "RGB",
        (cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad + 36),
        (240, 242, 246),
    )
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    draw.text((pad, 10), f"POSE SHEET ({len(all_poses)} actions): {char_id}", fill=(20, 22, 28), font=font)

    for idx, (pname, hold_cfg) in enumerate(all_poses):
        r, c = idx // cols, idx % cols
        x = pad + c * (cell_w + pad)
        y = 36 + pad + r * (cell_h + pad)
        draw.rectangle([(x, y), (x + cell_w, y + cell_h)], fill=(255, 255, 255), outline=(180, 185, 195))
        ch_img = draw_character(
            char_id=char_id,
            pose=pname,
            expression="talking" if "talk" in pname or pname == "phone_call" else "neutral",
            t=0.18 if pname == "running" else 0.45,
            scale=0.62,
            scene_u=0.5,
            hold=hold_cfg,
        )
        ch_img.thumbnail((cell_w - 20, cell_h - 40), Image.Resampling.LANCZOS)
        sheet.paste(ch_img, (x + (cell_w - ch_img.width) // 2, y + 10), ch_img)
        draw.text((x + 10, y + cell_h - 24), f"pose: {pname}", fill=(20, 22, 28), font=font)

    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target, format="PNG")
    return target
