"""Perspective 3D camera with pan, dolly, and yaw/pitch (±20 deg max)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

MAX_CAMERA_ANGLE_DEG: float = 20.0
MAX_CAMERA_PITCH_DEG: float = 42.0
SUPPORTED_CAMERA_3D_PRESETS: tuple[str, ...] = ("wide", "medium", "close_up", "high_angle")


def _ease(u: float, name: str = "ease_in_out") -> float:
    t = max(0.0, min(1.0, float(u)))
    e = str(name or "ease_in_out").strip().lower()
    if e == "linear":
        return t
    if e == "ease_in":
        return t * t
    if e == "ease_out":
        return 1.0 - (1.0 - t) * (1.0 - t)
    return 0.5 * (1.0 - math.cos(math.pi * t))


@dataclass(frozen=True)
class Camera3D:
    """Right-handed perspective camera (X=right, Y=up, Z=toward viewer; looks along -Z)."""

    position: tuple[float, float, float]
    yaw_deg: float
    pitch_deg: float
    fov_deg: float
    width: int
    height: int

    @property
    def focal_px(self) -> float:
        return (self.height * 0.5) / math.tan(math.radians(max(15.0, min(90.0, self.fov_deg)) * 0.5))

    def world_to_camera(self, pts: np.ndarray) -> np.ndarray:
        """Transform Nx3 world points into camera space (camera looks along -Z)."""
        arr = np.asarray(pts, dtype=np.float64)
        single = arr.ndim == 1
        if single:
            arr = arr.reshape(1, 3)
        rel = arr - np.asarray(self.position, dtype=np.float64)
        # Rotate by -yaw around Y axis
        yr = -math.radians(self.yaw_deg)
        cy, sy = math.cos(yr), math.sin(yr)
        x1 = rel[:, 0] * cy + rel[:, 2] * sy
        y1 = rel[:, 1]
        z1 = -rel[:, 0] * sy + rel[:, 2] * cy
        # Rotate by -pitch around X axis
        pr = -math.radians(self.pitch_deg)
        cp, sp = math.cos(pr), math.sin(pr)
        x2 = x1
        y2 = y1 * cp - z1 * sp
        z2 = y1 * sp + z1 * cp
        out = np.stack([x2, y2, z2], axis=-1)
        return out[0] if single else out

    def project_point(self, pt: tuple[float, float, float]) -> tuple[float, float, float] | None:
        """Project 1 world point -> (sx, sy, depth) or None if behind near plane."""
        c = self.world_to_camera(np.asarray(pt, dtype=np.float64))
        depth = float(-c[2])
        if depth <= 0.15:
            return None
        f = self.focal_px
        sx = self.width * 0.5 + (float(c[0]) / depth) * f
        sy = self.height * 0.5 - (float(c[1]) / depth) * f
        return (sx, sy, depth)

    def project_points(self, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Project Nx3 world points -> (Nx2 screen xy, N depth)."""
        cam = self.world_to_camera(pts)
        depth = -cam[:, 2]
        safe_d = np.maximum(depth, 0.15)
        f = self.focal_px
        sx = self.width * 0.5 + (cam[:, 0] / safe_d) * f
        sy = self.height * 0.5 - (cam[:, 1] / safe_d) * f
        return np.stack([sx, sy], axis=-1), depth


def evaluate_camera_3d(
    cam_cfg: dict[str, Any] | None,
    u: float,
    out_w: int,
    out_h: int,
    *,
    focus_pos_3d: tuple[float, float, float] | None = None,
) -> Camera3D:
    """Evaluate 3D camera pose at normalized scene time u in [0, 1], supporting wide/medium/close_up presets."""
    cfg = cam_cfg if isinstance(cam_cfg, dict) else {}
    alpha = _ease(u, str(cfg.get("easing", "ease_in_out")))

    preset = str(cfg.get("preset") or cfg.get("shot") or "").strip().lower()
    tx, ty, tz = focus_pos_3d if focus_pos_3d is not None else (0.0, 0.0, 0.0)
    if preset == "wide":
        default_p0 = [tx * 0.25, 1.48, max(6.0, tz + 6.25)]
        default_p1 = [tx * 0.25, 1.44, max(5.7, tz + 5.95)]
        default_pitch = -5.5
        default_fov = 45.0
    elif preset == "medium":
        default_p0 = [tx, 1.38, tz + 4.80]
        default_p1 = [tx, 1.34, tz + 4.45]
        default_pitch = -4.0
        default_fov = 42.0
    elif preset == "close_up":
        # Close-up frames upper body & head with generous headroom above hair (~y=1.75m) so head is never cropped
        default_p0 = [tx, 1.36, tz + 3.05]
        default_p1 = [tx, 1.34, tz + 2.80]
        default_pitch = -1.5
        default_fov = 42.0
    elif preset == "high_angle":
        # Elevated top-down city street overview looking down at the character walking
        default_p0 = [tx - 0.6, 5.2, tz + 6.4]
        default_p1 = [tx + 0.6, 4.7, tz + 5.7]
        default_pitch = -32.0
        default_fov = 44.0
    else:
        default_p0 = [0.0, 1.42, 6.4]
        default_p1 = default_p0
        default_pitch = -5.0
        default_fov = 42.0

    p0 = cfg.get("pos_start") or cfg.get("position") or default_p0
    p1 = cfg.get("pos_end") or (default_p1 if preset and "pos_start" not in cfg and "position" not in cfg else p0)
    pos = (
        float(p0[0]) + (float(p1[0]) - float(p0[0])) * alpha,
        float(p0[1]) + (float(p1[1]) - float(p0[1])) * alpha,
        float(p0[2]) + (float(p1[2]) - float(p0[2])) * alpha,
    )

    yaw0 = float(cfg.get("yaw_start", cfg.get("yaw", 0.0)))
    yaw1 = float(cfg.get("yaw_end", yaw0))
    yaw = max(-MAX_CAMERA_ANGLE_DEG, min(MAX_CAMERA_ANGLE_DEG, yaw0 + (yaw1 - yaw0) * alpha))

    pitch0 = float(cfg.get("pitch_start", cfg.get("pitch", default_pitch)))
    pitch1 = float(cfg.get("pitch_end", pitch0))
    pitch = max(-MAX_CAMERA_PITCH_DEG, min(MAX_CAMERA_PITCH_DEG, pitch0 + (pitch1 - pitch0) * alpha))

    fov = float(cfg.get("fov", default_fov))
    return Camera3D(position=pos, yaw_deg=yaw, pitch_deg=pitch, fov_deg=fov, width=out_w, height=out_h)

