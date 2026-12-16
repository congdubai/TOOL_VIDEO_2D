"""Unit tests for V9.7 Hand System V2, Computer V2, Seating System V2 & Typing V2."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import cairo
import numpy as np

from v4.schema_v4 import validate_v4_document
from v5.hands import HAND_POSE_LIBRARY, draw_vector_hand_v2, get_hand_pose_spec
from v6.seating import SEATING_PHASES, resolve_seat_contacts, solve_monotonic_seating_hip_y
from v6.vector_props import get_vector_prop_metadata, render_vector_prop


class TestV97HandSeatingComputer(unittest.TestCase):
    def test_hand_pose_library_16_poses_and_anchors(self) -> None:
        expected = (
            "relaxed_hand", "open_palm", "closed_fist", "loose_fist",
            "pointing", "waving", "thumbs_up", "writing_grip",
            "keyboard_rest", "keyboard_press", "mouse_grip", "phone_grip",
            "phone_tap", "cup_grip", "book_grip", "supporting_hand",
        )
        self.assertGreaterEqual(len(HAND_POSE_LIBRARY), 16)
        for name in expected:
            self.assertIn(name, HAND_POSE_LIBRARY)
            spec = get_hand_pose_spec(name)
            self.assertEqual(spec.name, name)
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64)
            ctx = cairo.Context(surf)
            draw_vector_hand_v2(ctx, 32.0, 24.0, 1.4, name, hand_lod="expressive")
            arr = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((64, 64, 4))
            self.assertGreater(int((arr[:, :, 3] > 0).sum()), 70)

    def test_computer_v2_laptop_and_desktop(self) -> None:
        self.assertEqual(render_vector_prop("vector_laptop", 124, 86).size, (124, 86))
        self.assertEqual(render_vector_prop("vector_desktop", 180, 122).size, (180, 122))
        self.assertEqual(render_vector_prop("vector_desk", 360, 220, computer_type="desktop").size, (360, 220))
        self.assertIn("keyboard_region", get_vector_prop_metadata("vector_laptop"))
        self.assertIn("keyboard_region", get_vector_prop_metadata("vector_desktop"))
        self.assertIn("keyboard_region", get_vector_prop_metadata("vector_desk"))

    def test_seating_system_v2_monotonic_pelvis_lock(self) -> None:
        self.assertEqual(SEATING_PHASES, ("approach", "align", "prepare", "lower_body", "seat_contact", "seated_idle"))
        sc = resolve_seat_contacts({"id": "c1", "prop_kind": "vector_chair", "x": 0.5, "y": 0.85}, 1920, 1080, 0.85)
        self.assertGreater(sc.foot_ground[1], sc.seat_surface[1])
        y0 = solve_monotonic_seating_hip_y(798.0, 823.0, "approach", 0.5)
        y1 = solve_monotonic_seating_hip_y(798.0, 823.0, "prepare", 1.0)
        y2 = solve_monotonic_seating_hip_y(798.0, 823.0, "lower_body", 0.5)
        y3 = solve_monotonic_seating_hip_y(798.0, 823.0, "seat_contact", 1.0)
        self.assertLessEqual(y0, y1)
        self.assertLessEqual(y1, y2)
        self.assertLessEqual(y2, y3)
        self.assertEqual(y3, 823.0)

    def test_v97_comprehensive_demo_valid(self) -> None:
        demo = json.loads((Path(__file__).resolve().parent.parent / "demos" / "v9_7_comprehensive_test.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(demo)
        self.assertTrue(rep.ok, rep.summary_text())


if __name__ == "__main__":
    unittest.main()

