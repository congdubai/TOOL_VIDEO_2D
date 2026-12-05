"""Gọi FFmpeg nhận frame qua pipe (stdin), ghép audio và xuất file MP4."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Iterable

import numpy as np
from tqdm import tqdm

import config
from timeline import TimelineConfig


def _sanitize_filename(name: str) -> str:
    """Chuyển tiêu đề thành tên file an toàn trên Windows/Linux."""
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", name.strip())
    return cleaned or "output"


def _detect_video_encoder() -> str:
    """Kiểm tra h264_nvenc có hoạt động không, nếu không thì fallback sang libx264."""
    try:
        enc_check = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            check=True,
        )
        if "h264_nvenc" in enc_check.stdout:
            # Kiểm tra nhanh xem driver GPU có thực sự chạy được h264_nvenc không
            probe = subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=black:s=256x256:d=0.1",
                    "-c:v",
                    "h264_nvenc",
                    "-f",
                    "null",
                    "-",
                ],
                capture_output=True,
                text=True,
            )
            if probe.returncode == 0:
                return "h264_nvenc"
    except subprocess.SubprocessError:
        pass
    return "libx264"


def render_video(
    timeline: TimelineConfig,
    frames: Iterable[tuple[int, np.ndarray]],
    total_frames: int,
    audio_path: str | None = None,
    output_path: Path | None = None,
    quality: str = "standard",
    bitrate: str | None = None,
) -> Path:
    """Stream raw RGB24 frames vào FFmpeg để xuất MP4 chuẩn H.264 +faststart."""
    if output_path is None:
        safe_title = _sanitize_filename(timeline.title)
        output_path = config.OUTPUT_DIR / f"{safe_title}.mp4"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    encoder = _detect_video_encoder()
    print(f"[RENDER] Bộ mã hóa video: {encoder}")

    cmd: list[str] = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{timeline.width}x{timeline.height}",
        "-r",
        str(timeline.fps),
        "-i",
        "-",
    ]

    if audio_path:
        cmd.extend(["-i", audio_path, "-c:a", "aac", "-b:a", "192k", "-shortest"])

    cmd.extend(["-c:v", encoder])
    cq_map = {"draft": "28", "standard": "23", "high": "18"}
    crf_map = {"draft": "26", "standard": "22", "high": "18"}
    if encoder == "h264_nvenc":
        cmd.extend(["-preset", "p4"])
        if bitrate:
            cmd.extend(["-b:v", str(bitrate), "-maxrate", str(bitrate)])
        else:
            cmd.extend(["-cq", cq_map.get(quality, "23")])
    else:
        cmd.extend(["-preset", "medium"])
        if bitrate:
            cmd.extend(["-b:v", str(bitrate), "-maxrate", str(bitrate)])
        else:
            cmd.extend(["-crf", crf_map.get(quality, "22")])

    cmd.extend(
        [
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    if proc.stdin is None:
        raise RuntimeError("Không thể mở stdin của tiến trình FFmpeg.")

    total_scenes = len(timeline.scenes)
    try:
        with tqdm(total=total_frames, unit="frame", desc="Render") as pbar:
            for scene_idx, frame in frames:
                pbar.set_description(f"Cảnh {scene_idx + 1}/{total_scenes}")
                proc.stdin.write(frame.tobytes())
                pbar.update(1)
    except (BrokenPipeError, OSError) as exc:
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        raise RuntimeError(f"FFmpeg dừng đột ngột khi nhận frame:\n{stderr_out}") from exc
    finally:
        proc.stdin.close()

    stderr_data = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    return_code = proc.wait()
    if return_code != 0:
        raise RuntimeError(f"FFmpeg trả về lỗi (mã {return_code}):\n{stderr_data}")

    return output_path

