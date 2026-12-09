"""Asset Catalog Export – Xuất toàn bộ tài nguyên Vector + Chibi thành JSON chuẩn cho AI viết kịch bản."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import config
import scene_builder
from timeline import _get_valid_poses
from studio.asset_manager import AssetManager
from studio.character_engine import CHIBI_EMOTIONS, CHIBI_LAYER_NAMES, list_character_manifests
from v5.npc_rig import NPC_PRESETS

CHIBI_ACTIONS: tuple[str, ...] = (
    # Basic
    "idle", "breathe", "move", "walk", "run", "enter", "exit", "bounce", "jump",
    "shake", "tremble", "tilt", "rotate", "fall", "recover", "sit", "sleep", "wake_up", "bow",
    # Head & face
    "nod", "shake_head", "head_tilt", "look_left", "look_right", "look_up", "look_down",
    "blink", "talk", "laugh", "cry", "angry", "shocked", "confused", "gasp", "set_emotion",
    # Hand
    "hand_raise", "hand_lower", "hand_move", "hand_wave", "hands_clasp",
    "hand_to_chin", "hand_to_mouth", "hand_to_eye", "hand_to_head", "hand_reach",
    "hand_hide", "hand_show", "hold_item", "give_item", "receive_item", "use_item", "drop_item", "throw_item",
    # Special
    "surprise", "panic", "faint", "disappear", "appear", "transform",
    "teleport", "magic", "magic_cast", "float", "glow", "recoil", "dodge",
)


def build_asset_catalog(asset_manager: AssetManager | None = None) -> dict[str, Any]:
    am = asset_manager or AssetManager()
    chibi_chars = []
    for m in list_character_manifests():
        chibi_chars.append({
            "id": m.get("id"),
            "name": m.get("name", m.get("id")),
            "description": m.get("description", ""),
            "type": m.get("type", "layered"),
            "supported_emotions": list(m.get("expressions", {}).keys()) or list(m.get("states", {}).keys()) or list(CHIBI_EMOTIONS),
            "controllable_layers": [l.get("name") for l in m.get("layers", []) if l.get("name")] or list(CHIBI_LAYER_NAMES),
            "attach_points": ["left_hand", "right_hand", "head", "body", "foot"],
        })

    # Thêm các asset đơn lẻ thuộc nhóm characters nếu chưa có manifest riêng
    manifest_ids = {c["id"] for c in chibi_chars}
    for a in am.list_assets(category="characters"):
        if a["id"] not in manifest_ids:
            chibi_chars.append({
                "id": a["id"],
                "name": a.get("name", a["id"]),
                "description": f"Single sprite ({a.get('width', 0)}x{a.get('height', 0)})",
                "type": "single_sprite",
                "supported_emotions": ["normal"],
                "controllable_layers": ["body", "left_hand", "right_hand", "head"],
                "attach_points": ["left_hand", "right_hand", "head", "body", "foot"],
            })

    vector_chars = [
        {"id": "main_character", "name": "HERO (Main Character)", "type": "vector_rig", "supported_poses": sorted(_get_valid_poses())},
    ] + [
        {"id": nid, "name": nid, "type": "vector_npc", "appearance": cfg}
        for nid, cfg in NPC_PRESETS.items()
    ]

    return {
        "catalog_version": "1.0",
        "engines": ["vector", "chibi"],
        "chibi": {
            "characters": chibi_chars,
            "backgrounds": [{"id": a["id"], "name": a.get("name"), "kind": a.get("kind"), "width": a.get("width"), "height": a.get("height")} for a in am.list_assets(category="backgrounds")],
            "foregrounds": [{"id": a["id"], "name": a.get("name"), "kind": a.get("kind")} for a in am.list_assets(category="foregrounds")],
            "props": [{"id": a["id"], "name": a.get("name"), "kind": a.get("kind")} for a in am.list_assets(category="props")],
            "effects": [{"id": a["id"], "name": a.get("name"), "kind": a.get("kind"), "frame_count": a.get("frame_count", 1)} for a in am.list_assets(category="effects")],
            "audio": [{"id": a["id"], "name": a.get("name"), "duration": a.get("duration", 0.0)} for a in am.list_assets(category="audio")],
            "fonts": [{"id": a["id"], "name": a.get("name")} for a in am.list_assets(category="fonts")],
            "emotions": list(CHIBI_EMOTIONS),
            "actions": list(CHIBI_ACTIONS),
            "easings": ["linear", "ease_in", "ease_out", "ease_in_out", "cubic", "quad", "back", "bounce", "elastic", "step", "bezier"],
        },
        "vector": {
            "characters": vector_chars,
            "templates": list(getattr(scene_builder, "SCENE_TEMPLATES", ())),
        },
        "ai_rules": {
            "strict_assets": "Không tự bịa asset ID chưa có trong catalog; nếu thiếu hãy trả về danh sách `missing_assets`.",
            "coordinates": "Normalized [0.0..1.0] (gốc trên-trái, y=0.88 là mặt đất).",
        },
    }


def export_asset_catalog_file(out_path: Path | None = None, asset_manager: AssetManager | None = None) -> Path:
    target = out_path or (config.OUTPUT_DIR / "asset_catalog.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = build_asset_catalog(asset_manager)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return target
