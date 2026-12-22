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
_V8_VIGNETTE_GPU_CACHE: dict[tuple[int, int, float], Any] = {}
_V8_DOF_MASK_GPU_CACHE: dict[tuple[int, int], Any] = {}
_GAUSS_1D_GPU_CACHE: dict[int, Any] = {}
_LIGHT_TENSOR_GPU_CACHE: dict[tuple[Any, ...], tuple[Any, Any]] = {}
_PINNED_OUT_CACHE: dict[tuple[int, int], tuple[list[Any], int]] = {}
_OBJ_GPU_PATCH_CACHE: dict[Any, tuple[int, int, int, int, Any, Any]] = {}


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


def trim_vram_caches(min_free_mb: int = 1024, force: bool = False) -> dict[str, Any]:
    """Kiểm tra VRAM trống và giải phóng bớt cache GPU khi áp lực bộ nhớ cao (gọi khi đổi cảnh)."""
    if not is_gpu_available():
        return {"gpu": False, "trimmed": False}
    try:
        import torch
        free_b, total_b = torch.cuda.mem_get_info()
        free_mb = free_b / (1024.0 * 1024.0)
        total_mb = total_b / (1024.0 * 1024.0)
        if force or free_mb < float(min_free_mb):
            _OBJ_GPU_PATCH_CACHE.clear()
            _LIGHT_TENSOR_GPU_CACHE.clear()
            _SUBTITLE_GPU_CACHE.clear()
            if free_mb < float(min_free_mb) * 0.6:
                from v5.perf_cache import COMPILED_SCENE_CACHE
                COMPILED_SCENE_CACHE.clear()
                torch.cuda.empty_cache()
            print(f"[VRAM] Áp lực VRAM thấp ({free_mb:.0f}/{total_mb:.0f} MB trống) -> đã dọn GPU cache.")
            return {"gpu": True, "trimmed": True, "free_mb": round(free_mb, 1), "total_mb": round(total_mb, 1)}
        return {"gpu": True, "trimmed": False, "free_mb": round(free_mb, 1), "total_mb": round(total_mb, 1)}
    except Exception:
        return {"gpu": False, "trimmed": False}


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


def upload_bbox_patch_gpu(patch_rgba: Image.Image) -> tuple[int, int, int, int, Any, Any] | None:
    """Cắt bbox của patch RGBA và upload lên GPU dưới dạng (x0, y0, x1, y1, rgb_f16, a_f16)."""
    import torch

    bbox = patch_rgba.getbbox()
    if bbox is None:
        return None
    x0, y0, x1, y1 = bbox
    crop = patch_rgba.crop(bbox)
    arr = np.array(crop, dtype=np.uint8, copy=True)
    patch = torch.from_numpy(arr).to(device="cuda").permute(2, 0, 1).half() * (1.0 / 255.0)
    return (x0, y0, x1, y1, patch[:3], patch[3:4])


def alpha_over_cached_gpu(dst_rgb: Any, patch_tuple: tuple[int, int, int, int, Any, Any]) -> Any:
    """Alpha-blend patch GPU đã cache lên dst_rgb (3, H, W) mà không qua CPU."""
    x0, y0, x1, y1, rgb, a = patch_tuple
    dst_rgb[:, y0:y1, x0:x1] = dst_rgb[:, y0:y1, x0:x1] * (1.0 - a) + rgb * a
    return dst_rgb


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

    work = dst_rgb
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
            _VIGNETTE_GPU_CACHE[vkey] = (1.0 - vignette_strength * (dist_sq ** 1.25)).unsqueeze(0).half()
        work = work * _VIGNETTE_GPU_CACHE[vkey]

    if grain_strength > 0.0:
        work = work.float() + torch.randn((1, h, w), device="cuda", dtype=torch.float32) * grain_strength

    if subtitle_overlay is not None:
        skey = (id(subtitle_overlay), w, h)
        cached_sub = _SUBTITLE_GPU_CACHE.get(skey)
        if cached_sub is None:
            if len(_SUBTITLE_GPU_CACHE) > 32:
                _SUBTITLE_GPU_CACHE.clear()
            cached_sub = upload_bbox_patch_gpu(subtitle_overlay)
            _SUBTITLE_GPU_CACHE[skey] = cached_sub if cached_sub is not None else False
        if cached_sub and cached_sub is not False:
            sx0, sy0, sx1, sy1, srgb, sa = cached_sub
            if work.dtype != srgb.dtype:
                srgb = srgb.to(work.dtype)
                sa = sa.to(work.dtype)
            work[:, sy0:sy1, sx0:sx1] = work[:, sy0:sy1, sx0:sx1] * (1.0 - sa) + srgb * sa

    out_u8 = torch.clamp(work * 255.0, 0.0, 255.0).to(torch.uint8)
    return out_u8.permute(1, 2, 0).contiguous().cpu().numpy()


