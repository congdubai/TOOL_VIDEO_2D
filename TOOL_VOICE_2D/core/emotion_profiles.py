"""Hệ thống Emotion Profile 25 cảm xúc/phong cách chuẩn điện ảnh & tài liệu cho TOOL_VOICE_2D."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from voice_config import BASE_DIR

CORE_25_EMOTIONS: tuple[str, ...] = (
    "neutral",
    "calm",
    "warm",
    "curious",
    "mysterious",
    "dramatic",
    "serious",
    "surprised",
    "sad",
    "happy",
    "excited",
    "whispering",
    "ominous",
    "tense",
    "thoughtful",
    "hopeful",
    "amazed",
    "emotional",
    "urgent",
    "confident",
    "explaining",
    "documentary",
    "storytelling",
    "epic",
    "fearful",
)

EMOTION_ALIASES: Dict[str, str] = {
    "whisper": "whispering",
    "educational": "explaining",
    "narrator": "neutral",
}

DEFAULT_EMOTION_PROFILES: Dict[str, Dict[str, Any]] = {
    "neutral": {
        "id": "neutral",
        "label": "Trung tính (Neutral)",
        "category": "emotion",
        "speed": 1.00,
        "pitch_semitones": 0.0,
        "energy": 1.00,
        "volume": 1.00,
        "sentence_pause": 0.24,
        "phrase_pause": 0.14,
        "emphasis": 0.0,
        "intonation": "balanced",
        "dynamic_range": 1.00,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Giọng kể tự nhiên, rõ ràng, cân bằng.",
    },
    "calm": {
        "id": "calm",
        "label": "Bình tĩnh (Calm)",
        "category": "emotion",
        "speed": 0.94,
        "pitch_semitones": -0.4,
        "energy": 0.88,
        "volume": 0.94,
        "sentence_pause": 0.30,
        "phrase_pause": 0.18,
        "emphasis": 0.0,
        "intonation": "gentle_falling",
        "dynamic_range": 0.90,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Nhịp chậm rãi, thư thái, âm lượng dịu.",
    },
    "warm": {
        "id": "warm",
        "label": "Ấm áp (Warm)",
        "category": "emotion",
        "speed": 0.96,
        "pitch_semitones": -0.2,
        "energy": 0.95,
        "volume": 0.98,
        "sentence_pause": 0.26,
        "phrase_pause": 0.16,
        "emphasis": 0.08,
        "intonation": "warm",
        "dynamic_range": 0.95,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Thân thiện, gần gũi, tăng nhẹ dải ấm.",
    },
    "curious": {
        "id": "curious",
        "label": "Tò mò (Curious)",
        "category": "emotion",
        "speed": 1.02,
        "pitch_semitones": 0.55,
        "energy": 1.04,
        "volume": 1.02,
        "sentence_pause": 0.28,
        "phrase_pause": 0.15,
        "emphasis": 0.12,
        "intonation": "rising",
        "dynamic_range": 1.08,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Gợi mở, hơi nâng cao độ ở cuối ý.",
    },
    "mysterious": {
        "id": "mysterious",
        "label": "Bí ẩn (Mysterious)",
        "category": "emotion",
        "speed": 0.89,
        "pitch_semitones": -0.85,
        "energy": 0.86,
        "volume": 0.92,
        "sentence_pause": 0.40,
        "phrase_pause": 0.22,
        "emphasis": 0.15,
        "intonation": "suspense",
        "dynamic_range": 1.12,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Chậm, trầm, khoảng nghỉ sâu tạo tò mò.",
    },
    "dramatic": {
        "id": "dramatic",
        "label": "Kịch tính (Dramatic)",
        "category": "emotion",
        "speed": 0.92,
        "pitch_semitones": -0.5,
        "energy": 1.16,
        "volume": 1.08,
        "sentence_pause": 0.42,
        "phrase_pause": 0.22,
        "emphasis": 0.28,
        "intonation": "dramatic",
        "dynamic_range": 1.24,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Nhấn mạnh trọng âm, biên độ động rộng.",
    },
    "serious": {
        "id": "serious",
        "label": "Nghiêm túc (Serious)",
        "category": "emotion",
        "speed": 0.95,
        "pitch_semitones": -0.6,
        "energy": 1.02,
        "volume": 1.00,
        "sentence_pause": 0.30,
        "phrase_pause": 0.18,
        "emphasis": 0.12,
        "intonation": "firm_falling",
        "dynamic_range": 0.96,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Chắc chắn, trầm ổn cho sự kiện quan trọng.",
    },
    "surprised": {
        "id": "surprised",
        "label": "Ngạc nhiên (Surprised)",
        "category": "emotion",
        "speed": 1.06,
        "pitch_semitones": 1.15,
        "energy": 1.14,
        "volume": 1.06,
        "sentence_pause": 0.32,
        "phrase_pause": 0.14,
        "emphasis": 0.22,
        "intonation": "rising_peak",
        "dynamic_range": 1.20,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Nhịp nhanh hơn nhẹ, cao độ sáng và bật nhấn.",
    },
    "sad": {
        "id": "sad",
        "label": "Buồn bã (Sad)",
        "category": "emotion",
        "speed": 0.88,
        "pitch_semitones": -0.9,
        "energy": 0.80,
        "volume": 0.90,
        "sentence_pause": 0.38,
        "phrase_pause": 0.22,
        "emphasis": 0.0,
        "intonation": "falling_soft",
        "dynamic_range": 0.85,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Chậm, trầm, năng lượng thấp, khoảng nghỉ dài.",
    },
    "happy": {
        "id": "happy",
        "label": "Vui vẻ (Happy)",
        "category": "emotion",
        "speed": 1.04,
        "pitch_semitones": 0.7,
        "energy": 1.08,
        "volume": 1.03,
        "sentence_pause": 0.22,
        "phrase_pause": 0.12,
        "emphasis": 0.14,
        "intonation": "bright",
        "dynamic_range": 1.10,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Tươi sáng, nhịp linh hoạt, giàu sức sống.",
    },
    "excited": {
        "id": "excited",
        "label": "Hào hứng (Excited)",
        "category": "emotion",
        "speed": 1.09,
        "pitch_semitones": 1.0,
        "energy": 1.18,
        "volume": 1.08,
        "sentence_pause": 0.18,
        "phrase_pause": 0.11,
        "emphasis": 0.25,
        "intonation": "energetic",
        "dynamic_range": 1.22,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Nhanh, giàu năng lượng, nhấn mạnh cao trào.",
    },
    "whispering": {
        "id": "whispering",
        "label": "Thì thầm (Whispering)",
        "category": "emotion",
        "speed": 0.91,
        "pitch_semitones": -0.35,
        "energy": 0.65,
        "volume": 0.72,
        "sentence_pause": 0.36,
        "phrase_pause": 0.20,
        "emphasis": 0.05,
        "intonation": "intimate",
        "dynamic_range": 0.78,
        "whisper_mode": True,
        "native_emotion": None,
        "description": "Âm lượng nhỏ, mềm, lọc ấm nhẹ kiểu thì thầm.",
    },
    "ominous": {
        "id": "ominous",
        "label": "U ám / Đe dọa (Ominous)",
        "category": "emotion",
        "speed": 0.87,
        "pitch_semitones": -1.25,
        "energy": 0.94,
        "volume": 0.96,
        "sentence_pause": 0.44,
        "phrase_pause": 0.24,
        "emphasis": 0.18,
        "intonation": "dark_falling",
        "dynamic_range": 1.15,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Trầm sâu, chậm rãi, tạo cảm giác dự báo rủi ro.",
    },
    "tense": {
        "id": "tense",
        "label": "Căng thẳng (Tense)",
        "category": "emotion",
        "speed": 1.04,
        "pitch_semitones": 0.35,
        "energy": 1.12,
        "volume": 1.04,
        "sentence_pause": 0.20,
        "phrase_pause": 0.12,
        "emphasis": 0.22,
        "intonation": "clipped",
        "dynamic_range": 1.16,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Dồn dập, ngắt câu gọn tạo áp lực.",
    },
    "thoughtful": {
        "id": "thoughtful",
        "label": "Trầm tư (Thoughtful)",
        "category": "emotion",
        "speed": 0.92,
        "pitch_semitones": -0.35,
        "energy": 0.90,
        "volume": 0.95,
        "sentence_pause": 0.34,
        "phrase_pause": 0.20,
        "emphasis": 0.08,
        "intonation": "reflective",
        "dynamic_range": 0.94,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Suy ngẫm, chiêm nghiệm, nhịp chậm vừa phải.",
    },
    "hopeful": {
        "id": "hopeful",
        "label": "Hy vọng (Hopeful)",
        "category": "emotion",
        "speed": 0.98,
        "pitch_semitones": 0.45,
        "energy": 1.04,
        "volume": 1.01,
        "sentence_pause": 0.28,
        "phrase_pause": 0.16,
        "emphasis": 0.14,
        "intonation": "uplifting",
        "dynamic_range": 1.08,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Sáng dần lên, truyền cảm hứng tích cực.",
    },
    "amazed": {
        "id": "amazed",
        "label": "Kinh ngạc (Amazed)",
        "category": "emotion",
        "speed": 0.97,
        "pitch_semitones": 0.9,
        "energy": 1.12,
        "volume": 1.05,
        "sentence_pause": 0.35,
        "phrase_pause": 0.18,
        "emphasis": 0.24,
        "intonation": "wonder",
        "dynamic_range": 1.20,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Trầm trồ trước quy mô lớn hoặc khám phá mới.",
    },
    "emotional": {
        "id": "emotional",
        "label": "Xúc động (Emotional)",
        "category": "emotion",
        "speed": 0.91,
        "pitch_semitones": -0.25,
        "energy": 0.96,
        "volume": 0.97,
        "sentence_pause": 0.36,
        "phrase_pause": 0.20,
        "emphasis": 0.16,
        "intonation": "expressive",
        "dynamic_range": 1.18,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Giàu tình cảm, mềm mại, lắng đọng.",
    },
    "urgent": {
        "id": "urgent",
        "label": "Khẩn cấp (Urgent)",
        "category": "emotion",
        "speed": 1.11,
        "pitch_semitones": 0.65,
        "energy": 1.20,
        "volume": 1.09,
        "sentence_pause": 0.16,
        "phrase_pause": 0.10,
        "emphasis": 0.26,
        "intonation": "urgent",
        "dynamic_range": 1.18,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Nhanh, dứt khoát, thúc giục chú ý ngay.",
    },
    "confident": {
        "id": "confident",
        "label": "Tự tin (Confident)",
        "category": "emotion",
        "speed": 1.00,
        "pitch_semitones": -0.2,
        "energy": 1.10,
        "volume": 1.05,
        "sentence_pause": 0.24,
        "phrase_pause": 0.14,
        "emphasis": 0.18,
        "intonation": "authoritative",
        "dynamic_range": 1.08,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Vững vàng, thuyết phục, âm lượng rõ nét.",
    },
    "explaining": {
        "id": "explaining",
        "label": "Giải thích (Explaining)",
        "category": "style",
        "speed": 0.98,
        "pitch_semitones": 0.15,
        "energy": 1.02,
        "volume": 1.01,
        "sentence_pause": 0.25,
        "phrase_pause": 0.15,
        "emphasis": 0.12,
        "intonation": "clear_didactic",
        "dynamic_range": 1.02,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Sư phạm, mạch lạc, nhấn vào thuật ngữ chính.",
    },
    "documentary": {
        "id": "documentary",
        "label": "Phim tài liệu (Documentary)",
        "category": "style",
        "speed": 0.95,
        "pitch_semitones": -0.45,
        "energy": 1.04,
        "volume": 1.02,
        "sentence_pause": 0.32,
        "phrase_pause": 0.18,
        "emphasis": 0.16,
        "intonation": "cinematic",
        "dynamic_range": 1.12,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Chuẩn phim tài liệu khoa học/lịch sử, đĩnh đạc.",
    },
    "storytelling": {
        "id": "storytelling",
        "label": "Kể chuyện (Storytelling)",
        "category": "style",
        "speed": 0.96,
        "pitch_semitones": 0.1,
        "energy": 1.02,
        "volume": 1.00,
        "sentence_pause": 0.30,
        "phrase_pause": 0.17,
        "emphasis": 0.15,
        "intonation": "narrative",
        "dynamic_range": 1.15,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Cuốn hút, lên xuống nhịp nhàng theo mạch truyện.",
    },
    "epic": {
        "id": "epic",
        "label": "Hùng tráng (Epic)",
        "category": "style",
        "speed": 0.91,
        "pitch_semitones": -0.8,
        "energy": 1.22,
        "volume": 1.10,
        "sentence_pause": 0.42,
        "phrase_pause": 0.22,
        "emphasis": 0.30,
        "intonation": "epic",
        "dynamic_range": 1.26,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Hào hùng, vang dội, phù hợp cảnh sử thi/vũ trụ.",
    },
    "fearful": {
        "id": "fearful",
        "label": "Sợ hãi / Lo âu (Fearful)",
        "category": "emotion",
        "speed": 1.05,
        "pitch_semitones": 0.75,
        "energy": 0.95,
        "volume": 0.93,
        "sentence_pause": 0.26,
        "phrase_pause": 0.14,
        "emphasis": 0.18,
        "intonation": "tremulous",
        "dynamic_range": 1.14,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Hơi gấp gáp, cao độ bất an nhẹ.",
    },
}

# Các tag mở rộng tương thích ngược từ phiên bản trước
LEGACY_EXTENDED_PROFILES: Dict[str, Dict[str, Any]] = {
    "angry": {
        "id": "angry",
        "label": "Giận dữ (Angry)",
        "category": "emotion",
        "speed": 1.06,
        "pitch_semitones": -0.25,
        "energy": 1.20,
        "volume": 1.10,
        "sentence_pause": 0.20,
        "phrase_pause": 0.12,
        "emphasis": 0.26,
        "intonation": "sharp",
        "dynamic_range": 1.20,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Mạnh mẽ, dứt khoát, năng lượng cao.",
    },
    "worried": {
        "id": "worried",
        "label": "Lo lắng (Worried)",
        "category": "emotion",
        "speed": 0.98,
        "pitch_semitones": 0.3,
        "energy": 0.92,
        "volume": 0.95,
        "sentence_pause": 0.28,
        "phrase_pause": 0.16,
        "emphasis": 0.10,
        "intonation": "anxious",
        "dynamic_range": 1.02,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Băn khoăn, hơi chùng xuống.",
    },
    "soft": {
        "id": "soft",
        "label": "Nhẹ nhàng (Soft)",
        "category": "style",
        "speed": 0.95,
        "pitch_semitones": -0.15,
        "energy": 0.80,
        "volume": 0.84,
        "sentence_pause": 0.28,
        "phrase_pause": 0.16,
        "emphasis": 0.0,
        "intonation": "gentle",
        "dynamic_range": 0.88,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Âm lượng dịu nhẹ, thư giãn.",
    },
    "strong": {
        "id": "strong",
        "label": "Mạnh mẽ (Strong)",
        "category": "style",
        "speed": 0.99,
        "pitch_semitones": -0.3,
        "energy": 1.16,
        "volume": 1.10,
        "sentence_pause": 0.25,
        "phrase_pause": 0.14,
        "emphasis": 0.24,
        "intonation": "firm",
        "dynamic_range": 1.15,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Nhấn lực rõ ràng, dứt khoát.",
    },
    "emphasis": {
        "id": "emphasis",
        "label": "Nhấn mạnh (Emphasis)",
        "category": "style",
        "speed": 0.94,
        "pitch_semitones": 0.2,
        "energy": 1.15,
        "volume": 1.08,
        "sentence_pause": 0.32,
        "phrase_pause": 0.18,
        "emphasis": 0.28,
        "intonation": "stressed",
        "dynamic_range": 1.16,
        "whisper_mode": False,
        "native_emotion": None,
        "description": "Làm nổi bật từ khóa hoặc câu đinh.",
    },
}

EMOTION_PROFILES_FILE = BASE_DIR / "emotion_profiles.json"


def _clamp_profile(p: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(p)
    out["speed"] = round(max(0.70, min(1.40, float(out.get("speed", 1.0)))), 3)
    out["pitch_semitones"] = round(max(-3.0, min(3.0, float(out.get("pitch_semitones", 0.0)))), 2)
    out["energy"] = round(max(0.50, min(1.40, float(out.get("energy", 1.0)))), 3)
    out["volume"] = round(max(0.40, min(1.35, float(out.get("volume", 1.0)))), 3)
    out["sentence_pause"] = round(max(0.05, min(2.0, float(out.get("sentence_pause", 0.24)))), 3)
    out["phrase_pause"] = round(max(0.05, min(1.0, float(out.get("phrase_pause", 0.14)))), 3)
    out["emphasis"] = round(max(0.0, min(0.50, float(out.get("emphasis", 0.0)))), 3)
    out["dynamic_range"] = round(max(0.70, min(1.40, float(out.get("dynamic_range", 1.0)))), 3)
    out["whisper_mode"] = bool(out.get("whisper_mode", False))
    return out


def get_builtin_profiles() -> Dict[str, Dict[str, Any]]:
    merged: Dict[str, Dict[str, Any]] = {}
    for k, v in DEFAULT_EMOTION_PROFILES.items():
        merged[k] = _clamp_profile(copy.deepcopy(v))
    for k, v in LEGACY_EXTENDED_PROFILES.items():
        merged[k] = _clamp_profile(copy.deepcopy(v))
    return merged


def load_emotion_profiles(path: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Tải cấu hình emotion profiles (mặc định + tùy chỉnh người dùng)."""
    profiles = get_builtin_profiles()
    target = Path(path) if path else EMOTION_PROFILES_FILE
    if target.exists():
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            items = raw.get("profiles", raw) if isinstance(raw, dict) else {}
            if isinstance(items, dict):
                for k, v in items.items():
                    if isinstance(v, dict):
                        base = profiles.get(k, copy.deepcopy(DEFAULT_EMOTION_PROFILES["neutral"]))
                        base.update(v)
                        base["id"] = k
                        profiles[k] = _clamp_profile(base)
        except Exception:
            pass
    return profiles


