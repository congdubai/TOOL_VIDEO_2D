"""Tạo từng frame video: ảnh nền, camera zoom/pan, chuyển cảnh, stream ra numpy RGB."""

from __future__ import annotations

import math
from typing import Iterator

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import character
import config
import subtitles
from timeline import SceneConfig, TimelineConfig

_VIGNETTE_CACHE: dict[tuple[int, int, float], np.ndarray] = {}

# Bảng màu gradient cho chế độ --draft (mỗi cảnh một tông màu dễ phân biệt)
_DRAFT_PALETTES: list[tuple[tuple[int, int, int], tuple[int, int, int]]] = [
    ((22, 34, 62), (48, 82, 130)),
    ((34, 48, 68), (82, 108, 138)),
    ((28, 52, 58), (64, 122, 128)),
    ((46, 34, 64), (102, 74, 136)),
    ((58, 36, 44), (126, 78, 88)),
]


def ease_in_out(t: float) -> float:
    """Hàm easing mượt (cosine ease-in-out) cho t trong [0, 1]."""
    clamped = max(0.0, min(1.0, t))
    return 0.5 * (1.0 - math.cos(math.pi * clamped))


def create_placeholder_background(
    scene_index: int,
    scene: SceneConfig,
    width: int,
    height: int,
) -> Image.Image:
    """Tạo ảnh nền placeholder (gradient + lưới) ở kích thước overscan cho chế độ --draft."""
    bg_w = int(round(width * config.BACKGROUND_OVERSCAN))
    bg_h = int(round(height * config.BACKGROUND_OVERSCAN))

    c_top, c_bottom = _DRAFT_PALETTES[scene_index % len(_DRAFT_PALETTES)]
    y_ratio = np.linspace(0.0, 1.0, bg_h, dtype=np.float32)[:, None, None]
    top_arr = np.array(c_top, dtype=np.float32)[None, None, :]
    bot_arr = np.array(c_bottom, dtype=np.float32)[None, None, :]
    grad = (top_arr * (1.0 - y_ratio) + bot_arr * y_ratio).astype(np.uint8)
    grad = np.broadcast_to(grad, (bg_h, bg_w, 3)).copy()

    img = Image.fromarray(grad, mode="RGB")
    draw = ImageDraw.Draw(img)

    # Vẽ lưới nhẹ để dễ quan sát chuyển động camera (pan/zoom)
    grid_step = 120
    grid_color = (255, 255, 255)
    for x in range(0, bg_w, grid_step):
        draw.line([(x, 0), (x, bg_h)], fill=(65, 85, 115), width=1)
    for y in range(0, bg_h, grid_step):
        draw.line([(0, y), (bg_w, y)], fill=(65, 85, 115), width=1)

    # Ghi nhãn cảnh để tiện kiểm tra khi chạy --draft
    font = ImageFont.load_default()
    label = f"[DRAFT] Canh {scene_index + 1}: {scene.background_prompt[:60]}"
    draw.rectangle([(40, 40), (min(bg_w - 40, 900), 100)], fill=(15, 20, 35), outline=grid_color)
    draw.text((56, 62), label, fill=(235, 240, 250), font=font)
    return img


def _compute_camera_box(
    bg_w: int,
    bg_h: int,
    out_w: int,
    out_h: int,
    camera: str,
    u: float,
) -> tuple[float, float, float, float]:
    """Tính khung crop (float) theo loại camera và tiến độ u trong [0, 1]."""
    e = ease_in_out(u)
    base_scale = min(bg_w / out_w, bg_h / out_h)

    if camera == "static":
        crop_w = out_w * base_scale
        crop_h = out_h * base_scale
        x0 = (bg_w - crop_w) * 0.5
        y0 = (bg_h - crop_h) * 0.5
        return (x0, y0, x0 + crop_w, y0 + crop_h)

    if camera in ("slow_zoom_in", "slow_zoom_out"):
        max_scale = base_scale
        min_scale = max(1.0, base_scale / config.CAMERA_ZOOM_FACTOR)
        scale = (
            max_scale + (min_scale - max_scale) * e
            if camera == "slow_zoom_in"
            else min_scale + (max_scale - min_scale) * e
        )
        crop_w = out_w * scale
        crop_h = out_h * scale
        x0 = (bg_w - crop_w) * 0.5
        y0 = (bg_h - crop_h) * 0.5
        return (x0, y0, x0 + crop_w, y0 + crop_h)

    # Các chế độ pan: giữ kích thước crop nhỏ hơn nền để có biên độ trượt
    pan_scale = min(base_scale, config.CAMERA_PAN_CROP_SCALE)
    crop_w = out_w * pan_scale
    crop_h = out_h * pan_scale
    max_dx = max(0.0, bg_w - crop_w)
    max_dy = max(0.0, bg_h - crop_h)

    if camera == "pan_left":
        x0 = max_dx * (1.0 - e)
        y0 = max_dy * 0.5
    elif camera == "pan_right":
        x0 = max_dx * e
        y0 = max_dy * 0.5
    elif camera == "pan_up":
        x0 = max_dx * 0.5
        y0 = max_dy * (1.0 - e)
    elif camera == "pan_down":
        x0 = max_dx * 0.5
        y0 = max_dy * e
    else:
        x0 = max_dx * 0.5
        y0 = max_dy * 0.5

    return (x0, y0, x0 + crop_w, y0 + crop_h)


