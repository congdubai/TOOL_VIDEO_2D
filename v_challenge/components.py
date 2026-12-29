"""Challenge Show UI Components: day_counter, vs_screen, leaderboard, big_title, word_pop, question_card, stat_board."""

from __future__ import annotations

import math
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from v_challenge.chibi_crowd import render_chibi_sprite

SUPPORTED_CHALLENGE_COMPONENTS: tuple[str, ...] = (
    "day_counter",
    "vs_screen",
    "leaderboard",
    "big_title",
    "word_pop",
    "question_card",
    "stat_board",
    "comic_tag",
    "item_cards",
    "wooden_board",
)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arialbd.ttf", "seguisb.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, max(12, int(size)))
        except Exception:
            continue
    return ImageFont.load_default()


def _rgb(val: Any, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        return (int(val[0]) & 255, int(val[1]) & 255, int(val[2]) & 255)
    if isinstance(val, str) and val.startswith("#") and len(val) in (7, 9):
        return (int(val[1:3], 16), int(val[3:5], 16), int(val[5:7], 16))
    return fallback


def _pop_scale(local_t: float, start_t: float, dur: float = 0.22) -> float:
    if local_t < start_t:
        return 0.0
    u = min(1.0, (local_t - start_t) / max(0.05, dur))
    # Subtle comic overshoot
    c1, c3 = 1.70158, 2.70158
    return max(0.0, 1.0 + c3 * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2))


def _draw_stroked_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    stroke_fill: tuple[int, int, int, int] = (18, 20, 26, 255),
    stroke_w: int = 5,
    anchor: str = "mm",
) -> None:
    draw.text(xy, text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill, anchor=anchor)


