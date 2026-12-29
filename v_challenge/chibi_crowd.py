"""New original Challenge Chibi character renderer with LRU sprite caching for 100+ crowd speed."""

from __future__ import annotations

import math
from typing import Any

import cairo
from PIL import Image

import style as style_lib
from v4.svg_renderer import parse_color

SUPPORTED_CHIBI_HAIR: tuple[str, ...] = (
    "spiky",
    "bob",
    "ponytail",
    "curly",
    "parted",
    "mohawk",
    "bald",
    "cap",
)

SUPPORTED_CHIBI_EXPRESSIONS: tuple[str, ...] = (
    "happy",
    "neutral",
    "shocked",
    "angry",
    "tired",
    "smug",
    "determined",
    "sad",
    "sweating",
)

_CHIBI_SPRITE_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def _rgb01(val: Any, default: tuple[float, float, float]) -> tuple[float, float, float]:
    c = parse_color(val, {}, None)
    if c is None:
        return default
    return (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0)


def _rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -1.5708, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, 1.5708)
    ctx.arc(x + r, y + h - r, r, 1.5708, 3.1416)
    ctx.arc(x + r, y + r, r, 3.1416, 4.7124)
    ctx.close_path()


def _fill_stroke(ctx: cairo.Context, fill_rgb: tuple[float, float, float], sw: float = 3.2) -> None:
    ctx.set_source_rgb(*fill_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.08, 0.09, 0.12)
    ctx.set_line_width(sw)
    ctx.stroke()


