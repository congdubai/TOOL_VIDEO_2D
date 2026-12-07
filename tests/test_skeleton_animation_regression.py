"""Kiểm thử hồi quy chất lượng Animation, Skeleton FK, Bone Length, Joint Limits và Ground Lock."""
from __future__ import annotations

import math
import unittest

import numpy as np

import character
from v5.skeleton import SkeletonDimensions, solve_skeleton


def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


class TestSkeletonAnimationRegression(unittest.TestCase):
    ALL_ACTIONS = [
        "standing",
        "static",
        "idle",
        "walking",
        "running",
        "sitting",
        "standing_up",
        "pointing",
        "holding_phone",
        "reading",
        "typing",
        "thinking",
        "hand_waving",
        "hands_on_hips",
    ]

    def _dims(self, s: float = 1.0) -> SkeletonDimensions:
        return SkeletonDimensions(
            torso_len=84.0 * s,
            shoulder_dx=52.0 * s,
            shoulder_up=56.0 * s,
            hip_dx=26.0 * s,
            upper_arm_len=38.0 * s,
            forearm_len=38.0 * s,
            thigh_len=46.0 * s,
            shin_len=46.0 * s,
            shoe_sole_offset=10.0 * s,
            head_offset=68.0 * s,
        )

    def test_bone_lengths_invariant_across_all_actions(self):
        """Chiều dài tất cả các xương phải giữ nguyên tuyệt đối qua mọi hành động và thời điểm."""
        dims = self._dims(1.0)
        for pose in self.ALL_ACTIONS:
            for t in (0.0, 0.25, 0.5, 0.85, 1.4):
                skel = solve_skeleton(
                    pose=pose,
                    t=t,
                    scale=1.0,
                    cx=250.0,
                    ground_y=450.0,
                    dims=dims,
                    scene_u=0.5,
                    is_static=(pose == "static"),
                )
                self.assertAlmostEqual(_dist(skel.hip_origin, skel.neck), dims.torso_len, places=5, msg=f"torso len fail {pose}")
                self.assertAlmostEqual(_dist(skel.neck, skel.head_center), dims.head_offset, places=5, msg=f"head offset fail {pose}")
                self.assertAlmostEqual(_dist(skel.l_shoulder, skel.l_elbow), dims.upper_arm_len, places=5, msg=f"l_upper fail {pose}")
                self.assertAlmostEqual(_dist(skel.l_elbow, skel.l_hand), dims.forearm_len, places=5, msg=f"l_fore fail {pose}")
                self.assertAlmostEqual(_dist(skel.r_shoulder, skel.r_elbow), dims.upper_arm_len, places=5, msg=f"r_upper fail {pose}")
                self.assertAlmostEqual(_dist(skel.r_elbow, skel.r_hand), dims.forearm_len, places=5, msg=f"r_fore fail {pose}")
                self.assertAlmostEqual(_dist(skel.l_hip, skel.l_knee), dims.thigh_len, places=5, msg=f"l_thigh fail {pose}")
                self.assertAlmostEqual(_dist(skel.l_knee, skel.l_foot), dims.shin_len, places=5, msg=f"l_shin fail {pose}")
                self.assertAlmostEqual(_dist(skel.r_hip, skel.r_knee), dims.thigh_len, places=5, msg=f"r_thigh fail {pose}")
                self.assertAlmostEqual(_dist(skel.r_knee, skel.r_foot), dims.shin_len, places=5, msg=f"r_shin fail {pose}")

    def test_knee_never_hyperextends_forward_and_feet_never_penetrate_floor(self):
        """Khớp gối không được gập ngược về trước và bàn chân không xuyên sàn."""
        dims = self._dims(1.0)
        ground_y = 450.0
        for pose in self.ALL_ACTIONS:
            for t in np.linspace(0.0, 2.0, 25):
                skel = solve_skeleton(
                    pose=pose,
                    t=float(t),
                    scale=1.0,
                    cx=250.0,
                    ground_y=ground_y,
                    dims=dims,
                    scene_u=0.5,
                    is_static=(pose == "static"),
                )
                self.assertLessEqual(skel.angles["l_knee"], 18.0, f"l_knee hyperextended in {pose} t={t}")
                self.assertLessEqual(skel.angles["r_knee"], 18.0, f"r_knee hyperextended in {pose} t={t}")
                lowest_sole = max(skel.l_foot[1], skel.r_foot[1]) + dims.shoe_sole_offset
                self.assertLessEqual(lowest_sole, ground_y + 0.01, f"foot penetrated floor in {pose} t={t}")

    def test_walking_and_running_frame_to_frame_continuity(self):
        """Chuyển động walking và running phải liên tục, không nhảy góc đột ngột giữa các frame."""
        dims = self._dims(1.0)
        dt = 1.0 / 30.0
        for pose in ("walking", "running"):
            prev = None
            for i in range(45):
                skel = solve_skeleton(
                    pose=pose,
                    t=i * dt,
                    scale=1.0,
                    cx=250.0,
                    ground_y=450.0,
                    dims=dims,
                )
                if prev is not None:
                    for jname in ("l_leg", "r_leg", "l_knee", "r_knee", "l_arm", "r_arm"):
                        delta = abs(skel.angles[jname] - prev.angles[jname])
                        self.assertLess(delta, 30.0, f"Sudden jump in {pose}.{jname} at frame {i}: {delta}")
                prev = skel

    def test_hero_and_npc_render_all_actions_and_debug_skeleton(self):
        """Cả HERO và NPC đều render được đủ 14 hành động, có facing left/right và debug_skeleton."""
        for char_id in ("main_character", "npc_adult_male_01", "npc_adult_female_01"):
            for pose in self.ALL_ACTIONS:
                img_r = character.draw_character(
                    char_id=char_id, pose=pose, expression="happy", t=0.4, scale=1.1, facing="right", debug_skeleton=True
                )
                img_l = character.draw_character(
                    char_id=char_id, pose=pose, expression="happy", t=0.4, scale=1.1, facing="left", debug_skeleton=False
                )
                self.assertGreater(img_r.width, 100)
                self.assertGreater(img_r.height, 100)
                self.assertIn("foot", img_r.info.get("joints_local", {}))
                self.assertFalse(np.array_equal(np.asarray(img_r), np.asarray(img_l)))


if __name__ == "__main__":
    unittest.main()

