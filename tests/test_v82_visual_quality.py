"""V8.2 Visual Quality & Character Animation Upgrade: TEST 01 - TEST 14."""
from __future__ import annotations

import json
import sys
import time
import unittest
from pathlib import Path

import cairo
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import character
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v5.hands import SUPPORTED_HAND_POSES, draw_vector_hand_v2, resolve_hand_lod
from v5.skeleton import POSE_PRESETS
from v8.color_harmony import COLOR_HARMONY_PRESETS, contrast_ratio, parse_hex_rgb


class TestV82VisualQuality(unittest.TestCase):
    def test_01_hand_system_v3_25_gestures_and_3_lods(self) -> None:
        self.assertGreaterEqual(len(SUPPORTED_HAND_POSES), 25)
        self.assertEqual(resolve_hand_lod(0.55, "relaxed_hand", "auto"), "simple")
        self.assertEqual(resolve_hand_lod(1.0, "relaxed_hand", "auto"), "mitten")
        self.assertEqual(resolve_hand_lod(1.0, "pointing", "auto"), "expressive")

        # Render all 25 gestures on Cairo and verify non-empty (except hidden_hand / hand_in_pocket)
        for gp in SUPPORTED_HAND_POSES:
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 96, 96)
            ctx = cairo.Context(surf)
            draw_vector_hand_v2(ctx, 48.0, 40.0, 1.4, gp)
            arr = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape(96, 96, 4)
            if gp in ("hidden_hand", "hand_in_pocket"):
                self.assertEqual(int(arr[:, :, 3].max()), 0)
            else:
                self.assertGreater(int(arr[:, :, 3].max()), 0, f"Gesture {gp} drew empty pixels")

    def test_02_arm_bending_and_ik_reach_clamping(self) -> None:
        img = character.draw_character(
            char_id="main_character",
            pose="pointing",
            t=0.5,
            scale=1.0,
            ik_targets={"r_hand": (900.0, -400.0)},  # unreachable target must clamp cleanly
        )
        self.assertEqual(img.mode, "RGBA")
        self.assertGreater(int(np.asarray(img)[:, :, 3].max()), 0)

    def test_03_04_sleeping_poses_and_lying_with_phone(self) -> None:
        for p in ("sleeping", "lying", "sleeping_on_side", "sleeping_on_back", "lying_with_phone", "resting_on_bed", "sitting_on_bed", "waking_up", "stretching_in_bed"):
            self.assertIn(p, POSE_PRESETS)
            img = character.draw_character(
                char_id="main_character",
                pose=p,
                t=0.5,
                scale=1.0,
                r_hand_gesture="holding_phone" if p == "lying_with_phone" else "resting_hand",
                limb_visibility={"left_arm": False, "left_leg": False, "right_leg": False} if p == "sleeping" else None,
            )
            self.assertGreater(int(np.asarray(img)[:, :, 3].max()), 0)

    def test_05_06_07_gripping_walking_and_limb_visibility(self) -> None:
        # Walking regression
        w_img = character.draw_character(char_id="main_character", pose="walking", t=0.4, scale=1.0, distance_px=120.0)
        self.assertGreater(int(np.asarray(w_img)[:, :, 3].max()), 0)

        # Limb visibility hides legs cleanly
        full = character.draw_character(char_id="main_character", pose="standing", t=0.0, scale=1.0)
        no_legs = character.draw_character(
            char_id="main_character", pose="standing", t=0.0, scale=1.0,
            limb_visibility={"left_leg": False, "right_leg": False, "left_arm": False, "right_arm": False},
        )
        self.assertLess(int((np.asarray(no_legs)[:, :, 3] > 0).sum()), int((np.asarray(full)[:, :, 3] > 0).sum()))

    def test_08_09_10_11_12_fixed_111s_cards_contrast_and_validator(self) -> None:
        fixed_path = ROOT / "demos" / "Luoi_Nhac_V8_Cinematic_Test_111s_v82_fixed.json"
        self.assertTrue(fixed_path.exists())
        doc = json.loads(fixed_path.read_text(encoding="utf-8"))
        rep = validate_v4_document(doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)

        # Verify Scene 3, 7, 10, 11, 19 cards are NOT empty (icon draws on top of card!)
        for idx, px, py in ((2, 384, 496), (6, 480, 496), (9, 480, 496), (10, 480, 496), (18, 384, 496)):
            sc = doc["scenes"][idx]
            fr = render_v4_scene_frame(doc, sc, None, 1920, 1080, 1.0, 1.0, 0.25, np.random.default_rng(1))
            # Center of card icon must not be uniform empty card color #e9f0e7
            patch = fr[py - 30:py + 30, px - 30:px + 30]
            self.assertGreater(float(patch.std()), 8.0, f"Scene {idx+1} card looks empty!")

        # Verify Color Harmony presets + Contrast helper
        self.assertEqual(len(COLOR_HARMONY_PRESETS), 12)
        self.assertLess(contrast_ratio(parse_hex_rgb("#203d45"), parse_hex_rgb("#172c43")), 2.0)
        self.assertGreater(contrast_ratio(parse_hex_rgb("#f8fafc"), parse_hex_rgb("#172c43")), 10.0)

    def test_13_storyboard_thumbnails_api(self) -> None:
        from fastapi.testclient import TestClient
        import api_server

        doc = json.loads((ROOT / "demos" / "v8_science_explainer_60s.json").read_text(encoding="utf-8"))
        doc["scenes"] = doc["scenes"][:2]
        client = TestClient(api_server.app)
        res = client.post("/api/v8/storyboard/thumbnails", json={"timeline": doc, "width": 320, "height": 180})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["count"], 2)
        self.assertGreater(len(data["thumbnails"][0]["image_base64"]), 100)

    def test_14_performance_regression_and_contact_sheet(self) -> None:
        doc = json.loads((ROOT / "demos" / "Luoi_Nhac_V8_Cinematic_Test_111s_v82_fixed.json").read_text(encoding="utf-8"))
        rng = np.random.default_rng(42)
        thumbs = []
        t0 = time.perf_counter()
        for idx in (0, 2, 3, 6, 11, 18):
            sc = doc["scenes"][idx]
            fr = render_v4_scene_frame(doc, sc, None, 1920, 1080, 1.0, 1.0, 0.3, rng)
            thumbs.append(Image.fromarray(fr, mode="RGB").resize((480, 270), Image.Resampling.BILINEAR))
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 5.0)

        sheet = Image.new("RGB", (480 * 3, 270 * 2), (15, 23, 42))
        for i, im in enumerate(thumbs):
            sheet.paste(im, ((i % 3) * 480, (i // 3) * 270))
        out_sheet = ROOT / "output" / "v82_contact_sheet.png"
        out_sheet.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out_sheet)
        self.assertTrue(out_sheet.exists())


if __name__ == "__main__":
    unittest.main()

