"""Định hướng mỹ thuật cấp Project (Consistent Art Direction) cho V6 Hybrid."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DEFAULT_ART_DIRECTION: dict[str, Any] = {
    "color_palette": "warm pastel and crisp clean flat colors, harmonious 2D animation palette",
    "outline_style": "clean dark ink outlines matching 2D vector cartoon characters",
    "cartoon_style": "2D flat vector cartoon animation background, clean cel-shaded shapes, Studio Ghibli / Kurzgesagt / modern 2D explainer clarity",
    "lighting": "soft diffused ambient daylight, gentle warm key light, no harsh realistic shadows",
    "perspective": "2D side-view or slight 3/4 eye-level camera, clear horizontal floor plane",
    "detail_level": "medium-clean, uncluttered background with clear readable shapes behind foreground characters",
    "character_compatibility": "designed to pair seamlessly with white-skinned 2D vector stickman/chibi characters with bold black outlines",
}

_ANTI_REALISM_NEGATIVE = (
    "photorealistic, realistic photo, 3d render, unreal engine, octane render, blender cycles, "
    "hyperdetailed skin, photographic grain, bokeh depth of field blur, watermark, text, signature, "
    "extra limbs, distorted perspective, cluttered messy background"
)


@dataclass(frozen=True)
class StyleDirection:
    color_palette: str
    outline_style: str
    cartoon_style: str
    lighting: str
    perspective: str
    detail_level: str
    character_compatibility: str

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> "StyleDirection":
        src = raw if isinstance(raw, dict) else {}
        return cls(
            color_palette=str(src.get("color_palette") or DEFAULT_ART_DIRECTION["color_palette"]),
            outline_style=str(src.get("outline_style") or DEFAULT_ART_DIRECTION["outline_style"]),
            cartoon_style=str(src.get("cartoon_style") or DEFAULT_ART_DIRECTION["cartoon_style"]),
            lighting=str(src.get("lighting") or DEFAULT_ART_DIRECTION["lighting"]),
            perspective=str(src.get("perspective") or DEFAULT_ART_DIRECTION["perspective"]),
            detail_level=str(src.get("detail_level") or DEFAULT_ART_DIRECTION["detail_level"]),
            character_compatibility=str(src.get("character_compatibility") or DEFAULT_ART_DIRECTION["character_compatibility"]),
        )

    def build_prompt(
        self,
        base_prompt: str,
        *,
        art_style: str | None = None,
        camera_perspective: str | None = None,
        is_prop: bool = False,
    ) -> str:
        parts = [base_prompt.strip()]
        if art_style:
            parts.append(art_style.strip())
        else:
            parts.append(self.cartoon_style)
        parts.append(self.outline_style)
        parts.append(self.color_palette)
        parts.append(self.lighting)
        if camera_perspective:
            parts.append(camera_perspective.strip())
        else:
            parts.append(self.perspective)
        if is_prop:
            parts.append("isolated single object centered on pure solid white #FFFFFF background, no cast shadow, clean silhouette for cutout")
        else:
            parts.append(self.detail_level)
        return ", ".join(p for p in parts if p)

    def build_negative_prompt(self, extra_negative: str | None = None, *, is_prop: bool = False) -> str:
        parts = [_ANTI_REALISM_NEGATIVE]
        if is_prop:
            parts.append("multiple objects, busy background, floor texture, wall, room, cropped object")
        if extra_negative and extra_negative.strip():
            parts.append(extra_negative.strip())
        return ", ".join(parts)