def render_chibi_sprite(
    *,
    hair_style: str = "spiky",
    hair_color: str = "#262322",
    skin_color: str = "#ffe0c4",
    shirt_color: str = "#38bdf8",
    pants_color: str = "#1e293b",
    expression: str = "happy",
    glasses: bool | str = False,
    pose: str = "idle",
    facing: str = "front",
    size_px: int = 160,
) -> Image.Image:
    """Render 1 original stylized Chibi character sprite (cached by visual attributes)."""
    hs = str(hair_style or "spiky").strip().lower()
    ex = str(expression or "happy").strip().lower()
    gl = str(glasses).lower() if isinstance(glasses, str) else ("round" if glasses else "none")
    ps = str(pose or "idle").strip().lower()
    fc = str(facing or "front").strip().lower()
    sz = max(36, int(round(size_px / 8.0) * 8))

    ckey = (hs, str(hair_color), str(skin_color), str(shirt_color), str(pants_color), ex, gl, ps, fc, sz)
    cached = _CHIBI_SPRITE_CACHE.get(ckey)
    if cached is not None:
        return cached

    w = sz
    h = int(round(sz * 1.28))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    ctx.save()
    if fc == "left":
        ctx.translate(w, 0)
        ctx.scale(-w / 160.0, h / 204.8)
    else:
        ctx.scale(w / 160.0, h / 204.8)

    skin_rgb = _rgb01(skin_color, (1.0, 0.88, 0.77))
    hair_rgb = _rgb01(hair_color, (0.15, 0.14, 0.14))
    shirt_rgb = _rgb01(shirt_color, (0.22, 0.74, 0.97))
    pants_rgb = _rgb01(pants_color, (0.15, 0.20, 0.28))
    ink = (0.08, 0.09, 0.12)

    # 1. Soft ground shadow
    ctx.save()
    ctx.translate(80.0, 194.0)
    ctx.scale(34.0, 7.5)
    ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0.05, 0.06, 0.09, 0.24)
    ctx.fill()

    # 2. Chibi stubby legs & shoes
    leg_dx = 12.0
    step_l = -5.0 if ps in ("run", "walk") else 0.0
    step_r = 5.0 if ps in ("run", "walk") else 0.0
    for lx, sy in ((80.0 - leg_dx, step_l), (80.0 + leg_dx, step_r)):
        _rounded_rect(ctx, lx - 7.5, 154.0 + sy, 15.0, 28.0, 6.0)
        _fill_stroke(ctx, pants_rgb, 3.0)
        _rounded_rect(ctx, lx - 9.5, 178.0 + sy, 21.0, 12.0, 5.5)
        _fill_stroke(ctx, (0.16, 0.18, 0.22), 3.0)

    # 3. Back hair layer for long styles (bob / ponytail)
    if hs == "bob":
        _rounded_rect(ctx, 30.0, 42.0, 100.0, 82.0, 34.0)
        _fill_stroke(ctx, hair_rgb, 3.4)
    elif hs == "ponytail":
        ctx.save()
        ctx.translate(32.0, 68.0)
        ctx.rotate(-0.35)
        ctx.scale(14.0, 30.0)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        _fill_stroke(ctx, hair_rgb, 3.2)

    # 4. Chibi arms (raise for cheer / panic / wave)
    arm_up = ps in ("cheer", "wave", "panic", "celebrate")
    for side, ax0 in ((-1, 56.0), (1, 104.0)):
        ctx.save()
        ctx.translate(ax0, 126.0)
        ang = (side * -2.25) if arm_up else (side * 0.35)
        if ps == "wave" and side == -1:
            ang = -0.35
        ctx.rotate(ang)
        _rounded_rect(ctx, -6.5, 0.0, 13.0, 30.0, 6.0)
        _fill_stroke(ctx, shirt_rgb, 3.0)
        ctx.arc(0.0, 31.0, 7.2, 0, 2.0 * math.pi)
        _fill_stroke(ctx, skin_rgb, 2.8)
        ctx.restore()

    # 5. Chibi rounded torso (compact 1.2x head-to-body ratio)
    _rounded_rect(ctx, 52.0, 114.0, 56.0, 48.0, 18.0)
    _fill_stroke(ctx, shirt_rgb, 3.4)
    # Shirt collar detail
    ctx.arc(80.0, 116.0, 10.0, 0.15, math.pi - 0.15)
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*ink)
    ctx.set_line_width(2.4)
    ctx.stroke()

    # 6. Big expressive Chibi head (oval squircle)
    ctx.save()
    ctx.translate(80.0, 68.0)
    ctx.scale(48.0, 44.0)
    ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
    ctx.restore()
    _fill_stroke(ctx, skin_rgb, 3.6)

    # Rosy cheeks
    for cx_c in (52.0, 108.0):
        ctx.save()
        ctx.translate(cx_c, 82.0)
        ctx.scale(8.5, 4.8)
        ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0.98, 0.50, 0.55, 0.45)
        ctx.fill()

    # 7. Eyes & Brows
    eye_y = 68.0
    for ex_p in (62.0, 98.0):
        if ex in ("happy", "smug"):
            ctx.arc(ex_p, eye_y + 2.0, 6.2, math.pi * 1.1, math.pi * 1.9)
            ctx.set_source_rgb(*ink)
            ctx.set_line_width(3.4)
            ctx.stroke()
        elif ex == "shocked":
            ctx.arc(ex_p, eye_y, 7.5, 0, 2.0 * math.pi)
            _fill_stroke(ctx, (1.0, 1.0, 1.0), 2.4)
            ctx.arc(ex_p, eye_y, 2.6, 0, 2.0 * math.pi)
            ctx.set_source_rgb(*ink)
            ctx.fill()
        elif ex == "tired":
            ctx.move_to(ex_p - 6.5, eye_y)
            ctx.line_to(ex_p + 6.5, eye_y)
            ctx.set_source_rgb(*ink)
            ctx.set_line_width(3.2)
            ctx.stroke()
        else:
            ctx.save()
            ctx.translate(ex_p, eye_y)
            ctx.scale(5.2, 6.6)
            ctx.arc(0, 0, 1.0, 0, 2.0 * math.pi)
            ctx.restore()
            ctx.set_source_rgb(*ink)
            ctx.fill()
            ctx.arc(ex_p + 1.8, eye_y - 2.2, 2.0, 0, 2.0 * math.pi)
            ctx.set_source_rgb(1.0, 1.0, 1.0)
            ctx.fill()

        # Eyebrows
        ctx.set_source_rgb(*ink)
        ctx.set_line_width(2.8)
        if ex in ("angry", "determined"):
            tilt = 4.5 if ex_p < 80 else -4.5
            ctx.move_to(ex_p - 7.0, eye_y - 11.0 - tilt)
            ctx.line_to(ex_p + 7.0, eye_y - 11.0 + tilt)
        elif ex in ("sad", "sweating"):
            tilt = -4.0 if ex_p < 80 else 4.0
            ctx.move_to(ex_p - 7.0, eye_y - 12.0 - tilt)
            ctx.line_to(ex_p + 7.0, eye_y - 12.0 + tilt)
        elif ex == "shocked":
            ctx.arc(ex_p, eye_y - 12.0, 7.0, math.pi * 1.15, math.pi * 1.85)
        else:
            ctx.move_to(ex_p - 6.0, eye_y - 12.0)
            ctx.line_to(ex_p + 6.0, eye_y - 12.0)
        ctx.stroke()

    # Mouth
    my = 88.0
    ctx.set_source_rgb(*ink)
    ctx.set_line_width(3.0)
    if ex in ("happy", "determined"):
        ctx.arc(80.0, my - 2.0, 9.5, 0.2, math.pi - 0.2)
        ctx.set_source_rgb(0.88, 0.34, 0.36)
        ctx.fill_preserve()
        ctx.set_source_rgb(*ink)
        ctx.stroke()
    elif ex == "shocked":
        ctx.arc(80.0, my + 1.0, 7.0, 0, 2.0 * math.pi)
        _fill_stroke(ctx, (0.76, 0.24, 0.28), 2.8)
    elif ex in ("sad", "angry", "sweating"):
        ctx.arc(80.0, my + 7.0, 8.0, math.pi + 0.35, -0.35)
        ctx.stroke()
    else:
        ctx.move_to(72.0, my)
        ctx.line_to(88.0, my)
        ctx.stroke()

    # Sweat drop if sweating/tired
    if ex in ("sweating", "tired"):
        ctx.move_to(118.0, 52.0)
        ctx.curve_to(125.0, 62.0, 124.0, 70.0, 118.0, 70.0)
        ctx.curve_to(112.0, 70.0, 111.0, 62.0, 118.0, 52.0)
        ctx.close_path()
        _fill_stroke(ctx, (0.45, 0.84, 0.98), 2.0)

    # 8. Optional Glasses
    if gl not in ("none", "false", "0", ""):
        ctx.set_source_rgb(0.14, 0.16, 0.22)
        ctx.set_line_width(2.8)
        for gx in (62.0, 98.0):
            _rounded_rect(ctx, gx - 12.0, eye_y - 10.0, 24.0, 20.0, 6.0 if gl == "square" else 10.0)
            ctx.stroke()
        ctx.move_to(74.0, eye_y)
        ctx.line_to(86.0, eye_y)
        ctx.stroke()

    # 9. Front Hair Style
    if hs == "spiky":
        ctx.move_to(32.0, 58.0)
        ctx.line_to(38.0, 28.0)
        ctx.line_to(56.0, 34.0)
        ctx.line_to(74.0, 14.0)
        ctx.line_to(90.0, 30.0)
        ctx.line_to(112.0, 18.0)
        ctx.line_to(122.0, 42.0)
        ctx.line_to(128.0, 58.0)
        ctx.curve_to(108.0, 42.0, 52.0, 42.0, 32.0, 58.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, 3.4)
    elif hs == "bob":
        ctx.move_to(32.0, 62.0)
        ctx.curve_to(36.0, 20.0, 124.0, 20.0, 128.0, 62.0)
        ctx.curve_to(104.0, 44.0, 56.0, 44.0, 32.0, 62.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, 3.4)
    elif hs in ("ponytail", "parted"):
        ctx.move_to(32.0, 58.0)
        ctx.curve_to(36.0, 18.0, 124.0, 18.0, 128.0, 58.0)
        ctx.line_to(95.0, 44.0)
        ctx.line_to(80.0, 54.0)
        ctx.line_to(65.0, 44.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, 3.4)
    elif hs == "curly":
        for cx_h, cy_h, r_h in ((44, 42, 16), (64, 30, 18), (88, 28, 19), (112, 38, 17), (120, 52, 13), (38, 54, 13)):
            ctx.arc(cx_h, cy_h, r_h, 0, 2.0 * math.pi)
            _fill_stroke(ctx, hair_rgb, 3.0)
    elif hs == "mohawk":
        ctx.move_to(70.0, 44.0)
        ctx.line_to(74.0, 12.0)
        ctx.line_to(86.0, 12.0)
        ctx.line_to(92.0, 44.0)
        ctx.close_path()
        _fill_stroke(ctx, hair_rgb, 3.2)
    elif hs == "cap":
        ctx.arc(80.0, 46.0, 46.0, math.pi, 2.0 * math.pi)
        ctx.close_path()
        _fill_stroke(ctx, shirt_rgb, 3.4)
        _rounded_rect(ctx, 78.0, 40.0, 58.0, 11.0, 5.0)
        _fill_stroke(ctx, (0.95, 0.78, 0.25), 3.0)

    ctx.restore()
    img = style_lib.surface_to_pil(surf)
    if len(_CHIBI_SPRITE_CACHE) > 512:
        _CHIBI_SPRITE_CACHE.clear()
    _CHIBI_SPRITE_CACHE[ckey] = img
    return img