def apply_dynamic_lighting_gpu(
    dst_rgb: Any,
    lights: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
    *,
    char_centers: dict[str, tuple[float, float]] | None = None,
    obj_centers: dict[str, tuple[float, float]] | None = None,
) -> Any:
    """Áp dụng V8 Dynamic Lighting trực tiếp trên tensor (3, H, W) ở VRAM GPU."""
    import torch
    import torch.nn.functional as F
    from v8.lighting_shadow import compute_light_maps

    maps = compute_light_maps(
        lights, out_w, out_h, local_t, scene_dur,
        char_centers=char_centers, obj_centers=obj_centers,
    )
    if maps is None:
        return dst_rgb
    darkness_alpha, ambient_tint, add_light = maps

    work = dst_rgb.float()
    if darkness_alpha > 1e-3:
        work = work * (1.0 - darkness_alpha)

    tkey = (id(ambient_tint), id(add_light), int(out_w), int(out_h))
    cached = _LIGHT_TENSOR_GPU_CACHE.get(tkey)
    if cached is not None:
        amb_up, light_up, _ref_amb, _ref_lt = cached
        if (_ref_amb is not ambient_tint or _ref_lt is not add_light) or (
            amb_up is not None and tuple(amb_up.shape[-2:]) != (out_h, out_w)
        ) or (light_up is not None and tuple(light_up.shape[-2:]) != (out_h, out_w)):
            cached = None
    if cached is None:
        amb_up = None
        if float(ambient_tint.max()) > 0.1:
            amb_t = torch.from_numpy(np.clip(ambient_tint, 0.0, 255.0)).to(device="cuda").permute(2, 0, 1).unsqueeze(0) * (0.35 / 255.0)
            amb_up = F.interpolate(amb_t, size=(out_h, out_w), mode="bilinear", align_corners=False).squeeze(0)
        light_up = None
        if float(add_light.max()) > 0.5:
            lt_t = torch.from_numpy(np.clip(add_light, 0.0, 255.0)).to(device="cuda").permute(2, 0, 1).unsqueeze(0) * (1.0 / 255.0)
            light_up = F.interpolate(lt_t, size=(out_h, out_w), mode="bilinear", align_corners=False).squeeze(0)
        if len(_LIGHT_TENSOR_GPU_CACHE) > 64:
            _LIGHT_TENSOR_GPU_CACHE.clear()
        _LIGHT_TENSOR_GPU_CACHE[tkey] = (amb_up, light_up, ambient_tint, add_light)

    if amb_up is not None:
        work = work + amb_up
    if light_up is not None:
        work = work + light_up * torch.clamp(1.0 - work * (255.0 / 290.0), min=0.0)
    return torch.clamp(work, 0.0, 1.0).half()


def _get_gauss_1d_kernel(k: int) -> Any:
    import torch
    if k not in _GAUSS_1D_GPU_CACHE:
        sigma = max(0.8, 0.3 * ((k - 1) * 0.5 - 1) + 0.8)
        coords = torch.arange(k, device="cuda", dtype=torch.float32) - (k - 1) * 0.5
        g = torch.exp(-(coords * coords) / (2.0 * sigma * sigma))
        g = g / g.sum()
        _GAUSS_1D_GPU_CACHE[k] = g
    return _GAUSS_1D_GPU_CACHE[k]


def _separable_blur_gpu(img_3hw: Any, k: int) -> Any:
    import torch.nn.functional as F
    g = _get_gauss_1d_kernel(k)
    pad = k // 2
    kh = g.view(1, 1, 1, k).expand(3, 1, 1, k)
    kv = g.view(1, 1, k, 1).expand(3, 1, k, 1)
    x = img_3hw.unsqueeze(0)
    x = F.conv2d(x, kh, padding=(0, pad), groups=3)
    x = F.conv2d(x, kv, padding=(pad, 0), groups=3)
    return x.squeeze(0)


