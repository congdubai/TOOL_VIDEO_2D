"""Vector Interactive Props dựng bằng pycairo đồng nhất nét mực & màu sắc với nhân vật V5/V6."""

from __future__ import annotations

from typing import Any

import cairo
from PIL import Image

import style as style_lib

VECTOR_PROP_DEFAULTS: dict[str, dict[str, Any]] = {
    "vector_bed": {
        "width": 680,
        "height": 295,
        "pivot": [0.5, 1.0],
        "seat_anchor": [0.46, 0.54],
        "seat_surface": [0.48, 0.54],
        "pelvis_contact": [0.54, 0.54],
        "backrest_contact": [0.18, 0.40],
        "foot_ground": [0.50, 0.96],
        "surface_anchor": [0.50, 0.52],
        "mattress_surface": [0.50, 0.52],
        "pillow_anchor": [0.21, 0.44],
        "head_rest_anchor": [0.22, 0.44],
        "torso_rest_anchor": [0.40, 0.52],
        "hip_rest_anchor": [0.53, 0.52],
        "blanket_start": [0.42, 0.52],
        "bed_edge": [0.90, 0.54],
        "foot_contact": [0.84, 0.54],
        "ground_contact": [0.5, 0.96],
        "front_direction": "left",
        "suggested_scale": 1.0,
    },
    "vector_chair": {
        "width": 165,
        "height": 215,
        "pivot": [0.5, 1.0],
        "seat_anchor": [0.54, 0.58],
        "seat_surface": [0.54, 0.56],
        "pelvis_contact": [0.54, 0.56],
        "backrest_contact": [0.26, 0.36],
        "foot_ground": [0.54, 0.96],
        "ground_contact": [0.5, 0.96],
        "front_direction": "right",
    },
    "vector_table": {
        "width": 320,
        "height": 210,
        "pivot": [0.5, 1.0],
        "surface_anchor": [0.5, 0.30],
        "ground_contact": [0.5, 0.96],
    },
    "vector_sofa": {
        "width": 500,
        "height": 230,
        "pivot": [0.5, 1.0],
        "seat_anchor": [0.46, 0.60],
        "seat_surface": [0.50, 0.60],
        "pelvis_contact": [0.46, 0.60],
        "backrest_contact": [0.46, 0.36],
        "armrest_contact": [0.14, 0.48],
        "foot_ground": [0.50, 0.96],
        "ground_contact": [0.50, 0.96],
        "front_direction": "front",
    },
    "vector_desk": {
        "width": 410,
        "height": 235,
        "pivot": [0.5, 1.0],
        "surface_anchor": [0.36, 0.25],
        "keyboard_anchor": [0.32, 0.230],
        "keyboard_region": [0.23, 0.205, 0.41, 0.250],
        "touchpad_anchor": [0.28, 0.252],
        "mouse_anchor": [0.54, 0.242],
        "screen_focus_anchor": [0.50, 0.11],
        "seat_anchor": [0.08, 0.54],
        "ground_contact": [0.50, 0.96],
        "front_direction": "left",
    },
    "vector_laptop": {
        "width": 115,
        "height": 80,
        "pivot": [0.5, 1.0],
        "keyboard_anchor": [0.34, 0.78],
        "keyboard_region": [0.14, 0.68, 0.54, 0.88],
        "touchpad_anchor": [0.24, 0.88],
        "screen_focus_anchor": [0.72, 0.36],
        "ground_contact": [0.50, 0.96],
        "front_direction": "left",
    },
    "vector_desktop": {
        "width": 165,
        "height": 115,
        "pivot": [0.5, 1.0],
        "keyboard_anchor": [0.26, 0.84],
        "keyboard_region": [0.12, 0.76, 0.42, 0.92],
        "mouse_anchor": [0.52, 0.86],
        "screen_focus_anchor": [0.74, 0.38],
        "ground_contact": [0.50, 0.96],
        "front_direction": "left",
    },
    "vector_plant": {
        "width": 155,
        "height": 260,
        "pivot": [0.5, 1.0],
        "ground_contact": [0.50, 0.96],
    },
    "vector_door": {
        "width": 235,
        "height": 520,
        "pivot": [0.5, 1.0],
        "ground_contact": [0.50, 0.98],
    },
    "vector_tv": {
        "width": 290,
        "height": 320,
        "pivot": [0.5, 1.0],
        "screen_focus_anchor": [0.38, 0.34],
        "ground_contact": [0.50, 0.96],
        "front_direction": "left",
    },
    "vector_cup": {
        "width": 24,
        "height": 26,
        "pivot": [0.5, 1.0],
        "grip_anchor": [0.50, 0.48],
        "handle_anchor": [0.84, 0.52],
        "rim_anchor": [0.46, 0.20],
        "ground_contact": [0.50, 0.94],
    },
    "vector_clock": {"width": 96, "height": 104, "pivot": [0.5, 0.5]},
    "vector_window": {"width": 360, "height": 255, "pivot": [0.5, 0.5]},
    "vector_bedside_table": {"width": 124, "height": 130, "pivot": [0.5, 1.0], "surface_anchor": [0.5, 0.12], "ground_contact": [0.5, 0.96]},
    "vector_phone": {"width": 28, "height": 46, "pivot": [0.5, 0.5]},
    "vector_book": {"width": 72, "height": 52, "pivot": [0.5, 0.5]},
    "vector_contract": {"width": 96, "height": 64, "pivot": [0.5, 0.5]},
    "vector_contract_open": {"width": 168, "height": 122, "pivot": [0.5, 0.5]},
    "vector_bookshelf": {"width": 190, "height": 380, "pivot": [0.5, 1.0], "ground_contact": [0.5, 0.97]},
    "vector_wall_shelf": {"width": 240, "height": 90, "pivot": [0.5, 0.5]},
    "vector_picture_frame": {"width": 220, "height": 150, "pivot": [0.5, 0.5]},
    "vector_desk_lamp": {"width": 78, "height": 112, "pivot": [0.5, 1.0], "ground_contact": [0.5, 0.96]},
    "vector_floor_lamp": {"width": 115, "height": 360, "pivot": [0.5, 1.0], "ground_contact": [0.5, 0.97]},
    "vector_bicycle": {
        "width": 320,
        "height": 205,
        "pivot": [0.5, 1.0],
        "seat_anchor": [0.3875, 0.3805],
        "handlebar_anchor": [0.6625, 0.2927],
        "crank_anchor": [0.4625, 0.7220],
        "rear_wheel_anchor": [0.225, 0.7024],
        "front_wheel_anchor": [0.78125, 0.7024],
        "ground_contact": [0.50, 0.9854],
        "wheel_radius_norm": 0.2829,
        "crank_radius_norm": 0.1122,
        "front_direction": "right",
        "suggested_scale": 1.2,
    },
}


def get_vector_prop_metadata(prop_kind: str) -> dict[str, Any]:
    return dict(VECTOR_PROP_DEFAULTS.get(prop_kind, VECTOR_PROP_DEFAULTS["vector_chair"]))


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -1.5708, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, 1.5708)
    ctx.arc(x + r, y + h - r, r, 1.5708, 3.1416)
    ctx.arc(x + r, y + r, r, 3.1416, 4.7124)
    ctx.close_path()


