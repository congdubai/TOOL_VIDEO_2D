"""V8 Camera 2.5D & Parallax Engine (15 camera modes + depth-aware parallax without breaking interactions)."""
from __future__ import annotations

import math
from typing import Any

CAMERA_MODES_V8: tuple[str, ...] = (
    "slow_zoom_in", "slow_zoom_out", "pan", "tilt_up", "tilt_down",
    "dolly_in", "dolly_out", "dolly_zoom", "camera_shake", "impact_shake",
    "handheld", "orbit_2d", "dutch_tilt", "time_freeze_push", "keyframes",
    "focus_pull", "dynamic_focus", "follow_target", "smooth_tracking",
    "whip_pan", "multi_target_focus", "cinematic_push_in",
    "close_up", "extreme_close_up", "medium_shot", "wide_shot",
)


def _hash_1d(n: float) -> float:
    s = math.sin(n * 127.1 + 311.7) * 43758.5453
    return s - math.floor(s)


def smooth_noise_1d(x: float, seed: float = 0.0) -> float:
    """Smooth 1D value noise [-1..1] giống core.js cho rung máy cầm tay & impact shake tự nhiên."""
    i = math.floor(x)
    f = x - i
    u = f * f * (3.0 - 2.0 * f)
    a = _hash_1d(i + seed * 57.0)
    b = _hash_1d(i + 1.0 + seed * 57.0)
    return (a + (b - a) * u) * 2.0 - 1.0


def compute_noise_shake(t: float, amp: float = 6.0, freq: float = 1.6, seed: float = 3.0) -> tuple[float, float]:
    return (
        smooth_noise_1d(t * freq, seed) * amp,
        smooth_noise_1d(t * freq, seed + 9.0) * amp,
    )


def _ease_cam(k: float, name: str = "inOut") -> float:
    x = max(0.0, min(1.0, float(k)))
    n = str(name or "inOut").strip().lower()
    if n == "linear":
        return x
    if n in ("in", "ease_in"):
        return x * x * x
    if n in ("out", "ease_out"):
        return 1.0 - (1.0 - x) ** 3
    if n in ("outback", "out_back", "back"):
        c1 = 1.70158
        c3 = c1 + 1.0
        return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)
    return 4.0 * x * x * x if x < 0.5 else 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


def _eval_camera_keyframes(kfs: list[dict[str, Any]], local_t: float) -> dict[str, float]:
    """Nội suy x, y, zoom, roll, focus_depth theo danh sách keyframes có mốc t (giây)."""
    valid = sorted([k for k in kfs if isinstance(k, dict)], key=lambda item: float(item.get("t", 0.0)))
    if not valid:
        return {}
    if local_t <= float(valid[0].get("t", 0.0)):
        return {k: float(v) for k, v in valid[0].items() if k in ("x", "y", "zoom", "roll", "focus_depth") and v is not None}
    for i in range(1, len(valid)):
        t1 = float(valid[i].get("t", 0.0))
        if local_t <= t1:
            t0 = float(valid[i - 1].get("t", 0.0))
            span = max(1e-5, t1 - t0)
            k_e = _ease_cam((local_t - t0) / span, str(valid[i].get("easing", "inOut")))
            out: dict[str, float] = {}
            for prop in ("x", "y", "zoom", "roll", "focus_depth"):
                v0 = valid[i - 1].get(prop)
                v1 = valid[i].get(prop)
                if v0 is not None and v1 is not None:
                    out[prop] = float(v0) + (float(v1) - float(v0)) * k_e
                elif v1 is not None:
                    out[prop] = float(v1)
                elif v0 is not None:
                    out[prop] = float(v0)
            return out
    return {k: float(v) for k, v in valid[-1].items() if k in ("x", "y", "zoom", "roll", "focus_depth") and v is not None}


