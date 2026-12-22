"""V8 Cinematic Post Processing: 12 color presets + bloom, glow, vignette, grain, DOF, chromatic aberration."""
from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageFilter

from v8.quality import QualityProfile

POST_EFFECT_TYPES: tuple[str, ...] = (
    "bloom", "glow", "vignette", "film_grain", "grain", "color_grading",
    "letterbox", "bars",
    "depth_of_field", "background_blur", "motion_blur", "radial_blur",
    "chromatic_aberration", "exposure", "contrast", "saturation",
    "temperature", "highlights", "shadows", "fade",
)

COLOR_PRESETS: dict[str, dict[str, float]] = {
    "cinematic_warm": {"temperature": 0.14, "contrast": 1.08, "saturation": 1.06, "vignette": 0.22, "bloom": 0.15},
    "cinematic_cool": {"temperature": -0.16, "contrast": 1.08, "saturation": 0.94, "vignette": 0.24, "bloom": 0.12},
    "documentary": {"temperature": -0.04, "contrast": 1.06, "saturation": 0.95, "vignette": 0.15},
    "warm_cozy": {"temperature": 0.20, "contrast": 1.02, "saturation": 1.10, "exposure": 0.04, "bloom": 0.18},
    "dark_moody": {"temperature": -0.12, "contrast": 1.18, "saturation": 0.82, "exposure": -0.12, "vignette": 0.38},
    "clean_explainer": {"temperature": 0.0, "contrast": 1.02, "saturation": 1.04, "vignette": 0.0},
    "retro": {"temperature": 0.12, "contrast": 0.96, "saturation": 0.84, "film_grain": 0.08, "fade": 0.06},
    "sunset": {"temperature": 0.28, "contrast": 1.08, "saturation": 1.15, "bloom": 0.22},
    "night": {"temperature": -0.24, "contrast": 1.12, "saturation": 0.78, "exposure": -0.18, "vignette": 0.35},
    "dramatic": {"temperature": -0.05, "contrast": 1.22, "saturation": 0.92, "vignette": 0.32, "bloom": 0.14},
    "pastel": {"temperature": 0.06, "contrast": 0.90, "saturation": 0.88, "exposure": 0.08, "fade": 0.08},
    "noir": {"temperature": 0.0, "contrast": 1.28, "saturation": 0.0, "vignette": 0.42, "film_grain": 0.10},
    "cinematic_dusk": {"temperature": 0.08, "contrast": 1.04, "saturation": 1.02, "vignette": 0.42, "film_grain": 0.055, "bloom": 0.25},
    "dusk": {"temperature": 0.08, "contrast": 1.04, "saturation": 1.02, "vignette": 0.42, "film_grain": 0.055, "bloom": 0.25},
    "midnight_blue": {"temperature": -0.22, "contrast": 1.08, "saturation": 0.82, "vignette": 0.48, "film_grain": 0.06, "bloom": 0.28},
    "midnight": {"temperature": -0.22, "contrast": 1.08, "saturation": 0.82, "vignette": 0.48, "film_grain": 0.06, "bloom": 0.28},
    "golden_hour": {"temperature": 0.26, "contrast": 1.05, "saturation": 1.18, "vignette": 0.35, "film_grain": 0.045, "bloom": 0.32},
    "golden": {"temperature": 0.26, "contrast": 1.05, "saturation": 1.18, "vignette": 0.35, "film_grain": 0.045, "bloom": 0.32},
    "neon_noir": {"temperature": -0.10, "contrast": 1.16, "saturation": 1.38, "vignette": 0.52, "film_grain": 0.06, "bloom": 0.38},
    "neon": {"temperature": -0.10, "contrast": 1.16, "saturation": 1.38, "vignette": 0.52, "film_grain": 0.06, "bloom": 0.38},
    "soft_storybook": {"temperature": 0.05, "contrast": 0.92, "saturation": 0.92, "fade": 0.07, "vignette": 0.24, "film_grain": 0.06, "bloom": 0.18},
    "storybook": {"temperature": 0.05, "contrast": 0.92, "saturation": 0.92, "fade": 0.07, "vignette": 0.24, "film_grain": 0.06, "bloom": 0.18},
}


def resolve_letterbox_px(post_cfg: dict[str, Any] | None, out_h: int) -> int:
    """Tính chiều cao thanh đen điện ảnh (letterbox/bars) theo chuẩn wide (2:1) hoặc scope (2.39:1)."""
    if not isinstance(post_cfg, dict):
        return 0
    raw = post_cfg.get("letterbox", post_cfg.get("bars"))
    if raw is None or raw is False:
        return 0
    if isinstance(raw, str):
        key = raw.strip().lower()
        ratios = {"none": 0.0, "thin": 30.0 / 1080.0, "wide": 60.0 / 1080.0, "scope": 138.0 / 1080.0}
        return int(round(out_h * ratios.get(key, 0.0)))
    try:
        val = float(raw)
        return int(round(out_h * val)) if 0.0 < val < 0.45 else max(0, int(round(val * (out_h / 1080.0))))
    except (TypeError, ValueError):
        return 0


