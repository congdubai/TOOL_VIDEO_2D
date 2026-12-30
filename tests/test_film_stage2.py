"""Unit & integration tests for Film Stage 2 (Story + Challenge effect inheritance, 2D/3D compatibility, environment_fx fix)."""

from __future__ import annotations

import unittest

import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v8.environment_fx import render_environment_effect


class TestFilmStage2(unittest.TestCase):
    def test_environment_fx_fog_smoke_steam_clouds_no_crash(self) -> None:
        """Verify removing local ImageFilter import in lens_streak fixed fog/smoke/steam/clouds."""
        for etype in ("fog", "smoke", "steam", "clouds", "lens_streak"):
            layer = render_environment_effect({"type": etype, "intensity": 0.6}, 640, 360, 0.5, 2.0)
            self.assertIsNotNone(layer, f"Effect '{etype}' returned None")
            self.assertEqual(layer.size, (640, 360))

    def test_film_2d_3d_compatibility_validator_strict(self) -> None:
        # 3D scene with 2D-only features must report explicit errors (never silently ignored)
        bad_3d = {
            "title": "Film_3D_Incompatible",
            "style": "film",
            "resolution": "1280x720",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_bad3d",
                    "space": "3d",
                    "start": 0.0,
                    "end": 2.0,
                    "background": {"template": "cafe"},
                    "room_3d": {"preset": "warm_home"},
                    "shadows": {"enabled": True},
                    "camera_effects": {"shake": 5.0},
                    "crowd": {"count": 10},
                    "characters": [{"id": "main_character", "position": [0.0, 0.0, 0.2]}],
                }
            ],
        }
        rep = validate_v4_document(bad_3d)
        self.assertFalse(rep.ok)
        fields = {e.field for e in rep.errors}
        self.assertIn("shadows", fields)
        self.assertIn("camera_effects", fields)
        self.assertIn("crowd", fields)

        # Unknown Challenge component must error
        bad_comp = {
            "title": "Film_BadComp",
            "style": "film",
            "resolution": "1280x720",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_bc",
                    "start": 0.0,
                    "end": 2.0,
                    "background": {"template": "cafe"},
                    "components": [{"type": "nonexistent_widget"}],
                }
            ],
        }
        rep_bc = validate_v4_document(bad_comp)
        self.assertFalse(rep_bc.ok)
        self.assertTrue(any(e.field == "components.type" for e in rep_bc.errors))

    def test_film_inherits_story_and_challenge_effects_2d_and_3d(self) -> None:
        doc = {
            "title": "Film_GD2_Inherit",
            "style": "film",
            "resolution": "640x360",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_2d_hybrid",
                    "space": "2d",
                    "start": 0.0,
                    "end": 2.0,
                    "setting": "beach_wide",
                    "background": {"color": "#38bdf8"},
                    "crowd": {"count": 12, "layout": "three_row", "rows": 3, "x_min": 0.55, "x_max": 0.95},
                    "characters": [
                        {"id": "main_character", "position": [0.24, 0.86], "facing": "right"},
                    ],
                    "effects": [{"type": "fog", "intensity": 0.4}, {"type": "steam", "intensity": 0.5}],
                    "lighting": [{"type": "window_light", "intensity": 0.2}],
                    "motion_graphics": [{"type": "data_card", "title": "STRESS", "value": "85%", "x": 0.78, "y": 0.25}],
                    "components": [{"type": "comic_tag", "text": "CHAPTER 1", "x": 0.25, "y": 0.14}],
                    "post_processing": {"preset": "warm_cozy"},
                },
                {
                    "id": "s_3d_hybrid",
                    "space": "3d",
                    "start": 2.0,
                    "end": 4.0,
                    "background": {"template": "cafe"},
                    "room_3d": {"preset": "warm_home"},
                    "characters": [
                        {"id": "main_character", "position": [-0.5, 0.0, 0.2], "facing": "right"},
                    ],
                    "effects": [{"type": "steam", "intensity": 0.5}],
                    "lighting": [{"type": "point_light", "intensity": 0.2, "x": 0.5, "y": 0.3}],
                    "motion_graphics": [{"type": "data_card", "title": "HEART RATE", "value": "112 BPM", "x": 0.80, "y": 0.24}],
                    "components": [{"type": "comic_tag", "text": "CAFE SCENE", "x": 0.22, "y": 0.14}],
                    "post_processing": {"preset": "cinematic_warm"},
                },
                {
                    "id": "s_island_3d",
                    "space": "3d",
                    "setting": "island_3d",
                    "start": 4.0,
                    "end": 6.0,
                    "background": {"color": "#38bdf8"},
                    "components": [{"type": "day_counter", "label": "DAY", "day": 3}],
                },
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        rng = np.random.default_rng(11)
        for sc in doc["scenes"]:
            fr = render_v4_scene_frame(doc, sc, None, 640, 360, 0.8, sc["start"] + 0.8, 0.4, rng)
            self.assertEqual(fr.shape, (360, 640, 3))
            self.assertGreater(float(fr.std()), 5.0)


if __name__ == "__main__":
    unittest.main()
