"""Cấu hình 3 mức chất lượng V8: Preview, Standard, Ultra."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class QualityProfile:
    name: str
    particle_scale: float
    post_scale: float
    enable_bloom: bool
    enable_blur: bool
    enable_grain: bool
    enable_chromatic: bool
    shadow_softness: float


QUALITY_PROFILES: dict[str, QualityProfile] = {
    "preview": QualityProfile(
        name="preview",
        particle_scale=0.45,
        post_scale=0.25,
        enable_bloom=False,
        enable_blur=False,
        enable_grain=False,
        enable_chromatic=False,
        shadow_softness=0.5,
    ),
    "standard": QualityProfile(
        name="standard",
        particle_scale=1.0,
        post_scale=0.35,
        enable_bloom=True,
        enable_blur=True,
        enable_grain=True,
        enable_chromatic=True,
        shadow_softness=1.0,
    ),
    "ultra": QualityProfile(
        name="ultra",
        particle_scale=1.6,
        post_scale=0.5,
        enable_bloom=True,
        enable_blur=True,
        enable_grain=True,
        enable_chromatic=True,
        shadow_softness=1.35,
    ),
}


def resolve_quality_profile(v4_doc: dict[str, Any] | None = None, scene: dict[str, Any] | None = None) -> QualityProfile:
    raw = None
    if isinstance(scene, dict):
        qs = scene.get("quality_settings") or scene.get("quality")
        raw = qs.get("preset") if isinstance(qs, dict) else qs
    if not raw and isinstance(v4_doc, dict):
        qs = v4_doc.get("quality_settings") or v4_doc.get("quality")
        raw = qs.get("preset") if isinstance(qs, dict) else qs
    key = str(raw or "standard").strip().lower()
    return QUALITY_PROFILES.get(key, QUALITY_PROFILES["standard"])