def compute_camera_roll_deg(cam_cfg: Any, u: float, local_t: float) -> float:
    """Tính góc nghiêng/xoay ống kính (camera roll, đơn vị độ) cho Dutch angle / Time-freeze / Keyframes."""
    if not isinstance(cam_cfg, dict):
        return 0.0
    kfs = cam_cfg.get("keyframes")
    if isinstance(kfs, list) and kfs:
        kv = _eval_camera_keyframes(kfs, local_t)
        if "roll" in kv:
            return max(-18.0, min(18.0, kv["roll"]))
    u_c = max(0.0, min(1.0, float(u)))
    u_smooth = u_c * u_c * (3.0 - 2.0 * u_c)
    if cam_cfg.get("roll_from") is not None or cam_cfg.get("roll_to") is not None:
        r0 = float(cam_cfg.get("roll_from", cam_cfg.get("roll", 0.0)))
        r1 = float(cam_cfg.get("roll_to", r0))
        return max(-18.0, min(18.0, r0 + (r1 - r0) * u_smooth))
    if cam_cfg.get("roll") is not None:
        return max(-18.0, min(18.0, float(cam_cfg["roll"])))
    mode = str(cam_cfg.get("mode", cam_cfg.get("type", "static"))).strip().lower()
    intensity = float(cam_cfg.get("intensity", 1.0))
    if mode == "time_freeze_push":
        return (-2.0 + 2.8 * u_smooth) * intensity
    if mode == "dutch_tilt":
        return (-3.6 + 1.8 * u_smooth) * intensity
    return 0.0


def apply_camera_roll_pil(rgb_img: Any, roll_deg: float) -> Any:
    """Xoay góc ống kính (camera roll) mượt bằng PIL cho nhánh CPU."""
    if abs(roll_deg) <= 0.05:
        return rgb_img
    from PIL import Image
    return rgb_img.rotate(roll_deg, resample=Image.Resampling.BICUBIC, expand=False)


def apply_camera_roll_gpu(dst_rgb: Any, roll_deg: float) -> Any:
    """Xoay góc ống kính (camera roll) trực tiếp trên GPU tensor (3, H, W) bằng affine_grid."""
    if abs(roll_deg) <= 0.05:
        return dst_rgb
    import torch
    import torch.nn.functional as F

    _, h, w = dst_rgb.shape
    rad = math.radians(-roll_deg)
    c, s = math.cos(rad), math.sin(rad)
    aspect = float(w) / max(1.0, float(h))
    theta = torch.tensor(
        [[[c, -s / aspect, 0.0], [s * aspect, c, 0.0]]],
        device=dst_rgb.device,
        dtype=torch.float32,
    )
    inp = dst_rgb.unsqueeze(0).float()
    grid = F.affine_grid(theta, inp.size(), align_corners=False)
    out = F.grid_sample(inp, grid, mode="bilinear", padding_mode="border", align_corners=False)
    return out.squeeze(0).to(dst_rgb.dtype)


