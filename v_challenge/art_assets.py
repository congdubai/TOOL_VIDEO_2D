"""Professional 2D Cartoon Vector Asset Library (Bézier paths, multi-tone cel-shading, multiple variants)."""

from __future__ import annotations

import math

import cairo

_INK = (0.10, 0.11, 0.15)


def _shade(rgb: tuple[float, float, float], f: float) -> tuple[float, float, float]:
    return (max(0.0, min(1.0, rgb[0] * f)), max(0.0, min(1.0, rgb[1] * f)), max(0.0, min(1.0, rgb[2] * f)))


def draw_pro_palm_tree(
    ctx: cairo.Context,
    base_x: float,
    base_y: float,
    scale: float = 1.0,
    variant: int = 0,
    t: float = 0.0,
    wind: float = 1.0,
    silhouette_tint: tuple[float, float, float, float] | None = None,
) -> None:
    """High-detail Bézier palm tree (3 variants) with curved segmented bark, feathered fronds & midribs."""
    ctx.save()
    ctx.translate(base_x, base_y)
    ctx.scale(scale, scale)

    lean = (-95.0, 105.0, -45.0)[variant % 3] + (wind - 1.0) * 58.0
    h = (360.0, 320.0, 260.0)[variant % 3]
    sway = math.sin(t * (1.8 * wind) + variant * 1.7 + base_x * 0.01) * (10.0 * wind)
    tx, ty = lean + sway, -h

    # Soft ground contact shadow
    if silhouette_tint is None:
        ctx.save()
        ctx.translate(lean * 0.18, 4.0)
        ctx.scale(48.0, 10.0)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0.06, 0.08, 0.12, 0.22)
        ctx.fill()

    # Smooth tapering S-curved trunk built from 9 overlapping scalloped bark segments
    segs = 9
    trunk_light = (0.64, 0.44, 0.26)
    trunk_dark = (0.48, 0.31, 0.17)
    if silhouette_tint is not None:
        trunk_light = silhouette_tint[:3]
        trunk_dark = _shade(silhouette_tint[:3], 0.85)

    def _pt(u: float) -> tuple[float, float]:
        # Quadratic Bézier spine
        cpx, cpy = lean * 0.22, -h * 0.52
        x = 2 * (1 - u) * u * cpx + (u * u) * tx
        y = 2 * (1 - u) * u * cpy + (u * u) * ty
        return (x, y)

    for i in range(segs):
        u0, u1 = i / segs, (i + 1) / segs
        x0, y0 = _pt(u0)
        x1, y1 = _pt(u1)
        w0 = 18.0 * (1.0 - 0.56 * u0)
        w1 = 18.0 * (1.0 - 0.56 * u1)
        # Base segment body
        ctx.new_path()
        ctx.move_to(x0 - w0, y0)
        ctx.line_to(x0 + w0, y0)
        ctx.line_to(x1 + w1, y1)
        ctx.curve_to(x1 + w1 * 0.3, y1 + 4.0, x1 - w1 * 0.3, y1 + 4.0, x1 - w1, y1)
        ctx.close_path()
        col = trunk_light if i % 2 == 0 else _shade(trunk_light, 0.92)
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        # Shadow half on right side
        if silhouette_tint is None:
            ctx.save()
            ctx.clip()
            ctx.rectangle(min(x0, x1) + 2.0, min(y0, y1) - 4.0, 40.0, abs(y1 - y0) + 12.0)
            ctx.set_source_rgba(trunk_dark[0], trunk_dark[1], trunk_dark[2], 0.55)
            ctx.fill()
            ctx.restore()
            ctx.new_path()
            ctx.move_to(x0 - w0, y0)
            ctx.line_to(x0 + w0, y0)
            ctx.line_to(x1 + w1, y1)
            ctx.line_to(x1 - w1, y1)
            ctx.close_path()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.4)
            ctx.stroke()

    # Clustered shaded coconuts under crown
    if silhouette_tint is None:
        for dx_c, dy_c in ((-12.0, 12.0), (11.0, 13.0), (0.0, 20.0)):
            ctx.arc(tx + dx_c, ty + dy_c, 10.5, 0, 2.0 * math.pi)
            ctx.set_source_rgb(0.45, 0.27, 0.14)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.2)
            ctx.stroke()
            ctx.arc(tx + dx_c - 3.0, ty + dy_c - 3.0, 3.0, 0, 2.0 * math.pi)
            ctx.set_source_rgba(0.70, 0.48, 0.28, 0.55)
            ctx.fill()

    # 8 sweeping multi-layered feathered palm fronds (back dark layer -> front bright sunlit layer)
    frond_specs = [
        (-2.85, 145.0, (0.16, 0.48, 0.20)),
        (-2.35, 165.0, (0.20, 0.56, 0.22)),
        (-0.55, 162.0, (0.18, 0.52, 0.21)),
        (0.15, 148.0, (0.15, 0.46, 0.19)),
        (-2.60, 175.0, (0.28, 0.70, 0.26)),
        (-1.85, 155.0, (0.34, 0.76, 0.29)),
        (-1.10, 158.0, (0.32, 0.74, 0.28)),
        (-0.25, 172.0, (0.28, 0.68, 0.25)),
    ]
    for idx_f, (ang_base, flen, fcol) in enumerate(frond_specs):
        if silhouette_tint is not None:
            fcol = silhouette_tint[:3]
        a = ang_base + math.sin(t * (2.2 * wind) + idx_f * 0.9) * (0.045 * wind) + (wind - 1.0) * 0.16
        dx, dy = math.cos(a), math.sin(a)
        # Drooping gravity curve
        mx, my = tx + dx * flen * 0.55, ty + dy * flen * 0.55 - 24.0
        ex, ey = tx + dx * flen, ty + dy * flen + 38.0
        nx, ny = -dy * 18.0, dx * 18.0
        if ny < 0:
            nx, ny = -nx, -ny

        # Feathered frond body with serrated leaflet notches on underside
        ctx.new_path()
        ctx.move_to(tx, ty)
        ctx.curve_to(mx - nx * 0.35, my - ny * 0.35 - 12.0, (mx + ex) * 0.5, (my + ey) * 0.5 - 14.0, ex, ey)
        # Serrated hanging leaflet notches returning to crown
        for k in (0.78, 0.56, 0.34):
            px_k = (1 - k) * (1 - k) * tx + 2 * (1 - k) * k * mx + k * k * ex
            py_k = (1 - k) * (1 - k) * ty + 2 * (1 - k) * k * my + k * k * ey
            drop = 26.0 * math.sin(k * math.pi)
            ctx.line_to(px_k + nx * 0.45, py_k + drop)
            ctx.line_to(px_k + nx * 0.10, py_k + drop * 0.35)
        ctx.line_to(tx, ty)
        ctx.close_path()
        ctx.set_source_rgb(*fcol)
        if silhouette_tint is None:
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.2)
            ctx.stroke()
            # Bright sunlit central midrib (gân lá)
            ctx.new_path()
            ctx.move_to(tx, ty)
            ctx.curve_to(mx, my - 4.0, (mx + ex) * 0.5, (my + ey) * 0.5 - 4.0, ex, ey)
            ctx.set_source_rgba(0.62, 0.88, 0.42, 0.72)
            ctx.set_line_width(2.0)
            ctx.stroke()
        else:
            ctx.fill()

    ctx.restore()


