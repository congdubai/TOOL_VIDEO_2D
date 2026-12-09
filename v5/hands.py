"""Vector Hand System V2 — Bàn tay Cartoon 4 ngón sắc nét bằng Bezier/Cairo nối khít cổ tay."""

from __future__ import annotations

import math
from typing import Any

import cairo

SUPPORTED_HAND_POSES: tuple[str, ...] = (
    "relaxed_hand",
    "open_hand",
    "fist",
    "pointing",
    "thumbs_up",
    "thumbs_down",
    "holding",
    "gripping",
    "waving",
    "pinch",
    "typing",
    "writing",
    "touching",
    "palm_up",
    "palm_down",
    "peace",
)

_HAND_ALIASES: dict[str, str] = {
    "relaxed": "relaxed_hand",
    "round": "relaxed_hand",
    "open_palm": "open_hand",
    "grabbing": "gripping",
}


def normalize_hand_pose(pose_name: str | None) -> str:
    if not pose_name:
        return "relaxed_hand"
    key = str(pose_name).strip().lower()
    key = _HAND_ALIASES.get(key, key)
    return key if key in SUPPORTED_HAND_POSES else "relaxed_hand"


def _draw_capsule_finger(
    ctx: cairo.Context,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    thickness: float,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    outline_w: float,
) -> None:
    """Vẽ ngón tay bo tròn nối từ khớp gốc (x0, y0) tới đầu ngón (x1, y1)."""
    dx, dy = x1 - x0, y1 - y0
    ang = math.atan2(dy, dx)
    nx, ny = -math.sin(ang) * thickness * 0.5, math.cos(ang) * thickness * 0.5
    ctx.move_to(x0 + nx, y0 + ny)
    ctx.line_to(x1 + nx * 0.85, y1 + ny * 0.85)
    ctx.arc(x1, y1, thickness * 0.42, ang + 1.5708, ang - 1.5708, True) if hasattr(ctx, "arc_negative") else ctx.line_to(x1 - nx * 0.85, y1 - ny * 0.85)
    ctx.line_to(x0 - nx, y0 - ny)
    ctx.close_path()
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(outline_w)
    ctx.stroke()


def _finger_pill(
    ctx: cairo.Context,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    outline_w: float,
) -> None:
    """Vẽ ngón tay hình viên nang (capsule) sắc nét bằng Bezier."""
    dx, dy = x1 - x0, y1 - y0
    ln = max(1e-4, math.hypot(dx, dy))
    ux, uy = dx / ln, dy / ln
    px, py = -uy * radius, ux * radius
    ctx.new_sub_path()
    ctx.move_to(x0 + px, y0 + py)
    ctx.line_to(x1 + px * 0.88, y1 + py * 0.88)
    ctx.curve_to(
        x1 + px * 0.88 + ux * radius * 1.1, y1 + py * 0.88 + uy * radius * 1.1,
        x1 - px * 0.88 + ux * radius * 1.1, y1 - py * 0.88 + uy * radius * 1.1,
        x1 - px * 0.88, y1 - py * 0.88,
    )
    ctx.line_to(x0 - px, y0 - py)
    ctx.curve_to(
        x0 - px - ux * radius * 0.5, y0 - py - uy * radius * 0.5,
        x0 + px - ux * radius * 0.5, y0 + py - uy * radius * 0.5,
        x0 + px, y0 + py,
    )
    ctx.close_path()
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(outline_w)
    ctx.stroke()


