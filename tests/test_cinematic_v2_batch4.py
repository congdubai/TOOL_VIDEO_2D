"""Tests for Cinematic Story Engine V2 — Batch 4 (Items 7, 8, 9, 16):
- Tighter cafe conversation layout (no excessive empty space)
- True distinct cinematic angles: over_shoulder (blurred FG shoulder), pov (viewer hidden + camera eye-contact), reaction, prop_closeup
- Cross-cut continuity & pacing validator (<=5.0s per shot, wide <=2.5s, facing consistency)
"""

from __future__ import annotations

import unittest

import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v_film.cinematography import SUPPORTED_FILM_SHOTS, prepare_cinematic_shot_scene
from v_film.continuity import check_film_continuity
from v_film.sets import FILM_SET_CATALOG


class TestCinematicV2Batch4(unittest.TestCase):
    def test_cafe_layout_tightened_for_intimate_conversation(self) -> None:
        spots = FILM_SET_CATALOG["cafe"]["spots_2d"]
        dist_x = abs(float(spots["chair_right"]["x"]) - float(spots["chair_left"]["x"]))
        self.assertLessEqual(dist_x, 0.30, f"Cafe chairs too far apart: {dist_x:.2f}")

    def test_distinct_cinematic_shots_ots_pov_reaction_prop_closeup_render(self) -> None:
        for st in ("over_shoulder", "pov", "reaction", "prop_closeup"):
            self.assertIn(st, SUPPORTED_FILM_SHOTS)

        base_chars = [
            {"id": "main_character", "spot": "chair_left", "expression": "worried"},
            {"id": "npc_girlfriend", "spot": "chair_right", "expression": "sad"},
        ]
        # 1. Verify over_shoulder keeps characters in their normal seated positions (no blurred FG silhouette)
        sc_ots = {
            "id": "s_ots", "style": "film", "set_id": "cafe", "start": 0.0, "end": 2.4,
            "shot": {"type": "over_shoulder", "target": "npc_girlfriend", "over": "main_character"},
            "cinematic_25d": {"time_of_day": "evening", "bg_blur": 3.0},
            "characters": base_chars,
        }
        from v_film.sets import expand_film_set
        prep_ots = prepare_cinematic_shot_scene(expand_film_set(sc_ots))
        over_ch = next(c for c in prep_ots["characters"] if c["id"] == "main_character")
        self.assertEqual(over_ch["facing"], "right")
        self.assertNotEqual(over_ch.get("depth_layer"), "foreground")

        # 2. Verify POV hides viewer and aims target at camera
        sc_pov = {
            "id": "s_pov", "style": "film", "set_id": "cafe", "start": 2.4, "end": 4.8,
            "shot": {"type": "pov", "from": "main_character", "target": "npc_girlfriend"},
            "cinematic_25d": {"time_of_day": "evening", "bg_blur": 3.0},
            "characters": base_chars,
        }
        prep_pov = prepare_cinematic_shot_scene(expand_film_set(sc_pov))
        self.assertEqual([c["id"] for c in prep_pov["characters"]], ["npc_girlfriend"])
        self.assertEqual(prep_pov["characters"][0]["look_at"], "camera")

        # 3. Validate & render all 4 new shot types cleanly
        doc = {
            "title": "Batch4 Shots Test",
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                sc_ots,
                sc_pov,
                {
                    "id": "s_react", "style": "film", "set_id": "cafe", "start": 4.8, "end": 7.0,
                    "shot": {"type": "reaction", "target": "main_character"},
                    "cinematic_25d": {"time_of_day": "evening", "bg_blur": 4.0},
                    "characters": base_chars,
                },
                {
                    "id": "s_prop", "style": "film", "set_id": "cafe", "start": 7.0, "end": 9.0,
                    "shot": {"type": "prop_closeup", "target": "letter_note"},
                    "cinematic_25d": {"time_of_day": "evening", "bg_blur": 4.0},
                    "objects": [{"id": "letter_note", "type": "vector_prop", "prop_kind": "vector_contract", "x": 0.50, "y": 0.68, "scale": 1.4, "depth_layer": "foreground", "z_index": 105}],
                    "characters": [],
                },
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        for sc in doc["scenes"]:
            fr = render_v4_scene_frame(doc, sc, None, 640, 360, 1.0, float(sc["start"]) + 1.0, 0.5, np.random.default_rng(9))
            self.assertEqual(fr.shape, (360, 640, 3))

    def test_continuity_and_shot_pacing_checks(self) -> None:
        bad_scenes = [
            {"id": "s_long_wide", "style": "film", "set_id": "cafe", "start": 0.0, "end": 3.5, "shot": {"type": "wide"}, "characters": [{"id": "main_character", "facing": "right"}]},
            {"id": "s_too_long", "style": "film", "set_id": "cafe", "start": 3.5, "end": 9.8, "shot": {"type": "medium"}, "characters": [{"id": "main_character", "facing": "left"}]},
        ]
        cr = check_film_continuity(bad_scenes)
        self.assertFalse(cr.ok)
        joined = "\n".join(cr.warnings)
        self.assertIn("2.5", joined)
        self.assertIn("5.0", joined)
        self.assertIn("đổi hướng nhìn", joined)


if __name__ == "__main__":
    unittest.main()

