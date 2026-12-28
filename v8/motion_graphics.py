"""V8 Motion Graphics Engine: 38+ vector explainer graphics rendered cleanly with Pillow."""
from __future__ import annotations

import json as _json
import math
from typing import Any

from PIL import Image, ImageDraw, ImageFont

_MG_STATIC_CACHE: dict[tuple[Any, ...], Image.Image] = {}

MOTION_GRAPHIC_TYPES: tuple[str, ...] = (
    "pop_label", "kinetic_typography", "typewriter", "word_reveal",
    "character_reveal", "text_bounce", "text_slide", "text_scale",
    "text_rotation", "text_highlight", "underline_reveal",
    "handwriting_reveal", "stamp_effect", "thought_bubble", "speech_bubble",
    "lower_third", "chapter_title", "location_card", "time_card",
    "animated_counter", "animated_progress_bar", "animated_checklist",
    "animated_arrows", "animated_highlight", "animated_circle",
    "animated_diagram", "split_screen", "comparison_card", "before_after",
    "timeline_graphic", "gauge", "animated_bar_chart", "animated_line_chart",
    "animated_pie_chart", "animated_donut_chart", "network_diagram",
    "flow_diagram", "icon_reveal",
    "blueprint_grid", "data_card", "callout", "dimension_line",
    "corner_badge", "readout", "compare_bars", "timeline_meter", "glowing_title",
)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arialbd.ttf", "arial.ttf", "segoeui.ttf", "DejaVuSans-Bold.ttf"):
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


def _ease_out_back(u: float) -> float:
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)


