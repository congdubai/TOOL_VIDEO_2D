"""Hệ thống vẽ đồ họa vector 2D tổng quát & Motion Graphics / Charts / Text cho V4."""

from __future__ import annotations

import math
from typing import Any

import cairo
from PIL import Image, ImageDraw

import style as style_lib
import subtitles
from v4.svg_renderer import _trace_svg_path, parse_color, render_svg_to_pil

SUPPORTED_OBJECT_TYPES: tuple[str, ...] = (
    "rect",
    "rounded_rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "triangle",
    "arc",
    "bezier",
    "quadratic_bezier",
    "path",
    "svg",
    "text",
    "arrow",
    "flow_particles",
    "highlight_circle",
    "progress_bar",
    "counter",
    "info_card",
    "bar_chart",
    "line_chart",
    "pie_chart",
    "donut_chart",
    "group",
    "prop",
    "vector_prop",
    "ai_prop",
    "image_layer",
    "occlusion_mask",
)

_IMAGE_LAYER_CACHE: dict[str, Image.Image] = {}


def to_px(val: float, span: int) -> float:
    """Chuyển tọa độ chuẩn hóa [0..1] sang pixel (nếu |val| <= 1.5 thì nhân span)."""
    if -1.5 <= val <= 1.5:
        return val * span
    return val


def _apply_fill_stroke(
    ctx: cairo.Context,
    obj: dict[str, Any],
    palette: dict[str, tuple[int, int, int]],
    opacity: float,
    default_fill: str | None = "theme:accent_cool",
    default_stroke: str | None = "#14161c",
    default_sw: float = 3.0,
) -> None:
    fill_col = parse_color(obj.get("fill", default_fill), palette)
    stroke_col = parse_color(obj.get("stroke", default_stroke), palette)
    sw = float(obj.get("stroke_width", default_sw))

    grad = obj.get("gradient")
    if isinstance(grad, dict) and (grad.get("colors") or grad.get("stops")):
        w = float(obj.get("_px_w", 100.0))
        h = float(obj.get("_px_h", 100.0))
        gtype = str(grad.get("type", "linear")).lower()
        if gtype == "radial":
            pat: cairo.Pattern = cairo.RadialGradient(0.0, 0.0, 2.0, 0.0, 0.0, max(w, h) * 0.55)
        else:
            pat = cairo.LinearGradient(-w * 0.5, -h * 0.5, w * 0.5, h * 0.5)
        raw_stops = grad.get("stops")
        if isinstance(raw_stops, list) and len(raw_stops) >= 2:
            for item in raw_stops:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    c = parse_color(item[1], palette)
                    if c is not None:
                        pat.add_color_stop_rgba(float(item[0]), c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, c[3] * opacity)
        else:
            cols = [c for c in (parse_color(c, palette) for c in grad.get("colors", [])) if c is not None]
            for idx, (r, g, b, a) in enumerate(cols):
                pat.add_color_stop_rgba(idx / max(1, len(cols) - 1), r / 255.0, g / 255.0, b / 255.0, a * opacity)
        ctx.set_source(pat)
        if stroke_col is not None and sw > 0:
            ctx.fill_preserve()
        else:
            ctx.fill()
        fill_col = None

    if fill_col is not None:
        r, g, b, a = fill_col
        ctx.set_source_rgba(r / 255.0, g / 255.0, b / 255.0, a * opacity)
        if stroke_col is not None and sw > 0:
            ctx.fill_preserve()
        else:
            ctx.fill()

    if stroke_col is not None and sw > 0:
        r, g, b, a = stroke_col
        ctx.set_source_rgba(r / 255.0, g / 255.0, b / 255.0, a * opacity)
        ctx.set_line_width(sw)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke()
    else:
        ctx.new_path()


def _resolve_points(pts_raw: list[Any], out_w: int, out_h: int) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for p in pts_raw:
        if isinstance(p, (list, tuple)) and len(p) >= 2:
            pts.append((to_px(float(p[0]), out_w), to_px(float(p[1]), out_h)))
    return pts


