"""Rig vector chính thức của Main Character (Chibi + Stickman theo ảnh tham chiếu & download.svg)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import cairo
from PIL import Image

import config
import style as style_lib

_CHAR_DIR = config.ASSETS_DIR / "characters" / "main_character"


def _load_json(name: str) -> dict[str, Any]:
    p = _CHAR_DIR / name
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def _hex_to_rgb01(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _draw_main_hair(ctx: cairo.Context, cx: float, cy: float, s: float, hair_rgb: tuple[float, float, float], hi_rgb: tuple[float, float, float], outline_rgb: tuple[float, float, float], view: str) -> None:
    """Vẽ mái tóc đen hơi rối vuốt lệch đúng chuẩn ảnh tham chiếu (hỗ trợ 5 góc nhìn)."""
    ctx.save()
    ctx.translate(cx, cy)
    if view == "left":
        ctx.scale(-s, s)
    else:
        ctx.scale(s, s)

    if view == "back":
        # Góc nhìn sau lưng: tóc che phủ toàn bộ phía sau đầu
        ctx.move_to(-88, 12)
        ctx.curve_to(-98, -75, -45, -118, 0, -116)
        ctx.curve_to(50, -118, 98, -75, 88, 12)
        ctx.curve_to(78, 86, -78, 86, -88, 12)
        ctx.close_path()
        ctx.set_source_rgb(*hair_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(6.0)
        ctx.stroke()
        ctx.restore()
        return

    # Tọa độ chuẩn quy về tâm đầu (180, 126) trong viewBox 360x410
    ctx.move_to(-85, 11)
    ctx.curve_to(-101, -11, -89, -39, -89, -39)
    ctx.line_to(-102, -32)
    ctx.curve_to(-108, -52, -81, -69, -81, -69)
    ctx.curve_to(-98, -78, -91, -97, -91, -97)
    ctx.curve_to(-75, -76, -55, -92, -55, -92)
    ctx.curve_to(-17, -126, 21, -101, 21, -101)
    ctx.line_to(15, -116)
    ctx.curve_to(45, -115, 59, -84, 59, -84)
    ctx.curve_to(88, -102, 107, -62, 107, -62)
    ctx.line_to(92, -63)
    ctx.curve_to(113, -28, 87, 3, 87, 3)
    ctx.curve_to(85, -22, 60, -47, 60, -47)
    ctx.curve_to(49, -59, 43, -65, 43, -65)
    ctx.curve_to(22, -25, -15, -29, -15, -29)
    ctx.line_to(-3, -48)
    ctx.curve_to(-34, -22, -59, -37, -59, -37)
    ctx.curve_to(-71, -17, -75, 9, -75, 9)
    ctx.close_path()

    ctx.set_source_rgb(*hair_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(6.0)
    ctx.stroke()

    # Đường highlight tóc tinh tế
    ctx.set_source_rgb(*hi_rgb)
    ctx.set_line_width(4.5)
    ctx.move_to(-77, -69)
    ctx.curve_to(-47, -65, -26, -89, -26, -89)
    ctx.curve_to(4, -109, 27, -90, 27, -90)
    ctx.stroke()
    ctx.move_to(42, -86)
    ctx.curve_to(62, -78, 73, -60, 73, -60)
    ctx.stroke()
    ctx.restore()


def draw_main_character(
    *,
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
    shirt_color_override: str | None = None,
) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
    """Vẽ Main Character vector rig đầy đủ khớp nối, trả về (PIL.Image RGBA, local_anchors)."""
    char_meta = _load_json("character.json")
    expressions = _load_json("expressions.json")
    poses = _load_json("poses.json")

    colors = char_meta.get("colors", {})
    skin_rgb = _hex_to_rgb01(colors.get("skin", "#ffffff"))
    shadow_face_rgb = _hex_to_rgb01(colors.get("skin_shadow", "#dcdde5"))
    hair_rgb = _hex_to_rgb01(colors.get("hair", "#292929"))
    hair_hi_rgb = _hex_to_rgb01(colors.get("hair_highlight", "#555555"))
    outline_rgb = _hex_to_rgb01(colors.get("outline", "#111111"))
    shirt_rgb = _hex_to_rgb01(shirt_color_override or colors.get("shirt", "#355989"))
    cheek_rgb = _hex_to_rgb01(colors.get("cheeks", "#f5b0b8"))
    shoe_rgb = _hex_to_rgb01(colors.get("shoes", "#292929"))
    sole_rgb = _hex_to_rgb01(colors.get("shoe_sole", "#ffffff"))

    icfg = idle_config or {}
    is_static = (pose == "static") or (icfg.get("idle_enabled") is False)
    blink_enabled = bool(icfg.get("blink_enabled", True)) and not is_static
    blink_interval = float(icfg.get("blink_interval", 3.6))

    # Góc khớp cơ sở từ pose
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

    # Chuyển đổi quy mô theo CHARACTER_BASE_HEIGHT
    s = (config.CHARACTER_BASE_HEIGHT * scale) / 380.0
    w = max(240, int(round(420 * s)))
    h = max(280, int(round(440 * s)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    cx = w * 0.5
    ground_y = h * 0.89

    # Khóa vị trí chân tại mặt đất (trừ khi ngồi hoặc nhảy)
    is_sitting = bool(ang.get("sit", False))
    hip_y = ground_y - (52.0 * s if is_sitting else 108.0 * s)
    if pose == "jumping":
        u_j = scene_u if 0.0 < scene_u < 1.0 else 0.5
        hip_y -= max(0.0, 4.0 * u_j * (1.0 - u_j)) * 90.0 * s

    hip_x = cx
    torso_len = 84.0 * s
    torso_rad = math.radians(float(ang.get("torso", 0.0)))
    neck_x = hip_x + torso_len * math.sin(torso_rad)
    neck_y = hip_y - torso_len * math.cos(torso_rad)

    # 1. Bóng đổ dưới chân
    ctx.save()
    ctx.translate(cx, ground_y + 4 * s)
    ctx.scale(105 * s, 12 * s)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgba(0.6, 0.6, 0.6, 0.28)
    ctx.fill()

    # 2. Chân stickman + Giày đen đế trắng
    leg_len = 46.0 * s
    l_hip = (hip_x - 26 * s, hip_y)
    r_hip = (hip_x + 26 * s, hip_y)

    def _draw_leg(origin: tuple[float, float], upper_deg: float, knee_deg: float, side_dir: float) -> tuple[float, float]:
        r1 = math.radians(upper_deg)
        kx = origin[0] + leg_len * math.sin(r1)
        ky = origin[1] + leg_len * math.cos(r1)
        r2 = math.radians(upper_deg + knee_deg)
        fx = kx + leg_len * math.sin(r2)
        fy = ky + leg_len * math.cos(r2)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(13.0 * s)
        ctx.move_to(*origin)
        ctx.line_to(kx, ky)
        ctx.line_to(fx, fy)
        ctx.stroke()
        # Giày đen đế trắng
        ctx.save()
        ctx.translate(fx, fy + 6 * s)
        if side_dir < 0:
            ctx.scale(-s, s)
        else:
            ctx.scale(s, s)
        ctx.move_to(-22, -10)
        ctx.curve_to(-5, -23, 18, -10, 22, 12)
        ctx.curve_to(0, 20, -26, 12, -22, -10)
        ctx.close_path()
        ctx.set_source_rgb(*shoe_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(5.2)
        ctx.stroke()
        ctx.set_source_rgb(*sole_rgb)
        ctx.set_line_width(4.0)
        ctx.move_to(-21, 9)
        ctx.curve_to(0, 16, 19, 9, 19, 9)
        ctx.stroke()
        ctx.restore()
        return (fx, fy + 10 * s)

    l_foot_pt = _draw_leg(l_hip, float(ang.get("l_leg", 8)), float(ang.get("l_knee", 0)), -1.0 if facing == "front" else (1.0 if facing == "right" else -1.0))
    r_foot_pt = _draw_leg(r_hip, float(ang.get("r_leg", -8)), float(ang.get("r_knee", 0)), 1.0 if facing != "left" else -1.0)

    # 3. Áo phông xanh dương (#355989) vẽ trước tay để tay stickman & bàn tay nằm phía trước không bị che
    ctx.save()
    ctx.translate(neck_x, neck_y)
    ctx.rotate(torso_rad)
    ctx.scale(s, s)
    ctx.move_to(-39, 0)
    ctx.line_to(-69, 23)
    ctx.line_to(-54, 44)
    ctx.line_to(-40, 35)
    ctx.line_to(-49, 85)
    ctx.curve_to(0, 102, 49, 85, 49, 85)
    ctx.line_to(40, 35)
    ctx.line_to(54, 44)
    ctx.line_to(69, 23)
    ctx.line_to(39, 0)
    ctx.close_path()
    ctx.set_source_rgb(*shirt_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(5.5)
    ctx.stroke()
    # Cổ áo tròn
    ctx.move_to(-22, 3)
    ctx.curve_to(0, 30, 22, 3, 22, 3)
    ctx.stroke()
    ctx.restore()

    # 4. Tay stickman + Bàn tay tròn trắng (gắn từ mép tay áo hướng ra ngoài)
    upper_arm = 38.0 * s
    fore_arm = 38.0 * s
    l_sh = (neck_x - 52 * s, neck_y + 28 * s)
    r_sh = (neck_x + 52 * s, neck_y + 28 * s)

    def _draw_arm(sh: tuple[float, float], a_deg: float, e_deg: float) -> tuple[float, float]:
        r1 = math.radians(a_deg)
        ex = sh[0] + upper_arm * math.sin(r1)
        ey = sh[1] + upper_arm * math.cos(r1)
        r2 = math.radians(a_deg + e_deg)
        hx = ex + fore_arm * math.sin(r2)
        hy = ey + fore_arm * math.cos(r2)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(13.0 * s)
        ctx.move_to(*sh)
        ctx.line_to(ex, ey)
        ctx.line_to(hx, hy)
        ctx.stroke()
        # Bàn tay tròn màu trắng
        ctx.save()
        ctx.translate(hx, hy)
        ctx.scale(14 * s, 16 * s)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(5.2 * s)
        ctx.stroke()
        return (hx, hy)

    l_hand_pt = _draw_arm(l_sh, float(ang.get("l_arm", -42)), float(ang.get("l_elbow", 78)))
    r_hand_pt = _draw_arm(r_sh, float(ang.get("r_arm", 42)), float(ang.get("r_elbow", -78)))

    # 5. Đầu tròn lớn + Bóng mặt + Tóc + Biểu cảm
    head_cx = neck_x
    head_cy = neck_y - 68 * s
    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.scale(88 * s, 81 * s)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()

    # Bóng xám nhẹ góc trái dưới mặt
    ctx.save()
    ctx.clip()
    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.scale(s, s)
    ctx.move_to(-84, -6)
    ctx.curve_to(-84, 65, -6, 75, -6, 75)
    ctx.curve_to(-60, 51, -72, -16, -72, -16)
    ctx.close_path()
    ctx.set_source_rgb(*shadow_face_rgb)
    ctx.fill()
    ctx.restore()
    ctx.restore()

    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.scale(88 * s, 81 * s)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(5.5 * s)
    ctx.stroke()

    _draw_main_hair(ctx, head_cx, head_cy, s, hair_rgb, hair_hi_rgb, outline_rgb, facing)

    # 6. Khuôn mặt theo biểu cảm (ẩn khi back view)
    if facing != "back":
        ep = expressions.get(expression, expressions.get("neutral", {}))
        view_shift = 0.0
        if facing == "right":
            view_shift = 14.0 * s
        elif facing == "left":
            view_shift = -14.0 * s
        elif facing == "three_quarter":
            view_shift = 8.0 * s

        is_blinking = False
        if blink_enabled:
            b_cycle = t % max(0.5, blink_interval)
            is_blinking = b_cycle >= max(0.0, blink_interval - 0.14)

        eye_rx = float(ep.get("eye_rx", 8.0)) * s
        eye_ry = (1.5 if is_blinking else float(ep.get("eye_ry", 13.0))) * s
        eye_dx = float(ep.get("eye_dx", 0.0)) * s
        eye_dy = float(ep.get("eye_dy", 0.0)) * s
        brow_y = float(ep.get("brow_y", 0.0)) * s
        brow_tilt = float(ep.get("brow_tilt", 0.0))
        cheek_alpha = float(ep.get("cheek_alpha", 0.9))

        # Hai má hồng nhạt
        for side in (-1.0, 1.0):
            ctx.save()
            ctx.translate(head_cx + view_shift + side * 55 * s, head_cy + 25 * s)
            ctx.scale(10 * s, 6 * s)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(*cheek_rgb, cheek_alpha)
            ctx.fill()

        # Mắt elip đen
        for side in (-1.0, 1.0):
            ex = head_cx + view_shift + side * 35 * s + eye_dx
            ey = head_cy + 5 * s + eye_dy
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(eye_rx, eye_ry)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*outline_rgb)
            ctx.fill()

        # Lông mày cong
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(5.2 * s)
        for side in (-1.0, 1.0):
            bx = head_cx + view_shift + side * 36 * s
            by = head_cy - 18 * s + brow_y
            tilt_rad = math.radians(brow_tilt * side)
            dx = 12 * s * math.cos(tilt_rad)
            dy = 12 * s * math.sin(tilt_rad)
            ctx.move_to(bx - dx, by - dy)
            ctx.curve_to(bx, by - 8 * s, bx + dx * 0.5, by + dy * 0.5 - 4 * s, bx + dx, by + dy)
            ctx.stroke()

        # Miệng theo biểu cảm
        mx = head_cx + view_shift
        my = head_cy + 33 * s
        mouth_kind = ep.get("mouth", "smile_gentle")
        if mouth_open_override is not None and mouth_open_override > 0.08 and not is_static:
            mouth_kind = "talk"
        elif expression == "talking" and not is_static:
            mouth_kind = "talk"

        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(5.2 * s)
        if mouth_kind in ("smile_gentle", "smile_wide"):
            w_m = 18 * s if mouth_kind == "smile_wide" else 14 * s
            d_m = 18 * s if mouth_kind == "smile_wide" else 13 * s
            ctx.move_to(mx - w_m, my)
            ctx.curve_to(mx - w_m * 0.3, my + d_m, mx + w_m * 0.3, my + d_m, mx + w_m, my)
            ctx.stroke()
        elif mouth_kind in ("frown", "frown_small", "frown_firm"):
            w_m = 14 * s if mouth_kind != "frown_small" else 10 * s
            ctx.move_to(mx - w_m, my + 8 * s)
            ctx.curve_to(mx - w_m * 0.3, my - 6 * s, mx + w_m * 0.3, my - 6 * s, mx + w_m, my + 8 * s)
            ctx.stroke()
        elif mouth_kind in ("open_o", "open_wide_o", "small_o"):
            rx_o = (11 if mouth_kind == "open_wide_o" else (8 if mouth_kind == "open_o" else 5)) * s
            ry_o = (14 if mouth_kind == "open_wide_o" else (10 if mouth_kind == "open_o" else 6)) * s
            ctx.save()
            ctx.translate(mx, my + 4 * s)
            ctx.scale(rx_o, ry_o)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.fill()
        elif mouth_kind == "laugh_open":
            ctx.move_to(mx - 18 * s, my - 2 * s)
            ctx.line_to(mx + 18 * s, my - 2 * s)
            ctx.curve_to(mx + 14 * s, my + 20 * s, mx - 14 * s, my + 20 * s, mx - 18 * s, my - 2 * s)
            ctx.close_path()
            ctx.fill()
        elif mouth_kind == "talk":
            open_amt = mouth_open_override if mouth_open_override is not None else (0.3 + 0.6 * abs(math.sin(2.0 * math.pi * 3.8 * t)))
            ctx.save()
            ctx.translate(mx, my + 3 * s)
            ctx.scale(11 * s, max(3.0, 12 * open_amt) * s)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.fill()
        elif mouth_kind in ("wavy", "wavy_open"):
            ctx.move_to(mx - 14 * s, my + 3 * s)
            ctx.curve_to(mx - 6 * s, my - 4 * s, mx + 6 * s, my + 10 * s, mx + 14 * s, my + 3 * s)
            ctx.stroke()
        elif mouth_kind == "smirk":
            ctx.move_to(mx - 10 * s, my + 4 * s)
            ctx.curve_to(mx, my + 6 * s, mx + 10 * s, my + 2 * s, mx + 16 * s, my - 5 * s)
            ctx.stroke()
        else:
            ctx.move_to(mx - 12 * s, my + 3 * s)
            ctx.line_to(mx + 12 * s, my + 3 * s)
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
