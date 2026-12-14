"""Multi-level bounded LRU caches và Scene Compiler cho TOOL_VIDEO_2D V5."""
from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any


class BoundedLRUCache:
    """LRU Cache có giới hạn dung lượng và bộ đếm hit/miss cho Render Dashboard."""

    def __init__(self, max_items: int = 128) -> None:
        self.max_items = max(8, int(max_items))
        self._store: OrderedDict[Any, Any] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: Any) -> Any:
        if key in self._store:
            self.hits += 1
            self._store.move_to_end(key)
            return self._store[key]
        self.misses += 1
        return None

    def put(self, key: Any, value: Any) -> None:
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = value
        while len(self._store) > self.max_items:
            _, evicted = self._store.popitem(last=False)
            if hasattr(evicted, "static_under_gpu"):
                evicted.static_under_gpu = None
            if hasattr(evicted, "static_over_gpu"):
                evicted.static_over_gpu = None

    def clear(self) -> None:
        self._store.clear()

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return (self.hits / total) if total > 0 else 0.0

    def __len__(self) -> int:
        return len(self._store)


CHARACTER_FRAME_CACHE = BoundedLRUCache(max_items=160)
SUBTITLE_OVERLAY_CACHE = BoundedLRUCache(max_items=64)
OBJECT_PATCH_CACHE = BoundedLRUCache(max_items=128)
COMPILED_SCENE_CACHE = BoundedLRUCache(max_items=6)


def stable_hash(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def get_global_cache_stats() -> dict[str, Any]:
    caches = (CHARACTER_FRAME_CACHE, SUBTITLE_OVERLAY_CACHE, OBJECT_PATCH_CACHE, COMPILED_SCENE_CACHE)
    hits = sum(c.hits for c in caches)
    misses = sum(c.misses for c in caches)
    total = hits + misses
    return {
        "hits": hits,
        "misses": misses,
        "hit_rate": (hits / total) if total > 0 else 0.0,
        "entries": sum(len(c) for c in caches),
    }


def reset_cache_stats() -> None:
    for c in (CHARACTER_FRAME_CACHE, SUBTITLE_OVERLAY_CACHE, OBJECT_PATCH_CACHE, COMPILED_SCENE_CACHE):
        c.hits = 0
        c.misses = 0


@dataclass
class CompiledScene:
    """Scene đã biên dịch sẵn (pre-parsed tracks, static layers trên CPU/GPU)."""

    scene_id: str
    out_w: int
    out_h: int
    ground_y_norm: float
    palette: dict[str, Any]
    tracks: list[dict[str, Any]]
    dynamic_under_objs: list[dict[str, Any]]
    dynamic_over_objs: list[dict[str, Any]]
    static_under_rgba: Any  # PIL.Image RGBA
    static_over_rgba: Any | None  # PIL.Image RGBA or None
    static_under_gpu: Any | None = None  # torch.Tensor (3, H, W) half CUDA
    static_over_gpu: Any | None = None   # torch.Tensor (4, H, W) half CUDA
    has_dynamic_camera: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

