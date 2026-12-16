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


# 20 tư thế bàn tay Rubber Hose Cartoon chuẩn V9.7.2 (3 ngón thường + 1 ngón cái + cuff cổ tay)
RUBBER_HOSE_20_POSES: tuple[str, ...] = (
    "relaxed_hand",     # 1. Thả lỏng
    "open_palm",        # 2. Mở lòng bàn tay
    "closed_fist",      # 3. Nắm đấm
    "pointing",         # 4. Chỉ tay
    "waving",           # 5. Vẫy tay
    "thumbs_up",        # 6. Giơ ngón cái
    "hand_on_hip",      # 7. Chống hông
    "chin_rest",        # 8. Chống cằm
    "phone_grip",       # 9. Cầm điện thoại
    "phone_tap",        # 10. Vuốt điện thoại
    "keyboard_press",   # 11. Gõ bàn phím
    "mouse_grip",       # 12. Cầm chuột
    "writing_grip",     # 13. Cầm bút
    "cup_grip",         # 14. Cầm cốc
    "book_grip",        # 15. Cầm sách
    "spoon_grip",       # 16. Cầm thìa
    "pickup_grip",      # 17. Nhặt đồ vật
    "supporting_hand",  # 18. Chống tay lên bàn
    "walk_fist",        # 19. Nắm tay khi đi bộ
    "talking_gesture",  # 20. Bàn tay khi đang nói chuyện
)

HAND_POSE_LIBRARY: dict[str, HandPoseSpec] = {
    "relaxed_hand": HandPoseSpec("relaxed_hand", (0.0, 0.0), (0.0, 6.2), (0.0, 14.5), 0.0, "idle"),
    "open_palm": HandPoseSpec("open_palm", (0.0, 0.0), (0.0, 6.8), (0.0, 16.2), 0.0, "expressive"),
    "closed_fist": HandPoseSpec("closed_fist", (0.0, 0.0), (0.0, 5.5), (0.0, 10.8), 0.0, "grip"),
    "loose_fist": HandPoseSpec("loose_fist", (0.0, 0.0), (0.5, 5.8), (1.2, 11.2), 4.0, "grip"),
    "pointing": HandPoseSpec("pointing", (0.0, 0.0), (-0.5, 5.4), (3.8, 19.8), 0.0, "gesture"),
    "waving": HandPoseSpec("waving", (0.0, 0.0), (0.0, 7.0), (0.0, 16.4), -8.0, "gesture"),
    "thumbs_up": HandPoseSpec("thumbs_up", (0.0, 0.0), (-0.4, 5.2), (4.5, -8.5), 0.0, "gesture"),
    "hand_on_hip": HandPoseSpec("hand_on_hip", (0.0, 0.0), (0.8, 5.4), (-5.2, 7.8), 18.0, "pose"),
    "chin_rest": HandPoseSpec("chin_rest", (0.0, 0.0), (0.6, 5.6), (3.4, 15.2), -12.0, "pose"),
    "writing_grip": HandPoseSpec("writing_grip", (0.0, 0.0), (1.0, 5.6), (7.6, 8.2), -14.0, "tool"),
    "keyboard_rest": HandPoseSpec("keyboard_rest", (0.0, 0.0), (2.4, 4.8), (8.6, 7.2), -76.0, "computer"),
    "keyboard_press": HandPoseSpec("keyboard_press", (0.0, 0.0), (2.2, 5.4), (7.8, 9.6), -68.0, "computer"),
    "mouse_grip": HandPoseSpec("mouse_grip", (0.0, 0.0), (2.0, 5.2), (6.8, 8.4), -72.0, "computer"),
    "phone_grip": HandPoseSpec("phone_grip", (0.0, 0.0), (1.2, 6.2), (5.8, 6.5), -10.0, "device"),
    "phone_tap": HandPoseSpec("phone_tap", (0.0, 0.0), (0.4, 5.6), (5.0, 16.5), -12.0, "device"),
    "cup_grip": HandPoseSpec("cup_grip", (0.0, 0.0), (1.6, 5.8), (7.2, 5.0), -6.0, "daily"),
    "book_grip": HandPoseSpec("book_grip", (0.0, 0.0), (1.8, 6.0), (6.4, 7.8), -12.0, "daily"),
    "spoon_grip": HandPoseSpec("spoon_grip", (0.0, 0.0), (1.4, 5.4), (7.4, 6.2), -10.0, "daily"),
    "pickup_grip": HandPoseSpec("pickup_grip", (0.0, 0.0), (0.4, 6.0), (1.2, 13.4), 0.0, "action"),
    "supporting_hand": HandPoseSpec("supporting_hand", (0.0, 0.0), (2.8, 4.6), (9.4, 6.8), -82.0, "support"),
    "walk_fist": HandPoseSpec("walk_fist", (0.0, 0.0), (0.2, 5.6), (0.6, 11.4), 4.0, "locomotion"),
    "talking_gesture": HandPoseSpec("talking_gesture", (0.0, 0.0), (0.6, 6.4), (6.8, 12.2), -10.0, "expressive"),
}