def render_challenge_components(
    items: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
) -> Image.Image | None:
    """Render Challenge overlay widgets onto an RGBA layer."""
    if not items:
        return None
    layer = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    sx = out_w / 1920.0
    sy = out_h / 1080.0
    sc = min(sx, sy)
    drew = False

    for comp in items:
        if not isinstance(comp, dict):
            continue
        ctype = str(comp.get("type", "")).strip().lower()
        if ctype not in SUPPORTED_CHALLENGE_COMPONENTS:
            continue
        t0 = float(comp.get("start_t", 0.0))
        t1 = float(comp.get("end_t", scene_dur))
        if local_t < t0 or local_t > t1:
            continue
        pop = _pop_scale(local_t, t0, 0.24)
        if pop <= 0.02:
            continue
        drew = True

        if ctype == "day_counter":
            # Corner calendar badge: "NGÀY 1" / "DAY 15"
            day_lbl = str(comp.get("label", "NGÀY")).upper()
            day_val = str(comp.get("day", 1))
            corner = str(comp.get("corner", "top_left")).lower()
            bw, bh = int(205 * sc), int(152 * sc)
            bx = int(34 * sx) if "left" in corner else out_w - bw - int(34 * sx)
            by = int(28 * sy)
            # Outer card + shadow
            draw.rounded_rectangle([bx + 6, by + 6, bx + bw + 6, by + bh + 6], radius=int(20 * sc), fill=(15, 18, 24, 150))
            draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=int(20 * sc), fill=(252, 250, 245, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
            # Red calendar header
            hh = int(46 * sc)
            draw.rounded_rectangle([bx, by, bx + bw, by + hh], radius=int(18 * sc), fill=(239, 68, 68, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
            draw.rectangle([bx, by + hh // 2, bx + bw, by + hh], fill=(239, 68, 68, 255))
            draw.line([(bx, by + hh), (bx + bw, by + hh)], fill=(20, 22, 28, 255), width=max(2, int(4 * sc)))
            # Rings
            for rx in (bx + int(46 * sc), bx + bw - int(46 * sc)):
                draw.rounded_rectangle([rx - int(8 * sc), by - int(10 * sc), rx + int(8 * sc), by + int(16 * sc)], radius=int(6 * sc), fill=(226, 232, 240, 255), outline=(20, 22, 28, 255), width=max(2, int(3 * sc)))
            _draw_stroked_text(draw, (bx + bw * 0.5, by + hh * 0.54), day_lbl, _font(int(26 * sc)), (255, 255, 255, 255), stroke_w=max(2, int(3 * sc)))
            draw.text((bx + bw * 0.5, by + hh + (bh - hh) * 0.50), day_val, font=_font(int(64 * sc)), fill=(20, 24, 34, 255), anchor="mm")

        elif ctype == "vs_screen":
            left_cfg = comp.get("left") or {"name": "1 PERSON", "shirt_color": "#f4b400", "face_style": "story_hero", "expression": "confident"}
            right_cfg = comp.get("right") or {"name": "100 PEOPLE", "shirt_color": "#ef4444", "hair_style": "mohawk", "expression": "angry"}
            is_overlay = bool(comp.get("overlay", False))
            if is_overlay:
                # Translucent VS split overlay designed for live 3D island 1 vs 100 standoff
                draw.polygon([(0, 0), (int(out_w * 0.53), 0), (int(out_w * 0.47), out_h), (0, out_h)], fill=(29, 78, 216, 48))
                draw.polygon([(int(out_w * 0.53), 0), (out_w, 0), (out_w, out_h), (int(out_w * 0.47), out_h)], fill=(185, 28, 28, 48))
                draw.line([(int(out_w * 0.53), 0), (int(out_w * 0.47), out_h)], fill=(250, 204, 21, 255), width=max(4, int(10 * sc)))
                _draw_stroked_text(draw, (out_w * 0.24, out_h * 0.14), str(left_cfg.get("name", "1 PERSON")).upper(), _font(int(56 * sc)), (250, 204, 21, 255), stroke_w=max(4, int(8 * sc)))
                _draw_stroked_text(draw, (out_w * 0.76, out_h * 0.14), str(right_cfg.get("name", "100 PEOPLE")).upper(), _font(int(56 * sc)), (255, 255, 255, 255), stroke_w=max(4, int(8 * sc)))
                vs_r = int(84 * sc * min(1.08, pop))
                cx, cy = out_w // 2, int(out_h * 0.36)
                draw.ellipse([cx - vs_r, cy - vs_r, cx + vs_r, cy + vs_r], fill=(250, 204, 21, 255), outline=(20, 22, 28, 255), width=max(3, int(6 * sc)))
                _draw_stroked_text(draw, (cx, cy), "VS", _font(int(72 * sc)), (255, 255, 255, 255), stroke_w=max(4, int(7 * sc)))
            else:
                draw.polygon([(0, 0), (int(out_w * 0.54), 0), (int(out_w * 0.46), out_h), (0, out_h)], fill=(29, 78, 216, 175))
                draw.polygon([(int(out_w * 0.54), 0), (out_w, 0), (out_w, out_h), (int(out_w * 0.46), out_h)], fill=(185, 28, 28, 175))
                draw.line([(int(out_w * 0.54), 0), (int(out_w * 0.46), out_h)], fill=(250, 204, 21, 255), width=max(4, int(10 * sc)))
                spr_sz = int(280 * sc)
                l_spr = render_chibi_sprite(
                    hair_style=str(left_cfg.get("hair_style", "spiky")),
                    hair_color=str(left_cfg.get("hair_color", "#262322")),
                    skin_color=str(left_cfg.get("skin_color", "#ffffff" if left_cfg.get("face_style") == "story_hero" else "#ffe0c4")),
                    shirt_color=str(left_cfg.get("shirt_color", "#f4b400")),
                    expression=str(left_cfg.get("expression", "determined")),
                    glasses=left_cfg.get("glasses", False),
                    face_style=str(left_cfg.get("face_style", "chibi")),
                    pose="cheer",
                    size_px=spr_sz,
                )
                r_spr = render_chibi_sprite(
                    hair_style=str(right_cfg.get("hair_style", "mohawk")),
                    hair_color=str(right_cfg.get("hair_color", "#262322")),
                    skin_color=str(right_cfg.get("skin_color", "#ffe0c4")),
                    shirt_color=str(right_cfg.get("shirt_color", "#ef4444")),
                    expression=str(right_cfg.get("expression", "angry")),
                    glasses=right_cfg.get("glasses", False),
                    pose="cheer",
                    facing="left",
                    size_px=spr_sz,
                )
                layer.alpha_composite(l_spr, dest=(int(out_w * 0.24 - l_spr.width * 0.5), int(out_h * 0.47 - l_spr.height * 0.5)))
                layer.alpha_composite(r_spr, dest=(int(out_w * 0.76 - r_spr.width * 0.5), int(out_h * 0.47 - r_spr.height * 0.5)))
                draw = ImageDraw.Draw(layer, "RGBA")
                _draw_stroked_text(draw, (out_w * 0.24, out_h * 0.73), str(left_cfg.get("name", "1 PERSON")).upper(), _font(int(44 * sc)), (255, 255, 255, 255), stroke_w=max(3, int(6 * sc)))
                _draw_stroked_text(draw, (out_w * 0.76, out_h * 0.73), str(right_cfg.get("name", "100 PEOPLE")).upper(), _font(int(44 * sc)), (255, 255, 255, 255), stroke_w=max(3, int(6 * sc)))
                vs_r = int(84 * sc * min(1.08, pop))
                cx, cy = out_w // 2, int(out_h * 0.46)
                draw.ellipse([cx - vs_r, cy - vs_r, cx + vs_r, cy + vs_r], fill=(250, 204, 21, 255), outline=(20, 22, 28, 255), width=max(3, int(6 * sc)))
                _draw_stroked_text(draw, (cx, cy), "VS", _font(int(72 * sc)), (255, 255, 255, 255), stroke_w=max(4, int(7 * sc)))

        elif ctype == "leaderboard":
            rows = comp.get("rows") or [
                {"rank": 1, "name": "Minh", "score": "100đ", "color": "#f59e0b"},
                {"rank": 2, "name": "Lan", "score": "88đ", "color": "#94a3b8"},
                {"rank": 3, "name": "Nam", "score": "76đ", "color": "#fb923c"},
            ]
            title_lb = str(comp.get("title", "BẢNG XẾP HẠNG")).upper()
            cx = float(comp.get("x", 0.5)) * out_w
            cy = float(comp.get("y", 0.46)) * out_h
            bw = int(float(comp.get("width", 0.44)) * out_w)
            row_h = int(74 * sc)
            bh = int(92 * sc) + len(rows) * (row_h + int(12 * sc))
            x0, y0 = int(cx - bw * 0.5), int(cy - bh * 0.5)
            draw.rounded_rectangle([x0 + 8, y0 + 8, x0 + bw + 8, y0 + bh + 8], radius=int(24 * sc), fill=(10, 14, 22, 160))
            draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=int(24 * sc), fill=(24, 34, 54, 245), outline=(250, 204, 21, 255), width=max(3, int(5 * sc)))
            _draw_stroked_text(draw, (cx, y0 + int(44 * sc)), title_lb, _font(int(38 * sc)), (250, 204, 21, 255), stroke_w=max(2, int(4 * sc)))
            for idx_r, row in enumerate(rows[:6]):
                ry = y0 + int(84 * sc) + idx_r * (row_h + int(12 * sc))
                rcol = _rgb(row.get("color"), (56, 189, 248) if idx_r > 0 else (245, 158, 11))
                draw.rounded_rectangle([x0 + int(22 * sc), ry, x0 + bw - int(22 * sc), ry + row_h], radius=int(14 * sc), fill=(36, 49, 76, 255), outline=rcol, width=max(2, int(3 * sc)))
                _draw_stroked_text(draw, (x0 + int(56 * sc), ry + row_h * 0.5), f"#{row.get('rank', idx_r + 1)}", _font(int(32 * sc)), (*rcol, 255), stroke_w=3)
                draw.text((x0 + int(105 * sc), ry + row_h * 0.5), str(row.get("name", "")), font=_font(int(30 * sc)), fill=(248, 250, 252, 255), anchor="lm")
                draw.text((x0 + bw - int(44 * sc), ry + row_h * 0.5), str(row.get("score", "")), font=_font(int(30 * sc)), fill=(*rcol, 255), anchor="rm")

        elif ctype in ("big_title", "word_pop"):
            txt = str(comp.get("text", "")).upper()
            col = _rgb(comp.get("color"), (250, 204, 21))
            cx = float(comp.get("x", 0.5)) * out_w
            cy = float(comp.get("y", 0.22 if ctype == "big_title" else 0.72)) * out_h
            fsz = int(float(comp.get("font_size", 82 if ctype == "big_title" else 68)) * sc * min(1.12, pop))
            if fsz >= 12 and txt:
                _draw_stroked_text(draw, (cx, cy), txt, _font(fsz), (*col, 255), stroke_w=max(4, int(9 * sc)))

        elif ctype == "question_card":
            qtxt = str(comp.get("text", "BẠN SẼ CHỌN GÌ?"))
            sub = str(comp.get("subtitle", ""))
            cx = float(comp.get("x", 0.5)) * out_w
            cy = float(comp.get("y", 0.36)) * out_h
            bw = int(float(comp.get("width", 0.56)) * out_w)
            bh = int((210 if sub else 160) * sc)
            x0, y0 = int(cx - bw * 0.5), int(cy - bh * 0.5)
            draw.rounded_rectangle([x0 + 8, y0 + 8, x0 + bw + 8, y0 + bh + 8], radius=int(26 * sc), fill=(15, 18, 24, 150))
            draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=int(26 * sc), fill=(255, 252, 242, 255), outline=(20, 22, 28, 255), width=max(3, int(6 * sc)))
            # "?" badge
            qr = int(34 * sc)
            draw.ellipse([x0 - qr // 2, y0 - qr // 2, x0 + qr * 3 // 2, y0 + qr * 3 // 2], fill=(245, 158, 11, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
            _draw_stroked_text(draw, (x0 + qr // 2, y0 + qr // 2), "?", _font(int(40 * sc)), (255, 255, 255, 255), stroke_w=3)
            draw.text((cx, y0 + (bh * 0.42 if sub else bh * 0.5)), qtxt, font=_font(int(44 * sc)), fill=(20, 24, 34, 255), anchor="mm")
            if sub:
                draw.text((cx, y0 + bh * 0.72), sub, font=_font(int(28 * sc)), fill=(71, 85, 105, 255), anchor="mm")

        elif ctype == "stat_board":
            rows = comp.get("rows") or [
                {"label": "CÒN LẠI", "value": "42 / 100", "color": "#4ade80"},
                {"label": "NHIỆT ĐỘ", "value": "38°C", "color": "#f59e0b"},
            ]
            title_sb = str(comp.get("title", "THÔNG SỐ")).upper()
            cx = float(comp.get("x", 0.78)) * out_w
            cy = float(comp.get("y", 0.28)) * out_h
            bw = int(float(comp.get("width", 0.30)) * out_w)
            row_h = int(58 * sc)
            bh = int(76 * sc) + len(rows) * (row_h + int(8 * sc))
            x0, y0 = int(cx - bw * 0.5), int(cy - bh * 0.5)
            draw.rounded_rectangle([x0 + 6, y0 + 6, x0 + bw + 6, y0 + bh + 6], radius=int(20 * sc), fill=(10, 14, 22, 145))
            draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=int(20 * sc), fill=(18, 26, 44, 240), outline=(56, 189, 248, 255), width=max(2, int(4 * sc)))
            _draw_stroked_text(draw, (cx, y0 + int(34 * sc)), title_sb, _font(int(28 * sc)), (56, 189, 248, 255), stroke_w=2)
            for idx_r, r_it in enumerate(rows[:5]):
                ry = y0 + int(66 * sc) + idx_r * (row_h + int(8 * sc))
                rcol = _rgb(r_it.get("color"), (250, 204, 21))
                draw.rounded_rectangle([x0 + int(16 * sc), ry, x0 + bw - int(16 * sc), ry + row_h], radius=int(10 * sc), fill=(30, 41, 64, 255))
                draw.text((x0 + int(28 * sc), ry + row_h * 0.5), str(r_it.get("label", "")), font=_font(int(24 * sc)), fill=(226, 232, 240, 255), anchor="lm")
                draw.text((x0 + bw - int(28 * sc), ry + row_h * 0.5), str(r_it.get("value", "")), font=_font(int(28 * sc)), fill=(*rcol, 255), anchor="rm")

        elif ctype == "comic_tag":
            # Tilted comic sticker pill with thick black border & hard offset shadow (like "5 PHÚT SAU" / "1 XẤP BẠT")
            txt = str(comp.get("text", "5 MINUTES LATER")).upper()
            bg = _rgb(comp.get("bg_color"), (250, 204, 21))
            fg = _rgb(comp.get("text_color"), (20, 24, 34))
            cx = float(comp.get("x", 0.5)) * out_w
            cy = float(comp.get("y", 0.14)) * out_h
            tilt = float(comp.get("tilt_deg", -2.5))
            fsz = int(float(comp.get("font_size", 48)) * sc)
            fnt = _font(fsz)
            tb = draw.textbbox((0, 0), txt, font=fnt)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            pad_x, pad_y = int(34 * sc), int(18 * sc)
            bw, bh = tw + pad_x * 2, th + pad_y * 2
            tag_im = Image.new("RGBA", (bw + 20, bh + 20), (0, 0, 0, 0))
            td = ImageDraw.Draw(tag_im, "RGBA")
            off = max(4, int(7 * sc))
            td.rounded_rectangle([8 + off, 8 + off, 8 + bw + off, 8 + bh + off], radius=int(18 * sc), fill=(20, 22, 28, 255))
            td.rounded_rectangle([8, 8, 8 + bw, 8 + bh], radius=int(18 * sc), fill=(*bg, 255), outline=(20, 22, 28, 255), width=max(3, int(5 * sc)))
            td.text((8 + bw * 0.5, 8 + bh * 0.5), txt, font=fnt, fill=(*fg, 255), anchor="mm")
            rot = tag_im.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
            layer.alpha_composite(rot, dest=(int(cx - rot.width * 0.5), int(cy - rot.height * 0.5)))
            draw = ImageDraw.Draw(layer, "RGBA")

        elif ctype == "item_cards":
            # Sequential comic inventory cards: cream body, thick black outline, hard shadow, yellow label footer
            items = comp.get("items") or [
                {"icon": "firewood", "label": "FIREWOOD"},
                {"icon": "coconut", "label": "COCONUTS"},
                {"icon": "knife", "label": "1 KNIFE"},
            ]
            cx_g = float(comp.get("x", 0.62)) * out_w
            cy_g = float(comp.get("y", 0.46)) * out_h
            cw, ch_c = int(260 * sc), int(270 * sc)
            gap = int(28 * sc)
            n_it = min(4, len(items))
            stagger = float(comp.get("stagger", 0.35))
            cols = min(2, n_it) if n_it > 2 else n_it
            rows_n = math.ceil(n_it / max(1, cols))
            tot_w = cols * cw + (cols - 1) * gap
            tot_h = rows_n * ch_c + (rows_n - 1) * gap
            sx0 = int(cx_g - tot_w * 0.5)
            sy0 = int(cy_g - tot_h * 0.5)
            st_ic = float(comp.get("start_t", 0.0))
            for idx_i, it in enumerate(items[:4]):
                if local_t < st_ic + idx_i * stagger:
                    continue
                r_i, c_i = idx_i // cols, idx_i % cols
                bx = sx0 + c_i * (cw + gap)
                by = sy0 + r_i * (ch_c + gap)
                off = max(5, int(9 * sc))
                # Hard offset shadow + cream card
                draw.rounded_rectangle([bx + off, by + off, bx + cw + off, by + ch_c + off], radius=int(22 * sc), fill=(20, 22, 28, 255))
                draw.rounded_rectangle([bx, by, bx + cw, by + ch_c], radius=int(22 * sc), fill=(255, 253, 240, 255), outline=(20, 22, 28, 255), width=max(3, int(6 * sc)))
                # Yellow footer bar
                fh = int(62 * sc)
                draw.rounded_rectangle([bx, by + ch_c - fh, bx + cw, by + ch_c], radius=int(20 * sc), fill=(250, 204, 21, 255), outline=(20, 22, 28, 255), width=max(3, int(5 * sc)))
                draw.text((bx + cw * 0.5, by + ch_c - fh * 0.5), str(it.get("label", "")).upper(), font=_font(int(26 * sc)), fill=(20, 24, 34, 255), anchor="mm")
                # Clean vector icon in card center
                icx, icy = bx + cw // 2, by + int((ch_c - fh) * 0.52)
                icon = str(it.get("icon", "firewood")).lower()
                if icon == "firewood":
                    for dy_w in (-18, 2, 22):
                        draw.rounded_rectangle([icx - int(62 * sc), icy + int(dy_w * sc), icx + int(62 * sc), icy + int((dy_w + 18) * sc)], radius=int(7 * sc), fill=(150, 96, 52, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
                elif icon == "coconut":
                    for ox_c, oy_c in ((-28, 12), (28, 12), (0, -24)):
                        r_c = int(30 * sc)
                        draw.ellipse([icx + int(ox_c * sc) - r_c, icy + int(oy_c * sc) - r_c, icx + int(ox_c * sc) + r_c, icy + int(oy_c * sc) + r_c], fill=(122, 74, 38, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
                elif icon == "fish":
                    draw.polygon([(icx + int(34 * sc), icy), (icx + int(72 * sc), icy - int(28 * sc)), (icx + int(72 * sc), icy + int(28 * sc))], fill=(56, 168, 224, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
                    draw.ellipse([icx - int(64 * sc), icy - int(32 * sc), icx + int(44 * sc), icy + int(32 * sc)], fill=(82, 196, 246, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
                    draw.ellipse([icx - int(38 * sc), icy - int(10 * sc), icx - int(24 * sc), icy + int(4 * sc)], fill=(255, 255, 255, 255), outline=(20, 22, 28, 255), width=2)
                elif icon == "knife":
                    draw.rounded_rectangle([icx - int(72 * sc), icy - int(18 * sc), icx - int(6 * sc), icy + int(18 * sc)], radius=int(8 * sc), fill=(196, 54, 46, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
                    draw.polygon([(icx - int(8 * sc), icy - int(16 * sc)), (icx + int(58 * sc), icy - int(16 * sc)), (icx + int(76 * sc), icy + int(4 * sc)), (icx + int(56 * sc), icy + int(16 * sc)), (icx - int(8 * sc), icy + int(16 * sc))], fill=(216, 224, 236, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
                else:
                    draw.rounded_rectangle([icx - int(56 * sc), icy - int(36 * sc), icx + int(56 * sc), icy + int(36 * sc)], radius=int(12 * sc), fill=(56, 130, 226, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))

        elif ctype == "wooden_board":
            # In-world wooden-framed leaderboard standing on two wooden posts (inspired by reference!)
            rows = comp.get("rows") or [
                {"rank": 1, "name": "1 PERSON (Solo)", "score": "92 pts", "highlight": True},
                {"rank": 2, "name": "100 PEOPLE (Crowd)", "score": "48 pts", "highlight": False},
            ]
            title_wb = str(comp.get("title", "LEADERBOARD")).upper()
            cx = float(comp.get("x", 0.34)) * out_w
            cy = float(comp.get("y", 0.48)) * out_h
            bw = int(float(comp.get("width", 0.40)) * out_w)
            row_h = int(68 * sc)
            bh = int(105 * sc) + len(rows) * (row_h + int(10 * sc))
            x0, y0 = int(cx - bw * 0.5), int(cy - bh * 0.5)
            # Two wooden support posts going down into the sand
            pw_p = int(22 * sc)
            for px_p in (x0 + int(bw * 0.22), x0 + int(bw * 0.78)):
                draw.rectangle([px_p - pw_p // 2, y0 + bh - 6, px_p + pw_p // 2, out_h], fill=(132, 86, 48, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
            # Wooden frame + cream board face
            pad = int(16 * sc)
            draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=int(18 * sc), fill=(166, 112, 62, 255), outline=(20, 22, 28, 255), width=max(3, int(6 * sc)))
            draw.rounded_rectangle([x0 + pad, y0 + pad, x0 + bw - pad, y0 + bh - pad], radius=int(10 * sc), fill=(255, 252, 238, 255), outline=(20, 22, 28, 255), width=max(2, int(4 * sc)))
            draw.text((cx, y0 + int(52 * sc)), title_wb, font=_font(int(40 * sc)), fill=(214, 42, 42, 255), anchor="mm")
            for idx_r, row in enumerate(rows[:6]):
                ry = y0 + int(92 * sc) + idx_r * (row_h + int(10 * sc))
                if row.get("highlight"):
                    draw.rectangle([x0 + pad + 4, ry, x0 + bw - pad - 4, ry + row_h], fill=(254, 215, 215, 255))
                draw.text((x0 + int(46 * sc), ry + row_h * 0.5), str(row.get("rank", idx_r + 1)), font=_font(int(34 * sc)), fill=(214, 42, 42, 255) if row.get("highlight") else (46, 56, 132, 255), anchor="lm")
                draw.text((x0 + int(105 * sc), ry + row_h * 0.5), str(row.get("name", "")).upper(), font=_font(int(30 * sc)), fill=(24, 28, 36, 255), anchor="lm")
                if row.get("score"):
                    draw.text((x0 + bw - int(36 * sc), ry + row_h * 0.5), str(row.get("score", "")), font=_font(int(30 * sc)), fill=(24, 28, 36, 255), anchor="rm")

    return layer if drew else None

