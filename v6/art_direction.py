"""Định hướng mỹ thuật cấp Project (Consistent Art Direction) cho V6 Hybrid."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DEFAULT_ART_DIRECTION: dict[str, Any] = {
    "quality_mode": "sharp_line_art",  # "ai_background_quality" | "sharp_line_art"
    "color_palette": "clean flat cel-shaded colors, balanced warm tones",
    "outline_style": "crisp dark ink outlines, consistent line weight",
    "cartoon_style": "clean 2D cartoon animation background, sharp line art, flat cel shading",
    "lighting": "even clear daylight, crisp cel shadows",
    "perspective": "2D eye-level side-3/4 view, flat floor plane",
    "detail_level": "clean uncluttered shapes",
    "character_compatibility": "2D vector cartoon style",
}

_ANTI_REALISM_NEGATIVE = (
    "blurry, blur, soft focus, out of focus, watercolor, painterly, oil painting, smear, smudged, "
    "washed out, low detail, broken lines, sketchy, noisy, jpeg artifacts, artifact blocks, "
    "photorealistic, 3d render, octane render, bokeh, depth of field, text, watermark"
)


@dataclass(frozen=True)
class StyleDirection:
    quality_mode: str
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
            quality_mode=str(src.get("quality_mode") or DEFAULT_ART_DIRECTION["quality_mode"]),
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
        # Giữ prompt gọn dưới 77 token của CLIP để không bị cắt mất từ khóa sắc nét
        style_tag = art_style.strip() if art_style else self.cartoon_style
        persp_tag = camera_perspective.strip() if camera_perspective else self.perspective
        sharp_tag = "crisp ink outlines, sharp edges, flat cel shading, no blur"
        if self.quality_mode == "sharp_line_art":
            sharp_tag = "bold crisp dark ink line art, sharp vector-like edges, clean flat colors, no blur"
        parts = [base_prompt.strip(), style_tag, sharp_tag, persp_tag]
        if is_prop:
            parts.append("single isolated object on pure solid white #FFFFFF background")
        return ", ".join(p for p in parts if p)

    def build_negative_prompt(self, extra_negative: str | None = None, *, is_prop: bool = False) -> str:
        parts = [_ANTI_REALISM_NEGATIVE]
        if is_prop:
            parts.append("multiple objects, busy background, floor texture, wall, room, cropped object")
        if extra_negative and extra_negative.strip():
            parts.append(extra_negative.strip())
        return ", ".join(parts)

