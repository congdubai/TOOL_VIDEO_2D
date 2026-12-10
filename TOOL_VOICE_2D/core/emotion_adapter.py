"""Emotion Adapter trung thực: ánh xạ 25 cảm xúc, prosody & chuyển tiếp mượt theo năng lực thực tế của model."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.emotion_profiles import EMOTION_ALIASES, resolve_emotion_profile
from core.narration_settings import effective_speed, is_emotion_engine_enabled
from engines.base_engine import EngineCapabilities

VIENEU_NATIVE_NONVERBAL_MAP = {
    "laugh": "[cười]",
    "chuckle": "[cười]",
    "cười": "[cười]",
    "sigh": "[thở dài]",
    "thở dài": "[thở dài]",
    "clear_throat": "[hắng giọng]",
    "hắng giọng": "[hắng giọng]",
}


@dataclass
class AdaptedSynthesisPlan:
    """Kế hoạch tổng hợp minh bạch về cảm xúc, prosody và tốc độ thực sự áp dụng."""

    text_for_engine: str
    selected_ref_audio: Optional[Path] = None
    requested_emotion: str = "neutral"
    applied_emotion: str = "neutral"
    emotion_method: str = "none"  # native_tag | reference_audio | prosody_simulated | none
    requested_speed: float = 1.0
    applied_speed: float = 1.0
    speed_method: str = "none"  # native_model | ffmpeg_atempo | none
    effective_volume: float = 1.0
    effective_pitch: float = 1.0
    effective_pitch_semitones: float = 0.0
    effective_energy: float = 1.0
    dynamic_range: float = 1.0
    emphasis_boost: float = 0.0
    whisper_mode: bool = False
    intonation: str = "balanced"
    warnings: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


def _smooth_step_value(prev: float, target: float, max_delta: float) -> float:
    diff = target - prev
    if abs(diff) <= max_delta:
        return target
    return prev + math.copysign(max_delta, diff)


def adapt_emotion_for_engine(
    *,
    spoken_text: str,
    emotion: str,
    style: str,
    nonverbal_tags: List[str],
    speed: float,
    volume: float,
    pitch: float,
    capabilities: EngineCapabilities,
    default_ref_audio: Optional[Path] = None,
    emotion_references: Optional[Dict[str, str]] = None,
    pitch_semitones: Optional[float] = None,
    emphasis_active: bool = False,
    prev_plan: Optional[AdaptedSynthesisPlan] = None,
    profiles_override: Optional[Dict[str, Dict[str, Any]]] = None,
    emotion_engine: Optional[bool] = None,
) -> AdaptedSynthesisPlan:
    """Ánh xạ thẻ cảm xúc/phong cách/tốc độ/pitch theo đúng năng lực thực tế của engine.

    Khi Emotion Engine tắt (mặc định): giữ giọng gốc của model, chỉ áp dụng tốc độ narration
    (default_speed x hệ số tương đối của câu); bỏ qua pitch/volume/emotion profile/whisper/nonverbal.
    """
    warnings: List[str] = []
    notes: List[str] = []

    if emotion_engine is None:
        emotion_engine = is_emotion_engine_enabled()
    if not emotion_engine:
        final_speed = effective_speed(speed)
        if abs(final_speed - 1.0) > 0.01:
            spd_method = "native_model" if capabilities.supports_speed_control else "ffmpeg_atempo"
        else:
            spd_method = "none"
        return AdaptedSynthesisPlan(
            text_for_engine=spoken_text.strip(),
            selected_ref_audio=default_ref_audio,
            requested_emotion="neutral",
            applied_emotion="neutral",
            emotion_method="none",
            requested_speed=round(float(speed), 3),
            applied_speed=final_speed,
            speed_method=spd_method,
            effective_volume=1.0,
            effective_pitch=1.0,
            effective_pitch_semitones=0.0,
            effective_energy=1.0,
            dynamic_range=1.0,
            emphasis_boost=0.0,
            whisper_mode=False,
            intonation="model_native",
            warnings=[],
            notes=["Emotion Engine đang tắt: dùng giọng tự nhiên gốc của model, chỉ áp dụng tốc độ narration."],
        )

    text_out = spoken_text.strip()
    native_injected = False
    if nonverbal_tags:
        for nv in nonverbal_tags:
            if capabilities.supports_native_emotion_tags and nv in VIENEU_NATIVE_NONVERBAL_MAP:
                native_tag = VIENEU_NATIVE_NONVERBAL_MAP[nv]
                text_out = f"{native_tag} {text_out}".strip()
                native_injected = True
                notes.append(f"Ánh xạ thẻ [{nv}] -> thẻ native {native_tag}.")
            else:
                warnings.append(
                    f"Thẻ phi ngôn ngữ [{nv}] chưa được engine '{capabilities.engine_id}' hỗ trợ trực tiếp; đã bỏ qua."
                )

    selected_ref = default_ref_audio
    raw_emo = (emotion or "neutral").strip().lower()
    norm_emo = EMOTION_ALIASES.get(raw_emo, raw_emo)
    norm_style = EMOTION_ALIASES.get((style or "narrator").strip().lower(), (style or "narrator").strip().lower())

    requested_emotion = norm_emo
    applied_emotion = "neutral"
    emotion_method = "none"

    # Ưu tiên 1: Emotion reference audio trong Voice Profile
    if emotion_references:
        for cand_key in (norm_emo, raw_emo, norm_style):
            if cand_key and cand_key != "neutral" and cand_key in emotion_references:
                cand = Path(emotion_references[cand_key])
                if cand.exists():
                    selected_ref = cand
                    applied_emotion = cand_key
                    emotion_method = "reference_audio"
                    notes.append(f"Dùng audio tham chiếu cảm xúc '{cand_key}': {cand.name}.")
                    break

    # Ưu tiên 2: Native nonverbal tag
    if emotion_method == "none" and native_injected:
        applied_emotion = nonverbal_tags[0]
        emotion_method = "native_tag"

    # Lấy cấu hình Emotion Profile chuẩn
    profile = resolve_emotion_profile(norm_emo, profiles=profiles_override)

    requested_speed = round(float(speed), 3)
    applied_speed = requested_speed
    eff_volume = float(volume)

    if pitch_semitones is not None:
        eff_pitch_st = float(pitch_semitones)
    elif abs(float(pitch) - 1.0) > 1e-3:
        eff_pitch_st = 12.0 * math.log2(max(0.5, min(2.0, float(pitch))))
    else:
        eff_pitch_st = 0.0

    eff_energy = float(profile.get("energy", 1.0))
    dyn_range = float(profile.get("dynamic_range", 1.0))
    whisper_mode = bool(profile.get("whisper_mode", False) or norm_style in ("whisper", "whispering"))
    emphasis_boost = float(profile.get("emphasis", 0.0))
    intonation = str(profile.get("intonation", "balanced"))

    # Áp dụng style tức thời (soft, strong, emphasis)
    if norm_style == "soft":
        if abs(eff_volume - 1.0) < 1e-3:
            eff_volume = 0.85
        eff_energy *= 0.85
    elif norm_style == "strong":
        if abs(eff_volume - 1.0) < 1e-3:
            eff_volume = 1.09
        eff_energy *= 1.12
        emphasis_boost = max(emphasis_boost, 0.22)

    if emphasis_active or norm_style == "emphasis":
        if abs(applied_speed - 1.0) < 1e-3:
            applied_speed = 0.94
        if abs(eff_volume - 1.0) < 1e-3:
            eff_volume = 1.07
        emphasis_boost = max(emphasis_boost, 0.24)
        notes.append("Áp dụng [emphasis] cho câu hiện tại (chậm nhẹ 0.94x + tăng nhấn giọng).")

    # Áp dụng Emotion Profile (prosody simulation khi model không hỗ trợ native emotion)
    if emotion_method == "none" and norm_emo != "neutral":
        if abs(applied_speed - 1.0) < 1e-3:
            applied_speed = float(profile.get("speed", 1.0))
        if abs(eff_volume - 1.0) < 1e-3:
            eff_volume = float(profile.get("volume", 1.0))
        if abs(eff_pitch_st) < 1e-3:
            eff_pitch_st = float(profile.get("pitch_semitones", 0.0))

        applied_emotion = f"{norm_emo}_prosody_sim"
        emotion_method = "prosody_simulated"
        extra = " + whisper_filter" if whisper_mode and not capabilities.supports_whispering else ""
        warnings.append(
            f"Model '{capabilities.engine_id}' không hỗ trợ native [{norm_emo}]; "
            f"đang mô phỏng bằng prosody (speed={applied_speed:.2f}x, pitch={eff_pitch_st:+.2f}st, vol={eff_volume:.2f}{extra})."
        )

    # Smooth Emotion Transition giữa 2 câu liên tiếp để giữ nhận diện giọng & tránh nhảy gắt
    if prev_plan is not None and not whisper_mode and not prev_plan.whisper_mode:
        if abs(float(volume) - 1.0) < 1e-3:
            eff_volume = _smooth_step_value(prev_plan.effective_volume, eff_volume, 0.16)
        if abs(float(pitch_semitones or 0.0)) < 1e-3 and abs(float(pitch) - 1.0) < 1e-3:
            eff_pitch_st = _smooth_step_value(prev_plan.effective_pitch_semitones, eff_pitch_st, 1.4)

    eff_pitch_st = round(max(-3.0, min(3.0, eff_pitch_st)), 3)
    eff_pitch = round(2.0 ** (eff_pitch_st / 12.0), 4)
    applied_speed = round(max(0.65, min(1.50, applied_speed)), 3)
    eff_volume = round(max(0.25, min(1.50, eff_volume)), 3)

    if abs(applied_speed - 1.0) > 0.01:
        speed_method = "native_model" if capabilities.supports_speed_control else "ffmpeg_atempo"
    else:
        speed_method = "none"

    return AdaptedSynthesisPlan(
        text_for_engine=text_out,
        selected_ref_audio=selected_ref,
        requested_emotion=requested_emotion,
        applied_emotion=applied_emotion,
        emotion_method=emotion_method,
        requested_speed=requested_speed,
        applied_speed=applied_speed,
        speed_method=speed_method,
        effective_volume=eff_volume,
        effective_pitch=eff_pitch,
        effective_pitch_semitones=eff_pitch_st,
        effective_energy=round(eff_energy, 3),
        dynamic_range=round(dyn_range, 3),
        emphasis_boost=round(emphasis_boost, 3),
        whisper_mode=whisper_mode,
        intonation=intonation,
        warnings=warnings,
        notes=notes,
    )