SUPPORTED_HAND_POSES: tuple[str, ...] = tuple(HAND_POSE_LIBRARY.keys()) + (
    "open_hand", "fist", "thumbs_down", "holding", "gripping", "pinch",
    "typing", "writing", "touching", "palm_up", "palm_down",
    "resting_on_table", "hand_on_table", "using_mouse", "hand_on_mouse",
    "peace", "mitten", "hidden_hand", "resting_hand",
    "holding_phone", "holding_book", "holding_cup",
    "holding_cup_handle", "holding_cup_body", "holding_pen",
    "supporting_head", "hand_in_pocket",
    "talking", "speaking", "chong_hong", "chong_cam", "holding_spoon", "pickup",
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
    "holding_spoon": "spoon_grip",
    "pickup": "pickup_grip",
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
    "supporting_head": "chin_rest",
    "chong_cam": "chin_rest",
    "chong_hong": "hand_on_hip",
    "talking": "talking_gesture",
    "speaking": "talking_gesture",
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
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(ow * 0.78)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(*pts[0])
    if len(pts) == 2:
        ctx.line_to(*pts[1])
    elif len(pts) >= 4:
        ctx.curve_to(*pts[1], *pts[2], *pts[3])
    ctx.stroke()


def _draw_wrist_cuff(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Vòng bo cổ tay nhỏ, đặc ruột (không vẽ vòng tròn rỗng) nối liền với ống tay."""
    ctx.move_to(-4.1, -1.2)
    ctx.curve_to(-5.0, -1.2, -5.1, 1.0, -3.8, 1.4)
    ctx.curve_to(-1.4, 1.8, 1.4, 1.8, 3.8, 1.4)
    ctx.curve_to(5.1, 1.0, 5.0, -1.2, 4.1, -1.2)
    ctx.curve_to(1.5, -1.7, -1.5, -1.7, -4.1, -1.2)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow * 0.88)


def _render_hand_shape(
    ctx: cairo.Context,
    hp: str,
    lod: str,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Vẽ 16+ dáng bàn tay găng cartoon 4 ngón (3 ngón + 1 ngón cái) có cuff cổ tay chuẩn ảnh mẫu."""
    if lod == "simple":
        ctx.move_to(-4.4, 0.2)
        ctx.curve_to(-7.4, 3.6, -6.8, 13.4, 0.0, 14.2)
        ctx.curve_to(6.8, 13.4, 7.4, 3.6, 4.4, 0.2)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_wrist_cuff(ctx, skin_rgb, outline_rgb, ow)
        return

    if hp == "relaxed_hand":
        # Tay thả lỏng rũ xuống (giống góc dưới phải ảnh mẫu): 3 ngón rũ mềm + ngón cái đặt bên
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-6.6, 3.4, -6.8, 8.6, -5.8, 14.2)
        ctx.curve_to(-5.6, 16.4, -2.8, 16.4, -2.6, 14.0)
        ctx.line_to(-2.2, 10.6)
        ctx.line_to(-1.8, 15.2)
        ctx.curve_to(-1.6, 17.6, 1.4, 17.6, 1.6, 15.0)
        ctx.line_to(2.0, 10.6)
        ctx.line_to(2.4, 14.2)
        ctx.curve_to(2.6, 16.4, 5.4, 16.2, 5.4, 13.6)
        ctx.curve_to(5.8, 10.2, 5.8, 7.2, 5.4, 5.6)
        ctx.curve_to(8.8, 5.8, 9.6, 2.8, 6.4, 1.0)
        ctx.curve_to(5.4, 0.4, 4.8, 0.4, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp in ("open_palm", "waving"):
        # Xòe 4 ngón tròn đầy (1 ngón cái xòe + 3 ngón tròn mập kiểu găng cartoon)
        sp = 1.12 if hp == "waving" else 1.0
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.4, 2.8, -8.2 * sp, 6.2, -7.2 * sp, 12.2)
        ctx.curve_to(-7.0 * sp, 15.0, -3.6 * sp, 15.0, -3.2 * sp, 12.0)
        ctx.line_to(-2.6 * sp, 8.6)
        ctx.line_to(-2.0 * sp, 13.8)
        ctx.curve_to(-1.8 * sp, 16.8, 1.8 * sp, 16.8, 2.0 * sp, 13.8)
        ctx.line_to(2.6 * sp, 8.6)
        ctx.line_to(3.2 * sp, 12.4)
        ctx.curve_to(3.6 * sp, 15.2, 6.8 * sp, 14.8, 6.6 * sp, 11.8)
        ctx.curve_to(6.8, 8.4, 6.4, 6.2, 6.0, 5.0)
        ctx.curve_to(10.8 * sp, 5.4, 11.8 * sp, 1.8, 7.6, 0.4)
        ctx.curve_to(6.0, 0.0, 5.0, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-2.0, 5.4), (0.0, 6.0), (1.8, 5.6), (3.0, 4.6)))
    elif hp == "closed_fist":
        # Nắm đấm găng cartoon: 3 đốt ngón tròn xếp hàng + ngón cái vắt ngang phía trước
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.6, 2.2, -8.2, 7.4, -6.2, 10.6)
        ctx.curve_to(-4.2, 12.2, -2.2, 12.0, -1.8, 10.6)
        ctx.curve_to(-1.2, 12.4, 1.6, 12.4, 2.2, 10.6)
        ctx.curve_to(2.8, 12.2, 5.4, 11.8, 6.4, 9.8)
        ctx.curve_to(8.0, 6.8, 7.4, 2.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((5.4, 4.4), (2.4, 5.8), (-0.8, 5.8), (-3.2, 4.8)))
        _draw_crease(ctx, outline_rgb, ow, ((-2.0, 7.2), (-1.8, 10.4)))
        _draw_crease(ctx, outline_rgb, ow, ((2.2, 7.2), (2.2, 10.4)))
    elif hp == "loose_fist":
        # Nắm hờ rũ xuống (giống hàng 3 cái thứ 3 ảnh mẫu)
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.8, 2.6, -8.4, 9.2, -5.6, 12.0)
        ctx.curve_to(-3.6, 13.0, -1.6, 12.4, -1.0, 11.4)
        ctx.curve_to(-0.2, 13.0, 2.2, 13.0, 2.8, 11.4)
        ctx.curve_to(3.8, 12.8, 6.4, 12.0, 6.8, 9.4)
        ctx.curve_to(8.6, 5.8, 7.6, 2.0, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-4.4, 7.4), (-3.4, 9.6), (-1.6, 10.8), (-1.0, 11.4)))
        _draw_crease(ctx, outline_rgb, ow, ((2.8, 8.2), (2.8, 11.2)))
    elif hp in ("pointing", "phone_tap"):
        # Ngón trỏ mập tròn chỉ thẳng + ngón cái và 2 ngón sau cuộn tròn gọn
        tip_y = 19.6 if hp == "pointing" else 17.2
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.6, 2.4, -7.8, 9.4, -3.4, 10.8)
        ctx.curve_to(-0.8, 11.4, 0.8, 10.2, 1.2, 8.8)
        ctx.line_to(1.4, tip_y - 2.4)
        ctx.curve_to(1.4, tip_y + 1.0, 5.8, tip_y + 1.0, 5.8, tip_y - 2.4)
        ctx.line_to(5.8, 5.2)
        ctx.curve_to(9.8, 4.8, 10.2, 1.2, 6.6, 0.2)
        ctx.curve_to(5.4, 0.0, 4.8, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-5.2, 5.6), (-2.6, 6.6), (-0.8, 6.6), (0.6, 5.8)))
        _draw_crease(ctx, outline_rgb, ow, ((-4.4, 8.4), (-1.4, 9.0)))
    elif hp in ("thumbs_up", "thumbs_down"):
        # Ngón cái mập tròn dựng thẳng lên + 3 ngón cuộn tròn xếp tầng (giống hàng 2 cái 1 ảnh mẫu)
        ctx.save()
        if hp == "thumbs_down":
            ctx.scale(1.0, -1.0)
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.4, 2.4, -7.6, 10.8, -1.4, 11.4)
        ctx.curve_to(3.8, 11.8, 6.8, 9.8, 6.4, 7.6)
        ctx.curve_to(7.8, 6.4, 7.6, 4.2, 6.0, 3.6)
        ctx.curve_to(7.2, 2.4, 6.6, 0.6, 5.0, 0.2)
        ctx.line_to(6.8, -5.8)
        ctx.curve_to(7.6, -9.4, 3.0, -10.2, 2.0, -6.4)
        ctx.line_to(0.8, -0.6)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((0.2, 3.6), (3.4, 3.6), (5.0, 3.6), (6.0, 3.6)))
        _draw_crease(ctx, outline_rgb, ow, ((0.2, 7.4), (3.4, 7.4), (5.0, 7.4), (6.2, 7.4)))
        ctx.restore()
    elif hp == "peace":
        # Hai ngón chữ V tròn đầy + ngón cái đè lên ngón cuộn (giống hàng trên cái thứ 6 ảnh mẫu)
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.4, 2.4, -7.4, 8.4, -4.4, 10.2)
        ctx.line_to(-5.8, 17.8)
        ctx.curve_to(-6.2, 20.8, -2.0, 20.8, -1.6, 17.6)
        ctx.line_to(0.0, 11.2)
        ctx.line_to(1.6, 17.6)
        ctx.curve_to(2.0, 20.8, 6.2, 20.8, 5.8, 17.8)
        ctx.line_to(4.8, 9.6)
        ctx.curve_to(7.8, 6.6, 7.4, 2.0, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-4.2, 6.4), (-1.4, 7.6), (1.4, 7.6), (4.2, 6.4)))
    elif hp == "writing_grip":
        # Chụm ngón cái & ngón trỏ tròn giữ bút + 2 ngón còn lại cong (giống dáng OK/pinch ảnh mẫu)
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.4, 2.8, -7.2, 10.4, -0.4, 11.6)
        ctx.curve_to(5.4, 12.2, 9.0, 10.0, 9.0, 6.8)
        ctx.curve_to(9.0, 4.4, 5.4, 4.0, 4.4, 5.2)
        ctx.curve_to(7.6, 3.8, 9.4, 1.2, 6.8, -0.4)
        ctx.curve_to(5.4, -0.8, 4.6, 0.0, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-3.2, 6.8), (-0.8, 8.2), (1.4, 8.4), (3.2, 7.6)))
    elif hp == "keyboard_rest":
        # Bàn tay găng úp phẳng đặt trên bàn phím
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.4, 2.0, -8.2, 6.8, -5.2, 9.2)
        ctx.curve_to(-0.8, 10.6, 6.0, 10.4, 9.8, 7.8)
        ctx.curve_to(11.4, 6.0, 10.0, 2.6, 6.6, 1.8)
        ctx.curve_to(5.6, 0.4, 4.8, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((2.4, 6.2), (7.4, 6.4)))
    elif hp == "keyboard_press":
        # Bàn tay găng khum nhẹ + ngón trỏ/giữa nhấn xuống phím
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.2, 2.2, -7.6, 7.4, -4.4, 9.8)
        ctx.curve_to(-1.2, 10.8, 2.4, 10.0, 4.4, 9.2)
        ctx.curve_to(6.2, 12.2, 9.8, 12.0, 9.8, 8.8)
        ctx.curve_to(10.0, 5.2, 7.8, 2.0, 5.6, 1.0)
        ctx.curve_to(4.8, 0.2, 4.6, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((2.2, 5.8), (5.6, 7.4)))
    elif hp == "mouse_grip":
        # Bàn tay găng khum vòm tròn ôm lưng chuột
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.8, 1.8, -8.6, 8.2, -4.0, 11.2)
        ctx.curve_to(1.2, 12.6, 7.6, 11.0, 8.6, 6.4)
        ctx.curve_to(9.0, 2.6, 6.8, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((0.6, 4.2), (0.8, 7.4), (0.8, 9.4), (0.6, 10.8)))
    elif hp == "phone_grip":
        # Ngón cái tròn đỡ cạnh trước, 3 ngón ôm lưng điện thoại
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.6, 2.4, -7.4, 11.6, -0.6, 13.2)
        ctx.curve_to(4.8, 13.8, 7.6, 11.4, 6.8, 7.8)
        ctx.curve_to(10.6, 6.0, 10.8, 1.4, 7.2, 0.2)
        ctx.curve_to(5.6, -0.4, 4.8, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-3.2, 7.4), (1.8, 7.8)))
    elif hp == "cup_grip":
        # Bàn tay găng cầm quai cốc
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.6, 2.2, -7.4, 9.8, -1.0, 10.8)
        ctx.curve_to(3.8, 11.2, 5.8, 8.6, 5.4, 6.4)
        ctx.curve_to(8.8, 6.8, 10.2, 4.2, 9.4, 1.6)
        ctx.curve_to(8.2, -0.4, 5.6, 0.0, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((4.2, 3.8), (2.4, 5.4)))
    elif hp == "holding_cup_body":
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-8.0, 2.4, -8.0, 11.0, -1.0, 12.6)
        ctx.curve_to(5.2, 13.6, 9.0, 11.4, 9.0, 8.2)
        ctx.curve_to(9.0, 5.6, 5.2, 5.2, 4.0, 6.2)
        ctx.curve_to(3.4, 4.6, 4.0, 2.4, 5.8, 1.8)
        ctx.curve_to(9.2, 1.2, 9.0, -0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "book_grip":
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.8, 2.4, -7.8, 11.0, -1.0, 12.6)
        ctx.curve_to(5.0, 13.6, 8.8, 11.4, 8.8, 8.4)
        ctx.curve_to(8.8, 6.0, 4.6, 5.6, 3.6, 6.8)
        ctx.curve_to(3.0, 5.2, 3.6, 3.0, 5.4, 2.2)
        ctx.curve_to(9.2, 1.6, 9.2, -0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "supporting_hand":
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-8.0, 1.8, -8.8, 6.2, -5.4, 8.6)
        ctx.curve_to(-0.8, 10.0, 6.6, 9.8, 10.2, 7.4)
        ctx.curve_to(11.4, 5.4, 9.6, 2.0, 6.6, 1.4)
        ctx.curve_to(5.6, 0.4, 4.8, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((2.4, 5.8), (7.0, 6.0)))
    elif hp == "hand_on_hip":
        # Chống hông: bàn tay gập ngang ôm eo, ngón cái hướng ra sau, 3 ngón khum tì vào hông
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.8, 1.8, -9.2, 5.8, -7.2, 9.0)
        ctx.curve_to(-5.4, 10.6, -2.6, 10.2, -1.8, 8.8)
        ctx.curve_to(-0.4, 10.4, 2.8, 10.2, 4.2, 8.2)
        ctx.curve_to(6.6, 7.6, 8.2, 5.2, 6.4, 2.6)
        ctx.curve_to(5.4, 1.0, 4.6, 0.4, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-4.4, 4.6), (-1.4, 5.4), (1.4, 5.2), (3.4, 4.2)))
    elif hp == "chin_rest":
        # Chống cằm: ngón cái duỗi tựa má/cằm, ngón trỏ đỡ dưới cằm, 2 ngón sau khum gọn
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.2, 2.4, -7.0, 8.8, -2.0, 9.8)
        ctx.curve_to(-0.2, 10.2, 0.8, 9.2, 1.0, 8.2)
        ctx.line_to(1.4, 14.6)
        ctx.curve_to(1.6, 17.2, 5.2, 17.0, 5.2, 14.2)
        ctx.line_to(5.4, 8.6)
        ctx.curve_to(8.2, 10.2, 10.6, 8.2, 9.2, 5.2)
        ctx.curve_to(8.0, 2.6, 6.0, 0.6, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-4.0, 6.0), (-1.2, 6.8)))
    elif hp == "spoon_grip":
        # Cầm thìa: ngón cái đè trên cán thìa, 3 ngón khum gọn ôm cán từ dưới
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.4, 2.2, -7.2, 9.6, -1.2, 10.4)
        ctx.curve_to(3.6, 10.8, 6.2, 8.8, 5.8, 6.2)
        ctx.curve_to(9.2, 5.8, 10.0, 2.8, 7.2, 1.2)
        ctx.curve_to(5.8, 0.4, 4.8, 0.2, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-3.2, 5.2), (0.4, 6.0), (3.4, 5.8), (5.2, 4.8)))
    elif hp == "pickup_grip":
        # Nhặt đồ vật: 3 ngón chúi xuống chụm đón vật, ngón cái đối diện tạo khe kẹp
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.2, 2.6, -7.4, 8.2, -5.2, 12.6)
        ctx.curve_to(-4.4, 14.8, -1.4, 14.6, -1.2, 12.2)
        ctx.line_to(-0.8, 13.4)
        ctx.curve_to(-0.4, 15.8, 2.8, 15.6, 2.8, 12.8)
        ctx.line_to(3.2, 9.0)
        ctx.curve_to(5.4, 11.4, 8.8, 10.4, 8.4, 7.4)
        ctx.curve_to(8.0, 3.8, 6.0, 1.0, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-2.8, 6.4), (0.6, 7.2)))
    elif hp == "walk_fist":
        # Nắm tay khi đi bộ: nắm nhẹ tự nhiên đánh tay, ngón cái đặt cạnh trước, 3 đốt ngón bo mềm
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.4, 2.4, -7.8, 8.6, -5.2, 11.2)
        ctx.curve_to(-3.2, 12.4, -1.2, 12.0, -0.8, 10.8)
        ctx.curve_to(0.0, 12.6, 2.4, 12.4, 3.0, 10.8)
        ctx.curve_to(4.2, 12.0, 6.4, 11.0, 6.6, 8.6)
        ctx.curve_to(8.2, 5.2, 7.2, 1.8, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((4.8, 4.2), (2.2, 5.6), (-0.4, 5.8), (-2.6, 5.0)))
    elif hp == "talking_gesture":
        # Bàn tay khi đang nói chuyện: xòe nhẹ diễn cảm (ngón cái nâng, 3 ngón hơi cong mềm)
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.0, 2.6, -7.2, 6.8, -5.6, 11.6)
        ctx.curve_to(-5.2, 14.0, -2.4, 14.0, -2.0, 11.4)
        ctx.line_to(-1.2, 8.6)
        ctx.line_to(-0.4, 13.4)
        ctx.curve_to(0.0, 16.0, 3.0, 15.8, 3.2, 13.2)
        ctx.line_to(3.6, 8.4)
        ctx.line_to(4.6, 11.4)
        ctx.curve_to(5.2, 13.8, 7.8, 13.0, 7.4, 10.2)
        ctx.curve_to(7.4, 7.2, 6.8, 5.2, 6.2, 4.2)
        ctx.curve_to(10.2, 3.8, 10.8, 0.4, 6.8, -0.4)
        ctx.curve_to(5.4, -0.6, 4.8, 0.0, 4.2, 0.4)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        _draw_crease(ctx, outline_rgb, ow, ((-1.8, 5.6), (0.8, 6.2), (3.0, 5.8), (4.6, 4.8)))
    else:
        ctx.move_to(-4.2, 0.4)
        ctx.curve_to(-7.2, 2.6, -7.0, 11.2, -0.4, 12.8)
        ctx.curve_to(5.2, 13.2, 7.2, 9.0, 6.4, 4.4)
        ctx.curve_to(9.4, 3.8, 9.6, 1.0, 6.4, 0.2)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)

    # Luôn vẽ vòng cổ tay găng cartoon (cuff) ở khớp cổ tay (0, 0)
    _draw_wrist_cuff(ctx, skin_rgb, outline_rgb, ow)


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
    _render_hand_shape(ctx, hp, lod, skin_rgb, outline_rgb, 2.1)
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
    s = scale * hand_scale * 1.48
    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(wrist_rotation_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)
    _render_hand_shape(ctx, hp, lod, skin_rgb, outline_rgb, 1.65)
    if view == "back" and lod != "simple":
        _draw_crease(ctx, outline_rgb, 1.8, ((-2.8, 5.2), (2.8, 5.2)))
    ctx.restore()


draw_vector_hand_v3 = draw_vector_hand_v2
