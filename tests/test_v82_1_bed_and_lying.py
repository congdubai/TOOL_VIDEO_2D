"""V8.2.1 Bed Interaction, Sleeping & Lying With Phone: TEST 01 - TEST 10."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import character
from studio.vector_engine import VectorEngine
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v5.skeleton import _BED_LYING_POSES, POSE_PRESETS


class TestV821BedAndLying(unittest.TestCase):
    def test_01_02_03_04_dedicated_bed_poses_and_horizontal_legs(self) -> None:
        required = (
            "sleeping_on_back", "sleeping_on_side", "lying_on_back", "lying_on_side",
            "lying_with_phone", "lying_with_phone_two_hands", "resting_on_bed",
            "sitting_on_bed", "waking_up", "getting_out_of_bed",
        )
        for p in required:
            self.assertIn(p, POSE_PRESETS)
            if p in _BED_LYING_POSES and p not in ("waking_up", "stretching_in_bed"):
                # Lying legs extend horizontally (+65..+95 deg) rather than standing straight down (0 deg)
                self.assertGreater(POSE_PRESETS[p]["l_leg"], 60.0, f"{p} l_leg must extend along mattress")
                self.assertGreater(POSE_PRESETS[p]["r_leg"], 60.0, f"{p} r_leg must extend along mattress")

    def test_05_06_natural_scrolling_and_left_right_facing(self) -> None:
        for facing in ("front", "left", "right"):
            f0 = character.draw_character("main_character", "lying_with_phone", t=0.0, scale=1.1, facing=facing, r_hand_gesture="holding_phone")
            f1 = character.draw_character("main_character", "lying_with_phone", t=0.35, scale=1.1, facing=facing, r_hand_gesture="holding_phone")
            self.assertGreater(int(np.asarray(f0)[:, :, 3].max()), 0)
            self.assertGreater(int(np.asarray(f1)[:, :, 3].max()), 0)

    def test_07_08_09_smooth_transitions_and_blanket_occlusion(self) -> None:
        for pa, pb in (("sleeping_on_back", "lying_with_phone"), ("sleeping_on_back", "waking_up"), ("waking_up", "sitting_on_bed")):
            mid = character.draw_character("main_character", pb, t=0.5, scale=1.1, prev_pose=pa, pose_blend=0.5)
            self.assertGreater(int(np.asarray(mid)[:, :, 3].max()), 0)

        demo = json.loads((ROOT / "demos" / "v82_1_lying_with_phone_demo.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(demo)
        self.assertEqual(len(rep.errors), 0, rep.errors)
        for sc in demo["scenes"]:
            for lt in (0.1, 1.5, 2.8):
                fr = render_v4_scene_frame(demo, sc, None, 640, 360, lt, lt, lt / 3.0, np.random.default_rng(1))
                self.assertEqual(fr.shape, (360, 640, 3))

    def test_10_render_s01_and_s04_of_111s_fixed_to_mp4(self) -> None:
        doc = json.loads((ROOT / "demos" / "Luoi_Nhac_V8_Cinematic_Test_111s_v82_fixed.json").read_text(encoding="utf-8"))
        s1 = dict(doc["scenes"][0], start=0.0, end=2.0)
        s4 = dict(doc["scenes"][3], start=2.0, end=4.0)
        mini = {**doc, "title": "v82_1_s01_s04_test", "resolution": "640x360", "fps": 12, "scenes": [s1, s4]}
        eng = VectorEngine()
        eng.load_project(mini, ROOT)
        eng.load_assets()
        out_mp4 = eng.export(fps=12, quality="preview")
        self.assertTrue(Path(out_mp4).exists())
        self.assertGreater(Path(out_mp4).stat().st_size, 10_000)


if __name__ == "__main__":
    unittest.main()

