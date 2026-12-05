"""Tạo từng frame video: ảnh nền, camera zoom/pan, chuyển cảnh, stream ra numpy RGB."""

from __future__ import annotations

import difflib
import math
import subprocess
from pathlib import Path
from typing import Iterator

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import character
import config
import gpu_compositor
import style as style_lib
import subtitles
from scene_builder import SceneBuildResult
from timeline import CharacterConfig, SceneConfig, TimelineConfig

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
    vignette_override: float | None = None,
) -> np.ndarray:
    """Áp dụng hậu kỳ nhẹ: color grade, vignette, film/paper grain (theo config.py & style.json)."""
    st = style_lib.load_style()
    use_grain = config.ENABLE_FILM_GRAIN or st.paper_grain_enabled
    if not (config.ENABLE_COLOR_GRADE or config.ENABLE_VIGNETTE or use_grain):
        return frame_arr

    work = frame_arr.astype(np.float32)
    h, w, _ = work.shape

    if config.ENABLE_COLOR_GRADE:
        work = (work - 127.5) * config.COLOR_GRADE_CONTRAST + 127.5
        luma = (
            work[:, :, 0:1] * 0.299
            + work[:, :, 1:2] * 0.587
            + work[:, :, 2:3] * 0.114
        )
        work = luma + (work - luma) * config.COLOR_GRADE_SATURATION

    if config.ENABLE_VIGNETTE:
        v_str = vignette_override if vignette_override is not None else config.VIGNETTE_STRENGTH
        mask = _get_vignette_mask(w, h, float(v_str))
        work *= mask

    if use_grain:
        g_str = config.FILM_GRAIN_STRENGTH if config.ENABLE_FILM_GRAIN else st.paper_grain_strength
        sigma = g_str * 255.0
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


def _compose_mid_base(scene_res: SceneBuildResult) -> Image.Image:
    """Ghép sẵn 4 lớp nền (backdrop -> floor -> windows_decor -> mid) ở dạng RGB để crop nhanh mỗi frame."""
    canvas = Image.new("RGBA", (scene_res.width, scene_res.height), (255, 255, 255, 255))
    for lname in ("backdrop", "floor", "windows_decor", "mid"):
        canvas = Image.alpha_composite(canvas, scene_res.layers[lname])
    return canvas.convert("RGB")