def draw_pro_bush(
    ctx: cairo.Context,
    x: float,
    y: float,
    scale: float = 1.0,
    variant: int = 0,
    tint_dark: float = 1.0,
) -> None:
    """Organic multi-layered tropical foliage (3 variants: fern_cluster, flowering_shrub, coastal_grass)."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    v = variant % 3

    # Ground shadow
    ctx.save()
    ctx.translate(4.0, 4.0)
    ctx.scale(56.0, 10.0)
    ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.05, 0.08, 0.10, 0.22)
    ctx.fill()

    if v == 0:
        # Variant 0: Sweeping tropical fern fan cluster (7 arched pointed fronds with midribs!)
        fronds = [
            (-2.65, 86.0, (0.14, 0.44, 0.20)),
            (-2.20, 96.0, (0.18, 0.54, 0.22)),
            (-1.80, 102.0, (0.24, 0.66, 0.26)),
            (-1.35, 98.0, (0.28, 0.72, 0.28)),
            (-0.92, 92.0, (0.20, 0.58, 0.23)),
            (-0.52, 82.0, (0.15, 0.48, 0.20)),
        ]
        for ang, flen, col in fronds:
            c = _shade(col, tint_dark)
            ex, ey = math.cos(ang) * flen, math.sin(ang) * flen
            cpx, cpy = math.cos(ang) * flen * 0.55, math.sin(ang) * flen * 0.55 - 16.0
            nx, ny = -math.sin(ang) * 14.0, math.cos(ang) * 14.0
            ctx.new_path()
            ctx.move_to(0.0, 0.0)
            ctx.curve_to(cpx - nx, cpy - ny, (cpx + ex) * 0.5 - nx * 0.5, (cpy + ey) * 0.5 - ny * 0.5, ex, ey)
            ctx.curve_to((cpx + ex) * 0.5 + nx * 0.5, (cpy + ey) * 0.5 + ny * 0.5, cpx + nx, cpy + ny, 0.0, 0.0)
            ctx.close_path()
            ctx.set_source_rgb(*c)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.2)
            ctx.stroke()
            ctx.new_path()
            ctx.move_to(0.0, 0.0)
            ctx.curve_to(cpx, cpy, (cpx + ex) * 0.5, (cpy + ey) * 0.5, ex, ey)
            ctx.set_source_rgba(0.58, 0.86, 0.42, 0.55)
            ctx.set_line_width(1.6)
            ctx.stroke()
    elif v == 1:
        # Variant 1: Layered scalloped flowering jungle shrub (3 shading tiers + hibiscus blossoms)
        def _shrub(ox: float, oy: float, w: float, h: float, col: tuple[float, float, float], outline: bool) -> None:
            ctx.new_path()
            ctx.move_to(ox - w, oy)
            ctx.curve_to(ox - w * 1.08, oy - h * 0.55, ox - w * 0.62, oy - h * 0.92, ox - w * 0.34, oy - h * 0.64)
            ctx.curve_to(ox - w * 0.24, oy - h * 1.15, ox + w * 0.26, oy - h * 1.15, ox + w * 0.36, oy - h * 0.62)
            ctx.curve_to(ox + w * 0.66, oy - h * 0.88, ox + w * 1.08, oy - h * 0.52, ox + w, oy)
            ctx.curve_to(ox + w * 0.60, oy + 10.0, ox - w * 0.60, oy + 10.0, ox - w, oy)
            ctx.close_path()
            ctx.set_source_rgb(*_shade(col, tint_dark))
            if outline:
                ctx.fill_preserve()
                ctx.set_source_rgb(*_INK)
                ctx.set_line_width(2.5)
                ctx.stroke()
            else:
                ctx.fill()

        _shrub(0.0, 0.0, 62.0, 62.0, (0.14, 0.44, 0.20), True)
        _shrub(-4.0, -5.0, 52.0, 50.0, (0.22, 0.62, 0.25), False)
        _shrub(-8.0, -14.0, 34.0, 34.0, (0.38, 0.78, 0.32), False)
        # Tropical hibiscus blossoms
        for bx, by in ((-24.0, -28.0), (18.0, -34.0), (6.0, -14.0)):
            for k in range(5):
                a = k * (2.0 * math.pi / 5.0)
                ctx.arc(bx + math.cos(a) * 5.0, by + math.sin(a) * 5.0, 4.2, 0, 2.0 * math.pi)
                ctx.set_source_rgb(0.98, 0.40, 0.44)
                ctx.fill()
            ctx.arc(bx, by, 2.6, 0, 2.0 * math.pi)
            ctx.set_source_rgb(1.0, 0.88, 0.28)
            ctx.fill()
    else:
        # Variant 2: Sweeping coastal beach grass tuft (7 curved blades)
        blades = [(-2.4, 58), (-2.1, 74), (-1.85, 82), (-1.55, 88), (-1.25, 78), (-0.95, 66), (-0.65, 52)]
        for i_b, (ang, blen) in enumerate(blades):
            col = _shade((0.30, 0.66, 0.28) if i_b % 2 == 0 else (0.22, 0.54, 0.22), tint_dark)
            ex, ey = math.cos(ang) * blen, math.sin(ang) * blen
            ctx.new_path()
            ctx.move_to(-5.0 + i_b * 1.8, 0.0)
            ctx.curve_to(ex * 0.4 - 6.0, ey * 0.6, ex * 0.8 - 4.0, ey * 0.9, ex, ey)
            ctx.curve_to(ex * 0.8 + 4.0, ey * 0.85, ex * 0.4 + 6.0, ey * 0.5, 2.0 + i_b * 1.8, 0.0)
            ctx.close_path()
            ctx.set_source_rgb(*col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.8)
            ctx.stroke()

    ctx.restore()


def draw_pro_rock(
    ctx: cairo.Context,
    x: float,
    y: float,
    scale: float = 1.0,
    variant: int = 0,
    moss: bool = False,
) -> None:
    """Chiseled angular multi-plane 2D vector boulder (3 variants) with sunlit/shadow facets & cracks."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    v = variant % 3

    # Ground shadow
    ctx.save()
    ctx.translate(8.0, 4.0)
    ctx.scale(58.0, 12.0)
    ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.05, 0.06, 0.10, 0.24)
    ctx.fill()

    polys = [
        [(-56, 0), (-48, -32), (-22, -52), (16, -48), (44, -26), (54, 0)],
        [(-48, 0), (-42, -46), (-8, -66), (26, -54), (48, -22), (44, 0)],
        [(-64, 0), (-50, -24), (-14, -36), (28, -32), (60, -14), (58, 0)],
    ][v]
    ctx.new_path()
    ctx.move_to(*polys[0])
    for pt in polys[1:]:
        ctx.line_to(*pt)
    ctx.close_path()
    ctx.set_source_rgb(0.48, 0.51, 0.57)
    ctx.fill_preserve()

    # Sunlit top-left facet & deep cool bottom-right facet
    ctx.save()
    ctx.clip()
    ctx.new_path()
    ctx.move_to(polys[0][0], polys[0][1])
    ctx.line_to(polys[1][0], polys[1][1])
    ctx.line_to(polys[2][0], polys[2][1])
    ctx.line_to(polys[3][0], polys[3][1])
    ctx.line_to(0, -16)
    ctx.line_to(-26, 2)
    ctx.close_path()
    ctx.set_source_rgb(0.64, 0.67, 0.73)
    ctx.fill()

    ctx.new_path()
    ctx.move_to(polys[3][0], polys[3][1])
    ctx.line_to(polys[4][0], polys[4][1])
    ctx.line_to(polys[5][0], polys[5][1])
    ctx.line_to(4, 4)
    ctx.line_to(12, -22)
    ctx.close_path()
    ctx.set_source_rgb(0.35, 0.38, 0.44)
    ctx.fill()
    ctx.restore()

    # Crisp outer contour + hairline crack
    ctx.new_path()
    ctx.move_to(*polys[0])
    for pt in polys[1:]:
        ctx.line_to(*pt)
    ctx.close_path()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(2.8)
    ctx.stroke()

    ctx.set_source_rgba(0.18, 0.20, 0.26, 0.72)
    ctx.set_line_width(1.8)
    ctx.move_to(-16, -34)
    ctx.line_to(-4, -22)
    ctx.line_to(12, -24)
    ctx.stroke()

    if moss:
        ctx.new_path()
        ctx.move_to(polys[1][0] + 6, polys[1][1])
        ctx.curve_to(polys[2][0], polys[2][1] - 8, polys[3][0], polys[3][1] - 6, polys[3][0] + 4, polys[3][1] + 6)
        ctx.curve_to(0, polys[2][1] + 14, -18, polys[1][1] + 10, polys[1][0] + 6, polys[1][1])
        ctx.close_path()
        ctx.set_source_rgb(0.32, 0.66, 0.28)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.0)
        ctx.stroke()

    ctx.restore()


