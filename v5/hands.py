"""Vector Hand System V3 — Simple Premium Cartoon Hands with 3 LODs (Simple / Mitten / Expressive) & 25 Gestures."""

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
    "mitten",
    "hidden_hand",
    "resting_hand",
    "holding_phone",
    "holding_book",
    "holding_cup",
    "holding_pen",
    "supporting_head",
    "hand_in_pocket",
)

_HAND_ALIASES: dict[str, str] = {
    "relaxed": "relaxed_hand",
    "round": "mitten",
    "open_palm": "open_hand",
    "grabbing": "gripping",
    "hidden": "hidden_hand",
    "pocket": "hand_in_pocket",
    "resting": "resting_hand",
}

_EXPRESSIVE_GESTURES: set[str] = {
    "pointing", "touching", "peace", "thumbs_up", "thumbs_down",
    "pinch", "writing", "typing", "holding_pen", "open_hand", "waving",
}


def normalize_hand_pose(pose_name: str | None) -> str:
    if not pose_name:
        return "relaxed_hand"
    key = str(pose_name).strip().lower()
    key = _HAND_ALIASES.get(key, key)
    return key if key in SUPPORTED_HAND_POSES else "relaxed_hand"


def resolve_hand_lod(scale: float, pose_name: str, hand_lod: str = "auto") -> str:
    """Chọn mức chi tiết bàn tay: simple (xa), mitten (trung/mặc định), expressive (cận/cử chỉ đặc biệt)."""
    lod = str(hand_lod or "auto").strip().lower()
    if lod in ("simple", "mitten", "expressive"):
        return lod
    if scale < 0.72 and pose_name not in ("pointing", "thumbs_up", "thumbs_down", "peace"):
        return "simple"
    if pose_name in _EXPRESSIVE_GESTURES or scale >= 1.45:
        return "expressive"
    return "mitten"


