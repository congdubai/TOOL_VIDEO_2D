"""Emotion Adapter trung thực: phân biệt requested_emotion vs applied_emotion và speed thực tế."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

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

EMOTION_PROSODY_FALLBACK: Dict[str, Dict[str, float]] = {
    "neutral": {"speed": 1.0, "volume": 1.0},
    "curious": {"speed": 1.01, "volume": 1.03},
    "surprised": {"speed": 1.05, "volume": 1.06},
    "serious": {"speed": 0.96, "volume": 1.0},
    "dramatic": {"speed": 0.93, "volume": 1.06},
    "calm": {"speed": 0.95, "volume": 0.95},
    "excited": {"speed": 1.07, "volume": 1.06},
    "happy": {"speed": 1.04, "volume": 1.04},
    "sad": {"speed": 0.92, "volume": 0.92},
    "worried": {"speed": 0.97, "volume": 0.96},
    "confident": {"speed": 1.0, "volume": 1.05},
    "warm": {"speed": 0.97, "volume": 0.98},
    "whisper": {"speed": 0.93, "volume": 0.72},
    "soft": {"speed": 0.96, "volume": 0.85},
    "strong": {"speed": 1.0, "volume": 1.10},
    "emphasis": {"speed": 0.95, "volume": 1.08},
}


@dataclass
class AdaptedSynthesisPlan:
    """Kế hoạch tổng hợp minh bạch về cảm xúc và tốc độ thực sự áp dụng."""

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
    warnings: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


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
) -> AdaptedSynthesisPlan:
    """Ánh xạ thẻ cảm xúc/phong cách/tốc độ theo đúng năng lực thực tế của engine."""
    warnings: List[str] = []
    notes: List[str] = []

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
    norm_emo = (emotion or "neutral").strip().lower()
    norm_style = (style or "narrator").strip().lower()

    requested_emotion = norm_emo
    applied_emotion = "neutral"
    emotion_method = "none"

    # Ưu tiên 1: Emotion reference audio trong Voice Profile
    if emotion_references:
        if norm_emo != "neutral" and norm_emo in emotion_references:
            cand = Path(emotion_references[norm_emo])
            if cand.exists():
                selected_ref = cand
                applied_emotion = norm_emo
                emotion_method = "reference_audio"
                notes.append(f"Dùng audio tham chiếu cảm xúc '{norm_emo}': {cand.name}.")
        elif norm_style in emotion_references:
            cand = Path(emotion_references[norm_style])
            if cand.exists():
                selected_ref = cand
                applied_emotion = norm_style
                emotion_method = "reference_audio"
                notes.append(f"Dùng audio tham chiếu phong cách '{norm_style}': {cand.name}.")

    # Ưu tiên 2: Native nonverbal tag
    if emotion_method == "none" and native_injected:
        applied_emotion = nonverbal_tags[0]
        emotion_method = "native_tag"

    # Ưu tiên 3: Tốc độ & emphasis thực tế
    requested_speed = round(float(speed), 3)
    applied_speed = requested_speed
    eff_volume = float(volume)
    eff_pitch = float(pitch)

    if norm_style == "emphasis":
        if abs(applied_speed - 1.0) < 1e-3:
            applied_speed = EMOTION_PROSODY_FALLBACK["emphasis"]["speed"]
        if abs(eff_volume - 1.0) < 1e-3:
            eff_volume = EMOTION_PROSODY_FALLBACK["emphasis"]["volume"]
        notes.append("Áp dụng [emphasis] bằng tốc độ chậm nhẹ (0.95x) và tăng âm lượng (+8%).")

    if emotion_method == "none" and norm_emo != "neutral":
        if norm_emo in EMOTION_PROSODY_FALLBACK:
            preset = EMOTION_PROSODY_FALLBACK[norm_emo]
            if abs(applied_speed - 1.0) < 1e-3:
                applied_speed = preset["speed"]
            if abs(eff_volume - 1.0) < 1e-3:
                eff_volume = preset["volume"]
            applied_emotion = f"{norm_emo}_prosody_sim"
            emotion_method = "prosody_simulated"
            warnings.append(
                f"Model '{capabilities.engine_id}' không sinh trực tiếp cảm xúc [{norm_emo}]; "
                f"đã mô phỏng bằng speed={applied_speed}x, volume={eff_volume:.2f}."
            )
        else:
            applied_emotion = "neutral"
            emotion_method = "none"
            warnings.append(
                f"Cảm xúc [{norm_emo}] không được engine '{capabilities.engine_id}' hỗ trợ; giữ trung tính."
            )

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
        applied_speed=round(applied_speed, 3),
        speed_method=speed_method,
        effective_volume=round(eff_volume, 3),
        effective_pitch=round(eff_pitch, 3),
        warnings=warnings,
        notes=notes,
    )
