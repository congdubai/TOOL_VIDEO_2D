"""Dialogue audio RMS lipsync (project-FPS exact), subtitle cues, and multi-track WAV mixer for style 'film'."""

from __future__ import annotations

import math
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

import config

_AUDIO_SAMPLES_CACHE: dict[str, tuple[np.ndarray, int]] = {}
_MOUTH_TRACK_CACHE: dict[tuple[str, int], tuple[np.ndarray, float]] = {}


def resolve_dialogue_audio_path(raw_path: str | None, base_dir: Path | None = None) -> Path | None:
    """Resolve a dialogue/SFX audio path relative to project JSON dir or workspace root."""
    if not raw_path:
        return None
    p = Path(str(raw_path))
    if p.is_absolute():
        return p if p.exists() else None
    if base_dir is not None:
        cand = (base_dir / p).resolve()
        if cand.exists():
            return cand
    cand2 = (config.BASE_DIR / p).resolve()
    if cand2.exists():
        return cand2
    return None


def _load_audio_mono_float(audio_path: Path) -> tuple[np.ndarray, int]:
    """Load WAV (or MP3/M4A/OGG via ffmpeg fallback) as mono float32 in [-1, 1] + sample_rate."""
    key = str(audio_path.resolve())
    cached = _AUDIO_SAMPLES_CACHE.get(key)
    if cached is not None:
        return cached

    samples: np.ndarray | None = None
    sr = 44100
    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                nch = wf.getnchannels()
                sw = wf.getsampwidth()
                sr = wf.getframerate()
                nframes = wf.getnframes()
                raw = wf.readframes(nframes)
            if sw == 2:
                arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            elif sw == 1:
                arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
            elif sw == 4:
                arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
            else:
                arr = None
            if arr is not None:
                if nch > 1:
                    arr = arr.reshape(-1, nch).mean(axis=1)
                samples = arr
        except Exception:
            samples = None

    if samples is None:
        # Fallback via ffmpeg to decode MP3/OGG/M4A/24-bit WAV into 16-bit mono PCM
        cmd = [
            "ffmpeg", "-v", "error", "-i", str(audio_path),
            "-ac", "1", "-ar", str(sr), "-f", "s16le", "pipe:1",
        ]
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            if proc.returncode == 0 and proc.stdout:
                samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            else:
                samples = np.zeros(0, dtype=np.float32)
        except Exception:
            samples = np.zeros(0, dtype=np.float32)

    if len(_AUDIO_SAMPLES_CACHE) > 256:
        _AUDIO_SAMPLES_CACHE.clear()
    _AUDIO_SAMPLES_CACHE[key] = (samples, sr)
    return samples, sr


def compute_mouth_track_from_audio(audio_path: Path, fps: int) -> tuple[np.ndarray, float]:
    """Compute per-frame mouth openness in [0.0, 1.0] at exact project FPS + audio duration (sec)."""
    eff_fps = max(1, int(fps))
    ckey = (str(audio_path.resolve()), eff_fps)
    cached = _MOUTH_TRACK_CACHE.get(ckey)
    if cached is not None:
        return cached

    samples, sr = _load_audio_mono_float(audio_path)
    if samples.size == 0 or sr <= 0:
        res = (np.zeros(0, dtype=np.float32), 0.0)
        _MOUTH_TRACK_CACHE[ckey] = res
        return res

    dur = float(samples.size) / float(sr)
    n_frames = max(1, int(math.ceil(dur * eff_fps)))
    spf = float(sr) / float(eff_fps)
    rms = np.zeros(n_frames, dtype=np.float32)
    for fi in range(n_frames):
        s0 = int(fi * spf)
        s1 = min(samples.size, max(s0 + 1, int((fi + 1) * spf)))
        seg = samples[s0:s1]
        if seg.size > 0:
            rms[fi] = float(np.sqrt(np.mean(seg * seg)))

    # Normalize against 92nd percentile speech energy (robust to single loud pop)
    nonzero = rms[rms > 1e-4]
    ref = float(np.percentile(nonzero, 92)) if nonzero.size > 0 else 0.1
    ref = max(ref, 0.02)
    norm = np.clip(rms / ref, 0.0, 1.0)

    # Light 3-tap temporal smoothing (preserves ±1 frame crispness without jitter)
    if norm.size >= 3:
        sm = norm.copy()
        sm[1:-1] = 0.20 * norm[:-2] + 0.60 * norm[1:-1] + 0.20 * norm[2:]
        norm = sm

    # Noise gate: silence -> 0.0; active speech -> 0.18..1.0
    out = np.where(norm < 0.11, 0.0, np.clip(0.16 + 0.84 * ((norm - 0.11) / 0.89), 0.0, 1.0)).astype(np.float32)

    if len(_MOUTH_TRACK_CACHE) > 256:
        _MOUTH_TRACK_CACHE.clear()
    _MOUTH_TRACK_CACHE[ckey] = (out, dur)
    return out, dur


