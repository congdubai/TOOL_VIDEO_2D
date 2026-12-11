"""V8 Audio SFX Engine: 26 procedural sound effects + sfx.wav export + auto narration ducking."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

SFX_TYPES: tuple[str, ...] = (
    "whoosh", "swoosh", "pop", "click", "tick", "tap", "ding", "thud",
    "impact", "boom", "riser", "sparkle", "notification", "keyboard",
    "footsteps", "door_open", "door_close", "paper", "scribble",
    "shutter", "heartbeat", "wind", "rain", "thunder", "water", "transition",
)

_DEFAULT_DUR: dict[str, float] = {
    "pop": 0.14, "click": 0.06, "tick": 0.05, "tap": 0.08, "ding": 0.55,
    "thud": 0.22, "impact": 0.30, "boom": 0.85, "whoosh": 0.45, "swoosh": 0.35,
    "riser": 1.20, "sparkle": 0.65, "notification": 0.45, "keyboard": 0.25,
    "footsteps": 0.60, "door_open": 0.50, "door_close": 0.35, "paper": 0.40,
    "scribble": 0.50, "shutter": 0.12, "heartbeat": 0.70, "wind": 1.80,
    "rain": 2.00, "thunder": 1.60, "water": 1.20, "transition": 0.40,
}


def synthesize_sfx_mono(
    sfx_type: str,
    *,
    sample_rate: int = 48000,
    duration: float | None = None,
    pitch: float = 1.0,
    speed: float = 1.0,
    volume: float = 0.7,
    fade_in: float = 0.01,
    fade_out: float = 0.03,
    seed: int = 101,
) -> np.ndarray:
    """Tổng hợp 1 hiệu ứng âm thanh bằng NumPy (100% local, không file bản quyền)."""
    st = str(sfx_type or "pop").strip().lower()
    if st not in SFX_TYPES:
        st = "pop"
    dur = float(duration if duration is not None else _DEFAULT_DUR.get(st, 0.35)) / max(0.3, float(speed))
    dur = max(0.03, min(15.0, dur))
    n = max(64, int(round(dur * sample_rate)))
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(seed)
    p = max(0.4, min(2.5, float(pitch)))

    if st in ("pop", "tap"):
        f = np.linspace(540 * p, 140 * p, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sample_rate) * np.exp(-t * 28.0)
    elif st in ("click", "tick", "shutter"):
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        sig = (noise * 0.6 + np.sin(2 * np.pi * 2400 * p * t) * 0.4) * np.exp(-t * 65.0)
    elif st == "ding":
        sig = (np.sin(2 * np.pi * 1046.5 * p * t) * 0.7 + np.sin(2 * np.pi * 2093.0 * p * t) * 0.3) * np.exp(-t * 5.5)
    elif st == "notification":
        half = n // 2
        f_arr = np.empty(n, dtype=np.float32)
        f_arr[:half] = 880.0 * p
        f_arr[half:] = 1318.5 * p
        sig = np.sin(2 * np.pi * np.cumsum(f_arr) / sample_rate) * np.exp(-t * 5.0)
    elif st in ("sparkle",):
        sig = np.zeros(n, dtype=np.float32)
        for k, freq in enumerate((1320, 1760, 2093, 2637)):
            t_off = np.maximum(0.0, t - k * 0.08)
            mask = (t >= k * 0.08).astype(np.float32)
            sig += mask * np.sin(2 * np.pi * freq * p * t_off) * np.exp(-t_off * 8.0) * 0.35
    elif st in ("thud", "impact", "boom"):
        f0 = 130.0 if st == "thud" else (160.0 if st == "impact" else 95.0)
        f = np.linspace(f0 * p, 34.0 * p, n)
        decay = 14.0 if st == "thud" else (10.0 if st == "impact" else 3.8)
        sig = (np.sin(2 * np.pi * np.cumsum(f) / sample_rate) * 0.8 + rng.normal(0, 0.25, n) * np.exp(-t * 18.0)) * np.exp(-t * decay)
    elif st in ("whoosh", "swoosh", "transition", "wind"):
        noise = rng.normal(0.0, 1.0, n).astype(np.float32)
        # Moving simple moving-average filter feel via cosine envelope
        env = np.sin(np.pi * t / dur) ** 1.4 if st != "wind" else np.sin(np.pi * t / dur)
        tone = np.sin(2 * np.pi * np.linspace(180 * p, 520 * p, n) * t / 4.0) * 0.2
        sig = (np.convolve(noise, np.ones(12) / 12.0, mode="same") + tone) * env * 0.65
    elif st == "riser":
        f = np.linspace(110.0 * p, 880.0 * p, n)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sample_rate) * (t / dur) ** 1.3 * 0.75
    elif st in ("rain", "water", "paper", "scribble"):
        noise = rng.normal(0.0, 0.35, n).astype(np.float32)
        sig = np.diff(noise, prepend=0.0) * (1.2 if st in ("paper", "scribble") else 0.7)
    elif st == "thunder":
        noise = rng.normal(0.0, 0.7, n).astype(np.float32)
        low = np.convolve(noise, np.ones(80) / 80.0, mode="same")
        sig = low * np.exp(-t * 1.8) * 1.4
    elif st in ("keyboard", "footsteps", "heartbeat", "door_open", "door_close"):
        sig = np.zeros(n, dtype=np.float32)
        pulses = 4 if st in ("keyboard", "footsteps") else (2 if st == "heartbeat" else 1)
        for i in range(pulses):
            idx0 = int((i / max(1, pulses)) * n * 0.8)
            m = min(n - idx0, int(0.06 * sample_rate))
            if m > 0:
                lt = np.linspace(0, m / sample_rate, m, dtype=np.float32)
                freq = 70.0 if st in ("heartbeat", "door_close", "footsteps") else 1400.0
                sig[idx0:idx0 + m] += (np.sin(2 * np.pi * freq * p * lt) * 0.6 + rng.normal(0, 0.2, m)) * np.exp(-lt * 45.0)
    else:
        sig = np.sin(2 * np.pi * 440.0 * p * t) * np.exp(-t * 10.0)

    # Fade in/out
    fi = min(n // 3, int(round(fade_in * sample_rate)))
    fo = min(n // 3, int(round(fade_out * sample_rate)))
    if fi > 1:
        sig[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        sig[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    return np.clip(sig * float(volume), -0.95, 0.95).astype(np.float32)


def render_scene_sfx_track(
    audio_events: list[dict[str, Any]],
    total_duration: float,
    out_wav: Path,
    *,
    sample_rate: int = 48000,
    narration_wav: Path | None = None,
    mixed_out_wav: Path | None = None,
) -> Path:
    """Tạo sfx.wav từ danh sách audio_effects/cues, và trộn ducking với narration.wav nếu có."""
    n_total = max(1, int(round(total_duration * sample_rate)))
    stereo = np.zeros((n_total, 2), dtype=np.float32)

    for idx, ev in enumerate(audio_events or []):
        if not isinstance(ev, dict):
            continue
        stype = str(ev.get("sfx", ev.get("type", "pop"))).strip().lower()
        if stype not in SFX_TYPES:
            continue
        t0 = float(ev.get("start_t", ev.get("t", 0.0)))
        s0 = max(0, min(n_total - 1, int(round(t0 * sample_rate))))
        mono = synthesize_sfx_mono(
            stype,
            sample_rate=sample_rate,
            duration=ev.get("duration"),
            pitch=float(ev.get("pitch", 1.0)),
            speed=float(ev.get("speed", 1.0)),
            volume=float(ev.get("volume", 0.55)),
            fade_in=float(ev.get("fade_in", 0.01)),
            fade_out=float(ev.get("fade_out", 0.04)),
            seed=101 + idx,
        )
        pan = max(-1.0, min(1.0, float(ev.get("pan", 0.0))))
        lg = math.sqrt(0.5 * (1.0 - pan))
        rg = math.sqrt(0.5 * (1.0 + pan))
        take = min(len(mono), n_total - s0)
        if take > 0:
            stereo[s0:s0 + take, 0] += mono[:take] * lg
            stereo[s0:s0 + take, 1] += mono[:take] * rg

    stereo = np.tanh(stereo)  # soft limiter
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), stereo, sample_rate, subtype="PCM_16")

    if narration_wav and Path(narration_wav).exists() and mixed_out_wav is not None:
        narr, nsr = sf.read(str(narration_wav), dtype="float32", always_2d=False)
        narr_arr = np.asarray(narr, dtype=np.float32)
        if narr_arr.ndim == 1:
            narr_st = np.stack([narr_arr, narr_arr], axis=1)
        else:
            narr_st = narr_arr[:, :2]
        m_len = max(len(narr_st), len(stereo))
        mix_n = np.zeros((m_len, 2), dtype=np.float32)
        mix_s = np.zeros((m_len, 2), dtype=np.float32)
        mix_n[:len(narr_st)] = narr_st
        mix_s[:len(stereo)] = stereo
        # Automatic ducking: lower SFX when narration energy is active
        speech_env = np.clip(np.abs(mix_n).mean(axis=1) * 8.0, 0.0, 1.0)
        duck_gain = (1.0 - 0.55 * speech_env)[:, None]
        mixed = np.tanh(mix_n + mix_s * duck_gain)
        Path(mixed_out_wav).parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(mixed_out_wav), mixed, nsr, subtype="PCM_16")

    return out_wav

