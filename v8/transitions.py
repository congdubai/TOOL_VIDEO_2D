"""V8 Professional Scene Transition Engine (24 transitions, exact timeline-preserving)."""
from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw

TRANSITION_TYPES: tuple[str, ...] = (
    "cut", "crossfade", "dip_to_black", "dip_to_white", "flash",
    "slide_left", "slide_right", "slide_up", "slide_down", "wipe",
    "circle_reveal", "iris_reveal", "mask_reveal", "zoom_in", "zoom_out",
    "whip_pan", "blur_transition", "spin_transition", "push_transition",
    "match_cut", "glitch_transition", "pixel_dissolve", "radial_wipe",
    "diagonal_wipe",
)


def _ease(t: float, easing: str = "ease_in_out") -> float:
    t = max(0.0, min(1.0, float(t)))
    if easing == "linear":
        return t
    if easing == "ease_in":
        return t * t
    if easing == "ease_out":
        return 1.0 - (1.0 - t) ** 2
    return t * t * (3.0 - 2.0 * t)


def apply_v8_transition(
    prev_frame: np.ndarray | None,
    curr_frame: np.ndarray,
    transition_cfg: str | dict[str, Any],
    u: float,
) -> np.ndarray:
    """Blend giữa prev_frame và curr_frame trong đúng khung thời gian của scene mới."""
    if prev_frame is None:
        return curr_frame
    if isinstance(transition_cfg, dict):
        ttype = str(transition_cfg.get("type", "crossfade")).strip().lower()
        easing = str(transition_cfg.get("easing", "ease_in_out")).strip().lower()
        intensity = float(transition_cfg.get("intensity", 1.0))
        color = transition_cfg.get("color")
    else:
        ttype = str(transition_cfg or "cut").strip().lower()
        easing = "ease_in_out"
        intensity = 1.0
        color = None

    if ttype in ("cut", "match_cut") or u >= 1.0:
        return curr_frame
    if prev_frame.shape != curr_frame.shape:
        prev_frame = cv2.resize(prev_frame, (curr_frame.shape[1], curr_frame.shape[0]))

    t = _ease(u, easing)
    h, w = curr_frame.shape[:2]

    if ttype in ("crossfade", "fade"):
        return cv2.addWeighted(prev_frame, 1.0 - t, curr_frame, t, 0.0)

    if ttype in ("dip_to_black", "dip_to_white", "flash"):
        col_val = 255 if ttype in ("dip_to_white", "flash") else 0
        if isinstance(color, (list, tuple)) and len(color) >= 3:
            c_rgb = (int(color[0]) & 255, int(color[1]) & 255, int(color[2]) & 255)
            solid = np.empty_like(curr_frame)
            solid[:, :] = c_rgb
            if t < 0.5:
                a = t * 2.0
                return cv2.addWeighted(prev_frame, 1.0 - a, solid, a, 0.0)
            a = (t - 0.5) * 2.0
            return cv2.addWeighted(solid, 1.0 - a, curr_frame, a, 0.0)
        if t < 0.5:
            a = t * 2.0
            return cv2.convertScaleAbs(prev_frame, alpha=1.0 - a, beta=col_val * a)
        a = (t - 0.5) * 2.0
        return cv2.convertScaleAbs(curr_frame, alpha=a, beta=col_val * (1.0 - a))

    if ttype in ("slide_left", "slide_right", "slide_up", "slide_down", "push_transition"):
        out = prev_frame.copy()
        if ttype in ("slide_left", "push_transition"):
            dx = int(round(w * (1.0 - t)))
            if ttype == "push_transition" and dx > 0:
                out[:, :dx] = prev_frame[:, w - dx:]
            if w - dx > 0:
                out[:, dx:] = curr_frame[:, :w - dx]
        elif ttype == "slide_right":
            dx = int(round(w * t))
            if dx > 0:
                out[:, :dx] = curr_frame[:, w - dx:]
        elif ttype == "slide_up":
            dy = int(round(h * (1.0 - t)))
            if h - dy > 0:
                out[dy:, :] = curr_frame[:h - dy, :]
        elif ttype == "slide_down":
            dy = int(round(h * t))
            if dy > 0:
                out[:dy, :] = curr_frame[h - dy:, :]
        return out

    if ttype in ("wipe", "mask_reveal"):
        x_cut = int(round(w * t))
        out = prev_frame.copy()
        if x_cut > 0:
            out[:, :x_cut] = curr_frame[:, :x_cut]
        return out

    if ttype == "diagonal_wipe":
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        mask = ((xx / w + yy / h) * 0.5) <= t
        return np.where(mask[:, :, None], curr_frame, prev_frame)

    if ttype in ("circle_reveal", "iris_reveal"):
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dist = np.sqrt((xx - w * 0.5) ** 2 + (yy - h * 0.5) ** 2)
        max_r = math.hypot(w * 0.5, h * 0.5)
        rad = max_r * (t if ttype == "circle_reveal" else (1.0 - abs(1.0 - 2.0 * t)))
        mask = dist <= rad if ttype == "circle_reveal" else (dist <= max_r * t)
        return np.where(mask[:, :, None], curr_frame, prev_frame)

    if ttype == "radial_wipe":
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        ang = (np.arctan2(yy - h * 0.5, xx - w * 0.5) + math.pi) / math.tau
        mask = ang <= t
        return np.where(mask[:, :, None], curr_frame, prev_frame)

    if ttype in ("zoom_in", "zoom_out"):
        sc = 1.0 + 0.35 * t * intensity if ttype == "zoom_in" else (1.35 - 0.35 * t)
        crop_w = max(8, int(round(w / max(1.0, sc))))
        crop_h = max(8, int(round(h / max(1.0, sc))))
        x0 = (w - crop_w) // 2
        y0 = (h - crop_h) // 2
        zoomed = cv2.resize(curr_frame[y0:y0 + crop_h, x0:x0 + crop_w], (w, h), interpolation=cv2.INTER_LINEAR)
        return np.clip(prev_frame * (1.0 - t) + zoomed * t, 0, 255).astype(np.uint8)

    if ttype in ("whip_pan", "blur_transition"):
        blended = np.clip(prev_frame * (1.0 - t) + curr_frame * t, 0, 255).astype(np.uint8)
        blur_amt = math.sin(t * math.pi) * intensity
        k = max(3, int(round(21 * blur_amt)) | 1)
        if ttype == "whip_pan":
            kernel = np.zeros((k, k), dtype=np.float32)
            kernel[k // 2, :] = 1.0 / k
            return cv2.filter2D(blended, -1, kernel)
        return cv2.GaussianBlur(blended, (k, k), 0)

    if ttype == "spin_transition":
        ang = (1.0 - t) * 28.0 * intensity
        M = cv2.getRotationMatrix2D((w * 0.5, h * 0.5), ang, 1.0 + 0.15 * (1.0 - t))
        rot = cv2.warpAffine(curr_frame, M, (w, h), borderMode=cv2.BORDER_REFLECT101)
        return np.clip(prev_frame * (1.0 - t) + rot * t, 0, 255).astype(np.uint8)

    if ttype == "glitch_transition":
        out = np.clip(prev_frame * (1.0 - t) + curr_frame * t, 0, 255).astype(np.uint8)
        rng = np.random.default_rng(int(u * 1000))
        for _ in range(6):
            y0 = int(rng.integers(0, max(1, h - 24)))
            sh = int(rng.integers(8, 28))
            dx = int(rng.integers(-35, 36))
            out[y0:min(h, y0 + sh)] = np.roll(out[y0:min(h, y0 + sh)], dx, axis=1)
        return out

    if ttype == "pixel_dissolve":
        rng = np.random.default_rng(777)
        cell = 16
        gw, gh = max(1, w // cell), max(1, h // cell)
        grid = (rng.random((gh, gw)) <= t).astype(np.uint8)
        mask = cv2.resize(grid, (w, h), interpolation=cv2.INTER_NEAREST) > 0
        return np.where(mask[:, :, None], curr_frame, prev_frame)

    return np.clip(prev_frame * (1.0 - t) + curr_frame * t, 0, 255).astype(np.uint8)

