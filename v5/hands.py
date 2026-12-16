"""Vector Hand System V9.2 — Simple Cartoon Glove / Minimal Vector Hand with 3 LODs & Unified Silhouettes."""

from __future__ import annotations

import math

import cairo

SUPPORTED_HAND_POSES: tuple[str, ...] = (
    "relaxed_hand",
    "open_hand",
    "open_palm",
    "fist",
    "closed_fist",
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
    "resting_on_table",
    "hand_on_table",
    "using_mouse",
    "hand_on_mouse",
    "peace",
    "mitten",
    "hidden_hand",
    "resting_hand",
    "holding_phone",
    "holding_book",
    "holding_cup",
    "holding_cup_handle",
    "holding_cup_body",
    "holding_pen",
    "supporting_head",
    "hand_in_pocket",
)

_HAND_ALIASES: dict[str, str] = {
    "relaxed": "relaxed_hand",
    "round": "mitten",
    "open_palm": "open_hand",
    "closed_fist": "fist",
    "grabbing": "gripping",
    "hidden": "hidden_hand",
    "pocket": "hand_in_pocket",
    "resting": "resting_hand",
    "hand_on_table": "resting_on_table",
    "hand_on_mouse": "using_mouse",
}

_EXPRESSIVE_GESTURES: set[str] = {
    "pointing",
    "touching",
    "peace",
    "thumbs_up",
    "thumbs_down",
    "pinch",
    "writing",
    "holding_pen",
    "open_hand",
    "waving",
}


def normalize_hand_pose(pose_name: str | None) -> str:
    if not pose_name:
        return "relaxed_hand"
    key = str(pose_name).strip().lower()
    key = _HAND_ALIASES.get(key, key)
    return key if key in SUPPORTED_HAND_POSES else "relaxed_hand"


def resolve_hand_lod(scale: float, pose_name: str, hand_lod: str = "auto") -> str:
    """Chọn LOD: simple (cảnh xa), mitten (mặc định trung cảnh), expressive (cận cảnh / cử chỉ ngón)."""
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


