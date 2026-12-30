"""Unit & integration tests for Film Stage 4 (cinematic shots, auto face framing, headroom/subtitle safety, 180-deg axis)."""

from __future__ import annotations

import unittest

import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v_film.cinematography import SUPPORTED_FILM_SHOTS, compute_film_shot_box


class TestFilmStage4(unittest.TestCase):
    def test_all_6_shots_headroom_subtitle_safety_and_180_lookroom(self) -> None:
        out_w, out_h = 1920, 1080
        char_anchors = {
            "main_character": {"head": (620.0, 520.0), "foot": (620.0, 940.0)},
            "npc_girlfriend": {"head": (1300.0, 520.0), "foot": (1300.0, 940.0)},
        }
        char_centers = {"main_character": (620.0, 680.0), "npc_girlfriend": (1300.0, 680.0)}
        obj_centers = {"cafe_table": (960.0, 740.0)}
        facings = {"main_character": "right", "npc_girlfriend": "left"}

        # wide -> None (full frame)
        self.assertIsNone(compute_film_shot_box({"type": "wide"}, char_anchors=char_anchors, char_centers=char_centers, obj_centers=obj_centers, out_w=out_w, out_h=out_h))

        for stype in ("medium", "close_up", "over_shoulder", "two_shot", "insert"):
            tgt = "cafe_table" if stype == "insert" else "main_character"
            box = compute_film_shot_box(
                {"type": stype, "target": tgt},
                char_anchors=char_anchors,
                char_centers=char_centers,
                obj_centers=obj_centers,
                out_w=out_w,
                out_h=out_h,
                char_facings=facings,
            )
            self.assertIsNotNone(box, f"Shot '{stype}' returned None")
            x0, y0, x1, y1 = box
            self.assertGreaterEqual(x0, 0.0)
            self.assertGreaterEqual(y0, 0.0)
            self.assertLessEqual(x1, out_w + 1e-3)
            self.assertLessEqual(y1, out_h + 1e-3)
            # Aspect ratio preserved
            self.assertAlmostEqual((x1 - x0) / (y1 - y0), 16.0 / 9.0, places=2)

            if stype in ("medium", "close_up"):
                hx, hy = char_anchors["main_character"]["head"]
                ch = y1 - y0
                # Head top never chopped off & chin stays above subtitle zone (0.80)
                self.assertGreater(hy - y0, 0.14 * ch)
                self.assertLess(hy - y0, 0.72 * ch)
                # 180-deg look-room: left character stays left of center
                rel_x = (hx - x0) / (x1 - x0)
                self.assertLess(rel_x, 0.50)

        # Right-side character in close_up stays right of center (180-deg axis preserved)
        box_gf = compute_film_shot_box(
            {"type": "close_up", "target": "npc_girlfriend"},
            char_anchors=char_anchors, char_centers=char_centers, obj_centers=obj_centers,
            out_w=out_w, out_h=out_h, char_facings=facings,
        )
        self.assertIsNotNone(box_gf)
        rel_x_gf = (char_anchors["npc_girlfriend"]["head"][0] - box_gf[0]) / (box_gf[2] - box_gf[0])
        self.assertGreater(rel_x_gf, 0.50)

    def test_180_degree_axis_validator_catches_flip(self) -> None:
        doc = {
            "title": "Axis180_Test",
            "style": "film",
            "resolution": "1280x720",
            "fps": 30,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 2.0,
                    "background": {"template": "cafe"},
                    "shot": {"type": "two_shot"},
                    "characters": [
                        {"id": "main_character", "position": [0.32, 0.86], "facing": "right"},
                        {"id": "npc_girlfriend", "position": [0.68, 0.86], "facing": "left"},
                    ],
                },
                {
                    "id": "s2_flipped",
                    "start": 2.0,
                    "end": 4.0,
                    "background": {"template": "cafe"},
                    "shot": {"type": "close_up", "target": "npc_girlfriend"},
                    "characters": [
                        {"id": "main_character", "position": [0.68, 0.86], "facing": "left"},
                        {"id": "npc_girlfriend", "position": [0.32, 0.86], "facing": "right"},
                    ],
                },
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok)
        self.assertTrue(any(w.field == "shot.axis_180" for w in rep.warnings), "Expected 180-deg axis warning")

        # Invalid shot type must error
        bad = {**doc, "scenes": [{**doc["scenes"][0], "shot": {"type": "invalid_shot_999"}}]}
        bad_rep = validate_v4_document(bad)
        self.assertFalse(bad_rep.ok)
        self.assertTrue(any("shot" in e.field for e in bad_rep.errors))

    def test_2d_and_3d_shot_rendering(self) -> None:
        doc = {
            "title": "Film_Shots_Render",
            "style": "film",
            "resolution": "640x360",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_cu_2d",
                    "space": "2d",
                    "start": 0.0,
                    "end": 2.0,
                    "background": {"template": "cafe"},
                    "shot": {"type": "close_up", "target": "main_character"},
                    "characters": [
                        {"id": "main_character", "position": [0.34, 0.86], "facing": "right"},
                        {"id": "npc_girlfriend", "position": [0.66, 0.86], "facing": "left"},
                    ],
                },
                {
                    "id": "s_cu_3d",
                    "space": "3d",
                    "start": 2.0,
                    "end": 4.0,
                    "background": {"template": "cafe"},
                    "room_3d": {"preset": "warm_home"},
                    "shot": {"type": "close_up", "target": "main_character"},
                    "characters": [
                        {"id": "main_character", "position": [-0.6, 0.0, 0.2], "facing": "right"},
                    ],
                },
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        rng = np.random.default_rng(9)
        for sc in doc["scenes"]:
            fr = render_v4_scene_frame(doc, sc, None, 640, 360, 0.5, sc["start"] + 0.5, 0.25, rng)
            self.assertEqual(fr.shape, (360, 640, 3))


if __name__ == "__main__":
    unittest.main()

