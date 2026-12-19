"""Project Memory & Continuity System – Quản lý Character Registry, Shared Asset Registry & Continuity State."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import character


@dataclass
class CharacterRegistryEntry:
    character_id: str
    role: str = "hero"
    shirt_color: str = "#F4B400"
    skin_color: str = "#FFFFFF"
    hair_style: str = "hero_messy"
    clothing_style: str = "tshirt"
    scale: float = 1.0
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SharedAssetEntry:
    asset_id: str
    asset_type: str = "svg"
    description: str = ""
    definition: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_character_registry() -> dict[str, dict[str, Any]]:
    """Khởi tạo Character Registry mặc định với HERO (main_character) và các NPC chuẩn của TOOL_VIDEO_2D."""
    reg: dict[str, dict[str, Any]] = {
        "main_character": CharacterRegistryEntry(
            character_id="main_character",
            role="hero",
            shirt_color="#F4B400",
            skin_color="#FFFFFF",
            hair_style="hero_messy",
            clothing_style="tshirt",
            scale=1.0,
            notes="HERO mặc định áo vàng #F4B400, tóc đen, má hồng, tay tối giản V9.11/V9.13. Không tự ý đổi nhận diện.",
        ).to_dict(),
    }
    try:
        cfgs = character.load_character_configs()
        for cid, cfg in cfgs.items():
            if cid not in reg and isinstance(cfg, dict):
                reg[cid] = {
                    "character_id": cid,
                    "role": str(cfg.get("role", "npc")),
                    "scale": float(cfg.get("height_scale", 1.0)),
                    "notes": str(cfg.get("name", cid)),
                }
    except Exception:  # noqa: BLE001
        pass
    return reg


def extract_continuity_state(segment_json: dict[str, Any]) -> dict[str, Any]:
    """Trích xuất trạng thái kết thúc của một segment JSON để làm đầu vào cho segment kế tiếp."""
    scenes = segment_json.get("scenes") or []
    if not isinstance(scenes, list) or not scenes:
        return {}
    last_sc = scenes[-1] if isinstance(scenes[-1], dict) else {}
    if not last_sc:
        return {}

    poses: dict[str, str] = {}
    positions: dict[str, list[float]] = {}
    expressions: dict[str, str] = {}
    facings: dict[str, str] = {}

    for ch in (last_sc.get("characters") or []):
        if not isinstance(ch, dict):
            continue
        cid = str(ch.get("instance_id") or ch.get("id") or "")
        if not cid:
            continue
        pose = str(ch.get("pose", "idle"))
        seq = ch.get("actions") or ch.get("pose_sequence")
        if isinstance(seq, list) and seq:
            last_kf = max(seq, key=lambda k: float(k.get("t", 0.0)) if isinstance(k, dict) else 0.0)
            if isinstance(last_kf, dict) and last_kf.get("pose"):
                pose = str(last_kf["pose"])
        poses[cid] = pose

        mp = ch.get("motion_path")
        if isinstance(mp, dict) and isinstance(mp.get("to"), (list, tuple)) and len(mp["to"]) >= 2:
            positions[cid] = [float(mp["to"][0]), float(mp["to"][1])]
        elif isinstance(ch.get("x"), (int, float)) and isinstance(ch.get("y"), (int, float)):
            positions[cid] = [float(ch["x"]), float(ch["y"])]

        expressions[cid] = str(ch.get("expression", "neutral"))
        facings[cid] = str(ch.get("facing", "right"))

    active_objects: list[str] = [
        str(o.get("id") or o.get("asset_id") or "")
        for o in (last_sc.get("objects") or [])
        if isinstance(o, dict) and (o.get("id") or o.get("asset_id"))
    ]

    cam_state: dict[str, Any] = {}
    if isinstance(last_sc.get("camera_effects"), dict):
        cam_state = dict(last_sc["camera_effects"])
    elif last_sc.get("camera") is not None:
        cam_state = {"camera": last_sc["camera"]}

    return {
        "last_scene_id": str(last_sc.get("id", "")),
        "character_poses": poses,
        "character_positions": positions,
        "character_expressions": expressions,
        "character_facings": facings,
        "active_objects": active_objects,
        "camera_state": cam_state,
        "background": dict(last_sc.get("background") or {}) if isinstance(last_sc.get("background"), dict) else {},
        "lighting": list(last_sc.get("lighting") or []),
        "effects": list(last_sc.get("effects") or []),
        "reset_continuity": bool(last_sc.get("reset_continuity", False)),
    }

