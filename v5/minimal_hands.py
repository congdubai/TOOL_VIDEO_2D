"""Minimal Hand System — Hệ thống bàn tay tối giản 5 dáng (tròn/oval trắng viền đen, nối thẳng cánh tay, không cuff)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cairo
from PIL import Image

MINIMAL_HAND_POSES: tuple[str, ...] = (
    "relaxed",    # 1. Hình tròn nhỏ
    "grip",       # 2. Hình tròn có một ngón cái
    "pointing",   # 3. Có một ngón trỏ
    "typing",     # 4. Hình oval dẹt
    "open_palm",  # 5. Hình bàn tay bo tròn đơn giản
)

_POSE_TO_MINIMAL_MAP: dict[str, str] = {
    # 1. relaxed
    "relaxed": "relaxed",
    "relaxed_hand": "relaxed",
    "round": "relaxed",
    "mitten": "relaxed",
    "walk_fist": "relaxed",
    "loose_fist": "relaxed",
    "closed_fist": "relaxed",
    "fist": "relaxed",
    "hand_on_hip": "relaxed",
    "chong_hong": "relaxed",
    # 2. grip
    "grip": "grip",
    "grabbing": "grip",
    "gripping": "grip",
    "holding": "grip",
    "phone_grip": "grip",
    "holding_phone": "grip",
    "writing_grip": "grip",
    "writing": "grip",
    "holding_pen": "grip",
    "pinch": "grip",
    "cup_grip": "grip",
    "holding_cup": "grip",
    "holding_cup_handle": "grip",
    "holding_cup_body": "grip",
    "book_grip": "grip",
    "holding_book": "grip",
    "spoon_grip": "grip",
    "holding_spoon": "grip",
    "pickup_grip": "grip",
    "pickup": "grip",
    "mouse_grip": "grip",
    "using_mouse": "grip",
    "hand_on_mouse": "grip",
    "chin_rest": "grip",
    "supporting_head": "grip",
    "chong_cam": "grip",
    # 3. pointing
    "pointing": "pointing",
    "phone_tap": "pointing",
    "touching": "pointing",
    "peace": "pointing",
    # 4. typing
    "typing": "typing",
    "keyboard_press": "typing",
    "keyboard_rest": "typing",
    "resting_on_table": "typing",
    "hand_on_table": "typing",
    "palm_down": "typing",
    "supporting_hand": "typing",
    "resting_hand": "typing",
    "resting": "typing",
    # 5. open_palm
    "open_palm": "open_palm",
    "open_hand": "open_palm",
    "waving": "open_palm",
    "palm_up": "open_palm",
    "talking_gesture": "open_palm",
    "talking": "open_palm",
    "speaking": "open_palm",
    "thumbs_up": "open_palm",
    "thumbs_down": "open_palm",
}


@dataclass(frozen=True)
class MinimalHandSpec:
    name: str
    vi_label: str
    radius_px: float


MINIMAL_HAND_SPECS: dict[str, MinimalHandSpec] = {
    "relaxed": MinimalHandSpec("relaxed", "Thả lỏng (tròn nhỏ)", 5.2),
    "grip": MinimalHandSpec("grip", "Cầm nắm (tròn + ngón cái)", 5.5),
    "pointing": MinimalHandSpec("pointing", "Chỉ tay (1 ngón trỏ)", 5.3),
    "typing": MinimalHandSpec("typing", "Gõ phím (oval dẹt)", 6.4),
    "open_palm": MinimalHandSpec("open_palm", "Mở tay (bo tròn đơn giản)", 6.0),
}

_HAND_SHAPE_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def clear_minimal_hand_cache() -> None:
    """Xóa cache hình dạng bàn tay tối giản."""
    _HAND_SHAPE_CACHE.clear()


def resolve_minimal_hand_pose(pose_name: str | None) -> str:
    if not pose_name:
        return "relaxed"
    key = str(pose_name).strip().lower()
    if key in ("hidden_hand", "hand_in_pocket", "hidden", "pocket"):
        return key
    if key in MINIMAL_HAND_SPECS:
        return key
    return _POSE_TO_MINIMAL_MAP.get(key, "relaxed")


def _fill_and_stroke(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(ow)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()


def _render_minimal_shape(
    ctx: cairo.Context,
    hp: str,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Vẽ trực tiếp 1 trong 5 dạng bàn tay tối giản nối thẳng cổ tay (0, 0), không vòng cổ tay."""
    if hp == "relaxed":
        # 1. Hình tròn nhỏ nối trực tiếp đầu cánh tay
        ctx.arc(0.0, 4.2, 5.2, 0.0, 6.2832)
        _fill_and_stroke(ctx, skin_rgb, outline_rgb, ow)

    elif hp == "grip":
        # 2. Hình tròn có một ngón cái đơn giản để cầm/nắm đồ vật
        ctx.move_to(-3.8, 0.4)
        ctx.curve_to(-6.2, 2.8, -5.8, 9.6, 0.0, 10.2)
        ctx.curve_to(4.6, 10.4, 6.4, 7.6, 5.6, 4.8)
        ctx.curve_to(8.8, 4.4, 9.2, 1.4, 6.0, 0.4)
        ctx.curve_to(4.4, -0.4, 2.0, -0.6, 0.0, -0.6)
        ctx.curve_to(-2.0, -0.6, -3.2, -0.2, -3.8, 0.4)
        ctx.close_path()
        _fill_and_stroke(ctx, skin_rgb, outline_rgb, ow)

    elif hp == "pointing":
        # 3. Hình tròn nhỏ có một ngón trỏ bo tròn chỉ thẳng
        ctx.move_to(-3.8, 0.4)
        ctx.curve_to(-6.2, 2.6, -5.8, 9.0, -0.8, 9.6)
        ctx.curve_to(0.6, 9.6, 1.4, 9.0, 1.6, 8.2)
        ctx.line_to(1.8, 13.8)
        ctx.curve_to(1.8, 16.4, 5.4, 16.4, 5.4, 13.8)
        ctx.line_to(5.4, 3.8)
        ctx.curve_to(5.4, 0.8, 2.8, -0.6, 0.0, -0.6)
        ctx.curve_to(-2.0, -0.6, -3.2, -0.2, -3.8, 0.4)
        ctx.close_path()
        _fill_and_stroke(ctx, skin_rgb, outline_rgb, ow)

    elif hp == "typing":
        # 4. Hình oval dẹt đặt phẳng lên bàn phím / mặt bàn
        ctx.save()
        ctx.translate(4.2, 1.6)
        ctx.scale(6.4, 3.6)
        ctx.arc(0.0, 0.0, 1.0, 0.0, 6.2832)
        ctx.restore()
        _fill_and_stroke(ctx, skin_rgb, outline_rgb, ow)

    else:  # open_palm
        # 5. Hình bàn tay bo tròn đơn giản (mitten mềm, không tách ngón phức tạp)
        ctx.move_to(-3.8, 0.2)
        ctx.curve_to(-6.6, 3.0, -6.4, 11.4, -0.2, 12.2)
        ctx.curve_to(5.4, 12.4, 7.2, 8.4, 6.2, 4.6)
        ctx.curve_to(9.4, 4.2, 9.8, 1.2, 6.4, 0.2)
        ctx.curve_to(4.6, -0.6, 2.0, -0.8, 0.0, -0.8)
        ctx.curve_to(-2.0, -0.8, -3.2, -0.4, -3.8, 0.2)
        ctx.close_path()
        _fill_and_stroke(ctx, skin_rgb, outline_rgb, ow)


def draw_minimal_hand(
    ctx: cairo.Context,
    wrist_x: float,
    wrist_y: float,
    scale: float,
    pose_name: str | None = "relaxed",
    *,
    side_sign: float = 1.0,
    view: str = "side",
    wrist_rotation_deg: float = 0.0,
    hand_scale: float = 1.0,
    hand_lod: str = "auto",
    outline_rgb: tuple[float, float, float] = (0.08, 0.09, 0.11),
    skin_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> None:
    """Vẽ bàn tay tối giản nối trực tiếp cánh tay (không co giãn, không vòng cổ tay)."""
    hp = resolve_minimal_hand_pose(pose_name)
    if hp in ("hidden_hand", "hand_in_pocket"):
        return

    s = scale * hand_scale * 2.0
    ow = 1.2
    # Giữ góc xoay tự nhiên, không xoay bất thường
    eff_deg = max(-42.0, min(42.0, float(wrist_rotation_deg))) if hp != "relaxed" else 0.0

    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(eff_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)
    _render_minimal_shape(ctx, hp, skin_rgb, outline_rgb, ow)
    ctx.restore()

