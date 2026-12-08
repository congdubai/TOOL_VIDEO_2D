"""Sinh tài nguyên placeholder PNG/WAV bên ngoài cho demo Chibi 60s (có thể thay thế hoàn toàn bằng file thật)."""

from __future__ import annotations

import math
import wave
import struct
from pathlib import Path

from PIL import Image, ImageDraw

import config
from studio.asset_manager import AssetManager
from studio.character_engine import save_character_manifest


def ensure_chibi_demo_assets(am: AssetManager | None = None) -> AssetManager:
    mgr = am or AssetManager()
    tmp = config.CACHE_DIR / "chibi_demo_raw"
    tmp.mkdir(parents=True, exist_ok=True)

    def _save_png(name: str, w: int, h: int, fn, category: str, asset_id: str) -> None:
        if mgr.resolve_path(asset_id) is not None:
            return
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        fn(ImageDraw.Draw(im), w, h)
        p = tmp / f"{name}.png"
        im.save(p, format="PNG")
        mgr.import_file(p, category=category, asset_id=asset_id, name=name)

    # 1. Background: Temple Courtyard (1920x1080)
    def _bg_temple(d: ImageDraw.ImageDraw, w: int, h: int) -> None:
        d.rectangle([0, 0, w, int(h * 0.65)], fill=(214, 232, 245, 255))
        d.rectangle([0, int(h * 0.65), w, h], fill=(198, 178, 146, 255))
        # Mái chùa cổ
        d.polygon([(w * 0.25, h * 0.42), (w * 0.5, h * 0.22), (w * 0.75, h * 0.42)], fill=(153, 52, 42, 255), outline=(40, 25, 20, 255))
        d.rectangle([int(w * 0.32), int(h * 0.42), int(w * 0.68), int(h * 0.68)], fill=(235, 215, 185, 255), outline=(60, 40, 30, 255), width=4)
        d.rectangle([int(w * 0.46), int(h * 0.48), int(w * 0.54), int(h * 0.68)], fill=(115, 72, 42, 255))

    _save_png("temple_courtyard", 1920, 1080, _bg_temple, "backgrounds", "temple_courtyard")

    # 2. Chibi layered parts (Monk & Villager)
    _save_png("monk_body", 140, 150, lambda d, w, h: d.polygon([(35, 10), (105, 10), (125, 140), (15, 140)], fill=(217, 119, 6, 255), outline=(25, 25, 25, 255)), "characters", "monk_body")
    _save_png("villager_body", 140, 150, lambda d, w, h: d.polygon([(35, 10), (105, 10), (120, 140), (20, 140)], fill=(37, 99, 235, 255), outline=(25, 25, 25, 255)), "characters", "villager_body")
    _save_png("chibi_head", 170, 160, lambda d, w, h: (d.ellipse([8, 8, 162, 152], fill=(255, 245, 235, 255), outline=(25, 25, 25, 255), width=4), d.ellipse([24, 92, 52, 110], fill=(245, 177, 188, 210)), d.ellipse([118, 92, 146, 110], fill=(245, 177, 188, 210))), "characters", "chibi_head")
    _save_png("chibi_eyes_normal", 110, 36, lambda d, w, h: (d.ellipse([10, 4, 34, 30], fill=(20, 22, 28, 255)), d.ellipse([76, 4, 100, 30], fill=(20, 22, 28, 255))), "characters", "chibi_eyes_normal")
    _save_png("chibi_eyes_shocked", 110, 42, lambda d, w, h: (d.ellipse([6, 2, 40, 38], fill=(255, 255, 255, 255), outline=(20, 22, 28, 255), width=3), d.ellipse([70, 2, 104, 38], fill=(255, 255, 255, 255), outline=(20, 22, 28, 255), width=3), d.ellipse([19, 16, 27, 24], fill=(20, 22, 28, 255)), d.ellipse([83, 16, 91, 24], fill=(20, 22, 28, 255))), "characters", "chibi_eyes_shocked")
    _save_png("chibi_mouth_smile", 50, 26, lambda d, w, h: d.arc([6, 2, 44, 22], 10, 170, fill=(20, 22, 28, 255), width=4), "characters", "chibi_mouth_smile")
    _save_png("chibi_mouth_open", 40, 34, lambda d, w, h: d.ellipse([6, 4, 34, 30], fill=(120, 30, 30, 255), outline=(20, 22, 28, 255), width=3), "characters", "chibi_mouth_open")
    _save_png("chibi_round_hand", 38, 38, lambda d, w, h: d.ellipse([3, 3, 35, 35], fill=(255, 245, 235, 255), outline=(25, 25, 25, 255), width=3), "characters", "chibi_round_hand")

    # 3. Prop: Ancient Book
    _save_png("ancient_book", 90, 70, lambda d, w, h: (d.rectangle([6, 8, 84, 62], fill=(217, 160, 91, 255), outline=(30, 20, 15, 255), width=3), d.line([45, 10, 45, 60], fill=(80, 50, 30, 255), width=3)), "props", "ancient_book")

    # 4. Effects (Fire, Smoke, Magic Aura)
    _save_png("fire_fx", 180, 180, lambda d, w, h: (d.ellipse([30, 30, 150, 170], fill=(249, 115, 22, 200)), d.ellipse([55, 60, 125, 165], fill=(250, 204, 21, 220))), "effects", "fire_fx")
    _save_png("smoke_fx", 200, 160, lambda d, w, h: (d.ellipse([20, 30, 120, 130], fill=(148, 163, 184, 140)), d.ellipse([70, 20, 180, 120], fill=(203, 213, 225, 130))), "effects", "smoke_fx")
    _save_png("magic_aura_fx", 260, 260, lambda d, w, h: (d.ellipse([15, 15, 245, 245], outline=(56, 189, 248, 210), width=10), d.ellipse([45, 45, 215, 215], outline=(168, 85, 247, 190), width=6)), "effects", "magic_aura_fx")

    # 5. Audio BGM placeholder (soft chime wav)
    if mgr.resolve_path("chibi_bgm") is None:
        wav_p = tmp / "chibi_bgm.wav"
        sr = 22050
        with wave.open(str(wav_p), "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            frames = bytearray()
            for i in range(sr * 6):
                val = int(2800 * math.sin(2 * math.pi * 330 * i / sr) * math.exp(-0.35 * (i / sr)))
                frames.extend(struct.pack("<h", val))
            wf.writeframes(bytes(frames))
        mgr.import_file(wav_p, category="audio", asset_id="chibi_bgm", name="Chibi BGM")

    # 6. Save Character Manifests (Type C Layered)
    for cid, body_aid in (("chibi_monk", "monk_body"), ("chibi_villager", "villager_body")):
        save_character_manifest(cid, {
            "name": cid,
            "type": "layered",
            "canvas_width": 320,
            "canvas_height": 380,
            "layers": [
                {"name": "body", "sprite": body_aid, "x": 0, "y": 80, "z_index": 5, "parent": None, "anchor_x": 0.5, "anchor_y": 0.5},
                {"name": "head", "sprite": "chibi_head", "x": 0, "y": -95, "z_index": 10, "parent": "body", "anchor_x": 0.5, "anchor_y": 0.5},
                {"name": "eyes", "sprite": "chibi_eyes_normal", "x": 0, "y": -5, "z_index": 12, "parent": "head", "anchor_x": 0.5, "anchor_y": 0.5},
                {"name": "mouth", "sprite": "chibi_mouth_smile", "x": 0, "y": 32, "z_index": 13, "parent": "head", "anchor_x": 0.5, "anchor_y": 0.5},
                {"name": "left_hand", "sprite": "chibi_round_hand", "x": -62, "y": 10, "z_index": 14, "parent": "body", "anchor_x": 0.5, "anchor_y": 0.5, "visible": False},
                {"name": "right_hand", "sprite": "chibi_round_hand", "x": 62, "y": 10, "z_index": 14, "parent": "body", "anchor_x": 0.5, "anchor_y": 0.5, "visible": False},
            ],
            "expressions": {
                "normal": {"eyes": {"sprite": "chibi_eyes_normal"}, "mouth": {"sprite": "chibi_mouth_smile"}},
                "shocked": {"eyes": {"sprite": "chibi_eyes_shocked"}, "mouth": {"sprite": "chibi_mouth_open"}},
                "happy": {"eyes": {"sprite": "chibi_eyes_normal"}, "mouth": {"sprite": "chibi_mouth_smile"}},
                "sad": {"eyes": {"sprite": "chibi_eyes_normal"}, "mouth": {"sprite": "chibi_mouth_open"}},
            },
        })
    return mgr

