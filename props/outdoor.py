"""Các prop bổ sung cho bedroom, kitchen, cafe, street, park, classroom, rooftop."""

from __future__ import annotations

import cairo

from props import (
    LightSource,
    OccluderBox,
    PropDrawResult,
    SeatAnchor,
    register_prop,
)
from style import (
    RgbColor,
    StyleContext,
    draw_filled_outlined_rect,
    draw_line,
    rounded_rect_path,
    set_outline_source,
    set_source_rgb,
    shade_color,
)


@register_prop("chair", layer="mid", description="Ghế gỗ/kim loại đơn (dùng cho cafe/bếp)")
def draw_chair(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    facing: str = "right",
    anchor_id: str = "chair",
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    seat_y = y + h * 0.54
    leg_h = max(8.0, (y + h) - (seat_y + h * 0.08))
    back_x = x + w * 0.10 if facing == "right" else x + w * 0.74
    draw_filled_outlined_rect(ctx, back_x, y, w * 0.16, h * 0.56, wood, style, radius=4.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.16, seat_y + h * 0.08, 10, leg_h, wood, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.74, seat_y + h * 0.08, 10, leg_h, wood, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.10, seat_y, w * 0.80, h * 0.12, shade_color(wood, 0.08), style, radius=5.0)
    return PropDrawResult(
        ground_y=y + h,
        seat_anchors=[SeatAnchor(id=anchor_id, x=x + w * 0.5, y=seat_y, facing=facing)],
    )


@register_prop("bed", layer="mid", description="Giường ngủ có gối và chăn, có seat_anchor")
def draw_bed(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "bed_1",
    **_,
) -> PropDrawResult:
    wood = palette["wood_dark"]
    sheet = palette["fabric_secondary"]
    seat_y = y + h * 0.54
    draw_filled_outlined_rect(ctx, x, y, w * 0.12, h, wood, style, radius=6.0)
    draw_filled_outlined_rect(ctx, x + w * 0.90, y + h * 0.38, w * 0.10, h * 0.62, wood, style, radius=5.0)
    draw_filled_outlined_rect(ctx, x + w * 0.10, seat_y, w * 0.82, h * 0.30, (248, 246, 242), style, radius=8.0)
    draw_filled_outlined_rect(ctx, x + w * 0.34, seat_y - 2, w * 0.58, h * 0.32, sheet, style, radius=10.0)
    draw_filled_outlined_rect(ctx, x + w * 0.12, seat_y - h * 0.14, w * 0.20, h * 0.16, (255, 255, 255), style, radius=8.0, detail=True)
    return PropDrawResult(
        ground_y=y + h,
        seat_anchors=[SeatAnchor(id=anchor_id, x=x + w * 0.52, y=seat_y, facing="right")],
    )


@register_prop("kitchen_counter", layer="mid", description="Tủ bếp và bồn rửa")
def draw_kitchen_counter(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "kitchen_counter",
    fg_ctx: cairo.Context | None = None,
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    top_h = h * 0.14
    draw_filled_outlined_rect(ctx, x, y + top_h, w, h - top_h, palette["wall_trim"], style, radius=6.0)
    for i in range(1, 3):
        draw_line(ctx, x + w * (i / 3.0), y + top_h + 6, x + w * (i / 3.0), y + h - 6, style, detail=True)
    target = fg_ctx if fg_ctx is not None else ctx
    draw_filled_outlined_rect(target, x - 4, y, w + 8, top_h, wood, style, radius=5.0)
    return PropDrawResult(ground_y=y + h, occluders=[OccluderBox(id=anchor_id, x=x, y=y, w=w, h=top_h)])


@register_prop("tv", layer="windows_decor", description="TV màn hình phẳng treo tường")
def draw_tv(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    del palette
    draw_filled_outlined_rect(ctx, x, y, w, h, (34, 38, 48), style, radius=8.0, shadow_strip=None)
    rounded_rect_path(ctx, x + 8, y + 8, w - 16, h - 16, 4.0)
    set_source_rgb(ctx, (62, 82, 114))
    ctx.fill()
    return PropDrawResult()


@register_prop("phone", layer="mid", description="Điện thoại đặt trên bàn")
def draw_phone(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    del palette
    draw_filled_outlined_rect(ctx, x, y, w, h, (62, 68, 82), style, radius=4.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + 3, y + 4, w - 6, h - 8, (158, 204, 240), style, radius=2.0, detail=True, shadow_strip=None)
    return PropDrawResult()


@register_prop("soda_can", layer="mid", description="Lon nước ngọt trên bàn")
def draw_soda_can(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x, y, w, h, palette["accent_warm"], style, radius=4.0, detail=True, shadow_strip="right")
    draw_filled_outlined_rect(ctx, x + 2, y + h * 0.35, w - 4, h * 0.25, (245, 245, 245), style, radius=1.0, detail=True, shadow_strip=None)
    return PropDrawResult()


@register_prop("book", layer="mid", description="Quyển sách đặt trên bàn")
def draw_book(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x, y, w, h, palette["accent_cool"], style, radius=3.0, detail=True)
    return PropDrawResult()


@register_prop("desk_lamp", layer="mid", description="Đèn bàn học/làm việc")
def draw_desk_lamp(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    metal = palette["metal"]
    draw_filled_outlined_rect(ctx, x + w * 0.20, y + h - 10, w * 0.60, 10, metal, style, radius=4.0, detail=True, shadow_strip=None)
    draw_line(ctx, x + w * 0.50, y + h - 10, x + w * 0.35, y + h * 0.35, style, detail=True)
    draw_line(ctx, x + w * 0.35, y + h * 0.35, x + w * 0.65, y + h * 0.18, style, detail=True)
    draw_filled_outlined_rect(ctx, x + w * 0.45, y + h * 0.08, w * 0.40, h * 0.22, palette["accent_warm"], style, radius=6.0, detail=True)
    return PropDrawResult(
        light_sources=[LightSource(x=x + w * 0.65, y=y + h * 0.25, radius=h * 1.8, color=(255, 218, 136), intensity=0.75)]
    )


@register_prop("door", layer="windows_decor", description="Cửa ra vào")
def draw_door(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x, y, w, h, palette["wood_primary"], style, radius=6.0, shadow_strip="right")
    draw_filled_outlined_rect(ctx, x + w * 0.14, y + h * 0.08, w * 0.72, h * 0.36, shade_color(palette["wood_primary"], -0.10), style, radius=4.0, detail=True, shadow_strip=None)
    set_source_rgb(ctx, palette["accent_warm"])
    ctx.arc(x + w * 0.82, y + h * 0.54, max(4.0, w * 0.06), 0, 6.2832)
    ctx.fill_preserve()
    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_detail)
    ctx.stroke()
    return PropDrawResult()


@register_prop("wall_clock", layer="windows_decor", description="Đồng hồ treo tường")
def draw_wall_clock(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    cx, cy = x + w * 0.5, y + h * 0.5
    r = min(w, h) * 0.46
    set_source_rgb(ctx, (250, 248, 244))
    ctx.arc(cx, cy, r, 0, 6.2832)
    ctx.fill_preserve()
    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_main)
    ctx.stroke()
    draw_line(ctx, cx, cy, cx, cy - r * 0.55, style, detail=True)
    draw_line(ctx, cx, cy, cx + r * 0.45, cy + r * 0.15, style, detail=True)
    return PropDrawResult()


@register_prop("car", layer="mid", description="Xe hơi đỗ trên đường")
def draw_car(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    body_col = palette["accent_cool"]
    draw_filled_outlined_rect(ctx, x + w * 0.18, y, w * 0.58, h * 0.48, body_col, style, radius=14.0, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.24, y + h * 0.08, w * 0.46, h * 0.30, (190, 224, 246), style, radius=6.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x, y + h * 0.38, w, h * 0.42, body_col, style, radius=12.0, shadow_strip="bottom")
    for wx in (x + w * 0.22, x + w * 0.78):
        set_source_rgb(ctx, (38, 42, 48))
        ctx.arc(wx, y + h * 0.80, h * 0.18, 0, 6.2832)
        ctx.fill_preserve()
        set_outline_source(ctx, style)
        ctx.set_line_width(style.outline_main)
        ctx.stroke()
    return PropDrawResult(ground_y=y + h)


@register_prop("house", layer="windows_decor", description="Ngôi nhà phố phía sau đường")
def draw_house(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    time_name: str = "day",
    **_,
) -> PropDrawResult:
    wall_h = h * 0.68
    wall_y = y + h - wall_h
    draw_filled_outlined_rect(ctx, x + w * 0.06, wall_y, w * 0.88, wall_h, palette["wall"], style, radius=4.0)
    # Mái nhà tam giác
    ctx.move_to(x, wall_y + 4)
    ctx.line_to(x + w * 0.5, y)
    ctx.line_to(x + w, wall_y + 4)
    ctx.close_path()
    set_source_rgb(ctx, palette["accent_warm"])
    ctx.fill_preserve()
    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_main)
    ctx.stroke()
    # Cửa sổ & cửa chính
    win_col = (252, 222, 126) if time_name in ("evening", "night") else (168, 212, 242)
    draw_filled_outlined_rect(ctx, x + w * 0.18, wall_y + wall_h * 0.22, w * 0.22, wall_h * 0.28, win_col, style, radius=4.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.56, wall_y + wall_h * 0.34, w * 0.22, wall_h * 0.66, palette["wood_primary"], style, radius=4.0, detail=True)
    return PropDrawResult(ground_y=y + h)


@register_prop("tree", layer="mid", description="Cây xanh ngoài trời")
def draw_tree(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    cx = x + w * 0.5
    draw_filled_outlined_rect(ctx, cx - w * 0.10, y + h * 0.45, w * 0.20, h * 0.55, palette["wood_dark"], style, radius=4.0)
    for dx, dy, r in [(-0.22, 0.34, 0.28), (0.22, 0.36, 0.26), (0.0, 0.24, 0.34)]:
        set_source_rgb(ctx, palette["plant_leaf"])
        ctx.arc(cx + w * dx, y + h * dy, w * r, 0, 6.2832)
        ctx.fill_preserve()
        set_outline_source(ctx, style)
        ctx.set_line_width(style.outline_main)
        ctx.stroke()
    return PropDrawResult(ground_y=y + h)


@register_prop("street_lamp", layer="mid", description="Cột đèn đường phát sáng buổi tối/đêm")
def draw_street_lamp(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    metal = palette["metal"]
    cx = x + w * 0.35
    draw_filled_outlined_rect(ctx, cx - 5, y + h * 0.08, 10, h * 0.92, shade_color(metal, -0.25), style, radius=4.0, detail=True, shadow_strip=None)
    draw_line(ctx, cx, y + h * 0.08, x + w * 0.80, y + h * 0.08, style, detail=False)
    draw_filled_outlined_rect(ctx, x + w * 0.65, y + h * 0.08, w * 0.28, h * 0.08, (255, 232, 152), style, radius=6.0, detail=True, shadow_strip=None)
    return PropDrawResult(
        ground_y=y + h,
        light_sources=[LightSource(x=x + w * 0.78, y=y + h * 0.16, radius=h * 0.85, color=(255, 218, 130), intensity=0.95)],
    )


@register_prop("park_bench", layer="mid", description="Ghế đá/gỗ công viên có 2 seat_anchor")
def draw_park_bench(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "bench",
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    metal = palette["metal"]
    seat_y = y + h * 0.56
    leg_h = max(8.0, (y + h) - (seat_y + 8))
    draw_filled_outlined_rect(ctx, x + w * 0.10, seat_y + 8, 12, leg_h, metal, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.84, seat_y + 8, 12, leg_h, metal, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.05, y + h * 0.10, w * 0.90, h * 0.36, wood, style, radius=6.0)
    draw_filled_outlined_rect(ctx, x, seat_y, w, h * 0.14, shade_color(wood, 0.08), style, radius=6.0)
    return PropDrawResult(
        ground_y=y + h,
        seat_anchors=[
            SeatAnchor(id=f"{anchor_id}_1", x=x + w * 0.34, y=seat_y, facing="right"),
            SeatAnchor(id=f"{anchor_id}_2", x=x + w * 0.66, y=seat_y, facing="left"),
        ],
    )


@register_prop("cafe_table", layer="mid", description="Bàn tròn quán cà phê")
def draw_cafe_table(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "cafe_table_1",
    fg_ctx: cairo.Context | None = None,
    **_,
) -> PropDrawResult:
    metal = palette["metal"]
    wood = palette["wood_primary"]
    top_h = max(14.0, h * 0.14)
    draw_filled_outlined_rect(ctx, x + w * 0.46, y + top_h, w * 0.08, h - top_h - 10, metal, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.25, y + h - 12, w * 0.50, 12, metal, style, radius=4.0, detail=True, shadow_strip=None)
    target = fg_ctx if fg_ctx is not None else ctx
    draw_filled_outlined_rect(target, x, y, w, top_h, wood, style, radius=6.0)
    return PropDrawResult(ground_y=y + h, occluders=[OccluderBox(id=anchor_id, x=x, y=y, w=w, h=top_h)])


@register_prop("whiteboard", layer="windows_decor", description="Bảng trắng lớp học")
def draw_whiteboard(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x, y, w, h, palette["metal"], style, radius=6.0, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + 10, y + 10, w - 20, h - 20, (250, 252, 255), style, radius=3.0, detail=True, shadow_strip=None)
    return PropDrawResult()


@register_prop("school_desk", layer="mid", description="Bàn học sinh")
def draw_school_desk(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "school_desk_1",
    fg_ctx: cairo.Context | None = None,
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    metal = palette["metal"]
    top_h = h * 0.18
    draw_filled_outlined_rect(ctx, x + w * 0.12, y + top_h, 10, h - top_h, metal, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.80, y + top_h, 10, h - top_h, metal, style, radius=2.0, detail=True, shadow_strip=None)
    target = fg_ctx if fg_ctx is not None else ctx
    draw_filled_outlined_rect(target, x, y, w, top_h, wood, style, radius=5.0)
    return PropDrawResult(ground_y=y + h, occluders=[OccluderBox(id=anchor_id, x=x, y=y, w=w, h=top_h)])
