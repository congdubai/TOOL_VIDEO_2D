"""Tests for Cinematic Story Engine V2 — Batch 2 (Items 5, 6, 14):
- <10px hand-to-anchor release & grasp gate with auto-reach adjustment
- vector_contract & vector_contract_open rendering
- Continuous action_chains expansion, validation, and frame-to-frame prop/hand continuity
"""

from __future__ import annotations

import math
import unittest

import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v6.vector_props import render_vector_prop
from v_film.action_chain import expand_film_action_chains
from v_film.action_preview import measure_motion_continuity
from v_film.interactions import MAX_RELEASE_DISTANCE_PX, resolve_film_interactions


class TestCinematicV2Batch2(unittest.TestCase):
    def test_place_on_table_releases_only_within_10px_and_auto_adjusts_far_seat(self) -> None:
        # Place character deliberately far from table so auto-reach must adjust to guarantee <10px
        scene = {
            "id": "s_reach",
            "interactions": [
                {"type": "place_on_table", "character": "npc_girlfriend", "object": "letter_note", "table": "set_table", "t": 0.5, "duration": 1.2}
            ],
        }
        char_positions = {"npc_girlfriend": (1520.0, 918.0)}  # far to the right of table center 940
        char_scales = {"npc_girlfriend": 1.05}
        char_facings = {"npc_girlfriend": "left"}
        props_px = {"set_table": {"x": 940.0, "y": 918.0, "w": 360.0, "h": 165.0, "prop_kind": "vector_table"}}

        # Before release (u=0.5): still attached to hand
        r_mid = resolve_film_interactions(scene, char_positions, char_scales, char_facings, props_px, 1.1, 1920, 1080)
        self.assertIn("letter_note", r_mid.object_attach_by_id)
        diag = r_mid.diagnostics["letter_note"]
        self.assertLess(diag["release_distance_px"], MAX_RELEASE_DISTANCE_PX)
        self.assertTrue(diag["can_release"])
        self.assertIn("npc_girlfriend", r_mid.char_pos_adjust_by_id)

        # After release (u=0.85): released to table position
        r_rel = resolve_film_interactions(scene, char_positions, char_scales, char_facings, props_px, 1.55, 1920, 1080)
        self.assertIn("letter_note", r_rel.object_pos_by_id)
        self.assertNotIn("letter_note", r_rel.object_attach_by_id)

    def test_pick_up_and_open_contract_chain_renders_and_validates(self) -> None:
        img_closed = render_vector_prop("vector_contract", 160, 110)
        img_open = render_vector_prop("vector_contract_open", 240, 175)
        self.assertGreater(int(np.asarray(img_closed)[..., 3].sum()), 5000)
        self.assertGreater(int(np.asarray(img_open)[..., 3].sum()), 15000)

        doc = {
            "title": "Contract Chain Test",
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                {
                    "id": "s_chain",
                    "style": "film",
                    "set_id": "bedroom",
                    "start": 0.0,
                    "end": 5.0,
                    "objects": [
                        {"id": "contract_doc", "type": "vector_prop", "prop_kind": "vector_contract", "x": 0.72, "y": 0.71, "scale": 1.1, "z_index": 92}
                    ],
                    "characters": [{"id": "main_character", "spot": "desk", "pose": "sitting_relaxed", "expression": "tired"}],
                    "action_chains": [
                        {
                            "character": "main_character",
                            "object": "contract_doc",
                            "table": "set_desk",
                            "t": 0.2,
                            "steps": [
                                {"beat": "notice", "duration": 0.8, "expression": "curious"},
                                {"beat": "react", "duration": 0.6, "expression": "surprised"},
                                {"beat": "pick_up", "duration": 1.2, "both_hands": True},
                                {"beat": "open_and_read", "duration": 1.2, "expression": "curious"},
                                {"beat": "try_power", "duration": 0.9, "expression": "confident"},
                            ],
                        }
                    ],
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

        expanded = expand_film_action_chains(doc["scenes"][0])
        self.assertGreaterEqual(len(expanded["interactions"]), 3)
        self.assertGreaterEqual(len(expanded["characters"][0]["actions"]), 4)

        # Render across pick_up & open_and_read phases
        for lt in (0.5, 2.2, 3.4, 4.4):
            fr = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, lt, lt, lt / 5.0, np.random.default_rng(7))
            self.assertEqual(fr.shape, (360, 640, 3))

    def test_validator_rejects_unknown_action_chain_beat(self) -> None:
        bad = {
            "title": "Bad Chain",
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                {
                    "id": "s_bad",
                    "style": "film",
                    "start": 0.0,
                    "end": 3.0,
                    "characters": [{"id": "main_character"}],
                    "action_chains": [{"character": "main_character", "steps": [{"beat": "teleport_magic", "duration": 1.0}]}],
                }
            ],
        }
        rep = validate_v4_document(bad)
        self.assertFalse(rep.ok)
        self.assertIn("action_chains.beat", [e.field for e in rep.errors])

    def test_pick_up_prop_and_hand_continuity_smooth_frame_to_frame(self) -> None:
        scene = {
            "id": "s_cont",
            "interactions": [
                {"type": "pick_up_from_table", "character": "main_character", "object": "contract_doc", "table": "set_desk", "t": 0.2, "duration": 1.6}
            ],
        }
        char_positions = {"main_character": (1190.0, 918.0)}
        char_scales = {"main_character": 1.0}
        char_facings = {"main_character": "right"}
        props_px = {
            "set_desk": {"x": 1420.0, "y": 918.0, "w": 320.0, "h": 175.0, "prop_kind": "vector_desk"},
            "contract_doc": {"x": 1350.0, "y": 768.0, "w": 96.0, "h": 64.0, "prop_kind": "vector_contract"},
        }
        # Measure continuity across the active pick_up_from_table motion [0.2s .. 1.8s]
        samples = []
        for fi in range(6, 54):
            lt = fi / 30.0
            r = resolve_film_interactions(scene, char_positions, char_scales, char_facings, props_px, lt, 1920, 1080)
            rh = r.ik_world_by_char.get("main_character", {}).get("r_hand")
            if "contract_doc" in r.object_pos_by_id:
                p_xy = r.object_pos_by_id["contract_doc"]
            elif "contract_doc" in r.object_attach_by_id and rh is not None:
                p_xy = rh
            else:
                p_xy = None
            samples.append({"r_hand": rh, "props": {"contract_doc": p_xy}})
        # At grasp transition, distance between hand and prop must be < 10px -> prop jump stays smooth!
        m = measure_motion_continuity(samples, hand_limit_px=28.0, prop_limit_px=28.0)
        self.assertTrue(m.ok, m.summary())


if __name__ == "__main__":
    unittest.main()