def _resolve_character_overscan_xy(
    scene_res: SceneBuildResult,
    ch: CharacterConfig,
    scene_idx: int,
    u: float,
    local_t: float = 0.0,
) -> tuple[tuple[float, float], float]:
    """Tính tọa độ (x, y) của nhân vật trong không gian overscan từ sit_at / stand_at / position / move_to."""
    bg_w, bg_h = scene_res.width, scene_res.height

    if ch.sit_at:
        for seat in scene_res.seat_anchors:
            if seat.id == ch.sit_at:
                foot_y = seat.y + 0.15 * config.CHARACTER_BASE_HEIGHT * ch.scale
                return (seat.x, foot_y), 0.0
        valid_ids = [s.id for s in scene_res.seat_anchors]
        matches = difflib.get_close_matches(ch.sit_at, valid_ids, n=3, cutoff=0.35)
        hint = f" (Gợi ý: {', '.join(matches)})" if matches else f" (Hợp lệ: {', '.join(valid_ids) or 'không có'})"
        raise ValueError(f"Cảnh {scene_idx + 1}: sit_at='{ch.sit_at}' không tồn tại.{hint}")

    gy = ch.ground_y if ch.ground_y is not None else scene_res.ground_y_norm
    start_xy: tuple[float, float] | None = None
    if ch.stand_at:
        for st in scene_res.stand_anchors:
            if st.id == ch.stand_at:
                start_xy = (st.x, st.y)
                break
        if start_xy is None:
            valid_ids = [s.id for s in scene_res.stand_anchors]
            matches = difflib.get_close_matches(ch.stand_at, valid_ids, n=3, cutoff=0.35)
            hint = f" (Gợi ý: {', '.join(matches)})" if matches else f" (Hợp lệ: {', '.join(valid_ids) or 'không có'})"
            raise ValueError(f"Cảnh {scene_idx + 1}: stand_at='{ch.stand_at}' không tồn tại.{hint}")
    else:
        start_xy = character.resolve_position_px(ch.position, bg_w, bg_h, ground_y=gy)

    # Nếu ActionStep có move_to riêng, nội suy theo đoạn [step.start..step.end]
    active_move_to = ch.move_to
    step_u = u
    prev_xy = start_xy
    for step in ch.actions:
        if step.move_to is not None:
            step_end_xy = character.resolve_position_px(step.move_to, bg_w, bg_h, ground_y=gy)
            if step.start <= local_t <= step.end:
                dur = max(1e-4, step.end - step.start)
                step_u = (local_t - step.start) / dur
                curr_xy = (
                    prev_xy[0] + (step_end_xy[0] - prev_xy[0]) * step_u,
                    prev_xy[1] + (step_end_xy[1] - prev_xy[1]) * step_u,
                )
                return curr_xy, math.hypot(curr_xy[0] - prev_xy[0], curr_xy[1] - prev_xy[1])
            if local_t > step.end:
                prev_xy = step_end_xy
                start_xy = step_end_xy
                active_move_to = None

    if active_move_to is not None:
        end_xy = character.resolve_position_px(active_move_to, bg_w, bg_h, ground_y=gy)
        curr_xy = (
            start_xy[0] + (end_xy[0] - start_xy[0]) * step_u,
            start_xy[1] + (end_xy[1] - start_xy[1]) * step_u,
        )
        return curr_xy, math.hypot(curr_xy[0] - start_xy[0], curr_xy[1] - start_xy[1])
    return start_xy, 0.0


def _resolve_action_state(
    ch: CharacterConfig,
    local_t: float,
    blend_window: float = 0.35,
) -> tuple[str, str | None, float, str, dict[str, str] | None]:
    """Xác định (pose, prev_pose, pose_blend, expression, hold) tại thời điểm local_t từ ch.actions."""
    pose = ch.pose
    expr = ch.expression
    hold = ch.hold.model_dump() if ch.hold else None

    if not ch.actions:
        return pose, None, 1.0, expr, hold

    prev_pose: str | None = pose
    pose_blend = 1.0
    for idx, step in enumerate(ch.actions):
        if step.start <= local_t <= step.end:
            new_pose = step.pose or pose
            new_expr = step.expression or expr
            new_hold = step.hold.model_dump() if step.hold else hold
            if idx > 0 and ch.actions[idx - 1].pose:
                prev_pose = ch.actions[idx - 1].pose
            dt = max(0.0, local_t - step.start)
            if dt < blend_window and prev_pose and prev_pose != new_pose:
                pose_blend = dt / blend_window
            return new_pose, prev_pose, pose_blend, new_expr, new_hold
        if local_t > step.end and step.pose:
            prev_pose = step.pose
            pose = step.pose
            if step.expression:
                expr = step.expression
            if step.hold:
                hold = step.hold.model_dump()

    return pose, None, 1.0, expr, hold


def _extract_audio_envelope(audio_path: str | None, fps: int) -> np.ndarray | None:
    """Đọc biên độ RMS theo từng frame từ file audio bằng ffmpeg + numpy cho lip-sync."""
    if not audio_path or not config.ENABLE_LIP_SYNC:
        return None
    sample_rate = 16000
    cmd = [
        "ffmpeg", "-v", "error", "-i", audio_path,
        "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=True)
    except subprocess.SubprocessError:
        return None
    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if samples.size == 0:
        return None
    hop = max(1, sample_rate // max(1, fps))
    num_frames = samples.size // hop
    if num_frames <= 0:
        return None
    trimmed = samples[: num_frames * hop].reshape(num_frames, hop)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1))
    peak = float(np.percentile(rms, 95)) if rms.size > 0 else 1.0
    return np.clip(rms / max(1e-4, peak), 0.0, 1.0)


