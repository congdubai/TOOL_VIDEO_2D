"""Cinematic 2.5D Character Shading: Directional Soft Side Shadow & Warm Lamp Rim Light."""

from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageFilter

from v4.svg_renderer import parse_color


def apply_character_25d_lighting(
    char_rgba: Image.Image,
    cfg: dict[str, Any] | bool | None,
) -> Image.Image:
    """Apply subtle directional one-sided soft shadow + colored rim light to a 2D character RGBA patch.

    Preserves crisp black outlines and alpha channel cleanly.
    """
    if not cfg:
        return char_rgba
    d = cfg if isinstance(cfg, dict) else {}
    rim_strength = float(d.get("rim_strength", 0.58))
    shadow_strength = float(d.get("shadow_strength", 0.18))
    if rim_strength <= 0.01 and shadow_strength <= 0.01:
        return char_rgba

    # Light direction in image coordinates: (-1, -0.3) = light from top-left, (1, -0.3) = light from top-right
    ldir = d.get("light_dir", (-1.0, -0.25))
    lx = float(ldir[0]) if isinstance(ldir, (list, tuple)) and len(ldir) >= 1 else -1.0
    ly = float(ldir[1]) if isinstance(ldir, (list, tuple)) and len(ldir) >= 2 else -0.25
    lnorm = max(1e-4, (lx * lx + ly * ly) ** 0.5)
    lx, ly = lx / lnorm, ly / lnorm

    rim_parsed = parse_color(d.get("rim_color", "#FFD996"), {}, None)
    rim_rgb = np.array(rim_parsed[:3] if rim_parsed else (255, 217, 150), dtype=np.float32)

    arr = np.array(char_rgba, dtype=np.float32)
    h, w = arr.shape[:2]
    alpha = arr[:, :, 3]
    mask = alpha > 16.0
    if not np.any(mask):
        return char_rgba

    rgb = arr[:, :, :3]
    # Keep dark cartoon ink outlines untouched so lines stay razor-sharp
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    non_ink = np.clip((luma - 38.0) / 48.0, 0.0, 1.0)

    # 1. Directional soft one-sided shadow across the character's bounding box
    if shadow_strength > 0.01:
        ys, xs = np.nonzero(mask)
        x0, x1 = int(xs.min()), int(xs.max())
        span_x = max(1.0, float(x1 - x0))
        gx = np.linspace(0.0, 1.0, w, dtype=np.float32)
        u_x = np.clip((gx - x0) / span_x, 0.0, 1.0)
        # If light comes from left (lx < 0), right side (u_x -> 1) receives soft warm-cool shadow
        shad_ramp = u_x if lx <= 0.0 else (1.0 - u_x)
        # Smooth cubic ramp so lit half is clean and shadow wraps softly on the far third
        shad_w = np.clip((shad_ramp - 0.35) / 0.65, 0.0, 1.0) ** 1.4
        shad_2d = (shad_w[None, :] * shadow_strength * non_ink)[:, :, None]
        # Subtle warm-indigo shadow tint (richer than flat grey)
        shadow_tint = np.array([0.82, 0.84, 0.94], dtype=np.float32)[None, None, :]
        rgb = rgb * (1.0 - shad_2d * (1.0 - shadow_tint))

    # 2. Warm rim light along the lit silhouette edge
    if rim_strength > 0.01:
        shift_px = max(3, int(round(min(w, h) * 0.016)))
        sx = int(round(-lx * shift_px))
        sy = int(round(-ly * shift_px))
        a_norm = alpha / 255.0
        shifted = np.zeros_like(a_norm)
        src_y0 = max(0, -sy)
        src_y1 = min(h, h - sy)
        src_x0 = max(0, -sx)
        src_x1 = min(w, w - sx)
        dst_y0 = max(0, sy)
        dst_y1 = min(h, h + sy)
        dst_x0 = max(0, sx)
        dst_x1 = min(w, w + sx)
        if dst_y1 > dst_y0 and dst_x1 > dst_x0:
            shifted[dst_y0:dst_y1, dst_x0:dst_x1] = a_norm[src_y0:src_y1, src_x0:src_x1]
        rim_raw = np.clip(a_norm - shifted, 0.0, 1.0)
        rim_img = Image.fromarray((rim_raw * 255.0).astype(np.uint8), mode="L").filter(
            ImageFilter.GaussianBlur(radius=1.6)
        )
        rim_soft = (np.array(rim_img, dtype=np.float32) / 255.0) * a_norm * non_ink
        rim_w = np.clip(rim_soft * rim_strength * 1.45, 0.0, 0.82)[:, :, None]
        rgb = rgb * (1.0 - rim_w) + rim_rgb[None, None, :] * rim_w

    out = np.empty_like(arr, dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")