def draw_pro_tent(
    ctx: cairo.Context,
    x: float,
    y: float,
    scale: float = 1.0,
    build_progress: float = 1.0,
) -> None:
    """High-detail 2D cartoon A-frame survival tent with wooden poles, lashed twine, guy-lines, fabric folds & interior mat."""
    p = max(0.0, min(1.0, build_progress))
    if p <= 0.02:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)

    # Soft directional ground shadow
    ctx.save()
    ctx.translate(18.0, 6.0)
    ctx.scale(165.0 * min(1.0, p * 1.2), 24.0)
    ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.06, 0.08, 0.12, 0.24)
    ctx.fill()

    # Back wooden pole & ridge beam
    ctx.set_source_rgb(0.48, 0.30, 0.16)
    ctx.set_line_width(9.0)
    ctx.move_to(-132, 0)
    ctx.line_to(-46, -162)
    ctx.line_to(110, -162)
    ctx.stroke()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(2.2)
    ctx.move_to(-132, 0)
    ctx.line_to(-46, -162)
    ctx.stroke()

    # Canvas roof side slope (curved gentle fabric sag!)
    if p > 0.25:
        cv = min(1.0, (p - 0.25) / 0.65)
        top_y = -48.0 - 114.0 * cv
        # Side canvas panel
        ctx.new_path()
        ctx.move_to(-128, 0)
        ctx.curve_to(-96, top_y * 0.48, -68, top_y * 0.85, -46, top_y)
        ctx.curve_to(26, top_y + 7.0, 74, top_y + 5.0, 110, top_y)
        ctx.curve_to(132, top_y * 0.55, 146, -24, 152, 0)
        ctx.close_path()
        ctx.set_source_rgb(0.92, 0.44, 0.18)
        ctx.fill_preserve()
        # Subtle shadow fold bands along canvas
        ctx.save()
        ctx.clip()
        ctx.set_source_rgba(0.68, 0.26, 0.08, 0.32)
        ctx.rectangle(-140, top_y * 0.42, 310, 90)
        ctx.fill()
        ctx.set_source_rgba(0.58, 0.20, 0.06, 0.50)
        ctx.set_line_width(2.4)
        for fx in (-22, 34, 82):
            ctx.move_to(fx, top_y + 6)
            ctx.curve_to(fx + 10, top_y * 0.5, fx + 18, -26, fx + 24, -4)
            ctx.stroke()
        ctx.restore()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(3.0)
        ctx.stroke()

        # Front triangular face + dark cozy interior + rolled-back canvas flap + sleeping mat
        ctx.new_path()
        ctx.move_to(-128, 0)
        ctx.line_to(-46, top_y)
        ctx.line_to(36, 0)
        ctx.close_path()
        ctx.set_source_rgb(0.97, 0.54, 0.24)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(3.0)
        ctx.stroke()

        if p > 0.65:
            # Dark interior doorway
            ctx.new_path()
            ctx.move_to(-94, 0)
            ctx.line_to(-46, top_y * 0.72)
            ctx.line_to(2, 0)
            ctx.close_path()
            ctx.set_source_rgb(0.14, 0.16, 0.24)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.6)
            ctx.stroke()
            # Cozy blue sleeping mat peeking inside doorway
            ctx.new_path()
            ctx.move_to(-78, 0)
            ctx.line_to(-58, -16)
            ctx.line_to(-22, -16)
            ctx.line_to(-10, 0)
            ctx.close_path()
            ctx.set_source_rgb(0.28, 0.56, 0.78)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.0)
            ctx.stroke()
            # Rolled canvas flap tied on right edge
            ctx.new_path()
            ctx.move_to(2, 0)
            ctx.line_to(-46, top_y * 0.72)
            ctx.line_to(-32, top_y * 0.72 + 4)
            ctx.line_to(16, 0)
            ctx.close_path()
            ctx.set_source_rgb(0.99, 0.70, 0.36)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(2.2)
            ctx.stroke()

        # Guy-line ropes staked into wooden pegs in the sand!
        ctx.set_source_rgb(0.88, 0.80, 0.62)
        ctx.set_line_width(2.2)
        for rx0, ry0, px, py in ((-105, top_y * 0.32, -168, 4), (138, top_y * 0.32, 188, 4), (110, top_y, 178, -6)):
            ctx.move_to(rx0, ry0)
            ctx.line_to(px, py)
            ctx.stroke()
            # Wooden peg
            ctx.save()
            ctx.translate(px, py)
            ctx.rotate(0.25 if px > 0 else -0.25)
            ctx.rectangle(-3.5, -12, 7, 14)
            ctx.set_source_rgb(0.46, 0.28, 0.14)
            ctx.fill_preserve()
            ctx.set_source_rgb(*_INK)
            ctx.set_line_width(1.6)
            ctx.stroke()
            ctx.restore()
            ctx.set_source_rgb(0.88, 0.80, 0.62)

        # Lashed twine X-knot at front pole apex
        ctx.set_source_rgb(0.85, 0.74, 0.50)
        ctx.set_line_width(3.2)
        ctx.arc(-46, top_y - 2, 6.5, 0, 2.0 * math.pi)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.8)
        ctx.stroke()

    ctx.restore()


