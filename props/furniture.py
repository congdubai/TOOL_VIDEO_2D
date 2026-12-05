"""Các prop nội thất (bàn, ghế, sofa, tủ sách, kệ TV) cho office và living_room."""

from __future__ import annotations

import cairo

from props import (
    HandAnchor,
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


@register_prop("desk", layer="mid", description="Bàn làm việc gỗ/kim loại có mặt bàn che chân")
def draw_desk(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "desk",
    fg_ctx: cairo.Context | None = None,
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    wood_dark = palette["wood_dark"]
    leg_w = max(12.0, w * 0.05)
    top_h = max(18.0, h * 0.16)

    # Chân bàn & hộc tủ phía sau (vẽ ở lớp mid)
    draw_filled_outlined_rect(ctx, x + w * 0.06, y + top_h * 0.8, leg_w, h - top_h * 0.8, wood_dark, style, radius=4.0, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.88, y + top_h * 0.8, leg_w, h - top_h * 0.8, wood_dark, style, radius=4.0, shadow_strip=None)

    # Hộc tủ bên phải
    drawer_w = w * 0.24
    drawer_x = x + w * 0.68
    drawer_h = h * 0.56
    draw_filled_outlined_rect(ctx, drawer_x, y + top_h * 0.9, drawer_w, drawer_h, wood, style, radius=6.0)
    draw_line(ctx, drawer_x + 8, y + top_h + drawer_h * 0.45, drawer_x + drawer_w - 8, y + top_h + drawer_h * 0.45, style, detail=True)

    # Mặt bàn (vẽ ở fg_ctx nếu có để che đùi/chân nhân vật ngồi sau bàn, đồng thời vẽ ở mid nếu không truyền fg_ctx)
    target_ctx = fg_ctx if fg_ctx is not None else ctx
    draw_filled_outlined_rect(target_ctx, x, y, w, top_h, wood, style, radius=6.0, shadow_strip="bottom")

    return PropDrawResult(
        ground_y=y + h,
        hand_anchors=[
            HandAnchor(id=f"{anchor_id}_top_left", x=x + w * 0.25, y=y),
            HandAnchor(id=f"{anchor_id}_top_center", x=x + w * 0.50, y=y),
        ],
        occluders=[OccluderBox(id=f"{anchor_id}_top", x=x, y=y, w=w, h=top_h)],
    )


@register_prop("office_chair", layer="mid", description="Ghế xoay văn phòng có seat_anchor")
def draw_office_chair(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    facing: str = "right",
    anchor_id: str = "office_chair",
    fg_ctx: cairo.Context | None = None,
    **_,
) -> PropDrawResult:
    fabric = palette["fabric_primary"]
    metal = palette["metal"]
    seat_y = y + h * 0.56
    seat_h = h * 0.12

    # Trục & chân bánh xe
    cx = x + w * 0.5
    draw_filled_outlined_rect(ctx, cx - w * 0.05, seat_y + seat_h * 0.7, w * 0.10, h * 0.24, metal, style, radius=3.0, detail=True, shadow_strip=None)
    draw_line(ctx, x + w * 0.18, y + h - 8, x + w * 0.82, y + h - 8, style, detail=False)
    for wx in (x + w * 0.20, x + w * 0.50, x + w * 0.80):
        set_source_rgb(ctx, metal)
        ctx.arc(wx, y + h - 6, 7.0, 0, 6.283)
        ctx.fill_preserve()
        set_outline_source(ctx, style)
        ctx.set_line_width(style.outline_detail)
        ctx.stroke()

    # Tựa lưng (nằm lệch về phía sau theo hướng nhìn)
    back_w = w * 0.22
    back_x = x + w * 0.12 if facing == "right" else x + w * 0.66
    draw_filled_outlined_rect(ctx, back_x, y + h * 0.05, back_w, h * 0.55, fabric, style, radius=10.0, shadow_strip="right")

    # Đệm ngồi
    draw_filled_outlined_rect(ctx, x + w * 0.14, seat_y, w * 0.72, seat_h, fabric, style, radius=8.0, shadow_strip="bottom")

    # Tay vịn vẽ đè foreground nhẹ
    arm_ctx = fg_ctx if fg_ctx is not None else ctx
    arm_x = x + w * 0.26 if facing == "right" else x + w * 0.52
    draw_filled_outlined_rect(arm_ctx, arm_x, seat_y - h * 0.14, w * 0.22, h * 0.06, shade_color(fabric, -0.15), style, radius=4.0, detail=True, shadow_strip=None)

    return PropDrawResult(
        ground_y=y + h,
        seat_anchors=[SeatAnchor(id=anchor_id, x=cx, y=seat_y, facing=facing)],
        occluders=[OccluderBox(id=f"{anchor_id}_arm", x=arm_x, y=seat_y - h * 0.14, w=w * 0.22, h=h * 0.06)],
    )


@register_prop("sofa", layer="mid", description="Ghế sofa 2 chỗ ngồi có 2 seat_anchor")
def draw_sofa(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "sofa",
    fg_ctx: cairo.Context | None = None,
    **_,
) -> PropDrawResult:
    fabric = palette["fabric_secondary"]
    wood = palette["wood_dark"]
    arm_w = w * 0.11
    seat_y = y + h * 0.52
    leg_h = h * 0.12

    # Chân gỗ
    draw_filled_outlined_rect(ctx, x + w * 0.08, y + h - leg_h, 14, leg_h, wood, style, radius=3.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.88, y + h - leg_h, 14, leg_h, wood, style, radius=3.0, detail=True, shadow_strip=None)

    # Tựa lưng sofa
    draw_filled_outlined_rect(ctx, x + arm_w * 0.5, y, w - arm_w, h * 0.60, fabric, style, radius=14.0, shadow_strip="bottom")

    # Đệm ngồi
    draw_filled_outlined_rect(ctx, x + arm_w * 0.6, seat_y, w - arm_w * 1.2, h * 0.24, shade_color(fabric, 0.08), style, radius=10.0, shadow_strip="bottom")
    draw_line(ctx, x + w * 0.5, seat_y + 4, x + w * 0.5, seat_y + h * 0.22, style, detail=True)

    # Thân dưới
    draw_filled_outlined_rect(ctx, x + arm_w * 0.5, seat_y + h * 0.18, w - arm_w, h * 0.20, shade_color(fabric, -0.10), style, radius=8.0)

    # Hai tay vịn vẽ lên fg_ctx để che hông/đùi nhân vật khi ngồi
    arm_ctx = fg_ctx if fg_ctx is not None else ctx
    arm_y = y + h * 0.34
    arm_h = h * 0.54
    draw_filled_outlined_rect(arm_ctx, x, arm_y, arm_w, arm_h, fabric, style, radius=10.0, shadow_strip="right")
    draw_filled_outlined_rect(arm_ctx, x + w - arm_w, arm_y, arm_w, arm_h, fabric, style, radius=10.0, shadow_strip="right")

    return PropDrawResult(
        ground_y=y + h,
        seat_anchors=[
            SeatAnchor(id=f"{anchor_id}_1", x=x + w * 0.32, y=seat_y, facing="right"),
            SeatAnchor(id=f"{anchor_id}_2", x=x + w * 0.68, y=seat_y, facing="left"),
        ],
        occluders=[
            OccluderBox(id=f"{anchor_id}_arm_l", x=x, y=arm_y, w=arm_w, h=arm_h),
            OccluderBox(id=f"{anchor_id}_arm_r", x=x + w - arm_w, y=arm_y, w=arm_w, h=arm_h),
        ],
    )


@register_prop("coffee_table", layer="mid", description="Bàn cà phê thấp phòng khách")
def draw_coffee_table(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    anchor_id: str = "coffee_table",
    fg_ctx: cairo.Context | None = None,
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    wood_dark = palette["wood_dark"]
    top_h = max(14.0, h * 0.24)
    target_ctx = fg_ctx if fg_ctx is not None else ctx

    draw_filled_outlined_rect(target_ctx, x + w * 0.10, y + top_h * 0.7, 12, h - top_h * 0.7, wood_dark, style, radius=3.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(target_ctx, x + w * 0.84, y + top_h * 0.7, 12, h - top_h * 0.7, wood_dark, style, radius=3.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(target_ctx, x, y, w, top_h, wood, style, radius=6.0, shadow_strip="bottom")

    return PropDrawResult(
        ground_y=y + h,
        hand_anchors=[
            HandAnchor(id=f"{anchor_id}_top", x=x + w * 0.5, y=y),
        ],
        occluders=[OccluderBox(id=anchor_id, x=x, y=y, w=w, h=h)],
    )


@register_prop("bookshelf", layer="mid", description="Tủ sách nhiều tầng")
def draw_bookshelf(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    wood_dark = palette["wood_dark"]
    draw_filled_outlined_rect(ctx, x, y, w, h, wood_dark, style, radius=8.0, shadow_strip=None)
    inner_x = x + w * 0.08
    inner_w = w * 0.84
    shelves = 3
    shelf_h = (h - 24) / shelves
    book_colors = [palette["accent_warm"], palette["accent_cool"], palette["fabric_secondary"], palette["plant_leaf"]]

    for i in range(shelves):
        sy = y + 12 + i * shelf_h
        draw_filled_outlined_rect(ctx, inner_x, sy, inner_w, shelf_h - 10, shade_color(wood, -0.25), style, radius=4.0, detail=True, shadow_strip=None)
        # Vẽ vài cuốn sách
        bx = inner_x + 8
        for b_idx in range(4):
            bw = max(12.0, inner_w * 0.14)
            bh = (shelf_h - 18) * (0.72 + 0.06 * ((i + b_idx) % 3))
            if bx + bw < inner_x + inner_w - 6:
                draw_filled_outlined_rect(
                    ctx,
                    bx,
                    sy + (shelf_h - 10) - bh,
                    bw,
                    bh,
                    book_colors[(i + b_idx) % len(book_colors)],
                    style,
                    radius=3.0,
                    detail=True,
                    shadow_strip=None,
                )
            bx += bw + 4

    return PropDrawResult(ground_y=y + h)


@register_prop("tv_stand", layer="mid", description="Kệ TV kèm màn hình TV")
def draw_tv_stand(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    wood = palette["wood_primary"]
    metal = palette["metal"]
    cabinet_h = h * 0.34
    cabinet_y = y + h - cabinet_h
    draw_filled_outlined_rect(ctx, x, cabinet_y, w, cabinet_h, wood, style, radius=8.0, shadow_strip="bottom")
    draw_line(ctx, x + w * 0.5, cabinet_y + 6, x + w * 0.5, cabinet_y + cabinet_h - 6, style, detail=True)

    # Màn hình TV phía trên kệ
    tv_w = w * 0.84
    tv_h = h * 0.54
    tv_x = x + (w - tv_w) * 0.5
    tv_y = y
    draw_filled_outlined_rect(ctx, x + w * 0.45, tv_y + tv_h, w * 0.10, cabinet_y - (tv_y + tv_h), metal, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, tv_x, tv_y, tv_w, tv_h, (34, 38, 48), style, radius=8.0, shadow_strip=None)
    rounded_rect_path(ctx, tv_x + 8, tv_y + 8, tv_w - 16, tv_h - 16, 4.0)
    set_source_rgb(ctx, (58, 74, 102))
    ctx.fill()

    return PropDrawResult(ground_y=y + h)

