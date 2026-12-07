"""Tăng tốc ghép lớp, camera crop/zoom/pan và hậu kỳ trên GPU CUDA (PyTorch)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image

import config
from scene_builder import SceneBuildResult

_GPU_CHECKED: bool | None = None
_GRID_BASE_CACHE: dict[tuple[int, int], tuple[Any, Any]] = {}
_VIGNETTE_GPU_CACHE: dict[tuple[int, int, float], Any] = {}
_SUBTITLE_GPU_CACHE: dict[tuple[int, int, int], Any] = {}


def is_gpu_available() -> bool:
    """Kiểm tra có bật ENABLE_GPU_RENDER và có CUDA GPU hay không."""
    global _GPU_CHECKED
    if not config.ENABLE_GPU_RENDER:
        return False
    if _GPU_CHECKED is None:
        try:
            import torch

            _GPU_CHECKED = bool(torch.cuda.is_available())
        except ImportError:
            _GPU_CHECKED = False
    return _GPU_CHECKED


def _pil_to_gpu_rgba(img: Image.Image) -> Any:
    import torch

    rgba = img if img.mode == "RGBA" else img.convert("RGBA")
    arr = np.array(rgba, dtype=np.uint8, copy=True)
    # (1, 4, H, W) float16 trong [0, 1]
    t = torch.from_numpy(arr).to(device="cuda", non_blocking=False).permute(2, 0, 1).unsqueeze(0).half()
    return t * (1.0 / 255.0)


def upload_rgb_to_gpu(img: Image.Image) -> Any:
    """Đưa ảnh RGB/RGBA lên GPU dưới dạng tensor (3, H, W) float16."""
    import torch

    rgb = img if img.mode == "RGB" else img.convert("RGB")
    arr = np.array(rgb, dtype=np.uint8, copy=True)
    t = torch.from_numpy(arr).to(device="cuda", non_blocking=False).permute(2, 0, 1).half()
    return t * (1.0 / 255.0)


def upload_rgba_to_gpu(img: Image.Image) -> Any:
    """Đưa ảnh RGBA lên GPU dưới dạng tensor (4, H, W) float16."""
    return _pil_to_gpu_rgba(img).squeeze(0)


def alpha_over_bbox_gpu(dst_rgb: Any, patch_rgba: Image.Image) -> Any:
    """Chỉ upload vùng bounding box có nội dung (getbbox) lên GPU và alpha-blend."""
    import torch

    bbox = patch_rgba.getbbox()
    if bbox is None:
        return dst_rgb
    x0, y0, x1, y1 = bbox
    crop = patch_rgba.crop(bbox)
    arr = np.array(crop, dtype=np.uint8, copy=True)
    patch = torch.from_numpy(arr).to(device="cuda").permute(2, 0, 1).half() * (1.0 / 255.0)
    a = patch[3:4]
    dst_rgb[:, y0:y1, x0:x1] = dst_rgb[:, y0:y1, x0:x1] * (1.0 - a) + patch[:3] * a
    return dst_rgb


def crop_resize_rgb_gpu(dst_rgb: Any, box: tuple[float, float, float, float], out_w: int, out_h: int) -> Any:
    """Zoom/pan camera trực tiếp trên tensor (3, H, W) trên GPU."""
    import torch
    import torch.nn.functional as F

    _, src_h, src_w = dst_rgb.shape
    key = (out_w, out_h)
    if key not in _GRID_BASE_CACHE:
        xs = torch.linspace(0.5 / out_w, 1.0 - 0.5 / out_w, out_w, device="cuda", dtype=torch.float32)
        ys = torch.linspace(0.5 / out_h, 1.0 - 0.5 / out_h, out_h, device="cuda", dtype=torch.float32)
        grid_y, grid_x = torch.meshgrid(ys, xs, indexing="ij")
        _GRID_BASE_CACHE[key] = (grid_x, grid_y)

    base_x, base_y = _GRID_BASE_CACHE[key]
    x0, y0, x1, y1 = box
    nx = ((x0 + base_x * (x1 - x0)) / src_w) * 2.0 - 1.0
    ny = ((y0 + base_y * (y1 - y0)) / src_h) * 2.0 - 1.0
    grid = torch.stack((nx, ny), dim=-1).unsqueeze(0).half()
    sampled = F.grid_sample(dst_rgb.unsqueeze(0), grid, mode="bilinear", padding_mode="border", align_corners=False)
    return sampled.squeeze(0)


@dataclass
class GpuSceneBuffers:
    """Các lớp RGBA của 1 cảnh đã nạp sẵn lên VRAM GPU."""

    bg_w: int
    bg_h: int
    far_t: Any
    mid_t: Any
    fg_t: Any
    light_t: Any


def upload_scene_to_gpu(scene_res: SceneBuildResult) -> GpuSceneBuffers:
    """Ghép sẵn far (backdrop+windows) & mid (floor+mid) và đưa 4 lớp lên VRAM (1 lần/cảnh)."""
    far_pil = Image.alpha_composite(scene_res.layers["backdrop"], scene_res.layers["windows_decor"])
    mid_pil = Image.alpha_composite(scene_res.layers["floor"], scene_res.layers["mid"])
    return GpuSceneBuffers(
        bg_w=scene_res.width,
        bg_h=scene_res.height,
        far_t=_pil_to_gpu_rgba(far_pil),
        mid_t=_pil_to_gpu_rgba(mid_pil),
        fg_t=_pil_to_gpu_rgba(scene_res.layers["foreground"]),
        light_t=_pil_to_gpu_rgba(scene_res.layers["lighting"]),
    )


def crop_resize_gpu(layer_t: Any, box: tuple[float, float, float, float], bg_w: int, bg_h: int, out_w: int, out_h: int) -> Any:
    """Cắt vùng sub-pixel `box` và resize về (out_w, out_h) trực tiếp trên GPU."""
    import torch
    import torch.nn.functional as F

    key = (out_w, out_h)
    if key not in _GRID_BASE_CACHE:
        xs = torch.linspace(0.5 / out_w, 1.0 - 0.5 / out_w, out_w, device="cuda", dtype=torch.float32)
        ys = torch.linspace(0.5 / out_h, 1.0 - 0.5 / out_h, out_h, device="cuda", dtype=torch.float32)
        grid_y, grid_x = torch.meshgrid(ys, xs, indexing="ij")
        _GRID_BASE_CACHE[key] = (grid_x, grid_y)

    base_x, base_y = _GRID_BASE_CACHE[key]
    x0, y0, x1, y1 = box
    # Ánh xạ [0..1] -> tọa độ chuẩn hóa [-1..1] của F.grid_sample
    nx = ((x0 + base_x * (x1 - x0)) / bg_w) * 2.0 - 1.0
    ny = ((y0 + base_y * (y1 - y0)) / bg_h) * 2.0 - 1.0
    grid = torch.stack((nx, ny), dim=-1).unsqueeze(0).half()
    sampled = F.grid_sample(layer_t, grid, mode="bilinear", padding_mode="border", align_corners=False)
    return sampled.squeeze(0)  # (4, out_h, out_w)


def alpha_over_rgb_gpu(dst_rgb: Any, src_rgba: Any) -> Any:
    """Trộn lớp src_rgba (4, H, W) lên dst_rgb (3, H, W) trên GPU."""
    a = src_rgba[3:4, :, :]
    return dst_rgb * (1.0 - a) + src_rgba[:3, :, :] * a


def paste_character_gpu(
    dst_rgb: Any,
    char_rgba: Image.Image,
    foot_xy: tuple[float, float],
    bg_avg_rgb: tuple[float, float, float],
    ambient_strength: float,
) -> Any:
    """Đưa patch nhân vật RGBA nhỏ lên GPU, nhuộm ambient và alpha-blend tại foot_xy."""
    import torch

    _, out_h, out_w = dst_rgb.shape
    anchor_x, anchor_y = char_rgba.info.get(
        "anchor", (char_rgba.width // 2, int(char_rgba.height * 0.88))
    )
    px0 = int(round(foot_xy[0] - anchor_x))
    py0 = int(round(foot_xy[1] - anchor_y))
    px1 = px0 + char_rgba.width
    py1 = py0 + char_rgba.height

    cx0, cy0 = max(0, px0), max(0, py0)
    cx1, cy1 = min(out_w, px1), min(out_h, py1)
    if cx1 <= cx0 or cy1 <= cy0:
        return dst_rgb

    arr = np.array(char_rgba, dtype=np.uint8, copy=True)
    sx0, sy0 = cx0 - px0, cy0 - py0
    sx1, sy1 = sx0 + (cx1 - cx0), sy0 + (cy1 - cy0)
    patch = torch.from_numpy(arr[sy0:sy1, sx0:sx1]).to(device="cuda").permute(2, 0, 1).half() * (1.0 / 255.0)

    rgb = patch[:3, :, :]
    if ambient_strength > 0.0:
        tint = torch.tensor(bg_avg_rgb, device="cuda", dtype=torch.float16).view(3, 1, 1) * (1.0 / 255.0)
        rgb = rgb * (1.0 - ambient_strength) + tint * ambient_strength

    a = patch[3:4, :, :]
    dst_rgb[:, cy0:cy1, cx0:cx1] = dst_rgb[:, cy0:cy1, cx0:cx1] * (1.0 - a) + rgb * a
    return dst_rgb


def finalize_frame_gpu(
    dst_rgb: Any,
    contrast: float,
    saturation: float,
    enable_color_grade: bool,
    vignette_strength: float | None,
    grain_strength: float,
    subtitle_overlay: Image.Image | None = None,
) -> np.ndarray:
    """Chạy hậu kỳ (color grade, vignette, grain) + ghép phụ đề trên GPU rồi trả về uint8 HxWx3."""
    import torch

    work = dst_rgb.float()
    _, h, w = work.shape

    if enable_color_grade:
        work = (work - 0.5) * contrast + 0.5
        luma = work[0:1] * 0.299 + work[1:2] * 0.587 + work[2:3] * 0.114
        work = luma + (work - luma) * saturation

    if vignette_strength is not None and vignette_strength > 0.0:
        vkey = (w, h, round(vignette_strength, 3))
        if vkey not in _VIGNETTE_GPU_CACHE:
            xs = torch.linspace(-1.0, 1.0, w, device="cuda", dtype=torch.float32)
            ys = torch.linspace(-1.0, 1.0, h, device="cuda", dtype=torch.float32)
            yy, xx = torch.meshgrid(ys, xs, indexing="ij")
            dist_sq = torch.clamp((xx * xx + yy * yy) * 0.5, 0.0, 1.0)
            _VIGNETTE_GPU_CACHE[vkey] = (1.0 - vignette_strength * (dist_sq ** 1.25)).unsqueeze(0)
        work = work * _VIGNETTE_GPU_CACHE[vkey]

    if grain_strength > 0.0:
        work = work + torch.randn((1, h, w), device="cuda", dtype=torch.float32) * grain_strength

    if subtitle_overlay is not None:
        skey = (id(subtitle_overlay), w, h)
        if skey not in _SUBTITLE_GPU_CACHE:
            _SUBTITLE_GPU_CACHE[skey] = _pil_to_gpu_rgba(subtitle_overlay).squeeze(0).float()
        sub_t = _SUBTITLE_GPU_CACHE[skey]
        sa = sub_t[3:4]
        work = work * (1.0 - sa) + sub_t[:3] * sa

    out_u8 = torch.clamp(work * 255.0, 0.0, 255.0).to(torch.uint8)
    return out_u8.permute(1, 2, 0).contiguous().cpu().numpy()