def draw_pro_campfire(
    ctx: cairo.Context,
    x: float,
    y: float,
    scale: float = 1.0,
    t: float = 0.0,
    lit_progress: float = 1.0,
) -> None:
    """High-detail campfire with warm radial environmental light, irregular stones, grained logs, 3-layer multi-tongue flame & smoke."""
    lp = max(0.0, min(1.0, lit_progress))
    if lp <= 0.02:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)

    # 1. Warm ambient radial light cast onto ground & nearby objects!
    if lp > 0.30:
        f_sc = min(1.0, (lp - 0.30) / 0.55)
        pulse = 1.0 + 0.06 * math.sin(t * 11.0)
        rg = cairo.RadialGradient(0, -35, 16, 0, -20, 250 * pulse)
        rg.add_color_stop_rgba(0.0, 1.0, 0.64, 0.18, 0.42 * f_sc)
        rg.add_color_stop_rgba(0.45, 1.0, 0.46, 0.12, 0.18 * f_sc)
        rg.add_color_stop_rgba(1.0, 1.0, 0.38, 0.08, 0.0)
        ctx.set_source(rg)
        ctx.arc(0, -20, 250 * pulse, 0, 2.0 * math.pi)
        ctx.fill()

    # 2. Ring of irregular shaded river stones
    stones = [(-54, 4, 15, 10), (-34, 14, 17, 11), (0, 17, 18, 11), (34, 13, 17, 11), (54, 4, 15, 10), (-42, -8, 14, 9), (42, -8, 14, 9)]
    for sx_s, sy_s, rx_s, ry_s in stones:
        ctx.save()
        ctx.translate(sx_s, sy_s)
        ctx.scale(rx_s, ry_s)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(0.46, 0.49, 0.54)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.2)
        ctx.stroke()

    # 3. Crossed textured firewood logs with cream cut end-rings
    for ang, col in ((-0.26, (0.48, 0.30, 0.16)), (0.26, (0.56, 0.36, 0.20))):
        ctx.save()
        ctx.translate(0, -4)
        ctx.rotate(ang)
        ctx.rectangle(-46, -8, 92, 16)
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.2)
        ctx.stroke()
        ctx.arc(46, 0, 7.5, 0, 2.0 * math.pi)
        ctx.set_source_rgb(0.88, 0.74, 0.52)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.8)
        ctx.stroke()
        ctx.restore()

    # 4. Multi-tongue flickering 3-layer flame + sparks + curling smoke
    if lp > 0.30:
        f_sc = min(1.0, (lp - 0.30) / 0.55)
        fh = (96.0 + 10.0 * math.sin(t * 14.0)) * f_sc
        sway = math.sin(t * 11.0) * 9.0
        # Curling smoke wisps
        for k in range(3):
            su = (t * 0.55 + k * 0.33) % 1.0
            ctx.set_source_rgba(0.95, 0.96, 0.99, 0.55 * (1.0 - su))
            ctx.set_line_width(3.0)
            ctx.arc((k - 1) * 18.0 + math.sin(su * 5.0 + k) * 12.0, -fh * (1.05 + su * 1.2), 11.0 + su * 12.0, math.pi * 0.6, math.pi * 1.5)
            ctx.stroke()
        # Rising golden sparks
        for k in range(5):
            eu = (t * 1.1 + k * 0.22) % 1.0
            ctx.arc(math.sin(eu * 6.5 + k * 1.9) * 32.0, -fh * (0.6 + eu * 1.3), max(1.8, 3.8 * (1.0 - eu * 0.5)), 0, 2.0 * math.pi)
            ctx.set_source_rgba(1.0, 0.88, 0.30, 0.92 * (1.0 - eu))
            ctx.fill()
        # Outer red-orange multi-tongue silhouette
        ctx.new_path()
        ctx.move_to(-34, -2)
        ctx.curve_to(-46, -fh * 0.45, -30, -fh * 0.72, -22, -fh * 0.56)
        ctx.curve_to(-18, -fh * 0.82, sway, -fh * 1.04, sway, -fh)
        ctx.curve_to(18, -fh * 0.82, 20, -fh * 0.55, 28, -fh * 0.64)
        ctx.curve_to(44, -fh * 0.42, 42, -16, 34, -2)
        ctx.close_path()
        ctx.set_source_rgb(0.94, 0.28, 0.10)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.4)
        ctx.stroke()
        # Mid bright orange tongue
        ctx.new_path()
        ctx.move_to(-24, -2)
        ctx.curve_to(-28, -fh * 0.48, sway * 0.7, -fh * 0.78, sway * 0.7, -fh * 0.80)
        ctx.curve_to(24, -fh * 0.48, 28, -22, 24, -2)
        ctx.close_path()
        ctx.set_source_rgb(0.99, 0.58, 0.16)
        ctx.fill()
        # Bright golden core
        ctx.new_path()
        ctx.move_to(-14, -2)
        ctx.curve_to(-15, -fh * 0.32, sway * 0.4, -fh * 0.52, sway * 0.4, -fh * 0.55)
        ctx.curve_to(14, -fh * 0.32, 15, -14, 14, -2)
        ctx.close_path()
        ctx.set_source_rgb(1.0, 0.90, 0.34)
        ctx.fill()

    ctx.restore()


