"""Unit tests for V9.2 Cartoon Hand System Redesign & Bed Blanket Coverage."""
from __future__ import annotations

import unittest

import cairo
import numpy as np

from v5.hands import SUPPORTED_HAND_POSES, draw_vector_hand_v2, normalize_hand_pose, resolve_hand_lod
from v6.vector_props import render_vector_prop


class TestV92CartoonHands(unittest.TestCase):
    def test_all_14_core_gestures_and_3_lods_render_clean_silhouettes(self) -> None:
        core_14 = [
            "relaxed_hand", "open_palm", "closed_fist", "pointing", "thumbs_up",
            "waving", "gripping", "holding_phone", "holding_book", "holding_cup",
            "holding_pen", "typing", "touching", "supporting_head",
        ]
        for g in core_14:
            self.assertIn(normalize_hand_pose(g), SUPPORTED_HAND_POSES)
            for lod in ("simple", "mitten", "expressive"):
                surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 128, 128)
                ctx = cairo.Context(surf)
                draw_vector_hand_v2(ctx, 64.0, 40.0, 2.2, g, hand_lod=lod, wrist_rotation_deg=0.0)
                buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((128, 128, 4))
                # Wrist center (64, 40) must be filled (no gap at wrist connection)
                self.assertGreater(int(buf[40, 64, 3]), 200, f"Gap at wrist for {g}/{lod}")
                self.assertGreater(int((buf[:, :, 3] > 20).sum()), 180, f"Empty hand for {g}/{lod}")

    def test_resolve_hand_lod_levels(self) -> None:
        self.assertEqual(resolve_hand_lod(0.6, "relaxed_hand", "auto"), "simple")
        self.assertEqual(resolve_hand_lod(1.0, "relaxed_hand", "auto"), "mitten")
        self.assertEqual(resolve_hand_lod(1.0, "pointing", "auto"), "expressive")

    def test_vector_bed_blanket_covers_mattress_body_height(self) -> None:
        front = np.asarray(render_vector_prop("vector_bed", 460, 260, part="front"))
        fy = np.where(front[:, :, 3] > 10)[0]
        self.assertLessEqual(int(fy.min()), 110)
        self.assertGreaterEqual(int(fy.max()), 184)


if __name__ == "__main__":
    unittest.main()

