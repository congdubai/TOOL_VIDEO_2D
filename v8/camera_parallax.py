"""V8 Camera 2.5D & Parallax Engine (15 camera modes + depth-aware parallax without breaking interactions)."""
from __future__ import annotations

import math
from typing import Any

CAMERA_MODES_V8: tuple[str, ...] = (
    "slow_zoom_in", "slow_zoom_out", "pan", "tilt_up", "tilt_down",
    "dolly_in", "dolly_out", "camera_shake", "handheld", "orbit_2d",
    "focus_pull", "dynamic_focus", "follow_target", "smooth_tracking",
    "whip_pan", "multi_target_focus", "cinematic_push_in",
    "close_up", "extreme_close_up", "medium_shot", "wide_shot",
)


def compute_v8_camera_box(
    cam_cfg: Any,
    char_centers: dict[str, tuple[float, float]],
    obj_centers: dict[str, tuple[float, float]],
    u: float,
    local_t: float,
    out_w: int,
    out_h: int,
) -> tuple[float, float, float, float] | None:
    """Tính crop box (x0, y0, x1, y1) mượt & kẹp an toàn trong khung hình."""
    if not cam_cfg or cam_cfg == "static":
        return None
    if isinstance(cam_cfg, str):
        cam_cfg = {"mode": cam_cfg}
    if not isinstance(cam_cfg, dict):
        return None

    mode = str(cam_cfg.get("mode", cam_cfg.get("type", "static"))).strip().lower()
    if mode == "static":
        return None

    u_c = max(0.0, min(1.0, float(u)))
    u_smooth = u_c * u_c * (3.0 - 2.0 * u_c)
    intensity = float(cam_cfg.get("intensity", 1.0))

    zoom = float(cam_cfg.get("zoom", 1.0))
    cx = float(cam_cfg.get("x", 0.5)) * out_w
    cy = float(cam_cfg.get("y", 0.5)) * out_h

    tid = cam_cfg.get("target_id") or cam_cfg.get("target")
    if tid:
        if str(tid) in char_centers:
            cx, cy = char_centers[str(tid)]
        elif str(tid) in obj_centers:
            cx, cy = obj_centers[str(tid)]

    if mode in ("slow_zoom_in", "dolly_in", "cinematic_push_in", "focus_pull"):
        z_end = float(cam_cfg.get("zoom_to", 1.18 if mode == "slow_zoom_in" else 1.28))
        zoom = 1.0 + (z_end - 1.0) * u_smooth * intensity
    elif mode in ("slow_zoom_out", "dolly_out"):
        z_start = float(cam_cfg.get("zoom_from", 1.22))
        zoom = z_start + (1.0 - z_start) * u_smooth
    elif mode == "pan":
        x0 = float(cam_cfg.get("from_x", 0.42)) * out_w
        x1 = float(cam_cfg.get("to_x", 0.58)) * out_w
        cx = x0 + (x1 - x0) * u_smooth
        zoom = max(zoom, 1.14)
    elif mode == "whip_pan":
        x0 = float(cam_cfg.get("from_x", 0.35)) * out_w
        x1 = float(cam_cfg.get("to_x", 0.65)) * out_w
        fast_u = min(1.0, u_c * 3.0)
        cx = x0 + (x1 - x0) * (fast_u * fast_u * (3.0 - 2.0 * fast_u))
        zoom = max(zoom, 1.18)
    elif mode == "orbit_2d":
        ang = u_smooth * math.pi * 0.5
        cx = out_w * (0.5 + 0.08 * math.sin(ang) * intensity)
        cy = out_h * (0.5 + 0.04 * (1.0 - math.cos(ang)) * intensity)
        zoom = max(zoom, 1.16)
    elif mode in ("tilt_up", "tilt_down"):
        y0 = float(cam_cfg.get("from_y", 0.58 if mode == "tilt_up" else 0.42)) * out_h
        y1 = float(cam_cfg.get("to_y", 0.42 if mode == "tilt_up" else 0.58)) * out_h
        cy = y0 + (y1 - y0) * u_smooth
        zoom = max(zoom, 1.16)
    elif mode == "close_up":
        zoom = max(zoom, float(cam_cfg.get("zoom", 1.65)))
    elif mode == "extreme_close_up":
        zoom = max(zoom, float(cam_cfg.get("zoom", 2.20)))
    elif mode == "medium_shot":
        zoom = max(zoom, float(cam_cfg.get("zoom", 1.28)))
    elif mode == "wide_shot":
        zoom = 1.0
    elif mode in ("follow_target", "smooth_tracking", "dynamic_focus"):
        zoom = max(zoom, float(cam_cfg.get("zoom", 1.22)))
    elif mode == "multi_target_focus":
        pts = list(char_centers.values())
        if pts:
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
        zoom = max(zoom, float(cam_cfg.get("zoom", 1.15)))
    elif mode in ("camera_shake", "handheld"):
        amp = (12.0 if mode == "camera_shake" else 6.0) * intensity
        freq = 14.0 if mode == "camera_shake" else 2.2
        cx = out_w * 0.5 + math.sin(local_t * freq * math.tau) * amp
        cy = out_h * 0.5 + math.cos(local_t * freq * 0.77 * math.tau) * amp * 0.7
        zoom = max(zoom, 1.06)

    zoom = max(1.0, min(2.5, zoom))
    if abs(zoom - 1.0) <= 1e-3 and abs(cx - out_w * 0.5) < 1.0 and abs(cy - out_h * 0.5) < 1.0:
        return None

    cw = out_w / zoom
    ch = out_h / zoom
    x0 = max(0.0, min(out_w - cw, cx - cw * 0.5))
    y0 = max(0.0, min(out_h - ch, cy - ch * 0.5))
    return (x0, y0, x0 + cw, y0 + ch)


def compute_parallax_offset(
    cam_box: tuple[float, float, float, float] | None,
    parallax_factor: float,
    out_w: int,
    out_h: int,
) -> tuple[float, float]:
    """Tính độ lệch parallax (dx, dy) dựa trên vị trí tâm camera, giữ nguyên mặt phẳng tương tác (factor=1.0)."""
    if cam_box is None or abs(parallax_factor - 1.0) < 1e-3:
        return (0.0, 0.0)
    cam_cx = (cam_box[0] + cam_box[2]) * 0.5
    cam_cy = (cam_box[1] + cam_box[3]) * 0.5
    shift_x = (cam_cx - out_w * 0.5) * (1.0 - parallax_factor)
    shift_y = (cam_cy - out_h * 0.5) * (1.0 - parallax_factor)
    return (shift_x, shift_y)