def _fill_stroke(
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


def _plump_finger(
    ctx: cairo.Context,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Vẽ ngón tay cartoon ngắn, mũm mĩm, bo tròn đầu — không bao giờ nhọn hay giống móng vuốt."""
    dx, dy = x1 - x0, y1 - y0
    ln = max(1e-4, math.hypot(dx, dy))
    ux, uy = dx / ln, dy / ln
    px, py = -uy * radius, ux * radius
    ctx.new_sub_path()
    ctx.move_to(x0 + px, y0 + py)
    ctx.line_to(x1 + px * 0.92, y1 + py * 0.92)
    ctx.curve_to(
        x1 + px * 0.92 + ux * radius * 1.15, y1 + py * 0.92 + uy * radius * 1.15,
        x1 - px * 0.92 + ux * radius * 1.15, y1 - py * 0.92 + uy * radius * 1.15,
        x1 - px * 0.92, y1 - py * 0.92,
    )
    ctx.line_to(x0 - px, y0 - py)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _draw_mitten_base(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    thumb_dir: float = 1.0,
    width_mul: float = 1.0,
    length_mul: float = 1.0,
) -> None:
    """Bàn tay cartoon dạng mitten bo tròn mềm mại với ngón cái đơn giản."""
    w = 7.8 * width_mul
    h = 13.5 * length_mul
    ctx.move_to(-w * 0.68, -1.5)
    ctx.curve_to(-w * 1.05, h * 0.28, -w * 0.92, h, 0.0, h * 1.05)
    ctx.curve_to(w * 0.95, h, w * 1.08, h * 0.35, w * 0.72, -1.5)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    # Ngón cái bo tròn mềm
    tx = w * 0.85 * thumb_dir
    ctx.save()
    ctx.translate(tx, 2.5)
    ctx.rotate(0.45 * thumb_dir)
    ctx.scale(3.6, 5.2)
    ctx.arc(0.0, 0.0, 1.0, 0.0, 6.2832)
    ctx.restore()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow * 0.92)


def draw_vector_hand_v2(
    ctx: cairo.Context,
    wrist_x: float,
    wrist_y: float,
    scale: float,
    pose_name: str | None = "relaxed_hand",
    *,
    side_sign: float = 1.0,
    view: str = "side",
    wrist_rotation_deg: float = 0.0,
    hand_scale: float = 1.0,
    hand_lod: str = "auto",
    outline_rgb: tuple[float, float, float] = (0.08, 0.09, 0.11),
    skin_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> None:
    """Vẽ bàn tay Simple Premium Cartoon nối khít cổ tay theo 3 cấp LOD & 25 gestures."""
    hp = normalize_hand_pose(pose_name)
    if hp in ("hidden_hand", "hand_in_pocket"):
        return

    lod = resolve_hand_lod(scale * hand_scale, hp, hand_lod)
    s = scale * hand_scale
    ow = 2.6

    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(wrist_rotation_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)

    # Khớp cổ tay tròn nối liền không khe hở
    ctx.arc(0.0, 0.0, 4.4, 0.0, 6.2832)
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill()

    if lod == "simple" or hp == "resting_hand":
        # Simple Hand: hạt đậu/oval tròn mềm mại
        ctx.save()
        ctx.translate(0.0, 5.5)
        ctx.scale(6.8, 7.6)
        ctx.arc(0.0, 0.0, 1.0, 0.0, 6.2832)
        ctx.restore()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)

    elif hp in ("mitten", "relaxed_hand") or (lod == "mitten" and hp in ("open_hand", "waving")):
        _draw_mitten_base(ctx, skin_rgb, outline_rgb, ow, width_mul=1.02 if hp == "open_hand" else 0.96)

    elif hp == "fist":
        ctx.move_to(-6.5, -1.5)
        ctx.curve_to(-9.5, 3.0, -8.5, 13.0, 0.0, 13.5)
        ctx.curve_to(8.5, 13.0, 9.5, 3.0, 6.5, -1.5)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _plump_finger(ctx, 4.5, 2.5, -2.5, 5.0, 3.1, skin_rgb, outline_rgb, ow * 0.9)

    elif hp in ("thumbs_up", "thumbs_down"):
        sign_y = 1.0 if hp == "thumbs_up" else -1.0
        ctx.save()
        ctx.scale(1.0, sign_y)
        ctx.move_to(-6.0, -3.5)
        ctx.curve_to(-9.0, 0.0, -9.0, 9.0, 0.0, 9.5)
        ctx.curve_to(9.0, 9.0, 9.0, 0.0, 6.0, -3.5)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _plump_finger(ctx, 2.5, -2.0, 5.0, -14.5, 3.5, skin_rgb, outline_rgb, ow)
        ctx.restore()

    elif hp in ("pointing", "touching"):
        ctx.move_to(-5.8, -1.0)
        ctx.curve_to(-8.5, 3.5, -7.8, 12.0, 0.0, 12.5)
        ctx.curve_to(7.8, 12.0, 8.2, 3.5, 5.8, -1.0)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        tip_x = 15.5 if hp == "pointing" else 13.5
        _plump_finger(ctx, 4.2, 2.5, tip_x, 1.8, 3.2, skin_rgb, outline_rgb, ow)
        _plump_finger(ctx, 2.5, -1.0, 6.8, -6.5, 3.0, skin_rgb, outline_rgb, ow * 0.92)

    elif hp == "peace":
        ctx.move_to(-5.8, -1.0)
        ctx.curve_to(-8.5, 3.5, -7.8, 12.0, 0.0, 12.5)
        ctx.curve_to(7.8, 12.0, 8.2, 3.5, 5.8, -1.0)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _plump_finger(ctx, -2.4, 0.5, -5.5, -13.5, 3.0, skin_rgb, outline_rgb, ow)
        _plump_finger(ctx, 2.4, 0.5, 6.0, -13.0, 3.0, skin_rgb, outline_rgb, ow)
        _plump_finger(ctx, 3.8, 4.0, -1.5, 5.5, 2.9, skin_rgb, outline_rgb, ow * 0.9)

    elif hp in ("holding", "gripping", "pinch", "writing", "holding_phone", "holding_book", "holding_cup", "holding_pen"):
        ctx.move_to(-6.0, -1.5)
        ctx.curve_to(-8.5, 3.5, -7.5, 12.5, 0.5, 13.0)
        ctx.curve_to(8.0, 12.5, 8.5, 4.0, 6.0, -1.5)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        curl_x = 8.0 if hp in ("holding", "holding_phone", "holding_cup") else (6.5 if hp in ("gripping", "holding_book") else 10.5)
        _plump_finger(ctx, 4.0, 2.0, curl_x, 5.0, 2.9, skin_rgb, outline_rgb, ow * 0.92)
        _plump_finger(ctx, 3.5, 7.0, curl_x - 0.5, 9.8, 2.8, skin_rgb, outline_rgb, ow * 0.92)
        _plump_finger(ctx, 3.5, -1.0, 8.2, -5.5, 3.0, skin_rgb, outline_rgb, ow * 0.95)

    elif hp in ("palm_up", "palm_down", "typing", "supporting_head"):
        sign_y = -1.0 if hp in ("palm_up", "supporting_head") else 1.0
        ctx.save()
        ctx.scale(1.0, sign_y)
        _draw_mitten_base(ctx, skin_rgb, outline_rgb, ow, width_mul=1.08, length_mul=0.88)
        ctx.restore()

    else:
        # Expressive open_hand / waving: 3 ngón tròn ngắn + 1 ngón cái mũm mĩm (tối đa 4 ngón)
        spread = 1.22 if hp in ("open_hand", "waving") else 1.0
        ctx.move_to(-6.0, -1.0)
        ctx.curve_to(-8.8, 3.5, -7.8, 10.5, 0.0, 11.0)
        ctx.curve_to(7.8, 10.5, 8.8, 3.5, 6.0, -1.0)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _plump_finger(ctx, -3.5, 8.5, -4.8 * spread, 14.5, 2.8, skin_rgb, outline_rgb, ow * 0.9)
        _plump_finger(ctx, 0.0, 9.0, 0.0, 15.8, 2.9, skin_rgb, outline_rgb, ow * 0.9)
        _plump_finger(ctx, 3.5, 8.5, 4.6 * spread, 14.2, 2.8, skin_rgb, outline_rgb, ow * 0.9)
        _plump_finger(ctx, 4.5, 2.0, 9.2 * spread, -1.5, 3.0, skin_rgb, outline_rgb, ow * 0.92)

    if view == "back":
        ctx.set_source_rgba(outline_rgb[0], outline_rgb[1], outline_rgb[2], 0.30)
        ctx.set_line_width(1.5)
        ctx.move_to(-3.2, 5.5)
        ctx.line_to(3.2, 5.5)
        ctx.stroke()

    ctx.restore()


draw_vector_hand_v3 = draw_vector_hand_v2