def _apply_weather_overlay(
    frame_img: Image.Image,
    weather: str,
    local_t: float,
    out_w: int,
    out_h: int,
) -> Image.Image:
    """Vẽ hiệu ứng thời tiết mưa/tuyết động phân bố ngẫu nhiên đều trên khung hình."""
    if weather not in ("rain", "snow"):
        return frame_img
    import random

    overlay = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    wrng = random.Random(2026)
    if weather == "rain":
        for _ in range(110):
            x0 = wrng.uniform(0, out_w)
            y0 = wrng.uniform(0, out_h)
            spd = wrng.uniform(850, 1250)
            x = int((x0 - local_t * 210) % out_w)
            y = int((y0 + local_t * spd) % out_h)
            draw.line([(x, y), (x - 7, y + 24)], fill=(200, 224, 255, 130), width=2)
    else:
        for i in range(75):
            x0 = wrng.uniform(0, out_w)
            y0 = wrng.uniform(0, out_h)
            spd = wrng.uniform(110, 180)
            x = int((x0 + math.sin(local_t * 1.5 + i) * 24) % out_w)
            y = int((y0 + local_t * spd) % out_h)
            r = 3 + (i % 3)
            draw.ellipse([(x - r, y - r), (x + r, y + r)], fill=(250, 252, 255, 185))
    return Image.alpha_composite(frame_img.convert("RGBA"), overlay).convert("RGB")