def _draw_simple_bean(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    width_mul: float = 1.0,
    length_mul: float = 1.0,
) -> None:
    """LOD 1 Simple: bàn tay dạng hạt đậu / oval liền cổ tay, không nét thừa."""
    w = 6.6 * width_mul
    h = 13.8 * length_mul
    ctx.move_to(-4.2, -1.5)
    ctx.curve_to(-w * 1.05, h * 0.25, -w * 0.95, h * 0.96, 0.0, h)
    ctx.curve_to(w * 0.95, h * 0.96, w * 1.05, h * 0.25, 4.2, -1.5)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _draw_unified_mitten(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    width_mul: float = 1.0,
    length_mul: float = 1.0,
    thumb_out: float = 1.0,
) -> None:
    """LOD 2 Standard Mitten: một đường viền liền khối gồm lòng bàn tay bo tròn + ngón cái mượt."""
    w = 7.2 * width_mul
    h = 14.5 * length_mul
    tw = (11.2 if thumb_out >= 1.0 else 9.6) * width_mul
    ctx.move_to(-4.3, -1.8)
    # Cạnh ngoài (út) vòng xuống đầu ngón bo tròn
    ctx.curve_to(-w * 1.02, h * 0.30, -w * 0.96, h * 0.95, -0.4, h)
    # Đầu khối ngón vòng sang cạnh trong tới gốc ngón cái
    ctx.curve_to(w * 0.78, h * 0.98, w * 0.98, h * 0.56, w * 0.88, h * 0.34)
    # Ngón cái liền khối vươn nhẹ sang +X
    ctx.curve_to(tw * 1.08, h * 0.32, tw * 1.12, h * 0.06, w * 0.76, h * 0.02)
    ctx.curve_to(w * 0.68, -0.8, 4.8, -1.5, 4.3, -1.8)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _draw_expressive_open(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    spread: float = 1.0,
) -> None:
    """LOD 3 Expressive Open Palm / Waving: 1 đường viền liền mạch tối đa 4 ngón bo tròn đều đặn."""
    sp = spread
    ctx.move_to(-4.3, -1.6)
    # Cạnh ngoài lòng bàn tay -> 3 ngón tròn đều
    ctx.curve_to(-7.8, 2.0, -8.2 * sp, 6.2, -7.2 * sp, 11.4)
    ctx.curve_to(-7.4 * sp, 14.4, -3.6 * sp, 14.4, -3.2 * sp, 11.2)
    ctx.line_to(-2.2 * sp, 13.8)
    ctx.curve_to(-2.0 * sp, 16.8, 2.0 * sp, 16.8, 2.2 * sp, 13.8)
    ctx.line_to(3.0 * sp, 11.4)
    ctx.curve_to(3.2 * sp, 14.4, 6.8 * sp, 14.2, 6.6 * sp, 11.0)
    ctx.curve_to(7.0, 7.6, 7.2, 5.0, 6.8, 3.8)
    # Ngón cái bo tròn liền khối
    ctx.curve_to(10.6 * sp, 4.2, 11.0 * sp, 0.8, 7.2, 0.0)
    ctx.curve_to(6.0, -0.9, 4.9, -1.5, 4.3, -1.6)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _draw_closed_fist(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Nắm đấm cartoon gọn gàng với nếp ngón cái ngắn & rõ."""
    ctx.move_to(-4.3, -1.5)
    ctx.curve_to(-8.2, 1.8, -8.0, 11.8, 0.0, 12.4)
    ctx.curve_to(8.0, 11.8, 8.4, 2.0, 4.4, -1.5)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(ow * 0.68)
    ctx.move_to(5.4, 3.6)
    ctx.curve_to(3.0, 5.0, 0.6, 5.2, -0.8, 4.4)
    ctx.stroke()


def _draw_pointing(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    tip_len: float = 19.5,
) -> None:
    """Chỉ tay / chạm: một silhouette liền khối với ngón trỏ vươn thẳng theo trục cẳng tay."""
    ctx.move_to(-4.3, -1.5)
    ctx.curve_to(-7.8, 2.0, -7.6, 10.2, -1.4, 11.2)
    ctx.curve_to(0.4, 11.4, 1.4, 10.2, 1.8, 9.2)
    # Ngón trỏ vươn dài đầu bo tròn
    ctx.line_to(1.8, tip_len - 2.6)
    ctx.curve_to(1.8, tip_len + 1.0, 6.4, tip_len + 1.0, 6.4, tip_len - 2.6)
    ctx.line_to(6.6, 4.6)
    # Ngón cái gập gọn bên cạnh
    ctx.curve_to(9.8, 4.0, 9.8, 0.4, 6.2, -0.4)
    ctx.curve_to(5.4, -1.2, 4.8, -1.5, 4.3, -1.5)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _draw_thumbs_up(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    flip_y: bool = False,
) -> None:
    """Thumbs up/down: nắm tay gọn kết hợp ngón cái giơ lên liền khối."""
    ctx.save()
    if flip_y:
        ctx.scale(-1.0, 1.0)
    ctx.move_to(-4.3, -1.5)
    ctx.curve_to(-7.8, 2.2, -7.6, 11.2, 0.2, 11.6)
    ctx.curve_to(6.8, 11.4, 7.6, 5.2, 6.8, 1.6)
    # Ngón cái vươn vuông góc sang phía trên (+X khi tay đưa ngang)
    ctx.line_to(14.5, 0.6)
    ctx.curve_to(17.8, 0.2, 17.6, -4.4, 14.0, -4.4)
    ctx.line_to(6.6, -3.4)
    ctx.curve_to(5.4, -2.4, 4.8, -1.8, 4.3, -1.5)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
    ctx.restore()


def _draw_peace(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Cử chỉ chữ V: hai ngón bo tròn liền khối lòng bàn tay."""
    ctx.move_to(-4.3, -1.5)
    ctx.curve_to(-7.4, 2.0, -7.4, 8.6, -4.6, 10.6)
    ctx.line_to(-6.0, 17.8)
    ctx.curve_to(-6.2, 20.6, -2.2, 20.6, -1.8, 17.6)
    ctx.line_to(0.0, 11.8)
    ctx.line_to(1.8, 17.6)
    ctx.curve_to(2.2, 20.6, 6.2, 20.6, 6.0, 17.8)
    ctx.line_to(5.2, 9.8)
    ctx.curve_to(7.8, 6.4, 7.6, 1.6, 4.3, -1.5)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _draw_gripping_hand(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    pinch_mode: bool = False,
    variant: str = "body",
) -> None:
    """Cầm nắm đồ vật (quai cốc, thân cốc, điện thoại, sách, bút) theo silhouette cartoon sạch."""
    if pinch_mode:
        # Cầm bút / kẹp nhẹ
        ctx.move_to(-4.2, -1.5)
        ctx.curve_to(-7.6, 2.5, -7.2, 10.5, 0.2, 11.4)
        ctx.curve_to(6.2, 12.0, 9.6, 9.8, 9.6, 6.8)
        ctx.curve_to(9.6, 4.6, 6.2, 4.2, 4.8, 5.4)
        ctx.curve_to(7.6, 3.8, 9.4, 1.2, 7.2, -0.8)
        ctx.curve_to(5.8, -1.6, 4.8, -1.6, 4.2, -1.5)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        return

    if variant == "cup_handle":
        # Tay cầm quai cốc: ngón trỏ & ngón cái chụm gọn móc qua quai, 3 ngón dưới gập vào lòng bàn tay
        ctx.move_to(-4.2, -1.5)
        ctx.curve_to(-7.8, 1.8, -7.6, 9.8, -1.2, 10.8)
        ctx.curve_to(3.8, 11.2, 5.8, 8.6, 5.4, 6.4)
        ctx.curve_to(8.8, 6.8, 10.2, 4.2, 9.4, 1.6)
        ctx.curve_to(8.4, -1.0, 5.8, -1.6, 4.2, -1.5)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow * 0.62)
        ctx.arc(4.2, 3.4, 2.8, -0.8, 2.2)
        ctx.stroke()
        return

    if variant == "phone":
        # Tay đỡ điện thoại: lòng bàn tay hơi mở tạo rãnh đỡ cạnh máy + ngón cái đặt bên hông
        ctx.move_to(-4.3, -1.5)
        ctx.curve_to(-8.0, 2.0, -7.8, 12.2, -0.8, 13.8)
        ctx.curve_to(4.6, 14.4, 7.8, 12.0, 7.2, 8.2)
        ctx.curve_to(10.6, 6.2, 10.8, 1.6, 7.4, 0.2)
        ctx.curve_to(6.2, -1.0, 5.0, -1.5, 4.3, -1.5)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        return

    # Dáng chữ C ôm thân cốc / gáy sách
    ctx.move_to(-4.3, -1.6)
    ctx.curve_to(-8.2, 2.0, -8.2, 11.2, -1.0, 12.8)
    ctx.curve_to(5.2, 14.0, 9.2, 11.6, 9.2, 8.6)
    ctx.curve_to(9.2, 6.2, 4.6, 5.8, 3.6, 7.0)
    ctx.curve_to(3.0, 5.2, 3.6, 3.0, 5.6, 2.2)
    ctx.curve_to(9.6, 1.6, 9.6, -1.6, 4.3, -1.6)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


