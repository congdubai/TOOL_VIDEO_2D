"""Emotion Adapter ánh xạ thẻ cảm xúc chung sang cơ chế thực tế của từng engine."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from engines.base_engine import EngineCapabilities

# Ánh xạ thẻ phi ngôn ngữ chuẩn -> thẻ native của VieNeu-TTS v3 Turbo
VIENEU_NATIVE_NONVERBAL_MAP = {
    "laugh": "[cười]",
    "chuckle": "[cười]",
    "cười": "[cười]",
    "sigh": "[thở dài]",
    "thở dài": "[thở dài]",
    "clear_throat": "[hắng giọng]",
    "hắng giọng": "[hắng giọng]",
}

# Ánh xạ tham số prosody nhẹ cho các cảm xúc/phong cách khi không có emotion reference riêng
EMOTION_PROSODY_FALLBACK: Dict[str, Dict[str, float]] = {
    "neutral": {"speed": 1.0, "volume": 1.0},
    "curious": {"speed": 1.0, "volume": 1.02},
    "surprised": {"speed": 1.04, "volume": 1.06},
    "serious": {"speed": 0.96, "volume": 1.0},
    "dramatic": {"speed": 0.94, "volume": 1.05},
    "calm": {"speed": 0.95, "volume": 0.95},
    "excited": {"speed": 1.06, "volume": 1.06},
    "happy": {"speed": 1.03, "volume": 1.04},
    "sad": {"speed": 0.92, "volume": 0.92},
    "worried": {"speed": 0.97, "volume": 0.96},
    "confident": {"speed": 1.0, "volume": 1.04},
    "warm": {"speed": 0.97, "volume": 0.98},
    "whisper": {"speed": 0.93, "volume": 0.72},
    "soft": {"speed": 0.96, "volume": 0.85},
    "strong": {"speed": 1.0, "volume": 1.1},
    "emphasis": {"speed": 0.95, "volume": 1.08},
}


@dataclass
class AdaptedSynthesisPlan:
    """Kế hoạch tổng hợp sau khi Emotion Adapter xử lý."""

    text_for_engine: str
    selected_ref_audio: Optional[Path] = None
    emotion_mode: str = "neutral"  # native | reference | simulated | neutral | unsupported
    effective_speed: float = 1.0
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
    """Chuyển đổi thẻ cảm xúc/phong cách/phi ngôn ngữ theo năng lực thực tế của engine."""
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
                    f"Thẻ phi ngôn ngữ [{nv}] chưa được engine '{capabilities.engine_id}' hỗ trợ trực tiếp; đã bỏ qua để tránh đọc thành tiếng."
                )

    selected_ref = default_ref_audio
    emotion_mode = "neutral"

    norm_emo = (emotion or "neutral").strip().lower()
    norm_style = (style or "narrator").strip().lower()

    # Ưu tiên 1: Emotion reference audio trong Voice Profile
    if emotion_references:
        if norm_emo != "neutral" and norm_emo in emotion_references:
            cand = Path(emotion_references[norm_emo])
            if cand.exists():
                selected_ref = cand
                emotion_mode = "reference"
                notes.append(f"Sử dụng giọng tham chiếu cảm xúc '{norm_emo}': {cand.name}.")
        elif norm_style in emotion_references:
            cand = Path(emotion_references[norm_style])
            if cand.exists():
                selected_ref = cand
                emotion_mode = "reference"
                notes.append(f"Sử dụng giọng tham chiếu phong cách '{norm_style}': {cand.name}.")

    # Ưu tiên 2: Nếu chỉ có native nonverbal tag
    if emotion_mode == "neutral" and native_injected:
        emotion_mode = "native"

    # Ưu tiên 3: Mô phỏng nhẹ prosody khi không có reference audio cảm xúc
    eff_speed = speed
    eff_volume = volume
    eff_pitch = pitch

    if emotion_mode == "neutral" and norm_emo != "neutral":
        if norm_emo in EMOTION_PROSODY_FALLBACK:
            preset = EMOTION_PROSODY_FALLBACK[norm_emo]
            if abs(eff_speed - 1.0) < 1e-3:
                eff_speed = preset["speed"]
            if abs(eff_volume - 1.0) < 1e-3:
                eff_volume = preset["volume"]
            emotion_mode = "simulated"
            warnings.append(
                f"Cảm xúc [{norm_emo}] chưa có audio tham chiếu riêng và không được model sinh trực tiếp; "
                f"đang dùng giọng trung tính + điều chỉnh nhẹ tốc độ/âm lượng (mô phỏng)."
            )
        else:
            emotion_mode = "unsupported"
            warnings.append(
                f"Cảm xúc [{norm_emo}] không được engine '{capabilities.engine_id}' hỗ trợ và chưa có file tham chiếu; giữ giọng trung tính."
            )

    return AdaptedSynthesisPlan(
        text_for_engine=text_out,
        selected_ref_audio=selected_ref,
        emotion_mode=emotion_mode,
        effective_speed=round(eff_speed, 3),
        effective_volume=round(eff_volume, 3),
        effective_pitch=round(eff_pitch, 3),
        warnings=warnings,
        notes=notes,
    )

