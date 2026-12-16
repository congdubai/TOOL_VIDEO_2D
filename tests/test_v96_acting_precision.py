"""Unit tests for V9.6 Natural Acting & Contact Precision."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from v4.schema_v4 import validate_v4_document
from v5.main_character_rig import draw_main_character
from v5.skeleton import SkeletonDimensions, solve_skeleton
from v6.vector_props import get_vector_prop_metadata
from v9.action_phases import ACTION_PHASES, ActionPhaseSpec, evaluate_action_phase


class TestV96ActingPrecision(unittest.TestCase):
    def test_action_phase_system_five_phases(self) -> None:
        self.assertEqual(ACTION_PHASES, ("anticipation", "action", "contact", "hold", "recovery"))
        specs = [
            ActionPhaseSpec("anticipation", 0.0, 0.8, "reaching"),
            ActionPhaseSpec("action", 0.8, 1.8, "holding_cup"),
            ActionPhaseSpec("contact", 1.8, 2.2, "drinking"),
            ActionPhaseSpec("hold", 2.2, 3.6, "drinking"),
            ActionPhaseSpec("recovery", 3.6, 4.5, "standing"),
        ]
        self.assertEqual(evaluate_action_phase(specs, 0.4).phase, "anticipation")
        self.assertEqual(evaluate_action_phase(specs, 2.0).phase, "contact")
        self.assertEqual(evaluate_action_phase(specs, 4.0).phase, "recovery")

    def test_typing_keeps_torso_stable_and_bounds_wrist_motion(self) -> None:
        dims = SkeletonDimensions(94.0, 10.0, 76.0, 11.0, 46.0, 43.0, 55.0, 55.0, 10.0, 60.0)
        ik = {"l_hand": (1015.0, 790.0), "r_hand": (1040.0, 790.0)}
        sk0 = solve_skeleton(pose="typing", t=0.10, scale=1.0, cx=960.0, ground_y=918.0, dims=dims, ik_targets=ik)
        sk1 = solve_skeleton(pose="typing", t=0.35, scale=1.0, cx=960.0, ground_y=918.0, dims=dims, ik_targets=ik)
        self.assertEqual(sk0.angles["torso"], sk1.angles["torso"])
        self.assertLessEqual(abs(sk1.r_hand[1] - sk0.r_hand[1]), 12.0)

    def test_lip_cup_and_bed_anchors_and_demo_valid(self) -> None:
        _, anchors = draw_main_character(pose="drinking", facing="three_quarter_right", t=0.5, scale=1.0)
        self.assertIn("lip", anchors)
        cup_meta = get_vector_prop_metadata("vector_cup")
        self.assertIn("rim_anchor", cup_meta)
        self.assertIn("handle_anchor", cup_meta)
        self.assertEqual(get_vector_prop_metadata("vector_bed")["width"], 500)

        demo = json.loads((Path(__file__).resolve().parent.parent / "demos" / "v9_6_natural_acting_test.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(demo)
        self.assertTrue(rep.ok, rep.summary_text())


if __name__ == "__main__":
    unittest.main()

