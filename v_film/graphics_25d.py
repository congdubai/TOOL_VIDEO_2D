"""In-Scene Cinematic Story Graphics (Bước 4):
- probability_card: animated success probability meter + optional lifespan cost badge
- phone_notification: modern smartphone alert popup (rejection email, message, bank alert)
- days_lost_counter: dramatic animated lifespan days-lost counter badge

Rendered cleanly into an RGBA overlay sized to be effortlessly readable right inside the scene.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from v4.svg_renderer import parse_color

SUPPORTED_FILM_GRAPHICS: tuple[str, ...] = (
    "probability_card",
    "phone_notification",
    "days_lost_counter",
)

ALLOWED_FILM_GRAPHIC_KEYS: dict[str, set[str]] = {
    "probability_card": {
        "type", "t", "start", "duration", "x", "y", "width", "height",
        "title", "subtitle", "from_value", "to_value", "unit", "cost_text",
        "accent", "color",
    },
    "phone_notification": {
        "type", "t", "start", "duration", "x", "y", "width", "height",
        "app", "title", "message", "time_label", "accent", "icon",
    },
    "days_lost_counter": {
        "type", "t", "start", "duration", "x", "y", "width", "height",
        "label", "from_days", "to_days", "unit", "subtitle", "accent",
    },
}

_FONT_CACHE: dict[tuple[int, bool], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def _get_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    key = (max(12, int(size)), bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\calibri.ttf",
        ]
    )
    for fp in candidates:
        if Path(fp).exists():
            try:
                f = ImageFont.truetype(fp, key[0])
                _FONT_CACHE[key] = f
                return f
            except OSError:
                pass
    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _rgb(col: Any, default: tuple[int, int, int]) -> tuple[int, int, int]:
    p = parse_color(col, {}, None)
    if p is None:
        return default
    return (int(p[0]), int(p[1]), int(p[2]))


def _ease_out_back(u: float) -> float:
    u = max(0.0, min(1.0, u))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)


def _ease_out_cubic(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 1.0 - (1.0 - u) ** 3


def render_film_graphics_overlay(
    items: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
) -> Image.Image | None:
    """Render all active film_graphics items at local_t onto a transparent RGBA overlay."""
    if not items:
        return None

    layer = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    sc = out_h / 1080.0
    any_drawn = False

    for item in items:
        if not isinstance(item, dict):
            continue
        gtype = str(item.get("type", "")).strip().lower()
        if gtype not in SUPPORTED_FILM_GRAPHICS:
            continue

        t0 = float(item.get("t", item.get("start", 0.0)))
        dur = float(item.get("duration", max(0.5, scene_dur - t0)))
        if local_t < t0 or local_t > t0 + dur:
            continue

        rel = local_t - t0
        in_u = _ease_out_back(min(1.0, rel / 0.35))
        out_fade = 1.0 if (dur - rel) > 0.22 else max(0.0, (dur - rel) / 0.22)
        alpha = int(round(255 * min(1.0, rel / 0.18) * out_fade))
        if alpha <= 4:
            continue
        prog = _ease_out_cubic(min(1.0, max(0.0, (rel - 0.15) / max(0.35, min(1.4, dur * 0.55)))))
        any_drawn = True

        if gtype == "probability_card":
            cw = float(item.get("width", 0.44)) * out_w
            ch = float(item.get("height", 0.36)) * out_h
            cx = float(item.get("x", 0.72)) * out_w
            cy = float(item.get("y", 0.38)) * out_h + (1.0 - in_u) * 28.0 * sc
            x0, y0 = cx - cw * 0.5, cy - ch * 0.5
            x1, y1 = x0 + cw, y0 + ch
            acc = _rgb(item.get("accent") or item.get("color"), (245, 198, 92))

            # Soft drop shadow + dark glass card
            draw.rounded_rectangle([x0 + 8 * sc, y0 + 10 * sc, x1 + 8 * sc, y1 + 10 * sc], radius=int(24 * sc), fill=(0, 0, 0, int(alpha * 0.42)))
            draw.rounded_rectangle([x0, y0, x1, y1], radius=int(22 * sc), fill=(15, 22, 34, int(alpha * 0.92)), outline=(*acc, int(alpha * 0.90)), width=max(2, int(3.5 * sc)))

            title = str(item.get("title", "SUCCESS PROBABILITY")).strip()
            subtitle = str(item.get("subtitle", "")).strip()
            v0 = float(item.get("from_value", 0.0))
            v1 = float(item.get("to_value", 85.0))
            unit = str(item.get("unit", "%"))
            cur_v = v0 + (v1 - v0) * prog
            cost_txt = str(item.get("cost_text", "")).strip()

            draw.text((x0 + cw * 0.07, y0 + ch * 0.16), title, fill=(225, 232, 245, alpha), font=_get_font(int(26 * sc), bold=True), anchor="lm")
            if subtitle:
                draw.text((x0 + cw * 0.07, y0 + ch * 0.30), subtitle, fill=(156, 172, 198, alpha), font=_get_font(int(20 * sc), bold=False), anchor="lm")

            # Big animated percentage / value
            val_str = f"{int(round(cur_v))}{unit}"
            draw.text((x0 + cw * 0.07, y0 + ch * 0.56), val_str, fill=(*acc, alpha), font=_get_font(int(72 * sc), bold=True), anchor="lm")

            # Progress bar
            bx0, bx1 = x0 + cw * 0.07, x0 + cw * 0.93
            by0, by1 = y0 + ch * 0.77, y0 + ch * 0.85
            draw.rounded_rectangle([bx0, by0, bx1, by1], radius=int(10 * sc), fill=(36, 46, 64, alpha))
            fill_frac = max(0.03, min(1.0, cur_v / 100.0))
            draw.rounded_rectangle([bx0, by0, bx0 + (bx1 - bx0) * fill_frac, by1], radius=int(10 * sc), fill=(*acc, alpha))

            # Optional cost pill (e.g. "-1 DAY LIFESPAN")
            if cost_txt:
                px0, py0 = x0 + cw * 0.54, y0 + ch * 0.48
                px1, py1 = x0 + cw * 0.93, y0 + ch * 0.65
                draw.rounded_rectangle([px0, py0, px1, py1], radius=int(12 * sc), fill=(120, 32, 38, int(alpha * 0.92)), outline=(235, 95, 95, alpha), width=2)
                draw.text(((px0 + px1) * 0.5, (py0 + py1) * 0.5), cost_txt, fill=(255, 232, 232, alpha), font=_get_font(int(20 * sc), bold=True), anchor="mm")

        elif gtype == "phone_notification":
            cw = float(item.get("width", 0.54)) * out_w
            ch = float(item.get("height", 0.21)) * out_h
            cx = float(item.get("x", 0.50)) * out_w
            cy = float(item.get("y", 0.19)) * out_h - (1.0 - in_u) * 60.0 * sc
            x0, y0 = cx - cw * 0.5, cy - ch * 0.5
            x1, y1 = x0 + cw, y0 + ch
            acc = _rgb(item.get("accent"), (228, 86, 82))

            draw.rounded_rectangle([x0 + 6 * sc, y0 + 10 * sc, x1 + 6 * sc, y1 + 10 * sc], radius=int(26 * sc), fill=(0, 0, 0, int(alpha * 0.38)))
            draw.rounded_rectangle([x0, y0, x1, y1], radius=int(26 * sc), fill=(246, 248, 252, int(alpha * 0.96)), outline=(210, 216, 226, alpha), width=max(2, int(2.5 * sc)))

            # App icon square on left
            ir = ch * 0.30
            ix, iy = x0 + ch * 0.52, cy
            draw.rounded_rectangle([ix - ir, iy - ir, ix + ir, iy + ir], radius=int(16 * sc), fill=(*acc, alpha))
            icon_lbl = str(item.get("icon", "!")).strip()[:2].upper()
            draw.text((ix, iy), icon_lbl, fill=(255, 255, 255, alpha), font=_get_font(int(34 * sc), bold=True), anchor="mm")

            app_name = str(item.get("app", "MAIL")).strip().upper()
            title = str(item.get("title", "Application Update")).strip()
            msg = str(item.get("message", "We regret to inform you...")).strip()
            t_lbl = str(item.get("time_label", "now")).strip()

            tx = ix + ir + 24 * sc
            draw.text((tx, y0 + ch * 0.22), app_name, fill=(108, 118, 134, alpha), font=_get_font(int(18 * sc), bold=True), anchor="lm")
            draw.text((x1 - 28 * sc, y0 + ch * 0.22), t_lbl, fill=(130, 140, 155, alpha), font=_get_font(int(18 * sc), bold=False), anchor="rm")
            draw.text((tx, y0 + ch * 0.48), title, fill=(20, 24, 34, alpha), font=_get_font(int(27 * sc), bold=True), anchor="lm")
            draw.text((tx, y0 + ch * 0.76), msg, fill=(58, 66, 80, alpha), font=_get_font(int(23 * sc), bold=False), anchor="lm")

        elif gtype == "days_lost_counter":
            cw = float(item.get("width", 0.38)) * out_w
            ch = float(item.get("height", 0.22)) * out_h
            cx = float(item.get("x", 0.26)) * out_w
            cy = float(item.get("y", 0.20)) * out_h + (1.0 - in_u) * 24.0 * sc
            x0, y0 = cx - cw * 0.5, cy - ch * 0.5
            x1, y1 = x0 + cw, y0 + ch
            acc = _rgb(item.get("accent"), (235, 88, 76))

            pulse = 0.5 + 0.5 * math.sin(rel * 8.0) if rel < 1.2 else 0.0
            border_col = (
                min(255, int(acc[0] + 20 * pulse)),
                min(255, int(acc[1] + 20 * pulse)),
                min(255, int(acc[2] + 20 * pulse)),
                alpha,
            )
            draw.rounded_rectangle([x0 + 6 * sc, y0 + 8 * sc, x1 + 6 * sc, y1 + 8 * sc], radius=int(20 * sc), fill=(0, 0, 0, int(alpha * 0.42)))
            draw.rounded_rectangle([x0, y0, x1, y1], radius=int(20 * sc), fill=(26, 16, 20, int(alpha * 0.93)), outline=border_col, width=max(2, int(3.5 * sc)))

            # Hourglass / red accent pill on left
            bx0, by0 = x0 + cw * 0.06, y0 + ch * 0.22
            bx1, by1 = x0 + cw * 0.20, y0 + ch * 0.78
            draw.rounded_rectangle([bx0, by0, bx1, by1], radius=int(12 * sc), fill=(*acc, int(alpha * 0.22)), outline=(*acc, alpha), width=2)
            # Stylized hourglass triangles
            hcx, hcy = (bx0 + bx1) * 0.5, (by0 + by1) * 0.5
            hrx, hry = (bx1 - bx0) * 0.28, (by1 - by0) * 0.28
            draw.polygon([(hcx - hrx, hcy - hry), (hcx + hrx, hcy - hry), (hcx, hcy)], fill=(*acc, alpha))
            draw.polygon([(hcx - hrx, hcy + hry), (hcx + hrx, hcy + hry), (hcx, hcy)], fill=(*acc, alpha))

            lbl = str(item.get("label", "LIFESPAN COST")).strip()
            d0 = int(item.get("from_days", 0))
            d1 = int(item.get("to_days", -1))
            cur_d = int(round(d0 + (d1 - d0) * prog))
            unit = str(item.get("unit", " DAY" if abs(cur_d) == 1 else " DAYS"))
            sub = str(item.get("subtitle", "")).strip()

            tx = x0 + cw * 0.25
            draw.text((tx, y0 + ch * 0.24), lbl, fill=(220, 190, 192, alpha), font=_get_font(int(21 * sc), bold=True), anchor="lm")
            sign_str = f"{cur_d:+d}" if cur_d != 0 else "0"
            draw.text((tx, y0 + ch * 0.58), f"{sign_str}{unit}", fill=(*acc, alpha), font=_get_font(int(48 * sc), bold=True), anchor="lm")
            if sub:
                draw.text((tx, y0 + ch * 0.84), sub, fill=(175, 155, 160, alpha), font=_get_font(int(17 * sc), bold=False), anchor="lm")

    return layer if any_drawn else None