def draw_pro_firewood_pile(ctx: cairo.Context, x: float, y: float, scale: float = 1.0) -> None:
    """Stacked firewood logs with bark texture & cream cut growth-ring cross-sections."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    for lx, ly, col in ((-44, -14, (0.50, 0.32, 0.18)), (-12, -14, (0.44, 0.27, 0.15)), (-28, -32, (0.56, 0.36, 0.20))):
        ctx.rectangle(lx, ly, 76, 18)
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.2)
        ctx.stroke()
        ctx.set_source_rgba(0.24, 0.14, 0.07, 0.65)
        ctx.set_line_width(1.4)
        ctx.move_to(lx + 10, ly + 7)
        ctx.line_to(lx + 58, ly + 7)
        ctx.stroke()
        ctx.save()
        ctx.translate(lx + 76, ly + 9)
        ctx.scale(6.5, 9.0)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(0.88, 0.74, 0.52)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(1.8)
        ctx.stroke()
        ctx.arc(lx + 76, ly + 9, 3.2, 0, 2.0 * math.pi)
        ctx.set_source_rgba(0.56, 0.38, 0.20, 0.80)
        ctx.set_line_width(1.2)
        ctx.stroke()
    ctx.restore()


def draw_pro_coconuts(ctx: cairo.Context, x: float, y: float, scale: float = 1.0) -> None:
    """Cluster of 3 shaded organic coconuts with husk lines & 3-dot shell markings."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    for cx_c, cy_c in ((-18, -12), (18, -12), (0, -34)):
        ctx.save()
        ctx.translate(cx_c, cy_c)
        ctx.scale(17.0, 15.0)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(0.45, 0.27, 0.14)
        ctx.fill_preserve()
        ctx.set_source_rgb(*_INK)
        ctx.set_line_width(2.2)
        ctx.stroke()
        ctx.set_source_rgb(0.24, 0.14, 0.08)
        for ox, oy in ((-4, -3), (4, -3), (0, 3)):
            ctx.arc(cx_c + ox, cy_c + oy, 2.1, 0, 2.0 * math.pi)
            ctx.fill()
    ctx.restore()


