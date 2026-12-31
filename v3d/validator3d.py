"""Strict validator for scenes with space='3d' — reports unsupported 3D objects, poses, effects, and camera angles."""

from __future__ import annotations

from typing import Any

from v3d.camera3d import MAX_CAMERA_ANGLE_DEG, MAX_CAMERA_PITCH_DEG, SUPPORTED_CAMERA_3D_PRESETS
from v3d.scene3d import (
    SUPPORTED_3D_EFFECTS,
    SUPPORTED_3D_INTERACTIONS,
    SUPPORTED_3D_OBJECT_TYPES,
    SUPPORTED_3D_POSES,
)


def validate_3d_scene(scene: dict[str, Any], spath: str, sid: str, rep: Any, issue_cls: Any) -> None:
    """Validate a single scene with space='3d'. Appends errors to rep.errors for anything unsupported."""
    # 1. Camera yaw/pitch bounds (±20 deg) & preset check
    cam_cfg = scene.get("camera_3d") if isinstance(scene.get("camera_3d"), dict) else (scene.get("camera") if isinstance(scene.get("camera"), dict) else None)
    if isinstance(cam_cfg, dict):
        preset = cam_cfg.get("preset") or cam_cfg.get("shot")
        if preset is not None and str(preset).strip().lower() not in SUPPORTED_CAMERA_3D_PRESETS:
            rep.errors.append(issue_cls(
                "error", sid, None, "camera_3d.preset", f"{spath}.camera_3d.preset", preset,
                f"Preset góc máy 3D '{preset}' chưa được hỗ trợ.",
                f"Dùng một trong các preset: {', '.join(SUPPORTED_CAMERA_3D_PRESETS)}.",
            ))
        for k in ("yaw", "yaw_start", "yaw_end", "pitch", "pitch_start", "pitch_end"):
            if k in cam_cfg:
                val = float(cam_cfg[k])
                lim = MAX_CAMERA_PITCH_DEG if k.startswith("pitch") else MAX_CAMERA_ANGLE_DEG
                if abs(val) > lim:
                    rep.errors.append(issue_cls(
                        "error", sid, None, f"camera_3d.{k}", f"{spath}.camera_3d.{k}", val,
                        f"Góc xoay camera 3D '{k}'={val}° vượt quá giới hạn cho phép ±{lim}°.",
                        f"Đặt giá trị trong khoảng [-{lim}, {lim}].",
                    ))

    # 2. Objects must be supported 3D types
    valid_3d_ids: set[str] = set()
    for list_key in ("objects_3d", "objects"):
        objs = scene.get(list_key)
        if not isinstance(objs, list):
            continue
        for oidx, o in enumerate(objs):
            if not isinstance(o, dict):
                continue
            oid = str(o.get("id", f"obj_{oidx}"))
            if o.get("id"):
                valid_3d_ids.add(str(o["id"]))
            otype = str(o.get("type", "")).strip().lower()
            if otype not in SUPPORTED_3D_OBJECT_TYPES:
                rep.errors.append(issue_cls(
                    "error", sid, oid, "type", f"{spath}.{list_key}[{oidx}].type", otype,
                    f"Đồ vật 3D loại '{otype}' chưa được hỗ trợ trong cảnh space='3d'.",
                    f"Dùng một trong các loại 3D hỗ trợ: {', '.join(SUPPORTED_3D_OBJECT_TYPES)}.",
                ))

    # 3. Character poses & interactions must be supported in 3D space
    for cidx, ch in enumerate(scene.get("characters", []) or []):
        if not isinstance(ch, dict):
            continue
        cid = str(ch.get("id", f"char_{cidx}"))
        pose = str(ch.get("pose", "idle")).strip().lower()
        if pose not in SUPPORTED_3D_POSES:
            rep.errors.append(issue_cls(
                "error", sid, cid, "pose", f"{spath}.characters[{cidx}].pose", pose,
                f"Pose '{pose}' chưa được hỗ trợ trong cảnh space='3d'.",
                "Dùng pose 3D hỗ trợ (standing, walking, sitting, typing, sofa_relax, sofa_phone, holding_phone, holding_cup...).",
            ))
        inter = str(ch.get("interaction") or "").strip().lower()
        if inter:
            if inter not in SUPPORTED_3D_INTERACTIONS:
                rep.errors.append(issue_cls(
                    "error", sid, cid, "interaction", f"{spath}.characters[{cidx}].interaction", inter,
                    f"Tương tác '{inter}' chưa được hỗ trợ trong không gian 3D.",
                    f"Dùng một trong các tương tác 3D hỗ trợ: {', '.join(SUPPORTED_3D_INTERACTIONS)}.",
                ))
            elif inter in ("sit_at_desk", "use_computer", "sit_on_chair", "sit_on_sofa"):
                iw = str(ch.get("interact_with") or "")
                if not iw or iw not in valid_3d_ids:
                    rep.errors.append(issue_cls(
                        "error", sid, cid, "interact_with", f"{spath}.characters[{cidx}].interact_with", iw,
                        f"Tương tác '{inter}' cần interact_with trỏ tới id nội thất 3D hợp lệ trong objects_3d.",
                        "Khai báo desk_3d / chair_3d / sofa_3d trong objects_3d và đặt interact_with đúng id.",
                    ))

    # 4. Effects must be supported in 3D space
    for eidx, ef in enumerate(scene.get("effects", []) or []):
        if not isinstance(ef, dict):
            continue
        etype = str(ef.get("type", "")).strip().lower()
        if etype not in SUPPORTED_3D_EFFECTS:
            rep.errors.append(issue_cls(
                "error", sid, None, "effects.type", f"{spath}.effects[{eidx}].type", etype,
                f"Hiệu ứng '{etype}' chưa được hỗ trợ trong cảnh space='3d'.",
                f"Dùng một trong các hiệu ứng hỗ trợ: {', '.join(SUPPORTED_3D_EFFECTS)}.",
            ))

