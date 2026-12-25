"""Thư viện Body Base & Clothing Overlay cho nhân vật 2D (tách riêng hình khối thân và lớp trang phục).

Kiến trúc 2 lớp:
  A. Body Base: Hình khối thân thang bo tròn (trapezoid-like rounded torso), không dùng tay áo rig phức tạp.
  B. Clothing Overlay: Vẽ đè lên Body Base (cổ áo, V-neck, nẹp nút, ve áo vest/blazer, cà vạt, túi, thắt lưng, nếp vải, gấu áo).
"""
from __future__ import annotations

from dataclasses import dataclass

import cairo

Rgb01 = tuple[float, float, float]


@dataclass(frozen=True)
class BodyShapeSpec:
    sh_top_x: float
    sh_side_x: float
    hem_x: float
    shoulder_dx: float
    hip_dx: float


BODY_SHAPES: dict[str, BodyShapeSpec] = {
    "standard": BodyShapeSpec(sh_top_x=23.0, sh_side_x=35.0, hem_x=40.0, shoulder_dx=34.0, hip_dx=18.0),
    "slim": BodyShapeSpec(sh_top_x=20.0, sh_side_x=30.0, hem_x=34.0, shoulder_dx=29.0, hip_dx=16.0),
    "athletic": BodyShapeSpec(sh_top_x=27.0, sh_side_x=40.0, hem_x=37.0, shoulder_dx=38.0, hip_dx=18.0),
    "relaxed": BodyShapeSpec(sh_top_x=24.0, sh_side_x=37.0, hem_x=45.0, shoulder_dx=36.0, hip_dx=20.0),
    "child": BodyShapeSpec(sh_top_x=21.0, sh_side_x=32.0, hem_x=36.0, shoulder_dx=31.0, hip_dx=16.0),
    "dress_a_line": BodyShapeSpec(sh_top_x=20.0, sh_side_x=30.0, hem_x=48.0, shoulder_dx=29.0, hip_dx=18.0),
}

_STYLE_ALIASES: dict[str, str] = {
    "tshirt": "tshirt",
    "t_shirt": "tshirt",
    "tshirt_jeans": "tshirt",
    "polo": "polo",
    "polo_chinos": "polo",
    "shirt_collar": "shirt_collar",
    "shirt": "shirt_collar",
    "overshirt": "shirt_collar",
    "vest": "vest",
    "blazer": "blazer",
    "suit": "blazer",
    "hoodie": "hoodie",
    "school_uniform": "school_uniform",
    "uniform": "school_uniform",
    "historical_robe": "historical_robe",
    "robe": "historical_robe",
    "dress": "dress",
    "jacket": "jacket",
    "cardigan": "jacket",
}

CLOTHING_STYLES: tuple[str, ...] = (
    "tshirt",
    "polo",
    "shirt_collar",
    "vest",
    "blazer",
    "hoodie",
    "school_uniform",
    "historical_robe",
    "dress",
    "jacket",
)


def normalize_clothing_style(style_name: str | None) -> str:
    if not style_name:
        return "tshirt"
    return _STYLE_ALIASES.get(str(style_name).strip().lower(), "tshirt")


def get_body_shape(name: str | None, clothing_style: str = "tshirt") -> BodyShapeSpec:
    if clothing_style == "dress" and (not name or name == "standard"):
        return BODY_SHAPES["dress_a_line"]
    return BODY_SHAPES.get(str(name or "standard"), BODY_SHAPES["standard"])


def _shade(rgb: Rgb01, factor: float = 0.80) -> Rgb01:
    return (max(0.0, min(1.0, rgb[0] * factor)), max(0.0, min(1.0, rgb[1] * factor)), max(0.0, min(1.0, rgb[2] * factor)))


def _tint(rgb: Rgb01, amount: float = 0.25) -> Rgb01:
    return (rgb[0] + (1.0 - rgb[0]) * amount, rgb[1] + (1.0 - rgb[1]) * amount, rgb[2] + (1.0 - rgb[2]) * amount)