def draw_vector_hand_v2(
    ctx: cairo.Context,
    wrist_x: float,
    wrist_y: float,
    scale: float,
    pose_name: str | None = "relaxed_hand",
    *,
    side_sign: float = 1.0,  # -1.0 = left hand, +1.0 = right hand
    view: str = "side",  # "front" | "side" | "back"
    wrist_rotation_deg: float = 0.0,
    hand_scale: float = 1.0,
    outline_rgb: tuple[float, float, float] = (0.08, 0.09, 0.11),
    skin_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> None:
    """Vẽ bàn tay cartoon 4 ngón kết nối chính xác tại cổ tay (wrist_x, wrist_y)."""
    hp = normalize_hand_pose(pose_name)
    s = scale * hand_scale
    ow = 2.9

    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(wrist_rotation_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)

    # Khớp cổ tay nối liền không hở
    ctx.arc(0.0, 0.0, 4.2, 0.0, 6.2832)
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill()

    if hp == "fist":
        # Nắm tay gọn gàng có ngón cái gài ngang
        ctx.move_to(-6.0, -2.0)
        ctx.curve_to(-10.0, 3.0, -9.0, 15.0, 0.0, 15.5)
        ctx.curve_to(9.5, 15.0, 10.5, 3.0, 6.5, -2.0)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow)
        ctx.stroke()
        # Đường chia đốt ngón & ngón cái
        _finger_pill(ctx, 4.5, 3.0, -3.5, 5.5, 3.2, skin_rgb, outline_rgb, ow * 0.9)

    elif hp in ("thumbs_up", "thumbs_down"):
        sign_y = 1.0 if hp == "thumbs_up" else -1.0
        ctx.save()
        ctx.scale(1.0, sign_y)
        # Nắm bàn tay
        ctx.move_to(-5.5, -5.0)
        ctx.curve_to(-9.5, -2.0, -9.5, 8.0, 0.0, 9.0)
        ctx.curve_to(9.0, 8.0, 9.5, -2.0, 5.5, -5.0)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow)
        ctx.stroke()
        # Ngón cái dựng đứng
        _finger_pill(ctx, 3.0, -2.0, 5.5, -17.0, 3.5, skin_rgb, outline_rgb, ow)
        ctx.restore()

    elif hp in ("pointing", "touching"):
        # Lòng bàn tay nắm nhẹ + ngón trỏ duỗi thẳng + ngón cái
        ctx.move_to(-5.5, -1.0)
        ctx.curve_to(-9.0, 4.0, -8.0, 13.0, 0.0, 13.5)
        ctx.curve_to(8.0, 13.0, 8.5, 4.0, 5.5, -1.0)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow)
        ctx.stroke()
        tip_x = 18.0 if hp == "pointing" else 15.5
        _finger_pill(ctx, 4.5, 3.0, tip_x, 2.0, 3.1, skin_rgb, outline_rgb, ow)
        _finger_pill(ctx, 2.5, -1.0, 7.5, -7.5, 2.9, skin_rgb, outline_rgb, ow * 0.9)

    elif hp == "peace":
        # Giơ 2 ngón chữ V
        ctx.move_to(-5.5, -1.0)
        ctx.curve_to(-9.0, 4.0, -8.0, 13.0, 0.0, 13.5)
        ctx.curve_to(8.0, 13.0, 8.5, 4.0, 5.5, -1.0)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow)
        ctx.stroke()
        _finger_pill(ctx, -2.5, 1.0, -6.5, -15.5, 2.9, skin_rgb, outline_rgb, ow)
        _finger_pill(ctx, 2.5, 1.0, 7.0, -15.0, 2.9, skin_rgb, outline_rgb, ow)
        _finger_pill(ctx, 4.0, 4.5, -2.0, 6.0, 2.8, skin_rgb, outline_rgb, ow * 0.85)

    elif hp in ("holding", "gripping", "pinch", "writing"):
        # Cầm đồ vật: lòng bàn tay hướng ngang + ngón cái & 3 ngón khum ôm đồ vật
        ctx.move_to(-5.5, -1.5)
        ctx.curve_to(-8.5, 4.0, -7.5, 13.5, 0.5, 14.0)
        ctx.curve_to(8.0, 13.5, 8.5, 4.5, 5.5, -1.5)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow)
        ctx.stroke()
        curl_x = 8.5 if hp == "holding" else (6.0 if hp == "gripping" else 11.0)
        _finger_pill(ctx, 4.0, 2.0, curl_x, 5.5, 2.8, skin_rgb, outline_rgb, ow * 0.9)
        _finger_pill(ctx, 3.5, 7.5, curl_x - 0.5, 10.5, 2.7, skin_rgb, outline_rgb, ow * 0.9)
        _finger_pill(ctx, 3.5, -1.0, 9.0, -6.5, 2.9, skin_rgb, outline_rgb, ow * 0.95)

    elif hp in ("palm_up", "palm_down", "typing"):
        sign_y = -1.0 if hp == "palm_up" else 1.0
        ctx.save()
        ctx.scale(1.0, sign_y)
        ctx.move_to(-5.0, -1.0)
        ctx.curve_to(-7.5, 3.5, -6.5, 9.5, 1.5, 10.0)
        ctx.curve_to(8.0, 9.5, 8.5, 3.5, 5.5, -1.0)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow)
        ctx.stroke()
        _finger_pill(ctx, 4.5, 3.0, 14.5, 5.0, 2.7, skin_rgb, outline_rgb, ow * 0.9)
        _finger_pill(ctx, 3.5, 6.5, 13.0, 9.5, 2.6, skin_rgb, outline_rgb, ow * 0.9)
        _finger_pill(ctx, 2.5, -0.5, 8.5, -5.5, 2.7, skin_rgb, outline_rgb, ow * 0.9)
        ctx.restore()

    else:
        # relaxed_hand | open_hand | waving: lòng bàn tay 4 ngón (3 ngón chính + 1 ngón cái rõ ràng)
        spread = 1.0 if hp == "relaxed_hand" else 1.35
        ctx.move_to(-5.5, -1.0)
        ctx.curve_to(-8.5, 4.0, -7.5, 11.5, 0.0, 12.0)
        ctx.curve_to(7.5, 11.5, 8.5, 4.0, 5.5, -1.0)
        ctx.close_path()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow)
        ctx.stroke()
        # 3 ngón chính + ngón cái rõ ràng
        _finger_pill(ctx, -3.8, 9.5, -5.8 * spread, 17.5, 2.5, skin_rgb, outline_rgb, ow * 0.88)
        _finger_pill(ctx, 0.0, 10.0, 0.0, 19.0, 2.6, skin_rgb, outline_rgb, ow * 0.88)
        _finger_pill(ctx, 3.8, 9.5, 5.5 * spread, 17.0, 2.5, skin_rgb, outline_rgb, ow * 0.88)
        _finger_pill(ctx, 4.5, 2.5, 10.5 * spread, -1.5, 2.8, skin_rgb, outline_rgb, ow * 0.92)

    if view == "back":
        # Đường khớp mu bàn tay nhẹ ở góc nhìn sau
        ctx.set_source_rgba(outline_rgb[0], outline_rgb[1], outline_rgb[2], 0.35)
        ctx.set_line_width(1.6)
        ctx.move_to(-3.5, 6.0)
        ctx.line_to(3.5, 6.0)
        ctx.stroke()

    ctx.restore()