def compute_v8_camera_box(
    cam_cfg: Any,
    char_centers: dict[str, tuple[float, float]],
    obj_centers: dict[str, tuple[float, float]],
    u: float,
    local_t: float,
    out_w: int,
    out_h: int,
) -> tuple[float, float, float, float] | None:
    """Tính crop box (x0, y0, x1, y1) mượt & kẹp an toàn trong khung hình (hỗ trợ keyframes, roll, impact_shake, orbit_2d)."""
    if not cam_cfg or cam_cfg == "static":
        return None
    if isinstance(cam_cfg, str):
        cam_cfg = {"mode": cam_cfg}
    if not isinstance(cam_cfg, dict):
        return None

    mode = str(cam_cfg.get("mode", cam_cfg.get("type", "static"))).strip().lower()
    has_kfs = isinstance(cam_cfg.get("keyframes"), list) and len(cam_cfg.get("keyframes")) > 0
    has_shake_overlay = cam_cfg.get("shake_at") is not None or float(cam_cfg.get("handheld_amp", 0.0) or 0.0) > 0.01
    roll_deg = compute_camera_roll_deg(cam_cfg, u, local_t)
    if mode == "static" and not has_kfs and not has_shake_overlay and abs(roll_deg) <= 0.05:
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

    if has_kfs or mode == "keyframes":
        kv = _eval_camera_keyframes(cam_cfg.get("keyframes") or [], local_t)
        if "x" in kv:
            cx = kv["x"] * out_w
        if "y" in kv:
            cy = kv["y"] * out_h
        if "zoom" in kv:
            zoom = kv["zoom"]
    elif mode in ("slow_zoom_in", "dolly_in", "cinematic_push_in", "focus_pull", "dolly_zoom"):
        z_start = float(cam_cfg.get("zoom_from", 1.0))
        z_end = float(cam_cfg.get("zoom_to", 1.18 if mode == "slow_zoom_in" else 1.28))
        zoom = z_start + (z_end - z_start) * u_smooth * intensity
    elif mode == "time_freeze_push":
        z_start = float(cam_cfg.get("zoom_from", 1.06))
        z_end = float(cam_cfg.get("zoom_to", 1.20))
        zoom = z_start + (z_end - z_start) * u_smooth * intensity
    elif mode == "dutch_tilt":
        zoom = max(zoom, float(cam_cfg.get("zoom_to", 1.14)))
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
        amp_x = float(cam_cfg.get("amplitude_x", 0.11)) * intensity
        amp_y = float(cam_cfg.get("amplitude_y", 0.025)) * intensity
        if "from_x" in cam_cfg or "to_x" in cam_cfg:
            x0 = float(cam_cfg.get("from_x", 0.38)) * out_w
            x1 = float(cam_cfg.get("to_x", 0.62)) * out_w
            cx = x0 + (x1 - x0) * u_smooth
            cy = out_h * (float(cam_cfg.get("y", 0.5)) - amp_y * math.sin(u_smooth * math.pi))
        else:
            cx = out_w * (float(cam_cfg.get("x", 0.5)) + amp_x * math.sin((u_smooth - 0.5) * math.pi))
            cy = out_h * (float(cam_cfg.get("y", 0.5)) - amp_y * math.cos((u_smooth - 0.5) * math.pi))
        zoom = max(zoom, float(cam_cfg.get("zoom", 1.18)))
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
        amp = (14.0 if mode == "camera_shake" else 7.0) * intensity
        freq = 22.0 if mode == "camera_shake" else 1.8
        sx, sy = compute_noise_shake(local_t, amp=amp, freq=freq, seed=float(cam_cfg.get("seed", 3.0)))
        cx += sx
        cy += sy
        zoom = max(zoom, 1.06)
    elif mode == "impact_shake":
        t_hit = float(cam_cfg.get("shake_at", 0.0))
        dur_sh = max(0.08, float(cam_cfg.get("shake_duration", 0.55)))
        if t_hit <= local_t <= t_hit + dur_sh:
            decay = 1.0 - (local_t - t_hit) / dur_sh
            amp = float(cam_cfg.get("shake_amp", 18.0)) * intensity * (decay * decay)
            sx, sy = compute_noise_shake(local_t, amp=amp, freq=float(cam_cfg.get("shake_freq", 28.0)), seed=5.0)
            cx += sx
            cy += sy
        zoom = max(zoom, 1.06)

    # Lớp phủ rung va chạm (shake_at) hoặc rung cầm tay nhẹ (handheld_amp) chồng lên bất kỳ mode camera nào
    if mode != "impact_shake" and cam_cfg.get("shake_at") is not None:
        t_hit = float(cam_cfg["shake_at"])
        dur_sh = max(0.08, float(cam_cfg.get("shake_duration", 0.50)))
        if t_hit <= local_t <= t_hit + dur_sh:
            decay = 1.0 - (local_t - t_hit) / dur_sh
            amp = float(cam_cfg.get("shake_amp", 16.0)) * intensity * (decay * decay)
            sx, sy = compute_noise_shake(local_t, amp=amp, freq=float(cam_cfg.get("shake_freq", 28.0)), seed=5.0)
            cx += sx
            cy += sy
            zoom = max(zoom, 1.05)
    hh_amp = float(cam_cfg.get("handheld_amp", 0.0) or 0.0)
    if mode not in ("handheld", "camera_shake") and hh_amp > 0.01:
        sx, sy = compute_noise_shake(local_t, amp=hh_amp, freq=float(cam_cfg.get("handheld_freq", 1.5)), seed=7.0)
        cx += sx
        cy += sy
        zoom = max(zoom, 1.04)

    # Tự bù zoom nhẹ khi có camera roll để góc xoay không bao giờ hở viền đen
    if abs(roll_deg) > 0.05:
        rad_a = math.radians(abs(roll_deg))
        aspect = float(out_w) / max(1.0, float(out_h))
        min_roll_zoom = math.cos(rad_a) + math.sin(rad_a) * max(aspect, 1.0 / aspect) + 0.02
        zoom = max(zoom, min_roll_zoom)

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