def _render_scene_frame_gpu(
    bg_source: SceneBuildResult,
    gpu_bufs: gpu_compositor.GpuSceneBuffers,
    bg_avg_rgb: tuple[float, float, float],
    scene: SceneConfig,
    scene_idx: int,
    local_t: float,
    u: float,
    out_w: int,
    out_h: int,
    mouth_open_override: float | None = None,
) -> np.ndarray:
    """Ghép toàn bộ frame 1080p trên GPU CUDA (zoom/pan, parallax, nhân vật, foreground, lighting, hậu kỳ)."""
    box = _compute_camera_box(bg_source.width, bg_source.height, out_w, out_h, scene.camera, u)
    if config.ENABLE_PARALLAX and scene.camera != "static":
        u_far = 0.5 + (u - 0.5) * config.PARALLAX_FAR_SPEED
        box_far = _compute_camera_box(bg_source.width, bg_source.height, out_w, out_h, scene.camera, u_far)
    else:
        box_far = box

    far_c = gpu_compositor.crop_resize_gpu(gpu_bufs.far_t, box_far, gpu_bufs.bg_w, gpu_bufs.bg_h, out_w, out_h)
    mid_c = gpu_compositor.crop_resize_gpu(gpu_bufs.mid_t, box, gpu_bufs.bg_w, gpu_bufs.bg_h, out_w, out_h)
    dst_rgb = far_c[:3]
    dst_rgb = gpu_compositor.alpha_over_rgb_gpu(dst_rgb, mid_c)

    crop_w = max(1e-4, box[2] - box[0])
    crop_h = max(1e-4, box[3] - box[1])
    base_scale = min(bg_source.width / out_w, bg_source.height / out_h)
    cam_zoom_mul = base_scale / (crop_w / out_w)

    for ch in scene.character:
        overscan_xy, distance_px = _resolve_character_overscan_xy(bg_source, ch, scene_idx, u, local_t=local_t)
        render_xy = (
            (overscan_xy[0] - box[0]) * out_w / crop_w,
            (overscan_xy[1] - box[1]) * out_h / crop_h,
        )
        pose_now, prev_pose, pose_blend, expr_now, hold_now = _resolve_action_state(ch, local_t)
        char_rgba = character.draw_character(
            char_id=ch.id,
            mode=ch.mode,
            pose=pose_now,
            t=local_t,
            position=render_xy,
            scale=ch.scale * cam_zoom_mul,
            facing=ch.facing,
            expression=expr_now,
            distance_px=distance_px,
            scene_u=u,
            allow_draft_placeholder=True,
            prev_pose=prev_pose,
            pose_blend=pose_blend,
            speaking=ch.speaking,
            hold=hold_now,
            mouth_open_override=(mouth_open_override if ch.speaking else None),
            is_sitting=bool(ch.sit_at),
        )
        dst_rgb = gpu_compositor.paste_character_gpu(
            dst_rgb, char_rgba, render_xy, bg_avg_rgb, config.CHARACTER_AMBIENT_TINT_STRENGTH
        )

    fg_c = gpu_compositor.crop_resize_gpu(gpu_bufs.fg_t, box, gpu_bufs.bg_w, gpu_bufs.bg_h, out_w, out_h)
    dst_rgb = gpu_compositor.alpha_over_rgb_gpu(dst_rgb, fg_c)

    light_c = gpu_compositor.crop_resize_gpu(gpu_bufs.light_t, box, gpu_bufs.bg_w, gpu_bufs.bg_h, out_w, out_h)
    dst_rgb = gpu_compositor.alpha_over_rgb_gpu(dst_rgb, light_c)

    st = style_lib.load_style()
    vig_str: float | None = config.VIGNETTE_STRENGTH if config.ENABLE_VIGNETTE else None
    if scene.background and config.ENABLE_VIGNETTE:
        tcfg = st.get_time_settings(scene.background.time_of_day)
        vig_str = float(tcfg.get("vignette_strength", config.VIGNETTE_STRENGTH))

    grain_str = (
        config.FILM_GRAIN_STRENGTH
        if config.ENABLE_FILM_GRAIN
        else (st.paper_grain_strength if st.paper_grain_enabled else 0.0)
    )
    sub_overlay = (
        subtitles.render_subtitle_overlay(scene.subtitle, out_w, out_h)
        if scene.subtitle and scene.subtitle.strip()
        else None
    )

    frame_arr = gpu_compositor.finalize_frame_gpu(
        dst_rgb=dst_rgb,
        contrast=config.COLOR_GRADE_CONTRAST,
        saturation=config.COLOR_GRADE_SATURATION,
        enable_color_grade=config.ENABLE_COLOR_GRADE,
        vignette_strength=vig_str,
        grain_strength=grain_str,
        subtitle_overlay=sub_overlay,
    )
    if scene.background and scene.background.weather in ("rain", "snow"):
        frame_img = _apply_weather_overlay(
            Image.fromarray(frame_arr, mode="RGB"), scene.background.weather, local_t, out_w, out_h
        )
        frame_arr = np.asarray(frame_img, dtype=np.uint8)
    return frame_arr


