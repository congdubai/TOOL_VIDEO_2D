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


# Tỷ lệ chuẩn theo đơn vị H (chiều cao đứng thẳng của HERO = 1.00 H)
WORLD_SCALE_RATIOS: dict[str, dict[str, ScaleBand]] = {
    "vector_bed": {
        "width": ScaleBand(1.65, 2.05, 1.89),
        "height": ScaleBand(0.70, 0.90, 0.82),
        "mattress_height": ScaleBand(0.28, 0.40, 0.34),
    },
    "vector_desk": {
        "width": ScaleBand(0.95, 1.30, 1.14),
        "height": ScaleBand(0.55, 0.72, 0.65),
        "surface_height": ScaleBand(0.45, 0.56, 0.50),
    },
    "vector_chair": {
        "width": ScaleBand(0.40, 0.55, 0.46),
        "height": ScaleBand(0.52, 0.68, 0.60),
        "seat_height": ScaleBand(0.22, 0.30, 0.25),
    },
    "office_chair": {
        "width": ScaleBand(0.42, 0.56, 0.48),
        "height": ScaleBand(0.55, 0.70, 0.62),
        "seat_height": ScaleBand(0.23, 0.30, 0.26),
    },
    "vector_sofa": {
        "width": ScaleBand(1.25, 1.60, 1.39),
        "height": ScaleBand(0.58, 0.75, 0.68),
        "seat_height": ScaleBand(0.23, 0.30, 0.26),
    },
    "vector_sofa_3seat": {
        "width": ScaleBand(1.50, 1.85, 1.65),
        "height": ScaleBand(0.60, 0.76, 0.70),
        "seat_height": ScaleBand(0.23, 0.30, 0.26),
    },
    "vector_door": {
        "width": ScaleBand(0.55, 0.75, 0.65),
        "height": ScaleBand(1.30, 1.55, 1.44),
    },
    "vector_window": {
        "width": ScaleBand(0.55, 0.80, 0.68),
        "height": ScaleBand(0.42, 0.60, 0.52),
    },
    "vector_bookshelf": {
        "width": ScaleBand(0.40, 0.65, 0.48),
        "height": ScaleBand(0.95, 1.20, 1.05),
    },
    "vector_tv": {
        "width": ScaleBand(0.68, 0.92, 0.81),
        "height": ScaleBand(0.76, 0.98, 0.89),
    },
    "vector_table": {
        "width": ScaleBand(0.75, 1.05, 0.89),
        "height": ScaleBand(0.50, 0.65, 0.58),
    },
    "vector_coffee_table": {
        "width": ScaleBand(0.50, 0.72, 0.60),
        "height": ScaleBand(0.25, 0.34, 0.30),
    },
    "vector_laptop": {
        "width": ScaleBand(0.26, 0.38, 0.32),
        "height": ScaleBand(0.18, 0.26, 0.22),
    },
    "vector_desktop": {
        "width": ScaleBand(0.38, 0.54, 0.46),
        "height": ScaleBand(0.26, 0.38, 0.32),
    },
    "laptop": {
        "width": ScaleBand(0.20, 0.28, 0.23),
    },
    "smartphone": {
        "width": ScaleBand(0.045, 0.065, 0.055),
        "height": ScaleBand(0.08, 0.10, 0.09),
    },
    "cup": {
        "width": ScaleBand(0.055, 0.075, 0.065),
        "height": ScaleBand(0.06, 0.08, 0.07),
    },
    "book": {
        "width": ScaleBand(0.09, 0.13, 0.11),
        "height": ScaleBand(0.12, 0.17, 0.15),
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

