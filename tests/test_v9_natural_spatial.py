"""V9 Natural Character Animation & Spatial Intelligence Regression Tests."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

import character
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v5.skeleton import POSE_PRESETS
from v9.spatial import PROPORTION_TABLE, resolve_surface_attachment

ROOT = Path(__file__).resolve().parent.parent


class TestV9NaturalSpatial(unittest.TestCase):
    def test_v9_walk_moods_carrying_and_acting_poses(self) -> None:
        v9_poses = (
            "slow_walk", "tired_walk", "sad_walk", "confident_walk",
            "walk_with_phone", "walk_with_book", "walk_with_cup", "walk_with_bag",
            "idle_to_walk", "walk_to_idle", "turn_around",
            "using_mouse", "drinking", "reading",
            "worried", "frustrated", "disappointed", "focused",
        )
        for p in v9_poses:
            im = character.draw_character("main_character", p, t=0.4, scale=0.8)
            self.assertGreater(int(np.asarray(im)[:, :, 3].max()), 0, f"Pose {p} rendered empty")
        self.assertIn("using_mouse", POSE_PRESETS)

    def test_v9_surface_attachment_and_proportions(self) -> None:
        objs = [
            {"id": "desk_1", "type": "vector_prop", "prop_kind": "vector_desk", "x": 0.6, "y": 0.85, "scale": 1.0},
            {"id": "laptop_1", "type": "rounded_rect", "width": 0.08, "height": 0.05, "on_surface": "desk_1"},
        ]
        res = resolve_surface_attachment(objs, 1920, 1080, 0.85)
        self.assertEqual(len(res), 2)
        self.assertLess(res[1]["y"], 0.85)
        self.assertGreater(res[1]["z_index"], res[0].get("z_index", 20))
        self.assertIn("desk", PROPORTION_TABLE)
        self.assertIn("keyboard", PROPORTION_TABLE)

    def test_v9_smart_validator_spatial_orientation_and_repetition(self) -> None:
        bad_doc = {
            "schema_version": "9.0",
            "title": "V9 Validator Check",
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 2.0,
                    "background": {"template": "office"},
                    "objects": [
                        {"id": "desk_1", "type": "vector_prop", "prop_kind": "vector_desk", "x": 0.5, "y": 0.85},
                        {"id": "cup_1", "type": "rounded_rect", "on_surface": "missing_table"},
                    ],
                    "characters": [
                        {"id": "main_character", "pose": "typing", "x": 0.72, "facing": "left", "interact_with": "desk_1", "interaction": "use_computer"},
                        {"id": "npc_float", "pose": "standing", "x": 0.2, "y": 0.2},
                    ],
                },
                {"id": "s2", "start": 2.0, "end": 4.0, "background": {"template": "office"}, "characters": [{"id": "main_character", "pose": "idle"}]},
                {"id": "s3", "start": 4.0, "end": 6.0, "background": {"template": "office"}, "characters": [{"id": "main_character", "pose": "idle"}]},
                {"id": "s4", "start": 6.0, "end": 8.0, "background": {"template": "office"}, "characters": [{"id": "main_character", "pose": "idle"}]},
            ],
        }
        rep = validate_v4_document(bad_doc)
        w_fields = {w.field for w in rep.warnings}
        s_fields = {s.field for s in rep.suggestions}
        self.assertIn("spatial.missing_surface_target", w_fields)
        self.assertIn("orientation.wrong_side", w_fields)
        self.assertIn("spatial.floating_character", w_fields)
        self.assertIn("storytelling.scene_repetition", s_fields)

    def test_v9_all_12_demo_jsons_validate_and_render(self) -> None:
        demo_names = (
            "v9_walk_cycle_test.json",
            "v9_running_test.json",
            "v9_typing_test.json",
            "v9_sleeping_test.json",
            "v9_phone_interaction_test.json",
            "v9_book_interaction_test.json",
            "v9_cup_interaction_test.json",
            "v9_ground_contact_test.json",
            "v9_depth_sorting_test.json",
            "v9_proportion_test.json",
            "v9_cinematic_regression_test.json",
            "v9_quality_test_suite_60s.json",
        )
        rng = np.random.default_rng(9)
        for name in demo_names:
            p = ROOT / "demos" / name
            self.assertTrue(p.exists(), f"Missing demo {name}")
            doc = json.loads(p.read_text(encoding="utf-8"))
            rep = validate_v4_document(doc)
            self.assertEqual(len(rep.errors), 0, f"{name} errors: {rep.errors}")
            sc = doc["scenes"][0]
            fr = render_v4_scene_frame(doc, sc, None, 640, 360, 0.5, float(sc["start"]) + 0.5, 0.25, rng)
            self.assertEqual(fr.shape, (360, 640, 3))


if __name__ == "__main__":
    unittest.main()

