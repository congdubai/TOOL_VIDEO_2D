"""Unit tests for V9.3 Standard Character Pose & Motion Library."""
from __future__ import annotations

import unittest

from v4.schema_v4 import _get_v9_valid_poses
from v5.pose_library import CORE_20_POSE_LIBRARY, get_pose_definition, list_core_poses
from v5.main_character_rig import draw_main_character


class TestV93PoseLibrary(unittest.TestCase):
    def test_core_20_poses_are_registered_and_valid(self) -> None:
        names = list_core_poses()
        self.assertGreaterEqual(len(names), 20)
        valid = _get_v9_valid_poses()
        for pname in names:
            pdef = get_pose_definition(pname)
            self.assertIsNotNone(pdef)
            self.assertIn(pname, valid)

    def test_new_lying_poses_render_cleanly_at_consistent_scale(self) -> None:
        for pname in ("lying_on_stomach", "lying_with_book", "reclining_on_bed", "lying_on_sofa"):
            im, anchors = draw_main_character(pose=pname, t=0.2, scale=1.0, facing="right")
            self.assertEqual(im.mode, "RGBA")
            self.assertIn("head", anchors)
            self.assertIn("r_hand", anchors)


if __name__ == "__main__":
    unittest.main()

