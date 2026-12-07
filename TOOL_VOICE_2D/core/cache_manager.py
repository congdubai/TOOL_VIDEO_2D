"""Quản lý cache âm thanh theo tham số tổng hợp (tránh render lại câu không đổi)."""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Optional

from voice_config import CACHE_DIR, DEFAULT_MAX_CACHE_MB


class CacheManager:
    """Cache file WAV theo khóa SHA-256 của toàn bộ thông số ảnh hưởng đến âm thanh."""

    def __init__(self, cache_dir: Path = CACHE_DIR, max_cache_mb: int = DEFAULT_MAX_CACHE_MB) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_cache_bytes = int(max_cache_mb) * 1024 * 1024

    @staticmethod
    def compute_key(params: Dict[str, Any]) -> str:
        canonical = json.dumps(params, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[Path]:
        wav_path = self.cache_dir / f"{key}.wav"
        if wav_path.exists() and wav_path.stat().st_size > 44:
            # Cập nhật mtime để phục vụ LRU pruning
            wav_path.touch()
            return wav_path
        return None

    def put(self, key: str, source_wav: Path, metadata: Optional[Dict[str, Any]] = None) -> Path:
        dst_wav = self.cache_dir / f"{key}.wav"
        shutil.copy2(source_wav, dst_wav)
        if metadata is not None:
            meta_path = self.cache_dir / f"{key}.json"
            meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        self.prune_to_limit()
        return dst_wav

    def stats(self) -> Dict[str, Any]:
        files = list(self.cache_dir.glob("*.wav"))
        total_bytes = sum(f.stat().st_size for f in files)
        return {
            "cache_dir": str(self.cache_dir),
            "entries": len(files),
            "total_mb": round(total_bytes / (1024 ** 2), 2),
            "max_mb": round(self.max_cache_bytes / (1024 ** 2), 2),
        }

    def clear(self) -> int:
        removed = 0
        for f in self.cache_dir.iterdir():
            if f.is_file():
                f.unlink(missing_ok=True)
                removed += 1
        return removed

    def prune_to_limit(self) -> int:
        files = sorted(self.cache_dir.glob("*.wav"), key=lambda p: p.stat().st_mtime)
        total = sum(f.stat().st_size for f in files)
        removed = 0
        while total > self.max_cache_bytes and files:
            oldest = files.pop(0)
            sz = oldest.stat().st_size
            oldest.unlink(missing_ok=True)
            oldest.with_suffix(".json").unlink(missing_ok=True)
            total -= sz
            removed += 1
        return removed

