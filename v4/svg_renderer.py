"""Trình render SVG an toàn 100% offline bằng xml.etree.ElementTree + pycairo, có LRU cache."""

from __future__ import annotations

import hashlib
import math
import re
import xml.etree.ElementTree as ET
from collections import OrderedDict
from typing import Any

import cairo
from PIL import Image

import style as style_lib

_SVG_CACHE: OrderedDict[tuple[str, int, int, str, str], Image.Image] = OrderedDict()
_MAX_CACHE_ITEMS = 256
_MAX_SVG_BYTES = 512 * 1024
_MAX_SVG_ELEMENTS = 2000

_FORBIDDEN_PATTERN = re.compile(
    r"(<!DOCTYPE|<!ENTITY|<script\b|javascript:|on[a-z]+\s*=)",
    re.IGNORECASE,
)

_NAMED_COLORS: dict[str, tuple[int, int, int]] = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (220, 50, 50),
    "green": (50, 180, 80),
    "blue": (50, 120, 220),
    "yellow": (246, 206, 78),
    "orange": (235, 145, 52),
    "purple": (148, 86, 198),
    "pink": (232, 128, 168),
    "gray": (136, 142, 154),
    "grey": (136, 142, 154),
    "cyan": (64, 196, 214),
    "brown": (148, 96, 58),
}


class SvgSecurityError(ValueError):
    """Lỗi bảo mật hoặc cú pháp khi nạp SVG từ JSON."""


def validate_svg_safe(svg_text: str) -> ET.Element:
    """Kiểm tra an toàn SVG (chặn script, XXE, URL ngoài) và parse XML."""
    if not svg_text or not svg_text.strip():
        raise SvgSecurityError("Nội dung SVG trống.")
    if len(svg_text.encode("utf-8")) > _MAX_SVG_BYTES:
        raise SvgSecurityError(f"SVG vượt quá giới hạn {_MAX_SVG_BYTES // 1024} KB.")
    match = _FORBIDDEN_PATTERN.search(svg_text)
    if match:
        raise SvgSecurityError(f"SVG chứa thành phần không an toàn bị cấm: '{match.group(1)}'.")

    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        raise SvgSecurityError(f"Lỗi cú pháp XML trong SVG: {exc}") from exc

    count = 0
    for elem in root.iter():
        count += 1
        if count > _MAX_SVG_ELEMENTS:
            raise SvgSecurityError(f"SVG quá phức tạp (> {_MAX_SVG_ELEMENTS} phần tử).")
        for k, v in elem.attrib.items():
            kl = k.lower()
            vl = v.strip().lower()
            if kl.startswith("on") or "javascript:" in vl:
                raise SvgSecurityError(f"Thuộc tính '{k}' trong SVG không được phép.")
            if kl.endswith("href") and (vl.startswith("http://") or vl.startswith("https://") or vl.startswith("file:")):
                raise SvgSecurityError(f"SVG không được tải tài nguyên ngoài: '{v}'.")
    return root


