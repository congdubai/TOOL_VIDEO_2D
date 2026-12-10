"""Bộ phân tích kịch bản chuyên biệt hỗ trợ thẻ cảm xúc kiểu ElevenLabs."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from voice_config import DEFAULT_PARAGRAPH_PAUSE_SEC, DEFAULT_SENTENCE_PAUSE_SEC
from core.emotion_profiles import CORE_25_EMOTIONS, EMOTION_ALIASES, resolve_emotion_profile
from core.smart_pause import compute_smart_pause

EMOTION_TAGS = set(CORE_25_EMOTIONS) | {
    "angry", "worried", "fearful", "disappointed", "empathetic",
    "enthusiastic", "sarcastic", "whisper",
}

STYLE_TAGS = {
    "narrator", "documentary", "storytelling", "educational", "explaining",
    "conversational", "professional", "gentle", "energetic", "epic",
    "whisper", "whispering", "soft", "strong", "emphasis",
}

NONVERBAL_TAGS = {
    "laugh", "chuckle", "sigh", "breath", "gasp", "cough", "clear_throat",
    "cười", "thở dài", "hắng giọng",
}

TECH_SIMPLE_TAGS = {"slow", "fast", "normal", "reset"}
TECH_KV_TAGS = {"speed", "pause", "volume", "pitch"}

TAG_PATTERN = re.compile(r"\[([^\[\]]+)\]")
URL_PATTERN = re.compile(r"(?:https?://|www\.)[^\s]+?(?=[.,!?;:]*(?:\s|$))", re.IGNORECASE)
DECIMAL_OR_DATE_PATTERN = re.compile(r"\b\d+[.,/]\d+(?:[.,/]\d+)*\b")
ABBREV_LIST = [
    "TP.HCM", "TP.", "Dr.", "Mr.", "Mrs.", "Ms.", "Prof.", "St.", "No.",
    "e.g.", "i.e.", "etc.", "v.v.", "ThS.", "TS.", "PGS.", "GS.",
]


@dataclass
class ParsedSentence:
    """Một đơn vị câu sau khi phân tích kịch bản."""

    id: str
    index: int
    original_text: str
    clean_text: str
    emotion: str = "neutral"
    style: str = "narrator"
    speed: float = 1.0
    volume: float = 1.0
    pitch: float = 1.0
    pitch_semitones: float = 0.0
    emphasis_active: bool = False
    pause_before: float = 0.0
    pause_after: float = DEFAULT_SENTENCE_PAUSE_SEC
    pause_after_explicit: bool = False
    nonverbal_tags: List[str] = field(default_factory=list)
    raw_tags: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "index": self.index,
            "original_text": self.original_text,
            "clean_text": self.clean_text,
            "emotion": self.emotion,
            "style": self.style,
            "speed": self.speed,
            "volume": self.volume,
            "pitch": self.pitch,
            "pitch_semitones": self.pitch_semitones,
            "emphasis_active": self.emphasis_active,
            "pause_before": self.pause_before,
            "pause_after": self.pause_after,
            "pause_after_explicit": self.pause_after_explicit,
            "nonverbal_tags": list(self.nonverbal_tags),
            "raw_tags": list(self.raw_tags),
            "warnings": list(self.warnings),
        }


@dataclass
class ParsedScript:
    """Kết quả phân tích toàn bộ kịch bản."""

    sentences: List[ParsedSentence] = field(default_factory=list)
    invalid_tags: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    total_chars: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sentences": [s.to_dict() for s in self.sentences],
            "invalid_tags": list(self.invalid_tags),
            "warnings": list(self.warnings),
            "total_sentences": len(self.sentences),
            "total_chars": self.total_chars,
        }


def _parse_single_tag(raw: str) -> Tuple[str, Optional[float], bool, str]:
    """Trả về (tag_name, numeric_value_if_kv, is_valid, raw_val_str)."""
    token = raw.strip().lower()
    sep = "=" if "=" in token else (":" if ":" in token else "")
    if sep:
        key, val_str = token.split(sep, 1)
        key = key.strip()
        val_str = val_str.strip()
        if key in TECH_KV_TAGS:
            try:
                val = float(val_str)
                return key, val, True, val_str
            except ValueError:
                return token, None, False, val_str
        return token, None, False, val_str

    if (
        token in EMOTION_TAGS
        or token in STYLE_TAGS
        or token in NONVERBAL_TAGS
        or token in TECH_SIMPLE_TAGS
    ):
        return token, None, True, ""
    return token, None, False, ""


def _split_vietnamese_sentences(text: str) -> List[str]:
    """Tách câu tiếng Việt an toàn, không tách sai số thập phân, URL, ngày tháng, viết tắt."""
    protected: List[str] = []

    def _stash(match: re.Match[str]) -> str:
        idx = len(protected)
        protected.append(match.group(0))
        return f"__PROT_{idx}__"

    work = URL_PATTERN.sub(_stash, text)
    work = DECIMAL_OR_DATE_PATTERN.sub(_stash, work)
    for abbr in ABBREV_LIST:
        pattern = re.compile(re.escape(abbr), re.IGNORECASE)
        work = pattern.sub(_stash, work)

    # Bảo vệ chữ viết tắt dạng A.B.C.
    work = re.sub(r"\b(?:[A-ZĐ]\.){2,}", _stash, work)

    raw_parts = re.split(r"(?<=[.!?…])\s+", work.strip())
    results: List[str] = []
    for part in raw_parts:
        restored = part
        for idx, original in enumerate(protected):
            restored = restored.replace(f"__PROT_{idx}__", original)
        restored = restored.strip()
        if restored:
            results.append(restored)
    return results


def parse_script(
    script_text: str,
    *,
    line_mode: bool = True,
    default_sentence_pause: float = DEFAULT_SENTENCE_PAUSE_SEC,
    default_paragraph_pause: float = DEFAULT_PARAGRAPH_PAUSE_SEC,
) -> ParsedScript:
    """Phân tích kịch bản văn bản hoặc JSON có thẻ cảm xúc thành danh sách câu có ID ổn định."""
    stripped = (script_text or "").strip()
    if not stripped:
        return ParsedScript(warnings=["Kịch bản trống."])

    # Hỗ trợ đầu vào JSON dạng danh sách câu hoặc {"script": "..."} / {"sentences": [...]}
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = json.loads(stripped)
            if isinstance(data, dict) and "script" in data and isinstance(data["script"], str):
                stripped = data["script"].strip()
            elif isinstance(data, dict) and isinstance(data.get("sentences"), list):
                lines = []
                for item in data["sentences"]:
                    if isinstance(item, str):
                        lines.append(item)
                    elif isinstance(item, dict):
                        emo = item.get("emotion")
                        txt = item.get("text", "")
                        prefix = f"[{emo}] " if emo else ""
                        lines.append(f"{prefix}{txt}")
                stripped = "\n".join(lines)
                line_mode = True
            elif isinstance(data, list):
                lines = [str(x.get("text", "")) if isinstance(x, dict) else str(x) for x in data]
                stripped = "\n".join(lines)
                line_mode = True
        except json.JSONDecodeError:
            pass

    parsed = ParsedScript()
    current_emotion = "neutral"
    current_style = "narrator"
    current_speed = 1.0
    current_volume = 1.0
    current_pitch = 1.0
    current_pitch_st = 0.0
    emphasis_for_sentence = False
    pending_pause_before = 0.0

    paragraphs = re.split(r"\n\s*\n", stripped)
    sentence_idx = 0

    for p_idx, para in enumerate(paragraphs):
        raw_lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
        if not raw_lines:
            continue

        units: List[str] = []
        if line_mode:
            units = raw_lines
        else:
            joined = " ".join(raw_lines)
            # Giữ nguyên dòng chỉ chứa thẻ [pause:...]
            units = _split_vietnamese_sentences(joined)

        for u_idx, unit in enumerate(units):
            tags_found = TAG_PATTERN.findall(unit)
            clean_text = TAG_PATTERN.sub("", unit).strip()
            clean_text = re.sub(r"\s{2,}", " ", clean_text)

            unit_nonverbal: List[str] = []
            unit_raw_tags: List[str] = []
            unit_warnings: List[str] = []
            explicit_pause_after: Optional[float] = None

            for raw_tag in tags_found:
                unit_raw_tags.append(f"[{raw_tag}]")
                name, val, valid, raw_val = _parse_single_tag(raw_tag)
                if not valid:
                    tag_str = f"[{raw_tag}]"
                    if tag_str not in parsed.invalid_tags:
                        parsed.invalid_tags.append(tag_str)
                    unit_warnings.append(f"Thẻ không hợp lệ hoặc không được hỗ trợ: {tag_str} (đã bỏ qua để không đọc thành tiếng).")
                    continue

                if name in EMOTION_TAGS:
                    current_emotion = EMOTION_ALIASES.get(name, name)
                elif name in STYLE_TAGS:
                    if name == "emphasis":
                        emphasis_for_sentence = True
                    elif name in ("explaining", "documentary", "storytelling", "epic", "whispering", "whisper"):
                        current_emotion = EMOTION_ALIASES.get(name, name)
                        current_style = EMOTION_ALIASES.get(name, name)
                    else:
                        current_style = name
                elif name in NONVERBAL_TAGS:
                    unit_nonverbal.append(name)
                elif name == "slow":
                    current_speed = 0.88
                elif name == "fast":
                    current_speed = 1.15
                elif name == "normal":
                    current_speed = 1.0
                    current_volume = 1.0
                    current_pitch = 1.0
                    current_pitch_st = 0.0
                elif name == "reset":
                    current_emotion = "neutral"
                    current_style = "narrator"
                    current_speed = 1.0
                    current_volume = 1.0
                    current_pitch = 1.0
                    current_pitch_st = 0.0
                    emphasis_for_sentence = False
                elif name == "speed" and val is not None:
                    clamped_spd = max(0.65, min(1.50, val))
                    if abs(clamped_spd - val) > 1e-3:
                        unit_warnings.append(f"[speed={val}] vượt ngưỡng tự nhiên [0.65..1.50]; đã giới hạn về {clamped_spd:.2f}.")
                    current_speed = clamped_spd
                elif name == "volume" and val is not None:
                    clamped_vol = max(0.25, min(1.60, val))
                    if abs(clamped_vol - val) > 1e-3:
                        unit_warnings.append(f"[volume={val}] vượt ngưỡng an toàn [0.25..1.60]; đã giới hạn về {clamped_vol:.2f}.")
                    current_volume = clamped_vol
                elif name == "pitch" and val is not None:
                    # Hỗ trợ cả semitones ([pitch=-1], [pitch=+1.5]) lẫn hệ số cũ ([pitch:1.05])
                    if raw_val.startswith("+") or val < 0.5 or val > 2.0:
                        st_clamped = max(-3.0, min(3.0, val))
                        if abs(st_clamped - val) > 1e-3:
                            unit_warnings.append(f"[pitch={val}] vượt ngưỡng tự nhiên [-3..+3] semitones; đã giới hạn về {st_clamped:+.2f}.")
                        current_pitch_st = st_clamped
                        current_pitch = round(2.0 ** (st_clamped / 12.0), 4)
                    else:
                        import math
                        st_from_mul = 12.0 * math.log2(max(0.5, min(2.0, val)))
                        st_clamped = max(-3.0, min(3.0, st_from_mul))
                        current_pitch_st = round(st_clamped, 3)
                        current_pitch = round(2.0 ** (st_clamped / 12.0), 4)
                elif name == "pause" and val is not None:
                    pause_val = max(0.0, min(10.0, val))
                    # Nếu là dòng chỉ chứa thẻ [pause:X], gắn khoảng nghỉ vào câu trước (tránh cộng dồn default pause)
                    if not clean_text:
                        if parsed.sentences:
                            prev = parsed.sentences[-1]
                            prev.pause_after = pause_val
                            prev.pause_after_explicit = True
                        else:
                            pending_pause_before += pause_val
                    else:
                        explicit_pause_after = pause_val

            if not clean_text:
                # Dòng chỉ có thẻ (ví dụ [pause:0.5] hoặc [curious] ở dòng riêng) -> giữ state cho câu tiếp theo
                continue

            sentence_idx += 1
            is_last_in_para = u_idx == len(units) - 1
            is_last_para = p_idx == len(paragraphs) - 1
            is_last_overall = is_last_in_para and is_last_para
            # Chỉ coi là chuyển đoạn (topic transition) khi đoạn có từ 2 câu trở lên,
            # tránh lỗi nghỉ cố định 0.6s sau mọi câu khi AI xuống dòng kép mỗi câu.
            is_topic_shift = bool(is_last_in_para and not is_last_para and len(units) >= 2)

            pause_after = compute_smart_pause(
                text=clean_text,
                emotion=current_emotion,
                style=current_style,
                is_topic_transition=is_topic_shift,
                is_last_sentence=is_last_overall,
                explicit_pause=explicit_pause_after,
            )
            pause_explicit = explicit_pause_after is not None

            sent = ParsedSentence(
                id=f"sentence_{sentence_idx:03d}",
                index=sentence_idx,
                original_text=clean_text,
                clean_text=clean_text,
                emotion=current_emotion,
                style=current_style,
                speed=round(current_speed, 3),
                volume=round(current_volume, 3),
                pitch=round(current_pitch, 4),
                pitch_semitones=round(current_pitch_st, 3),
                emphasis_active=emphasis_for_sentence,
                pause_before=round(pending_pause_before, 3),
                pause_after=round(pause_after, 3),
                pause_after_explicit=pause_explicit,
                nonverbal_tags=unit_nonverbal,
                raw_tags=unit_raw_tags,
                warnings=unit_warnings,
            )
            parsed.sentences.append(sent)
            parsed.total_chars += len(clean_text)
            parsed.warnings.extend(unit_warnings)
            pending_pause_before = 0.0
            emphasis_for_sentence = False
            if current_style == "emphasis":
                current_style = "narrator"

    return parsed
