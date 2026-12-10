"""Xử lý audio chuyên dụng bằng SoundFile, SoXR, NumPy và FFmpeg."""
from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf

from voice_config import ALLOWED_AUDIO_EXTENSIONS, DEFAULT_SAMPLE_RATE

logger = logging.getLogger("TOOL_VOICE_2D.AudioProcessor")


def read_audio(path: Path, target_sr: Optional[int] = None, mono: bool = True) -> Tuple[np.ndarray, int]:
    """Đọc file âm thanh (WAV/FLAC/OGG trực tiếp, MP3/M4A qua FFmpeg nếu cần)."""
    src = Path(path)
    if not src.exists():
        raise FileNotFoundError(f"Không tìm thấy file âm thanh: {src}")

    ext = src.suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(f"Định dạng audio không được hỗ trợ: {ext}")

    try:
        data, sr = sf.read(str(src), dtype="float32", always_2d=False)
    except Exception:
        # Fallback FFmpeg sang WAV tạm cho M4A/MP3 nếu libsndfile không giải mã được
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-f", "wav", str(tmp_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            data, sr = sf.read(str(tmp_path), dtype="float32", always_2d=False)
        finally:
            tmp_path.unlink(missing_ok=True)

    arr = np.asarray(data, dtype=np.float32)
    if mono and arr.ndim > 1:
        arr = arr.mean(axis=1)

    if target_sr is not None and sr != target_sr and len(arr) > 0:
        import soxr

        arr = soxr.resample(arr, sr, target_sr).astype(np.float32)
        sr = target_sr

    return np.ascontiguousarray(arr, dtype=np.float32), int(sr)


def write_wav(path: Path, audio: np.ndarray, sample_rate: int = DEFAULT_SAMPLE_RATE) -> int:
    """Ghi WAV float32/PCM_16 an toàn và trả về số samples thực tế đã ghi."""
    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(audio, dtype=np.float32).reshape(-1)
    sf.write(str(dst), arr, int(sample_rate), subtype="PCM_16")
    return int(len(arr))


def inspect_audio_quality(path: Path) -> Dict[str, Any]:
    """Kiểm tra chất lượng audio tham chiếu: thời lượng, sample rate, clipping, khoảng lặng."""
    audio, sr = read_audio(path, target_sr=None, mono=True)
    num_samples = int(len(audio))
    duration = round(num_samples / sr, 3) if sr > 0 else 0.0
    if num_samples == 0:
        return {
            "valid": False,
            "duration": 0.0,
            "sample_rate": sr,
            "samples": 0,
            "peak": 0.0,
            "rms": 0.0,
            "is_empty": True,
            "has_clipping": False,
            "warnings": ["File audio rỗng (0 samples)."],
        }

    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio))))
    is_empty = rms < 1e-4
    has_clipping = peak >= 0.995

    active = np.abs(audio) > 0.005
    silence_ratio = float(1.0 - (np.sum(active) / num_samples))

    warnings: List[str] = []
    if duration < 2.0:
        warnings.append(f"Audio quá ngắn ({duration:.2f}s). Khuyến nghị 3–8 giây để clone giọng tốt nhất.")
    elif duration > 15.0:
        warnings.append(f"Audio khá dài ({duration:.2f}s). Khuyến nghị 3–10 giây sạch, rõ tiếng.")
    if is_empty:
        warnings.append("Audio quá nhỏ hoặc chỉ có khoảng lặng.")
    if has_clipping:
        warnings.append("Phát hiện clipping (biên độ chạm ngưỡng 1.0).")
    if silence_ratio > 0.55:
        warnings.append(f"Tỷ lệ khoảng lặng cao ({silence_ratio * 100:.0f}%).")

    return {
        "valid": not is_empty and duration >= 1.0,
        "duration": duration,
        "sample_rate": sr,
        "samples": num_samples,
        "peak": round(peak, 4),
        "rms": round(rms, 4),
        "silence_ratio": round(silence_ratio, 3),
        "is_empty": is_empty,
        "has_clipping": has_clipping,
        "warnings": warnings,
    }


def trim_edge_silence(
    audio: np.ndarray,
    sample_rate: int,
    threshold: float = 0.004,
    pad_ms: int = 30,
) -> np.ndarray:
    """Cắt nhẹ khoảng lặng đầu/cuối, giữ lại phần đệm nhỏ để không cụt chữ."""
    arr = np.asarray(audio, dtype=np.float32).reshape(-1)
    if len(arr) == 0:
        return arr
    active = np.flatnonzero(np.abs(arr) > threshold)
    if active.size == 0:
        return arr
    pad = int(sample_rate * pad_ms / 1000)
    start = max(0, int(active[0]) - pad)
    end = min(len(arr), int(active[-1]) + pad + 1)
    return arr[start:end]


