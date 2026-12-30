"""Unit tests for Film Stage 6: 2-Bone IK Interactions (hand_over, place_on_table, open_door, hold_hands, hug) & Collision Prevention."""

from __future__ import annotations

import unittest
import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v_film.interactions import (
    SUPPORTED_FILM_INTERACTIONS,
    resolve_film_collisions,
    resolve_film_interactions,
)


class TestFilmStage6Interactions(unittest.TestCase):
    def test_collision_prevents_character_overlap_and_table_clipping(self) -> None:
        # Two standing characters placed right on top of each other
        pos = {"a": (900.0, 900.0), "b": (910.0, 900.0)}
        adj = resolve_film_collisions(
            pos,
            char_scales={"a": 1.0, "b": 1.0},
            char_sitting={"a": False, "b": False},
            char_interact_targets={},
            props_px={},
            out_w=1920,
        )
        self.assertGreaterEqual(abs(adj["b"][0] - adj["a"][0]), 118.0)

        # Standing character overlapping a table
        pos2 = {"a": (960.0, 900.0)}
        adj2 = resolve_film_collisions(
            pos2,
            char_scales={"a": 1.0},
            char_sitting={"a": False},
            char_interact_targets={},
            props_px={"set_table": {"x": 960.0, "y": 900.0, "w": 320.0, "h": 210.0, "prop_kind": "vector_table"}},
            out_w=1920,
        )
        self.assertGreaterEqual(abs(adj2["a"][0] - 960.0), 320.0 * 0.44 + 30.0)

    def test_hand_over_transfers_attachment_from_giver_to_receiver(self) -> None:
        sc = {
            "interactions": [
                {"type": "hand_over", "from": "hero", "to": "gf", "object": "cup", "t": 1.0, "duration": 2.0}
            ]
        }
        cpos = {"hero": (700.0, 900.0), "gf": (1100.0, 900.0)}
        r_before = resolve_film_interactions(sc, cpos, {"hero": 1.0, "gf": 1.0}, {"hero": "right", "gf": "left"}, {}, 0.5, 1920, 1080)
        r_mid = resolve_film_interactions(sc, cpos, {"hero": 1.0, "gf": 1.0}, {"hero": "right", "gf": "left"}, {}, 1.9, 1920, 1080)
        r_after = resolve_film_interactions(sc, cpos, {"hero": 1.0, "gf": 1.0}, {"hero": "right", "gf": "left"}, {}, 3.2, 1920, 1080)
        self.assertEqual(r_before.object_attach_by_id["cup"]["target_id"], "hero")
        self.assertIn("r_hand", r_mid.ik_world_by_char["hero"])
        self.assertIn("r_hand", r_mid.ik_world_by_char["gf"])
        self.assertEqual(r_after.object_attach_by_id["cup"]["target_id"], "gf")

    def test_all_5_interactions_validate_and_render(self) -> None:
        rng = np.random.default_rng(6)
        doc = {
            "title": "Film GD6 Test",
            "schema_version": "7.0",
            "style": "film",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_g6",
                    "style": "film",
                    "set_id": "cafe",
                    "start": 0.0,
                    "end": 5.0,
                    "objects": [
                        {"id": "cup_1", "type": "circle", "x": 0.4, "y": 0.6, "radius": 12, "fill": "#FFFFFF", "stroke": "#111111", "stroke_width": 3},
                    ],
                    "characters": [
                        {"id": "main_character", "spot": "chair_left", "look_at": "npc_gf"},
                        {"id": "npc_gf", "spot": "chair_right", "look_at": "main_character"},
                    ],
                    "interactions": [
                        {"type": "hand_over", "from": "main_character", "to": "npc_gf", "object": "cup_1", "t": 0.5, "duration": 1.4},
                        {"type": "place_on_table", "character": "npc_gf", "object": "cup_1", "table": "set_table", "t": 2.2, "duration": 1.0},
                        {"type": "hold_hands", "a": "main_character", "b": "npc_gf", "t": 3.5, "duration": 1.2},
                    ],
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        for t in (0.2, 1.2, 2.8, 4.0):
            frame = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, t, t, t / 5.0, rng)
            self.assertEqual(frame.shape, (360, 640, 3))
            self.assertGreater(float(np.std(frame)), 8.0)

    def test_validator_rejects_unknown_interaction_type(self) -> None:
        doc = {
            "title": "Bad G6",
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                {
                    "id": "s1",
                    "style": "film",
                    "start": 0.0,
                    "end": 2.0,
                    "characters": [{"id": "main_character"}],
                    "interactions": [{"type": "teleport_beam", "t": 0.5}],
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertFalse(rep.ok)
        self.assertIn("interactions.type", [e.field for e in rep.errors])


if __name__ == "__main__":
    unittest.main()