def parse_color(
    raw: Any,
    palette: dict[str, tuple[int, int, int]] | None = None,
    default: tuple[int, int, int, float] | None = None,
) -> tuple[int, int, int, float] | None:
    """Chuyển chuỗi hex/rgb/named/theme:key hoặc list [r,g,b(,a)] sang (r, g, b, alpha_0_1)."""
    if raw is None:
        return default
    if isinstance(raw, (list, tuple)):
        if len(raw) >= 3:
            a = float(raw[3]) / 255.0 if len(raw) >= 4 and float(raw[3]) > 1.0 else (float(raw[3]) if len(raw) >= 4 else 1.0)
            return (int(raw[0]), int(raw[1]), int(raw[2]), max(0.0, min(1.0, a)))
        return default

    s = str(raw).strip()
    sl = s.lower()
    if sl in ("none", "transparent", ""):
        return None
    if sl.startswith("theme:") and palette:
        tkey = s.split(":", 1)[1].strip()
        if tkey in palette:
            r, g, b = palette[tkey]
            return (r, g, b, 1.0)
    if sl in _NAMED_COLORS:
        r, g, b = _NAMED_COLORS[sl]
        return (r, g, b, 1.0)
    if sl.startswith("#"):
        hx = sl[1:]
        if len(hx) == 3:
            r, g, b = int(hx[0] * 2, 16), int(hx[1] * 2, 16), int(hx[2] * 2, 16)
            return (r, g, b, 1.0)
        if len(hx) == 6:
            r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
            return (r, g, b, 1.0)
        if len(hx) == 8:
            r, g, b, a = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), int(hx[6:8], 16) / 255.0
            return (r, g, b, a)
    m = re.match(r"rgba?\(\s*([^)]+)\s*\)", sl)
    if m:
        parts = [p.strip() for p in m.group(1).split(",")]
        if len(parts) >= 3:
            r, g, b = int(float(parts[0])), int(float(parts[1])), int(float(parts[2]))
            a = float(parts[3]) if len(parts) >= 4 else 1.0
            return (r, g, b, max(0.0, min(1.0, a)))
    return default


def _parse_num(val: str | None, default: float = 0.0) -> float:
    if not val:
        return default
    cleaned = re.sub(r"(px|pt|em|%)$", "", val.strip())
    try:
        return float(cleaned)
    except ValueError:
        return default


