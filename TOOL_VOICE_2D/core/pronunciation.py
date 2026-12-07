"""Từ điển phát âm tùy chỉnh cho thuật ngữ khoa học, công nghệ và từ tiếng Anh."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict

from voice_config import BASE_DIR

DEFAULT_PRONUNCIATION_PATH = BASE_DIR / "pronunciation.json"

DEFAULT_PRONUNCIATION_DICT: Dict[str, str] = {
    "Caffeine": "ca-phê-in",
    "caffeine": "ca-phê-in",
    "Dopamine": "đô-pa-min",
    "dopamine": "đô-pa-min",
    "Adenosine": "a-đê-nô-zin",
    "adenosine": "a-đê-nô-zin",
    "Melatonin": "mê-la-tô-nin",
    "melatonin": "mê-la-tô-nin",
    "Cortisol": "coóc-ti-zôn",
    "cortisol": "coóc-ti-zôn",
    "AI": "ây ai",
    "GPU": "gi-pi-iu",
    "RTX": "a-tê-ích",
    "CPU": "xi-pi-iu",
    "VRAM": "vi-ram",
    "MP4": "em-pi-bốn",
    "WAV": "uây",
}


class PronunciationDictionary:
    """Quản lý và áp dụng từ điển phát âm."""

    def __init__(self, path: Path = DEFAULT_PRONUNCIATION_PATH) -> None:
        self.path = Path(path)
        self.entries: Dict[str, str] = dict(DEFAULT_PRONUNCIATION_DICT)
        if self.path.exists():
            self.load()
        else:
            self.save()

    def load(self) -> Dict[str, str]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            self.entries = {str(k): str(v) for k, v in data.items()}
        return self.entries

    def save(self) -> None:
        self.path.write_text(
            json.dumps(self.entries, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def set_term(self, term: str, pronunciation: str) -> None:
        self.entries[term.strip()] = pronunciation.strip()
        self.save()

    def remove_term(self, term: str) -> None:
        self.entries.pop(term.strip(), None)
        self.save()

    def apply(self, text: str) -> str:
        """Thay thế các thuật ngữ theo ranh giới từ (ưu tiên cụm dài trước)."""
        result = text
        for term in sorted(self.entries.keys(), key=len, reverse=True):
            spoken = self.entries[term]
            if not term or not spoken:
                continue
            pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)")
            result = pattern.sub(spoken, result)
        return result

