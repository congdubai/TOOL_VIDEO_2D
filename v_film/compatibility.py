"""2D / 3D Effect Compatibility Matrix & Strict Validator for style 'film'."""

from __future__ import annotations

from typing import Any

from v_challenge.backgrounds import SUPPORTED_CHALLENGE_BACKGROUNDS
from v_challenge.components import SUPPORTED_CHALLENGE_COMPONENTS
from v_challenge.environments_v4 import SUPPORTED_V4_ENVIRONMENTS

# Authoritative 2D / 3D compatibility table for every Story + Challenge feature in style 'film'
FILM_EFFECT_COMPATIBILITY: dict[str, dict[str, Any]] = {
    "dialogue": {"2d": True, "3d": True, "note": "Khẩu hình theo audio RMS đúng FPS, phụ đề tự động & trộn âm."},
    "motion_graphics": {"2d": True, "3d": True, "note": "blueprint_grid, data_card, callout, compare_bars, timeline..."},
    "effects": {"2d": True, "3d": True, "note": "rain, snow, fog, smoke, steam, clouds, dust, sparkle, sunlight_rays, lens_streak..."},
    "lighting": {"2d": True, "3d": True, "note": "Ánh sáng động / god rays / rim light (v8.lighting_shadow)."},
    "post_processing": {"2d": True, "3d": True, "note": "color_grade, film_grain, vignette, glow, bloom, letterbox."},
    "transition": {"2d": True, "3d": True, "note": "cut, fade, crossfade, slide, zoom_blur..."},
    "audio_effects": {"2d": True, "3d": True, "note": "SFX đồng bộ mốc thời gian qua v8.sfx_engine."},
    "components": {"2d": True, "3d": True, "note": "day_counter, vs_screen, leaderboard, comic_tag, item_cards, wooden_board, ratio_diagram..."},
    "shadows": {"2d": True, "3d": False, "note": "3D tự vẽ bóng đổ sàn theo hướng đèn; không dùng dict shadows 2D."},
    "object_effects": {"2d": True, "3d": False, "note": "Hiệu ứng object_effects 2D chưa hỗ trợ cho mesh 3D."},
    "animations": {"2d": True, "3d": False, "note": "3D dùng camera_3d và move_to trên nhân vật; chưa hỗ trợ track animations[] 2D."},
    "camera_effects": {"2d": True, "3d": False, "note": "3D dùng camera_3d (pan/zoom/yaw/pitch ±20°); không dùng camera_effects 2D."},
    "crowd": {"2d": True, "3d": "island_3d_only", "note": "2D hỗ trợ đám đông chibi ở xa; 3D chỉ hỗ trợ khi setting='island_3d'."},
    "setting_v4": {"2d": True, "3d": False, "note": "Bối cảnh V4 (beach_wide, jungle, cave_interior, campsite, beach_storm...) là 2D/2.5D."},
    "setting_island_3d": {"2d": False, "3d": True, "note": "Bối cảnh island_3d là 3D; đặt space='3d' hoặc để setting='island_3d'."},
}


def check_film_effect_compatibility(
    scene: dict[str, Any],
    spath: str,
    sid: str,
    rep: Any,
    issue_cls: Any,
) -> None:
    """Strictly validate that every effect/component/setting used in a film scene is supported in its 2D/3D space."""
    setting = str(scene.get("setting") or "").strip().lower()
    space = str(scene.get("space", "3d" if setting == "island_3d" else "2d")).strip().lower()

    # 1. Validate Challenge components[]
    for cidx, comp in enumerate(scene.get("components") or []):
        if not isinstance(comp, dict):
            continue
        ct = str(comp.get("type", "")).strip().lower()
        if ct not in SUPPORTED_CHALLENGE_COMPONENTS:
            rep.errors.append(issue_cls(
                "error", sid, None, "components.type", f"{spath}.components[{cidx}].type", ct,
                f"Component Challenge '{ct}' không được hỗ trợ trong cảnh film.",
                f"Chọn trong: {', '.join(SUPPORTED_CHALLENGE_COMPONENTS)}.",
            ))

    # 2. Validate optional Challenge setting
    all_ch_settings = set(SUPPORTED_V4_ENVIRONMENTS) | set(SUPPORTED_CHALLENGE_BACKGROUNDS) | {"island_3d"}
    if setting:
        if setting not in all_ch_settings:
            rep.errors.append(issue_cls(
                "error", sid, None, "setting", f"{spath}.setting", setting,
                f"Bối cảnh setting '{setting}' không tồn tại.",
                f"Chọn trong: {', '.join(sorted(all_ch_settings))}.",
            ))
        elif space == "3d" and setting != "island_3d":
            rep.errors.append(issue_cls(
                "error", sid, None, "setting", f"{spath}.setting", setting,
                f"Bối cảnh 2D/V4 '{setting}' không chạy được với space='3d'.",
                "Đổi space='2d' cho bối cảnh V4 hoặc dùng setting='island_3d' / room_3d cho 3D.",
            ))

    # 3. Validate 3D-incompatible 2D-only features (never silently ignore!)
    if space == "3d":
        for feat_key in ("shadows", "object_effects", "animations", "camera_effects"):
            val = scene.get(feat_key)
            if val:
                note = FILM_EFFECT_COMPATIBILITY[feat_key]["note"]
                rep.errors.append(issue_cls(
                    "error", sid, None, feat_key, f"{spath}.{feat_key}", feat_key,
                    f"Tính năng '{feat_key}' chưa hỗ trợ trong cảnh film 3D ({note}).",
                    "Chuyển cảnh sang space='2d' hoặc bỏ trường này ở cảnh 3D.",
                ))
        if scene.get("crowd") and setting != "island_3d":
            rep.errors.append(issue_cls(
                "error", sid, None, "crowd", f"{spath}.crowd", "crowd",
                "Đám đông 'crowd' trong cảnh 3D chỉ hỗ trợ với setting='island_3d', chưa hỗ trợ trong room_3d.",
                "Dùng space='2d' để ghép đám đông chibi ở xa hoặc đặt setting='island_3d'.",
            ))

