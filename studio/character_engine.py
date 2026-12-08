"""Chibi Character Engine: Type A (Single Sprite), Type B (Multi-State), Type C (Layered Character)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops

import config
from studio.asset_manager import AssetManager

CHIBI_EMOTIONS: tuple[str, ...] = (
    "normal", "happy", "smile", "laugh", "sad", "cry", "angry", "furious",
    "shocked", "scared", "confused", "thinking", "embarrassed", "suspicious",
    "sleepy", "serious", "evil", "proud", "injured", "sitting", "sleeping", "transformed",
)

CHIBI_LAYER_NAMES: tuple[str, ...] = (
    "body", "head", "hair", "hat", "eyes", "eyebrows", "pupils",
    "mouth", "nose", "beard", "left_hand", "right_hand", "accessories", "props",
)


def _chibi_chars_dir() -> Path:
    d = config.ASSETS_DIR / "chibi_characters"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_character_manifest(char_id: str, manifest: dict[str, Any]) -> Path:
    cdir = _chibi_chars_dir() / char_id
    cdir.mkdir(parents=True, exist_ok=True)
    out = cdir / "manifest.json"
    data = {"id": char_id, **manifest}
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def load_character_manifest(char_id: str) -> dict[str, Any] | None:
    p = _chibi_chars_dir() / char_id / "manifest.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return None


def list_character_manifests() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for d in sorted(_chibi_chars_dir().iterdir()):
        mp = d / "manifest.json"
        if d.is_dir() and mp.exists():
            try:
                out.append(json.loads(mp.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                continue
    return out


def _apply_tint(img: Image.Image, tint_hex: str | None) -> Image.Image:
    if not tint_hex or tint_hex.lower() in ("#ffffff", "none", ""):
        return img
    h = tint_hex.lstrip("#")
    if len(h) == 6:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        tint_img = Image.new("RGBA", img.size, (r, g, b, 255))
        return ImageChops.multiply(img, tint_img)
    return img


def _apply_opacity(img: Image.Image, opacity: float) -> Image.Image:
    op = max(0.0, min(1.0, opacity))
    if op >= 0.999:
        return img
    out = img.copy()
    a = out.getchannel("A").point(lambda p: int(p * op))
    out.putalpha(a)
    return out


class ChibiCharacterRenderer:
    """Render nhân vật Chibi từ AssetManager & Manifest (Type A, B, C)."""

    def __init__(self, asset_manager: AssetManager) -> None:
        self.assets = asset_manager

    def resolve_character_spec(self, char_cfg: dict[str, Any]) -> dict[str, Any]:
        asset_id = str(char_cfg.get("asset", char_cfg.get("id", "")))
        manifest = load_character_manifest(asset_id)
        if manifest:
            return manifest
        # Fallback: single sprite hoặc asset trực tiếp từ AssetManager
        return {"id": asset_id, "type": char_cfg.get("type", "single_sprite"), "asset": asset_id}

    def render_character(
        self,
        char_cfg: dict[str, Any],
        *,
        out_h: int,
        emotion: str = "normal",
        facing: str = "right",
        local_t: float = 0.0,
        is_talking: bool = False,
        is_blinking: bool = False,
        layer_overrides: dict[str, dict[str, Any]] | None = None,
    ) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
        """Trả về (PIL.Image RGBA căn tại foot_anchor, dict anchor cục bộ)."""
        spec = self.resolve_character_spec(char_cfg)
        ctype = str(spec.get("type", "single_sprite")).lower()
        target_h = max(48, int(round(float(char_cfg.get("height", 0.55)) * out_h)))
        overrides = layer_overrides or {}

        if ctype in ("single_sprite", "type_a") or ("layers" not in spec and "states" not in spec):
            aid = str(spec.get("asset", char_cfg.get("asset", "")))
            raw = self.assets.load_image_rgba(aid)
            if raw is None:
                raw = Image.new("RGBA", (200, 260), (0, 0, 0, 0))
            scale_x = target_h / max(1, raw.height)
            w_new = max(16, int(round(raw.width * scale_x)))
            img = raw.resize((w_new, target_h), Image.Resampling.LANCZOS)
            if facing == "left":
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            anchors = {
                "foot": (img.width * 0.5, float(img.height)),
                "body": (img.width * 0.5, img.height * 0.65),
                "head": (img.width * 0.5, img.height * 0.30),
                "left_hand": (img.width * 0.25, img.height * 0.62),
                "right_hand": (img.width * 0.78, img.height * 0.62),
            }
            img.info["anchor"] = anchors["foot"]
            return img, anchors

        if ctype in ("multi_state", "type_b") or ("states" in spec and "layers" not in spec):
            states = spec.get("states", {})
            state_entry = states.get(emotion) or states.get("normal") or next(iter(states.values()), {})
            aid = state_entry.get("asset", state_entry) if isinstance(state_entry, dict) else str(state_entry)
            raw = self.assets.load_image_rgba(str(aid))
            if raw is None:
                raw = Image.new("RGBA", (200, 260), (0, 0, 0, 0))
            scale_r = target_h / max(1, raw.height)
            w_new = max(16, int(round(raw.width * scale_r)))
            img = raw.resize((w_new, target_h), Image.Resampling.LANCZOS)
            if facing == "left":
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            ax = float(state_entry.get("anchor_x", 0.5)) * img.width if isinstance(state_entry, dict) else img.width * 0.5
            ay = float(state_entry.get("anchor_y", 1.0)) * img.height if isinstance(state_entry, dict) else float(img.height)
            anchors = {
                "foot": (ax, ay),
                "body": (img.width * 0.5, img.height * 0.65),
                "head": (img.width * 0.5, img.height * 0.30),
                "left_hand": (img.width * 0.25, img.height * 0.62),
                "right_hand": (img.width * 0.78, img.height * 0.62),
            }
            img.info["anchor"] = anchors["foot"]
            return img, anchors

        # Type C: Layered Character với hệ tọa độ cha-con & bàn tay tròn độc lập
        base_w = int(spec.get("canvas_width", 360))
        base_h = int(spec.get("canvas_height", 440))
        s = target_h / max(1, base_h)
        cw = max(64, int(round(base_w * s)))
        ch = max(64, int(round(base_h * s)))
        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

        layers_raw: list[dict[str, Any]] = list(spec.get("layers", []))
        expr_map: dict[str, Any] = spec.get("expressions", {})
        expr_ov: dict[str, Any] = expr_map.get(emotion, {}) if isinstance(expr_map, dict) else {}

        by_name: dict[str, dict[str, Any]] = {str(l.get("name", f"layer_{i}")): dict(l) for i, l in enumerate(layers_raw)}
        world_cache: dict[str, dict[str, Any]] = {}

        def _get_layer_cfg(lname: str) -> dict[str, Any]:
            base = dict(by_name[lname])
            if lname in expr_ov and isinstance(expr_ov[lname], dict):
                base.update(expr_ov[lname])
            if lname in overrides and isinstance(overrides[lname], dict):
                base.update(overrides[lname])
            return base

        def _resolve_tf(lname: str, stack: set[str]) -> dict[str, Any]:
            if lname in world_cache:
                return world_cache[lname]
            if lname in stack:
                return {"x": cw * 0.5, "y": ch * 0.5, "rotation": 0.0, "sx": 1.0, "sy": 1.0, "opacity": 1.0, "visible": True}
            cfg = _get_layer_cfg(lname)
            lx = float(cfg.get("x", 0.0)) * s
            ly = float(cfg.get("y", 0.0)) * s
            rot = float(cfg.get("rotation", 0.0))
            sx = float(cfg.get("scale_x", cfg.get("scale", 1.0)))
            sy = float(cfg.get("scale_y", cfg.get("scale", 1.0)))
            op = float(cfg.get("opacity", 1.0))
            default_vis = False if lname in ("left_hand", "right_hand") else True
            vis = bool(cfg.get("visible", default_vis))

            # Chớp mắt tự nhiên & khẩu hình nói chuyện trên layer eyes/mouth
            if lname == "eyes" and is_blinking:
                sy *= 0.15
            if lname == "mouth" and is_talking:
                talk_pulse = 0.75 + 0.55 * abs(math.sin(2.0 * math.pi * 4.5 * local_t))
                sy *= talk_pulse

            parent = cfg.get("parent")
            if parent and str(parent) in by_name:
                ptf = _resolve_tf(str(parent), stack | {lname})
                prad = math.radians(ptf["rotation"])
                wx = ptf["x"] + (lx * ptf["sx"]) * math.cos(prad) - (ly * ptf["sy"]) * math.sin(prad)
                wy = ptf["y"] + (lx * ptf["sx"]) * math.sin(prad) + (ly * ptf["sy"]) * math.cos(prad)
                res = {
                    "x": wx,
                    "y": wy,
                    "rotation": ptf["rotation"] + rot,
                    "sx": ptf["sx"] * sx,
                    "sy": ptf["sy"] * sy,
                    "opacity": ptf["opacity"] * op,
                    "visible": ptf["visible"] and vis,
                }
            else:
                res = {
                    "x": cw * 0.5 + lx,
                    "y": ch * 0.5 + ly,
                    "rotation": rot,
                    "sx": sx,
                    "sy": sy,
                    "opacity": op,
                    "visible": vis,
                }
            world_cache[lname] = res
            return res

        ordered = sorted(by_name.keys(), key=lambda k: int(_get_layer_cfg(k).get("z_index", 0)))
        anchors: dict[str, tuple[float, float]] = {"foot": (cw * 0.5, float(ch))}

        for lname in ordered:
            cfg = _get_layer_cfg(lname)
            tf = _resolve_tf(lname, set())
            anchors[lname] = (tf["x"], tf["y"])
            if not tf["visible"] or tf["opacity"] <= 0.01:
                continue
            aid = str(cfg.get("sprite", cfg.get("asset", "")))
            if not aid:
                continue
            raw_layer = self.assets.load_image_rgba(aid)
            if raw_layer is None:
                continue
            lw = max(4, int(round(raw_layer.width * s * abs(tf["sx"]))))
            lh = max(4, int(round(raw_layer.height * s * abs(tf["sy"]))))
            patch = raw_layer.resize((lw, lh), Image.Resampling.LANCZOS)
            if cfg.get("flip_x"):
                patch = patch.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            patch = _apply_tint(patch, cfg.get("tint"))
            patch = _apply_opacity(patch, tf["opacity"])
            if abs(tf["rotation"]) > 0.1:
                patch = patch.rotate(-tf["rotation"], resample=Image.Resampling.BICUBIC, expand=True)

            px_anc = float(cfg.get("pivot_x", cfg.get("anchor_x", 0.5)))
            py_anc = float(cfg.get("pivot_y", cfg.get("anchor_y", 0.5)))
            dest_x = int(round(tf["x"] - patch.width * px_anc))
            dest_y = int(round(tf["y"] - patch.height * py_anc))
            canvas.alpha_composite(patch, dest=(dest_x, dest_y))

        if facing == "left":
            canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            anchors = {k: (cw - v[0], v[1]) for k, v in anchors.items()}

        canvas.info["anchor"] = anchors["foot"]
        return canvas, anchors