def apply_cinematic_post_processing_gpu(
    dst_rgb: Any,
    post_cfg: dict[str, Any] | None,
    quality: Any,
) -> Any:
    """Chạy toàn bộ V8 Cinematic Post Processing trên GPU VRAM (3, H, W)."""
    import torch
    import torch.nn.functional as F
    from v8.post_processing import COLOR_PRESETS, POST_EFFECT_TYPES, resolve_letterbox_px

    if not isinstance(post_cfg, dict) or not post_cfg or post_cfg.get("enabled") is False:
        return dst_rgb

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
    bar_px = resolve_letterbox_px(post_cfg, int(dst_rgb.shape[1]))
    if not merged and bar_px <= 0:
        return dst_rgb

    work = dst_rgb.float()
    _, h, w = work.shape

    exp = float(merged.get("exposure", 0.0))
    if abs(exp) > 1e-3:
        work = work * (2.0 ** max(-1.5, min(1.5, exp)))

    contrast = float(merged.get("contrast", 1.0))
    if abs(contrast - 1.0) > 1e-3:
        c = max(0.5, min(1.8, contrast))
        work = (work - 0.5) * c + 0.5

    temp = max(-0.5, min(0.5, float(merged.get("temperature", 0.0))))
    if abs(temp) > 1e-3:
        delta = temp * (42.0 / 255.0)
        work[0] = work[0] + delta
        work[2] = work[2] - delta

    sat = merged.get("saturation")
    if sat is not None and abs(float(sat) - 1.0) > 1e-3:
        s_val = max(0.0, min(2.0, float(sat)))
        luma = work[0:1] * 0.299 + work[1:2] * 0.587 + work[2:3] * 0.114
        work = luma + (work - luma) * s_val

    bloom_str = max(0.0, min(1.0, float(merged.get("bloom", merged.get("glow", 0.0)))))
    if bloom_str > 0.01 and quality.enable_bloom:
        bw = max(64, int(w * quality.post_scale))
        bh = max(36, int(h * quality.post_scale))
        bright = torch.clamp(work - (175.0 / 255.0), min=0.0)
        small = F.interpolate(bright.unsqueeze(0), size=(bh, bw), mode="area").squeeze(0)
        k = max(5, int(round(19 * quality.post_scale)) | 1)
        blurred = _separable_blur_gpu(small, k)
        bloom_up = F.interpolate(blurred.unsqueeze(0), size=(h, w), mode="bilinear", align_corners=False).squeeze(0)
        work = work + bloom_up * (bloom_str * 1.35)

    dof = max(0.0, min(1.0, float(merged.get("depth_of_field", merged.get("background_blur", 0.0)))))
    if dof > 0.02 and quality.enable_blur:
        k_dof = max(3, int(round(7 * dof)) | 1)
        blurred_full = _separable_blur_gpu(work, k_dof)
        dkey = (w, h)
        if dkey not in _V8_DOF_MASK_GPU_CACHE:
            xs = torch.linspace(-0.5, 0.5, w, device="cuda", dtype=torch.float32)
            ys = torch.linspace(-0.5, 0.5, h, device="cuda", dtype=torch.float32)
            yy, xx = torch.meshgrid(ys, xs, indexing="ij")
            dist = torch.sqrt(xx * xx + yy * yy)
            _V8_DOF_MASK_GPU_CACHE[dkey] = torch.clamp((dist - 0.22) * 2.0, 0.0, 1.0).unsqueeze(0)
        edge_mask = _V8_DOF_MASK_GPU_CACHE[dkey] * dof
        work = work * (1.0 - edge_mask) + blurred_full * edge_mask

    mb = max(0.0, min(1.0, float(merged.get("motion_blur", 0.0))))
    if mb > 0.02 and quality.enable_blur:
        k_mb = max(3, int(round(9 * mb)) | 1)
        pad = k_mb // 2
        km = torch.full((3, 1, 1, k_mb), 1.0 / k_mb, device="cuda", dtype=torch.float32)
        work = F.conv2d(work.unsqueeze(0), km, padding=(0, pad), groups=3).squeeze(0)

    ca = max(0.0, min(1.0, float(merged.get("chromatic_aberration", 0.0))))
    if ca > 0.02 and quality.enable_chromatic:
        shift = max(1, int(round(4 * ca)))
        r_src = work[0, :, :-shift].clone()
        b_src = work[2, :, shift:].clone()
        work[0, :, shift:] = r_src
        work[2, :, :-shift] = b_src

    fade = max(0.0, min(0.5, float(merged.get("fade", 0.0))))
    if fade > 1e-3:
        work = work * (1.0 - fade) + (28.0 / 255.0) * fade

    vig = max(0.0, min(1.0, float(merged.get("vignette", 0.0))))
    if vig > 1e-3:
        vkey = (w, h, round(vig, 3))
        if vkey not in _V8_VIGNETTE_GPU_CACHE:
            xs = torch.linspace(-0.5, 0.5, w, device="cuda", dtype=torch.float32)
            ys = torch.linspace(-0.5, 0.5, h, device="cuda", dtype=torch.float32)
            yy, xx = torch.meshgrid(ys, xs, indexing="ij")
            dist = torch.sqrt(xx * xx + yy * yy)
            _V8_VIGNETTE_GPU_CACHE[vkey] = (1.0 - torch.clamp((dist - 0.30) * 1.45, 0.0, 1.0) * vig).unsqueeze(0)
        work = work * _V8_VIGNETTE_GPU_CACHE[vkey]

    grain = max(0.0, min(0.5, float(merged.get("film_grain", 0.0))))
    if grain > 1e-3 and quality.enable_grain:
        work = work + torch.randn((1, h, w), device="cuda", dtype=torch.float32) * (grain * (28.0 / 255.0))

    if bar_px > 0:
        work[:, :bar_px, :] = 0.0
        work[:, max(0, h - bar_px):, :] = 0.0

    return torch.clamp(work, 0.0, 1.0).half()

