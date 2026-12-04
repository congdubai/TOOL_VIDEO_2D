"""Module giữ chỗ cho nguồn âm thanh (voice), dễ dàng mở rộng sang TTS local sau này."""

from __future__ import annotations

import subprocess
from abc import ABC, abstractmethod
from pathlib import Path

import config
from timeline import TimelineConfig


class VoiceProvider(ABC):
    """Giao diện chuẩn cho mọi nguồn cung cấp audio."""

    @abstractmethod
    def get_audio(self, timeline: TimelineConfig) -> str | None:
        """Trả về đường dẫn file audio, hoặc None nếu không có."""


class FileVoiceProvider(VoiceProvider):
    """Dùng file audio có sẵn khai báo trong timeline['audio']."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or config.BASE_DIR

    def get_audio(self, timeline: TimelineConfig) -> str | None:
        if not timeline.audio:
            return None

        raw_path = Path(timeline.audio)
        if raw_path.is_absolute():
            resolved = raw_path
        else:
            candidate = self.base_dir / raw_path
            resolved = candidate if candidate.exists() else config.BASE_DIR / raw_path

        if not resolved.exists():
            raise FileNotFoundError(
                f"Không tìm thấy file audio '{timeline.audio}' (đã kiểm tra: {resolved})."
            )

        _check_audio_duration(resolved, timeline.total_duration)
        return str(resolved)


class SilentVoiceProvider(VoiceProvider):
    """Không có audio: video im lặng, thời lượng theo timeline."""

    def get_audio(self, timeline: TimelineConfig) -> str | None:
        return None


def _probe_audio_duration(audio_path: Path) -> float | None:
    """Đọc thời lượng file audio bằng ffprobe (giây)."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(result.stdout.strip())
    except (subprocess.SubprocessError, ValueError):
        return None


def _check_audio_duration(audio_path: Path, timeline_duration: float) -> None:
    """So sánh độ dài audio với cảnh cuối, cảnh báo nếu lệch quá 1 giây."""
    audio_dur = _probe_audio_duration(audio_path)
    if audio_dur is None:
        print(f"[CẢNH BÁO] Không thể đọc thời lượng audio bằng ffprobe: {audio_path}")
        return

    diff = abs(audio_dur - timeline_duration)
    if diff > 1.0:
        print(
            f"[CẢNH BÁO] Thời lượng audio ({audio_dur:.2f}s) lệch {diff:.2f}s "
            f"so với tổng thời lượng timeline ({timeline_duration:.2f}s)."
        )


def get_voice_provider(timeline: TimelineConfig, base_dir: Path | None = None) -> VoiceProvider:
    """Chọn VoiceProvider mặc định dựa trên trường audio trong timeline."""
    if timeline.audio:
        return FileVoiceProvider(base_dir=base_dir)
    return SilentVoiceProvider()

