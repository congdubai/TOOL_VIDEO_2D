"""Kiểm thử Dynamic Code-Defined Character System: 6 nhân vật tự định nghĩa bằng JSON/SVG/Bezier."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

import character
from v4.schema_v4 import validate_v4_document
from v4.scene_graph import render_v4_scene_frame

_DEMO_PATH = Path(__file__).resolve().parent.parent / "demos" / "dynamic_characters_6_demo.json"


class TestDynamicCharacterSystem(unittest.TestCase):
    def test_six_json_characters_validate_and_render_all_required_poses(self):
        doc = json.loads(_DEMO_PATH.read_text(encoding="utf-8"))
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

        defs = doc["character_definitions"]
        self.assertGreaterEqual(len(defs), 6)

        required_poses = ("standing", "walking", "running", "sitting", "pointing", "hand_waving")
        rendered_standing: dict[str, np.ndarray] = {}

        for cid, design in defs.items():
            for pose in required_poses:
                img = character.draw_character(
                    char_id=cid,
                    design=design,
                    pose=pose,
                    expression="happy",
                    t=0.35,
                    scale=1.1,
                    facing="right",
                )
                self.assertGreater(img.width, 100)
                self.assertGreater(img.height, 100)
                joints = img.info.get("joints_local", {})
                for k in ("foot", "head", "l_hand", "r_hand"):
                    self.assertIn(k, joints, f"{cid}.{pose} missing joint {k}")
                if pose == "standing":
                    rendered_standing[cid] = np.asarray(img)

            # Static không rung giữa các frame
            s0 = np.asarray(character.draw_character(char_id=cid, design=design, pose="static", t=0.0, scale=1.1))
            s1 = np.asarray(character.draw_character(char_id=cid, design=design, pose="static", t=4.7, scale=1.1))
            self.assertTrue(np.array_equal(s0, s1), f"{cid} static jitter detected")

        # 6 nhân vật phải khác biệt nhau và khác HERO
        hero_arr = np.asarray(character.draw_character(char_id="main_character", pose="standing", t=0.35, scale=1.1))
        cids = list(rendered_standing.keys())
        for i, c1 in enumerate(cids):
            self.assertFalse(np.array_equal(rendered_standing[c1], hero_arr), f"{c1} matches HERO")
            for c2 in cids[i + 1 :]:
                self.assertFalse(np.array_equal(rendered_standing[c1], rendered_standing[c2]), f"{c1} == {c2}")

    def test_scene_graph_renders_all_scenes_with_dynamic_characters(self):
        doc = json.loads(_DEMO_PATH.read_text(encoding="utf-8"))
        rng = np.random.default_rng(7)
        for sc in doc["scenes"]:
            frame = render_v4_scene_frame(doc, sc, None, 1280, 720, 0.5, sc["start"] + 0.5, 0.25, rng)
            self.assertEqual(frame.shape, (720, 1280, 3))


if __name__ == "__main__":
    unittest.main()

