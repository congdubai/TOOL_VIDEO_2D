"""V9.4 Unified World Scale Manager (chuẩn hóa kích thước theo chiều cao đứng H của HERO)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import config


@dataclass(frozen=True)
class ScaleBand:
    min_h: float
    max_h: float
    default_h: float


# Tỷ lệ chuẩn theo đơn vị H (chiều cao đứng thẳng của HERO)
WORLD_SCALE_RATIOS: dict[str, dict[str, ScaleBand]] = {
    "vector_bed": {
        "width": ScaleBand(1.20, 1.40, 1.28),
        "height": ScaleBand(0.65, 0.78, 0.72),
    },
    "vector_desk": {
        "width": ScaleBand(0.70, 1.00, 0.96),
        "height": ScaleBand(0.55, 0.65, 0.61),
        "surface_height": ScaleBand(0.43, 0.48, 0.44),
    },
    "vector_chair": {
        "width": ScaleBand(0.42, 0.54, 0.47),
        "height": ScaleBand(0.56, 0.66, 0.61),
        "seat_height": ScaleBand(0.25, 0.30, 0.29),
    },
    "vector_sofa": {
        "width": ScaleBand(1.30, 1.60, 1.36),
        "height": ScaleBand(0.60, 0.70, 0.64),
    },
    "vector_door": {
        "width": ScaleBand(0.52, 0.66, 0.58),
        "height": ScaleBand(1.20, 1.40, 1.31),
    },
    "vector_tv": {
        "width": ScaleBand(0.58, 0.78, 0.67),
        "height": ScaleBand(0.72, 0.90, 0.81),
    },
    "vector_table": {
        "width": ScaleBand(0.60, 0.85, 0.70),
        "height": ScaleBand(0.50, 0.60, 0.55),
    },
    "vector_laptop": {
        "width": ScaleBand(0.24, 0.36, 0.34),
        "height": ScaleBand(0.18, 0.28, 0.24),
    },
    "vector_desktop": {
        "width": ScaleBand(0.42, 0.58, 0.50),
        "height": ScaleBand(0.28, 0.40, 0.34),
    },
    "laptop": {
        "width": ScaleBand(0.20, 0.28, 0.22),
    },
}


class WorldScaleManager:
    """Quản lý tỷ lệ thống nhất giữa HERO (1.0 H) và toàn bộ đồ vật nội thất."""

    def __init__(self, char_scale: float = 1.0) -> None:
        self.char_scale = max(0.2, float(char_scale))
        self.hero_h_px = float(config.CHARACTER_BASE_HEIGHT) * self.char_scale

    def to_px(self, h_units: float) -> float:
        return self.hero_h_px * float(h_units)

    def to_h(self, px: float) -> float:
        return float(px) / max(1.0, self.hero_h_px)

    def resolve_prop_size_px(self, prop_kind: str) -> tuple[float, float]:
        bands = WORLD_SCALE_RATIOS.get(prop_kind)
        if not bands:
            return (self.hero_h_px * 0.55, self.hero_h_px * 0.55)
        w = self.to_px(bands["width"].default_h) if "width" in bands else self.hero_h_px * 0.6
        h = self.to_px(bands["height"].default_h) if "height" in bands else self.hero_h_px * 0.6
        return (round(w, 1), round(h, 1))

    def format_debug_label(self, prop_kind: str, w_px: float, h_px: float) -> str:
        return f"{prop_kind} {self.to_h(w_px):.2f}Hx{self.to_h(h_px):.2f}H"


def get_hero_height_px(scale: float = 1.0) -> float:
    return float(config.CHARACTER_BASE_HEIGHT) * max(0.2, float(scale))

