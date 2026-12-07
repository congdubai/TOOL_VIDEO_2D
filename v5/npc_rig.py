"""Rig vector riêng cho NPC (Supporting Characters) với gương mặt biểu cảm (mắt tròng trắng + mí + miệng lưỡi) và bàn tay có ngón kiểu hoạt hình."""
from __future__ import annotations

import json
import math
from typing import Any

import cairo
from PIL import Image

import config
import style as style_lib

_MC_DIR = config.ASSETS_DIR / "characters" / "main_character"


def _load_json(name: str) -> dict[str, Any]:
    p = _MC_DIR / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _hex_to_rgb01(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


NPC_PRESETS: dict[str, dict[str, Any]] = {
    "npc_adult_male_01": {
        "age_group": "adult",
        "hair_style": "spiky_crop",
        "hair_color": "#7c4d2b",
        "shirt_color": "#b91c1c",
        "iris_color": "#0284c7",
        "glasses": False,
        "cheeks": False,
        "height_scale": 1.0,
    },
    "npc_adult_female_01": {
        "age_group": "adult",
        "hair_style": "bob",
        "hair_color": "#6b3e26",
        "shirt_color": "#e11d48",
        "iris_color": "#1f2937",
        "glasses": False,
        "cheeks": False,
        "height_scale": 0.96,
    },
    "npc_child_01": {
        "age_group": "child",
        "hair_style": "spiky_crop",
        "hair_color": "#854d0e",
        "shirt_color": "#eab308",
        "iris_color": "#1f2937",
        "glasses": False,
        "cheeks": False,
        "height_scale": 0.80,
    },
    "npc_elderly_01": {
        "age_group": "elderly",
        "hair_style": "bald_ring",
        "hair_color": "#cbd5e1",
        "shirt_color": "#65a30d",
        "iris_color": "#374151",
        "glasses": True,
        "cheeks": False,
        "height_scale": 0.94,
    },
    "npc_commuter": {
        "age_group": "adult",
        "hair_style": "short_crop",
        "hair_color": "#374151",
        "shirt_color": "#3b82f6",
        "iris_color": "#1f2937",
        "glasses": False,
        "cheeks": False,
        "height_scale": 1.0,
    },
    "npc_student": {
        "age_group": "adult",
        "hair_style": "bun",
        "hair_color": "#3f2e21",
        "shirt_color": "#10b981",
        "iris_color": "#1f2937",
        "glasses": True,
        "cheeks": False,
        "height_scale": 0.95,
    },
    "npc_friend": {
        "age_group": "adult",
        "hair_style": "spiky_crop",
        "hair_color": "#5c4033",
        "shirt_color": "#d97706",
        "iris_color": "#0284c7",
        "glasses": False,
        "cheeks": False,
        "height_scale": 0.98,
    },
    "npc_doctor": {
        "age_group": "adult",
        "hair_style": "short_crop",
        "hair_color": "#1f2937",
        "shirt_color": "#e2e8f0",
        "iris_color": "#1f2937",
        "glasses": True,
        "cheeks": False,
        "height_scale": 1.02,
    },
}


def _draw_npc_hair(
    ctx: cairo.Context,
    head_cx: float,
    head_cy: float,
    rx: float,
    ry: float,
    s: float,
    hair_style: str,
    hair_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    facing: str,
) -> None:
    """Vẽ tóc NPC kiểu hoạt hình (spiky_crop, short_crop, bob, bun, bald_ring)."""
    if hair_style == "none":
        return

    if facing == "back":
        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.scale(rx * 1.02, ry * 1.02)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*hair_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.8 * s)
        ctx.stroke()
        return

    ctx.save()
    if hair_style in ("spiky_crop", "parted"):
        # Tóc lởm chởm ngắn ôm đỉnh đầu giống ảnh tham chiếu NPC
        ctx.move_to(head_cx - rx * 0.98, head_cy - ry * 0.18)
        ctx.line_to(head_cx - rx * 1.06, head_cy - ry * 0.42)
        ctx.line_to(head_cx - rx * 0.88, head_cy - ry * 0.65)
        ctx.line_to(head_cx - rx * 0.72, head_cy - ry * 1.05)
        ctx.line_to(head_cx - rx * 0.40, head_cy - ry * 0.94)
        ctx.line_to(head_cx - rx * 0.15, head_cy - ry * 1.22)
        ctx.line_to(head_cx + rx * 0.14, head_cy - ry * 1.02)
        ctx.line_to(head_cx + rx * 0.46, head_cy - ry * 1.18)
        ctx.line_to(head_cx + rx * 0.68, head_cy - ry * 0.92)
        ctx.line_to(head_cx + rx * 0.96, head_cy - ry * 0.82)
        ctx.line_to(head_cx + rx * 1.04, head_cy - ry * 0.40)
        ctx.line_to(head_cx + rx * 0.98, head_cy - ry * 0.16)
        ctx.line_to(head_cx + rx * 0.72, head_cy - ry * 0.48)
        ctx.line_to(head_cx + rx * 0.42, head_cy - ry * 0.36)
        ctx.line_to(head_cx + rx * 0.18, head_cy - ry * 0.54)
        ctx.line_to(head_cx - rx * 0.08, head_cy - ry * 0.36)
        ctx.line_to(head_cx - rx * 0.36, head_cy - ry * 0.54)
        ctx.line_to(head_cx - rx * 0.66, head_cy - ry * 0.38)
        ctx.close_path()
    elif hair_style == "short_crop":
        ctx.move_to(head_cx - rx * 0.95, head_cy - ry * 0.25)
        ctx.curve_to(head_cx - rx * 0.85, head_cy - ry * 1.12, head_cx + rx * 0.85, head_cy - ry * 1.12, head_cx + rx * 0.95, head_cy - ry * 0.25)
        ctx.curve_to(head_cx + rx * 0.45, head_cy - ry * 0.62, head_cx - rx * 0.45, head_cy - ry * 0.62, head_cx - rx * 0.95, head_cy - ry * 0.25)
        ctx.close_path()
    elif hair_style == "bob":
        ctx.move_to(head_cx - rx * 1.05, head_cy + ry * 0.55)
        ctx.curve_to(head_cx - rx * 1.12, head_cy - ry * 1.15, head_cx + rx * 1.12, head_cy - ry * 1.15, head_cx + rx * 1.05, head_cy + ry * 0.55)
        ctx.line_to(head_cx + rx * 0.82, head_cy + ry * 0.35)
        ctx.curve_to(head_cx + rx * 0.78, head_cy - ry * 0.58, head_cx - rx * 0.78, head_cy - ry * 0.58, head_cx - rx * 0.82, head_cy + ry * 0.35)
        ctx.close_path()
    elif hair_style == "bun":
        ctx.arc(head_cx, head_cy - ry * 1.15, rx * 0.34, 0, 6.2832)
        ctx.set_source_rgb(*hair_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.8 * s)
        ctx.stroke()
        ctx.move_to(head_cx - rx * 0.95, head_cy - ry * 0.20)
        ctx.curve_to(head_cx - rx * 0.85, head_cy - ry * 1.05, head_cx + rx * 0.85, head_cy - ry * 1.05, head_cx + rx * 0.95, head_cy - ry * 0.20)
        ctx.curve_to(head_cx + rx * 0.40, head_cy - ry * 0.60, head_cx - rx * 0.40, head_cy - ry * 0.60, head_cx - rx * 0.95, head_cy - ry * 0.20)
        ctx.close_path()
    elif hair_style == "bald_ring":
        for side in (-1.0, 1.0):
            ctx.save()
            ctx.translate(head_cx + side * rx * 0.92, head_cy - ry * 0.10)
            ctx.scale(rx * 0.16, ry * 0.34)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*hair_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(4.2 * s)
            ctx.stroke()
        ctx.restore()
        return
    else:
        ctx.restore()
        return

    ctx.set_source_rgb(*hair_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(4.8 * s)
    ctx.stroke()
    ctx.restore()


def _draw_cartoon_hand(
    ctx: cairo.Context,
    hx: float,
    hy: float,
    s: float,
    hand_kind: str,
    side_sign: float,
    outline_rgb: tuple[float, float, float],
) -> None:
    """Vẽ bàn tay hoạt hình có ngón (point_up / open_hand / relaxed) đúng phong cách tham chiếu."""
    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(side_sign * s, s)

    if hand_kind == "point_up":
        # Ngón trỏ giơ thẳng lên + 3 ngón gập + ngón cái
        ctx.move_to(-8, 12)
        ctx.curve_to(-12, 0, -10, -10, -6, -12)
        ctx.line_to(-6, -34)
        ctx.curve_to(-6, -40, 2, -40, 2, -34)
        ctx.line_to(2, -10)
        ctx.curve_to(8, -10, 14, -4, 14, 4)
        ctx.curve_to(14, 14, 4, 18, -8, 12)
        ctx.close_path()
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        # Đường ngón tay gập & ngón cái
        ctx.move_to(2, -8)
        ctx.curve_to(9, -6, 9, 2, 2, 2)
        ctx.move_to(2, 2)
        ctx.curve_to(9, 3, 8, 10, 1, 10)
        ctx.stroke()
    elif hand_kind == "open_hand":
        # Bàn tay mở khum 4 ngón + ngón cái (giống ảnh 2)
        ctx.move_to(-10, 12)
        ctx.curve_to(-14, 2, -15, -10, -11, -14)
        ctx.curve_to(-8, -16, -6, -10, -6, -4)
        ctx.line_to(-5, -24)
        ctx.curve_to(-4, -29, 1, -29, 2, -23)
        ctx.line_to(4, -26)
        ctx.curve_to(5, -31, 10, -30, 10, -24)
        ctx.line_to(12, -22)
        ctx.curve_to(14, -26, 18, -24, 16, -16)
        ctx.curve_to(15, -2, 10, 16, -10, 12)
        ctx.close_path()
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        # Nét chia ngón
        ctx.set_line_width(3.0)
        ctx.move_to(2, -20)
        ctx.line_to(1, -4)
        ctx.move_to(9, -18)
        ctx.line_to(7, -2)
        ctx.stroke()
    else:
        # Bàn tay thả lỏng / nắm hờ có ngón cái và 2 nếp ngón
        ctx.move_to(-9, -11)
        ctx.curve_to(-14, -6, -14, 8, -8, 13)
        ctx.curve_to(2, 17, 13, 12, 13, 2)
        ctx.curve_to(13, -8, 4, -14, -9, -11)
        ctx.close_path()
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        ctx.set_line_width(3.0)
        ctx.move_to(3, -4)
        ctx.line_to(9, -2)
        ctx.move_to(3, 4)
        ctx.line_to(9, 5)
        ctx.stroke()

    ctx.restore()


def draw_npc_character(
    *,
    char_id: str,
    pose: str = "static",
    expression: str = "neutral",
    t: float = 0.0,
    scale: float = 1.0,
    facing: str = "front",
    distance_px: float = 0.0,
    scene_u: float = 0.0,
    speaking: bool = False,
    mouth_open_override: float | None = None,
    idle_config: dict[str, Any] | None = None,
    joint_overrides: dict[str, float] | None = None,
    npc_config: dict[str, Any] | None = None,
    shirt_color_override: str | None = None,
) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
    """Vẽ NPC phong cách hoạt hình biểu cảm (mắt tròng trắng + mí + bàn tay có ngón)."""
    preset = NPC_PRESETS.get(char_id, {})
    cfg = {**preset, **(npc_config or {})}

    expressions = _load_json("expressions.json")
    poses = _load_json("poses.json")

    hair_style = str(cfg.get("hair_style", "spiky_crop"))
    hair_rgb = _hex_to_rgb01(str(cfg.get("hair_color", "#7c4d2b")))
    shirt_rgb = _hex_to_rgb01(str(shirt_color_override or cfg.get("shirt_color", "#64748b")))
    iris_rgb = _hex_to_rgb01(str(cfg.get("iris_color", "#0284c7")))
    skin_rgb = (1.0, 1.0, 1.0)
    outline_rgb = (0.07, 0.07, 0.07)
    shoe_rgb = (0.16, 0.16, 0.16)
    has_glasses = bool(cfg.get("glasses", False))
    has_cheeks = bool(cfg.get("cheeks", False))
    height_scale = float(cfg.get("height_scale", 1.0))

    icfg = idle_config or {}
    is_static = (pose == "static") or (icfg.get("idle_enabled") is False)
    blink_enabled = bool(icfg.get("blink_enabled", True)) and not is_static
    blink_interval = float(icfg.get("blink_interval", 3.9))

    ang = dict(poses.get(pose, poses.get("idle", {})))
    if pose == "walking":
        phase = (distance_px / max(40.0, 95.0 * scale)) * math.pi if distance_px > 1.0 else (2.0 * math.pi * 1.35 * t)
        s_val = math.sin(phase)
        ang["l_leg"] = 24.0 * s_val
        ang["r_leg"] = -24.0 * s_val
        ang["l_arm"] = -24.0 * s_val + 18.0
        ang["r_arm"] = 24.0 * s_val - 18.0
    elif pose == "running":
        phase = 2.0 * math.pi * 2.35 * t
        s_val = math.sin(phase)
        ang["l_leg"] = 38.0 * s_val
        ang["r_leg"] = -38.0 * s_val
        ang["l_arm"] = -42.0 * s_val + 20.0
        ang["r_arm"] = 42.0 * s_val - 20.0
    elif pose == "hand_waving" and not is_static:
        ang["r_elbow"] = -35.0 + math.sin(2.0 * math.pi * 2.2 * t) * 22.0

    if joint_overrides:
        ang.update(joint_overrides)

    s = (config.CHARACTER_BASE_HEIGHT * scale * height_scale) / 380.0
    w = max(220, int(round(400 * s)))
    h = max(260, int(round(420 * s)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    cx = w * 0.5
    ground_y = h * 0.89
    is_sitting = bool(ang.get("sit", False))
    hip_y = ground_y - (50.0 * s if is_sitting else 104.0 * s)
    if pose == "jumping":
        u_j = scene_u if 0.0 < scene_u < 1.0 else 0.5
        hip_y -= max(0.0, 4.0 * u_j * (1.0 - u_j)) * 86.0 * s

    hip_x = cx
    torso_len = 80.0 * s
    torso_rad = math.radians(float(ang.get("torso", 0.0)))
    neck_x = hip_x + torso_len * math.sin(torso_rad)
    neck_y = hip_y - torso_len * math.cos(torso_rad)

    # 1. Bóng dưới chân
    ctx.save()
    ctx.translate(cx, ground_y + 4 * s)
    ctx.scale(92 * s, 11 * s)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgba(0.6, 0.6, 0.6, 0.25)
    ctx.fill()

    # 2. Chân stickman + giày đơn giản
    leg_len = 44.0 * s
    l_hip = (hip_x - 23 * s, hip_y)
    r_hip = (hip_x + 23 * s, hip_y)

    def _draw_leg(origin: tuple[float, float], upper_deg: float, knee_deg: float, side_dir: float) -> tuple[float, float]:
        r1 = math.radians(upper_deg)
        kx = origin[0] + leg_len * math.sin(r1)
        ky = origin[1] + leg_len * math.cos(r1)
        r2 = math.radians(upper_deg + knee_deg)
        fx = kx + leg_len * math.sin(r2)
        fy = ky + leg_len * math.cos(r2)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(11.5 * s)
        ctx.move_to(*origin)
        ctx.line_to(kx, ky)
        ctx.line_to(fx, fy)
        ctx.stroke()

        ctx.save()
        ctx.translate(fx + side_dir * 4 * s, fy + 5 * s)
        ctx.scale(17 * s, 9 * s)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*shoe_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.2 * s)
        ctx.stroke()
        return (fx, fy + 9 * s)

    l_foot_pt = _draw_leg(l_hip, float(ang.get("l_leg", 8)), float(ang.get("l_knee", 0)), -1.0 if facing != "right" else 1.0)
    r_foot_pt = _draw_leg(r_hip, float(ang.get("r_leg", -8)), float(ang.get("r_knee", 0)), 1.0 if facing != "left" else -1.0)

    # 3. Áo đơn giản của NPC (vẽ trước tay)
    ctx.save()
    ctx.translate(neck_x, neck_y)
    ctx.rotate(torso_rad)
    ctx.scale(s, s)
    ctx.move_to(-35, 0)
    ctx.line_to(-52, 22)
    ctx.line_to(-41, 36)
    ctx.line_to(-34, 30)
    ctx.line_to(-42, 82)
    ctx.line_to(42, 82)
    ctx.line_to(34, 30)
    ctx.line_to(41, 36)
    ctx.line_to(52, 22)
    ctx.line_to(35, 0)
    ctx.close_path()
    ctx.set_source_rgb(*shirt_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(4.8)
    ctx.stroke()
    ctx.restore()

    # 4. Tay stickman + Bàn tay có ngón hoạt hình
    upper_arm = 36.0 * s
    fore_arm = 36.0 * s
    l_sh = (neck_x - 42 * s, neck_y + 24 * s)
    r_sh = (neck_x + 42 * s, neck_y + 24 * s)

    def _draw_arm(sh: tuple[float, float], a_deg: float, e_deg: float, hand_kind: str, side_sign: float) -> tuple[float, float]:
        r1 = math.radians(a_deg)
        ex = sh[0] + upper_arm * math.sin(r1)
        ey = sh[1] + upper_arm * math.cos(r1)
        r2 = math.radians(a_deg + e_deg)
        hx = ex + fore_arm * math.sin(r2)
        hy = ey + fore_arm * math.cos(r2)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(11.0 * s)
        ctx.move_to(*sh)
        ctx.line_to(ex, ey)
        ctx.line_to(hx, hy)
        ctx.stroke()
        _draw_cartoon_hand(ctx, hx, hy, s, hand_kind, side_sign, outline_rgb)
        return (hx, hy)

    r_hand_kind = "point_up" if pose in ("pointing", "thinking", "observing") else ("open_hand" if pose in ("hand_waving", "shrugging", "celebrating") else "relaxed")
    l_hand_kind = "open_hand" if pose in ("shrugging", "celebrating") else "relaxed"
    l_hand_pt = _draw_arm(l_sh, float(ang.get("l_arm", -42)), float(ang.get("l_elbow", 78)), l_hand_kind, -1.0)
    r_hand_pt = _draw_arm(r_sh, float(ang.get("r_arm", 42)), float(ang.get("r_elbow", -78)), r_hand_kind, 1.0)

    # 5. Đầu tròn trắng có bóng nhẹ 1 bên
    head_cx = neck_x
    head_cy = neck_y - 62 * s
    rx = 76 * s
    ry = 72 * s

    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()

    # Bóng xám nhẹ ở rìa trái dưới mặt
    ctx.save()
    ctx.clip()
    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.scale(rx, ry)
    ctx.arc(-0.22, -0.14, 1.05, 0, 6.2832)
    ctx.rectangle(-1.4, -1.4, 2.8, 2.8)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.restore()
    ctx.set_source_rgba(0.84, 0.86, 0.90, 0.75)
    ctx.fill()
    ctx.restore()

    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(4.8 * s)
    ctx.stroke()

    _draw_npc_hair(ctx, head_cx, head_cy, rx, ry, s, hair_style, hair_rgb, outline_rgb, facing)

    # 6. Khuôn mặt hoạt hình biểu cảm (mắt tròn trắng + tròng màu + mí + miệng lưỡi)
    if facing != "back":
        ep = expressions.get(expression, expressions.get("neutral", {}))
        view_shift = 12.0 * s if facing == "right" else (-12.0 * s if facing == "left" else (7.0 * s if facing == "three_quarter" else 0.0))

        is_blinking = False
        if blink_enabled:
            b_cycle = t % max(0.5, blink_interval)
            is_blinking = b_cycle >= max(0.0, blink_interval - 0.14)

        eye_rx = 16.5 * s
        eye_ry = 18.0 * s
        brow_y = float(ep.get("brow_y", 0.0)) * s
        brow_tilt = float(ep.get("brow_tilt", 0.0))

        # Độ che mí trên theo biểu cảm (smug/confident/bored/tired có mí trên hạ xuống giống ảnh tham chiếu)
        lid_drop = 0.0
        if expression in ("confident", "skeptical"):
            lid_drop = 0.42
        elif expression in ("tired", "bored"):
            lid_drop = 0.55
        elif expression in ("sleepy", "relaxed"):
            lid_drop = 0.78
        elif expression in ("angry",):
            lid_drop = 0.30

        pupil_dx = float(ep.get("eye_dx", 0.0)) * s + (view_shift * 0.25)
        pupil_dy = float(ep.get("eye_dy", 0.0)) * s

        for side in (-1.0, 1.0):
            ex = head_cx + view_shift + side * 27 * s
            ey = head_cy + 2 * s

            if is_blinking:
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(4.2 * s)
                ctx.move_to(ex - eye_rx * 0.7, ey)
                ctx.line_to(ex + eye_rx * 0.7, ey)
                ctx.stroke()
                continue

            # Tròng trắng
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(eye_rx, eye_ry)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill_preserve()

            # Con ngươi màu + đồng tử đen + đốm sáng bên trong clip mắt
            ctx.save()
            ctx.clip()
            px = ex + pupil_dx
            py = ey + pupil_dy
            ctx.arc(px, py, 7.6 * s, 0, 6.2832)
            ctx.set_source_rgb(*iris_rgb)
            ctx.fill()
            ctx.arc(px, py, 4.2 * s, 0, 6.2832)
            ctx.set_source_rgb(*outline_rgb)
            ctx.fill()
            ctx.arc(px - 2.3 * s, py - 2.3 * s, 1.9 * s, 0, 6.2832)
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill()

            # Mí mắt trên (khi half-lidded)
            if lid_drop > 0.05:
                lid_y = ey - eye_ry + (eye_ry * 2.0 * lid_drop)
                ctx.rectangle(ex - eye_rx - 4, ey - eye_ry - 4, eye_rx * 2 + 8, lid_y - (ey - eye_ry) + 4)
                ctx.set_source_rgb(*skin_rgb)
                ctx.fill()
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(3.8 * s)
                ctx.move_to(ex - eye_rx, lid_y)
                ctx.line_to(ex + eye_rx, lid_y)
                ctx.stroke()
            ctx.restore()

            # Viền ngoài mắt
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(eye_rx, eye_ry)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(3.8 * s)
            ctx.stroke()

            if has_glasses:
                ctx.save()
                ctx.translate(ex, ey)
                ctx.scale(eye_rx * 1.15, eye_ry * 1.15)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(3.0 * s)
                ctx.stroke()

        # Lông mày biểu cảm
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.5 * s)
        for side in (-1.0, 1.0):
            bx = head_cx + view_shift + side * 27 * s
            by = head_cy - 23 * s + brow_y
            tilt_rad = math.radians(brow_tilt * side)
            dx = 13 * s * math.cos(tilt_rad)
            dy = 13 * s * math.sin(tilt_rad)
            ctx.move_to(bx - dx, by - dy)
            ctx.curve_to(bx, by - 7 * s, bx + dx * 0.5, by + dy * 0.5 - 3 * s, bx + dx, by + dy)
            ctx.stroke()

        # Miệng biểu cảm (có khoang miệng tối + lưỡi đỏ khi há to)
        mx = head_cx + view_shift
        my = head_cy + 35 * s
        mouth_kind = ep.get("mouth", "smile_gentle")
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.2 * s)
        if mouth_kind in ("smile_gentle", "smile_wide"):
            w_m = 16 * s if mouth_kind == "smile_wide" else 13 * s
            ctx.move_to(mx - w_m, my)
            ctx.curve_to(mx - w_m * 0.3, my + 12 * s, mx + w_m * 0.3, my + 12 * s, mx + w_m, my)
            ctx.stroke()
        elif mouth_kind in ("open_o", "open_wide_o", "laugh_open", "wavy_open"):
            rx_m = 16 * s if mouth_kind in ("open_wide_o", "laugh_open") else 10 * s
            ry_m = 14 * s if mouth_kind in ("open_wide_o", "laugh_open") else 10 * s
            ctx.save()
            ctx.translate(mx, my + 4 * s)
            ctx.scale(rx_m, ry_m)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(0.24, 0.05, 0.05)
            ctx.fill_preserve()
            # Lưỡi hồng bên trong
            ctx.save()
            ctx.clip()
            ctx.save()
            ctx.translate(mx + 2 * s, my + 12 * s)
            ctx.scale(rx_m * 0.65, ry_m * 0.5)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(0.92, 0.42, 0.42)
            ctx.fill()
            ctx.restore()
            ctx.save()
            ctx.translate(mx, my + 4 * s)
            ctx.scale(rx_m, ry_m)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*outline_rgb)
            ctx.stroke()
        elif mouth_kind == "smirk":
            ctx.move_to(mx - 12 * s, my + 2 * s)
            ctx.curve_to(mx, my + 6 * s, mx + 12 * s, my + 2 * s, mx + 18 * s, my - 6 * s)
            ctx.stroke()
        elif mouth_kind in ("frown", "frown_small", "frown_firm"):
            ctx.move_to(mx - 12 * s, my + 7 * s)
            ctx.curve_to(mx - 4 * s, my - 5 * s, mx + 4 * s, my - 5 * s, mx + 12 * s, my + 7 * s)
            ctx.stroke()
        else:
            ctx.move_to(mx - 10 * s, my + 2 * s)
            ctx.line_to(mx + 10 * s, my + 2 * s)
            ctx.stroke()

    anchors = {
        "l_hand": l_hand_pt,
        "r_hand": r_hand_pt,
        "head": (head_cx, head_cy),
        "hip": (hip_x, hip_y),
        "torso": (neck_x, (neck_y + hip_y) * 0.5),
        "l_foot": l_foot_pt,
        "r_foot": r_foot_pt,
        "foot": ((l_foot_pt[0] + r_foot_pt[0]) * 0.5, max(l_foot_pt[1], r_foot_pt[1])),
    }
    return style_lib.surface_to_pil(surf), anchors