def _render_scene_frame(
    bg_source: SceneBuildResult | Image.Image,
    mid_base: Image.Image,
    bg_avg_rgb: tuple[float, float, float],
    scene: SceneConfig,
    scene_idx: int,
    local_t: float,
    u: float,
    out_w: int,
    out_h: int,
    rng: np.random.Generator,
    draft: bool = False,
    mouth_open_override: float | None = None,
) -> np.ndarray:
    """Kết hợp nền (camera + parallax đa lớp), nhân vật theo anchor, foreground occluder, lighting, hậu kỳ và phụ đề."""
    vig_override: float | None = None
    if isinstance(bg_source, SceneBuildResult):
        box = _compute_camera_box(bg_source.width, bg_source.height, out_w, out_h, scene.camera, u)
        if config.ENABLE_PARALLAX and scene.camera != "static":
            u_far = 0.5 + (u - 0.5) * config.PARALLAX_FAR_SPEED
            box_far = _compute_camera_box(bg_source.width, bg_source.height, out_w, out_h, scene.camera, u_far)
            far_img = bg_source.layers["backdrop"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box_far)
            win_img = bg_source.layers["windows_decor"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box_far)
            floor_img = bg_source.layers["floor"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)
            mid_img = bg_source.layers["mid"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)
            frame_img = Image.alpha_composite(far_img, win_img)
            frame_img = Image.alpha_composite(frame_img, floor_img)
            frame_img = Image.alpha_composite(frame_img, mid_img)
        else:
            frame_img = mid_base.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box).convert("RGBA")

        crop_w = max(1e-4, box[2] - box[0])
        crop_h = max(1e-4, box[3] - box[1])
        base_scale = min(bg_source.width / out_w, bg_source.height / out_h)
        cam_zoom_mul = base_scale / (crop_w / out_w)

        for ch in scene.character:
            overscan_xy, distance_px = _resolve_character_overscan_xy(bg_source, ch, scene_idx, u, local_t=local_t)
            render_xy = (
                (overscan_xy[0] - box[0]) * out_w / crop_w,
                (overscan_xy[1] - box[1]) * out_h / crop_h,
            )
            pose_now, prev_pose, pose_blend, expr_now, hold_now = _resolve_action_state(ch, local_t)
            char_rgba = character.draw_character(
                char_id=ch.id,
                mode=ch.mode,
                pose=pose_now,
                t=local_t,
                position=render_xy,
                scale=ch.scale * cam_zoom_mul,
                facing=ch.facing,
                expression=expr_now,
                distance_px=distance_px,
                scene_u=u,
                allow_draft_placeholder=True,
                prev_pose=prev_pose,
                pose_blend=pose_blend,
                speaking=ch.speaking,
                hold=hold_now,
                mouth_open_override=(mouth_open_override if ch.speaking else None),
                is_sitting=bool(ch.sit_at),
            )
            char_rgba = _apply_ambient_tint(char_rgba, bg_avg_rgb)
            frame_img = character.paste_character(frame_img.convert("RGB"), char_rgba, render_xy).convert("RGBA")

        # Ghép lớp foreground (mặt bàn, tay vịn sofa...) ĐÈ lên nhân vật
        fg_crop = bg_source.layers["foreground"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)
        frame_img = Image.alpha_composite(frame_img, fg_crop)

        # Ghép lớp ánh sáng (đèn, cửa sổ, ngày/đêm)
        light_crop = bg_source.layers["lighting"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)
        frame_img = Image.alpha_composite(frame_img, light_crop).convert("RGB")

        if scene.background:
            frame_img = _apply_weather_overlay(frame_img, scene.background.weather, local_t, out_w, out_h)
            tcfg = style_lib.load_style().get_time_settings(scene.background.time_of_day)
            vig_override = float(tcfg.get("vignette_strength", config.VIGNETTE_STRENGTH))
    else:
        frame_img = _render_parallax_background(mid_base, scene.camera, u, out_w, out_h)

        for ch in scene.character:
            start_xy = character.resolve_position_px(ch.position, out_w, out_h, ground_y=ch.ground_y)
            if ch.move_to is not None:
                end_xy = character.resolve_position_px(ch.move_to, out_w, out_h, ground_y=ch.ground_y)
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
            cam_zoom_mul = _compute_camera_character_scale(mid_base, scene.camera, u, out_w, out_h)

            char_rgba = character.draw_character(
                char_id=ch.id,
                mode=ch.mode,
                pose=ch.pose,
                t=local_t,
                position=render_xy,
                scale=ch.scale * cam_zoom_mul,
                facing=ch.facing,
                expression=ch.expression,
                distance_px=distance_px,
                scene_u=u,
                allow_draft_placeholder=draft,
            )
            char_rgba = _apply_ambient_tint(char_rgba, bg_avg_rgb)
            frame_img = character.paste_character(frame_img, char_rgba, render_xy)

    # Áp color grade, vignette, grain SAU khi ghép toàn bộ nhân vật & foreground
    frame_arr = _apply_post_processing(
        np.asarray(frame_img, dtype=np.uint8), rng, vignette_override=vig_override
    )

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
    backgrounds: dict[int, SceneBuildResult | Image.Image],
    preview_seconds: float | None = None,
    draft: bool = False,
    audio_path: str | None = None,
) -> Iterator[tuple[int, np.ndarray]]:
    """Sinh tuần tự từng frame RGB (scene_index, ndarray HxWx3) để stream vào FFmpeg."""
    out_w, out_h = timeline.width, timeline.height
    fps = timeline.fps
    total_frames = count_total_frames(timeline, preview_seconds)
    audio_env = _extract_audio_envelope(audio_path, fps)

    use_gpu = gpu_compositor.is_gpu_available()
    if use_gpu:
        print("[RENDER] Bật tăng tốc ghép frame bằng GPU CUDA.")

    prev_scene_last_frame: np.ndarray | None = None
    rendered_frames = 0
    rng = np.random.default_rng(timeline.seed)

    for scene_idx, scene in enumerate(timeline.scenes):
        if rendered_frames >= total_frames:
            break

        bg_source = backgrounds[scene_idx]
        mid_base = _compose_mid_base(bg_source) if isinstance(bg_source, SceneBuildResult) else bg_source
        gpu_bufs = (
            gpu_compositor.upload_scene_to_gpu(bg_source)
            if use_gpu and isinstance(bg_source, SceneBuildResult)
            else None
        )
        # Tính màu ánh sáng trung bình của ảnh nền (1 lần/cảnh) để nhuộm nhẹ nhân vật
        small_bg = np.asarray(mid_base.resize((64, 36)), dtype=np.float32)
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
            mouth_env = (
                float(audio_env[rendered_frames])
                if audio_env is not None and rendered_frames < len(audio_env)
                else None
            )
            if gpu_bufs is not None and isinstance(bg_source, SceneBuildResult):
                frame = _render_scene_frame_gpu(
                    bg_source, gpu_bufs, bg_avg_rgb, scene, scene_idx, local_t, u, out_w, out_h,
                    mouth_open_override=mouth_env,
                )
            else:
                frame = _render_scene_frame(
                    bg_source, mid_base, bg_avg_rgb, scene, scene_idx, local_t, u, out_w, out_h, rng,
                    draft=draft, mouth_open_override=mouth_env,
                )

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