def _draw_text_pil(
    obj: dict[str, Any],
    out_w: int,
    out_h: int,
    palette: dict[str, tuple[int, int, int]],
    opacity: float,
) -> Image.Image:
    """Vẽ text Unicode/tiếng Việt sắc nét bằng Pillow + font hệ thống."""
    txt = str(obj.get("text", ""))
    if obj.get("type") == "counter":
        val = float(obj.get("value", 0.0))
        fmt = str(obj.get("format", "{:.0f}"))
        prefix = str(obj.get("prefix", ""))
        suffix = str(obj.get("suffix", ""))
        txt = f"{prefix}{fmt.format(val)}{suffix}"

    fs = max(12, int(round(float(obj.get("font_size", 36)) * (out_h / 1080.0))))
    font = subtitles._load_subtitle_font(fs)
    col = parse_color(obj.get("fill", obj.get("color", "#14161c")), palette, (20, 22, 28, 1.0))
    assert col is not None
    rgba = (col[0], col[1], col[2], int(round(col[3] * opacity * 255)))

    max_w = int(round(to_px(float(obj.get("width", 0.7)), out_w)))
    align = str(obj.get("align", "center"))

    tmp = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d_tmp = ImageDraw.Draw(tmp)
    lines = subtitles._wrap_text(d_tmp, txt, font, max(40, max_w)) or [""]

    line_h = int(fs * 1.28)
    widths = [d_tmp.textbbox((0, 0), ln, font=font)[2] for ln in lines]
    box_w = max(20, max(widths) + 16)
    box_h = max(20, line_h * len(lines) + 12)

    img = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        lw = widths[i]
        lx = 8 if align == "left" else (box_w - lw - 8 if align == "right" else (box_w - lw) // 2)
        draw.text((lx, 4 + i * line_h), ln, font=font, fill=rgba)
    return img


def draw_v4_object(
    canvas_rgba: Image.Image,
    obj: dict[str, Any],
    world_tf: dict[str, float],
    out_w: int,
    out_h: int,
    palette: dict[str, tuple[int, int, int]],
    st: style_lib.StyleContext,
) -> Image.Image:
    """Vẽ một đối tượng V4 lên `canvas_rgba` theo world_tf (x, y, rotation, scale_x, scale_y, opacity)."""
    otype = str(obj.get("type", "rect"))
    opacity = max(0.0, min(1.0, float(world_tf.get("opacity", 1.0))))
    if opacity <= 0.01 or not world_tf.get("visible", True):
        return canvas_rgba

    cx = to_px(float(world_tf.get("x", 0.5)), out_w)
    cy = to_px(float(world_tf.get("y", 0.5)), out_h)
    rot = float(world_tf.get("rotation", 0.0))
    sx = float(world_tf.get("scale_x", 1.0))
    sy = float(world_tf.get("scale_y", 1.0))
    pw = to_px(float(obj.get("width", 0.16)), out_w)
    ph = to_px(float(obj.get("height", 0.12)), out_h)
    for _ak in ("fill", "color", "stroke", "stroke_width", "path_reveal", "value"):
        if _ak in world_tf and world_tf[_ak] is not None:
            if _ak == "color" and "fill" not in world_tf:
                obj = {**obj, "fill": world_tf[_ak]}
            else:
                obj = {**obj, _ak: world_tf[_ak]}

    # Đối tượng dạng raster (SVG / Text / Counter)
    if otype == "svg":
        svg_text = str(obj.get("_resolved_svg", obj.get("svg", "")))
        if not svg_text:
            return canvas_rgba
        tw = max(8, int(round(abs(pw * sx))))
        th = max(8, int(round(abs(ph * sy))))
        patch = render_svg_to_pil(svg_text, tw, th, layer_id=obj.get("layer_id"))
        if abs(rot) > 0.1:
            patch = patch.rotate(-rot, resample=Image.Resampling.BICUBIC, expand=True)
        elif opacity < 0.999:
            patch = patch.copy()
        if opacity < 0.999:
            alpha = patch.getchannel("A").point(lambda p: int(p * opacity))
            patch.putalpha(alpha)
        haze_amt = float(obj.get("_haze_amt", world_tf.get("_haze_amt", 0.0)) or 0.0)
        if haze_amt > 0.005:
            import numpy as _np_g
            h_rgb = obj.get("_haze_rgb") or world_tf.get("_haze_rgb") or (224.0, 232.0, 240.0)
            arr_h = _np_g.asarray(patch, dtype=_np_g.float32).copy()
            am = arr_h[:, :, 3] > 0
            if _np_g.any(am):
                for _ci in range(3):
                    arr_h[:, :, _ci] = _np_g.where(am, arr_h[:, :, _ci] * (1.0 - haze_amt) + float(h_rgb[_ci]) * haze_amt, arr_h[:, :, _ci])
            patch = Image.fromarray(_np_g.clip(arr_h, 0, 255).astype(_np_g.uint8), mode="RGBA")
        blur_px = float(obj.get("blur", world_tf.get("blur", 0.0)) or 0.0)
        if blur_px > 0.35:
            from PIL import ImageFilter
            patch = patch.filter(ImageFilter.GaussianBlur(radius=min(24.0, blur_px)))
        piv = obj.get("pivot") or obj.get("origin") or [0.5, 0.5]
        canvas_rgba.alpha_composite(patch, dest=(int(round(cx - patch.width * float(piv[0]))), int(round(cy - patch.height * float(piv[1])))))
        return canvas_rgba

    if otype == "vector_prop":
        from v6.vector_props import VECTOR_PROP_DEFAULTS, get_vector_prop_metadata, render_vector_prop
        pkind = str(obj.get("prop_kind") or obj.get("kind") or "vector_chair")
        part = str(obj.get("part") or "full")
        flip_x = bool(obj.get("flip_x", False))
        b_cov = str(obj.get("blanket_coverage") or "cover_waist")
        show_cup = bool(obj.get("show_cup", True))
        comp_type = str(obj.get("computer_type") or "laptop")
        wheel_ang = float(world_tf.get("wheel_angle", obj.get("wheel_angle", 0.0)) or 0.0)
        crank_ang = float(world_tf.get("crank_angle", obj.get("crank_angle", 0.0)) or 0.0)
        meta = get_vector_prop_metadata(pkind)
        tw = max(16, int(round(to_px(float(obj.get("width", meta["width"])), out_w) * sx)))
        th = max(16, int(round(to_px(float(obj.get("height", meta["height"])), out_h) * sy)))
        _ang_key = f":{wheel_ang:.2f}:{crank_ang:.2f}" if pkind == "vector_bicycle" else ""
        ckey = f"vprop:{pkind}:{tw}x{th}:{part}:{int(flip_x)}:{b_cov}:{int(show_cup)}:{comp_type}{_ang_key}"
        patch = _IMAGE_LAYER_CACHE.get(ckey)
        if patch is None:
            patch = render_vector_prop(pkind, tw, th, part=part, flip_x=flip_x, blanket_coverage=b_cov, show_cup=show_cup, computer_type=comp_type, wheel_angle=wheel_ang, crank_angle=crank_ang)
            if pkind == "vector_bicycle" and len(_IMAGE_LAYER_CACHE) > 256:
                _IMAGE_LAYER_CACHE.clear()
            _IMAGE_LAYER_CACHE[ckey] = patch
        patch = patch.copy()
        if abs(rot) > 0.1:
            patch = patch.rotate(-rot, resample=Image.Resampling.BICUBIC, expand=True)
        if opacity < 0.999:
            alpha = patch.getchannel("A").point(lambda v: int(v * opacity))
            patch.putalpha(alpha)
        haze_amt = float(obj.get("_haze_amt", world_tf.get("_haze_amt", 0.0)) or 0.0)
        if haze_amt > 0.005:
            import numpy as _np_g
            h_rgb = obj.get("_haze_rgb") or world_tf.get("_haze_rgb") or (224.0, 232.0, 240.0)
            arr_h = _np_g.asarray(patch, dtype=_np_g.float32).copy()
            am = arr_h[:, :, 3] > 0
            if _np_g.any(am):
                for _ci in range(3):
                    arr_h[:, :, _ci] = _np_g.where(am, arr_h[:, :, _ci] * (1.0 - haze_amt) + float(h_rgb[_ci]) * haze_amt, arr_h[:, :, _ci])
            patch = Image.fromarray(_np_g.clip(arr_h, 0, 255).astype(_np_g.uint8), mode="RGBA")
        blur_px = float(obj.get("blur", world_tf.get("blur", 0.0)) or 0.0)
        if blur_px > 0.35:
            from PIL import ImageFilter
            patch = patch.filter(ImageFilter.GaussianBlur(radius=min(24.0, blur_px)))
        piv = obj.get("pivot") or obj.get("origin") or meta.get("pivot") or [0.5, 1.0]
        canvas_rgba.alpha_composite(patch, dest=(int(round(cx - patch.width * float(piv[0]))), int(round(cy - patch.height * float(piv[1])))))
        return canvas_rgba

    if otype in ("ai_prop", "image_layer", "occlusion_mask"):
        from v6.asset_library import find_existing_asset_image, load_asset_metadata
        img_path_str = obj.get("image_path") or obj.get("path")
        aid = str(obj.get("asset_id") or "")
        meta = load_asset_metadata(aid) if aid else {}
        if not img_path_str and aid:
            found = find_existing_asset_image(aid)
            if found is not None:
                img_path_str = str(found)
            elif meta.get("image_path"):
                img_path_str = str(meta["image_path"])
        if not img_path_str:
            return canvas_rgba
        ckey = str(img_path_str)
        patch = _IMAGE_LAYER_CACHE.get(ckey)
        if patch is None:
            with Image.open(ckey) as im:
                patch = im.convert("RGBA")
            _IMAGE_LAYER_CACHE[ckey] = patch
        patch = patch.copy()
        top_r = float(obj.get("crop_top_ratio", 0.0))
        bot_r = float(obj.get("crop_bottom_ratio", 1.0))
        if top_r > 0.0 or bot_r < 1.0:
            y0 = max(0, min(patch.height - 1, int(round(patch.height * top_r))))
            y1 = max(y0 + 1, min(patch.height, int(round(patch.height * bot_r))))
            patch = patch.crop((0, y0, patch.width, y1))
        if obj.get("width") and obj.get("height"):
            tw = max(4, int(round(to_px(float(obj["width"]), out_w))))
            th = max(4, int(round(to_px(float(obj["height"]), out_h))))
            patch = patch.resize((tw, th), Image.Resampling.LANCZOS)
        if abs(sx - 1.0) > 1e-3 or abs(sy - 1.0) > 1e-3:
            patch = patch.resize((max(4, int(patch.width * sx)), max(4, int(patch.height * sy))), Image.Resampling.LANCZOS)
        if abs(rot) > 0.1:
            patch = patch.rotate(-rot, resample=Image.Resampling.BICUBIC, expand=True)
        if opacity < 0.999:
            alpha = patch.getchannel("A").point(lambda v: int(v * opacity))
            patch.putalpha(alpha)
        piv = obj.get("pivot") or meta.get("pivot") or ([0.5, 1.0] if otype == "ai_prop" else [0.5, 0.5])
        px_off = patch.width * float(piv[0])
        py_off = patch.height * float(piv[1])
        canvas_rgba.alpha_composite(patch, dest=(int(round(cx - px_off)), int(round(cy - py_off))))
        return canvas_rgba

    if otype in ("text", "counter"):
        patch = _draw_text_pil(obj, out_w, out_h, palette, opacity)
        if abs(sx - 1.0) > 0.01 or abs(sy - 1.0) > 0.01:
            patch = patch.resize((max(4, int(patch.width * sx)), max(4, int(patch.height * sy))), Image.Resampling.LANCZOS)
        if abs(rot) > 0.1:
            patch = patch.rotate(-rot, resample=Image.Resampling.BICUBIC, expand=True)
        piv = obj.get("pivot") or obj.get("origin") or [0.5, 0.5]
        canvas_rgba.alpha_composite(patch, dest=(int(round(cx - patch.width * float(piv[0]))), int(round(cy - patch.height * float(piv[1])))))
        return canvas_rgba

    if otype == "vector_prop":
        from v6.vector_props import VECTOR_PROP_DEFAULTS, get_vector_prop_metadata, render_vector_prop
        pkind = str(obj.get("prop_kind") or obj.get("kind") or "vector_chair")
        part = str(obj.get("part") or "full")
        flip_x = bool(obj.get("flip_x", False))
        b_cov = str(obj.get("blanket_coverage") or "cover_waist")
        show_cup = bool(obj.get("show_cup", True))
        comp_type = str(obj.get("computer_type") or "laptop")
        wheel_ang = float(world_tf.get("wheel_angle", obj.get("wheel_angle", 0.0)) or 0.0)
        crank_ang = float(world_tf.get("crank_angle", obj.get("crank_angle", 0.0)) or 0.0)
        meta = get_vector_prop_metadata(pkind)
        tw = max(16, int(round(to_px(float(obj.get("width", meta["width"])), out_w) * sx)))
        th = max(16, int(round(to_px(float(obj.get("height", meta["height"])), out_h) * sy)))
        _ang_key = f":{wheel_ang:.2f}:{crank_ang:.2f}" if pkind == "vector_bicycle" else ""
        ckey = f"vprop:{pkind}:{tw}x{th}:{part}:{int(flip_x)}:{b_cov}:{int(show_cup)}:{comp_type}{_ang_key}"
        patch = _IMAGE_LAYER_CACHE.get(ckey)
        if patch is None:
            patch = render_vector_prop(pkind, tw, th, part=part, flip_x=flip_x, blanket_coverage=b_cov, show_cup=show_cup, computer_type=comp_type, wheel_angle=wheel_ang, crank_angle=crank_ang)
            if pkind == "vector_bicycle" and len(_IMAGE_LAYER_CACHE) > 256:
                _IMAGE_LAYER_CACHE.clear()
            _IMAGE_LAYER_CACHE[ckey] = patch
        patch = patch.copy()
        if abs(rot) > 0.1:
            patch = patch.rotate(-rot, resample=Image.Resampling.BICUBIC, expand=True)
        if opacity < 0.999:
            alpha = patch.getchannel("A").point(lambda v: int(v * opacity))
            patch.putalpha(alpha)
        haze_amt = float(obj.get("_haze_amt", world_tf.get("_haze_amt", 0.0)) or 0.0)
        if haze_amt > 0.005:
            import numpy as _np_g
            h_rgb = obj.get("_haze_rgb") or world_tf.get("_haze_rgb") or (224.0, 232.0, 240.0)
            arr_h = _np_g.asarray(patch, dtype=_np_g.float32).copy()
            am = arr_h[:, :, 3] > 0
            if _np_g.any(am):
                for _ci in range(3):
                    arr_h[:, :, _ci] = _np_g.where(am, arr_h[:, :, _ci] * (1.0 - haze_amt) + float(h_rgb[_ci]) * haze_amt, arr_h[:, :, _ci])
            patch = Image.fromarray(_np_g.clip(arr_h, 0, 255).astype(_np_g.uint8), mode="RGBA")
        blur_px = float(obj.get("blur", world_tf.get("blur", 0.0)) or 0.0)
        if blur_px > 0.35:
            from PIL import ImageFilter
            patch = patch.filter(ImageFilter.GaussianBlur(radius=min(24.0, blur_px)))
        piv = obj.get("pivot") or obj.get("origin") or meta.get("pivot") or [0.5, 1.0]
        canvas_rgba.alpha_composite(patch, dest=(int(round(cx - patch.width * float(piv[0]))), int(round(cy - patch.height * float(piv[1])))))
        return canvas_rgba

    if otype in ("ai_prop", "image_layer", "occlusion_mask"):
        from v6.asset_library import find_existing_asset_image, load_asset_metadata
        img_path_str = obj.get("image_path") or obj.get("path")
        aid = str(obj.get("asset_id") or "")
        meta = load_asset_metadata(aid) if aid else {}
        if not img_path_str and aid:
            found = find_existing_asset_image(aid)
            if found is not None:
                img_path_str = str(found)
            elif meta.get("image_path"):
                img_path_str = str(meta["image_path"])
        if not img_path_str:
            return canvas_rgba
        ckey = str(img_path_str)
        patch = _IMAGE_LAYER_CACHE.get(ckey)
        if patch is None:
            with Image.open(ckey) as im:
                patch = im.convert("RGBA")
            _IMAGE_LAYER_CACHE[ckey] = patch
        patch = patch.copy()
        top_r = float(obj.get("crop_top_ratio", 0.0))
        bot_r = float(obj.get("crop_bottom_ratio", 1.0))
        if top_r > 0.0 or bot_r < 1.0:
            y0 = max(0, min(patch.height - 1, int(round(patch.height * top_r))))
            y1 = max(y0 + 1, min(patch.height, int(round(patch.height * bot_r))))
            patch = patch.crop((0, y0, patch.width, y1))
        if obj.get("width") and obj.get("height"):
            tw = max(4, int(round(to_px(float(obj["width"]), out_w))))
            th = max(4, int(round(to_px(float(obj["height"]), out_h))))
            patch = patch.resize((tw, th), Image.Resampling.LANCZOS)
        if abs(sx - 1.0) > 1e-3 or abs(sy - 1.0) > 1e-3:
            patch = patch.resize((max(4, int(patch.width * sx)), max(4, int(patch.height * sy))), Image.Resampling.LANCZOS)
        if abs(rot) > 0.1:
            patch = patch.rotate(-rot, resample=Image.Resampling.BICUBIC, expand=True)
        if opacity < 0.999:
            alpha = patch.getchannel("A").point(lambda v: int(v * opacity))
            patch.putalpha(alpha)
        piv = obj.get("pivot") or meta.get("pivot") or ([0.5, 1.0] if otype == "ai_prop" else [0.5, 0.5])
        px_off = patch.width * float(piv[0])
        py_off = patch.height * float(piv[1])
        canvas_rgba.alpha_composite(patch, dest=(int(round(cx - px_off)), int(round(cy - py_off))))
        return canvas_rgba

    # Các đối tượng vector vẽ trực tiếp bằng pycairo
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_w, out_h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # Các đối tượng dùng tọa độ điểm tuyệt đối trên canvas
    if otype in ("line", "polyline", "polygon", "bezier", "arrow", "flow_particles", "line_chart"):
        pts = _resolve_points(obj.get("points", []), out_w, out_h)
        if otype == "line":
            x1 = to_px(float(obj.get("x1", world_tf.get("x", 0.2))), out_w)
            y1 = to_px(float(obj.get("y1", world_tf.get("y", 0.5))), out_h)
            x2 = to_px(float(obj.get("x2", x1 + pw)), out_w)
            y2 = to_px(float(obj.get("y2", y1)), out_h)
            rev = max(0.0, min(1.0, float(obj.get("path_reveal", 1.0))))
            ctx.move_to(x1, y1)
            ctx.line_to(x1 + (x2 - x1) * rev, y1 + (y2 - y1) * rev)
            _apply_fill_stroke(ctx, obj, palette, opacity, default_fill=None, default_sw=4.0)
        elif otype == "arrow":
            x1 = to_px(float(obj.get("x1", world_tf.get("x", 0.3))), out_w)
            y1 = to_px(float(obj.get("y1", world_tf.get("y", 0.5))), out_h)
            x2 = to_px(float(obj.get("x2", x1 + pw)), out_w)
            y2 = to_px(float(obj.get("y2", y1)), out_h)
            rev = max(0.05, min(1.0, float(obj.get("path_reveal", 1.0))))
            ex, ey = x1 + (x2 - x1) * rev, y1 + (y2 - y1) * rev
            ctx.move_to(x1, y1)
            ctx.line_to(ex, ey)
            _apply_fill_stroke(ctx, obj, palette, opacity, default_fill=None, default_stroke="theme:accent_warm", default_sw=5.0)
            ang = math.atan2(ey - y1, ex - x1)
            head = float(obj.get("head_size", 18.0))
            ctx.move_to(ex, ey)
            ctx.line_to(ex - head * math.cos(ang - 0.45), ey - head * math.sin(ang - 0.45))
            ctx.line_to(ex - head * math.cos(ang + 0.45), ey - head * math.sin(ang + 0.45))
            ctx.close_path()
            col = parse_color(obj.get("stroke", obj.get("fill", "theme:accent_warm")), palette, (232, 162, 78, 1.0))
            assert col is not None
            ctx.set_source_rgba(col[0] / 255.0, col[1] / 255.0, col[2] / 255.0, col[3] * opacity)
            ctx.fill()
        elif otype == "polyline" and len(pts) >= 2:
            rev = max(0.0, min(1.0, float(obj.get("path_reveal", 1.0))))
            upto = max(2, int(math.ceil(len(pts) * rev)))
            ctx.move_to(*pts[0])
            for p in pts[1:upto]:
                ctx.line_to(*p)
            _apply_fill_stroke(ctx, obj, palette, opacity, default_fill=None, default_sw=4.0)
        elif otype == "polygon" and len(pts) >= 3:
            ctx.move_to(*pts[0])
            for p in pts[1:]:
                ctx.line_to(*p)
            ctx.close_path()
            _apply_fill_stroke(ctx, obj, palette, opacity)
        elif otype == "bezier" and len(pts) >= 4:
            ctx.move_to(*pts[0])
            ctx.curve_to(*pts[1], *pts[2], *pts[3])
            _apply_fill_stroke(ctx, obj, palette, opacity, default_fill=None, default_sw=4.0)
        elif otype == "quadratic_bezier" and len(pts) >= 3:
            p0, q, p2 = pts[0], pts[1], pts[2]
            c1 = (p0[0] + (2.0 / 3.0) * (q[0] - p0[0]), p0[1] + (2.0 / 3.0) * (q[1] - p0[1]))
            c2 = (p2[0] + (2.0 / 3.0) * (q[0] - p2[0]), p2[1] + (2.0 / 3.0) * (q[1] - p2[1]))
            ctx.move_to(*p0)
            ctx.curve_to(c1[0], c1[1], c2[0], c2[1], p2[0], p2[1])
            _apply_fill_stroke(ctx, obj, palette, opacity, default_fill=None, default_sw=4.0)
        elif otype == "flow_particles" and len(pts) >= 2:
            # Vẽ đường dẫn mờ + các hạt chạy dọc theo đường dẫn theo `phase` (hoặc `t`)
            ctx.move_to(*pts[0])
            for p in pts[1:]:
                ctx.line_to(*p)
            _apply_fill_stroke(ctx, {**obj, "stroke": obj.get("track_color", "#64748b"), "stroke_width": 2.5}, palette, opacity * 0.45, default_fill=None)
            p_count = int(obj.get("count", 6))
            phase = float(obj.get("_phase", 0.0))
            pr = float(obj.get("particle_radius", 7.0))
            pcol = parse_color(obj.get("fill", "theme:accent_warm"), palette, (246, 206, 78, 1.0))
            assert pcol is not None
            ctx.set_source_rgba(pcol[0] / 255.0, pcol[1] / 255.0, pcol[2] / 255.0, pcol[3] * opacity)
            segs = len(pts) - 1
            for i in range(p_count):
                u = (phase + i / p_count) % 1.0
                f_idx = u * segs
                s_idx = min(segs - 1, int(f_idx))
                frac = f_idx - s_idx
                px = pts[s_idx][0] + (pts[s_idx + 1][0] - pts[s_idx][0]) * frac
                py = pts[s_idx][1] + (pts[s_idx + 1][1] - pts[s_idx][1]) * frac
                ctx.arc(px, py, pr, 0, 2 * math.pi)
                ctx.fill()
        elif otype == "line_chart":
            vals = [float(v) for v in obj.get("values", [20, 45, 35, 75, 90])]
            labels = [str(lb) for lb in obj.get("labels", [])]
            x0, y0 = cx - pw * 0.5, cy - ph * 0.5
            style_lib.draw_filled_outlined_rect(ctx, x0, y0, pw, ph, (250, 250, 252), st, radius=10.0, detail=True, shadow_strip=None)
            if len(vals) >= 2:
                vmax = max(1e-4, float(obj.get("max_value", max(vals))))
                rev = max(0.05, min(1.0, float(obj.get("path_reveal", 1.0))))
                chart_pts = [
                    (x0 + 28 + (pw - 56) * (i / (len(vals) - 1)), y0 + ph - 28 - (ph - 56) * (v / vmax))
                    for i, v in enumerate(vals)
                ]
                upto = max(2, int(math.ceil(len(chart_pts) * rev)))
                ctx.move_to(*chart_pts[0])
                for p in chart_pts[1:upto]:
                    ctx.line_to(*p)
                _apply_fill_stroke(ctx, {**obj, "stroke": obj.get("stroke", "theme:accent_cool"), "stroke_width": 4.5}, palette, opacity, default_fill=None)
                for px, py in chart_pts[:upto]:
                    ctx.arc(px, py, 6.0, 0, 2 * math.pi)
                    _apply_fill_stroke(ctx, {"fill": obj.get("stroke", "theme:accent_cool"), "stroke": "#ffffff", "stroke_width": 2.0}, palette, opacity)
                if labels:
                    pass  # Nhãn có thể vẽ bằng text object riêng hoặc đơn giản hóa

        canvas_rgba.alpha_composite(style_lib.surface_to_pil(surf))
        return canvas_rgba

    # Các đối tượng dùng transform cục bộ quanh (cx, cy) hoặc pivot/origin
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(math.radians(rot))
    ctx.scale(sx, sy)
    _local_piv = obj.get("pivot") or obj.get("origin")
    if isinstance(_local_piv, (list, tuple)) and len(_local_piv) >= 2:
        ctx.translate((0.5 - float(_local_piv[0])) * pw, (0.5 - float(_local_piv[1])) * ph)
    obj_meta = {**obj, "_px_w": pw, "_px_h": ph}

    if otype in ("rect", "rounded_rect"):
        rad = float(obj.get("corner_radius", st.corner_radius if otype == "rounded_rect" else 0.0))
        if rad > 0:
            style_lib.rounded_rect_path(ctx, -pw * 0.5, -ph * 0.5, pw, ph, rad)
        else:
            ctx.rectangle(-pw * 0.5, -ph * 0.5, pw, ph)
        _apply_fill_stroke(ctx, obj_meta, palette, opacity)
    elif otype in ("circle", "highlight_circle"):
        r = to_px(float(obj.get("radius", obj.get("width", 0.08) * 0.5)), min(out_w, out_h))
        ctx.arc(0, 0, max(2.0, r), 0, 2 * math.pi)
        if otype == "highlight_circle":
            _apply_fill_stroke(ctx, obj_meta, palette, opacity, default_fill=None, default_stroke="theme:accent_warm", default_sw=5.0)
        else:
            _apply_fill_stroke(ctx, obj_meta, palette, opacity)
    elif otype == "ellipse":
        ctx.save()
        ctx.scale(max(2.0, pw * 0.5), max(2.0, ph * 0.5))
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()
        _apply_fill_stroke(ctx, obj_meta, palette, opacity)
    elif otype == "triangle":
        ctx.move_to(0, -ph * 0.5)
        ctx.line_to(pw * 0.5, ph * 0.5)
        ctx.line_to(-pw * 0.5, ph * 0.5)
        ctx.close_path()
        _apply_fill_stroke(ctx, obj_meta, palette, opacity)
    elif otype == "arc":
        r = max(2.0, min(pw, ph) * 0.5)
        a0 = math.radians(float(obj.get("start_angle", 0.0)))
        a1 = math.radians(float(obj.get("end_angle", 180.0)))
        ctx.arc(0, 0, r, a0, a1)
        _apply_fill_stroke(ctx, obj_meta, palette, opacity, default_fill=None, default_sw=5.0)
    elif otype == "path":
        d = str(obj.get("d", ""))
        if d:
            _trace_svg_path(ctx, d)
            _apply_fill_stroke(ctx, obj_meta, palette, opacity)
    elif otype == "progress_bar":
        val = max(0.0, min(1.0, float(obj.get("value", 0.5))))
        style_lib.rounded_rect_path(ctx, -pw * 0.5, -ph * 0.5, pw, ph, ph * 0.45)
        _apply_fill_stroke(ctx, {"fill": "#222633", "stroke": "#14161c", "stroke_width": 3.0}, palette, opacity)
        if val > 0.01:
            style_lib.rounded_rect_path(ctx, -pw * 0.5 + 3, -ph * 0.5 + 3, max(8.0, (pw - 6) * val), ph - 6, (ph - 6) * 0.45)
            _apply_fill_stroke(ctx, {"fill": obj.get("fill", "theme:accent_warm"), "stroke": None}, palette, opacity)
    elif otype == "info_card":
        style_lib.draw_filled_outlined_rect(ctx, -pw * 0.5, -ph * 0.5, pw, ph, palette["wall"], st, radius=14.0)
    elif otype == "bar_chart":
        vals = [float(v) for v in obj.get("values", [30, 65, 90, 50])]
        vmax = max(1e-4, float(obj.get("max_value", max(vals) if vals else 100.0)))
        style_lib.draw_filled_outlined_rect(ctx, -pw * 0.5, -ph * 0.5, pw, ph, (250, 250, 252), st, radius=10.0, detail=True, shadow_strip=None)
        if vals:
            slot_w = (pw - 40) / len(vals)
            bar_w = slot_w * 0.65
            colors = [palette["accent_cool"], palette["accent_warm"], palette["plant_leaf"], palette["fabric_secondary"]]
            for i, v in enumerate(vals):
                bh = max(4.0, (ph - 44) * (v / vmax))
                bx = -pw * 0.5 + 20 + i * slot_w + (slot_w - bar_w) * 0.5
                by = ph * 0.5 - 20 - bh
                style_lib.draw_filled_outlined_rect(ctx, bx, by, bar_w, bh, colors[i % len(colors)], st, radius=4.0, detail=True, shadow_strip="right")
    elif otype in ("pie_chart", "donut_chart"):
        vals = [max(0.0, float(v)) for v in obj.get("values", [40, 35, 25])]
        total = max(1e-4, sum(vals))
        r = min(pw, ph) * 0.46
        colors = [palette["accent_cool"], palette["accent_warm"], palette["plant_leaf"], palette["fabric_secondary"]]
        ang = -math.pi * 0.5
        for i, v in enumerate(vals):
            sweep = 2 * math.pi * (v / total)
            ctx.move_to(0, 0)
            ctx.arc(0, 0, r, ang, ang + sweep)
            ctx.close_path()
            style_lib.set_source_rgb(ctx, colors[i % len(colors)], alpha=opacity)
            ctx.fill_preserve()
            style_lib.set_outline_source(ctx, st)
            ctx.set_line_width(2.5)
            ctx.stroke()
            ang += sweep
        if otype == "donut_chart":
            ctx.arc(0, 0, r * 0.48, 0, 2 * math.pi)
            style_lib.set_source_rgb(ctx, (250, 250, 252), alpha=opacity)
            ctx.fill_preserve()
            style_lib.set_outline_source(ctx, st)
            ctx.set_line_width(2.5)
            ctx.stroke()

    ctx.restore()
    canvas_rgba.alpha_composite(style_lib.surface_to_pil(surf))
    return canvas_rgba

