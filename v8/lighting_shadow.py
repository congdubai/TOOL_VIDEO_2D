"""V8 Dynamic Lighting & Shadow System (15 light types + 7 dynamic shadow types)."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LIGHT_TYPES: tuple[str, ...] = (
    "ambient_light", "point_light", "spot_light", "directional_light",
    "area_light", "rim_light", "light_cone", "god_rays", "window_light",
    "screen_light", "neon_glow", "flickering_light", "pulsing_light",
    "moving_light", "day_night_lighting", "light_pool",
)

SHADOW_TYPES: tuple[str, ...] = (
    "contact_shadow", "soft_shadow", "drop_shadow", "ambient_shadow",
    "ground_shadow", "long_shadow", "dynamic_character_shadow",
)


def _parse_rgb(val: Any, default: tuple[int, int, int] = (255, 224, 175)) -> tuple[int, int, int]:
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        return (int(val[0]) & 255, int(val[1]) & 255, int(val[2]) & 255)
    if isinstance(val, str) and val.startswith("#") and len(val) in (7, 9):
        return (int(val[1:3], 16), int(val[3:5], 16), int(val[5:7], 16))
    return default


def _to_px(val: float, size: int) -> float:
    return val * size if abs(val) <= 1.5 else val


_STATIC_LIGHT_CACHE: dict[tuple[Any, ...], tuple[float, np.ndarray, np.ndarray]] = {}
_STATIC_SHADOW_CACHE: dict[tuple[Any, ...], Image.Image] = {}
_MGRID_CACHE: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}


def _get_mgrid(lh: int, lw: int) -> tuple[np.ndarray, np.ndarray]:
    key = (lh, lw)
    if key not in _MGRID_CACHE:
        yy, xx = np.mgrid[0:lh, 0:lw].astype(np.float32)
        _MGRID_CACHE[key] = (yy, xx)
    return _MGRID_CACHE[key]


def _lights_are_static(active_lights: list[dict[str, Any]]) -> bool:
    for lg in active_lights:
        lt = str(lg.get("type", "point_light")).strip().lower()
        if lt in ("moving_light", "flickering_light", "pulsing_light", "day_night_lighting", "god_rays"):
            return False
        if lg.get("target_id") or "start_t" in lg or "end_t" in lg:
            return False
    return True


def compute_light_maps(
    lights: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
    *,
    char_centers: dict[str, tuple[float, float]] | None = None,
    obj_centers: dict[str, tuple[float, float]] | None = None,
) -> tuple[float, np.ndarray, np.ndarray] | None:
    """Tính (hoặc lấy từ cache) darkness_alpha, ambient_tint (lh,lw,3), add_light (lh,lw,3)."""
    active_lights = [l for l in (lights or []) if isinstance(l, dict) and bool(l.get("enabled", True))]
    if not active_lights:
        return None

    lw = max(64, out_w // 4)
    lh = max(36, out_h // 4)
    is_static = _lights_are_static(active_lights)
    cache_key: tuple[Any, ...] | None = None
    if is_static:
        import json as _json
        cache_key = (lw, lh, _json.dumps(active_lights, sort_keys=True, default=str))
        if cache_key in _STATIC_LIGHT_CACHE:
            return _STATIC_LIGHT_CACHE[cache_key]

    sx = lw / float(out_w)
    sy = lh / float(out_h)

    darkness_alpha = 0.0
    ambient_tint = np.zeros((lh, lw, 3), dtype=np.float32)
    add_light = np.zeros((lh, lw, 3), dtype=np.float32)
    yy, xx = _get_mgrid(lh, lw)

    for idx, light in enumerate(active_lights):
        ltype = str(light.get("type", "point_light")).strip().lower()
        if ltype not in LIGHT_TYPES:
            continue
        t0 = float(light.get("start_t", 0.0))
        t1 = float(light.get("end_t", scene_dur))
        if local_t < t0 or local_t > t1:
            continue

        intensity = max(0.0, min(2.5, float(light.get("intensity", 0.8))))
        rgb = np.array(_parse_rgb(light.get("color"), (255, 224, 170)), dtype=np.float32)
        softness = max(0.2, min(3.0, float(light.get("softness", 1.0))))
        radius = float(light.get("radius", 0.35))
        rad_px = (_to_px(radius, max(out_w, out_h))) * sx

        # Resolve target position if attached
        tx_px, ty_px = _to_px(float(light.get("x", 0.5)), out_w), _to_px(float(light.get("y", 0.5)), out_h)
        tid = light.get("target_id")
        if tid:
            if char_centers and str(tid) in char_centers:
                tx_px, ty_px = char_centers[str(tid)]
            elif obj_centers and str(tid) in obj_centers:
                tx_px, ty_px = obj_centers[str(tid)]
            tx_px += float(light.get("offset_x", 0.0)) * out_w
            ty_px += float(light.get("offset_y", 0.0)) * out_h

        if ltype == "moving_light":
            tx_px += math.sin(local_t * float(light.get("speed", 1.2))) * out_w * 0.18
        if ltype == "flickering_light":
            freq = float(light.get("flicker_freq", 11.0))
            intensity *= 0.65 + 0.35 * math.sin(local_t * freq + idx) * math.cos(local_t * freq * 0.43)
        elif ltype == "pulsing_light":
            freq = float(light.get("pulse_freq", 2.5))
            intensity *= 0.60 + 0.40 * (0.5 + 0.5 * math.sin(local_t * freq * math.tau))

        cx, cy = tx_px * sx, ty_px * sy

        if ltype == "ambient_light":
            dark_amt = max(0.0, min(0.85, float(light.get("darkness", 0.35)))) * min(1.5, intensity)
            darkness_alpha = max(darkness_alpha, dark_amt)
            ambient_tint += rgb[None, None, :] * (intensity * 0.18)

        elif ltype == "day_night_lighting":
            u_dn = max(0.0, min(1.0, (local_t - t0) / max(0.01, t1 - t0)))
            night_strength = u_dn if str(light.get("direction", "day_to_night")) != "night_to_day" else (1.0 - u_dn)
            darkness_alpha = max(darkness_alpha, 0.52 * night_strength * min(1.4, intensity))
            cool = np.array([45.0, 72.0, 145.0], dtype=np.float32)
            ambient_tint += cool[None, None, :] * (0.28 * night_strength)

        elif ltype == "light_pool":
            aspect_y = max(0.10, min(1.0, float(light.get("aspect_y", 0.22))))
            dist = np.sqrt((xx - cx) ** 2 + ((yy - cy) / aspect_y) ** 2)
            falloff = np.clip(1.0 - dist / max(8.0, rad_px), 0.0, 1.0) ** (1.5 / softness)
            add_light += falloff[:, :, None] * rgb[None, None, :] * (intensity * 0.44)

        elif ltype in ("point_light", "screen_light", "neon_glow", "flickering_light", "pulsing_light", "moving_light", "area_light", "rim_light"):
            dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
            falloff = np.clip(1.0 - dist / max(8.0, rad_px), 0.0, 1.0) ** (1.6 / softness)
            if ltype == "rim_light":
                ring = np.exp(-((dist - rad_px * 0.65) ** 2) / max(12.0, (rad_px * 0.22) ** 2))
                falloff = np.clip(ring * 0.9, 0.0, 1.0)
            add_light += falloff[:, :, None] * rgb[None, None, :] * (intensity * 0.48)

        elif ltype in ("spot_light", "light_cone", "window_light", "god_rays", "directional_light"):
            ang = math.radians(float(light.get("angle", 65.0 if ltype in ("window_light", "god_rays") else 90.0)))
            cone_half = math.radians(max(8.0, min(85.0, float(light.get("spread", 28.0)))))
            dx = xx - cx
            dy = yy - cy
            dist = np.sqrt(dx * dx + dy * dy) + 1e-4
            dir_x, dir_y = math.cos(ang), math.sin(ang)
            cos_a = np.clip((dx * dir_x + dy * dir_y) / dist, -1.0, 1.0)
            ang_diff = np.arccos(cos_a)
            cone_mask = np.clip(1.0 - (ang_diff / max(0.05, cone_half)), 0.0, 1.0) ** (1.4 / softness)
            dist_mask = np.clip(1.0 - dist / max(12.0, rad_px * 1.6), 0.0, 1.0)
            beam = cone_mask * dist_mask
            if ltype == "god_rays":
                rays = 0.55 + 0.45 * np.sin(ang_diff * 18.0 + local_t * 0.7)
                beam *= rays
            add_light += beam[:, :, None] * rgb[None, None, :] * (intensity * 0.52)

    if cache_key is not None:
        if len(_STATIC_LIGHT_CACHE) > 64:
            _STATIC_LIGHT_CACHE.clear()
        _STATIC_LIGHT_CACHE[cache_key] = (darkness_alpha, ambient_tint, add_light)
    return darkness_alpha, ambient_tint, add_light


def apply_dynamic_lighting(
    canvas_rgba: Image.Image,
    lights: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
    *,
    char_centers: dict[str, tuple[float, float]] | None = None,
    obj_centers: dict[str, tuple[float, float]] | None = None,
) -> Image.Image:
    """Áp dụng hệ thống ánh sáng cục bộ đa nguồn sáng + day/night lên canvas RGBA (CPU fallback)."""
    maps = compute_light_maps(
        lights, out_w, out_h, local_t, scene_dur,
        char_centers=char_centers, obj_centers=obj_centers,
    )
    if maps is None:
        return canvas_rgba
    darkness_alpha, ambient_tint, add_light = maps

    base = np.asarray(canvas_rgba.convert("RGBA"), dtype=np.float32)
    # Upscale light buffers smoothly
    if darkness_alpha > 1e-3:
        base[:, :, :3] *= (1.0 - darkness_alpha)
    if np.any(ambient_tint > 0.1):
        amb_full = np.asarray(
            Image.fromarray(np.clip(ambient_tint, 0, 255).astype(np.uint8), mode="RGB").resize((out_w, out_h), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
        base[:, :, :3] = np.clip(base[:, :, :3] + amb_full * 0.35, 0.0, 255.0)
    if np.any(add_light > 0.5):
        light_full = np.asarray(
            Image.fromarray(np.clip(add_light, 0, 255).astype(np.uint8), mode="RGB").resize((out_w, out_h), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
        # Screen-style additive blend without blowing out vector outlines
        base[:, :, :3] = np.clip(base[:, :, :3] + light_full * (1.0 - base[:, :, :3] / 290.0), 0.0, 255.0)

    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGBA")


def render_dynamic_shadows_layer(
    shadows: list[dict[str, Any]],
    char_meta: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    *,
    shadow_softness: float = 1.0,
) -> Image.Image | None:
    """Render 1 layer bóng đổ duy nhất (chống chồng bóng bẩn) cho characters & objects (có cache & bbox blur)."""
    active = [s for s in (shadows or []) if isinstance(s, dict) and bool(s.get("enabled", True))]
    if not active or not char_meta:
        return None

    import json as _json
    blur_r = max(1, int(round(5 * shadow_softness)))
    meta_sig = tuple((str(c.get("id", "")), round(float(c["foot_xy"][0]), 1), round(float(c["foot_xy"][1]), 1), round(float(c.get("scale", 1.0)), 2)) for c in char_meta)
    skey = (out_w, out_h, blur_r, meta_sig, _json.dumps(active, sort_keys=True, default=str))
    cached = _STATIC_SHADOW_CACHE.get(skey)
    if cached is not None:
        return cached

    layer = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    # Deduplicate per character so shadows never stack darkly
    drawn_chars: set[str] = set()
    for sh in active:
        stype = str(sh.get("type", "contact_shadow")).strip().lower()
        if stype not in SHADOW_TYPES:
            continue
        opacity = max(0.05, min(0.85, float(sh.get("opacity", 0.28))))
        angle_deg = float(sh.get("angle", 25.0))
        length_mul = max(0.2, min(3.0, float(sh.get("length", 1.4 if stype == "long_shadow" else 0.7))))
        col = _parse_rgb(sh.get("color"), (18, 22, 32))
        target_id = sh.get("target_id")

        for cm in char_meta:
            cid = str(cm.get("id", ""))
            if target_id and str(target_id) != cid:
                continue
            if cid in drawn_chars and stype != "long_shadow":
                continue
            drawn_chars.add(cid)
            fx, fy = cm["foot_xy"]
            sc = float(cm.get("scale", 1.0))
            rx = max(18.0, 38.0 * sc)
            ry = max(6.0, 11.0 * sc)
            a = int(255 * opacity)
            if stype in ("long_shadow", "dynamic_character_shadow", "ground_shadow"):
                dx = math.sin(math.radians(angle_deg)) * 65.0 * length_mul * sc
                dy = math.cos(math.radians(angle_deg)) * 22.0 * length_mul * sc
                pts = [(fx - rx * 0.65, fy), (fx + rx * 0.65, fy), (fx + dx + rx * 0.45, fy + dy), (fx + dx - rx * 0.45, fy + dy)]
                draw.polygon(pts, fill=(*col, int(a * 0.75)))
            draw.ellipse([fx - rx, fy - ry, fx + rx, fy + ry], fill=(*col, a))

    bbox = layer.getbbox()
    if bbox is not None:
        pad = blur_r * 3
        bx0 = max(0, bbox[0] - pad)
        by0 = max(0, bbox[1] - pad)
        bx1 = min(out_w, bbox[2] + pad)
        by1 = min(out_h, bbox[3] + pad)
        cropped = layer.crop((bx0, by0, bx1, by1)).filter(ImageFilter.GaussianBlur(radius=blur_r))
        layer.paste(cropped, (bx0, by0))
    if len(_STATIC_SHADOW_CACHE) > 64:
        _STATIC_SHADOW_CACHE.clear()
    _STATIC_SHADOW_CACHE[skey] = layer
    return layer