def _fill_and_outline(ctx: cairo.Context, fill_rgb: tuple[float, float, float], outline_w: float = 4.0) -> None:
    ctx.set_source_rgb(*fill_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.10, 0.11, 0.14)
    ctx.set_line_width(outline_w)
    ctx.stroke()


def _draw_laptop_v2(ctx: cairo.Context, x0: float, y_base: float, scale: float = 1.0) -> None:
    """Computer V2 Laptop (6 phần: thân máy, bàn phím, touchpad, bản lề, viền màn hình, màn hình 3/4 rộng)."""
    ctx.save()
    ctx.translate(x0, y_base)
    ctx.scale(scale, scale)
    # 1. Thân máy 3/4 nghiêng hướng về người dùng bên trái
    ctx.move_to(0, 0)
    ctx.line_to(86, 0)
    ctx.line_to(98, -10)
    ctx.line_to(14, -10)
    ctx.close_path()
    _fill_and_outline(ctx, (0.76, 0.80, 0.86), 2.8)
    _rounded_rect(ctx, 0, -2, 86, 6, 2)
    _fill_and_outline(ctx, (0.62, 0.67, 0.74), 2.4)
    # 2. Bàn phím nằm giữa người dùng và màn hình
    ctx.move_to(20, -8)
    ctx.line_to(78, -8)
    ctx.line_to(84, -3)
    ctx.line_to(24, -3)
    ctx.close_path()
    _fill_and_outline(ctx, (0.20, 0.24, 0.30), 2.0)
    for kx in range(25, 76, 8):
        ctx.rectangle(kx, -6.5, 5.5, 2.5)
    ctx.set_source_rgb(0.92, 0.95, 0.98)
    ctx.fill()
    # 3. Touchpad
    ctx.move_to(8, -6)
    ctx.line_to(20, -6)
    ctx.line_to(22, -2)
    ctx.line_to(10, -2)
    ctx.close_path()
    _fill_and_outline(ctx, (0.56, 0.61, 0.68), 1.8)
    # 4. Bản lề
    _rounded_rect(ctx, 80, -12, 16, 5, 2)
    _fill_and_outline(ctx, (0.30, 0.34, 0.40), 2.2)
    # 5. Viền màn hình (rộng 3/4, không giống điện thoại dựng đứng)
    ctx.move_to(84, -10)
    ctx.line_to(116, -62)
    ctx.line_to(124, -58)
    ctx.line_to(94, -8)
    ctx.close_path()
    _fill_and_outline(ctx, (0.22, 0.26, 0.32), 2.8)
    # 6. Màn hình 3/4 hướng trái về phía người dùng
    ctx.move_to(82, -11)
    ctx.line_to(112, -60)
    ctx.line_to(64, -56)
    ctx.line_to(38, -11)
    ctx.close_path()
    _fill_and_outline(ctx, (0.20, 0.24, 0.30), 3.0)
    ctx.move_to(80, -15)
    ctx.line_to(106, -55)
    ctx.line_to(67, -52)
    ctx.line_to(44, -15)
    ctx.close_path()
    _fill_and_outline(ctx, (0.58, 0.84, 0.98), 2.0)
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.78)
    ctx.set_line_width(2.0)
    for dy, ln in ((-42, 20), (-34, 26), (-26, 18)):
        ctx.move_to(64, dy)
        ctx.line_to(64 + ln, dy - 2)
    ctx.stroke()
    ctx.restore()


def _draw_desktop_v2(ctx: cairo.Context, x0: float, y_base: float, scale: float = 1.0) -> None:
    """Computer V2 Desktop: màn hình riêng, chân đế, bàn phím rời & chuột rời."""
    ctx.save()
    ctx.translate(x0, y_base)
    ctx.scale(scale, scale)
    # Bàn phím rời trước màn hình
    _rounded_rect(ctx, 8, -7, 64, 8, 2.5)
    _fill_and_outline(ctx, (0.85, 0.88, 0.93), 2.4)
    # Chuột rời trên lót chuột
    _rounded_rect(ctx, 82, -6, 20, 7, 3.5)
    _fill_and_outline(ctx, (0.76, 0.80, 0.86), 2.2)
    # Chân đế màn hình
    _rounded_rect(ctx, 118, -8, 42, 8, 3)
    _fill_and_outline(ctx, (0.42, 0.47, 0.54), 2.6)
    _rounded_rect(ctx, 134, -26, 10, 20, 3)
    _fill_and_outline(ctx, (0.48, 0.54, 0.62), 2.6)
    # Màn hình Desktop nghiêng hướng trái về người dùng
    ctx.move_to(104, -74)
    ctx.line_to(168, -68)
    ctx.line_to(160, -24)
    ctx.line_to(96, -30)
    ctx.close_path()
    _fill_and_outline(ctx, (0.18, 0.22, 0.28), 3.2)
    ctx.move_to(107, -69)
    ctx.line_to(162, -64)
    ctx.line_to(155, -29)
    ctx.line_to(100, -34)
    ctx.close_path()
    _fill_and_outline(ctx, (0.56, 0.82, 0.96), 2.0)
    ctx.restore()


_DRAW_VIEWBOX: dict[str, tuple[float, float]] = {
    "vector_bed": (500.0, 260.0),
    "vector_chair": (170.0, 220.0),
    "vector_table": (250.0, 200.0),
    "vector_sofa": (440.0, 230.0),
    "vector_desk": (360.0, 240.0),
    "vector_laptop": (124.0, 86.0),
    "vector_desktop": (180.0, 122.0),
    "vector_plant": (140.0, 240.0),
    "vector_door": (210.0, 470.0),
    "vector_tv": (240.0, 290.0),
    "vector_cup": (44.0, 48.0),
    "vector_clock": (96.0, 104.0),
    "vector_window": (360.0, 255.0),
    "vector_bedside_table": (124.0, 130.0),
    "vector_phone": (28.0, 46.0),
    "vector_book": (72.0, 52.0),
    "vector_contract": (96.0, 64.0),
    "vector_contract_open": (168.0, 122.0),
    "vector_bookshelf": (190.0, 380.0),
    "vector_wall_shelf": (240.0, 90.0),
    "vector_picture_frame": (220.0, 150.0),
    "vector_desk_lamp": (78.0, 112.0),
    "vector_floor_lamp": (115.0, 360.0),
    "vector_bicycle": (320.0, 205.0),
}