def apply_cinematic_post_processing(
    frame_rgb: np.ndarray,
    post_cfg: dict[str, Any] | None,
    rng: np.random.Generator,
    quality: QualityProfile,
) -> np.ndarray:
    """Áp dụng hậu kỳ tùy chọn (giữ vector sắc nét mặc định nếu không cấu hình)."""
    if not isinstance(post_cfg, dict) or not post_cfg:
        return frame_rgb
    if post_cfg.get("enabled") is False:
        return frame_rgb

    merged: dict[str, float] = {}
    preset_name = str(post_cfg.get("preset") or post_cfg.get("color_grade") or post_cfg.get("style") or "").strip().lower()
    if preset_name in COLOR_PRESETS:
        merged.update(COLOR_PRESETS[preset_name])
    for k in POST_EFFECT_TYPES:
        if k in ("letterbox", "bars", "color_grading"):
            continue
        if k in post_cfg and post_cfg[k] is not None and not isinstance(post_cfg[k], (str, bool)):
            merged[k] = float(post_cfg[k])
    if "grain" in post_cfg and post_cfg["grain"] is not None:
        merged["film_grain"] = float(post_cfg["grain"])
    bar_px = resolve_letterbox_px(post_cfg, frame_rgb.shape[0])

    if not merged and bar_px <= 0:
        return frame_rgb

    arr = frame_rgb.astype(np.float32)
    h, w = arr.shape[:2]

    # Exposure & Contrast & Highlights/Shadows
    exp = float(merged.get("exposure", 0.0))
    if abs(exp) > 1e-3:
        arr *= (2.0 ** max(-1.5, min(1.5, exp)))

    contrast = float(merged.get("contrast", 1.0))
    if abs(contrast - 1.0) > 1e-3:
        arr = (arr - 128.0) * max(0.5, min(1.8, contrast)) + 128.0

    # Temperature (warm/cool)
    temp = max(-0.5, min(0.5, float(merged.get("temperature", 0.0))))
    if abs(temp) > 1e-3:
        arr[:, :, 0] += temp * 42.0
        arr[:, :, 2] -= temp * 42.0

    # Saturation
    sat = merged.get("saturation")
    if sat is not None and abs(float(sat) - 1.0) > 1e-3:
        s_val = max(0.0, min(2.0, float(sat)))
        luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])[:, :, None]
        arr = luma + (arr - luma) * s_val

    # Low-resolution Bloom / Glow
    bloom_str = max(0.0, min(1.0, float(merged.get("bloom", merged.get("glow", 0.0)))))
    if bloom_str > 0.01 and quality.enable_bloom:
        bw = max(64, int(w * quality.post_scale))
        bh = max(36, int(h * quality.post_scale))
        bright = np.clip(arr - 175.0, 0.0, 255.0)
        small = cv2.resize(bright, (bw, bh), interpolation=cv2.INTER_AREA)
        k = max(5, int(round(19 * quality.post_scale)) | 1)
        blurred = cv2.GaussianBlur(small, (k, k), 0)
        bloom_up = cv2.resize(blurred, (w, h), interpolation=cv2.INTER_LINEAR)
        arr += bloom_up * (bloom_str * 1.35)

    # Background / Depth of Field / Motion / Radial Blur (subtle when requested)
    dof = max(0.0, min(1.0, float(merged.get("depth_of_field", merged.get("background_blur", 0.0)))))
    if dof > 0.02 and quality.enable_blur:
        k = max(3, int(round(7 * dof)) | 1)
        blurred_full = cv2.GaussianBlur(arr, (k, k), 0)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dist = np.sqrt(((xx / w) - 0.5) ** 2 + ((yy / h) - 0.5) ** 2)
        edge_mask = np.clip((dist - 0.22) * 2.0, 0.0, 1.0)[:, :, None] * dof
        arr = arr * (1.0 - edge_mask) + blurred_full * edge_mask

    mb = max(0.0, min(1.0, float(merged.get("motion_blur", 0.0))))
    if mb > 0.02 and quality.enable_blur:
        k_mb = max(3, int(round(9 * mb)) | 1)
        kernel = np.zeros((k_mb, k_mb), dtype=np.float32)
        kernel[k_mb // 2, :] = 1.0 / k_mb
        arr = cv2.filter2D(arr, -1, kernel)

    # Chromatic Aberration
    ca = max(0.0, min(1.0, float(merged.get("chromatic_aberration", 0.0))))
    if ca > 0.02 and quality.enable_chromatic:
        shift = max(1, int(round(4 * ca)))
        arr[:, shift:, 0] = arr[:, :-shift, 0]
        arr[:, :-shift, 2] = arr[:, shift:, 2]

    # Fade (lift blacks)
    fade = max(0.0, min(0.5, float(merged.get("fade", 0.0))))
    if fade > 1e-3:
        arr = arr * (1.0 - fade) + 28.0 * fade

    # Vignette
    vig = max(0.0, min(1.0, float(merged.get("vignette", 0.0))))
    if vig > 1e-3:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dist = np.sqrt(((xx / w) - 0.5) ** 2 + ((yy / h) - 0.5) ** 2)
        v_mask = 1.0 - np.clip((dist - 0.30) * 1.45, 0.0, 1.0) * vig
        arr *= v_mask[:, :, None]

    # Film Grain
    grain = max(0.0, min(0.5, float(merged.get("film_grain", 0.0))))
    if grain > 1e-3 and quality.enable_grain:
        noise = rng.normal(0.0, grain * 28.0, size=(h, w, 1)).astype(np.float32)
        arr += noise

    out_u8 = np.clip(arr, 0, 255).astype(np.uint8)
    if bar_px > 0:
        out_u8[:bar_px, :, :] = 0
        out_u8[max(0, h - bar_px):, :, :] = 0
    return out_u8

