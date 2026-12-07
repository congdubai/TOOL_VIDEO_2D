"""Gọi FFmpeg nhận frame qua pipe (stdin), ghép audio và xuất file MP4."""

from __future__ import annotations

import json
import queue
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from tqdm import tqdm

import config
from timeline import TimelineConfig
from v5.perf_dashboard import RenderDashboard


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


def inspect_audio_file(audio_path: str | Path) -> dict[str, Any]:
    """Kiểm tra file âm thanh bằng ffprobe trước khi render hoặc ghép."""
    p = Path(audio_path)
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy file âm thanh: {p}")
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_name,sample_rate,channels:format=duration",
                "-of",
                "json",
                str(p),
            ],
            stderr=subprocess.PIPE,
            text=True,
        )
        info = json.loads(out)
    except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise ValueError(f"File âm thanh không hợp lệ hoặc không đọc được ({p}): {exc}") from exc

    streams = info.get("streams", [])
    if not streams:
        raise ValueError(f"File '{p}' không chứa audio stream hợp lệ.")
    st0 = streams[0]
    dur = float(info.get("format", {}).get("duration", 0.0) or 0.0)
    return {
        "file_name": p.name,
        "path": str(p),
        "codec": st0.get("codec_name", "unknown"),
        "sample_rate": int(st0.get("sample_rate", 0) or 0),
        "channels": int(st0.get("channels", 0) or 0),
        "duration": round(dur, 4),
    }


def merge_audio_into_video(
    silent_video_path: Path,
    audio_path: str | Path,
    output_path: Path,
) -> Path:
    """Ghép audio vào video đã render bằng stream copy (-c:v copy -c:a aac)."""
    inspect_audio_file(audio_path)
    if not Path(silent_video_path).exists():
        raise FileNotFoundError(f"Không tìm thấy video hình ảnh để ghép audio: {silent_video_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(silent_video_path),
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"Ghép audio thất bại (video hình ảnh vẫn được giữ tại {silent_video_path}):\n{res.stderr}"
        )
    return output_path


def verify_output_mp4(mp4_path: Path, expect_audio: bool = False) -> dict[str, Any]:
    """Kiểm tra video/audio stream đầu ra bằng ffprobe (chống xuất video mất tiếng ngầm)."""
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size,nb_streams:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels,start_time",
            "-of",
            "json",
            str(mp4_path),
        ],
        stderr=subprocess.PIPE,
        text=True,
    )
    info = json.loads(out)
    streams = info.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    if not v_streams:
        raise RuntimeError(f"File MP4 đầu ra thiếu video stream: {mp4_path}")
    if expect_audio and not a_streams:
        raise RuntimeError(f"Đã yêu cầu ghép audio nhưng file MP4 thiếu audio stream: {mp4_path}")
    return {
        "duration": float(info.get("format", {}).get("duration", 0.0) or 0.0),
        "size": int(info.get("format", {}).get("size", 0) or 0),
        "nb_streams": int(info.get("format", {}).get("nb_streams", 0) or 0),
        "video": v_streams[0],
        "audio": a_streams[0] if a_streams else None,
    }


def render_video(
    timeline: TimelineConfig,
    frames: Iterable[tuple[int, np.ndarray]],
    total_frames: int,
    audio_path: str | None = None,
    output_path: Path | None = None,
    quality: str = "standard",
    bitrate: str | None = None,
) -> Path:
    """Stream raw RGB24 frames vào FFmpeg để xuất MP4 chuẩn H.264 +faststart, rồi ghép & kiểm chứng audio."""
    if audio_path:
        inspect_audio_file(audio_path)

    if output_path is None:
        safe_title = _sanitize_filename(timeline.title)
        output_path = config.OUTPUT_DIR / f"{safe_title}.mp4"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    video_target = (
        output_path.with_name(f"{output_path.stem}_silent.mp4") if audio_path else output_path
    )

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
            str(video_target),
        ]
    )

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=16 * 1024 * 1024,
    )

    if proc.stdin is None:
        raise RuntimeError("Không thể mở stdin của tiến trình FFmpeg.")

    total_scenes = len(timeline.scenes)
    dashboard = RenderDashboard(total_frames=total_frames, encoder_status=encoder, perf_mode=quality)
    frame_queue: queue.Queue[np.ndarray | None] = queue.Queue(maxsize=16)
    writer_error: list[BaseException] = []

    def _ffmpeg_writer() -> None:
        try:
            while True:
                item = frame_queue.get()
                if item is None:
                    break
                t_enc0 = time.perf_counter()
                buf = memoryview(np.ascontiguousarray(item))
                proc.stdin.write(buf)
                dashboard.add_stage_time("ffmpeg_write", (time.perf_counter() - t_enc0) * 1000.0)
        except BaseException as exc:
            writer_error.append(exc)
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass

    writer_thread = threading.Thread(target=_ffmpeg_writer, daemon=True)
    writer_thread.start()

    try:
        with tqdm(total=total_frames, unit="frame", desc="Render") as pbar:
            for scene_idx, frame in frames:
                if writer_error:
                    raise writer_error[0]
                pbar.set_description(f"Cảnh {scene_idx + 1}/{total_scenes}")
                frame_queue.put(frame)
                dashboard.step(1)
                pbar.update(1)
        frame_queue.put(None)
        writer_thread.join()
        if writer_error:
            raise writer_error[0]
    except (BrokenPipeError, OSError) as exc:
        frame_queue.put(None)
        writer_thread.join(timeout=2.0)
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        raise RuntimeError(f"FFmpeg dừng đột ngột khi nhận frame:\n{stderr_out}") from exc
    finally:
        if proc.stdin and not proc.stdin.closed:
            try:
                proc.stdin.close()
            except Exception:
                pass

    print(dashboard.format_line())

    stderr_data = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    return_code = proc.wait()
    if return_code != 0:
        raise RuntimeError(f"FFmpeg trả về lỗi (mã {return_code}):\n{stderr_data}")

    if audio_path:
        merge_audio_into_video(video_target, audio_path, output_path)
        verify_output_mp4(output_path, expect_audio=True)
        video_target.unlink(missing_ok=True)
    else:
        verify_output_mp4(output_path, expect_audio=False)

    return output_path

