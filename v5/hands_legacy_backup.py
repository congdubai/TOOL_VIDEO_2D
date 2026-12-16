"""Vector Hand System V2 (V9.7) — HandPoseLibrary với 16+ dáng tay Bezier mượt, cache hình học, wrist/palm/contact anchors."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cairo
from PIL import Image

import style as style_lib


@dataclass(frozen=True)
class HandPoseSpec:
    name: str
    wrist_pivot: tuple[float, float]
    palm_center: tuple[float, float]
    contact_anchor: tuple[float, float]
    orientation_deg: float
    category: str


# 16 mẫu bàn tay chuẩn V9.7 (mỗi mẫu có wrist pivot, palm center, contact anchor & orientation riêng)
HAND_POSE_LIBRARY: dict[str, HandPoseSpec] = {
    "relaxed_hand": HandPoseSpec("relaxed_hand", (0.0, 0.0), (0.0, 6.2), (0.0, 11.5), 0.0, "idle"),
    "open_palm": HandPoseSpec("open_palm", (0.0, 0.0), (0.0, 6.8), (0.0, 14.5), 0.0, "expressive"),
    "closed_fist": HandPoseSpec("closed_fist", (0.0, 0.0), (0.0, 5.5), (0.0, 10.8), 0.0, "grip"),
    "loose_fist": HandPoseSpec("loose_fist", (0.0, 0.0), (0.5, 5.8), (1.2, 11.2), 4.0, "grip"),
    "pointing": HandPoseSpec("pointing", (0.0, 0.0), (-0.5, 5.4), (4.2, 19.2), 0.0, "gesture"),
    "waving": HandPoseSpec("waving", (0.0, 0.0), (0.0, 7.0), (0.0, 15.2), -8.0, "gesture"),
    "thumbs_up": HandPoseSpec("thumbs_up", (0.0, 0.0), (-0.4, 5.2), (14.5, -2.0), 0.0, "gesture"),
    "writing_grip": HandPoseSpec("writing_grip", (0.0, 0.0), (1.0, 5.6), (7.6, 8.2), -14.0, "tool"),
    "keyboard_rest": HandPoseSpec("keyboard_rest", (0.0, 0.0), (2.4, 4.8), (8.6, 7.2), -76.0, "computer"),
    "keyboard_press": HandPoseSpec("keyboard_press", (0.0, 0.0), (2.2, 5.4), (7.8, 9.6), -68.0, "computer"),
    "mouse_grip": HandPoseSpec("mouse_grip", (0.0, 0.0), (2.0, 5.2), (6.8, 8.4), -72.0, "computer"),
    "phone_grip": HandPoseSpec("phone_grip", (0.0, 0.0), (1.2, 6.2), (5.8, 6.5), -10.0, "device"),
    "phone_tap": HandPoseSpec("phone_tap", (0.0, 0.0), (0.4, 5.6), (5.0, 16.5), -12.0, "device"),
    "cup_grip": HandPoseSpec("cup_grip", (0.0, 0.0), (1.6, 5.8), (7.2, 5.0), -6.0, "daily"),
    "book_grip": HandPoseSpec("book_grip", (0.0, 0.0), (1.8, 6.0), (6.4, 7.8), -12.0, "daily"),
    "supporting_hand": HandPoseSpec("supporting_hand", (0.0, 0.0), (2.8, 4.6), (9.4, 6.8), -82.0, "support"),
}

SUPPORTED_HAND_POSES: tuple[str, ...] = tuple(HAND_POSE_LIBRARY.keys()) + (
    "open_hand", "fist", "thumbs_down", "holding", "gripping", "pinch",
    "typing", "writing", "touching", "palm_up", "palm_down",
    "resting_on_table", "hand_on_table", "using_mouse", "hand_on_mouse",
    "peace", "mitten", "hidden_hand", "resting_hand",
    "holding_phone", "holding_book", "holding_cup",
    "holding_cup_handle", "holding_cup_body", "holding_pen",
    "supporting_head", "hand_in_pocket",
)

_HAND_ALIASES: dict[str, str] = {
    "relaxed": "relaxed_hand",
    "round": "relaxed_hand",
    "mitten": "relaxed_hand",
    "open_hand": "open_palm",
    "fist": "closed_fist",
    "grabbing": "loose_fist",
    "gripping": "loose_fist",
    "holding": "cup_grip",
    "holding_cup": "cup_grip",
    "holding_cup_handle": "cup_grip",
    "holding_cup_body": "holding_cup_body",
    "holding_phone": "phone_grip",
    "holding_book": "book_grip",
    "holding_pen": "writing_grip",
    "writing": "writing_grip",
    "pinch": "writing_grip",
    "typing": "keyboard_press",
    "resting_on_table": "keyboard_rest",
    "hand_on_table": "keyboard_rest",
    "palm_down": "keyboard_rest",
    "palm_up": "open_palm",
    "using_mouse": "mouse_grip",
    "hand_on_mouse": "mouse_grip",
    "resting_hand": "supporting_hand",
    "resting": "supporting_hand",
    "touching": "pointing",
    "supporting_head": "supporting_hand",
    "hidden": "hidden_hand",
    "pocket": "hand_in_pocket",
}

_HAND_PATCH_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def normalize_hand_pose(pose_name: str | None) -> str:
    if not pose_name:
        return "relaxed_hand"
    key = str(pose_name).strip().lower()
    key = _HAND_ALIASES.get(key, key)
    if key in ("hidden_hand", "hand_in_pocket", "thumbs_down", "peace", "holding_cup_body"):
        return key
    return key if key in HAND_POSE_LIBRARY else "relaxed_hand"


def get_hand_pose_spec(pose_name: str | None) -> HandPoseSpec:
    hp = normalize_hand_pose(pose_name)
    return HAND_POSE_LIBRARY.get(hp, HAND_POSE_LIBRARY["relaxed_hand"])


_EXPRESSIVE_HAND_SET: frozenset[str] = frozenset({
    "pointing", "thumbs_up", "thumbs_down", "peace", "open_palm",
    "waving", "writing_grip", "keyboard_press", "phone_tap",
})


def resolve_hand_lod(scale: float, pose_name: str, hand_lod: str = "auto") -> str:
    lod = str(hand_lod or "auto").strip().lower()
    if lod in ("simple", "mitten", "expressive"):
        return lod
    if scale < 0.72 and pose_name not in ("pointing", "thumbs_up", "thumbs_down", "peace"):
        return "simple"
    if pose_name in _EXPRESSIVE_HAND_SET or scale >= 1.45:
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


def _draw_crease(
    ctx: cairo.Context,
    outline_rgb: tuple[float, float, float],
    ow: float,
    pts: tuple[tuple[float, float], ...],
) -> None:
    ctx.set_source_rgba(outline_rgb[0], outline_rgb[1], outline_rgb[2], 0.72)
    ctx.set_line_width(ow * 0.52)
    ctx.move_to(*pts[0])
    if len(pts) == 2:
        ctx.line_to(*pts[1])
    elif len(pts) >= 4:
        ctx.curve_to(*pts[1], *pts[2], *pts[3])
    ctx.stroke()


def _render_hand_shape(
    ctx: cairo.Context,
    hp: str,
    lod: str,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Vẽ 16 dáng bàn tay cartoon 2D bằng đường cong Bezier mượt nối khít khớp cổ tay (0, 0)."""
    # Cổ tay tròn liền mạch che khít đầu cẳng tay
    ctx.arc(0.0, 0.0, 4.4, 0.0, 6.2832)
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill()

    if lod == "simple":
        ctx.move_to(-4.2, -1.2)
        ctx.curve_to(-7.4, 3.0, -7.0, 12.6, 0.0, 13.4)
        ctx.curve_to(7.0, 12.6, 7.4, 3.0, 4.2, -1.2)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        return

    if hp == "relaxed_hand":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.6, 2.2, -7.8, 11.4, -1.2, 13.4)
        ctx.curve_to(3.8, 14.0, 6.6, 10.6, 6.4, 6.0)
        ctx.curve_to(9.8, 5.2, 10.4, 1.8, 7.2, 0.4)
        ctx.curve_to(5.8, -0.6, 4.8, -1.2, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((1.4, 6.2), (1.2, 9.6)))
    elif hp in ("open_palm", "waving"):
        sp = 1.12 if hp == "waving" else 1.0
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.8, 2.0, -8.4 * sp, 6.4, -7.2 * sp, 11.6)
        ctx.curve_to(-7.2 * sp, 14.6, -3.4 * sp, 14.6, -3.0 * sp, 11.4)
        ctx.line_to(-2.0 * sp, 14.2)
        ctx.curve_to(-1.8 * sp, 17.2, 2.0 * sp, 17.2, 2.2 * sp, 14.2)
        ctx.line_to(3.0 * sp, 11.6)
        ctx.curve_to(3.2 * sp, 14.4, 6.8 * sp, 14.2, 6.6 * sp, 11.0)
        ctx.curve_to(7.0, 7.6, 7.2, 5.0, 6.8, 3.8)
        ctx.curve_to(10.8 * sp, 4.0, 11.2 * sp, 0.6, 7.2, -0.2)
        ctx.curve_to(5.8, -1.0, 4.8, -1.4, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "closed_fist":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-8.2, 1.8, -8.0, 11.2, 0.0, 11.8)
        ctx.curve_to(8.0, 11.2, 8.2, 1.8, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((5.4, 3.4), (2.8, 4.8), (0.4, 5.0), (-1.2, 4.2)))
    elif hp == "loose_fist":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-8.0, 2.2, -7.8, 11.8, -0.4, 12.6)
        ctx.curve_to(6.8, 12.6, 8.4, 7.2, 7.2, 3.6)
        ctx.curve_to(9.8, 2.8, 9.6, -0.2, 6.4, -0.8)
        ctx.curve_to(5.4, -1.2, 4.8, -1.4, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((4.2, 5.0), (2.4, 6.6), (0.8, 7.2), (-0.8, 6.8)))
    elif hp in ("pointing", "phone_tap"):
        tip_y = 19.2 if hp == "pointing" else 16.8
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.8, 2.0, -7.6, 10.0, -1.2, 11.0)
        ctx.curve_to(0.4, 11.2, 1.4, 10.0, 1.8, 9.0)
        ctx.line_to(1.8, tip_y - 2.6)
        ctx.curve_to(1.8, tip_y + 1.0, 6.4, tip_y + 1.0, 6.4, tip_y - 2.6)
        ctx.line_to(6.6, 4.4)
        ctx.curve_to(9.8, 3.8, 9.8, 0.2, 6.2, -0.6)
        ctx.curve_to(5.4, -1.2, 4.8, -1.4, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-3.6, 6.8), (-0.8, 7.4)))
    elif hp in ("thumbs_up", "thumbs_down"):
        ctx.save()
        if hp == "thumbs_down":
            ctx.scale(-1.0, 1.0)
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.8, 2.2, -7.6, 11.2, 0.2, 11.6)
        ctx.curve_to(6.8, 11.4, 7.6, 5.2, 6.8, 1.6)
        ctx.line_to(14.5, 0.6)
        ctx.curve_to(17.8, 0.2, 17.6, -4.4, 14.0, -4.4)
        ctx.line_to(6.6, -3.4)
        ctx.curve_to(5.4, -2.4, 4.8, -1.8, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        ctx.restore()
    elif hp == "peace":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.4, 2.0, -7.4, 8.6, -4.6, 10.6)
        ctx.line_to(-6.0, 17.8)
        ctx.curve_to(-6.2, 20.6, -2.2, 20.6, -1.8, 17.6)
        ctx.line_to(0.0, 11.8)
        ctx.line_to(1.8, 17.6)
        ctx.curve_to(2.2, 20.6, 6.2, 20.6, 6.0, 17.8)
        ctx.line_to(5.2, 9.8)
        ctx.curve_to(7.8, 6.4, 7.6, 1.6, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "writing_grip":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.6, 2.6, -7.0, 10.4, 0.2, 11.2)
        ctx.curve_to(5.8, 11.8, 9.4, 9.6, 9.4, 6.6)
        ctx.curve_to(9.4, 4.4, 6.0, 4.0, 4.6, 5.2)
        ctx.curve_to(7.6, 3.6, 9.4, 1.2, 7.0, -0.8)
        ctx.curve_to(5.6, -1.4, 4.8, -1.4, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "keyboard_rest":
        # Lòng bàn tay đặt phẳng tự nhiên trên vùng nghỉ phím, các ngón thả lỏng hướng về phím
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.6, 1.6, -8.4, 6.6, -5.6, 9.2)
        ctx.curve_to(-1.2, 10.6, 5.8, 10.4, 9.2, 8.0)
        ctx.curve_to(10.8, 6.2, 9.6, 2.6, 6.6, 1.8)
        ctx.curve_to(6.0, -0.4, 5.0, -1.2, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((2.0, 6.2), (6.4, 6.4)))
    elif hp == "keyboard_press":
        # Lòng bàn tay khum nhẹ + ngón gõ chúi xuống chạm phím (không nắm đấm)
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.4, 1.8, -7.8, 7.4, -4.6, 10.2)
        ctx.curve_to(-1.6, 11.2, 2.2, 10.4, 4.4, 9.8)
        ctx.curve_to(6.2, 12.0, 9.4, 11.8, 9.4, 8.8)
        ctx.curve_to(9.6, 5.2, 7.8, 1.8, 5.8, 0.8)
        ctx.curve_to(5.2, -0.6, 4.8, -1.2, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((2.2, 5.8), (5.2, 7.4)))
    elif hp == "mouse_grip":
        # Bàn tay khum vòm tròn ôm lưng chuột, ngón cái tì cạnh bên
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-8.2, 1.0, -9.2, 8.4, -4.4, 11.6)
        ctx.curve_to(1.0, 13.2, 7.6, 11.6, 8.8, 6.6)
        ctx.curve_to(9.4, 2.6, 7.2, -0.6, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((0.2, 3.8), (0.4, 7.4), (0.4, 9.6), (0.2, 11.0)))
    elif hp == "phone_grip":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.8, 2.0, -7.6, 12.0, -0.6, 13.6)
        ctx.curve_to(4.8, 14.2, 7.8, 11.8, 7.2, 8.0)
        ctx.curve_to(10.6, 6.0, 10.8, 1.4, 7.4, 0.0)
        ctx.curve_to(6.0, -1.0, 5.0, -1.4, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "cup_grip":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.8, 1.8, -7.6, 9.8, -1.0, 10.8)
        ctx.curve_to(3.8, 11.2, 5.8, 8.6, 5.4, 6.4)
        ctx.curve_to(8.8, 6.8, 10.2, 4.2, 9.4, 1.6)
        ctx.curve_to(8.4, -1.0, 5.8, -1.4, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((4.2, 3.4), (2.8, 5.2)))
    elif hp == "holding_cup_body":
        ctx.move_to(-4.3, -1.4)
        ctx.curve_to(-8.4, 2.0, -8.4, 11.2, -1.0, 12.8)
        ctx.curve_to(5.4, 14.0, 9.4, 11.6, 9.4, 8.4)
        ctx.curve_to(9.4, 5.8, 5.2, 5.2, 4.0, 6.4)
        ctx.curve_to(3.4, 4.6, 4.2, 2.4, 6.0, 1.8)
        ctx.curve_to(9.6, 1.2, 9.4, -1.4, 4.3, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "book_grip":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-8.2, 2.0, -8.2, 11.2, -1.0, 12.8)
        ctx.curve_to(5.2, 14.0, 9.2, 11.6, 9.2, 8.6)
        ctx.curve_to(9.2, 6.2, 4.6, 5.8, 3.6, 7.0)
        ctx.curve_to(3.0, 5.2, 3.6, 3.0, 5.6, 2.2)
        ctx.curve_to(9.6, 1.6, 9.6, -1.4, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "supporting_hand":
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-8.4, 1.4, -9.2, 6.4, -5.8, 8.8)
        ctx.curve_to(-0.8, 10.4, 6.8, 10.2, 10.4, 7.6)
        ctx.curve_to(11.6, 5.6, 9.8, 2.0, 6.8, 1.4)
        ctx.curve_to(6.0, -0.4, 5.0, -1.2, 4.2, -1.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    else:
        ctx.move_to(-4.2, -1.4)
        ctx.curve_to(-7.4, 2.2, -7.2, 11.6, -0.4, 13.2)
        ctx.curve_to(5.6, 13.6, 7.6, 9.2, 6.8, 4.4)
        ctx.curve_to(9.8, 3.8, 10.0, 0.8, 6.8, -0.2)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _get_cached_hand_patch(
    hp: str,
    lod: str,
    side_sign: float,
    view: str,
    s_q: float,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
) -> tuple[Image.Image, float]:
    """Cache vector hand patch tránh dựng lại Bezier geometry dư thừa mỗi frame."""
    flip_s = 1.0 if side_sign >= 0 else -1.0
    key = (hp, lod, flip_s, view, s_q, skin_rgb, outline_rgb)
    cached = _HAND_PATCH_CACHE.get(key)
    half = int(math.ceil(28.0 * s_q))
    if cached is not None:
        return cached, float(half)

    dim = half * 2
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, dim, dim)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.translate(half, half)
    ctx.scale(s_q * flip_s, s_q)
    _render_hand_shape(ctx, hp, lod, skin_rgb, outline_rgb, 2.7)
    if view == "back" and lod != "simple":
        _draw_crease(ctx, outline_rgb, 1.8, ((-2.8, 5.2), (2.8, 5.2)))

    patch = style_lib.surface_to_pil(surf)
    if len(_HAND_PATCH_CACHE) > 256:
        _HAND_PATCH_CACHE.clear()
    _HAND_PATCH_CACHE[key] = patch
    return patch, float(half)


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
    """Vẽ bàn tay Vector Hand System V2 nối liền cổ tay (dùng vector patch cache hoặc Bezier trực tiếp)."""
    hp = normalize_hand_pose(pose_name)
    if hp in ("hidden_hand", "hand_in_pocket"):
        return

    lod = resolve_hand_lod(scale * hand_scale, hp, hand_lod)
    s = scale * hand_scale
    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(wrist_rotation_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)
    _render_hand_shape(ctx, hp, lod, skin_rgb, outline_rgb, 2.7)
    if view == "back" and lod != "simple":
        _draw_crease(ctx, outline_rgb, 1.8, ((-2.8, 5.2), (2.8, 5.2)))
    ctx.restore()


draw_vector_hand_v3 = draw_vector_hand_v2