def render_motion_graphics_layer(
    items: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
    *,
    char_centers: dict[str, tuple[float, float]] | None = None,
) -> Image.Image | None:
    """Render toàn bộ motion_graphics[] đang hoạt động tại local_t."""
    active = [m for m in (items or []) if isinstance(m, dict) and bool(m.get("enabled", True))]
    if not active:
        return None

    # Cache static MG layers once all visible items finish their intro animation (u >= 1.0)
    visible_items: list[dict[str, Any]] = []
    all_settled = True
    for mg in active:
        mtype = str(mg.get("type", "pop_label")).strip().lower()
        if mtype not in MOTION_GRAPHIC_TYPES:
            continue
        t0 = float(mg.get("start_t", 0.0))
        t1 = float(mg.get("end_t", (t0 + float(mg["duration"])) if mg.get("duration") is not None else scene_dur))
        if t0 <= local_t <= t1:
            visible_items.append(mg)
            dur = max(0.05, float(mg.get("anim_duration", min(0.7, t1 - t0))))
            if local_t < t0 + dur or mtype in ("animated_counter", "animated_progress_bar", "gauge", "data_card", "timeline_meter", "compare_bars", "glowing_title"):
                all_settled = False
    if not visible_items:
        return None
    mg_cache_key: tuple[Any, ...] | None = None
    if all_settled:
        mg_cache_key = (out_w, out_h, _json.dumps(visible_items, sort_keys=True, default=str))
        if mg_cache_key in _MG_STATIC_CACHE:
            return _MG_STATIC_CACHE[mg_cache_key]

    layer = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    drew_any = False

    for mg in active:
        mtype = str(mg.get("type", "pop_label")).strip().lower()
        if mtype not in MOTION_GRAPHIC_TYPES:
            continue
        t0 = float(mg.get("start_t", 0.0))
        t1 = float(mg.get("end_t", (t0 + float(mg["duration"])) if mg.get("duration") is not None else scene_dur))
        if local_t < t0 or local_t > t1:
            continue
        span_dur = max(0.05, t1 - t0)
        prog_u = max(0.0, min(1.0, (local_t - t0) / span_dur))
        prog_ease = prog_u * prog_u * (3.0 - 2.0 * prog_u)
        dur = max(0.05, float(mg.get("anim_duration", min(0.7, span_dur))))
        u = max(0.0, min(1.0, (local_t - t0) / dur))
        ease_u = u * u * (3.0 - 2.0 * u)

        px = float(mg.get("x", 0.5)) * out_w
        py = float(mg.get("y", 0.25)) * out_h
        tid = mg.get("target_id")
        if tid and char_centers and str(tid) in char_centers:
            hx, hy = char_centers[str(tid)]
            px = max(out_w * 0.12, min(out_w * 0.88, hx + float(mg.get("offset_x", 0.08)) * out_w))
            py = max(out_h * 0.10, min(out_h * 0.82, hy + float(mg.get("offset_y", -0.14)) * out_h))
        col = _rgb(mg.get("color"), (255, 255, 255))
        accent = _rgb(mg.get("accent_color"), (59, 130, 246))
        bg_col = _rgb(mg.get("bg_color"), (18, 24, 38))
        text = str(mg.get("text", mg.get("title", "KEY INSIGHT")))
        sub = str(mg.get("subtitle", ""))
        fsize = int(round(float(mg.get("font_size", 36)) * (out_h / 1080.0)))
        fnt = _font(fsize)
        sfnt = _font(max(14, int(fsize * 0.62)))
        alpha = int(245 * min(1.0, u * 3.0))
        drew_any = True

        if mtype in ("pop_label", "text_scale", "text_bounce", "stamp_effect"):
            sc = _ease_out_back(u) if mtype in ("pop_label", "text_bounce") else (1.4 - 0.4 * ease_u if mtype == "stamp_effect" else ease_u)
            sc = max(0.1, min(1.6, sc))
            bw = max(140, len(text) * fsize * 0.62 + 44) * sc
            bh = (fsize + 28) * sc
            draw.rounded_rectangle([px - bw * 0.5, py - bh * 0.5, px + bw * 0.5, py + bh * 0.5], radius=14, fill=(*bg_col, int(215 * min(1.0, u * 2.5))), outline=(*accent, alpha), width=3)
            draw.text((px, py), text, fill=(*col, alpha), font=_font(int(fsize * sc)), anchor="mm")

        elif mtype in ("kinetic_typography", "text_slide", "text_rotation", "text_highlight", "underline_reveal", "handwriting_reveal"):
            ox = (1.0 - ease_u) * -90.0 if mtype == "text_slide" else 0.0
            if mtype == "text_highlight":
                tw = len(text) * fsize * 0.56 * ease_u
                draw.rectangle([px - tw * 0.5, py - fsize * 0.55, px + tw * 0.5, py + fsize * 0.55], fill=(*accent, 140))
            draw.text((px + ox, py), text, fill=(*col, alpha), font=fnt, anchor="mm")
            if mtype in ("underline_reveal", "handwriting_reveal"):
                uw = max(80, len(text) * fsize * 0.54) * ease_u
                draw.line([(px - uw * 0.5, py + fsize * 0.65), (px + uw * 0.5, py + fsize * 0.65)], fill=(*accent, alpha), width=5)

        elif mtype in ("typewriter", "character_reveal", "word_reveal"):
            if mtype == "word_reveal":
                words = text.split()
                k = max(1, int(round(len(words) * ease_u)))
                shown = " ".join(words[:k])
            else:
                k = max(1, int(round(len(text) * ease_u)))
                shown = text[:k]
            draw.text((px, py), shown, fill=(*col, 245), font=fnt, anchor="mm")

        elif mtype in ("lower_third", "chapter_title", "location_card", "time_card"):
            bw = out_w * (0.42 if mtype == "chapter_title" else 0.34) * min(1.0, ease_u * 1.4)
            bh = out_h * (0.14 if mtype == "chapter_title" else 0.10)
            x0 = px - bw * 0.5 if mtype == "chapter_title" else px
            y0 = py - bh * 0.5
            draw.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=12, fill=(*bg_col, 225))
            draw.rectangle([x0, y0, x0 + 10, y0 + bh], fill=(*accent, 255))
            draw.text((x0 + 26, y0 + bh * 0.35), text, fill=(*col, 255), font=fnt, anchor="lm")
            if sub:
                draw.text((x0 + 26, y0 + bh * 0.74), sub, fill=(200, 212, 230, 235), font=sfnt, anchor="lm")

        elif mtype in ("thought_bubble", "speech_bubble"):
            bw = max(180, len(text) * fsize * 0.56 + 44)
            bh = fsize + 36
            draw.rounded_rectangle([px - bw * 0.5, py - bh * 0.5, px + bw * 0.5, py + bh * 0.5], radius=22, fill=(255, 255, 255, alpha), outline=(40, 48, 65, alpha), width=3)
            if mtype == "thought_bubble":
                draw.ellipse([px - 18, py + bh * 0.5 + 6, px - 2, py + bh * 0.5 + 22], fill=(255, 255, 255, alpha), outline=(40, 48, 65, alpha), width=2)
            else:
                draw.polygon([(px - 12, py + bh * 0.5), (px + 12, py + bh * 0.5), (px - 4, py + bh * 0.5 + 22)], fill=(255, 255, 255, alpha))
            draw.text((px, py), text, fill=(25, 30, 40, alpha), font=fnt, anchor="mm")

        elif mtype == "animated_counter":
            v0 = float(mg.get("from_value", 0))
            v1 = float(mg.get("to_value", 100))
            suffix = str(mg.get("suffix", "%"))
            cur_v = v0 + (v1 - v0) * ease_u
            draw.text((px, py), f"{cur_v:,.0f}{suffix}", fill=(*accent, 255), font=_font(int(fsize * 1.4)), anchor="mm")
            if sub:
                draw.text((px, py + fsize * 0.9), sub, fill=(*col, 230), font=sfnt, anchor="mm")

        elif mtype == "animated_progress_bar":
            bw = float(mg.get("width", 0.36)) * out_w
            bh = float(mg.get("height", 0.032)) * out_h
            raw_v = float(mg.get("value", 0.8))
            target_v = max(0.0, min(1.0, raw_v / 100.0 if raw_v > 1.0 else raw_v))
            val = target_v * ease_u
            lbl = str(mg.get("label", mg.get("text", "")) or "").strip()
            if lbl:
                draw.text((px - bw * 0.5, py - bh * 0.5 - 14), lbl, fill=(*col, 240), font=sfnt, anchor="lb")
                draw.text((px + bw * 0.5, py - bh * 0.5 - 14), f"{int(round(val * 100))}%", fill=(*accent, 255), font=sfnt, anchor="rb")
            draw.rounded_rectangle([px - bw * 0.5, py - bh * 0.5, px + bw * 0.5, py + bh * 0.5], radius=int(bh * 0.5), fill=(40, 48, 66, 220))
            if val > 0.005:
                draw.rounded_rectangle([px - bw * 0.5, py - bh * 0.5, px - bw * 0.5 + max(bh, bw * val), py + bh * 0.5], radius=int(bh * 0.5), fill=(*accent, 255))

        elif mtype == "gauge":
            rad = float(mg.get("radius", 0.11)) * out_h
            val = max(0.0, min(1.0, float(mg.get("value", 0.75)))) * ease_u
            draw.arc([px - rad, py - rad, px + rad, py + rad], start=150, end=390, fill=(55, 65, 85, 210), width=16)
            draw.arc([px - rad, py - rad, px + rad, py + rad], start=150, end=150 + int(240 * val), fill=(*accent, 255), width=16)
            draw.text((px, py), f"{int(val * 100)}%", fill=(*col, 255), font=fnt, anchor="mm")

        elif mtype == "animated_checklist":
            items_list = mg.get("items", ["Item 1", "Item 2", "Item 3"])
            bg_c = mg.get("bg_color") or mg.get("card_bg")
            if bg_c:
                bg_rgb = _rgb(bg_c, (30, 41, 59))
                card_h = len(items_list) * (fsize + 18) + 28
                draw.rounded_rectangle([px - 150, py - 26, px + 180, py - 26 + card_h], radius=12, fill=(*bg_rgb, 235), outline=(59, 130, 246, 180), width=2)
            for idx_i, lbl in enumerate(items_list):
                iu = max(0.0, min(1.0, ease_u * len(items_list) - idx_i))
                iy = py + idx_i * (fsize + 18)
                draw.rounded_rectangle([px - 120, iy - 12, px - 96, iy + 12], radius=4, outline=(*accent, 255), width=3)
                if iu > 0.3:
                    draw.line([(px - 115, iy), (px - 108, iy + 7), (px - 99, iy - 7)], fill=(72, 220, 140, 255), width=3)
                draw.text((px - 84, iy), str(lbl), fill=(*col, int(245 * min(1.0, iu + 0.2))), font=sfnt, anchor="lm")

        elif mtype in ("animated_arrows", "animated_highlight", "animated_circle", "icon_reveal"):
            rad = float(mg.get("radius", 0.09)) * out_h
            if mtype == "animated_arrows":
                x2 = px + (float(mg.get("dx", 0.12)) * out_w) * ease_u
                y2 = py + (float(mg.get("dy", 0.0)) * out_h) * ease_u
                draw.line([(px, py), (x2, y2)], fill=(*accent, 255), width=6)
                draw.polygon([(x2, y2), (x2 - 18, y2 - 10), (x2 - 18, y2 + 10)], fill=(*accent, 255))
            elif mtype == "animated_circle":
                draw.arc([px - rad, py - rad, px + rad, py + rad], start=-90, end=-90 + int(360 * ease_u), fill=(*accent, 255), width=6)
            else:
                draw.rounded_rectangle([px - rad, py - rad * 0.6, px + rad, py + rad * 0.6], radius=14, outline=(*accent, alpha), width=5)

        elif mtype in ("split_screen", "comparison_card", "before_after"):
            left_lbl = str(mg.get("left_label", "BEFORE"))
            right_lbl = str(mg.get("right_label", "AFTER"))
            x_split = int(px * ease_u + (out_w * 0.5) * (1.0 - ease_u)) if mtype == "before_after" else int(out_w * 0.5)
            draw.line([(x_split, 0), (x_split, out_h)], fill=(*accent, 240), width=5)
            draw.rounded_rectangle([x_split - 180, 42, x_split - 24, 92], radius=10, fill=(*bg_col, 220))
            draw.rounded_rectangle([x_split + 24, 42, x_split + 180, 92], radius=10, fill=(*accent, 220))
            draw.text((x_split - 102, 67), left_lbl, fill=(255, 255, 255, 255), font=sfnt, anchor="mm")
            draw.text((x_split + 102, 67), right_lbl, fill=(255, 255, 255, 255), font=sfnt, anchor="mm")

        elif mtype in ("animated_bar_chart", "animated_line_chart"):
            vals = [float(v) for v in mg.get("values", [0.4, 0.75, 0.55, 0.92])]
            cw = float(mg.get("width", 0.34)) * out_w
            ch = float(mg.get("height", 0.24)) * out_h
            x0, y0 = px - cw * 0.5, py + ch * 0.5
            draw.line([(x0, y0), (x0 + cw, y0)], fill=(200, 210, 230, 230), width=3)
            step = cw / max(1, len(vals))
            pts = []
            for idx_v, v in enumerate(vals):
                bh_v = ch * max(0.05, min(1.0, v)) * ease_u
                bx = x0 + step * (idx_v + 0.5)
                if mtype == "animated_bar_chart":
                    draw.rounded_rectangle([bx - step * 0.32, y0 - bh_v, bx + step * 0.32, y0], radius=6, fill=(*accent, 235))
                else:
                    pts.append((bx, y0 - bh_v))
            if mtype == "animated_line_chart" and len(pts) >= 2:
                draw.line(pts, fill=(*accent, 255), width=5)
                for p in pts:
                    draw.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], fill=(255, 255, 255, 255), outline=(*accent, 255), width=3)

        elif mtype in ("animated_pie_chart", "animated_donut_chart"):
            vals = [max(0.01, float(v)) for v in mg.get("values", [35, 40, 25])]
            tot = sum(vals)
            rad = float(mg.get("radius", 0.13)) * out_h
            cols = [(59, 130, 246), (16, 185, 129), (245, 158, 11), (239, 68, 68)]
            ang = -90.0
            for idx_v, v in enumerate(vals):
                sweep = (v / tot) * 360.0 * ease_u
                draw.pieslice([px - rad, py - rad, px + rad, py + rad], start=ang, end=ang + sweep, fill=(*cols[idx_v % len(cols)], 240))
                ang += sweep
            if mtype == "animated_donut_chart":
                ir = rad * 0.52
                draw.ellipse([px - ir, py - ir, px + ir, py + ir], fill=(*bg_col, 255))

        elif mtype in ("timeline_graphic", "animated_diagram", "network_diagram", "flow_diagram"):
            nodes = mg.get("nodes", ["Trigger", "Cue", "Reward"])
            cw = float(mg.get("width", 0.44)) * out_w
            x0 = px - cw * 0.5
            step = cw / max(1, len(nodes) - 1) if len(nodes) > 1 else 0.0
            for idx_n, lbl in enumerate(nodes):
                nx = x0 + step * idx_n
                ny = py + (math.sin(idx_n * 1.4) * 35 if mtype == "network_diagram" else 0.0)
                if idx_n > 0:
                    px_prev = x0 + step * (idx_n - 1)
                    py_prev = py + (math.sin((idx_n - 1) * 1.4) * 35 if mtype == "network_diagram" else 0.0)
                    draw.line([(px_prev, py_prev), (px_prev + (nx - px_prev) * ease_u, py_prev + (ny - py_prev) * ease_u)], fill=(*accent, 230), width=4)
                draw.rounded_rectangle([nx - 56, ny - 26, nx + 56, ny + 26], radius=10, fill=(*bg_col, 235), outline=(*accent, 255), width=3)
                draw.text((nx, ny), str(lbl), fill=(*col, 255), font=sfnt, anchor="mm")

        elif mtype == "blueprint_grid":
            # Nền lưới khoa học Blueprint (giữ sáng rõ các SVG/nhân vật ở lớp dưới, phủ lưới kỹ thuật mảnh)
            bp_bg = _rgb(mg.get("bg_color"), (11, 19, 36))
            bp_line = _rgb(mg.get("grid_color"), (143, 184, 232))
            grid_px = max(24, int(round(float(mg.get("step", mg.get("grid_size", 60))) * (out_h / 1080.0))))
            op_mul = float(mg.get("opacity", 1.0))
            bg_a = int(round(float(mg.get("bg_opacity", 0.16)) * op_mul * 255))
            if bg_a > 4:
                draw.rectangle([0, 0, out_w, out_h], fill=(*bp_bg, bg_a))
            line_a = int(round(float(mg.get("grid_opacity", 0.17)) * op_mul * 255))
            for gx in range(0, out_w + 1, grid_px):
                draw.line([(gx, 0), (gx, out_h)], fill=(*bp_line, line_a), width=1)
            for gy in range(0, out_h + 1, grid_px):
                draw.line([(0, gy), (out_w, gy)], fill=(*bp_line, line_a), width=1)

        elif mtype == "data_card":
            # Thẻ số liệu lớn có counter chạy trực tiếp + đường cong tăng trưởng phát sáng
            cw = float(mg.get("width", 0.34)) * out_w
            ch = float(mg.get("height", 0.28)) * out_h
            cx0, cy0 = px - cw * 0.5, py - ch * 0.5
            dc_acc = _rgb(mg.get("accent") or mg.get("accent_color") or mg.get("color"), (76, 201, 240))
            card_scale = max(0.58, min(1.15, cw / (out_w * 0.42)))
            title_txt = str(mg.get("title") or text).strip()
            draw.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + ch], radius=max(14, int(22 * card_scale)), fill=(16, 26, 46, int(238 * min(1.0, u * 3.0))), outline=(*dc_acc, 115), width=2)
            raw_shape = mg.get("shape", 1.5)
            shape_map = {"bolt": 0.65, "fast": 0.65, "clock": 1.0, "linear": 1.0, "circle": 1.35, "exp": 1.8}
            if isinstance(raw_shape, str):
                s_key = raw_shape.strip().lower()
                shape_p = shape_map.get(s_key, 1.4)
            else:
                s_key = ""
                shape_p = max(0.3, float(raw_shape))
            ix_b = cx0 + cw * 0.07
            iy_b = cy0 + ch * 0.19
            ir_b = max(9, int(13 * card_scale))
            draw.ellipse([ix_b - ir_b, iy_b - ir_b, ix_b + ir_b, iy_b + ir_b], fill=(*dc_acc, 48), outline=(*dc_acc, 210), width=2)
            if s_key == "bolt":
                draw.polygon([(ix_b + 2, iy_b - ir_b * 0.65), (ix_b - ir_b * 0.45, iy_b + 1), (ix_b + 1, iy_b + 1), (ix_b - 2, iy_b + ir_b * 0.65), (ix_b + ir_b * 0.45, iy_b - 1), (ix_b - 1, iy_b - 1)], fill=(*dc_acc, 255))
            elif s_key == "clock":
                draw.line([(ix_b, iy_b), (ix_b, iy_b - ir_b * 0.55)], fill=(*dc_acc, 255), width=2)
                draw.line([(ix_b, iy_b), (ix_b + ir_b * 0.45, iy_b + 2)], fill=(*dc_acc, 255), width=2)
            else:
                draw.ellipse([ix_b - 4, iy_b - 4, ix_b + 4, iy_b + 4], fill=(*dc_acc, 255))
            tx_l = ix_b + ir_b + 10
            draw.text((tx_l, cy0 + ch * 0.18), title_txt, fill=(195, 214, 242, alpha), font=_font(max(15, int(fsize * 0.78 * card_scale))), anchor="lm")
            if sub:
                draw.text((cx0 + cw * 0.06, cy0 + ch * 0.34), sub, fill=(125, 148, 184, alpha), font=_font(max(13, int(fsize * 0.56 * card_scale))), anchor="lm")
            for gi in range(3):
                gy_l = cy0 + ch * (0.48 + gi * 0.16)
                draw.line([(cx0 + cw * 0.06, gy_l), (cx0 + cw * 0.94, gy_l)], fill=(159, 182, 216, 26), width=1)
            v0 = float(mg.get("from_value", 0.0))
            v1 = float(mg.get("to_value", 100.0))
            unit_s = str(mg.get("unit", mg.get("suffix", "")))
            default_dec = 0 if ( float(v0).is_integer() and float(v1).is_integer() ) else 1
            dec = int(mg.get("decimals", default_dec))
            cur_v = v0 + (v1 - v0) * prog_ease
            val_txt = f"{cur_v:.{dec}f}{unit_s}"
            vx_r = cx0 + cw * 0.93
            vy_r = cy0 + ch * 0.21
            draw.text((vx_r, vy_r), val_txt, fill=(*dc_acc, 255), font=_font(max(20, int(fsize * 1.28 * card_scale))), anchor="rm")
            gx0, gx1 = cx0 + cw * 0.08, cx0 + cw * 0.92
            gy0, gy1 = cy0 + ch * 0.86, cy0 + ch * 0.48
            curve_pts = []
            steps_c = max(6, int(60 * max(0.05, prog_ease)))
            for si in range(steps_c + 1):
                uu = si / 60.0
                if uu > max(0.04, prog_ease):
                    break
                curve_pts.append((gx0 + (gx1 - gx0) * uu, gy0 + (gy1 - gy0) * (uu ** shape_p)))
            if len(curve_pts) >= 2:
                draw.line(curve_pts, fill=(*dc_acc, 245), width=max(3, int(5 * card_scale)))
                tx_tip, ty_tip = curve_pts[-1]
                draw.ellipse([tx_tip - 11, ty_tip - 11, tx_tip + 11, ty_tip + 11], fill=(*dc_acc, 85))
                draw.ellipse([tx_tip - 5, ty_tip - 5, tx_tip + 5, ty_tip + 5], fill=(255, 255, 255, 255))

        elif mtype == "callout":
            # Nhãn chú thích có chấm mục tiêu và đường gấp khúc kỹ thuật (leader-line callout)
            at_pt = mg.get("at") or [mg.get("x1", 0.45), mg.get("y1", 0.52)]
            to_pt = mg.get("to") or [mg.get("x", 0.62), mg.get("y", 0.34)]
            ax = float(at_pt[0]) * out_w if abs(float(at_pt[0])) <= 1.5 else float(at_pt[0])
            ay = float(at_pt[1]) * out_h if abs(float(at_pt[1])) <= 1.5 else float(at_pt[1])
            tx = float(to_pt[0]) * out_w if abs(float(to_pt[0])) <= 1.5 else float(to_pt[0])
            ty = float(to_pt[1]) * out_h if abs(float(to_pt[1])) <= 1.5 else float(to_pt[1])
            knee_x = ax + (tx - ax) * 0.65
            ex = ax + (knee_x - ax) * min(1.0, ease_u * 1.4)
            ey = ay + (ty - ay) * min(1.0, ease_u * 1.4)
            c_col = _rgb(mg.get("color") or mg.get("accent"), (255, 241, 220))
            draw.ellipse([ax - 9, ay - 9, ax + 9, ay + 9], outline=(*c_col, int(alpha * 0.55)), width=2)
            draw.ellipse([ax - 5, ay - 5, ax + 5, ay + 5], fill=(*c_col, alpha))
            draw.line([(ax, ay), (ex, ey)], fill=(*c_col, int(alpha * 0.9)), width=3)
            if ease_u > 0.5:
                seg2 = min(1.0, (ease_u - 0.5) / 0.5)
                hx_end = knee_x + (tx - knee_x) * seg2
                draw.line([(knee_x, ty), (hx_end, ty)], fill=(*c_col, int(alpha * 0.9)), width=3)
            if ease_u > 0.55:
                ta = int(255 * min(1.0, (ease_u - 0.55) / 0.45))
                cfnt = _font(max(17, int(fsize * 0.76)))
                off = 12 if tx >= ax else -12
                anc = "lm" if tx >= ax else "rm"
                bb = draw.textbbox((tx + off, ty), text, font=cfnt, anchor=anc)
                draw.rounded_rectangle([bb[0] - 10, bb[1] - 6, bb[2] + 10, bb[3] + 6], radius=8, fill=(14, 23, 40, int(ta * 0.85)), outline=(*c_col, int(ta * 0.65)), width=1)
                draw.text((tx + off, ty), text, fill=(*c_col, ta), font=cfnt, anchor=anc)

        elif mtype == "dimension_line":
            # Đường đo kích thước / khoảng cách có vạch chặn 2 đầu + mũi tên
            x1_d = float(mg.get("x1", 0.32)) * out_w
            y1_d = float(mg.get("y1", 0.65)) * out_h
            x2_d = float(mg.get("x2", 0.68)) * out_w
            y2_d = float(mg.get("y2", 0.65)) * out_h
            ex_d = x1_d + (x2_d - x1_d) * ease_u
            ey_d = y1_d + (y2_d - y1_d) * ease_u
            d_col = _rgb(mg.get("color") or mg.get("accent"), (255, 212, 126))
            draw.line([(x1_d, y1_d), (ex_d, ey_d)], fill=(*d_col, alpha), width=3)
            ang = math.atan2(y2_d - y1_d, x2_d - x1_d)
            nx_p, ny_p = -math.sin(ang) * 10.0, math.cos(ang) * 10.0
            for px_t, py_t in ((x1_d, y1_d), (ex_d, ey_d)):
                draw.line([(px_t - nx_p, py_t - ny_p), (px_t + nx_p, py_t + ny_p)], fill=(*d_col, alpha), width=3)
            for px_a, py_a, a_dir in ((x1_d, y1_d, ang + math.pi), (ex_d, ey_d, ang)):
                draw.polygon([
                    (px_a, py_a),
                    (px_a - math.cos(a_dir - 0.42) * 13, py_a - math.sin(a_dir - 0.42) * 13),
                    (px_a - math.cos(a_dir + 0.42) * 13, py_a - math.sin(a_dir + 0.42) * 13),
                ], fill=(*d_col, alpha))
            if ease_u > 0.45:
                dfnt = _font(max(16, int(fsize * 0.75)))
                mx_d, my_d = (x1_d + x2_d) * 0.5, (y1_d + y2_d) * 0.5 - 20
                bb = draw.textbbox((mx_d, my_d), text, font=dfnt, anchor="mm")
                draw.rounded_rectangle([bb[0] - 8, bb[1] - 4, bb[2] + 8, bb[3] + 4], radius=6, fill=(12, 20, 36, int(alpha * 0.85)))
                draw.text((mx_d, my_d), text, fill=(*d_col, alpha), font=dfnt, anchor="mm")

        elif mtype == "corner_badge":
            # Huy hiệu góc màn hình ("SLOW-MO 100x", "NGÀY 3") tự co giãn vừa khít độ dài chữ
            bx = float(mg.get("x", 0.89)) * out_w
            by = float(mg.get("y", 0.11)) * out_h
            b_col = _rgb(mg.get("accent") or mg.get("color"), (255, 212, 126))
            bfnt = _font(max(17, int(fsize * 0.82)))
            bb = draw.textbbox((0, 0), text, font=bfnt)
            tw_b, th_b = bb[2] - bb[0], bb[3] - bb[1]
            pad_x, pad_y = 20, 11
            half_w = tw_b * 0.5 + pad_x
            half_h = th_b * 0.5 + pad_y
            bx = max(half_w + 18, min(out_w - half_w - 18, bx))
            draw.rounded_rectangle([bx - half_w, by - half_h, bx + half_w, by + half_h], radius=12, fill=(16, 24, 42, int(210 * ease_u)), outline=(*b_col, int(215 * ease_u)), width=2)
            draw.text((bx, by), text, fill=(*b_col, alpha), font=bfnt, anchor="mm")

        elif mtype == "readout":
            # Hộp đồng hồ số kỹ thuật ("XUNG THẦN KINH: 120 m/s")
            lbl_r = str(mg.get("label", "CHỈ SỐ")).strip()
            if "value" in mg and mg.get("value") is not None:
                val_r = str(mg.get("value")).strip()
            elif "to_value" in mg or "from_value" in mg:
                rv0 = float(mg.get("from_value", 0.0))
                rv1 = float(mg.get("to_value", 100.0))
                runit = str(mg.get("unit", mg.get("suffix", "")))
                rdec = int(mg.get("decimals", 0 if (rv0.is_integer() and rv1.is_integer()) else 1))
                val_r = f"{(rv0 + (rv1 - rv0) * prog_ease):.{rdec}f}{runit}"
            else:
                val_r = text
            v_col = _rgb(mg.get("accent") or mg.get("color"), (76, 201, 240))
            lfnt = _font(max(14, int(fsize * 0.58)))
            vfnt = _font(max(18, int(fsize * 0.92)))
            b1 = draw.textbbox((0, 0), lbl_r, font=lfnt)
            b2 = draw.textbbox((0, 0), val_r, font=vfnt)
            w_box = (b1[2] - b1[0]) + (b2[2] - b2[0]) + 46
            h_box = max(b1[3] - b1[1], b2[3] - b2[1]) + 22
            rx0 = max(18.0, px - w_box * 0.5)
            ry0 = py - h_box * 0.5
            draw.rounded_rectangle([rx0, ry0, rx0 + w_box, ry0 + h_box], radius=10, fill=(14, 22, 38, int(210 * ease_u)), outline=(*v_col, int(175 * ease_u)), width=2)
            draw.text((rx0 + 16, py), lbl_r, fill=(205, 220, 242, int(alpha * 0.9)), font=lfnt, anchor="lm")
            draw.text((rx0 + w_box - 16, py), val_r, fill=(*v_col, alpha), font=vfnt, anchor="rm")

        elif mtype == "compare_bars":
            # Bảng thanh ngang so sánh nhiều đối tượng có nhãn + giá trị
            rows = [r for r in (mg.get("rows") or [{"label": "THỰC TẾ", "value": 32}, {"label": "CẢM NHẬN", "value": 90}]) if isinstance(r, dict)]
            bw_c = float(mg.get("width", 0.36)) * out_w
            unit_cb = str(mg.get("unit", ""))
            raw_vals = [float(r.get("value", r.get("v", 0.5))) for r in rows] or [1.0]
            max_v = float(mg.get("max_value") or (max(raw_vals) if max(raw_vals) > 1.0 else 1.0))
            max_v = max(1e-6, max_v)
            bar_def_col = _rgb(mg.get("accent") or mg.get("accent_color"), (76, 201, 240))
            row_step = max(46, int(fsize * 1.45))
            total_h = len(rows) * row_step + 24
            x_left = px - bw_c * 0.5
            y_top = py - total_h * 0.5
            draw.rounded_rectangle([x_left - 18, y_top - 14, x_left + bw_c + 18, y_top + total_h], radius=16, fill=(14, 23, 40, int(220 * ease_u)), outline=(143, 184, 232, 70), width=2)
            lbl_fnt = _font(max(15, int(fsize * 0.64)))
            for idx_r, r_it in enumerate(rows):
                ru = max(0.0, min(1.0, (prog_u * 1.35) - idx_r * 0.20))
                re = ru * ru * (3.0 - 2.0 * ru)
                ry_c = y_top + 16 + idx_r * row_step
                r_lbl = str(r_it.get("label", f"MỤC {idx_r + 1}"))
                raw_rv = float(r_it.get("value", r_it.get("v", 0.5)))
                rv = max(0.03, min(1.0, raw_rv / max_v))
                rc = _rgb(r_it.get("color"), bar_def_col if idx_r == 0 else (255, 111, 97))
                val_disp = f"{int(round(raw_rv * re))}{unit_cb}" if raw_rv > 1.0 else f"{int(round(raw_rv * 100 * re))}%"
                draw.text((x_left, ry_c), r_lbl, fill=(224, 236, 252, alpha), font=lbl_fnt, anchor="lm")
                draw.text((x_left + bw_c, ry_c), val_disp, fill=(*rc, alpha), font=lbl_fnt, anchor="rm")
                by_bar = ry_c + 18
                draw.rounded_rectangle([x_left, by_bar - 7, x_left + bw_c, by_bar + 7], radius=7, fill=(*rc, 42))
                draw.rounded_rectangle([x_left, by_bar - 7, x_left + max(14.0, bw_c * rv * re), by_bar + 7], radius=7, fill=(*rc, 245))

        elif mtype == "timeline_meter":
            # Thước vạch thời gian / tiến trình có hỗ trợ cả số lượng vạch lẫn mảng mốc chữ ticks: ["0ms", ...]
            mw = float(mg.get("width", 0.72)) * out_w
            raw_ticks = mg.get("ticks", 36)
            if isinstance(raw_ticks, (list, tuple)):
                tick_labels = [str(x) for x in raw_ticks]
                n_ticks = max(12, (len(tick_labels) - 1) * 10) if len(tick_labels) > 1 else 30
            else:
                tick_labels = []
                n_ticks = max(10, int(raw_ticks))
            m_col = _rgb(mg.get("accent") or mg.get("color"), (76, 201, 240))
            mx0 = px - mw * 0.5
            lbl_m = str(mg.get("label", "")).strip()
            if lbl_m:
                draw.text((mx0, py - 34), lbl_m, fill=(*m_col, alpha), font=_font(max(16, int(fsize * 0.68))), anchor="lm")
            draw.rounded_rectangle([mx0, py - 18, mx0 + mw, py + 18], radius=10, fill=(14, 23, 40, int(215 * ease_u)), outline=(*m_col, 75), width=2)
            cur_prog = float(mg.get("progress", prog_u))
            lit_ticks = cur_prog * n_ticks
            for ti in range(n_ticks + 1):
                big = (ti % 10 == 0) if tick_labels else (ti % 5 == 0)
                tx_i = mx0 + 20 + ((mw - 40) * ti) / n_ticks
                th_i = 12 if big else 6
                on = lit_ticks >= ti
                draw.line([(tx_i, py - th_i), (tx_i, py + th_i)], fill=(*m_col, 245 if on else 68), width=3 if big else 2)
            cx_play = mx0 + 20 + (mw - 40) * max(0.0, min(1.0, cur_prog))
            draw.ellipse([cx_play - 8, py - 8, cx_play + 8, py + 8], fill=(255, 255, 255, alpha), outline=(*m_col, alpha), width=3)
            if tick_labels:
                tfnt = _font(max(14, int(fsize * 0.56)))
                denom = max(1, len(tick_labels) - 1)
                for li, t_str in enumerate(tick_labels):
                    lx_i = mx0 + 20 + ((mw - 40) * li) / denom
                    anc_l = "lm" if li == 0 else ("rm" if li == denom else "mm")
                    draw.text((lx_i, py + 30), t_str, fill=(205, 222, 245, int(alpha * 0.9)), font=tfnt, anchor=anc_l)

        elif mtype == "glowing_title":
            # Tiêu đề điện ảnh phát sáng ấm nhiều dòng + dòng phụ phân cách
            lines_t = mg.get("lines") or [ln for ln in text.split("\n") if ln.strip()] or [text]
            gold_c = _rgb(mg.get("accent") or mg.get("color"), (255, 212, 126))
            cream_c = (255, 241, 220)
            sub_c = _rgb(mg.get("subtitle_color") or mg.get("accent_color"), (225, 232, 246))
            sc_t = 0.96 + 0.04 * prog_ease
            yy_cur = py - (len(lines_t) - 1) * fsize * 0.65
            for idx_l, ln_str in enumerate(lines_t):
                is_big = (idx_l == len(lines_t) - 1)
                sz_l = int(fsize * (1.48 if is_big else 0.98) * sc_t)
                c_l = gold_c if is_big else cream_c
                f_l = _font(sz_l)
                for dx_g, dy_g in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    draw.text((px + dx_g, yy_cur + dy_g), str(ln_str), fill=(*gold_c, int(alpha * 0.28)), font=f_l, anchor="mm")
                draw.text((px, yy_cur), str(ln_str), fill=(*c_l, alpha), font=f_l, anchor="mm")
                yy_cur += sz_l * 0.88
            if sub:
                draw.line([(px - out_w * 0.16, yy_cur - 4), (px + out_w * 0.16, yy_cur - 4)], fill=(*gold_c, int(alpha * 0.45)), width=2)
                sub_px = max(int(round(28 * (out_h / 1080.0))), int(fsize * 0.68))
                draw.text((px, yy_cur + fsize * 0.56), sub, fill=(*sub_c, int(alpha * 0.94)), font=_font(sub_px), anchor="mm")

    if not drew_any:
        return None
    if mg_cache_key is not None:
        if len(_MG_STATIC_CACHE) > 64:
            _MG_STATIC_CACHE.clear()
        _MG_STATIC_CACHE[mg_cache_key] = layer
    return layer