def resolve_camera_focus_depth(
    cam_cfg: Any,
    depth_cfg: dict[str, Any] | None,
    u: float,
) -> float:
    """Tính mặt phẳng lấy nét (focus_depth) tại thời điểm u, hỗ trợ Rack Focus (focus_depth_from -> focus_depth_to)."""
    src = cam_cfg if isinstance(cam_cfg, dict) else {}
    dcfg = depth_cfg if isinstance(depth_cfg, dict) else {}
    u_c = max(0.0, min(1.0, float(u)))
    u_smooth = u_c * u_c * (3.0 - 2.0 * u_c)
    f_from = src.get("focus_depth_from", dcfg.get("focus_depth_from"))
    f_to = src.get("focus_depth_to", dcfg.get("focus_depth_to"))
    if f_from is not None and f_to is not None:
        return float(f_from) + (float(f_to) - float(f_from)) * u_smooth
    return float(src.get("focus_depth", dcfg.get("focus_depth", 1.0)))


def apply_depth_atmosphere_pil(
    rgba_img: Any,
    *,
    depth_z: float = 1.0,
    focus_depth: float = 1.0,
    dof_strength: float = 0.0,
    haze_strength: float = 0.0,
    haze_rgb: tuple[float, float, float] = (224.0, 232.0, 240.0),
    explicit_blur: float = 0.0,
) -> Any:
    """Áp dụng độ mờ DoF theo khoảng cách mặt phẳng nét và sương mù không gian (Atmospheric Depth Haze) cho lớp 2.5D."""
    import numpy as np
    from PIL import Image, ImageFilter

    blur_r = max(0.0, float(explicit_blur))
    if dof_strength > 0.01:
        blur_r += abs(float(depth_z) - float(focus_depth)) * float(dof_strength)
    haze_amt = 0.0
    if haze_strength > 0.005 and float(depth_z) < 0.92:
        haze_amt = min(0.45, max(0.0, (1.0 - float(depth_z)) * float(haze_strength)))

    if blur_r <= 0.35 and haze_amt <= 0.005:
        return rgba_img

    out = rgba_img.copy()
    if haze_amt > 0.005:
        arr = np.asarray(out, dtype=np.float32).copy()
        a_mask = arr[:, :, 3] > 0
        if np.any(a_mask):
            for ci in range(3):
                arr[:, :, ci] = np.where(a_mask, arr[:, :, ci] * (1.0 - haze_amt) + haze_rgb[ci] * haze_amt, arr[:, :, ci])
        out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")
        out.info.update(rgba_img.info)

    if blur_r > 0.35:
        out = out.filter(ImageFilter.GaussianBlur(radius=min(18.0, blur_r)))
        out.info.update(rgba_img.info)
    return out