def draw_pro_fish(ctx: cairo.Context, x: float, y: float, scale: float = 1.0, rot: float = 0.0) -> None:
    """Detailed tropical fish with dorsal fin, forked tail, pectoral fin, curved gill & belly sheen."""
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(scale, scale)
    # Dorsal fin
    ctx.move_to(-6, -12)
    ctx.curve_to(2, -26, 18, -24, 20, -10)
    ctx.close_path()
    ctx.set_source_rgb(0.16, 0.56, 0.82)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(2.0)
    ctx.stroke()
    # Forked tail
    ctx.move_to(24, 0)
    ctx.line_to(44, -16)
    ctx.line_to(37, 0)
    ctx.line_to(44, 16)
    ctx.close_path()
    ctx.set_source_rgb(0.16, 0.56, 0.82)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(2.0)
    ctx.stroke()
    # Body
    ctx.new_path()
    ctx.move_to(-32, 0)
    ctx.curve_to(-22, -18, 16, -18, 28, 0)
    ctx.curve_to(16, 18, -22, 18, -32, 0)
    ctx.close_path()
    ctx.set_source_rgb(0.28, 0.76, 0.96)
    ctx.fill_preserve()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(2.4)
    ctx.stroke()
    # Belly sheen + gill + eye
    ctx.move_to(-20, 6)
    ctx.curve_to(-4, 13, 14, 11, 20, 4)
    ctx.set_source_rgba(0.84, 0.97, 1.0, 0.78)
    ctx.set_line_width(3.4)
    ctx.stroke()
    ctx.set_source_rgb(*_INK)
    ctx.set_line_width(1.9)
    ctx.arc(-6, 0, 9, -0.8, 0.8)
    ctx.stroke()
    ctx.arc(-18, -3, 4.2, 0, 2.0 * math.pi)
    ctx.set_source_rgb(1.0, 1.0, 1.0)
    ctx.fill()
    ctx.arc(-19, -3, 2.1, 0, 2.0 * math.pi)
    ctx.set_source_rgb(*_INK)
    ctx.fill()
    ctx.restore()

