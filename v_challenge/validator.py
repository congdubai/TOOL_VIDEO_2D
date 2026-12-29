"""Validator for Challenge-style scenes ('style': 'challenge')."""

from __future__ import annotations

from typing import Any

from v_challenge.backgrounds import SUPPORTED_CHALLENGE_BACKGROUNDS
from v_challenge.chibi_crowd import SUPPORTED_CHIBI_EXPRESSIONS, SUPPORTED_CHIBI_HAIR
from v_challenge.components import SUPPORTED_CHALLENGE_COMPONENTS
from v_challenge.environments_v4 import SUPPORTED_V4_ENVIRONMENTS


def validate_challenge_scene(scene: dict[str, Any], spath: str, sid: str, rep: Any, issue_cls: Any) -> None:
    """Validate setting, crowd, chibis, and components in a Challenge-style scene."""
    setting = str(scene.get("setting") or (scene.get("background") or {}).get("template") or "beach").strip().lower()
    valid_settings = SUPPORTED_CHALLENGE_BACKGROUNDS + ("island_3d",) + SUPPORTED_V4_ENVIRONMENTS
    if setting not in valid_settings:
        rep.errors.append(issue_cls(
            "error", sid, None, "setting", f"{spath}.setting", setting,
            f"Bối cảnh Challenge '{setting}' chưa được hỗ trợ.",
            f"Chọn trong: {', '.join(valid_settings)}.",
        ))

    for idx, ch in enumerate(list(scene.get("chibis") or []) + list(scene.get("characters") or [])):
        if not isinstance(ch, dict):
            continue
        hs = str(ch.get("hair_style", "spiky")).strip().lower()
        if hs not in SUPPORTED_CHIBI_HAIR:
            rep.errors.append(issue_cls(
                "error", sid, str(ch.get("id", f"chibi_{idx}")), "hair_style", f"{spath}.chibis[{idx}].hair_style", hs,
                f"Kiểu tóc chibi '{hs}' chưa hỗ trợ.",
                f"Chọn trong: {', '.join(SUPPORTED_CHIBI_HAIR)}.",
            ))
        ex = str(ch.get("expression", "happy")).strip().lower()
        if ex not in SUPPORTED_CHIBI_EXPRESSIONS:
            rep.errors.append(issue_cls(
                "error", sid, str(ch.get("id", f"chibi_{idx}")), "expression", f"{spath}.chibis[{idx}].expression", ex,
                f"Biểu cảm chibi '{ex}' chưa hỗ trợ.",
                f"Chọn trong: {', '.join(SUPPORTED_CHIBI_EXPRESSIONS)}.",
            ))

    for cidx, comp in enumerate(scene.get("components") or []):
        if not isinstance(comp, dict):
            continue
        ct = str(comp.get("type", "")).strip().lower()
        if ct not in SUPPORTED_CHALLENGE_COMPONENTS:
            rep.errors.append(issue_cls(
                "error", sid, None, "components.type", f"{spath}.components[{cidx}].type", ct,
                f"Thành phần Challenge '{ct}' chưa hỗ trợ.",
                f"Chọn trong: {', '.join(SUPPORTED_CHALLENGE_COMPONENTS)}.",
            ))