def _draw_table_resting_hand(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
    *,
    mode: str = "table",
) -> None:
    """Vẽ tay đặt trên bàn, tay gõ bàn phím và tay sử dụng chuột với 3 silhouette tách biệt rõ ràng."""
    if mode == "typing":
        # Bàn tay gõ bàn phím: mu bàn tay khum nhẹ, đầu ngón chạm xuống phím
        ctx.move_to(-4.4, -1.6)
        ctx.curve_to(-8.0, 1.2, -9.2, 7.2, -6.4, 11.6)
        ctx.curve_to(-4.6, 13.8, -1.2, 13.6, 0.6, 11.2)
        ctx.curve_to(2.8, 13.4, 6.4, 12.8, 7.4, 9.8)
        ctx.curve_to(8.8, 5.8, 8.2, 1.4, 4.4, -1.6)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow * 0.56)
        ctx.move_to(0.4, 6.2)
        ctx.line_to(0.6, 10.6)
        ctx.stroke()
        return

    if mode == "mouse":
        # Bàn tay sử dụng chuột: dáng khum vòm tròn ôm lưng chuột
        ctx.move_to(-4.3, -1.6)
        ctx.curve_to(-8.4, 0.6, -9.6, 8.2, -4.8, 11.8)
        ctx.curve_to(0.6, 13.6, 7.6, 11.8, 8.8, 6.6)
        ctx.curve_to(9.4, 2.4, 7.2, -0.8, 4.3, -1.6)
        ctx.close_path()
        _fill_stroke(ctx, skin_rgb, outline_rgb, ow)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow * 0.52)
        ctx.move_to(0.2, 3.8)
        ctx.curve_to(0.4, 7.4, 0.4, 9.6, 0.2, 11.2)
        ctx.stroke()
        return

    # Tay đặt phẳng trên mặt bàn (palm_down / resting_on_table)
    ctx.move_to(-4.2, -1.6)
    ctx.curve_to(-8.6, 1.6, -9.6, 6.8, -6.2, 9.4)
    ctx.curve_to(-1.2, 10.8, 6.4, 10.4, 9.8, 7.6)
    ctx.curve_to(11.4, 5.6, 9.6, 2.2, 6.8, 1.6)
    ctx.curve_to(6.0, -0.4, 5.0, -1.4, 4.2, -1.6)
    ctx.close_path()
    _fill_stroke(ctx, skin_rgb, outline_rgb, ow)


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
    """Vẽ bàn tay Simple Cartoon Glove nối khít cổ tay theo 3 cấp LOD & silhouette thống nhất."""
    hp = normalize_hand_pose(pose_name)
    if hp in ("hidden_hand", "hand_in_pocket"):
        return

    lod = resolve_hand_lod(scale * hand_scale, hp, hand_lod)
    s = scale * hand_scale
    ow = 2.7

    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(wrist_rotation_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)

    # Khớp cổ tay tròn che khít đầu cẳng tay (không khe hở, không lòi viền cẳng tay)
    ctx.arc(0.0, 0.0, 4.6, 0.0, 6.2832)
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill()

    if lod == "simple" or hp == "resting_hand":
        _draw_simple_bean(ctx, skin_rgb, outline_rgb, ow)
    elif hp in ("mitten", "relaxed_hand"):
        _draw_unified_mitten(ctx, skin_rgb, outline_rgb, ow, width_mul=0.95, thumb_out=0.9)
    elif hp == "fist":
        _draw_closed_fist(ctx, skin_rgb, outline_rgb, ow)
    elif hp in ("thumbs_up", "thumbs_down"):
        _draw_thumbs_up(ctx, skin_rgb, outline_rgb, ow, flip_y=(hp == "thumbs_down"))
    elif hp in ("pointing", "touching"):
        _draw_pointing(ctx, skin_rgb, outline_rgb, ow, tip_len=19.5 if hp == "pointing" else 16.5)
    elif hp == "peace":
        _draw_peace(ctx, skin_rgb, outline_rgb, ow)
    elif hp == "holding_cup_handle":
        _draw_gripping_hand(ctx, skin_rgb, outline_rgb, ow, pinch_mode=False, variant="cup_handle")
    elif hp == "holding_phone":
        _draw_gripping_hand(ctx, skin_rgb, outline_rgb, ow, pinch_mode=False, variant="phone")
    elif hp in ("holding", "gripping", "holding_book", "holding_cup", "holding_cup_body"):
        _draw_gripping_hand(ctx, skin_rgb, outline_rgb, ow, pinch_mode=False, variant="body")
    elif hp in ("pinch", "writing", "holding_pen"):
        _draw_gripping_hand(ctx, skin_rgb, outline_rgb, ow, pinch_mode=True)
    elif hp == "typing":
        _draw_table_resting_hand(ctx, skin_rgb, outline_rgb, ow, mode="typing")
    elif hp == "using_mouse":
        _draw_table_resting_hand(ctx, skin_rgb, outline_rgb, ow, mode="mouse")
    elif hp in ("resting_on_table", "palm_down"):
        _draw_table_resting_hand(ctx, skin_rgb, outline_rgb, ow, mode="table")
    elif hp in ("palm_up", "supporting_head"):
        _draw_unified_mitten(ctx, skin_rgb, outline_rgb, ow, width_mul=1.06, length_mul=0.92, thumb_out=1.0)
    elif hp in ("open_hand", "waving"):
        if lod == "expressive":
            _draw_expressive_open(ctx, skin_rgb, outline_rgb, ow, spread=1.12 if hp == "waving" else 1.0)
        else:
            _draw_unified_mitten(ctx, skin_rgb, outline_rgb, ow, width_mul=1.06, thumb_out=1.08)
    else:
        _draw_unified_mitten(ctx, skin_rgb, outline_rgb, ow)

    if view == "back" and lod != "simple":
        ctx.set_source_rgba(outline_rgb[0], outline_rgb[1], outline_rgb[2], 0.24)
        ctx.set_line_width(1.4)
        ctx.move_to(-2.8, 5.2)
        ctx.line_to(2.8, 5.2)
        ctx.stroke()

    ctx.restore()


draw_vector_hand_v3 = draw_vector_hand_v2