def _trace_body_base(ctx: cairo.Context, spec: BodyShapeSpec, torso_h: float) -> None:
    """Vẽ path Body Base dạng hình thang bo tròn nhẹ (trapezoid-like rounded torso)."""
    ctx.move_to(-spec.sh_top_x, 0.0)
    ctx.curve_to(-spec.sh_side_x, 4.0, -spec.sh_side_x - 2.0, torso_h * 0.20, -spec.sh_side_x, torso_h * 0.40)
    ctx.line_to(-spec.hem_x, torso_h * 0.94)
    ctx.curve_to(0.0, torso_h * 1.03, spec.hem_x, torso_h * 0.94, spec.hem_x, torso_h * 0.94)
    ctx.line_to(spec.sh_side_x, torso_h * 0.40)
    ctx.curve_to(spec.sh_side_x + 2.0, torso_h * 0.20, spec.sh_side_x, 4.0, spec.sh_top_x, 0.0)
    ctx.close_path()


def draw_torso_with_clothing(
    ctx: cairo.Context,
    *,
    neck_xy: tuple[float, float],
    torso_rad: float,
    s: float,
    torso_len_units: float,
    body_shape: str | None,
    clothing_style: str | None,
    primary_rgb: Rgb01,
    outline_rgb: Rgb01,
    outline_w: float = 4.2,
    tie_rgb: Rgb01 = (0.78, 0.18, 0.20),
    inner_rgb: Rgb01 = (0.96, 0.97, 0.99),
    is_back: bool = False,
) -> None:
    """Vẽ lớp Body Base + Clothing Overlay theo đúng torso transform."""
    style = normalize_clothing_style(clothing_style)
    spec = get_body_shape(body_shape, style)
    th = torso_len_units
    shade_rgb = _shade(primary_rgb, 0.80)
    light_rgb = _tint(primary_rgb, 0.18)

    ctx.save()
    ctx.translate(neck_xy[0], neck_xy[1])
    ctx.rotate(torso_rad)
    ctx.scale(s, s)

    # A. Body Base fill
    _trace_body_base(ctx, spec, th)
    ctx.set_source_rgb(*primary_rgb)
    ctx.fill()

    # Clip tất cả cel shading & chi tiết trang phục bên trong Body Base
    ctx.save()
    _trace_body_base(ctx, spec, th)
    ctx.clip()

    # Semi-flat editorial shading: highlight nhẹ cạnh trái + bóng khối cạnh phải + gấu áo tinh tế
    ctx.rectangle(-spec.hem_x * 0.95, -4.0, spec.hem_x * 0.42, th * 1.15)
    ctx.set_source_rgb(*light_rgb)
    ctx.fill()

    ctx.rectangle(spec.hem_x * 0.36, -4.0, spec.hem_x * 0.9, th * 1.15)
    ctx.set_source_rgb(*shade_rgb)
    ctx.fill()

    ctx.set_source_rgba(outline_rgb[0], outline_rgb[1], outline_rgb[2], 0.28)
    ctx.set_line_width(1.8)
    ctx.move_to(-spec.hem_x, th * 0.89)
    ctx.line_to(spec.hem_x, th * 0.89)
    ctx.stroke()

    # B. Clothing Overlay
    if is_back:
        # Góc nhìn sau lưng: cổ áo gáy cao gọn, không vẽ túi ngực/khuy/cà vạt mặt trước
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.8)
        ctx.move_to(-15.0, 2.0)
        ctx.curve_to(0.0, 9.0, 15.0, 2.0, 15.0, 2.0)
        ctx.stroke()
        if style == "hoodie":
            # Mũ hoodie gập sau gáy
            ctx.move_to(-22.0, 3.0)
            ctx.curve_to(-20.0, 28.0, 20.0, 28.0, 22.0, 3.0)
            ctx.close_path()
            ctx.set_source_rgb(*_shade(primary_rgb, 0.90))
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(2.4)
            ctx.stroke()
        elif style in ("polo", "shirt_collar", "school_uniform", "blazer"):
            # Viền cổ bẻ phía sau gáy
            col_c = inner_rgb if style == "school_uniform" else _tint(primary_rgb, 0.15)
            ctx.move_to(-18.0, 1.5)
            ctx.curve_to(0.0, 11.0, 18.0, 1.5, 18.0, 1.5)
            ctx.line_to(16.0, 9.0)
            ctx.curve_to(0.0, 16.0, -16.0, 9.0, -16.0, 9.0)
            ctx.close_path()
            ctx.set_source_rgb(*col_c)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(2.0)
            ctx.stroke()
        # Đường may vai sau nhẹ tạo khối lưng
        ctx.set_source_rgba(outline_rgb[0], outline_rgb[1], outline_rgb[2], 0.18)
        ctx.set_line_width(1.6)
        ctx.move_to(-spec.sh_side_x * 0.78, th * 0.22)
        ctx.curve_to(0.0, th * 0.27, spec.sh_side_x * 0.78, th * 0.22, spec.sh_side_x * 0.78, th * 0.22)
        ctx.stroke()
    elif style == "tshirt":
        # Cổ tròn 2 lớp + túi ngực nhỏ + đường gấu áo
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(3.2)
        ctx.move_to(-16.0, 2.0)
        ctx.curve_to(0.0, 24.0, 16.0, 2.0, 16.0, 2.0)
        ctx.stroke()
        ctx.set_line_width(1.8)
        ctx.move_to(-14.0, 6.0)
        ctx.curve_to(0.0, 19.0, 14.0, 6.0, 14.0, 6.0)
        ctx.stroke()
        # Túi ngực
        ctx.move_to(10.0, th * 0.34)
        ctx.line_to(24.0, th * 0.34)
        ctx.line_to(24.0, th * 0.49)
        ctx.curve_to(17.0, th * 0.54, 10.0, th * 0.49, 10.0, th * 0.49)
        ctx.close_path()
        ctx.stroke()

    elif style == "polo":
        # Cổ bẻ polo trắng/nhạt + nẹp 2 nút + túi ngực
        ctx.move_to(-17.0, 2.0)
        ctx.line_to(-7.0, 18.0)
        ctx.line_to(0.0, 11.0)
        ctx.line_to(7.0, 18.0)
        ctx.line_to(17.0, 2.0)
        ctx.close_path()
        ctx.set_source_rgb(*light_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.4)
        ctx.stroke()
        # Nẹp áo + 2 nút
        ctx.move_to(-4.0, 12.0)
        ctx.line_to(-4.0, th * 0.38)
        ctx.line_to(4.0, th * 0.38)
        ctx.line_to(4.0, 12.0)
        ctx.stroke()
        for by in (19.0, 28.0):
            ctx.arc(0.0, by, 1.8, 0.0, 6.2832)
            ctx.fill()

    elif style == "shirt_collar":
        # Áo sơ mi: cổ bẻ nhọn + nẹp khuy dọc thân + túi ngực
        ctx.move_to(-18.0, 2.0)
        ctx.line_to(-8.0, 20.0)
        ctx.line_to(0.0, 11.0)
        ctx.line_to(8.0, 20.0)
        ctx.line_to(18.0, 2.0)
        ctx.close_path()
        ctx.set_source_rgb(*light_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.4)
        ctx.stroke()
        # Nẹp giữa & nút áo
        ctx.set_line_width(2.0)
        ctx.move_to(0.0, 11.0)
        ctx.line_to(0.0, th * 0.98)
        ctx.stroke()
        for k in (0.24, 0.42, 0.60, 0.78):
            ctx.arc(0.0, th * k, 1.8, 0.0, 6.2832)
            ctx.fill()
        # Túi ngực
        ctx.move_to(10.0, th * 0.34)
        ctx.line_to(24.0, th * 0.34)
        ctx.line_to(24.0, th * 0.49)
        ctx.curve_to(17.0, th * 0.53, 10.0, th * 0.49, 10.0, th * 0.49)
        ctx.close_path()
        ctx.stroke()

    elif style == "vest":
        # Áo sơ mi trắng bên trong chữ V + cà vạt + áo gile/vest có nút & túi
        ctx.move_to(-16.0, 0.0)
        ctx.line_to(0.0, th * 0.44)
        ctx.line_to(16.0, 0.0)
        ctx.close_path()
        ctx.set_source_rgb(*inner_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.4)
        ctx.stroke()
        # Cà vạt
        ctx.move_to(-3.5, 6.0)
        ctx.line_to(3.5, 6.0)
        ctx.line_to(5.0, th * 0.33)
        ctx.line_to(0.0, th * 0.41)
        ctx.line_to(-5.0, th * 0.33)
        ctx.close_path()
        ctx.set_source_rgb(*tie_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # Đường xẻ gấu & nút vest
        ctx.set_line_width(2.2)
        ctx.move_to(0.0, th * 0.44)
        ctx.line_to(0.0, th * 0.88)
        ctx.line_to(-8.0, th * 0.98)
        ctx.move_to(0.0, th * 0.88)
        ctx.line_to(8.0, th * 0.98)
        ctx.stroke()
        for k in (0.54, 0.70, 0.84):
            ctx.arc(-4.5, th * k, 1.9, 0.0, 6.2832)
            ctx.fill()
        # 2 túi viền vest
        for sx in (-1.0, 1.0):
            ctx.move_to(sx * 11.0, th * 0.70)
            ctx.line_to(sx * 24.0, th * 0.70)
            ctx.stroke()

    elif style == "blazer":
        # Áo sơ mi chữ V + cà vạt + ve áo blazer + túi ngực + 2 túi nắp
        ctx.move_to(-14.0, 0.0)
        ctx.line_to(0.0, th * 0.46)
        ctx.line_to(14.0, 0.0)
        ctx.close_path()
        ctx.set_source_rgb(*inner_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.2)
        ctx.stroke()
        # Cà vạt
        ctx.move_to(-3.2, 6.0)
        ctx.line_to(3.2, 6.0)
        ctx.line_to(4.6, th * 0.35)
        ctx.line_to(0.0, th * 0.43)
        ctx.line_to(-4.6, th * 0.35)
        ctx.close_path()
        ctx.set_source_rgb(*tie_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # Ve áo blazer 2 bên
        for sx in (-1.0, 1.0):
            ctx.move_to(sx * 14.0, 2.0)
            ctx.line_to(sx * 22.0, th * 0.16)
            ctx.line_to(sx * 16.0, th * 0.22)
            ctx.line_to(sx * 18.0, th * 0.28)
            ctx.line_to(0.0, th * 0.46)
            ctx.close_path()
            ctx.set_source_rgb(*light_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(2.0)
            ctx.stroke()
        # Đường cài nút & 2 nút
        ctx.move_to(0.0, th * 0.46)
        ctx.line_to(0.0, th * 0.98)
        ctx.stroke()
        for k in (0.56, 0.74):
            ctx.arc(0.0, th * k, 2.1, 0.0, 6.2832)
            ctx.fill()
        # Túi ngực + 2 túi nắp
        ctx.move_to(11.0, th * 0.36)
        ctx.line_to(24.0, th * 0.36)
        ctx.stroke()
        for sx in (-1.0, 1.0):
            x0, x1 = sorted((sx * 11.0, sx * 26.0))
            ctx.rectangle(x0, th * 0.68, x1 - x0, th * 0.14)
            ctx.stroke()

    elif style == "hoodie":
        # Viền mũ hoodie quanh cổ + dây rút + túi bụng kangaroo + bo gấu
        ctx.set_source_rgb(*light_rgb)
        ctx.move_to(-22.0, 0.0)
        ctx.curve_to(-12.0, 26.0, 12.0, 26.0, 22.0, 0.0)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.8)
        ctx.stroke()
        # Dây rút
        ctx.set_line_width(2.2)
        ctx.move_to(-7.0, 17.0)
        ctx.line_to(-7.0, th * 0.40)
        ctx.move_to(7.0, 17.0)
        ctx.line_to(7.0, th * 0.40)
        ctx.stroke()
        # Túi kangaroo
        ctx.move_to(-19.0, th * 0.60)
        ctx.line_to(19.0, th * 0.60)
        ctx.line_to(25.0, th * 0.84)
        ctx.line_to(-25.0, th * 0.84)
        ctx.close_path()
        ctx.stroke()
        # Bo gấu áo
        ctx.move_to(-spec.hem_x, th * 0.88)
        ctx.line_to(spec.hem_x, th * 0.88)
        ctx.stroke()

    elif style == "school_uniform":
        # Cổ thủy thủ / đồng phục trắng + nơ/cà vạt + đai eo + huy hiệu
        ctx.move_to(-24.0, 0.0)
        ctx.line_to(-22.0, th * 0.24)
        ctx.line_to(0.0, th * 0.36)
        ctx.line_to(22.0, th * 0.24)
        ctx.line_to(24.0, 0.0)
        ctx.close_path()
        ctx.set_source_rgb(*inner_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.4)
        ctx.stroke()
        # Nơ cổ
        ctx.move_to(-10.0, th * 0.26)
        ctx.line_to(0.0, th * 0.32)
        ctx.line_to(10.0, th * 0.26)
        ctx.line_to(7.0, th * 0.40)
        ctx.line_to(0.0, th * 0.34)
        ctx.line_to(-7.0, th * 0.40)
        ctx.close_path()
        ctx.set_source_rgb(*tie_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # Thắt lưng/đai eo + nếp ly
        ctx.set_line_width(2.2)
        ctx.move_to(-spec.hem_x, th * 0.72)
        ctx.line_to(spec.hem_x, th * 0.72)
        ctx.stroke()
        for px in (-16.0, 0.0, 16.0):
            ctx.move_to(px, th * 0.72)
            ctx.line_to(px * 1.15, th * 0.98)
            ctx.stroke()

    elif style == "historical_robe":
        # Áo choàng cổ chéo chữ Y + đai lưng bản rộng
        ctx.set_source_rgb(*light_rgb)
        ctx.move_to(-16.0, 0.0)
        ctx.line_to(12.0, th * 0.48)
        ctx.line_to(20.0, th * 0.42)
        ctx.line_to(-8.0, 0.0)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.2)
        ctx.stroke()
        ctx.move_to(16.0, 0.0)
        ctx.line_to(-4.0, th * 0.34)
        ctx.stroke()
        # Đai lưng bản rộng
        ctx.rectangle(-spec.hem_x, th * 0.56, spec.hem_x * 2.0, th * 0.14)
        ctx.set_source_rgb(*tie_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.stroke()

    elif style == "dress":
        # Váy liền chữ A: cổ tròn Peter Pan + thắt lưng + nếp váy nhẹ
        ctx.move_to(-16.0, 2.0)
        ctx.curve_to(-10.0, 18.0, 0.0, 12.0, 0.0, 10.0)
        ctx.curve_to(0.0, 12.0, 10.0, 18.0, 16.0, 2.0)
        ctx.close_path()
        ctx.set_source_rgb(*inner_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.2)
        ctx.stroke()
        # Đai thắt eo
        ctx.rectangle(-spec.hem_x, th * 0.52, spec.hem_x * 2.0, th * 0.09)
        ctx.set_source_rgb(*tie_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.stroke()
        # Nếp xòe váy
        ctx.set_line_width(1.8)
        for px in (-16.0, 0.0, 16.0):
            ctx.move_to(px, th * 0.66)
            ctx.line_to(px * 1.35, th * 0.94)
            ctx.stroke()

    elif style == "jacket":
        # Áo khoác đơn giản mở giữa lộ áo trong + cổ đứng + 2 túi hông + bo gấu
        ctx.move_to(-11.0, 0.0)
        ctx.line_to(-9.0, th * 0.98)
        ctx.line_to(9.0, th * 0.98)
        ctx.line_to(11.0, 0.0)
        ctx.close_path()
        ctx.set_source_rgb(*inner_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(2.2)
        ctx.stroke()
        # Cổ áo khoác 2 bên
        ctx.set_line_width(2.4)
        for sx in (-1.0, 1.0):
            ctx.move_to(sx * 11.0, 2.0)
            ctx.line_to(sx * 18.0, 14.0)
            ctx.line_to(sx * 11.0, 18.0)
            ctx.stroke()
            x0, x1 = sorted((sx * 14.0, sx * 28.0))
            ctx.rectangle(x0, th * 0.62, x1 - x0, th * 0.18)
            ctx.stroke()

    # Nếp vải nhẹ gần gấu áo (cho tất cả các kiểu)
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(1.6)
    ctx.move_to(-spec.hem_x * 0.55, th * 0.85)
    ctx.curve_to(-spec.hem_x * 0.30, th * 0.88, -spec.hem_x * 0.15, th * 0.86, -4.0, th * 0.83)
    ctx.move_to(spec.hem_x * 0.25, th * 0.88)
    ctx.curve_to(spec.hem_x * 0.45, th * 0.86, spec.hem_x * 0.60, th * 0.83, spec.hem_x * 0.70, th * 0.80)
    ctx.stroke()

    ctx.restore()  # kết thúc clip Body Base

    # Viền ngoài sắc nét của Body Base
    _trace_body_base(ctx, spec, th)
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(outline_w)
    ctx.stroke()
    ctx.restore()

