"""Kiểm thử Chibi Engine V2: Character Package Manager, Smart Sprite Sheet Slicer & 20 Smart Animations."""

from __future__ import annotations

import io
import shutil
import unittest

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

import api_server
import config
from studio.asset_manager import AssetManager
from studio.character_package import (
    export_character_package_zip,
    get_character_package,
    import_character_package_zip,
    list_character_packages,
    save_sliced_sprites_to_package,
)
from studio.chibi_engine import ChibiEngine
from studio.sprite_slicer import (
    crop_and_normalize_sprite,
    detect_transparent_regions,
    grid_slice_boxes,
)


class TestChibiV2PackageAndSlicer(unittest.TestCase):
    def test_smart_sprite_sheet_slicer_auto_and_grid_and_package(self) -> None:
        sheet = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
        dr = ImageDraw.Draw(sheet)
        dr.ellipse([20, 20, 120, 120], fill=(255, 220, 180, 255), outline=(20, 20, 20, 255), width=3)
        dr.rectangle([200, 30, 320, 170], fill=(90, 150, 220, 255), outline=(20, 20, 20, 255), width=3)

        boxes = detect_transparent_regions(sheet, padding_px=6)
        self.assertEqual(len(boxes), 2)
        gboxes = grid_slice_boxes(400, 200, rows=1, cols=2)
        self.assertEqual(len(gboxes), 2)

        c0 = crop_and_normalize_sprite(sheet, boxes[0], padding_px=6, target_max_dim=96)
        c1 = crop_and_normalize_sprite(sheet, boxes[1], padding_px=6, target_max_dim=120)
        self.assertLessEqual(max(c0.size), 96)
        self.assertLessEqual(max(c1.size), 120)

        cid = "_test_chibi_v2_pkg"
        cdir = config.ASSETS_DIR / "chibi_characters" / cid
        try:
            res = save_sliced_sprites_to_package(
                cid,
                [("parts", "head", c0), ("parts", "body", c1), ("parts", "floating_hand", Image.new("RGBA", (32, 32), (255, 255, 255, 255)))],
            )
            self.assertEqual(len(res["saved"]), 3)
            layers = {l["name"]: l for l in res["manifest"]["layers"]}
            self.assertFalse(layers["floating_hand"]["visible"])
            self.assertTrue(layers["head"]["visible"])

            pkgs = [p["char_id"] for p in list_character_packages()]
            self.assertIn(cid, pkgs)
            detail = get_character_package(cid)
            self.assertIn("head", detail["parts"])

            zbytes = export_character_package_zip(cid)
            self.assertGreater(len(zbytes), 100)
            imp_id = "_test_chibi_v2_imp"
            imp_dir = config.ASSETS_DIR / "chibi_characters" / imp_id
            try:
                imp = import_character_package_zip(imp_id, zbytes)
                self.assertEqual(imp["char_id"], imp_id)
            finally:
                shutil.rmtree(imp_dir, ignore_errors=True)
        finally:
            shutil.rmtree(cdir, ignore_errors=True)

    def test_chibi_v2_all_20_smart_actions_and_limbless_rules(self) -> None:
        eng = ChibiEngine(AssetManager())
        cid = "_test_chibi_v2_20act"
        cdir = config.ASSETS_DIR / "chibi_characters" / cid
        save_sliced_sprites_to_package(
            cid,
            [("parts", "body", Image.new("RGBA", (64, 64), (100, 140, 220, 255)))],
        )
        try:
            actions = [
                "idle", "walk", "run", "talk", "blink", "laugh", "cry", "angry",
                "shocked", "confused", "bow", "sleep", "jump", "fall",
                "hold_item", "give_item", "receive_item", "drop_item", "magic", "teleport",
            ]
            timeline = []
            for idx, act in enumerate(actions):
                ev = {"time": idx * 0.5, "target": "c1", "action": act, "duration": 0.45}
                if act in ("walk", "run", "teleport"):
                    ev["to"] = [0.6, 0.78]
                timeline.append(ev)

            proj = {
                "engine": "chibi",
                "schema_version": "1.0",
                "project": {"title": "Chibi V2 20 Actions", "width": 640, "height": 360, "fps": 15},
                "scenes": [{
                    "id": "sc1",
                    "duration": 10.0,
                    "characters": [{"id": "c1", "asset": cid, "x": 0.3, "y": 0.78}],
                    "timeline": timeline,
                }],
            }
            rep = eng.validate(proj)
            self.assertTrue(rep.ok, rep.summary_text())
            for idx, act in enumerate(actions):
                st = eng._evaluate_timeline_for_target(
                    proj["scenes"][0]["timeline"],
                    "c1",
                    idx * 0.5 + 0.2,
                    dict(proj["scenes"][0]["characters"][0]),
                )
                if act in ("hold_item", "give_item", "receive_item"):
                    self.assertTrue(st["layer_overrides"].get("right_hand", {}).get("visible", False), act)
                elif act in ("idle", "walk", "drop_item"):
                    self.assertFalse(st["layer_overrides"].get("right_hand", {}).get("visible", False), act)
        finally:
            shutil.rmtree(cdir, ignore_errors=True)

    def test_chibi_v2_api_endpoints(self) -> None:
        client = TestClient(api_server.app)
        r = client.get("/api/chibi/packages")
        self.assertEqual(r.status_code, 200)
        self.assertIn("packages", r.json())

        buf = io.BytesIO()
        im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse([20, 20, 100, 100], fill=(255, 100, 100, 255))
        im.save(buf, format="PNG")
        buf.seek(0)
        rs = client.post("/api/chibi/slicer/detect", files={"file": ("sheet.png", buf, "image/png")}, data={"mode": "auto", "padding_px": "4"})
        self.assertEqual(rs.status_code, 200)
        self.assertGreaterEqual(len(rs.json()["crops"]), 1)


if __name__ == "__main__":
    unittest.main()

