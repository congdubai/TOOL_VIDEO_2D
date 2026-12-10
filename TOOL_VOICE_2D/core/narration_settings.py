"""Cài đặt narration toàn cục: bật/tắt Emotion Engine (mặc định TẮT) và tốc độ đọc mặc định.

Khi Emotion Engine tắt:
- Mọi thẻ cảm xúc/phong cách/pitch/volume/emphasis/phi ngôn ngữ vẫn được bóc khỏi văn bản (không đọc thành tiếng).
- Không áp dụng bất kỳ speed/pitch/volume/lọc nào từ Emotion Profile.
- Tốc độ = default_speed (mặc định 1.15) × hệ số tương đối từ thẻ kỹ thuật ([slow], [fast], [speed=...]).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from voice_config import BASE_DIR

SETTINGS_FILE = Path(os.environ.get("TOOL_VOICE_2D_NARRATION_SETTINGS", BASE_DIR / "narration_settings.json"))

DEFAULT_NARRATION_SPEED = 1.15
MIN_NARRATION_SPEED = 0.80
MAX_NARRATION_SPEED = 1.50
FINAL_MIN_SPEED = 0.65
FINAL_MAX_SPEED = 1.50

DEFAULT_SETTINGS: Dict[str, Any] = {
    "emotion_engine_enabled": False,
    "default_speed": DEFAULT_NARRATION_SPEED,
    "pause_scale": 1.0,
}


def _sanitize(raw: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(DEFAULT_SETTINGS)
    if "emotion_engine_enabled" in raw:
        out["emotion_engine_enabled"] = bool(raw["emotion_engine_enabled"])
    if raw.get("default_speed") is not None:
        try:
            out["default_speed"] = round(max(MIN_NARRATION_SPEED, min(MAX_NARRATION_SPEED, float(raw["default_speed"]))), 3)
        except (TypeError, ValueError):
            pass
    if raw.get("pause_scale") is not None:
        try:
            out["pause_scale"] = round(max(0.5, min(2.0, float(raw["pause_scale"]))), 3)
        except (TypeError, ValueError):
            pass
    return out


def load_narration_settings(path: Optional[Path] = None) -> Dict[str, Any]:
    target = Path(path) if path else SETTINGS_FILE
    if target.exists():
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return _sanitize(raw)
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)


def save_narration_settings(patch: Dict[str, Any], path: Optional[Path] = None) -> Dict[str, Any]:
    target = Path(path) if path else SETTINGS_FILE
    merged = _sanitize({**load_narration_settings(target), **{k: v for k, v in patch.items() if v is not None}})
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged


def is_emotion_engine_enabled() -> bool:
    return bool(load_narration_settings()["emotion_engine_enabled"])


def effective_speed(sentence_speed: float, settings: Optional[Dict[str, Any]] = None) -> float:
    """Tốc độ thực dùng để tổng hợp khi Emotion Engine tắt: default_speed × hệ số tương đối của câu."""
    cfg = settings or load_narration_settings()
    val = float(cfg["default_speed"]) * float(sentence_speed or 1.0)
    return round(max(FINAL_MIN_SPEED, min(FINAL_MAX_SPEED, val)), 3)

