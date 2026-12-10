"""Smart Pause System: tính khoảng nghỉ tự nhiên theo dấu câu, ngữ cảnh và thẻ điều khiển."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class SmartPauseConfig:
    """Cấu hình dải khoảng nghỉ thử nghiệm (giây)."""

    clause_pause_sec: float = 0.16
    normal_sentence_min_sec: float = 0.18
    normal_sentence_max_sec: float = 0.28
    question_pause_sec: float = 0.30
    dramatic_pause_sec: float = 0.36
    topic_transition_sec: float = 0.50


def compute_smart_pause(
    *,
    text: str,
    emotion: str = "neutral",
    style: str = "narrator",
    is_topic_transition: bool = False,
    is_last_sentence: bool = False,
    explicit_pause: Optional[float] = None,
    config: Optional[SmartPauseConfig] = None,
) -> float:
    """Tính khoảng nghỉ sau câu (giây), bỏ cơ chế cố định 0.6s sau mọi câu."""
    if explicit_pause is not None:
        return round(max(0.0, min(10.0, float(explicit_pause))), 3)

    if is_last_sentence:
        return 0.0

    cfg = config or SmartPauseConfig()
    clean = (text or "").strip()
    if not clean:
        return cfg.normal_sentence_min_sec

    from core.narration_settings import load_narration_settings

    _ns = load_narration_settings()
    if not _ns["emotion_engine_enabled"]:
        # Nhịp nghỉ tự nhiên theo dấu câu & độ dài câu, không phụ thuộc cảm xúc.
        scale = float(_ns.get("pause_scale", 1.0))
        if is_topic_transition:
            return round(0.55 * scale, 3)
        lc = clean[-1]
        if lc in (",", ";", ":"):
            nat = 0.14
        elif lc in ("?", "!"):
            nat = 0.34
        elif clean.endswith("...") or lc == "…":
            nat = 0.42
        else:
            wc = len(clean.split())
            nat = 0.22 if wc <= 8 else (0.32 if wc >= 20 else 0.27)
        return round(nat * scale, 3)

    if is_topic_transition:
        return round(cfg.topic_transition_sec, 3)

    last_char = clean[-1]
    emo = (emotion or "neutral").strip().lower()
    st = (style or "narrator").strip().lower()

    if last_char in (",", ";", ":"):
        base = cfg.clause_pause_sec
    elif last_char in ("?", "!"):
        base = cfg.question_pause_sec
    elif clean.endswith("...") or last_char == "…":
        base = cfg.dramatic_pause_sec
    else:
        word_count = len(clean.split())
        if word_count <= 8:
            base = cfg.normal_sentence_min_sec
        elif word_count >= 20:
            base = cfg.normal_sentence_max_sec
        else:
            base = 0.22

    if emo in ("dramatic", "mysterious", "ominous", "epic", "amazed") or st == "emphasis":
        base = max(base, cfg.dramatic_pause_sec)
    elif emo in ("excited", "angry", "urgent", "tense", "fast"):
        base = max(0.15, base - 0.04)
    elif emo in ("calm", "sad", "thoughtful", "emotional", "whispering", "whisper", "gentle"):
        base = min(0.45, base + 0.06)

    # Tôn trọng cấu hình sentence_pause tùy chỉnh từ Emotion Profile nếu cao hơn base mặc định
    try:
        from core.emotion_profiles import resolve_emotion_profile
        prof = resolve_emotion_profile(emo)
        prof_pause = float(prof.get("sentence_pause", base))
        if emo != "neutral":
            base = round((base + prof_pause) * 0.5, 3)
    except Exception:
        pass

    return round(base, 3)

