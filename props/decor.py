"""Các prop trang trí & đồ vật nhỏ (laptop, màn hình, cửa sổ, tranh, cây, đèn, thảm, cốc, pizza)."""

from __future__ import annotations

import cairo

from props import LightSource, PropDrawResult, register_prop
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


@register_prop("laptop", layer="mid", description="Laptop mở đặt trên bàn")
def draw_laptop(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    facing: str = "right",
    **_,
) -> PropDrawResult:
    metal = palette["metal"]
    screen_w = w * 0.78
    screen_h = h * 0.80
    sx = x + w * 0.16 if facing == "right" else x + w * 0.06
    draw_filled_outlined_rect(ctx, sx, y, screen_w, screen_h, metal, style, radius=5.0, detail=True, shadow_strip=None)
    # Đế bàn phím
    draw_filled_outlined_rect(ctx, x, y + screen_h - 4, w, h * 0.22, shade_color(metal, -0.15), style, radius=4.0, detail=True, shadow_strip=None)
    return PropDrawResult(
        light_sources=[LightSource(x=sx + screen_w * 0.5, y=y + screen_h * 0.5, radius=w * 1.4, color=(170, 210, 255), intensity=0.25)]
    )


@register_prop("monitor", layer="mid", description="Màn hình máy tính để bàn")
def draw_monitor(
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
    scr_h = h * 0.72
    draw_filled_outlined_rect(ctx, x + w * 0.44, y + scr_h, w * 0.12, h * 0.20, metal, style, radius=2.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.28, y + h - 8, w * 0.44, 8, shade_color(metal, -0.15), style, radius=3.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x, y, w, scr_h, (40, 44, 54), style, radius=6.0, detail=True, shadow_strip=None)
    rounded_rect_path(ctx, x + 6, y + 6, w - 12, scr_h - 12, 3.0)
    set_source_rgb(ctx, (108, 168, 224))
    ctx.fill()
    return PropDrawResult(
        light_sources=[LightSource(x=x + w * 0.5, y=y + scr_h * 0.5, radius=w * 1.5, color=(150, 205, 255), intensity=0.30)]
    )


@register_prop("window_city", layer="windows_decor", description="Cửa sổ nhìn ra cảnh thành phố theo giờ ngày/chiều/đêm")
def draw_window_city(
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
    tcfg = style.get_time_settings(time_name)
    sky_top = tuple(tcfg["sky_top"])
    sky_bot = tuple(tcfg["sky_bottom"])
    city_col = tuple(tcfg["city_silhouette"])

    # Khung cửa sổ
    draw_filled_outlined_rect(ctx, x, y, w, h, palette["wall_trim"], style, radius=10.0, shadow_strip=None)
    gx, gy, gw, gh = x + 12, y + 12, w - 24, h - 24

    ctx.save()
    rounded_rect_path(ctx, gx, gy, gw, gh, 6.0)
    ctx.clip()

    pat = cairo.LinearGradient(gx, gy, gx, gy + gh)
    pat.add_color_stop_rgb(0.0, sky_top[0] / 255.0, sky_top[1] / 255.0, sky_top[2] / 255.0)
    pat.add_color_stop_rgb(1.0, sky_bot[0] / 255.0, sky_bot[1] / 255.0, sky_bot[2] / 255.0)
    ctx.set_source(pat)
    ctx.rectangle(gx, gy, gw, gh)
    ctx.fill()

    # Tòa nhà silhouette đơn giản
    set_source_rgb(ctx, city_col)
    buildings = [(0.04, 0.45, 0.18), (0.24, 0.30, 0.16), (0.42, 0.50, 0.20), (0.64, 0.36, 0.16), (0.82, 0.44, 0.14)]
    for bx_r, bh_r, bw_r in buildings:
        bx = gx + gw * bx_r
        bw = gw * bw_r
        bh = gh * bh_r
        ctx.rectangle(bx, gy + gh - bh, bw, bh)
        ctx.fill()

    # Đèn cửa sổ tòa nhà vào buổi tối/đêm
    if time_name in ("evening", "night"):
        set_source_rgb(ctx, (252, 224, 128))
        for bx_r, bh_r, bw_r in buildings:
            bx = gx + gw * bx_r + 6
            by = gy + gh - gh * bh_r + 10
            for row in range(3):
                for col in range(2):
                    if (row + col) % 2 == 0:
                        ctx.rectangle(bx + col * 12, by + row * 16, 6, 8)
                        ctx.fill()
    ctx.restore()

    # Viền kính và thanh chia ô
    rounded_rect_path(ctx, gx, gy, gw, gh, 6.0)
    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_detail)
    ctx.stroke()
    draw_line(ctx, gx + gw * 0.5, gy, gx + gw * 0.5, gy + gh, style, detail=True)
    draw_line(ctx, gx, gy + gh * 0.52, gx + gw, gy + gh * 0.52, style, detail=True)

    return PropDrawResult(
        light_sources=[LightSource(x=x + w * 0.5, y=y + h * 0.5, radius=max(w, h) * 1.4, color=sky_bot, intensity=0.55)]
    )


@register_prop("wall_chart", layer="windows_decor", description="Tranh/biểu đồ treo tường")
def draw_wall_chart(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x, y, w, h, palette["wood_primary"], style, radius=6.0, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + 10, y + 10, w - 20, h - 20, (248, 246, 240), style, radius=3.0, detail=True, shadow_strip=None)
    # Đường biểu đồ tăng trưởng
    set_source_rgb(ctx, palette["accent_cool"])
    pts = [(0.18, 0.72), (0.38, 0.58), (0.58, 0.62), (0.82, 0.28)]
    ctx.set_line_width(style.outline_detail + 1.0)
    ctx.move_to(x + w * pts[0][0], y + h * pts[0][1])
    for px, py in pts[1:]:
        ctx.line_to(x + w * px, y + h * py)
    ctx.stroke()
    return PropDrawResult()


@register_prop("potted_plant", layer="mid", description="Cây cảnh trong chậu")
def draw_potted_plant(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    leaf = palette["plant_leaf"]
    pot = palette["accent_warm"]
    pot_h = h * 0.34
    pot_w = w * 0.62
    pot_x = x + (w - pot_w) * 0.5
    pot_y = y + h - pot_h

    # Tán lá tròn cel-shading
    cx = x + w * 0.5
    for dx, dy, rx, ry in [(-0.18, -0.18, 0.28, 0.30), (0.18, -0.16, 0.28, 0.30), (0.0, -0.34, 0.32, 0.34)]:
        ctx.save()
        ctx.translate(cx + w * dx, pot_y + h * dy)
        ctx.scale(w * rx, h * ry)
        ctx.arc(0, 0, 1.0, 0, 6.283)
        ctx.restore()
        set_source_rgb(ctx, leaf)
        ctx.fill_preserve()
        set_outline_source(ctx, style)
        ctx.set_line_width(style.outline_main)
        ctx.stroke()

    # Chậu cây
    draw_filled_outlined_rect(ctx, pot_x, pot_y, pot_w, pot_h, pot, style, radius=8.0, shadow_strip="bottom")
    draw_filled_outlined_rect(ctx, pot_x - 6, pot_y - 4, pot_w + 12, pot_h * 0.28, shade_color(pot, 0.1), style, radius=5.0, detail=True, shadow_strip=None)
    return PropDrawResult(ground_y=y + h)


@register_prop("floor_lamp", layer="mid", description="Đèn sàn đứng phát sáng ấm")
def draw_floor_lamp(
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
    shade_col = palette["accent_warm"]
    cx = x + w * 0.5
    draw_filled_outlined_rect(ctx, cx - 4, y + h * 0.22, 8, h * 0.74, metal, style, radius=3.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + w * 0.20, y + h - 14, w * 0.60, 14, shade_color(metal, -0.15), style, radius=6.0, detail=True, shadow_strip=None)

    # Chụp đèn hình thang
    ctx.move_to(x + w * 0.22, y)
    ctx.line_to(x + w * 0.78, y)
    ctx.line_to(x + w * 0.94, y + h * 0.24)
    ctx.line_to(x + w * 0.06, y + h * 0.24)
    ctx.close_path()
    set_source_rgb(ctx, shade_col)
    ctx.fill_preserve()
    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_main)
    ctx.stroke()

    return PropDrawResult(
        ground_y=y + h,
        light_sources=[LightSource(x=cx, y=y + h * 0.16, radius=h * 1.1, color=(255, 214, 130), intensity=0.85)],
    )


@register_prop("rug", layer="floor", description="Thảm trải sàn bo góc")
def draw_rug(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x, y, w, h, palette["accent_cool"], style, radius=16.0, detail=True, shadow_strip=None)
    draw_filled_outlined_rect(ctx, x + 16, y + 10, w - 32, h - 20, shade_color(palette["accent_cool"], 0.15), style, radius=10.0, detail=True, shadow_strip=None)
    return PropDrawResult()


@register_prop("coffee_mug", layer="mid", description="Cốc cà phê nhỏ đặt trên bàn")
def draw_coffee_mug(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x + w * 0.15, y, w * 0.65, h, (245, 240, 232), style, radius=4.0, detail=True, shadow_strip="right")
    ctx.arc(x + w * 0.80, y + h * 0.50, h * 0.24, -1.57, 1.57)
    set_outline_source(ctx, style)
    ctx.set_line_width(style.outline_detail)
    ctx.stroke()
    return PropDrawResult()


@register_prop("pizza_box", layer="mid", description="Hộp pizza trên bàn phòng khách")
def draw_pizza_box(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    **_,
) -> PropDrawResult:
    draw_filled_outlined_rect(ctx, x, y + h * 0.35, w, h * 0.65, (238, 214, 174), style, radius=4.0, detail=True, shadow_strip="bottom")
    draw_filled_outlined_rect(ctx, x + 6, y, w - 12, h * 0.42, (248, 234, 206), style, radius=3.0, detail=True, shadow_strip=None)
    return PropDrawResult()

