"""Unit tests for V9.4 Character Interaction (active typing motion) & WorldScaleManager."""
from __future__ import annotations

import unittest

import numpy as np

from v5.skeleton import SkeletonDimensions, solve_skeleton
from v6.vector_props import get_vector_prop_metadata, render_vector_prop
from v9.world_scale import WORLD_SCALE_RATIOS, WorldScaleManager


class TestV94WorldScaleAndTyping(unittest.TestCase):
    def test_world_scale_ratios_match_hero_unit_h(self) -> None:
        wsm = WorldScaleManager(1.0)
        self.assertGreater(wsm.hero_h_px, 300.0)
        for pk, expected_min_h, expected_max_h in (
            ("vector_bed", 1.60, 2.00),
            ("vector_desk", 0.95, 1.30),
            ("vector_sofa", 1.25, 1.60),
            ("vector_sofa_3seat", 1.50, 1.85),
            ("vector_door", 0.55, 0.75),
        ):
            w_px, h_px = wsm.resolve_prop_size_px(pk)
            self.assertGreaterEqual(wsm.to_h(w_px), expected_min_h - 0.02)
            self.assertLessEqual(wsm.to_h(w_px), expected_max_h + 0.02)

        door_meta = get_vector_prop_metadata("vector_door")
        self.assertGreaterEqual(wsm.to_h(door_meta["height"]), 1.30)
        self.assertLessEqual(wsm.to_h(door_meta["height"]), 1.55)
        im_door = render_vector_prop("vector_door", 210, 470)
        self.assertEqual(im_door.size, (210, 470))

    def test_typing_ik_produces_alternating_active_hand_motion(self) -> None:
        dims = SkeletonDimensions(94.0, 10.0, 76.0, 11.0, 46.0, 43.0, 55.0, 55.0, 10.0, 60.0)
        ik = {"l_hand": (1015.0, 795.0), "r_hand": (1030.0, 795.0)}
        sk0 = solve_skeleton(pose="typing", t=0.10, scale=1.0, cx=960.0, ground_y=918.0, dims=dims, ik_targets=ik)
        sk1 = solve_skeleton(pose="typing", t=0.35, scale=1.0, cx=960.0, ground_y=918.0, dims=dims, ik_targets=ik)
        l_move = float(np.hypot(sk1.l_hand[0] - sk0.l_hand[0], sk1.l_hand[1] - sk0.l_hand[1]))
        r_move = float(np.hypot(sk1.r_hand[0] - sk0.r_hand[0], sk1.r_hand[1] - sk0.r_hand[1]))
        self.assertGreater(l_move + r_move, 2.0)


if __name__ == "__main__":
    unittest.main()