def save_emotion_profiles(profiles: Dict[str, Dict[str, Any]], path: Optional[Path] = None) -> Path:
    target = Path(path) if path else EMOTION_PROFILES_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    cleaned = {k: _clamp_profile({**v, "id": k}) for k, v in profiles.items() if isinstance(v, dict)}
    payload = {"version": "2.0", "core_emotions": list(CORE_25_EMOTIONS), "profiles": cleaned}
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def update_emotion_profile(emotion_id: str, patch: Dict[str, Any], path: Optional[Path] = None) -> Dict[str, Any]:
    eid = EMOTION_ALIASES.get(emotion_id.strip().lower(), emotion_id.strip().lower())
    profiles = load_emotion_profiles(path)
    base = profiles.get(eid, copy.deepcopy(DEFAULT_EMOTION_PROFILES["neutral"]))
    base.update(patch)
    base["id"] = eid
    profiles[eid] = _clamp_profile(base)
    save_emotion_profiles(profiles, path)
    return profiles[eid]


def reset_emotion_profiles(path: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    target = Path(path) if path else EMOTION_PROFILES_FILE
    if target.exists():
        target.unlink(missing_ok=True)
    return get_builtin_profiles()


def resolve_emotion_profile(name: str, profiles: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    prof_map = profiles or load_emotion_profiles()
    key = (name or "neutral").strip().lower()
    key = EMOTION_ALIASES.get(key, key)
    if key in prof_map:
        return dict(prof_map[key])
    return dict(prof_map.get("neutral", DEFAULT_EMOTION_PROFILES["neutral"]))


def list_core_25_profiles(profiles: Optional[Dict[str, Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    prof_map = profiles or load_emotion_profiles()
    return [dict(prof_map[eid]) for eid in CORE_25_EMOTIONS if eid in prof_map]