@dataclass
class DialogueFrameState:
    """Resolved dialogue state for 1 frame in a scene."""

    active_speaker: str | None = None
    mouth_open_by_char: dict[str, float] = field(default_factory=dict)
    emotion_by_char: dict[str, str] = field(default_factory=dict)
    active_text: str | None = None


def _estimate_line_duration(item: dict[str, Any], audio_dur: float) -> float:
    if isinstance(item.get("duration"), (int, float)) and float(item["duration"]) > 0.05:
        return float(item["duration"])
    if audio_dur > 0.05:
        return audio_dur
    words = len(str(item.get("text", "")).split())
    return max(1.0, words * 0.36)


def resolve_scene_dialogue_state(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    local_t: float,
    fps: int | None = None,
    base_dir: Path | None = None,
) -> DialogueFrameState:
    """Evaluate active speaker, exact-FPS mouth_open_override, emotion, and subtitle text at local_t."""
    dialogue = scene.get("dialogue")
    if not isinstance(dialogue, list) or not dialogue:
        return DialogueFrameState()

    eff_fps = max(1, int(fps or v4_doc.get("fps", config.DEFAULT_FPS)))
    eff_base = Path(str(v4_doc["_base_dir"])) if v4_doc.get("_base_dir") else base_dir

    state = DialogueFrameState()
    # Initialize all characters in scene to 0.0 mouth_open so non-speakers stay strictly closed
    for ch in scene.get("characters", []) or []:
        if isinstance(ch, dict):
            cid = str(ch.get("instance_id") or ch.get("id") or "")
            if cid:
                state.mouth_open_by_char[cid] = 0.0

    for item in dialogue:
        if not isinstance(item, dict):
            continue
        speaker = str(item.get("speaker", "")).strip()
        t_start = float(item.get("t", item.get("start", 0.0)))
        if local_t < t_start:
            continue

        apath = resolve_dialogue_audio_path(item.get("audio"), base_dir=eff_base)
        track = np.zeros(0, dtype=np.float32)
        adur = 0.0
        if apath is not None:
            track, adur = compute_mouth_track_from_audio(apath, eff_fps)

        dur = _estimate_line_duration(item, adur)
        if local_t > t_start + dur:
            continue

        rel_t = local_t - t_start
        state.active_speaker = speaker or None
        txt = str(item.get("text", "")).strip()
        if txt:
            state.active_text = txt

        if speaker and speaker.lower() != "narrator":
            if track.size > 0:
                fi = min(track.size - 1, max(0, int(round(rel_t * eff_fps))))
                m_open = float(track[fi])
            else:
                # Fallback syllable cadence only when no audio file is attached
                m_open = float(0.20 + 0.65 * abs(math.sin(2.0 * math.pi * 4.2 * rel_t)))
            state.mouth_open_by_char[speaker] = m_open
            emo = item.get("emotion")
            if emo:
                state.emotion_by_char[speaker] = str(emo).strip().lower()
        break  # First active dialogue line at local_t

    return state