def apply_fade(audio: np.ndarray, sample_rate: int, fade_ms: float = 5.0) -> np.ndarray:
    """Áp dụng fade-in/fade-out ngắn (mặc định 5ms) để tránh tiếng click khi ghép câu."""
    arr = np.asarray(audio, dtype=np.float32).reshape(-1).copy()
    n = len(arr)
    fade_samples = min(int(sample_rate * fade_ms / 1000.0), n // 4)
    if fade_samples > 1:
        ramp = np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
        arr[:fade_samples] *= ramp
        arr[-fade_samples:] *= ramp[::-1]
    return arr


def apply_peak_limit_and_gain(
    audio: np.ndarray,
    gain: float = 1.0,
    target_peak: float = 0.92,
) -> np.ndarray:
    """Điều chỉnh âm lượng nhẹ nhàng và giới hạn đỉnh để chống clipping."""
    arr = np.asarray(audio, dtype=np.float32).reshape(-1) * float(gain)
    if len(arr) == 0:
        return arr
    peak = float(np.max(np.abs(arr)))
    if peak > target_peak and peak > 0:
        arr = arr * (target_peak / peak)
    return np.clip(arr, -1.0, 1.0).astype(np.float32)


def change_speed_and_pitch_ffmpeg(
    audio: np.ndarray,
    sample_rate: int,
    speed: float = 1.0,
    pitch_semitones: float = 0.0,
    whisper_mode: bool = False,
) -> np.ndarray:
    """Thay đổi tốc độ, cao độ nhẹ (semitones) và lọc whisper bằng FFmpeg."""
    has_speed = abs(speed - 1.0) > 0.01
    has_pitch = abs(pitch_semitones) > 0.05
    if (not has_speed and not has_pitch and not whisper_mode) or len(audio) == 0:
        return audio

    clamped_spd = max(0.5, min(2.0, float(speed)))
    clamped_st = max(-3.0, min(3.0, float(pitch_semitones)))
    pitch_factor = 2.0 ** (clamped_st / 12.0)

    filters: List[str] = []
    if has_pitch:
        shifted_sr = max(8000, int(round(sample_rate * pitch_factor)))
        comp_tempo = clamped_spd / pitch_factor
        # FFmpeg atempo hỗ trợ [0.5..2.0] mỗi stage
        filters.append(f"asetrate={shifted_sr}")
        filters.append(f"aresample={sample_rate}")
        while comp_tempo < 0.5:
            filters.append("atempo=0.5")
            comp_tempo /= 0.5
        while comp_tempo > 2.0:
            filters.append("atempo=2.0")
            comp_tempo /= 2.0
        if abs(comp_tempo - 1.0) > 0.005:
            filters.append(f"atempo={comp_tempo:.4f}")
    elif has_speed:
        filters.append(f"atempo={clamped_spd:.4f}")

    if whisper_mode:
        filters.append("highpass=f=240")
        filters.append("lowpass=f=5400")

    filter_chain = ",".join(filters)
    with tempfile.TemporaryDirectory() as tmpdir:
        in_wav = Path(tmpdir) / "in.wav"
        out_wav = Path(tmpdir) / "out.wav"
        write_wav(in_wav, audio, sample_rate)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(in_wav),
                "-filter:a",
                filter_chain,
                "-ar",
                str(sample_rate),
                "-ac",
                "1",
                str(out_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        out_arr, _ = read_audio(out_wav, target_sr=sample_rate, mono=True)
        return out_arr


def change_speed_ffmpeg(audio: np.ndarray, sample_rate: int, speed: float) -> np.ndarray:
    """Thay đổi tốc độ bằng bộ lọc atempo của FFmpeg (giữ nguyên cao độ tự nhiên)."""
    return change_speed_and_pitch_ffmpeg(audio, sample_rate, speed=speed, pitch_semitones=0.0, whisper_mode=False)


def _apply_prosody_dynamics(
    audio: np.ndarray,
    *,
    energy: float = 1.0,
    dynamic_range: float = 1.0,
    emphasis_boost: float = 0.0,
) -> np.ndarray:
    """Điều chỉnh nhẹ năng lượng và độ tương phản động mà không làm méo tiếng."""
    arr = np.asarray(audio, dtype=np.float32).reshape(-1)
    if len(arr) == 0:
        return arr
    # Subtle soft-saturation / expansion around mid levels
    if abs(dynamic_range - 1.0) > 0.03:
        exp_pow = max(0.78, min(1.22, 1.0 / max(0.75, min(1.30, dynamic_range))))
        arr = np.sign(arr) * (np.abs(arr) ** exp_pow)
    e_gain = max(0.60, min(1.25, float(energy))) * (1.0 + 0.12 * max(0.0, min(0.5, float(emphasis_boost))))
    if abs(e_gain - 1.0) > 0.01:
        arr = arr * e_gain
    return arr.astype(np.float32)


def postprocess_segment_audio(
    audio: np.ndarray,
    src_sr: int,
    target_sr: int = DEFAULT_SAMPLE_RATE,
    speed: float = 1.0,
    volume: float = 1.0,
    trim_silence: bool = True,
    pitch_semitones: float = 0.0,
    energy: float = 1.0,
    dynamic_range: float = 1.0,
    emphasis_boost: float = 0.0,
    whisper_mode: bool = False,
) -> Tuple[np.ndarray, int]:
    """Chuẩn hóa audio của một câu (speed, pitch, prosody dynamics, whisper, gain) và trả về (samples, sample_rate)."""
    arr = np.asarray(audio, dtype=np.float32).reshape(-1)
    if src_sr != target_sr and len(arr) > 0:
        import soxr

        arr = soxr.resample(arr, src_sr, target_sr).astype(np.float32)
    sr = target_sr

    if trim_silence:
        arr = trim_edge_silence(arr, sr)
    if abs(speed - 1.0) > 0.01 or abs(pitch_semitones) > 0.05 or whisper_mode:
        try:
            arr = change_speed_and_pitch_ffmpeg(
                arr,
                sr,
                speed=speed,
                pitch_semitones=pitch_semitones,
                whisper_mode=whisper_mode,
            )
        except Exception as exc:
            logger.warning("FFmpeg speed/pitch/whisper thất bại (%s), giữ nguyên tín hiệu gốc.", exc)
    arr = _apply_prosody_dynamics(
        arr,
        energy=energy,
        dynamic_range=dynamic_range,
        emphasis_boost=emphasis_boost,
    )
    arr = apply_peak_limit_and_gain(arr, gain=volume, target_peak=0.92)
    arr = apply_fade(arr, sr, fade_ms=5.0)
    return arr, sr


def concat_segments_streaming(
    segment_items: List[Tuple[Path, float]],
    output_wav: Path,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> List[Dict[str, Any]]:
    """Ghép các file WAV theo cơ chế streaming (ít tốn RAM) và trả về thống kê sample chính xác.

    `segment_items`: danh sách `(wav_path, pause_after_sec)`.
    """
    output_wav = Path(output_wav)
    output_wav.parent.mkdir(parents=True, exist_ok=True)

    timeline_records: List[Dict[str, Any]] = []
    cursor_sample = 0

    with sf.SoundFile(
        str(output_wav),
        mode="w",
        samplerate=int(sample_rate),
        channels=1,
        subtype="PCM_16",
    ) as out_f:
        for wav_path, pause_after_sec in segment_items:
            arr, sr = read_audio(wav_path, target_sr=sample_rate, mono=True)
            n_samples = int(len(arr))
            if n_samples > 0:
                out_f.write(arr)
            start_sample = cursor_sample
            end_sample = cursor_sample + n_samples
            cursor_sample = end_sample

            pause_samples = max(0, int(round(float(pause_after_sec) * sample_rate)))
            if pause_samples > 0:
                # Ghi khoảng lặng theo block nhỏ để tiết kiệm RAM
                block = np.zeros(min(pause_samples, sample_rate), dtype=np.float32)
                rem = pause_samples
                while rem > 0:
                    take = min(rem, len(block))
                    out_f.write(block[:take])
                    rem -= take

            pause_start = cursor_sample
            pause_end = cursor_sample + pause_samples
            cursor_sample = pause_end

            timeline_records.append(
                {
                    "wav_path": str(wav_path),
                    "start_sample": start_sample,
                    "end_sample": end_sample,
                    "speech_samples": n_samples,
                    "pause_start_sample": pause_start,
                    "pause_end_sample": pause_end,
                    "pause_samples": pause_samples,
                }
            )

    return timeline_records


def export_mp3_from_wav(wav_path: Path, mp3_path: Path, bitrate: str = "192k") -> Path:
    """Chuyển đổi WAV sang MP3 bằng FFmpeg."""
    mp3_path = Path(mp3_path)
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(wav_path),
            "-codec:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            str(mp3_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    return mp3_path


def compute_waveform_peaks(wav_path: Path, num_bins: int = 240) -> List[float]:
    """Tính biên độ waveform thực tế từ file WAV để hiển thị trên Web UI."""
    if not Path(wav_path).exists():
        return []
    arr, _ = read_audio(wav_path, target_sr=None, mono=True)
    if len(arr) == 0:
        return []
    bins = max(16, min(int(num_bins), len(arr)))
    chunks = np.array_split(np.abs(arr), bins)
    return [round(float(np.max(c)), 4) if len(c) else 0.0 for c in chunks]