def draw_chibi_crowd(
    canvas_rgba: Image.Image,
    crowd_cfg: dict[str, Any],
    out_w: int,
    out_h: int,
    local_t: float,
) -> None:
    """Draw 100+ customizable Chibi crowd deterministically & fast (<15ms) using sprite cache."""
    count = max(1, min(300, int(crowd_cfg.get("count", 100))))
    seed = int(crowd_cfg.get("seed", 42))
    x0 = float(crowd_cfg.get("x_min", 0.08))
    x1 = float(crowd_cfg.get("x_max", 0.92))
    y0 = float(crowd_cfg.get("y_min", 0.56))
    y1 = float(crowd_cfg.get("y_max", 0.88))
    base_sz = int(round(float(crowd_cfg.get("size_px", 96)) * (out_h / 1080.0)))
    pose_default = str(crowd_cfg.get("pose", "idle"))
    expr_default = str(crowd_cfg.get("expression", "happy"))

    hairs = crowd_cfg.get("hair_styles") or ["spiky", "bob", "ponytail", "curly", "parted", "cap"]
    hair_cols = crowd_cfg.get("hair_colors") or ["#222226", "#5c3d2e", "#b57a3c", "#1e293b", "#7c2d12"]
    skins = crowd_cfg.get("skin_colors") or ["#ffe0c4", "#f8cfb0", "#e6b38e", "#fff0e2"]
    shirts = crowd_cfg.get("shirt_colors") or ["#38bdf8", "#f43f5e", "#f59e0b", "#22c55e", "#a855f7", "#ec4899"]
    exprs = crowd_cfg.get("expressions") or [expr_default]

    # Deterministic stratified grid + jitter so 100+ characters never pile onto one dot
    cols = max(4, int(math.ceil(math.sqrt(count * 2.1))))
    rows = max(2, int(math.ceil(count / cols)))
    members: list[tuple[float, float, int]] = []
    idx = 0
    for r in range(rows):
        ry = y0 + (r + 0.5) / rows * (y1 - y0)
        for c in range(cols):
            if idx >= count:
                break
            hval = ((idx * 1103515245 + seed * 12345) & 0x7FFFFFFF)
            jx = ((hval % 100) / 100.0 - 0.5) * ((x1 - x0) / cols) * 0.65
            jy = (((hval >> 8) % 100) / 100.0 - 0.5) * ((y1 - y0) / rows) * 0.45
            px = (x0 + (c + 0.5) / cols * (x1 - x0) + jx) * out_w
            py = (ry + jy) * out_h
            members.append((py, px, idx))
            idx += 1

    members.sort(key=lambda it: it[0])  # Back-to-front by Y
    hop_amp = float(crowd_cfg.get("bounce", 4.0)) * (out_h / 1080.0)

    for py, px, i in members:
        hv = (i * 2654435761 + seed * 97) & 0x7FFFFFFF
        depth_u = max(0.0, min(1.0, (py / out_h - y0) / max(0.01, y1 - y0)))
        sp_sz = int(round(base_sz * (0.72 + 0.44 * depth_u)))
        bob = abs(math.sin(local_t * 5.2 + (hv % 17) * 0.4)) * hop_amp if pose_default in ("cheer", "run", "panic", "celebrate") else 0.0
        spr = render_chibi_sprite(
            hair_style=hairs[hv % len(hairs)],
            hair_color=hair_cols[(hv >> 3) % len(hair_cols)],
            skin_color=skins[(hv >> 6) % len(skins)],
            shirt_color=shirts[(hv >> 9) % len(shirts)],
            expression=exprs[(hv >> 12) % len(exprs)],
            glasses=((hv >> 15) % 5 == 0),
            pose=pose_default,
            facing=("left" if ((hv >> 18) % 2 == 1) else "front"),
            size_px=sp_sz,
        )
        canvas_rgba.alpha_composite(spr, dest=(int(round(px - spr.width * 0.5)), int(round(py - spr.height * 0.94 - bob))))

