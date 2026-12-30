"""Unit tests for Film Stage 5: Reusable Sets (set_id), Spots, 3D Props & Validation."""

from __future__ import annotations

import unittest
import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v_film.sets import SUPPORTED_FILM_SETS, expand_film_set, get_set_spots


class TestFilmStage5Sets(unittest.TestCase):
    def test_all_7_sets_supported_and_have_matching_2d_3d_spots(self) -> None:
        expected = {"bedroom", "living_room", "cafe", "office", "street", "park", "supermarket"}
        self.assertEqual(set(SUPPORTED_FILM_SETS), expected)
        for sid in SUPPORTED_FILM_SETS:
            sp2 = set(get_set_spots(sid, "2d").keys())
            sp3 = set(get_set_spots(sid, "3d").keys())
            self.assertTrue(len(sp2) >= 4, f"Set {sid} should have >=4 spots")
            self.assertEqual(sp2, sp3, f"Set {sid} 2D and 3D spot names must match")

    def test_expand_film_set_resolves_spots_and_preserves_overrides(self) -> None:
        sc = {
            "id": "s1",
            "style": "film",
            "space": "2d",
            "set_id": "cafe",
            "start": 0.0,
            "end": 3.0,
            "characters": [
                {"id": "main_character", "spot": "chair_left", "look_at": "npc_gf"},
                {"id": "npc_gf", "spot": "chair_right", "expression": "sad", "pose": "sitting"},
            ],
        }
        exp = expand_film_set(sc)
        self.assertIsNot(exp, sc)
        self.assertEqual(exp["background"]["template"], "cafe")
        self.assertTrue(any(o.get("id") == "set_table" for o in exp["objects"]))
        c0, c1 = exp["characters"][0], exp["characters"][1]
        self.assertEqual(c0["interact_with"], "set_chair_left")
        self.assertEqual(c0["interaction"], "sit_on_chair")
        self.assertEqual(c0["facing"], "right")
        # User override on pose must be preserved
        self.assertEqual(c1["pose"], "sitting")
        self.assertEqual(c1["facing"], "left")

    def test_validator_checks_set_id_spots_and_3d_yaw_limit(self) -> None:
        bad_doc = {
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                {
                    "id": "bad_set",
                    "style": "film",
                    "set_id": "spaceship_unknown",
                    "start": 0.0,
                    "end": 2.0,
                    "characters": [{"id": "main_character"}],
                },
                {
                    "id": "bad_spot",
                    "style": "film",
                    "set_id": "cafe",
                    "start": 2.0,
                    "end": 4.0,
                    "characters": [{"id": "main_character", "spot": "rooftop_chair"}],
                },
                {
                    "id": "bad_yaw",
                    "style": "film",
                    "space": "3d",
                    "set_id": "supermarket",
                    "start": 4.0,
                    "end": 6.0,
                    "camera_3d": {"yaw": 35.0},
                    "characters": [{"id": "main_character", "spot": "aisle_left"}],
                },
            ],
        }
        rep = validate_v4_document(bad_doc)
        self.assertFalse(rep.ok)
        fields = [e.field for e in rep.errors]
        self.assertIn("set_id", fields)
        self.assertIn("spot", fields)
        self.assertIn("camera_3d.yaw", fields)

    def test_all_7_sets_validate_and_render_in_2d_and_3d(self) -> None:
        rng = np.random.default_rng(5)
        for sid in SUPPORTED_FILM_SETS:
            spot_name = sorted(get_set_spots(sid, "2d").keys())[0]
            for space in ("2d", "3d"):
                sc = {
                    "id": f"s_{sid}_{space}",
                    "style": "film",
                    "space": space,
                    "set_id": sid,
                    "start": 0.0,
                    "end": 2.0,
                    "characters": [
                        {"id": "main_character", "spot": spot_name},
                    ],
                }
                doc = {"title": "Film GD5 Set Test", "schema_version": "7.0", "style": "film", "fps": 30, "scenes": [sc]}
                rep = validate_v4_document(doc)
                self.assertTrue(rep.ok, f"Set {sid} ({space}) validation failed: {rep.summary_text()}")
                frame = render_v4_scene_frame(doc, sc, None, 480, 270, 0.5, 0.5, 0.25, rng)
                self.assertEqual(frame.shape, (270, 480, 3))
                self.assertGreater(float(np.std(frame)), 8.0, f"Set {sid} ({space}) frame looks blank")


if __name__ == "__main__":
    unittest.main()