def _apply_svg_transform(ctx: cairo.Context, transform_str: str | None) -> None:
    if not transform_str:
        return
    for fn, args_str in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)", transform_str):
        nums = [float(n) for n in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", args_str)]
        fl = fn.lower()
        if fl == "translate" and nums:
            ctx.translate(nums[0], nums[1] if len(nums) > 1 else 0.0)
        elif fl == "scale" and nums:
            sx = nums[0]
            sy = nums[1] if len(nums) > 1 else sx
            ctx.scale(sx, sy)
        elif fl == "rotate" and nums:
            ang = math.radians(nums[0])
            if len(nums) >= 3:
                ctx.translate(nums[1], nums[2])
                ctx.rotate(ang)
                ctx.translate(-nums[1], -nums[2])
            else:
                ctx.rotate(ang)
        elif fl == "matrix" and len(nums) == 6:
            ctx.transform(cairo.Matrix(*nums))


_CMD_RE = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")


def _trace_svg_path(ctx: cairo.Context, d: str) -> None:
    """Thực thi đầy đủ các lệnh path SVG (M,L,H,V,C,S,Q,T,A,Z) trên Cairo context."""
    tokens = [m.group(0) for m in _CMD_RE.finditer(d)]
    idx = 0
    cmd = ""
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    last_ctrl: tuple[float, float] | None = None
    last_cmd = ""

    def next_f() -> float:
        nonlocal idx
        val = float(tokens[idx])
        idx += 1
        return val

    def has_num() -> bool:
        return idx < len(tokens) and not tokens[idx].isalpha()

    while idx < len(tokens):
        if tokens[idx].isalpha():
            cmd = tokens[idx]
            idx += 1
        if not cmd:
            break

        if cmd in ("M", "m"):
            first = True
            while has_num():
                nx, ny = next_f(), next_f()
                if cmd == "m":
                    nx += cx
                    ny += cy
                if first:
                    ctx.move_to(nx, ny)
                    sx, sy = nx, ny
                    first = False
                else:
                    ctx.line_to(nx, ny)
                cx, cy = nx, ny
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("L", "l"):
            while has_num():
                nx, ny = next_f(), next_f()
                if cmd == "l":
                    nx += cx
                    ny += cy
                ctx.line_to(nx, ny)
                cx, cy = nx, ny
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("H", "h"):
            while has_num():
                nx = next_f() + (cx if cmd == "h" else 0.0)
                ctx.line_to(nx, cy)
                cx = nx
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("V", "v"):
            while has_num():
                ny = next_f() + (cy if cmd == "v" else 0.0)
                ctx.line_to(cx, ny)
                cy = ny
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("C", "c"):
            while has_num():
                x1, y1, x2, y2, x, y = next_f(), next_f(), next_f(), next_f(), next_f(), next_f()
                if cmd == "c":
                    x1 += cx; y1 += cy; x2 += cx; y2 += cy; x += cx; y += cy
                ctx.curve_to(x1, y1, x2, y2, x, y)
                last_ctrl = (x2, y2)
                cx, cy = x, y
            last_cmd = cmd
        elif cmd in ("S", "s"):
            while has_num():
                x2, y2, x, y = next_f(), next_f(), next_f(), next_f()
                if cmd == "s":
                    x2 += cx; y2 += cy; x += cx; y += cy
                if last_cmd in ("C", "c", "S", "s") and last_ctrl is not None:
                    x1, y1 = 2 * cx - last_ctrl[0], 2 * cy - last_ctrl[1]
                else:
                    x1, y1 = cx, cy
                ctx.curve_to(x1, y1, x2, y2, x, y)
                last_ctrl = (x2, y2)
                cx, cy = x, y
            last_cmd = cmd
        elif cmd in ("Q", "q"):
            while has_num():
                qx, qy, x, y = next_f(), next_f(), next_f(), next_f()
                if cmd == "q":
                    qx += cx; qy += cy; x += cx; y += cy
                c1x = cx + (2.0 / 3.0) * (qx - cx)
                c1y = cy + (2.0 / 3.0) * (qy - cy)
                c2x = x + (2.0 / 3.0) * (qx - x)
                c2y = y + (2.0 / 3.0) * (qy - y)
                ctx.curve_to(c1x, c1y, c2x, c2y, x, y)
                last_ctrl = (qx, qy)
                cx, cy = x, y
            last_cmd = cmd
        elif cmd in ("T", "t"):
            while has_num():
                x, y = next_f(), next_f()
                if cmd == "t":
                    x += cx; y += cy
                if last_cmd in ("Q", "q", "T", "t") and last_ctrl is not None:
                    qx, qy = 2 * cx - last_ctrl[0], 2 * cy - last_ctrl[1]
                else:
                    qx, qy = cx, cy
                c1x = cx + (2.0 / 3.0) * (qx - cx)
                c1y = cy + (2.0 / 3.0) * (qy - cy)
                c2x = x + (2.0 / 3.0) * (qx - x)
                c2y = y + (2.0 / 3.0) * (qy - y)
                ctx.curve_to(c1x, c1y, c2x, c2y, x, y)
                last_ctrl = (qx, qy)
                cx, cy = x, y
            last_cmd = cmd
        elif cmd in ("A", "a"):
            while has_num():
                rx, ry, _rot, _large, _sweep, x, y = (
                    next_f(), next_f(), next_f(), next_f(), next_f(), next_f(), next_f()
                )
                if cmd == "a":
                    x += cx; y += cy
                # Nối cung đơn giản qua điểm giữa (đủ ổn định cho icon/sơ đồ vector)
                mx, my = (cx + x) * 0.5, (cy + y) * 0.5
                ctx.curve_to(cx, my, mx, y, x, y)
                cx, cy = x, y
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("Z", "z"):
            ctx.close_path()
            cx, cy = sx, sy
            last_ctrl = None
            last_cmd = cmd
        else:
            idx += 1


def _extract_inline_style(attrib: dict[str, str]) -> dict[str, str]:
    merged = dict(attrib)
    style_attr = attrib.get("style", "")
    for decl in style_attr.split(";"):
        if ":" in decl:
            k, v = decl.split(":", 1)
            merged[k.strip()] = v.strip()
    return merged


def _collect_svg_gradients(root: ET.Element) -> dict[str, ET.Element]:
    grads: dict[str, ET.Element] = {}
    for el in root.iter():
        tag = el.tag.split("}")[-1].lower()
        if tag in ("lineargradient", "radialgradient") and el.attrib.get("id"):
            grads[el.attrib["id"]] = el
    return grads


def _parse_grad_coord(val: str | None, default_val: float, span: float, origin: float, is_user_space: bool) -> float:
    if val is None or not val.strip():
        return origin + default_val * span if not is_user_space else default_val
    s = val.strip()
    if s.endswith("%"):
        f = float(s[:-1]) / 100.0
        return origin + f * span
    f = float(s)
    if is_user_space:
        return f
    return origin + f * span


def _make_cairo_gradient(
    grad_elem: ET.Element,
    palette: dict[str, tuple[int, int, int]],
    op: float,
    path_bbox: tuple[float, float, float, float],
) -> cairo.Pattern | None:
    x0_b, y0_b, x1_b, y1_b = path_bbox
    bw = max(1.0, x1_b - x0_b)
    bh = max(1.0, y1_b - y0_b)
    tag = grad_elem.tag.split("}")[-1].lower()
    units = grad_elem.attrib.get("gradientUnits", "objectBoundingBox").strip()
    is_user = units == "userSpaceOnUse"

    if tag == "lineargradient":
        gx1 = _parse_grad_coord(grad_elem.attrib.get("x1"), 0.0, bw, x0_b, is_user)
        gy1 = _parse_grad_coord(grad_elem.attrib.get("y1"), 0.0, bh, y0_b, is_user)
        gx2 = _parse_grad_coord(grad_elem.attrib.get("x2"), 1.0, bw, x0_b, is_user)
        gy2 = _parse_grad_coord(grad_elem.attrib.get("y2"), 0.0, bh, y0_b, is_user)
        pat: cairo.Pattern = cairo.LinearGradient(gx1, gy1, gx2, gy2)
    else:
        cx = _parse_grad_coord(grad_elem.attrib.get("cx"), 0.5, bw, x0_b, is_user)
        cy = _parse_grad_coord(grad_elem.attrib.get("cy"), 0.5, bh, y0_b, is_user)
        r = _parse_grad_coord(grad_elem.attrib.get("r"), 0.5, max(bw, bh), 0.0, is_user)
        pat = cairo.RadialGradient(cx, cy, 0.0, cx, cy, max(1.0, r))

    stops = [ch for ch in grad_elem if ch.tag.split("}")[-1].lower() == "stop"]
    for idx_s, st_el in enumerate(stops):
        st_attrs = _extract_inline_style(st_el.attrib)
        off_raw = st_attrs.get("offset")
        if off_raw is None:
            off = 0.0 if idx_s == 0 else (1.0 if idx_s == len(stops) - 1 else idx_s / max(1, len(stops) - 1))
        elif off_raw.strip().endswith("%"):
            off = float(off_raw.strip()[:-1]) / 100.0
        else:
            off = float(off_raw)
        col = parse_color(st_attrs.get("stop-color", "#000000"), palette, (0, 0, 0, 1.0))
        stop_op = _parse_num(st_attrs.get("stop-opacity"), 1.0)
        if col is not None:
            pat.add_color_stop_rgba(max(0.0, min(1.0, off)), col[0] / 255.0, col[1] / 255.0, col[2] / 255.0, col[3] * stop_op * op)
    return pat if stops else None


def _paint_shape(
    ctx: cairo.Context,
    attrs: dict[str, str],
    palette: dict[str, tuple[int, int, int]],
    parent_opacity: float,
    parent_fill: Any,
    parent_stroke: Any,
    parent_sw: float,
    gradients: dict[str, ET.Element] | None = None,
) -> None:
    op = parent_opacity * _parse_num(attrs.get("opacity"), 1.0)
    fill_raw = attrs.get("fill", parent_fill)
    stroke_raw = attrs.get("stroke", parent_stroke)
    sw = _parse_num(attrs.get("stroke-width"), parent_sw)

    grad_pat: cairo.Pattern | None = None
    if isinstance(fill_raw, str) and gradients:
        m_url = re.match(r"^\s*url\(\s*#([^)\s]+)\s*\)\s*$", fill_raw)
        if m_url and m_url.group(1) in gradients:
            grad_pat = _make_cairo_gradient(gradients[m_url.group(1)], palette, op, ctx.path_extents())

    fill_col = None if grad_pat is not None else parse_color(fill_raw, palette)
    stroke_col = parse_color(stroke_raw, palette)

    if grad_pat is not None:
        ctx.set_source(grad_pat)
        if stroke_col is not None:
            ctx.fill_preserve()
        else:
            ctx.fill()
    elif fill_col is not None:
        r, g, b, a = fill_col
        ctx.set_source_rgba(r / 255.0, g / 255.0, b / 255.0, a * op)
        if stroke_col is not None:
            ctx.fill_preserve()
        else:
            ctx.fill()

    if stroke_col is not None and sw > 0.0:
        r, g, b, a = stroke_col
        ctx.set_source_rgba(r / 255.0, g / 255.0, b / 255.0, a * op)
        ctx.set_line_width(sw)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke()
    else:
        ctx.new_path()


def _render_element(
    ctx: cairo.Context,
    elem: ET.Element,
    palette: dict[str, tuple[int, int, int]],
    parent_opacity: float = 1.0,
    parent_fill: Any = "#000000",
    parent_stroke: Any = "none",
    parent_sw: float = 2.0,
    layer_id: str | None = None,
    inside_target_layer: bool = False,
    gradients: dict[str, ET.Element] | None = None,
) -> None:
    tag = elem.tag.split("}")[-1].lower()
    if tag in ("defs", "title", "desc", "metadata", "lineargradient", "radialgradient"):
        return

    attrs = _extract_inline_style(elem.attrib)
    eid = attrs.get("id", "")
    active = inside_target_layer or (layer_id is None) or (eid == layer_id)

    ctx.save()
    _apply_svg_transform(ctx, attrs.get("transform"))

    op = parent_opacity * _parse_num(attrs.get("opacity"), 1.0)
    fill_cur = attrs.get("fill", parent_fill)
    stroke_cur = attrs.get("stroke", parent_stroke)
    sw_cur = _parse_num(attrs.get("stroke-width"), parent_sw)

    if tag in ("svg", "g"):
        for child in elem:
            _render_element(
                ctx, child, palette, op, fill_cur, stroke_cur, sw_cur,
                layer_id=layer_id, inside_target_layer=active if layer_id else True,
                gradients=gradients,
            )
    elif active:
        if tag == "rect":
            x, y = _parse_num(attrs.get("x")), _parse_num(attrs.get("y"))
            w, h = _parse_num(attrs.get("width")), _parse_num(attrs.get("height"))
            rx = _parse_num(attrs.get("rx"), _parse_num(attrs.get("ry"), 0.0))
            if rx > 0:
                style_lib.rounded_rect_path(ctx, x, y, w, h, rx)
            else:
                ctx.rectangle(x, y, w, h)
            _paint_shape(ctx, attrs, palette, parent_opacity, parent_fill, parent_stroke, parent_sw, gradients=gradients)
        elif tag == "circle":
            cx, cy, r = _parse_num(attrs.get("cx")), _parse_num(attrs.get("cy")), _parse_num(attrs.get("r"))
            if r > 0:
                ctx.arc(cx, cy, r, 0, 2 * math.pi)
                _paint_shape(ctx, attrs, palette, parent_opacity, parent_fill, parent_stroke, parent_sw, gradients=gradients)
        elif tag == "ellipse":
            cx, cy = _parse_num(attrs.get("cx")), _parse_num(attrs.get("cy"))
            rx, ry = _parse_num(attrs.get("rx")), _parse_num(attrs.get("ry"))
            if rx > 0 and ry > 0:
                ctx.save()
                ctx.translate(cx, cy)
                ctx.scale(rx, ry)
                ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
                ctx.restore()
                _paint_shape(ctx, attrs, palette, parent_opacity, parent_fill, parent_stroke, parent_sw, gradients=gradients)
        elif tag == "line":
            ctx.move_to(_parse_num(attrs.get("x1")), _parse_num(attrs.get("y1")))
            ctx.line_to(_parse_num(attrs.get("x2")), _parse_num(attrs.get("y2")))
            _paint_shape(ctx, attrs, palette, parent_opacity, "none", parent_stroke, parent_sw, gradients=gradients)
        elif tag in ("polyline", "polygon"):
            nums = [float(n) for n in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", attrs.get("points", ""))]
            if len(nums) >= 4:
                ctx.move_to(nums[0], nums[1])
                for i in range(2, len(nums) - 1, 2):
                    ctx.line_to(nums[i], nums[i + 1])
                if tag == "polygon":
                    ctx.close_path()
                _paint_shape(ctx, attrs, palette, parent_opacity, parent_fill, parent_stroke, parent_sw, gradients=gradients)
        elif tag == "path":
            d = attrs.get("d", "")
            if d:
                _trace_svg_path(ctx, d)
                _paint_shape(ctx, attrs, palette, parent_opacity, parent_fill, parent_stroke, parent_sw, gradients=gradients)
        elif tag == "text":
            txt = (elem.text or "").strip()
            if txt:
                x, y = _parse_num(attrs.get("x")), _parse_num(attrs.get("y"))
                fs = _parse_num(attrs.get("font-size"), 16.0)
                col = parse_color(fill_cur, palette, (20, 22, 28, 1.0))
                if col:
                    ctx.set_source_rgba(col[0] / 255.0, col[1] / 255.0, col[2] / 255.0, col[3] * op)
                ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(fs)
                ctx.move_to(x, y)
                ctx.show_text(txt)

    ctx.restore()


def render_svg_to_pil(
    svg_text: str,
    target_w: int,
    target_h: int,
    *,
    layer_id: str | None = None,
    palette_name: str | None = None,
) -> Image.Image:
    """Rasterize SVG sang ảnh PIL RGBA kích thước (target_w, target_h) với LRU cache."""
    st = style_lib.load_style()
    palette = st.get_palette(palette_name)
    svg_hash = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()[:16]
    key = (svg_hash, target_w, target_h, layer_id or "", st.style_hash)

    if key in _SVG_CACHE:
        _SVG_CACHE.move_to_end(key)
        return _SVG_CACHE[key]

    root = validate_svg_safe(svg_text)
    vb = root.attrib.get("viewBox", "")
    vb_nums = [float(n) for n in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", vb)]
    if len(vb_nums) == 4 and vb_nums[2] > 0 and vb_nums[3] > 0:
        vx, vy, vw, vh = vb_nums
    else:
        vx, vy = 0.0, 0.0
        vw = max(1.0, _parse_num(root.attrib.get("width"), float(target_w)))
        vh = max(1.0, _parse_num(root.attrib.get("height"), float(target_h)))

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, target_w), max(1, target_h))
    ctx = cairo.Context(surf)
    sx = target_w / vw
    sy = target_h / vh
    scale = min(sx, sy)
    off_x = (target_w - vw * scale) * 0.5
    off_y = (target_h - vh * scale) * 0.5
    ctx.translate(off_x - vx * scale, off_y - vy * scale)
    ctx.scale(scale, scale)

    gradients = _collect_svg_gradients(root)
    _render_element(ctx, root, palette, layer_id=layer_id, inside_target_layer=(layer_id is None), gradients=gradients)
    img = style_lib.surface_to_pil(surf)

    _SVG_CACHE[key] = img
    if len(_SVG_CACHE) > _MAX_CACHE_ITEMS:
        _SVG_CACHE.popitem(last=False)
    return img