def render_storyboard(
    timeline: TimelineConfig,
    backgrounds: dict[int, SceneBuildResult | Image.Image],
    out_path: Path | None = None,
) -> Path:
    """Xuất contact sheet storyboard.png gồm 1 frame đại diện cho mỗi cảnh (không render video)."""
    target = out_path or (config.OUTPUT_DIR / "storyboard.png")
    out_w, out_h = timeline.width, timeline.height
    rng = np.random.default_rng(timeline.seed)

    cols = 2 if len(timeline.scenes) > 1 else 1
    rows = (len(timeline.scenes) + cols - 1) // cols
    cell_w, cell_h = 640, 360
    pad = 16
    sheet = Image.new(
        "RGB",
        (cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad),
        (22, 24, 30),
    )
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for idx, scene in enumerate(timeline.scenes):
        bg_source = backgrounds[idx]
        mid_base = _compose_mid_base(bg_source) if isinstance(bg_source, SceneBuildResult) else bg_source
        small_bg = np.asarray(mid_base.resize((64, 36)), dtype=np.float32)
        bg_avg_rgb = (
            float(small_bg[:, :, 0].mean()),
            float(small_bg[:, :, 1].mean()),
            float(small_bg[:, :, 2].mean()),
        )
        frame_arr = _render_scene_frame(
            bg_source, mid_base, bg_avg_rgb, scene, idx, scene.duration * 0.5, 0.5, out_w, out_h, rng, draft=True
        )
        thumb = Image.fromarray(frame_arr, mode="RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_w + pad)
        y = pad + r * (cell_h + pad)
        sheet.paste(thumb, (x, y))

        tmpl = scene.background.template if scene.background else "draft"
        label = f"Canh {idx + 1} ({scene.start:.1f}s-{scene.end:.1f}s) | {tmpl}"
        draw.rectangle([(x + 8, y + 8), (x + 340, y + 32)], fill=(15, 18, 24))
        draw.text((x + 14, y + 14), label, fill=(255, 255, 255), font=font)

    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target, format="PNG")
    return target