def render_camera_frame(
    bg: Image.Image,
    camera: str,
    u: float,
    out_w: int,
    out_h: int,
) -> Image.Image:
    """Cắt và resize sub-pixel bằng Lanczos để tránh rung giật khi pan/zoom."""
    bg_w, bg_h = bg.size
    box = _compute_camera_box(bg_w, bg_h, out_w, out_h, camera, u)
    return bg.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)


def _get_vignette_mask(width: int, height: int, strength: float) -> np.ndarray:
    """Tạo mặt nạ vignette (tối nhẹ 4 góc) và cache theo kích thước."""
    key = (width, height, strength)
    if key in _VIGNETTE_CACHE:
        return _VIGNETTE_CACHE[key]

    x = np.linspace(-1.0, 1.0, width, dtype=np.float32)
    y = np.linspace(-1.0, 1.0, height, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)
    dist_sq = np.clip((xx * xx + yy * yy) * 0.5, 0.0, 1.0)
    mask = (1.0 - strength * (dist_sq ** 1.25))[:, :, None]
    _VIGNETTE_CACHE[key] = mask
    return mask


def _apply_post_processing(
    frame_arr: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """Áp dụng hậu kỳ nhẹ: color grade, vignette, film grain (bật/tắt trong config.py)."""
    if not (config.ENABLE_COLOR_GRADE or config.ENABLE_VIGNETTE or config.ENABLE_FILM_GRAIN):
        return frame_arr

    work = frame_arr.astype(np.float32)
    h, w, _ = work.shape

    if config.ENABLE_COLOR_GRADE:
        # Tăng nhẹ tương phản và độ bão hòa màu
        work = (work - 127.5) * config.COLOR_GRADE_CONTRAST + 127.5
        luma = (
            work[:, :, 0:1] * 0.299
            + work[:, :, 1:2] * 0.587
            + work[:, :, 2:3] * 0.114
        )
        work = luma + (work - luma) * config.COLOR_GRADE_SATURATION

    if config.ENABLE_VIGNETTE:
        mask = _get_vignette_mask(w, h, config.VIGNETTE_STRENGTH)
        work *= mask

    if config.ENABLE_FILM_GRAIN:
        sigma = config.FILM_GRAIN_STRENGTH * 255.0
        noise = rng.normal(0.0, sigma, size=(h, w, 1)).astype(np.float32)
        work += noise

    return np.clip(work, 0.0, 255.0).astype(np.uint8)


def _render_parallax_background(
    bg: Image.Image,
    camera: str,
    u: float,
    out_w: int,
    out_h: int,
) -> Image.Image:
    """Render nền với parallax 2 lớp (lớp xa phía trên trượt chậm hơn lớp giữa)."""
    mid_img = render_camera_frame(bg, camera, u, out_w, out_h)
    if not config.ENABLE_PARALLAX or camera == "static":
        return mid_img

    u_far = 0.5 + (u - 0.5) * config.PARALLAX_FAR_SPEED
    far_img = render_camera_frame(bg, camera, u_far, out_w, out_h)

    mid_arr = np.asarray(mid_img, dtype=np.float32)
    far_arr = np.asarray(far_img, dtype=np.float32)

    # Trộn mượt lớp xa ở phần trên khung hình (0% -> 45% chiều cao)
    y_blend = np.ones((out_h, 1, 1), dtype=np.float32)
    y_norm = np.linspace(0.0, 1.0, out_h, dtype=np.float32)[:, None, None]
    # 1.0 ở gần/dưới, 0.0 ở xa/trên
    y_blend = np.clip((y_norm - 0.22) / 0.26, 0.0, 1.0)
    blended = far_arr * (1.0 - y_blend) + mid_arr * y_blend
    return Image.fromarray(np.clip(blended, 0.0, 255.0).astype(np.uint8), mode="RGB")


def _compute_character_parallax_offset(
    camera: str,
    u: float,
    out_w: int,
    out_h: int,
) -> tuple[float, float]:
    """Dịch chuyển nhẹ nhân vật (lớp gần) nhanh hơn nền để tạo chiều sâu parallax."""
    if not config.ENABLE_PARALLAX or camera == "static":
        return (0.0, 0.0)

    e = ease_in_out(u) - 0.5
    delta = (config.PARALLAX_NEAR_SPEED - 1.0)
    shift_x = out_w * 0.06 * delta
    shift_y = out_h * 0.04 * delta

    if camera == "pan_left":
        return (shift_x * e, 0.0)
    if camera == "pan_right":
        return (-shift_x * e, 0.0)
    if camera == "pan_up":
        return (0.0, shift_y * e)
    if camera == "pan_down":
        return (0.0, -shift_y * e)
    return (0.0, 0.0)


def _compute_camera_character_scale(
    bg: Image.Image,
    camera: str,
    u: float,
    out_w: int,
    out_h: int,
) -> float:
    """Tính tỉ lệ phóng đại nhân vật đồng bộ khi camera zoom in/out."""
    if camera not in ("slow_zoom_in", "slow_zoom_out"):
        return 1.0
    bg_w, bg_h = bg.size
    base_scale = min(bg_w / out_w, bg_h / out_h)
    box = _compute_camera_box(bg_w, bg_h, out_w, out_h, camera, u)
    curr_scale = (box[2] - box[0]) / out_w
    if curr_scale <= 1e-4:
        return 1.0
    return base_scale / curr_scale


def _apply_ambient_tint(
    char_rgba: Image.Image,
    bg_avg_rgb: tuple[float, float, float],
) -> Image.Image:
    """Nhuộm nhẹ ánh sáng môi trường của ảnh nền lên nhân vật để khớp tông màu."""
    strength = config.CHARACTER_AMBIENT_TINT_STRENGTH
    if strength <= 0.0:
        return char_rgba
    arr = np.asarray(char_rgba, dtype=np.float32).copy()
    tint = np.array(bg_avg_rgb, dtype=np.float32)[None, None, :]
    arr[:, :, :3] = arr[:, :, :3] * (1.0 - strength) + tint * strength
    return Image.fromarray(np.clip(arr, 0.0, 255.0).astype(np.uint8), mode="RGBA")


def _render_scene_frame(
    bg: Image.Image,
    bg_avg_rgb: tuple[float, float, float],
    scene: SceneConfig,
    local_t: float,
    u: float,
    out_w: int,
    out_h: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Kết hợp nền (camera + parallax), nhân vật, hậu kỳ và phụ đề thành frame RGB."""
    frame_img = _render_parallax_background(bg, scene.camera, u, out_w, out_h)

    if scene.character is not None:
        ch = scene.character
        start_xy = character.resolve_position_px(ch.position, out_w, out_h)
        if ch.move_to is not None:
            end_xy = character.resolve_position_px(ch.move_to, out_w, out_h)
            curr_xy = (
                start_xy[0] + (end_xy[0] - start_xy[0]) * u,
                start_xy[1] + (end_xy[1] - start_xy[1]) * u,
            )
            distance_px = math.hypot(curr_xy[0] - start_xy[0], curr_xy[1] - start_xy[1])
        else:
            curr_xy = start_xy
            distance_px = 0.0

        px_off, py_off = _compute_character_parallax_offset(scene.camera, u, out_w, out_h)
        render_xy = (curr_xy[0] + px_off, curr_xy[1] + py_off)
        cam_zoom_mul = _compute_camera_character_scale(bg, scene.camera, u, out_w, out_h)

        char_rgba = character.draw_character(
            pose=ch.pose,
            t=local_t,
            position=render_xy,
            scale=ch.scale * cam_zoom_mul,
            facing=ch.facing,
            expression=ch.expression,
            distance_px=distance_px,
        )
        char_rgba = _apply_ambient_tint(char_rgba, bg_avg_rgb)
        frame_img = character.paste_character(frame_img, char_rgba, render_xy)

    frame_arr = _apply_post_processing(np.asarray(frame_img, dtype=np.uint8), rng)

    if scene.subtitle and scene.subtitle.strip():
        frame_img = subtitles.apply_subtitle(Image.fromarray(frame_arr, mode="RGB"), scene.subtitle)
        frame_arr = np.asarray(frame_img, dtype=np.uint8)

    return frame_arr


def _blend_transition(
    prev_frame: np.ndarray | None,
    curr_frame: np.ndarray,
    transition: str,
    alpha: float,
) -> np.ndarray:
    """Trộn frame cảnh trước và cảnh sau theo hiệu ứng chuyển cảnh."""
    a = ease_in_out(alpha)
    if transition == "fade":
        if prev_frame is None:
            return (curr_frame.astype(np.float32) * a).astype(np.uint8)
        if a < 0.5:
            fade_out = 1.0 - (a * 2.0)
            return (prev_frame.astype(np.float32) * fade_out).astype(np.uint8)
        fade_in = (a - 0.5) * 2.0
        return (curr_frame.astype(np.float32) * fade_in).astype(np.uint8)

    if prev_frame is None or transition == "cut":
        return curr_frame

    if transition == "crossfade":
        blended = prev_frame.astype(np.float32) * (1.0 - a) + curr_frame.astype(np.float32) * a
        return blended.astype(np.uint8)

    h, w, _ = curr_frame.shape
    offset = int(round(w * a))
    out = np.empty_like(curr_frame)

    if transition == "slide_left":
        # Cảnh mới trượt từ phải sang trái
        if offset < w:
            out[:, : w - offset] = prev_frame[:, offset:]
        if offset > 0:
            out[:, w - offset :] = curr_frame[:, :offset]
        return out

    if transition == "slide_right":
        # Cảnh mới trượt từ trái sang phải
        if offset > 0:
            out[:, :offset] = curr_frame[:, w - offset :]
        if offset < w:
            out[:, offset:] = prev_frame[:, : w - offset]
        return out

    return curr_frame


def count_total_frames(timeline: TimelineConfig, preview_seconds: float | None = None) -> int:
    """Tính tổng số frame cần render (hỗ trợ --preview)."""
    target_end = timeline.total_duration
    if preview_seconds is not None:
        target_end = min(target_end, preview_seconds)
    return max(1, int(round(target_end * timeline.fps)))


def generate_frames(
    timeline: TimelineConfig,
    backgrounds: dict[int, Image.Image],
    preview_seconds: float | None = None,
) -> Iterator[tuple[int, np.ndarray]]:
    """Sinh tuần tự từng frame RGB (scene_index, ndarray HxWx3) để stream vào FFmpeg."""
    out_w, out_h = timeline.width, timeline.height
    fps = timeline.fps
    total_frames = count_total_frames(timeline, preview_seconds)

    prev_scene_last_frame: np.ndarray | None = None
    rendered_frames = 0
    rng = np.random.default_rng(timeline.seed)

    for scene_idx, scene in enumerate(timeline.scenes):
        if rendered_frames >= total_frames:
            break

        bg = backgrounds[scene_idx]
        # Tính màu ánh sáng trung bình của ảnh nền (1 lần/cảnh) để nhuộm nhẹ nhân vật
        small_bg = np.asarray(bg.resize((64, 36)), dtype=np.float32)
        bg_avg_rgb = (
            float(small_bg[:, :, 0].mean()),
            float(small_bg[:, :, 1].mean()),
            float(small_bg[:, :, 2].mean()),
        )
        scene_start_frame = int(round(scene.start * fps))
        scene_end_frame = int(round(scene.end * fps))
        scene_frames = max(1, scene_end_frame - scene_start_frame)
        trans_frames = (
            int(round(scene.transition_duration * fps))
            if scene.transition != "cut"
            else 0
        )

        last_frame_of_scene: np.ndarray | None = None
        for local_idx in range(scene_frames):
            if rendered_frames >= total_frames:
                break

            u = local_idx / max(1, scene_frames - 1)
            local_t = local_idx / fps
            frame = _render_scene_frame(bg, bg_avg_rgb, scene, local_t, u, out_w, out_h, rng)

            if trans_frames > 0 and local_idx < trans_frames:
                alpha = (local_idx + 1) / trans_frames
                frame = _blend_transition(
                    prev_scene_last_frame,
                    frame,
                    scene.transition,
                    alpha,
                )

            last_frame_of_scene = frame
            rendered_frames += 1
            yield scene_idx, frame

        prev_scene_last_frame = last_frame_of_scene