def render_vector_prop(
    prop_kind: str,
    width_px: int,
    height_px: int,
    *,
    part: str = "full",
    flip_x: bool = False,
    blanket_coverage: str = "cover_waist",
    show_cup: bool = True,
    computer_type: str = "laptop",
    wheel_angle: float = 0.0,
    crank_angle: float = 0.0,
) -> Image.Image:
    """Render prop vector RGBA sắc nét; hỗ trợ part='full'|'rear'|'front' để che khuất tự nhiên."""
    w = max(32, int(width_px))
    h = max(32, int(height_px))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    base = VECTOR_PROP_DEFAULTS.get(prop_kind, VECTOR_PROP_DEFAULTS["vector_chair"])
    bw, bh = _DRAW_VIEWBOX.get(prop_kind, (float(base["width"]), float(base["height"])))
    ctx.save()
    if flip_x:
        ctx.translate(w, 0)
        ctx.scale(-w / bw, h / bh)
    else:
        ctx.scale(w / bw, h / bh)

    wood_dark = (0.48, 0.30, 0.18)
    wood_mid = (0.66, 0.44, 0.27)
    wood_light = (0.78, 0.56, 0.36)
    sheet_white = (0.96, 0.96, 0.98)
    blanket = (0.89, 0.55, 0.42)
    blanket_dark = (0.76, 0.42, 0.31)
    cushion = (0.88, 0.62, 0.32)

    if prop_kind == "vector_bed":
        if part in ("full", "rear"):
            # Bóng tiếp xúc sàn
            ctx.save()
            ctx.translate(230, 246)
            ctx.scale(210, 12)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(0.06, 0.07, 0.10, 0.28)
            ctx.fill()

            # Chân giường + đầu giường gỗ
            _rounded_rect(ctx, 26, 200, 22, 46, 5)
            _fill_and_outline(ctx, wood_dark, 4.0)
            _rounded_rect(ctx, 412, 200, 22, 46, 5)
            _fill_and_outline(ctx, wood_dark, 4.0)
            _rounded_rect(ctx, 20, 46, 28, 168, 8)
            _fill_and_outline(ctx, wood_mid, 4.2)
            _rounded_rect(ctx, 412, 122, 24, 92, 7)
            _fill_and_outline(ctx, wood_mid, 4.2)

            # Khung giường + nệm + gối
            _rounded_rect(ctx, 44, 134, 372, 42, 14)
            _fill_and_outline(ctx, sheet_white, 4.0)
            _rounded_rect(ctx, 56, 108, 86, 30, 12)
            _fill_and_outline(ctx, (0.99, 0.98, 0.95), 3.8)
            _rounded_rect(ctx, 36, 168, 388, 40, 8)
            _fill_and_outline(ctx, wood_light, 4.2)

        if part in ("full", "front"):
            from v6.blanket_renderer import draw_draped_blanket
            draw_draped_blanket(
                ctx,
                view_w=500.0,
                view_h=260.0,
                coverage=str(blanket_coverage or "cover_waist"),
            )

    elif prop_kind == "vector_chair":
        # Bóng tiếp xúc sàn
        ctx.save()
        ctx.translate(85, 210)
        ctx.scale(62, 10)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.30)
        ctx.fill()

        # 4 chân ghế + thanh giằng ngang + tựa lưng có highlight
        _rounded_rect(ctx, 36, 130, 14, 80, 4)
        _fill_and_outline(ctx, wood_dark, 3.6)
        _rounded_rect(ctx, 120, 130, 14, 80, 4)
        _fill_and_outline(ctx, wood_dark, 3.6)
        _rounded_rect(ctx, 44, 168, 82, 8, 3)
        _fill_and_outline(ctx, wood_dark, 2.8)
        _rounded_rect(ctx, 28, 28, 16, 108, 6)
        _fill_and_outline(ctx, wood_mid, 3.6)
        _rounded_rect(ctx, 26, 26, 28, 44, 8)
        _fill_and_outline(ctx, wood_light, 3.6)
        _rounded_rect(ctx, 31, 32, 8, 32, 4)
        ctx.set_source_rgba(1.0, 0.96, 0.88, 0.35)
        ctx.fill()

        # Mặt ghế + đệm ngồi êm ái
        _rounded_rect(ctx, 32, 118, 108, 18, 7)
        _fill_and_outline(ctx, wood_mid, 3.6)
        _rounded_rect(ctx, 40, 106, 94, 16, 7)
        _fill_and_outline(ctx, cushion, 3.4)
        _rounded_rect(ctx, 48, 109, 78, 5, 3)
        ctx.set_source_rgba(1.0, 0.98, 0.94, 0.38)
        ctx.fill()

    elif prop_kind == "vector_table":
        if part in ("full", "rear"):
            # Bóng tiếp xúc sàn + chân bàn trụ giữa
            ctx.save()
            ctx.translate(125, 190)
            ctx.scale(78, 10)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(0.06, 0.07, 0.10, 0.30)
            ctx.fill()

            _rounded_rect(ctx, 114, 74, 22, 112, 5)
            _fill_and_outline(ctx, wood_dark, 4.0)
            _rounded_rect(ctx, 64, 178, 122, 14, 6)
            _fill_and_outline(ctx, wood_dark, 4.0)

        if part in ("full", "front"):
            # Mặt bàn gỗ semi-flat có bevel highlight + cốc cà phê & đĩa lót (z>=110 che chân)
            _rounded_rect(ctx, 14, 58, 222, 22, 8)
            _fill_and_outline(ctx, wood_light, 3.8)
            _rounded_rect(ctx, 20, 61, 210, 6, 3)
            ctx.set_source_rgba(1.0, 0.96, 0.88, 0.45)
            ctx.fill()
            _rounded_rect(ctx, 22, 74, 206, 10, 4)
            _fill_and_outline(ctx, wood_mid, 3.4)

            # Đĩa lót & cốc cà phê trên mặt bàn (có thể ẩn khi nhân vật cầm cốc riêng)
            if show_cup:
                _rounded_rect(ctx, 142, 52, 38, 6, 3)
                _fill_and_outline(ctx, (0.90, 0.92, 0.95), 2.8)
                _rounded_rect(ctx, 148, 30, 26, 24, 5)
                _fill_and_outline(ctx, (0.98, 0.98, 0.99), 3.2)
                ctx.arc(176, 42, 6, -1.57, 1.57)
                ctx.set_source_rgb(0.10, 0.11, 0.14)
                ctx.set_line_width(3.0)
                ctx.stroke()

    elif prop_kind == "vector_sofa":
        sofa_base = (0.76, 0.37, 0.30)
        sofa_light = (0.87, 0.49, 0.40)
        sofa_dark = (0.62, 0.28, 0.22)
        pillow_c = (0.94, 0.78, 0.42)
        if part in ("full", "rear"):
            # Bóng đổ tiếp xúc sàn
            ctx.save()
            ctx.translate(220, 220)
            ctx.scale(206, 12)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(0.06, 0.07, 0.10, 0.28)
            ctx.fill()
            # Chân gỗ + tựa lưng có đường may + tay vịn sau + đệm ngồi + gối tựa
            for lx in (38, 382):
                _rounded_rect(ctx, lx, 184, 20, 34, 5)
                _fill_and_outline(ctx, wood_dark, 3.6)
            _rounded_rect(ctx, 26, 36, 388, 118, 22)
            _fill_and_outline(ctx, sofa_base, 4.0)
            for sx in (155, 285):
                ctx.move_to(sx, 48)
                ctx.line_to(sx, 128)
                ctx.set_source_rgba(0.10, 0.11, 0.14, 0.35)
                ctx.set_line_width(2.4)
                ctx.stroke()
            # Tay vịn phía sau (bên trái)
            _rounded_rect(ctx, 12, 86, 46, 98, 16)
            _fill_and_outline(ctx, sofa_base, 3.8)
            # Hai đệm ngồi
            for cx0 in (46, 224):
                _rounded_rect(ctx, cx0, 116, 170, 42, 12)
                _fill_and_outline(ctx, sofa_light, 3.6)
            # Hai gối trang trí
            _rounded_rect(ctx, 56, 78, 56, 48, 12)
            _fill_and_outline(ctx, pillow_c, 3.2)
            _rounded_rect(ctx, 328, 78, 56, 48, 12)
            _fill_and_outline(ctx, (0.45, 0.67, 0.80), 3.2)
            # Mặt trước đáy sofa nằm dưới chân người ngồi (chỉ tách riêng tay vịn gần vào front)
            _rounded_rect(ctx, 20, 152, 400, 38, 10)
            _fill_and_outline(ctx, sofa_dark, 3.6)
        if part in ("full", "front"):
            # Tay vịn phía trước tạo chiều sâu khi ngồi mép phải
            _rounded_rect(ctx, 382, 86, 46, 98, 16)
            _fill_and_outline(ctx, sofa_base, 3.6)

    elif prop_kind == "vector_plant":
        import math as _m
        # Bóng sàn + chậu gốm nung có vành + 5 tán lá xòe tự nhiên kèm gân lá
        ctx.save()
        ctx.translate(70, 230)
        ctx.scale(50, 9)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.26)
        ctx.fill()
        for ang_deg, lx_off, ly_off, rx, ry, col in (
            (-36, -24, 114, 19, 56, (0.28, 0.52, 0.36)),
            (36, 24, 114, 19, 56, (0.30, 0.55, 0.38)),
            (-18, -12, 96, 21, 64, (0.36, 0.62, 0.42)),
            (18, 12, 96, 21, 64, (0.38, 0.64, 0.44)),
            (0, 0, 82, 23, 70, (0.44, 0.72, 0.48)),
        ):
            ctx.save()
            ctx.translate(70 + lx_off, ly_off)
            ctx.rotate(_m.radians(ang_deg))
            ctx.save()
            ctx.scale(rx, ry)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            _fill_and_outline(ctx, col, 3.0)
            ctx.move_to(0, -ry * 0.75)
            ctx.line_to(0, ry * 0.85)
            ctx.set_source_rgba(0.18, 0.34, 0.22, 0.55)
            ctx.set_line_width(2.0)
            ctx.stroke()
            ctx.restore()
        _rounded_rect(ctx, 38, 166, 64, 62, 10)
        _fill_and_outline(ctx, (0.78, 0.45, 0.28), 3.6)
        _rounded_rect(ctx, 32, 156, 76, 15, 6)
        _fill_and_outline(ctx, (0.86, 0.54, 0.36), 3.4)

    elif prop_kind == "vector_desk":
        if part in ("full", "rear"):
            # Bóng đổ tiếp xúc sàn & chân bàn phía sau (nằm sau nhân vật ngồi, chừa khoảng trống đầu gối bên trái)
            ctx.save()
            ctx.translate(180, 210)
            ctx.scale(170, 11)
            ctx.arc(0, 0, 1.0, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(0.06, 0.07, 0.10, 0.28)
            ctx.fill()
            _rounded_rect(ctx, 84, 82, 18, 124, 5)
            _fill_and_outline(ctx, wood_dark, 3.8)
            _rounded_rect(ctx, 308, 82, 20, 124, 5)
            _fill_and_outline(ctx, wood_dark, 3.8)
            _rounded_rect(ctx, 224, 84, 88, 102, 8)
            _fill_and_outline(ctx, wood_mid, 3.4)
            # Mặt trên bàn + thiết bị (Laptop / Desktop / Vở viết)
            _rounded_rect(ctx, 14, 62, 332, 12, 6)
            _fill_and_outline(ctx, wood_light, 3.6)
            _rounded_rect(ctx, 22, 64, 316, 4, 2)
            ctx.set_source_rgba(1.0, 0.96, 0.88, 0.48)
            ctx.fill()
            ct_lower = str(computer_type).lower()
            if ct_lower in ("notebook", "none", "writing"):
                # Quyển vở mở phẳng trên bàn cho cảnh viết bút
                _rounded_rect(ctx, 64, 54, 92, 9, 3)
                _fill_and_outline(ctx, (0.94, 0.95, 0.97), 2.4)
                ctx.move_to(110, 54)
                ctx.line_to(110, 63)
                ctx.set_source_rgb(0.25, 0.30, 0.38)
                ctx.set_line_width(2.0)
                ctx.stroke()
            else:
                _rounded_rect(ctx, 62, 56, 170, 7, 3)
                _fill_and_outline(ctx, (0.20, 0.24, 0.30), 2.2)
                if ct_lower == "desktop":
                    _draw_desktop_v2(ctx, 74, 59, 1.0)
                else:
                    _draw_laptop_v2(ctx, 68, 59, 1.0)
                    _rounded_rect(ctx, 194, 51, 20, 8, 4)
                    _fill_and_outline(ctx, (0.86, 0.89, 0.94), 2.4)
            # Chồng sách gọn bên phải bàn
            _rounded_rect(ctx, 280, 48, 52, 14, 4)
            _fill_and_outline(ctx, (0.36, 0.58, 0.76), 2.8)
            _rounded_rect(ctx, 286, 35, 44, 13, 4)
            _fill_and_outline(ctx, (0.90, 0.64, 0.34), 2.8)
        if part in ("full", "front"):
            # Cạnh trước mặt bàn + mặt ngăn kéo (không đặt chân bàn đè lên đầu gối/chân nhân vật)
            _rounded_rect(ctx, 14, 72, 332, 14, 6)
            _fill_and_outline(ctx, wood_mid, 3.8)
            _rounded_rect(ctx, 224, 84, 88, 102, 8)
            _fill_and_outline(ctx, wood_mid, 3.6)
            for dy in (108, 148):
                ctx.move_to(232, dy + 24)
                ctx.line_to(304, dy + 24)
                ctx.set_source_rgb(0.10, 0.11, 0.14)
                ctx.set_line_width(2.2)
                ctx.stroke()
                _rounded_rect(ctx, 256, dy + 8, 24, 7, 3)
                _fill_and_outline(ctx, (0.82, 0.85, 0.90), 2.4)

    elif prop_kind == "vector_door":
        # Cửa ra vào chuẩn 1.31 H (cao 470px, rộng 210px trên canvas 210x470)
        ctx.save()
        ctx.translate(105, 462)
        ctx.scale(92, 9)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.25)
        ctx.fill()
        _rounded_rect(ctx, 18, 12, 174, 448, 8)
        _fill_and_outline(ctx, wood_dark, 4.0)
        _rounded_rect(ctx, 30, 24, 150, 434, 4)
        _fill_and_outline(ctx, wood_mid, 3.6)
        _rounded_rect(ctx, 48, 48, 114, 165, 6)
        _fill_and_outline(ctx, wood_light, 3.0)
        _rounded_rect(ctx, 48, 242, 114, 180, 6)
        _fill_and_outline(ctx, wood_light, 3.0)
        ctx.arc(154, 238, 10, 0, 6.2832)
        _fill_and_outline(ctx, (0.92, 0.75, 0.34), 3.0)

    elif prop_kind == "vector_tv":
        # Kệ TV phòng khách + TV màn hình nghiêng 3/4 hướng sang trái về phía sofa
        ctx.save()
        ctx.translate(120, 278)
        ctx.scale(105, 10)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.28)
        ctx.fill()
        # Kệ gỗ TV
        _rounded_rect(ctx, 26, 236, 14, 38, 4)
        _fill_and_outline(ctx, wood_dark, 3.6)
        _rounded_rect(ctx, 198, 236, 14, 38, 4)
        _fill_and_outline(ctx, wood_dark, 3.6)
        _rounded_rect(ctx, 14, 174, 212, 68, 10)
        _fill_and_outline(ctx, wood_mid, 3.8)
        _rounded_rect(ctx, 22, 186, 92, 44, 6)
        _fill_and_outline(ctx, wood_light, 2.8)
        _rounded_rect(ctx, 124, 186, 92, 44, 6)
        _fill_and_outline(ctx, wood_light, 2.8)
        # Chân đế TV + khung màn hình phẳng cân đối
        _rounded_rect(ctx, 88, 162, 64, 12, 4)
        _fill_and_outline(ctx, (0.28, 0.32, 0.38), 3.0)
        _rounded_rect(ctx, 110, 138, 20, 26, 3)
        _fill_and_outline(ctx, (0.34, 0.38, 0.45), 3.0)
        _rounded_rect(ctx, 28, 24, 184, 122, 8)
        _fill_and_outline(ctx, (0.14, 0.17, 0.22), 4.0)
        _rounded_rect(ctx, 38, 34, 164, 102, 4)
        _fill_and_outline(ctx, (0.22, 0.56, 0.78), 2.4)
        # Nội dung phát sóng sống động trên màn hình TV
        _rounded_rect(ctx, 56, 62, 86, 44, 8)
        _fill_and_outline(ctx, (0.98, 0.80, 0.34), 2.2)
        ctx.arc(82, 84, 11, 0, 6.2832)
        _fill_and_outline(ctx, (0.92, 0.38, 0.30), 2.0)

    elif prop_kind == "vector_laptop":
        _draw_laptop_v2(ctx, 4, 80, 0.95)

    elif prop_kind == "vector_desktop":
        _draw_desktop_v2(ctx, 6, 114, 1.0)

    elif prop_kind == "vector_cup":
        # Cốc sứ cartoon sạch sẽ có quai cầm và cà phê/nước bên trong
        ctx.save()
        ctx.translate(22, 44)
        ctx.scale(15, 4)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.24)
        ctx.fill()
        ctx.arc(34, 24, 7.5, -1.45, 1.45)
        ctx.set_source_rgb(0.10, 0.11, 0.14)
        ctx.set_line_width(3.6)
        ctx.stroke()
        _rounded_rect(ctx, 8, 8, 25, 34, 6)
        _fill_and_outline(ctx, (0.98, 0.97, 0.95), 3.2)
        _rounded_rect(ctx, 11, 11, 19, 6, 3)
        _fill_and_outline(ctx, (0.50, 0.31, 0.19), 2.0)

    elif prop_kind == "vector_clock":
        import math as _m
        # Chân đồng hồ + hai quả chuông báo thức cổ điển phía trên
        ctx.move_to(26, 86)
        ctx.line_to(18, 98)
        ctx.move_to(70, 86)
        ctx.line_to(78, 98)
        ctx.move_to(48, 16)
        ctx.line_to(48, 7)
        ctx.set_source_rgb(0.20, 0.24, 0.32)
        ctx.set_line_width(4.5)
        ctx.stroke()
        ctx.arc(24, 20, 12, 2.5, 5.8)
        _fill_and_outline(ctx, (0.88, 0.68, 0.28), 3.0)
        ctx.arc(72, 20, 12, 3.6, 0.65)
        _fill_and_outline(ctx, (0.88, 0.68, 0.28), 3.0)
        ctx.arc(48, 56, 38, 0, 6.2832)
        _fill_and_outline(ctx, (0.20, 0.29, 0.40), 3.6)
        ctx.arc(48, 56, 31, 0, 6.2832)
        _fill_and_outline(ctx, (0.99, 0.96, 0.88), 2.2)
        for tick in range(12):
            ang = tick * _m.pi / 6.0
            ctx.move_to(48 + 23 * _m.sin(ang), 56 - 23 * _m.cos(ang))
            ctx.line_to(48 + 27 * _m.sin(ang), 56 - 27 * _m.cos(ang))
        ctx.set_source_rgb(0.24, 0.28, 0.36)
        ctx.set_line_width(2.2)
        ctx.stroke()
        ctx.move_to(48, 56)
        ctx.line_to(48, 35)
        ctx.move_to(48, 56)
        ctx.line_to(64, 62)
        ctx.set_line_width(3.2)
        ctx.stroke()
        ctx.arc(48, 56, 3.8, 0, 6.2832)
        ctx.set_source_rgb(0.86, 0.32, 0.28)
        ctx.fill()

    elif prop_kind == "vector_window":
        # Cửa sổ phòng chi tiết: thanh treo rèm, khung gỗ, bầu trời + mặt trời + dãy phố xa, bệ cửa và rèm vải uốn mềm
        _rounded_rect(ctx, 30, 20, 300, 210, 10)
        _fill_and_outline(ctx, (0.31, 0.39, 0.48), 3.8)
        _rounded_rect(ctx, 42, 32, 276, 186, 6)
        _fill_and_outline(ctx, (0.68, 0.87, 0.93), 2.4)
        # Mặt trời & mây nhẹ
        ctx.arc(255, 76, 24, 0, 6.2832)
        ctx.set_source_rgb(1.0, 0.90, 0.62)
        ctx.fill()
        # Dãy tòa nhà thành phố phía xa
        skyline = [(48, 152, 36, 64), (92, 134, 38, 82), (138, 118, 42, 98), (188, 146, 36, 70), (230, 128, 40, 88), (276, 140, 36, 76)]
        for bx, by, bw_b, bh_b in skyline:
            _rounded_rect(ctx, bx, by, bw_b, bh_b, 2)
            ctx.set_source_rgb(0.54, 0.71, 0.76)
            ctx.fill()
        # Đố cửa chữ thập sáng màu
        ctx.move_to(180, 33)
        ctx.line_to(180, 216)
        ctx.move_to(44, 125)
        ctx.line_to(316, 125)
        ctx.set_source_rgb(0.95, 0.94, 0.90)
        ctx.set_line_width(6.5)
        ctx.stroke()
        # Rèm vải rủ mềm 2 bên + nếp gấp
        ctx.move_to(24, 16)
        ctx.curve_to(58, 45, 72, 140, 64, 236)
        ctx.line_to(18, 240)
        ctx.close_path()
        _fill_and_outline(ctx, (0.40, 0.51, 0.58), 3.0)
        ctx.move_to(336, 16)
        ctx.curve_to(302, 45, 288, 140, 296, 236)
        ctx.line_to(342, 240)
        ctx.close_path()
        _fill_and_outline(ctx, (0.40, 0.51, 0.58), 3.0)
        ctx.move_to(38, 30)
        ctx.curve_to(48, 95, 50, 165, 44, 232)
        ctx.move_to(322, 30)
        ctx.curve_to(312, 95, 310, 165, 316, 232)
        ctx.set_source_rgba(0.22, 0.30, 0.36, 0.55)
        ctx.set_line_width(2.0)
        ctx.stroke()
        # Thanh suốt treo rèm & bệ cửa gỗ
        _rounded_rect(ctx, 10, 10, 340, 8, 4)
        _fill_and_outline(ctx, wood_dark, 2.6)
        _rounded_rect(ctx, 20, 224, 320, 14, 5)
        _fill_and_outline(ctx, wood_light, 3.2)

    elif prop_kind == "vector_bedside_table":
        # Tủ đầu giường 2 ngăn kéo có chân gỗ, bóng sàn và tay nắm đồng
        ctx.save()
        ctx.translate(62, 123)
        ctx.scale(48, 5)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.25)
        ctx.fill()
        _rounded_rect(ctx, 22, 100, 12, 22, 3)
        _fill_and_outline(ctx, wood_dark, 3.0)
        _rounded_rect(ctx, 90, 100, 12, 22, 3)
        _fill_and_outline(ctx, wood_dark, 3.0)
        _rounded_rect(ctx, 16, 20, 92, 84, 6)
        _fill_and_outline(ctx, wood_mid, 3.6)
        _rounded_rect(ctx, 10, 10, 104, 14, 4)
        _fill_and_outline(ctx, wood_light, 3.6)
        for dy_d in (30, 64):
            _rounded_rect(ctx, 24, dy_d, 76, 26, 4)
            _fill_and_outline(ctx, wood_light, 2.4)
            ctx.arc(62, dy_d + 13, 3.8, 0, 6.2832)
            _fill_and_outline(ctx, (0.90, 0.72, 0.34), 2.0)

    elif prop_kind == "vector_phone":
        _rounded_rect(ctx, 3, 3, 22, 40, 5)
        _fill_and_outline(ctx, (0.14, 0.20, 0.28), 2.8)
        _rounded_rect(ctx, 6, 7, 16, 30, 2)
        _fill_and_outline(ctx, (0.62, 0.86, 0.96), 1.6)
        _rounded_rect(ctx, 8, 11, 12, 6, 1.5)
        ctx.set_source_rgb(1.0, 1.0, 1.0)
        ctx.fill()
        _rounded_rect(ctx, 8, 20, 12, 6, 1.5)
        ctx.set_source_rgb(0.95, 0.82, 0.56)
        ctx.fill()

    elif prop_kind == "vector_contract":
        # Sealed folded contract parchment with warm golden rim & red wax seal (clearly visible on desk)
        ctx.save()
        # Subtle warm amber highlight aura around the sealed contract
        _rounded_rect(ctx, 2, 4, 92, 56, 7)
        ctx.set_source_rgba(0.98, 0.80, 0.36, 0.32)
        ctx.fill()
        # Parchment body
        _rounded_rect(ctx, 7, 9, 82, 46, 5)
        _fill_and_outline(ctx, (0.97, 0.92, 0.80), 3.0)
        # Inner gold-ink decorative border
        _rounded_rect(ctx, 13, 14, 70, 36, 3)
        ctx.set_source_rgb(0.68, 0.52, 0.24)
        ctx.set_line_width(1.6)
        ctx.stroke()
        # Title bar & folded ink lines
        ctx.set_source_rgb(0.22, 0.18, 0.14)
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(9.5)
        ctx.move_to(20, 27)
        ctx.show_text("CONTRACT")
        ctx.set_line_width(1.6)
        ctx.set_source_rgb(0.45, 0.40, 0.34)
        for ly in (34, 40, 45):
            ctx.move_to(20, ly)
            ctx.line_to(58, ly)
        ctx.stroke()
        # Iconic red wax seal on lower-right corner
        ctx.new_sub_path()
        ctx.arc(71, 39, 8.5, 0, 6.2832)
        _fill_and_outline(ctx, (0.82, 0.20, 0.22), 2.2)
        ctx.arc(71, 39, 4.2, 0, 6.2832)
        ctx.set_source_rgb(0.94, 0.68, 0.34)
        ctx.fill()
        ctx.restore()

    elif prop_kind == "vector_contract_open":
        # Open unfolded two-page Life Odds Contract — crisp, readable in hand and close-up!
        ctx.save()
        # Outer warm glow
        _rounded_rect(ctx, 2, 2, 164, 118, 8)
        ctx.set_source_rgba(0.98, 0.80, 0.38, 0.24)
        ctx.fill()
        # Left & right unfolded parchment sheet
        _rounded_rect(ctx, 7, 7, 154, 108, 6)
        _fill_and_outline(ctx, (0.98, 0.94, 0.83), 3.2)
        # Subtle center fold crease
        ctx.move_to(84, 9)
        ctx.line_to(84, 113)
        ctx.set_source_rgba(0.55, 0.45, 0.30, 0.35)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # Inner gold frame
        _rounded_rect(ctx, 14, 13, 140, 96, 3)
        ctx.set_source_rgb(0.72, 0.54, 0.24)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # Header text
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_source_rgb(0.18, 0.14, 0.10)
        ctx.set_font_size(11.5)
        ctx.move_to(22, 31)
        ctx.show_text("LIFE ODDS CONTRACT")
        # Divider
        ctx.move_to(22, 37)
        ctx.line_to(146, 37)
        ctx.set_source_rgb(0.72, 0.54, 0.24)
        ctx.set_line_width(1.6)
        ctx.stroke()
        # Clause lines (readable at close-up!)
        ctx.set_font_size(9.5)
        ctx.set_source_rgb(0.20, 0.26, 0.36)
        ctx.move_to(22, 54)
        ctx.show_text("TRUE ODDS: 12% -> 94%")
        ctx.set_source_rgb(0.78, 0.18, 0.18)
        ctx.move_to(22, 71)
        ctx.show_text("COST: -1 DAY LIFESPAN")
        # Signature line & wax seal
        ctx.set_source_rgb(0.38, 0.34, 0.28)
        ctx.set_line_width(1.6)
        ctx.move_to(22, 95)
        ctx.line_to(96, 95)
        ctx.stroke()
        ctx.set_font_size(7.5)
        ctx.move_to(22, 104)
        ctx.show_text("SIGN TO ACTIVATE")
        ctx.new_sub_path()
        ctx.arc(130, 91, 11.5, 0, 6.2832)
        _fill_and_outline(ctx, (0.84, 0.20, 0.22), 2.4)
        ctx.arc(130, 91, 5.5, 0, 6.2832)
        ctx.set_source_rgb(0.95, 0.72, 0.34)
        ctx.fill()
        ctx.restore()

    elif prop_kind == "vector_book":
        _rounded_rect(ctx, 4, 8, 64, 38, 5)
        _fill_and_outline(ctx, (0.24, 0.44, 0.66), 3.0)
        _rounded_rect(ctx, 8, 10, 27, 32, 2)
        _fill_and_outline(ctx, (0.98, 0.96, 0.90), 1.8)
        _rounded_rect(ctx, 37, 10, 27, 32, 2)
        _fill_and_outline(ctx, (0.95, 0.93, 0.87), 1.8)
        for ry_l in (17, 23, 29, 35):
            ctx.move_to(13, ry_l)
            ctx.line_to(30, ry_l)
            ctx.move_to(42, ry_l)
            ctx.line_to(59, ry_l)
        ctx.set_source_rgb(0.62, 0.66, 0.70)
        ctx.set_line_width(1.6)
        ctx.stroke()
        _rounded_rect(ctx, 34, 10, 4, 38, 1)
        ctx.set_source_rgb(0.84, 0.30, 0.28)
        ctx.fill()

    elif prop_kind == "vector_bookshelf":
        # Tủ sách gỗ cao 4 tầng nhiều sách màu, khung ảnh nhỏ và chậu cây trang trí
        ctx.save()
        ctx.translate(95, 370)
        ctx.scale(82, 8)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.25)
        ctx.fill()
        _rounded_rect(ctx, 14, 24, 162, 342, 8)
        _fill_and_outline(ctx, wood_mid, 4.0)
        _rounded_rect(ctx, 24, 34, 142, 320, 4)
        _fill_and_outline(ctx, wood_dark, 2.6)
        shelf_ys = [110, 190, 270, 350]
        book_cols = [(0.86, 0.38, 0.32), (0.28, 0.56, 0.78), (0.92, 0.74, 0.32), (0.36, 0.68, 0.54), (0.64, 0.48, 0.74)]
        for s_idx, sy_s in enumerate(shelf_ys):
            if s_idx < 3:
                _rounded_rect(ctx, 22, sy_s, 146, 12, 3)
                _fill_and_outline(ctx, wood_light, 2.6)
            bx_cur = 30
            for b_i in range(5):
                bw_bk = 16 + ((s_idx + b_i) % 3) * 4
                bh_bk = 48 + ((s_idx * 2 + b_i) % 3) * 7
                if bx_cur + bw_bk > 152:
                    break
                _rounded_rect(ctx, bx_cur, sy_s - bh_bk, bw_bk, bh_bk, 2.5)
                _fill_and_outline(ctx, book_cols[(s_idx + b_i) % len(book_cols)], 2.2)
                bx_cur += bw_bk + 3
        # Chậu cây nhỏ trên đỉnh tủ
        _rounded_rect(ctx, 124, 6, 28, 18, 4)
        _fill_and_outline(ctx, (0.76, 0.46, 0.32), 2.4)
        ctx.arc(138, 4, 10, 0, 6.2832)
        _fill_and_outline(ctx, (0.38, 0.66, 0.48), 2.2)

    elif prop_kind == "vector_wall_shelf":
        # Kệ gỗ treo tường có sách màu, lọ gốm và chậu cây nhỏ
        _rounded_rect(ctx, 36, 62, 12, 20, 3)
        _fill_and_outline(ctx, wood_dark, 2.4)
        _rounded_rect(ctx, 192, 62, 12, 20, 3)
        _fill_and_outline(ctx, wood_dark, 2.4)
        _rounded_rect(ctx, 12, 52, 216, 14, 4)
        _fill_and_outline(ctx, wood_light, 3.2)
        b_specs = [(28, 12, 15, 40, (0.86, 0.40, 0.34)), (45, 16, 14, 36, (0.30, 0.58, 0.78)), (61, 10, 16, 42, (0.92, 0.74, 0.34)), (79, 18, 14, 34, (0.38, 0.68, 0.54))]
        for bx_s, by_s, bw_s, bh_s, bcol in b_specs:
            _rounded_rect(ctx, bx_s, by_s, bw_s, bh_s, 2.5)
            _fill_and_outline(ctx, bcol, 2.2)
        # Chậu cây nhỏ & bình gốm
        _rounded_rect(ctx, 174, 30, 30, 22, 5)
        _fill_and_outline(ctx, (0.78, 0.48, 0.34), 2.4)
        ctx.arc(189, 24, 13, 0, 6.2832)
        _fill_and_outline(ctx, (0.38, 0.66, 0.50), 2.4)
        _rounded_rect(ctx, 132, 22, 22, 30, 8)
        _fill_and_outline(ctx, (0.88, 0.84, 0.76), 2.2)

    elif prop_kind == "vector_picture_frame":
        # Tranh phong cảnh đồi núi ấm cúng treo tường
        _rounded_rect(ctx, 10, 10, 200, 130, 9)
        _fill_and_outline(ctx, (0.48, 0.55, 0.56), 3.6)
        _rounded_rect(ctx, 22, 22, 176, 106, 4)
        _fill_and_outline(ctx, (0.93, 0.89, 0.80), 2.2)
        ctx.arc(158, 52, 16, 0, 6.2832)
        ctx.set_source_rgb(0.96, 0.76, 0.42)
        ctx.fill()
        ctx.move_to(26, 124)
        ctx.line_to(78, 68)
        ctx.line_to(118, 102)
        ctx.line_to(156, 56)
        ctx.line_to(194, 124)
        ctx.close_path()
        _fill_and_outline(ctx, (0.53, 0.66, 0.55), 2.2)

    elif prop_kind == "vector_desk_lamp":
        # Đèn học để bàn khớp gập cổ điển ấm áp
        _rounded_rect(ctx, 18, 96, 42, 10, 5)
        _fill_and_outline(ctx, (0.24, 0.28, 0.34), 3.0)
        ctx.move_to(39, 96)
        ctx.line_to(22, 54)
        ctx.line_to(46, 22)
        ctx.set_source_rgb(0.24, 0.28, 0.34)
        ctx.set_line_width(5.0)
        ctx.stroke()
        ctx.arc(22, 54, 5, 0, 6.2832)
        _fill_and_outline(ctx, (0.88, 0.70, 0.32), 2.0)
        ctx.move_to(38, 16)
        ctx.line_to(68, 30)
        ctx.line_to(56, 46)
        ctx.line_to(32, 32)
        ctx.close_path()
        _fill_and_outline(ctx, (0.92, 0.72, 0.30), 2.8)

    elif prop_kind == "vector_floor_lamp":
        # Đèn cây đứng góc phòng tạo chiều sâu ấm áp
        ctx.save()
        ctx.translate(58, 350)
        ctx.scale(38, 6)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.07, 0.10, 0.24)
        ctx.fill()
        _rounded_rect(ctx, 26, 336, 64, 14, 6)
        _fill_and_outline(ctx, wood_dark, 3.2)
        ctx.move_to(58, 336)
        ctx.line_to(58, 86)
        ctx.set_source_rgb(0.28, 0.30, 0.34)
        ctx.set_line_width(6.0)
        ctx.stroke()
        ctx.move_to(28, 20)
        ctx.line_to(88, 20)
        ctx.line_to(102, 92)
        ctx.line_to(14, 92)
        ctx.close_path()
        _fill_and_outline(ctx, (0.97, 0.89, 0.72), 3.4)

    elif prop_kind == "vector_bicycle":
        import math as _math
        rw_cx, rw_cy, w_r = 72.0, 144.0, 58.0
        fw_cx, fw_cy = 250.0, 144.0
        cr_cx, cr_cy, cr_r = 148.0, 148.0, 23.0
        seat_x, seat_y = 124.0, 78.0
        hb_x, hb_y = 212.0, 60.0
        ht_top = (212.0, 78.0)
        ht_bot = (224.0, 108.0)
        st_top = (128.0, 88.0)

        def _draw_wheel(wcx: float, wcy: float, rad: float, ang: float) -> None:
            # Nan hoa xoay theo wheel_angle
            ctx.save()
            ctx.translate(wcx, wcy)
            ctx.rotate(ang)
            ctx.set_source_rgb(0.45, 0.50, 0.56)
            ctx.set_line_width(2.0)
            for si in range(8):
                sa = si * (_math.pi / 4.0)
                ctx.move_to(0, 0)
                ctx.line_to(_math.cos(sa) * (rad - 6.0), _math.sin(sa) * (rad - 6.0))
                ctx.stroke()
            # Vạch phản quang nhỏ trên vành để thấy rõ tốc độ quay
            ctx.set_source_rgb(0.95, 0.78, 0.30)
            ctx.set_line_width(3.2)
            ctx.arc(0, 0, rad - 7.0, -0.25, 0.25)
            ctx.stroke()
            ctx.restore()
            # Lốp & vành
            ctx.arc(wcx, wcy, rad - 2.0, 0, 2.0 * _math.pi)
            ctx.set_source_rgb(0.14, 0.16, 0.20)
            ctx.set_line_width(8.0)
            ctx.stroke()
            ctx.arc(wcx, wcy, rad - 6.5, 0, 2.0 * _math.pi)
            ctx.set_source_rgb(0.76, 0.80, 0.86)
            ctx.set_line_width(2.6)
            ctx.stroke()
            # Trục giữa
            ctx.arc(wcx, wcy, 6.5, 0, 2.0 * _math.pi)
            _fill_and_outline(ctx, (0.35, 0.40, 0.46), 2.5)

        def _draw_pedal_arm(ang: float, is_front: bool) -> None:
            px = cr_cx + _math.cos(ang) * cr_r
            py = cr_cy + _math.sin(ang) * cr_r
            ctx.move_to(cr_cx, cr_cy)
            ctx.line_to(px, py)
            ctx.set_source_rgb(0.14, 0.16, 0.20)
            ctx.set_line_width(8.5 if is_front else 7.5)
            ctx.stroke()
            ctx.move_to(cr_cx, cr_cy)
            ctx.line_to(px, py)
            ctx.set_source_rgb(0.68, 0.73, 0.79) if is_front else ctx.set_source_rgb(0.45, 0.49, 0.54)
            ctx.set_line_width(4.2 if is_front else 3.6)
            ctx.stroke()
            # Bàn đạp luôn giữ nằm ngang
            _rounded_rect(ctx, px - 10.0, py - 3.8, 20.0, 7.6, 2.5)
            _fill_and_outline(ctx, (0.20, 0.24, 0.30) if is_front else (0.14, 0.17, 0.22), 2.2)

        if part in ("full", "rear"):
            # Bóng tiếp xúc đất
            ctx.save()
            ctx.translate(160.0, 200.0)
            ctx.scale(132.0, 6.5)
            ctx.arc(0, 0, 1.0, 0, 2.0 * _math.pi)
            ctx.restore()
            ctx.set_source_rgba(0.06, 0.08, 0.12, 0.24)
            ctx.fill()

            # Đùi đĩa & bàn đạp xa (lệch 180°)
            _draw_pedal_arm(crank_angle + _math.pi, is_front=False)

            # Hai bánh xe
            _draw_wheel(rw_cx, rw_cy, w_r, wheel_angle)
            _draw_wheel(fw_cx, fw_cy, w_r, wheel_angle)

            # Sợi xích đơn giản
            ctx.move_to(rw_cx, rw_cy - 6.0)
            ctx.line_to(cr_cx, cr_cy - 12.0)
            ctx.move_to(rw_cx, rw_cy + 6.0)
            ctx.line_to(cr_cx, cr_cy + 12.0)
            ctx.set_source_rgb(0.22, 0.25, 0.30)
            ctx.set_line_width(2.4)
            ctx.stroke()

            # Khung xe màu xanh cổ vịt nổi bật đồng bộ nhân vật
            frame_col = (0.18, 0.56, 0.66)
            for p0, p1, w_out, w_in in (
                ((rw_cx, rw_cy), (cr_cx, cr_cy), 10.0, 5.2),
                ((rw_cx, rw_cy), st_top, 10.0, 5.2),
                ((cr_cx, cr_cy), st_top, 12.0, 6.6),
                ((cr_cx, cr_cy), ht_bot, 12.0, 6.6),
                (st_top, ht_top, 11.5, 6.2),
                (ht_top, ht_bot, 12.0, 6.6),
                (ht_bot, (fw_cx, fw_cy), 10.5, 5.6),
            ):
                ctx.move_to(*p0)
                ctx.line_to(*p1)
                ctx.set_source_rgb(0.08, 0.09, 0.12)
                ctx.set_line_width(w_out)
                ctx.stroke()
                ctx.move_to(*p0)
                ctx.line_to(*p1)
                ctx.set_source_rgb(*frame_col)
                ctx.set_line_width(w_in)
                ctx.stroke()

            # Cọc yên & yên xe
            ctx.move_to(st_top[0], st_top[1])
            ctx.line_to(seat_x + 4.0, seat_y + 4.0)
            ctx.set_source_rgb(0.10, 0.12, 0.15)
            ctx.set_line_width(9.0)
            ctx.stroke()
            ctx.move_to(st_top[0], st_top[1])
            ctx.line_to(seat_x + 4.0, seat_y + 4.0)
            ctx.set_source_rgb(0.68, 0.72, 0.78)
            ctx.set_line_width(4.5)
            ctx.stroke()
            ctx.move_to(seat_x - 20.0, seat_y + 3.0)
            ctx.curve_to(seat_x - 16.0, seat_y - 6.0, seat_x + 12.0, seat_y - 5.0, seat_x + 22.0, seat_y + 1.0)
            ctx.curve_to(seat_x + 18.0, seat_y + 9.0, seat_x - 12.0, seat_y + 9.0, seat_x - 20.0, seat_y + 3.0)
            ctx.close_path()
            _fill_and_outline(ctx, (0.20, 0.23, 0.28), 3.0)

            # Cổ lái & ghi đông
            ctx.move_to(ht_top[0], ht_top[1])
            ctx.line_to(hb_x + 2.0, hb_y + 6.0)
            ctx.line_to(hb_x - 6.0, hb_y)
            ctx.set_source_rgb(0.10, 0.12, 0.15)
            ctx.set_line_width(9.5)
            ctx.stroke()
            ctx.move_to(ht_top[0], ht_top[1])
            ctx.line_to(hb_x + 2.0, hb_y + 6.0)
            ctx.line_to(hb_x - 6.0, hb_y)
            ctx.set_source_rgb(0.70, 0.74, 0.80)
            ctx.set_line_width(4.8)
            ctx.stroke()
            # Tay nắm ghi đông
            ctx.move_to(hb_x - 14.0, hb_y + 1.0)
            ctx.line_to(hb_x + 4.0, hb_y - 1.0)
            ctx.set_source_rgb(0.20, 0.22, 0.26)
            ctx.set_line_width(9.5)
            ctx.stroke()

        if part in ("full", "front"):
            # Đĩa xích xoay theo crank_angle
            ctx.save()
            ctx.translate(cr_cx, cr_cy)
            ctx.rotate(crank_angle)
            ctx.arc(0, 0, 14.0, 0, 2.0 * _math.pi)
            _fill_and_outline(ctx, (0.34, 0.39, 0.45), 2.8)
            ctx.set_source_rgb(0.76, 0.80, 0.85)
            ctx.set_line_width(2.2)
            for ti in range(5):
                ta = ti * (2.0 * _math.pi / 5.0)
                ctx.move_to(0, 0)
                ctx.line_to(_math.cos(ta) * 11.0, _math.sin(ta) * 11.0)
                ctx.stroke()
            ctx.restore()
            # Đùi đĩa & bàn đạp gần
            _draw_pedal_arm(crank_angle, is_front=True)
            ctx.arc(cr_cx, cr_cy, 4.5, 0, 2.0 * _math.pi)
            _fill_and_outline(ctx, (0.85, 0.88, 0.92), 2.0)

    ctx.restore()
    return style_lib.surface_to_pil(surf)

