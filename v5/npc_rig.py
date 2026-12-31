"""Rig vector riêng cho NPC (Supporting Characters) với gương mặt biểu cảm (mắt tròng trắng + mí + miệng lưỡi) và bàn tay có ngón kiểu hoạt hình."""
from __future__ import annotations

import json
import math
from typing import Any

import cairo
from PIL import Image

import character as v4_char
import config
import style as style_lib
from v5.clothing import draw_torso_with_clothing, get_body_shape, normalize_clothing_style
from v5.skeleton import SkeletonDimensions, draw_skeleton_debug_overlay, resolve_speed_multiplier, solve_skeleton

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
        "pants_color": "#334155",
        "outfit_style": "tshirt_jeans",
        "body_shape": "athletic",
        "iris_color": "#111111",
        "glasses": False,
        "cheeks": True,
        "height_scale": 1.0,
    },
    "npc_adult_female_01": {
        "age_group": "adult",
        "hair_style": "bob",
        "hair_color": "#6b3e26",
        "shirt_color": "#e11d48",
        "pants_color": "#1e293b",
        "outfit_style": "dress",
        "body_shape": "dress_a_line",
        "iris_color": "#111111",
        "glasses": False,
        "cheeks": True,
        "height_scale": 0.96,
    },
    "npc_child_01": {
        "age_group": "child",
        "hair_style": "spiky_crop",
        "hair_color": "#854d0e",
        "shirt_color": "#eab308",
        "pants_color": "#3b4d6b",
        "outfit_style": "hoodie",
        "body_shape": "child",
        "iris_color": "#111111",
        "glasses": False,
        "cheeks": True,
        "height_scale": 0.80,
    },
    "npc_elderly_01": {
        "age_group": "elderly",
        "hair_style": "bald_ring",
        "hair_color": "#cbd5e1",
        "shirt_color": "#65a30d",
        "pants_color": "#78716c",
        "outfit_style": "polo",
        "body_shape": "relaxed",
        "iris_color": "#111111",
        "glasses": True,
        "cheeks": True,
        "height_scale": 0.94,
    },
    "npc_commuter": {
        "age_group": "adult",
        "hair_style": "short_crop",
        "hair_color": "#374151",
        "shirt_color": "#3b82f6",
        "pants_color": "#1e293b",
        "outfit_style": "blazer",
        "body_shape": "standard",
        "iris_color": "#111111",
        "glasses": False,
        "cheeks": True,
        "height_scale": 1.0,
    },
    "npc_student": {
        "age_group": "adult",
        "hair_style": "bun",
        "hair_color": "#3f2e21",
        "shirt_color": "#0d9488",
        "pants_color": "#475569",
        "outfit_style": "school_uniform",
        "body_shape": "slim",
        "iris_color": "#111111",
        "glasses": True,
        "cheeks": True,
        "height_scale": 0.95,
    },
    "npc_friend": {
        "age_group": "adult",
        "hair_style": "spiky_crop",
        "hair_color": "#5c4033",
        "shirt_color": "#d97706",
        "pants_color": "#334155",
        "outfit_style": "hoodie",
        "body_shape": "standard",
        "iris_color": "#111111",
        "glasses": False,
        "cheeks": True,
        "height_scale": 0.98,
    },
    "npc_doctor": {
        "age_group": "adult",
        "hair_style": "short_crop",
        "hair_color": "#1f2937",
        "shirt_color": "#e2e8f0",
        "pants_color": "#334155",
        "outfit_style": "jacket",
        "body_shape": "standard",
        "iris_color": "#111111",
        "glasses": True,
        "cheeks": True,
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
        hs_k = str(hair_style or "short_crop").strip().lower()
        hi_rgb = (min(1.0, hair_rgb[0] + 0.16), min(1.0, hair_rgb[1] + 0.16), min(1.0, hair_rgb[2] + 0.16))
        ctx.save()
        if hs_k in ("bald",):
            ctx.restore()
            return
        if hs_k == "bald_ring":
            # Vành tóc sau gáy từ thái dương trái vòng qua gáy sang phải
            ctx.move_to(head_cx - rx * 0.96, head_cy - ry * 0.05)
            ctx.curve_to(head_cx - rx * 0.98, head_cy + ry * 0.65, head_cx + rx * 0.98, head_cy + ry * 0.65, head_cx + rx * 0.96, head_cy - ry * 0.05)
            ctx.curve_to(head_cx + rx * 0.45, head_cy + ry * 0.20, head_cx - rx * 0.45, head_cy + ry * 0.20, head_cx - rx * 0.96, head_cy - ry * 0.05)
            ctx.close_path()
            ctx.set_source_rgb(*hair_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(4.2 * s)
            ctx.stroke()
            ctx.restore()
            return
        if hs_k in ("spiky_crop", "spiky", "messy", "parted"):
            # Tóc nhọn rối phía sau có chỏm đỉnh đầu & gáy gọn hở cổ
            ctx.move_to(head_cx - rx * 0.96, head_cy + ry * 0.36)
            ctx.line_to(head_cx - rx * 1.08, head_cy - ry * 0.25)
            ctx.line_to(head_cx - rx * 0.92, head_cy - ry * 0.62)
            ctx.line_to(head_cx - rx * 0.72, head_cy - ry * 1.08)
            ctx.line_to(head_cx - rx * 0.36, head_cy - ry * 0.94)
            ctx.line_to(head_cx - rx * 0.08, head_cy - ry * 1.24)
            ctx.line_to(head_cx + rx * 0.18, head_cy - ry * 1.02)
            ctx.line_to(head_cx + rx * 0.52, head_cy - ry * 1.18)
            ctx.line_to(head_cx + rx * 0.76, head_cy - ry * 0.88)
            ctx.line_to(head_cx + rx * 1.04, head_cy - ry * 0.56)
            ctx.line_to(head_cx + rx * 1.06, head_cy - ry * 0.16)
            ctx.line_to(head_cx + rx * 0.96, head_cy + ry * 0.36)
            ctx.curve_to(head_cx + rx * 0.52, head_cy + ry * 0.68, head_cx - rx * 0.52, head_cy + ry * 0.68, head_cx - rx * 0.96, head_cy + ry * 0.36)
            ctx.close_path()
        elif hs_k == "bob":
            # Tóc bob ngang vai/gáy xòe nhẹ 2 bên, phủ kín đỉnh đầu
            ctx.move_to(head_cx - rx * 1.08, head_cy + ry * 0.86)
            ctx.curve_to(head_cx - rx * 1.24, head_cy - ry * 1.72, head_cx + rx * 1.24, head_cy - ry * 1.72, head_cx + rx * 1.08, head_cy + ry * 0.86)
            ctx.curve_to(head_cx + rx * 0.62, head_cy + ry * 1.02, head_cx - rx * 0.62, head_cy + ry * 1.02, head_cx - rx * 1.08, head_cy + ry * 0.86)
            ctx.close_path()
        elif hs_k in ("long", "long_wavy"):
            # Tóc dài qua vai rủ sau lưng, phủ kín đỉnh đầu
            ctx.move_to(head_cx - rx * 1.08, head_cy + ry * 1.38)
            ctx.curve_to(head_cx - rx * 1.24, head_cy - ry * 1.88, head_cx + rx * 1.24, head_cy - ry * 1.88, head_cx + rx * 1.08, head_cy + ry * 1.38)
            ctx.curve_to(head_cx + rx * 0.55, head_cy + ry * 1.56, head_cx + rx * 0.15, head_cy + ry * 1.32, head_cx, head_cy + ry * 1.48)
            ctx.curve_to(head_cx - rx * 0.15, head_cy + ry * 1.32, head_cx - rx * 0.55, head_cy + ry * 1.56, head_cx - rx * 1.08, head_cy + ry * 1.38)
            ctx.close_path()
        elif hs_k == "curly":
            # Tóc xoăn xù nhiều lọn bo tròn quanh đầu
            for ang_i in range(10):
                ang = -3.1416 * 0.15 - (3.1416 * 1.30) * (ang_i / 9.0)
                bx = head_cx + rx * 0.82 * math.cos(ang)
                by = head_cy + ry * 0.80 * math.sin(ang)
                ctx.new_sub_path()
                ctx.arc(bx, by, rx * 0.36, 0, 6.2832)
            ctx.new_sub_path()
            ctx.arc(head_cx, head_cy - ry * 0.08, rx * 0.92, 0, 6.2832)
        elif hs_k == "ponytail":
            # Tóc cột đuôi ngựa phía sau + dây buộc tóc nổi bật
            ctx.move_to(head_cx - rx * 1.02, head_cy + ry * 0.44)
            ctx.curve_to(head_cx - rx * 1.18, head_cy - ry * 1.62, head_cx + rx * 1.18, head_cy - ry * 1.62, head_cx + rx * 1.02, head_cy + ry * 0.44)
            ctx.curve_to(head_cx + rx * 0.55, head_cy + ry * 0.72, head_cx - rx * 0.55, head_cy + ry * 0.72, head_cx - rx * 1.02, head_cy + ry * 0.44)
            ctx.close_path()
            ctx.set_source_rgb(*hair_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(4.6 * s)
            ctx.stroke()
            # Đuôi tóc rủ xuống lưng
            ctx.move_to(head_cx - rx * 0.16, head_cy + ry * 0.25)
            ctx.curve_to(head_cx - rx * 0.46, head_cy + ry * 0.82, head_cx - rx * 0.36, head_cy + ry * 1.34, head_cx, head_cy + ry * 1.52)
            ctx.curve_to(head_cx + rx * 0.36, head_cy + ry * 1.34, head_cx + rx * 0.46, head_cy + ry * 0.82, head_cx + rx * 0.16, head_cy + ry * 0.25)
            ctx.close_path()
            ctx.set_source_rgb(*hair_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(4.2 * s)
            ctx.stroke()
            # Dây buộc tóc
            ctx.arc(head_cx, head_cy + ry * 0.26, rx * 0.18, 0, 6.2832)
            ctx.set_source_rgb(0.88, 0.34, 0.38)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(3.0 * s)
            ctx.stroke()
            ctx.restore()
            return
        elif hs_k == "bun":
            # Tóc búi đỉnh đầu + gáy gọn hở cổ
            ctx.arc(head_cx, head_cy - ry * 1.22, rx * 0.36, 0, 6.2832)
            ctx.set_source_rgb(*hair_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(4.6 * s)
            ctx.stroke()
            ctx.move_to(head_cx - rx * 1.02, head_cy + ry * 0.42)
            ctx.curve_to(head_cx - rx * 1.18, head_cy - ry * 1.62, head_cx + rx * 1.18, head_cy - ry * 1.62, head_cx + rx * 1.02, head_cy + ry * 0.42)
            ctx.curve_to(head_cx + rx * 0.55, head_cy + ry * 0.68, head_cx - rx * 0.55, head_cy + ry * 0.68, head_cx - rx * 1.02, head_cy + ry * 0.42)
            ctx.close_path()
        else:
            # short_crop / side_part mặc định: tóc ngắn bo tròn cắt gọn sau gáy để lộ rõ cổ
            ctx.move_to(head_cx - rx * 1.02, head_cy + ry * 0.34)
            ctx.curve_to(head_cx - rx * 1.18, head_cy - ry * 1.58, head_cx + rx * 1.18, head_cy - ry * 1.58, head_cx + rx * 1.02, head_cy + ry * 0.34)
            ctx.curve_to(head_cx + rx * 0.52, head_cy + ry * 0.56, head_cx - rx * 0.52, head_cy + ry * 0.56, head_cx - rx * 1.02, head_cy + ry * 0.34)
            ctx.close_path()

        ctx.set_source_rgb(*hair_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.6 * s)
        ctx.stroke()
        # Vệt highlight cong phía sau đầu giúp nổi khối
        ctx.set_source_rgb(*hi_rgb)
        ctx.set_line_width(3.4 * s)
        ctx.move_to(head_cx - rx * 0.54, head_cy - ry * 0.48)
        ctx.curve_to(head_cx - rx * 0.16, head_cy - ry * 0.72, head_cx + rx * 0.24, head_cy - ry * 0.72, head_cx + rx * 0.54, head_cy - ry * 0.46)
        ctx.stroke()
        ctx.restore()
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
        ctx.move_to(head_cx - rx * 1.00, head_cy - ry * 0.18)
        ctx.curve_to(head_cx - rx * 1.02, head_cy - ry * 1.38, head_cx + rx * 1.02, head_cy - ry * 1.38, head_cx + rx * 1.00, head_cy - ry * 0.18)
        ctx.curve_to(head_cx + rx * 0.45, head_cy - ry * 0.58, head_cx - rx * 0.45, head_cy - ry * 0.58, head_cx - rx * 1.00, head_cy - ry * 0.18)
        ctx.close_path()
    elif hair_style in ("long_wavy", "long"):
        # Female long wavy hair: flowing locks past shoulders + soft parted bangs framing face
        ctx.move_to(head_cx - rx * 1.12, head_cy + ry * 1.38)
        ctx.curve_to(head_cx - rx * 1.24, head_cy + ry * 0.45, head_cx - rx * 1.26, head_cy - ry * 1.48, head_cx, head_cy - ry * 1.46)
        ctx.curve_to(head_cx + rx * 1.26, head_cy - ry * 1.48, head_cx + rx * 1.24, head_cy + ry * 0.45, head_cx + rx * 1.12, head_cy + ry * 1.38)
        ctx.curve_to(head_cx + rx * 0.92, head_cy + ry * 1.22, head_cx + rx * 0.86, head_cy + ry * 0.78, head_cx + rx * 0.84, head_cy + ry * 0.28)
        ctx.curve_to(head_cx + rx * 0.78, head_cy - ry * 0.52, head_cx + rx * 0.26, head_cy - ry * 0.68, head_cx - rx * 0.06, head_cy - ry * 0.48)
        ctx.curve_to(head_cx - rx * 0.46, head_cy - ry * 0.66, head_cx - rx * 0.80, head_cy - ry * 0.42, head_cx - rx * 0.84, head_cy + ry * 0.28)
        ctx.curve_to(head_cx - rx * 0.86, head_cy + ry * 0.78, head_cx - rx * 0.92, head_cy + ry * 1.22, head_cx - rx * 1.12, head_cy + ry * 1.38)
        ctx.close_path()
    elif hair_style == "bob":
        ctx.move_to(head_cx - rx * 1.06, head_cy + ry * 0.55)
        ctx.curve_to(head_cx - rx * 1.22, head_cy - ry * 1.65, head_cx + rx * 1.22, head_cy - ry * 1.65, head_cx + rx * 1.06, head_cy + ry * 0.55)
        ctx.line_to(head_cx + rx * 0.84, head_cy + ry * 0.38)
        ctx.curve_to(head_cx + rx * 0.82, head_cy - ry * 0.72, head_cx - rx * 0.82, head_cy - ry * 0.72, head_cx - rx * 0.84, head_cy + ry * 0.38)
        ctx.close_path()
    elif hair_style == "bun":
        ctx.arc(head_cx, head_cy - ry * 1.24, rx * 0.34, 0, 6.2832)
        ctx.set_source_rgb(*hair_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.8 * s)
        ctx.stroke()
        ctx.move_to(head_cx - rx * 1.00, head_cy - ry * 0.18)
        ctx.curve_to(head_cx - rx * 1.02, head_cy - ry * 1.38, head_cx + rx * 1.02, head_cy - ry * 1.38, head_cx + rx * 1.00, head_cy - ry * 0.18)
        ctx.curve_to(head_cx + rx * 0.45, head_cy - ry * 0.58, head_cx - rx * 0.45, head_cy - ry * 0.58, head_cx - rx * 1.00, head_cy - ry * 0.18)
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
    skin_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> None:
    """Vẽ bàn tay vector đa dạng tư thế (relaxed/open_palm/fist/pointing/holding/grabbing/thumbs_up/waving)."""
    kind = str(hand_kind or "relaxed").lower()
    if kind in ("point_up", "point"):
        kind = "pointing"
    elif kind in ("open_hand", "open"):
        kind = "open_palm"

    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(side_sign * s, s)

    if kind == "pointing":
        ctx.move_to(-8, 12)
        ctx.curve_to(-12, 0, -10, -10, -6, -12)
        ctx.line_to(-6, -34)
        ctx.curve_to(-6, -40, 2, -40, 2, -34)
        ctx.line_to(2, -10)
        ctx.curve_to(8, -10, 14, -4, 14, 4)
        ctx.curve_to(14, 14, 4, 18, -8, 12)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        ctx.move_to(2, -8)
        ctx.curve_to(9, -6, 9, 2, 2, 2)
        ctx.move_to(2, 2)
        ctx.curve_to(9, 3, 8, 10, 1, 10)
        ctx.stroke()
    elif kind in ("open_palm", "waving"):
        ctx.move_to(-10, 12)
        ctx.curve_to(-14, 2, -15, -10, -11, -14)
        ctx.curve_to(-8, -16, -6, -10, -6, -4)
        ctx.line_to(-5, -25)
        ctx.curve_to(-4, -30, 1, -30, 2, -24)
        ctx.line_to(4, -27)
        ctx.curve_to(5, -32, 10, -31, 10, -25)
        ctx.line_to(12, -23)
        ctx.curve_to(14, -27, 18, -25, 16, -16)
        ctx.curve_to(15, -2, 10, 16, -10, 12)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        ctx.set_line_width(3.0)
        ctx.move_to(2, -20)
        ctx.line_to(1, -4)
        ctx.move_to(9, -18)
        ctx.line_to(7, -2)
        ctx.stroke()
    elif kind in ("fist", "grabbing"):
        r_x, r_y = (12.0, 11.0) if kind == "fist" else (13.0, 12.5)
        ctx.save()
        ctx.scale(r_x, r_y)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        ctx.set_line_width(3.0)
        ctx.move_to(-6, -3)
        ctx.line_to(6, -3)
        ctx.move_to(-5, 3)
        ctx.line_to(5, 3)
        if kind == "grabbing":
            ctx.move_to(-10, -4)
            ctx.curve_to(-14, -10, -4, -14, 0, -9)
        ctx.stroke()
    elif kind == "holding":
        ctx.move_to(-10, -10)
        ctx.curve_to(-14, -2, -13, 10, -6, 13)
        ctx.curve_to(4, 15, 13, 10, 12, 0)
        ctx.curve_to(11, -8, 2, -13, -10, -10)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        ctx.set_line_width(3.0)
        ctx.move_to(0, -6)
        ctx.curve_to(8, -5, 8, 2, 0, 2)
        ctx.move_to(0, 3)
        ctx.curve_to(8, 4, 8, 10, 0, 10)
        ctx.stroke()
    elif kind == "thumbs_up":
        ctx.move_to(-9, 12)
        ctx.curve_to(-12, 0, -10, -10, -4, -11)
        ctx.line_to(-4, -28)
        ctx.curve_to(-4, -34, 4, -34, 4, -28)
        ctx.line_to(4, -11)
        ctx.curve_to(12, -10, 14, -2, 12, 8)
        ctx.curve_to(10, 15, -2, 16, -9, 12)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.0)
        ctx.stroke()
        ctx.set_line_width(3.0)
        ctx.move_to(4, -4)
        ctx.line_to(11, -4)
        ctx.move_to(4, 3)
        ctx.line_to(11, 3)
        ctx.stroke()
    else:
        ctx.move_to(-9, -11)
        ctx.curve_to(-14, -6, -14, 8, -8, 13)
        ctx.curve_to(2, 17, 13, 12, 13, 2)
        ctx.curve_to(13, -8, 4, -14, -9, -11)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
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
    prev_pose: str | None = None,
    pose_blend: float = 1.0,
    speaking: bool = False,
    hold: dict[str, str] | None = None,
    mouth_open_override: float | None = None,
    is_sitting: bool = False,
    idle_config: dict[str, Any] | None = None,
    joint_overrides: dict[str, float] | None = None,
    npc_config: dict[str, Any] | None = None,
    shirt_color_override: str | None = None,
    clothing_style: str | None = None,
    debug_skeleton: bool = False,
    walk_speed: float | str | None = None,
    ik_targets: dict[str, tuple[float, float]] | None = None,
    l_hand_gesture: str | None = None,
    r_hand_gesture: str | None = None,
    limb_visibility: dict[str, Any] | None = None,
    hand_lod: str = "auto",
    gaze_vector: tuple[float, float] | None = None,
) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
    """Vẽ NPC phong cách hoạt hình biểu cảm (mắt tròng trắng + mí + bàn tay có ngón)."""
    preset = NPC_PRESETS.get(char_id, {})
    cfg = {**preset, **(npc_config or {})}

    del speaking
    expressions = _load_json("expressions.json")

    hair_style = str(cfg.get("hair_style", "spiky_crop"))
    hair_rgb = _hex_to_rgb01(str(cfg.get("hair_color", "#7c4d2b")))
    shirt_rgb = _hex_to_rgb01(str(shirt_color_override or cfg.get("shirt_color", "#64748b")))
    iris_rgb = _hex_to_rgb01(str(cfg.get("iris_color", "#111111")))
    skin_rgb = _hex_to_rgb01(str(cfg.get("skin_color", "#FFFFFF")))
    cheeks_enabled = bool(cfg.get("cheeks", True))
    cheek_rgb = _hex_to_rgb01(str(cfg.get("cheek_color", "#F5B1BC")))
    outline_rgb = (0.067, 0.067, 0.067)
    shoe_rgb = (0.16, 0.16, 0.16)
    has_glasses = bool(cfg.get("glasses", False))
    height_scale = float(cfg.get("height_scale", 1.0))
    outfit_style = normalize_clothing_style(clothing_style or cfg.get("outfit_style", "tshirt"))
    body_shape = str(cfg.get("body_shape", "standard"))
    b_spec = get_body_shape(body_shape, outfit_style)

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

    dims = SkeletonDimensions(
        torso_len=96.0 * s,
        shoulder_dx=b_spec.shoulder_dx * s,
        shoulder_up=78.0 * s,
        hip_dx=(12.0 if is_locomotion else b_spec.hip_dx) * s,
        upper_arm_len=46.0 * s,
        forearm_len=44.0 * s,
        thigh_len=56.0 * s,
        shin_len=56.0 * s,
        shoe_sole_offset=8.0 * s,
        head_offset=58.0 * s,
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
        hold=hold,
    )

    render_facing = "three_quarter" if (is_locomotion and facing == "front") else ("right" if facing == "left" else facing)

    # 1. Bóng dưới chân (bỏ qua khi nằm trên giường)
    from v5.skeleton import _BED_LYING_POSES
    if pose not in _BED_LYING_POSES:
        sh_scale = max(0.35, 1.0 - 0.55 * skel.jump_norm)
        ctx.save()
        ctx.translate(cx, ground_y + 4 * s)
        ctx.scale(84 * s * sh_scale, 10 * s * sh_scale)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.6, 0.6, 0.6, 0.25 * sh_scale)
        ctx.fill()

    # 2. Chân vector V2 có khớp hông, đầu gối bo gọn và ống chân + giày
    from v5.rig_joints import draw_articulated_arm, draw_articulated_leg, draw_neck_connector

    def _draw_leg(hip_pt: tuple[float, float], knee_pt: tuple[float, float], foot_pt: tuple[float, float], side_dir: float) -> tuple[float, float]:
        shoe_pitch = draw_articulated_leg(
            ctx, hip_pt, knee_pt, foot_pt, s,
            outline_rgb=outline_rgb, core_rgb=(0.20, 0.22, 0.28),
            leg_w=12.2, core_w=6.2,
        )

        ctx.save()
        ctx.translate(foot_pt[0] + side_dir * 4 * s, foot_pt[1] + 4 * s)
        if is_locomotion:
            ctx.rotate(shoe_pitch)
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
    r_shoe_dir = 1.0
    l_foot_pt = _draw_leg(skel.l_hip, skel.l_knee, skel.l_foot, l_shoe_dir)
    r_foot_pt = _draw_leg(skel.r_hip, skel.r_knee, skel.r_foot, r_shoe_dir)

    arm_w = 10.6 * s

    def _draw_arm_line(sh_pt: tuple[float, float], el_pt: tuple[float, float], ha_pt: tuple[float, float]) -> None:
        draw_articulated_arm(
            ctx, sh_pt, el_pt, ha_pt, s,
            outline_rgb=outline_rgb, core_rgb=(0.20, 0.22, 0.28),
            arm_w=10.6, core_w=4.8, sleeve_rgb=shirt_rgb,
        )

    default_r = "pointing" if pose in ("pointing", "thinking", "observing") else ("waving" if pose in ("hand_waving", "waving") else ("open_palm" if pose in ("shrug", "shrugging", "celebrating") else ("holding" if (hold and hold.get("hand", "r") == "r") or pose in ("holding_phone", "holding_book", "phone_call") else "relaxed")))
    default_l = "open_palm" if pose in ("shrug", "shrugging", "celebrating") else ("holding" if (hold and hold.get("hand") == "l") else "relaxed")
    r_hand_kind = r_hand_gesture or default_r
    l_hand_kind = l_hand_gesture or default_l

    lv = limb_visibility or {}
    def _vis(key: str) -> bool:
        val = lv.get(key, True)
        return val is not False and str(val).lower() != "hidden"

    from v5.cartoon_hands_v911 import draw_cartoon_hand_v911
    l_wdeg = (math.degrees(math.atan2(skel.l_hand[1] - skel.l_elbow[1], skel.l_hand[0] - skel.l_elbow[0])) - 90.0) + skel.l_wrist_deg
    r_wdeg = (math.degrees(math.atan2(skel.r_hand[1] - skel.r_elbow[1], skel.r_hand[0] - skel.r_elbow[0])) - 90.0) + skel.r_wrist_deg
    draw_arms_behind_npc = (render_facing == "back" and skel.is_sitting)
    # Ngồi nghiêng/3-4: vai phải (mép ngực) là tay xa camera -> vẽ SAU áo; vai trái (phía lưng ghế) là tay gần camera -> vẽ TRƯỚC áo
    far_r_arm_behind_npc = (not draw_arms_behind_npc) and skel.is_sitting and render_facing in ("right", "three_quarter")
    if draw_arms_behind_npc or far_r_arm_behind_npc:
        if draw_arms_behind_npc and _vis("left_arm"):
            _draw_arm_line(skel.l_shoulder, skel.l_elbow, skel.l_hand)
        if _vis("right_arm"):
            _draw_arm_line(skel.r_shoulder, skel.r_elbow, skel.r_hand)
        if draw_arms_behind_npc and _vis("left_hand") and _vis("left_arm"):
            draw_cartoon_hand_v911(ctx, skel.l_hand[0], skel.l_hand[1], s * 0.90, l_hand_kind, side_sign=-1.0, wrist_rotation_deg=l_wdeg * 0.35, outline_rgb=outline_rgb, skin_rgb=skin_rgb)
        if _vis("right_hand") and _vis("right_arm"):
            draw_cartoon_hand_v911(ctx, skel.r_hand[0], skel.r_hand[1], s * 0.90, r_hand_kind, side_sign=1.0, wrist_rotation_deg=r_wdeg * 0.35, outline_rgb=outline_rgb, skin_rgb=skin_rgb)

    # 3. Thân 2 lớp: Body Base + Clothing Overlay theo torso transform
    torso_rad = math.radians(skel.angles["torso"])
    draw_torso_with_clothing(
        ctx,
        neck_xy=skel.neck,
        torso_rad=torso_rad,
        s=s,
        torso_len_units=96.0,
        body_shape=body_shape,
        clothing_style=outfit_style,
        primary_rgb=shirt_rgb,
        outline_rgb=outline_rgb,
        outline_w=4.0,
        is_back=(render_facing == "back"),
    )

    # 4. Cánh tay & bàn tay gần vẽ trên áo (tay xa đã vẽ phía sau thân áo khi ngồi nghiêng)
    hand_view = "back" if render_facing == "back" else ("front" if render_facing == "front" else "side")
    if not draw_arms_behind_npc:
        if _vis("left_arm"):
            _draw_arm_line(skel.l_shoulder, skel.l_elbow, skel.l_hand)
        if not far_r_arm_behind_npc and _vis("right_arm"):
            _draw_arm_line(skel.r_shoulder, skel.r_elbow, skel.r_hand)
        if _vis("left_hand") and _vis("left_arm"):
            draw_cartoon_hand_v911(ctx, skel.l_hand[0], skel.l_hand[1], s * 0.90, l_hand_kind, side_sign=-1.0, wrist_rotation_deg=l_wdeg * 0.35, outline_rgb=outline_rgb, skin_rgb=skin_rgb)
        if not far_r_arm_behind_npc and _vis("right_hand") and _vis("right_arm"):
            draw_cartoon_hand_v911(ctx, skel.r_hand[0], skel.r_hand[1], s * 0.90, r_hand_kind, side_sign=1.0, wrist_rotation_deg=r_wdeg * 0.35, outline_rgb=outline_rgb, skin_rgb=skin_rgb)

    # 5. Cổ nối mượt mọi góc nhìn & Đầu tròn trắng có bóng nhẹ 1 bên (xoay theo torso + head)
    head_cx, head_cy = skel.head_center
    head_rot_rad = math.radians(skel.angles["torso"] + skel.angles["head"])
    rx = 66 * s
    ry = 63 * s
    draw_neck_connector(ctx, skel.neck, head_rot_rad, s, skin_rgb, outline_rgb, is_back=(render_facing == "back"))

    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.rotate(head_rot_rad)
    ctx.translate(-head_cx, -head_cy)

    ctx.save()
    ctx.translate(head_cx, head_cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1.0, 0, 6.2832)
    ctx.restore()
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()

    # Bóng xám nhẹ ở rìa phải dưới mặt (giữ FILL_RULE_EVEN_ODD ngoài restore để không tô xám cả mặt)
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
    ctx.set_line_width(4.8 * s)
    ctx.stroke()

    _is_female_npc = (
        str(cfg.get("gender", "")).strip().lower() == "female"
        or bool(cfg.get("eyelashes", False))
        or str(hair_style).strip().lower() in ("long_wavy", "long")
    )
    _draw_npc_hair(ctx, head_cx, head_cy, rx, ry, s, hair_style, hair_rgb, outline_rgb, render_facing)
    if _is_female_npc and render_facing != "back" and bool(cfg.get("hair_clip", True)):
        # Subtle feminine golden hair clip on the bangs
        clip_x = head_cx + rx * 0.42
        clip_y = head_cy - ry * 0.62
        ctx.save()
        ctx.translate(clip_x, clip_y)
        ctx.rotate(0.26)
        ctx.rectangle(-12.0 * s, -4.0 * s, 24.0 * s, 8.0 * s)
        ctx.set_source_rgb(0.96, 0.82, 0.48)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.6 * s)
        ctx.stroke()
        ctx.restore()

    # 6. Khuôn mặt hoạt hình biểu cảm (mắt tròn trắng + tròng màu + mí + miệng lưỡi)
    if render_facing != "back":
        ep = expressions.get(expression, expressions.get("neutral", {}))
        view_shift = 12.0 * s if render_facing == "right" else (7.0 * s if render_facing == "three_quarter" else 0.0)

        is_blinking = False
        if blink_enabled:
            b_cycle = t % max(0.5, blink_interval)
            is_blinking = b_cycle >= max(0.0, blink_interval - 0.14)

        eye_rx = (13.8 if _is_female_npc else 16.5) * s
        eye_ry = (15.2 if _is_female_npc else 18.0) * s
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
        if gaze_vector is not None:
            gx_raw = float(gaze_vector[0])
            gy_raw = float(gaze_vector[1])
            gx_local = -gx_raw if str(facing).strip().lower() == "left" else gx_raw
            pupil_dx += max(-7.5, min(9.5, gx_local * 8.0)) * s
            pupil_dy += max(-5.5, min(7.0, gy_raw * 6.5)) * s

        # Má hồng vẽ trước mắt, đặt thấp dưới hốc mắt theo (rx, ry) để không đè vào mắt
        if cheeks_enabled:
            for side in (-1.0, 1.0):
                chx = head_cx + view_shift + side * (rx * 0.56)
                chy = head_cy + (ry * 0.40)
                ctx.save()
                ctx.translate(chx, chy)
                ctx.scale(rx * 0.16, ry * 0.085)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgba(cheek_rgb[0], cheek_rgb[1], cheek_rgb[2], 0.85)
                ctx.fill()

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
            ctx.arc(px, py, (8.6 if _is_female_npc else 7.6) * s, 0, 6.2832)
            ctx.set_source_rgb(*iris_rgb)
            ctx.fill()
            ctx.arc(px, py, (5.0 if _is_female_npc else 4.2) * s, 0, 6.2832)
            ctx.set_source_rgb(*outline_rgb)
            ctx.fill()
            ctx.arc(px - 2.3 * s, py - 2.3 * s, (2.4 if _is_female_npc else 1.9) * s, 0, 6.2832)
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill()
            if _is_female_npc:
                ctx.arc(px + 2.2 * s, py + 2.2 * s, 1.2 * s, 0, 6.2832)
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

            if _is_female_npc:
                # Subtle curved outer eyelashes (2 delicate strokes per eye for clear female readability)
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(3.2 * s)
                lash_x = ex + side * eye_rx * 0.86
                lash_y = ey - eye_ry * 0.48
                ctx.move_to(lash_x, lash_y)
                ctx.line_to(lash_x + side * 7.5 * s, lash_y - 5.5 * s)
                ctx.move_to(lash_x + side * 1.2 * s, lash_y + 4.5 * s)
                ctx.line_to(lash_x + side * 7.0 * s, lash_y + 1.0 * s)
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
            tilt_rad = math.radians(-brow_tilt * side)
            dx = 13 * s * math.cos(tilt_rad)
            dy = 13 * s * math.sin(tilt_rad)
            ctx.move_to(bx - dx, by - dy)
            ctx.curve_to(bx, by - 7 * s, bx + dx * 0.5, by + dy * 0.5 - 3 * s, bx + dx, by + dy)
            ctx.stroke()

        # Miệng biểu cảm (có khoang miệng tối + lưỡi đỏ khi há to, hỗ trợ khẩu hình mouth_open_override)
        mx = head_cx + view_shift
        my = head_cy + 35 * s
        mouth_kind = ep.get("mouth", "smile_gentle")
        if mouth_open_override is not None and mouth_open_override > 0.08 and not is_static:
            mouth_kind = "talk"
        elif expression == "talking" and not is_static:
            mouth_kind = "talk"
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.2 * s)
        if mouth_kind == "talk":
            open_amt = mouth_open_override if mouth_open_override is not None else (0.3 + 0.6 * abs(math.sin(2.0 * math.pi * 3.8 * t)))
            rx_m = 11.5 * s
            ry_m = max(3.0 * s, 12.5 * s * min(1.0, max(0.15, float(open_amt))))
            ctx.save()
            ctx.translate(mx, my + 3 * s)
            ctx.scale(rx_m, ry_m)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(0.24, 0.05, 0.05)
            ctx.fill_preserve()
            if open_amt > 0.45:
                ctx.save()
                ctx.clip()
                ctx.save()
                ctx.translate(mx + 1.5 * s, my + 9 * s)
                ctx.scale(rx_m * 0.6, ry_m * 0.45)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgb(0.92, 0.42, 0.42)
                ctx.fill()
                ctx.restore()
            ctx.save()
            ctx.translate(mx, my + 3 * s)
            ctx.scale(rx_m, ry_m)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgb(*outline_rgb)
            ctx.stroke()
        elif mouth_kind in ("smile_gentle", "smile_wide"):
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

    ctx.restore()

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