def extract_dialogue_subtitle_cues(
    v4_doc: dict[str, Any],
    base_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Build global timeline subtitle cues from all scenes' dialogue[] arrays."""
    cues: list[dict[str, Any]] = []
    eff_fps = max(1, int(v4_doc.get("fps", config.DEFAULT_FPS)))
    eff_base = Path(str(v4_doc["_base_dir"])) if v4_doc.get("_base_dir") else base_dir

    for sc in v4_doc.get("scenes", []) or []:
        if not isinstance(sc, dict):
            continue
        s0 = float(sc.get("start", 0.0))
        s1 = float(sc.get("end", s0 + 1.0))
        for item in sc.get("dialogue") or []:
            if not isinstance(item, dict):
                continue
            txt = str(item.get("text", "")).strip()
            if not txt:
                continue
            t_start = float(item.get("t", item.get("start", 0.0)))
            apath = resolve_dialogue_audio_path(item.get("audio"), base_dir=eff_base)
            adur = 0.0
            if apath is not None:
                _, adur = compute_mouth_track_from_audio(apath, eff_fps)
            dur = _estimate_line_duration(item, adur)
            g_start = s0 + t_start
            g_end = min(s1, g_start + dur)
            if g_end > g_start + 0.02:
                cues.append({"start": g_start, "end": g_end, "text": txt})
    cues.sort(key=lambda c: float(c["start"]))
    return cues


def _resample_linear(arr: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr or arr.size == 0:
        return arr
    new_len = max(1, int(round(arr.size * float(dst_sr) / float(src_sr))))
    x_old = np.linspace(0.0, 1.0, num=arr.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=new_len, endpoint=False)
    return np.interp(x_new, x_old, arr).astype(np.float32)


def mix_project_audio(
    v4_doc: dict[str, Any],
    *,
    base_audio_path: str | None = None,
    base_dir: Path | None = None,
    out_wav: Path | None = None,
) -> str | None:
    """Mix base audio + all dialogue[].audio + audio_effects/transition SFX into one 44.1kHz WAV.

    Returns the existing base_audio_path unchanged if there are no dialogue audio files and no SFX events.
    """
    eff_base = Path(str(v4_doc["_base_dir"])) if v4_doc.get("_base_dir") else base_dir

    dialogue_clips: list[tuple[float, Path, float]] = []
    ambience_clips: list[tuple[float, float, Path, float]] = []
    sfx_events: list[dict[str, Any]] = []
    scenes = v4_doc.get("scenes") or []
    tot_dur = max(0.5, float(scenes[-1].get("end", 1.0))) if scenes else 1.0

    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        s_start = float(sc.get("start", 0.0))
        s_end = float(sc.get("end", s_start + 1.0))
        amb = sc.get("ambience")
        if isinstance(amb, str) and amb.strip():
            ap_amb = resolve_dialogue_audio_path(amb, base_dir=eff_base)
            if ap_amb is not None:
                ambience_clips.append((s_start, s_end, ap_amb, 0.22))
        elif isinstance(amb, dict) and amb.get("audio"):
            ap_amb = resolve_dialogue_audio_path(amb.get("audio"), base_dir=eff_base)
            if ap_amb is not None:
                ambience_clips.append((s_start, s_end, ap_amb, float(amb.get("volume", 0.22))))
        for item in sc.get("dialogue") or []:
            if not isinstance(item, dict) or not item.get("audio"):
                continue
            ap = resolve_dialogue_audio_path(item.get("audio"), base_dir=eff_base)
            if ap is not None:
                t_abs = s_start + float(item.get("t", item.get("start", 0.0)))
                vol = float(item.get("volume", 1.0))
                dialogue_clips.append((t_abs, ap, vol))

        for ae in sc.get("audio_effects") or []:
            if isinstance(ae, dict):
                sfx_events.append({**ae, "start_t": s_start + float(ae.get("start_t", ae.get("t", 0.0)))})
        tr = sc.get("transition")
        if isinstance(tr, dict) and tr.get("sfx"):
            sfx_events.append({"sfx": tr["sfx"], "start_t": s_start, "volume": float(tr.get("sfx_volume", 0.5))})
        if sc.get("animation_cues"):
            from v8.cues import compile_scene_cues
            compiled_cues, _ = compile_scene_cues(sc, v4_doc.get("timeline_data") or v4_doc.get("_timeline_data"))
            for cc in compiled_cues:
                if cc.get("sfx"):
                    sfx_events.append({"sfx": cc["sfx"], "start_t": s_start + float(cc["start_t"]), "volume": float(cc.get("sfx_volume", 0.55))})

    if not dialogue_clips and not sfx_events and not ambience_clips:
        return base_audio_path

    sr = 44100
    total_samples = int(math.ceil(tot_dur * sr))
    mix = np.zeros(total_samples, dtype=np.float32)

    # Pre-load dialogue clips so we can build a smooth BGM auto-ducking envelope!
    loaded_dialogues: list[tuple[int, np.ndarray, float]] = []
    duck_mask = np.zeros(total_samples, dtype=np.float32)
    for t_abs, ap, vol in dialogue_clips:
        d_arr, d_sr = _load_audio_mono_float(ap)
        d_arr = _resample_linear(d_arr, d_sr, sr)
        i0 = max(0, int(round(t_abs * sr)))
        if i0 >= total_samples or d_arr.size == 0:
            continue
        n_copy = min(total_samples - i0, d_arr.size)
        loaded_dialogues.append((i0, d_arr[:n_copy], vol))
        duck_mask[i0:i0 + n_copy] = 1.0

    # Smooth attack/release ducking envelope (auto-reduces BGM to ~28% during speech)
    duck_level = float(v4_doc.get("bgm_duck_level", 0.28))
    if loaded_dialogues and bool(v4_doc.get("bgm_auto_duck", True)):
        win = max(1, int(round(0.22 * sr)))
        # Fast boxcar smoothing via cumulative sum (O(N), ~2ms for 90s!)
        padded = np.pad(duck_mask, (win // 2, win - 1 - win // 2), mode="edge")
        csum = np.cumsum(np.insert(padded, 0, 0.0))
        smooth_speech = (csum[win:] - csum[:-win]) / float(win)
        duck_gain = 1.0 - (1.0 - duck_level) * np.clip(smooth_speech, 0.0, 1.0)
    else:
        duck_gain = np.ones(total_samples, dtype=np.float32)

    # 1. Base narration / BGM track (with automatic ducking under dialogue)
    if base_audio_path:
        bp = Path(base_audio_path)
        if bp.exists():
            b_arr, b_sr = _load_audio_mono_float(bp)
            b_arr = _resample_linear(b_arr, b_sr, sr)
            n_copy = min(total_samples, b_arr.size)
            mix[:n_copy] += b_arr[:n_copy] * float(v4_doc.get("audio_volume", 0.85)) * duck_gain[:n_copy]

    # 1b. Per-scene location ambience (smooth 0.25s fade-in/out + gentle ducking)
    for s0, s1, ap_amb, avol in ambience_clips:
        a_arr, a_sr = _load_audio_mono_float(ap_amb)
        a_arr = _resample_linear(a_arr, a_sr, sr)
        i0 = max(0, int(round(s0 * sr)))
        i1 = min(total_samples, int(round(s1 * sr)))
        seg_n = i1 - i0
        if seg_n <= 0 or a_arr.size == 0:
            continue
        if a_arr.size < seg_n:
            reps = int(math.ceil(seg_n / float(a_arr.size)))
            a_seg = np.tile(a_arr, reps)[:seg_n]
        else:
            a_seg = a_arr[:seg_n]
        fade_n = min(seg_n // 3, int(round(0.25 * sr)))
        env = np.ones(seg_n, dtype=np.float32)
        if fade_n > 1:
            env[:fade_n] = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
            env[-fade_n:] = np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
        mix[i0:i1] += a_seg * avol * env * (0.65 + 0.35 * duck_gain[i0:i1])

    # 2. Dialogue clips placed at exact scene.start + item.t
    for i0, d_seg, vol in loaded_dialogues:
        mix[i0:i0 + d_seg.size] += d_seg * vol

    # 3. SFX track via existing v8.sfx_engine
    if sfx_events:
        from v8.sfx_engine import render_scene_sfx_track
        sfx_wav = config.OUTPUT_DIR / "_tmp_film_sfx.wav"
        render_scene_sfx_track(sfx_events, tot_dur, sfx_wav)
        if sfx_wav.exists():
            s_arr, s_sr = _load_audio_mono_float(sfx_wav)
            s_arr = _resample_linear(s_arr, s_sr, sr)
            n_copy = min(total_samples, s_arr.size)
            mix[:n_copy] += s_arr[:n_copy]

    # Soft limiter to prevent digital clipping
    peak = float(np.max(np.abs(mix))) if mix.size > 0 else 0.0
    if peak > 0.96:
        mix = mix * (0.96 / peak)

    target = out_wav or (config.OUTPUT_DIR / "mixed_film_audio.wav")
    target.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(mix * 32767.0, -32768.0, 32767.0).astype(np.int16)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(str(target), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return str(target)

