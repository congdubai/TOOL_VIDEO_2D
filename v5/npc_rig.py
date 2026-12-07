"""Rig vector riêng cho NPC (Supporting Characters) — tách biệt hoàn toàn với HERO main_character."""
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
        "hair_style": "short_crop",
        "hair_color": "#4b3621",
        "shirt_color": "#0f766e",
        "glasses": False,
        "cheeks": False,
        "height_scale": 1.0,
    },
    "npc_adult_female_01": {
        "age_group": "adult",
        "hair_style": "bob",
        "hair_color": "#6b3e26",
        "shirt_color": "#e11d48",
        "glasses": False,
        "cheeks": False,
        "height_scale": 0.96,
    },
    "npc_child_01": {
        "age_group": "child",
        "hair_style": "parted",
        "hair_color": "#7c4d2b",
        "shirt_color": "#eab308",
        "glasses": False,
        "cheeks": False,
        "height_scale": 0.78,
    },
    "npc_elderly_01": {
        "age_group": "elderly",
        "hair_style": "bald_ring",
        "hair_color": "#cbd5e1",
        "shirt_color": "#65a30d",
        "glasses": True,
        "cheeks": False,
        "height_scale": 0.94,
    },
    "npc_commuter": {
        "age_group": "adult",
        "hair_style": "none",
        "hair_color": "#374151",
        "shirt_color": "#64748b",
        "glasses": False,
        "cheeks": False,
        "height_scale": 1.0,
    },
    "npc_student": {
        "age_group": "adult",
        "hair_style": "bun",
        "hair_color": "#3f2e21",
        "shirt_color": "#10b981",
        "glasses": True,
        "cheeks": False,
        "height_scale": 0.95,
    },
    "npc_friend": {
        "age_group": "adult",
        "hair_style": "parted",
        "hair_color": "#5c4033",
        "shirt_color": "#d97706",
        "glasses": False,
        "cheeks": False,
        "height_scale": 0.98,
    },
    "npc_doctor": {
        "age_group": "adult",
        "hair_style": "short_crop",
        "hair_color": "#1f2937",
        "shirt_color": "#e2e8f0",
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
    """Vẽ các kiểu tóc đơn giản cho NPC (KHÔNG dùng mái tóc đặc trưng của HERO)."""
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
    if hair_style == "short_crop":
        ctx.move_to(head_cx - rx * 0.95, head_cy - ry * 0.25)
        ctx.curve_to(head_cx - rx * 0.85, head_cy - ry * 1.12, head_cx + rx * 0.85, head_cy - ry * 1.12, head_cx + rx * 0.95, head_cy - ry * 0.25)
        ctx.curve_to(head_cx + rx * 0.45, head_cy - ry * 0.62, head_cx - rx * 0.45, head_cy - ry * 0.62, head_cx - rx * 0.95, head_cy - ry * 0.25)
        ctx.close_path()
    elif hair_style == "parted":
        ctx.move_to(head_cx - rx * 0.96, head_cy - ry * 0.15)
        ctx.curve_to(head_cx - rx * 0.88, head_cy - ry * 1.15, head_cx + rx * 0.88, head_cy - ry * 1.15, head_cx + rx * 0.96, head_cy - ry * 0.15)
        ctx.line_to(head_cx + rx * 0.20, head_cy - ry * 0.65)
        ctx.line_to(head_cx, head_cy - ry * 0.40)
        ctx.line_to(head_cx - rx * 0.25, head_cy - ry * 0.65)
        ctx.close_path()
    elif hair_style == "bob":
        ctx.move_to(head_cx - rx * 1.05, head_cy + ry * 0.55)
        ctx.curve_to(head_cx - rx * 1.12, head_cy - ry * 1.15, head_cx + rx * 1.12, head_cy - ry * 1.15, head_cx + rx * 1.05, head_cy + ry * 0.55)
        ctx.line_to(head_cx + rx * 0.82, head_cy + ry * 0.35)
        ctx.curve_to(head_cx + rx * 0.78, head_cy - ry * 0.58, head_cx - rx * 0.78, head_cy - ry * 0.58, head_cx - rx * 0.82, head_cy + ry * 0.35)
        ctx.close_path()
    elif hair_style == "bun":
        # Búi tóc trên đỉnh đầu + tóc ôm gọn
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
        # Hai bên thái dương cho người cao tuổi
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
    """Vẽ NPC phong cách Chibi-Stickman tối giản, giữ nguyên skeleton/anti-jitter nhưng ngoại hình tách biệt khỏi HERO."""
    preset = NPC_PRESETS.get(char_id, {})
    cfg = {**preset, **(npc_config or {})}

    expressions = _load_json("expressions.json")
    poses = _load_json("poses.json")

    hair_style = str(cfg.get("hair_style", "none"))
    hair_rgb = _hex_to_rgb01(str(cfg.get("hair_color", "#4b3621")))
    shirt_rgb = _hex_to_rgb01(str(shirt_color_override or cfg.get("shirt_color", "#64748b")))
    skin_rgb = (1.0, 1.0, 1.0)
    outline_rgb = (0.07, 0.07, 0.07)
    shoe_rgb = (0.16, 0.16, 0.16)
    has_glasses = bool(cfg.get("glasses", False))
    has_cheeks = bool(cfg.get("cheeks", False))  # Mặc định KHÔNG có má hồng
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

    # 2. Chân stickman + giày đơn giản (không đế trắng đặc trưng của HERO)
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

    # 3. Thân áo đơn giản của NPC (vẽ trước tay để không che cánh tay)
    ctx.save()
    ctx.translate(neck_x, neck_y)
    ctx.rotate(torso_rad)
    ctx.scale(s, s)
    ctx.move_to(-35, 0)
    ctx.line_to(-58, 22)
    ctx.line_to(-45, 38)
    ctx.line_to(-34, 30)
    ctx.line_to(-42, 82)
    ctx.line_to(42, 82)
    ctx.line_to(34, 30)
    ctx.line_to(45, 38)
    ctx.line_to(58, 22)
    ctx.line_to(35, 0)
    ctx.close_path()
    ctx.set_source_rgb(*shirt_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(4.8)
    ctx.stroke()
    ctx.restore()

    # 4. Tay stickman + bàn tay tròn (vẽ sau áo, hướng ra ngoài)
    upper_arm = 36.0 * s
    fore_arm = 36.0 * s
    l_sh = (neck_x - 46 * s, neck_y + 26 * s)
    r_sh = (neck_x + 46 * s, neck_y + 26 * s)

    def _draw_arm(sh: tuple[float, float], a_deg: float, e_deg: float) -> tuple[float, float]:
        r1 = math.radians(a_deg)
        ex = sh[0] + upper_arm * math.sin(r1)
        ey = sh[1] + upper_arm * math.cos(r1)
        r2 = math.radians(a_deg + e_deg)
        hx = ex + fore_arm * math.sin(r2)
        hy = ey + fore_arm * math.cos(r2)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(11.5 * s)
        ctx.move_to(*sh)
        ctx.line_to(ex, ey)
        ctx.line_to(hx, hy)
        ctx.stroke()

        ctx.save()
        ctx.translate(hx, hy)
        ctx.scale(12 * s, 13 * s)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.5 * s)
        ctx.stroke()
        return (hx, hy)

    l_hand_pt = _draw_arm(l_sh, float(ang.get("l_arm", -42)), float(ang.get("l_elbow", 78)))
    r_hand_pt = _draw_arm(r_sh, float(ang.get("r_arm", 42)), float(ang.get("r_elbow", -78)))

    # 5. Đầu tròn trắng tối giản (tỷ lệ nhỏ hơn HERO nhẹ để HERO nổi bật)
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
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(4.8 * s)
    ctx.stroke()

    _draw_npc_hair(ctx, head_cx, head_cy, rx, ry, s, hair_style, hair_rgb, outline_rgb, facing)

    # 6. Khuôn mặt tối giản (không má hồng mặc định)
    if facing != "back":
        ep = expressions.get(expression, expressions.get("neutral", {}))
        view_shift = 12.0 * s if facing == "right" else (-12.0 * s if facing == "left" else (7.0 * s if facing == "three_quarter" else 0.0))

        is_blinking = False
        if blink_enabled:
            b_cycle = t % max(0.5, blink_interval)
            is_blinking = b_cycle >= max(0.0, blink_interval - 0.14)

        eye_r = 6.2 * s
        eye_ry = (1.3 if is_blinking else max(2.2, float(ep.get("eye_ry", 11.0)) * 0.65)) * s

        if has_cheeks:
            for side in (-1.0, 1.0):
                ctx.save()
                ctx.translate(head_cx + view_shift + side * 44 * s, head_cy + 20 * s)
                ctx.scale(8 * s, 4.5 * s)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgba(0.96, 0.69, 0.72, 0.7)
                ctx.fill()

        for side in (-1.0, 1.0):
            ex = head_cx + view_shift + side * 28 * s
            ey = head_cy + 4 * s
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(eye_r, eye_ry)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*outline_rgb)
            ctx.fill()

            if has_glasses:
                ctx.save()
                ctx.translate(ex, ey)
                ctx.scale(15 * s, 13 * s)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(3.2 * s)
                ctx.stroke()

        if has_glasses:
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(3.2 * s)
            ctx.move_to(head_cx + view_shift - 13 * s, head_cy + 4 * s)
            ctx.line_to(head_cx + view_shift + 13 * s, head_cy + 4 * s)
            ctx.stroke()

        mx = head_cx + view_shift
        my = head_cy + 28 * s
        mouth_kind = ep.get("mouth", "smile_gentle")
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.4 * s)
        if mouth_kind in ("smile_gentle", "smile_wide"):
            ctx.move_to(mx - 11 * s, my)
            ctx.curve_to(mx - 4 * s, my + 10 * s, mx + 4 * s, my + 10 * s, mx + 11 * s, my)
            ctx.stroke()
        elif mouth_kind in ("frown", "frown_small", "frown_firm"):
            ctx.move_to(mx - 10 * s, my + 6 * s)
            ctx.curve_to(mx - 3 * s, my - 4 * s, mx + 3 * s, my - 4 * s, mx + 10 * s, my + 6 * s)
            ctx.stroke()
        elif mouth_kind in ("open_o", "open_wide_o", "small_o"):
            ctx.save()
            ctx.translate(mx, my + 3 * s)
            ctx.scale(7 * s, 8 * s)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.fill()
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

