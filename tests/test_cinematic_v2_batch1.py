"""Regression & Continuity Tests for Cinematic Story Engine V2 — Batch 1 (Items 17, 1, 2)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

import character
from v5.skeleton import blend_poses_hierarchical, solve_skeleton, SkeletonDimensions
from v_film.action_preview import measure_motion_continuity, render_action_preview


class TestCinematicV2Batch1(unittest.TestCase):
    def test_hierarchical_blend_boundaries_and_staggered_follow_through(self) -> None:
        p0 = {"torso": 0.0, "head": 0.0, "l_arm": -10.0, "l_elbow": 10.0, "r_arm": 10.0, "r_elbow": 10.0, "l_wrist": 0.0, "r_wrist": 0.0}
        p1 = {"torso": 20.0, "head": 12.0, "l_arm": 30.0, "l_elbow": 70.0, "r_arm": 50.0, "r_elbow": 80.0, "l_wrist": 20.0, "r_wrist": 25.0}

        b0 = blend_poses_hierarchical(p0, p1, 0.0)
        b1 = blend_poses_hierarchical(p0, p1, 1.0)
        self.assertAlmostEqual(b0["torso"], 0.0, places=5)
        self.assertAlmostEqual(b1["torso"], 20.0, places=5)
        self.assertAlmostEqual(b1["r_elbow"], 80.0, places=5)

        # At mid-transition (b=0.35), core (torso) should lead extremities (r_elbow)
        bm = blend_poses_hierarchical(p0, p1, 0.35)
        core_prog = (bm["torso"] - p0["torso"]) / (p1["torso"] - p0["torso"])
        ext_prog = (bm["r_elbow"] - p0["r_elbow"]) / (p1["r_elbow"] - p0["r_elbow"])
        self.assertGreater(core_prog, ext_prog)

    def test_rig_v2_wrists_neck_and_both_hero_and_npc_render_cleanly(self) -> None:
        dims = SkeletonDimensions(94.0, 22.0, 76.0, 18.0, 46.0, 43.0, 55.0, 55.0, 10.0, 60.0)
        sk = solve_skeleton(
            pose="waving", t=0.4, scale=1.0, cx=200.0, ground_y=360.0, dims=dims,
            joint_overrides={"r_wrist": 18.0, "l_wrist": -10.0},
        )
        self.assertNotEqual(sk.r_wrist_deg, 0.0)
        self.assertAlmostEqual(sk.l_wrist_deg, -10.0, places=3)

        hero_im = character.draw_character(char_id="main_character", pose="sitting_talk", t=0.5, scale=1.1, facing="right")
        npc_im = character.draw_character(
            char_id="npc_girlfriend", pose="sitting_talk", t=0.5, scale=1.1, facing="left",
            npc_config={"gender": "female", "hair_style": "long_wavy", "shirt_color": "#D96B6B"},
        )
        self.assertGreater(int(np.asarray(hero_im)[..., 3].sum()), 1000)
        self.assertGreater(int(np.asarray(npc_im)[..., 3].sum()), 1000)

    def test_motion_continuity_catches_hand_head_and_prop_jumps(self) -> None:
        bad_samples = [
            {"l_hand": (100.0, 200.0), "r_hand": (140.0, 200.0), "head_deg": 0.0, "props": {"letter": (300.0, 400.0)}},
            {"l_hand": (102.0, 201.0), "r_hand": (195.0, 200.0), "head_deg": 12.0, "props": {"letter": (380.0, 400.0)}},
        ]
        rep_bad = measure_motion_continuity(bad_samples)
        self.assertFalse(rep_bad.ok)
        self.assertGreaterEqual(len(rep_bad.violations), 3)

        good_samples = [
            {"l_hand": (100.0, 200.0), "r_hand": (140.0, 200.0), "head_deg": 0.0, "props": {"letter": (300.0, 400.0)}},
            {"l_hand": (103.0, 201.0), "r_hand": (146.0, 202.0), "head_deg": 1.2, "props": {"letter": (304.0, 400.0)}},
        ]
        rep_good = measure_motion_continuity(good_samples)
        self.assertTrue(rep_good.ok, rep_good.summary())

    def test_action_preview_renders_mp4_sheet_and_passes_continuity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            mp4_p, sheet_p, metrics = render_action_preview(
                "standing->sitting_talk:1.6",
                char_id="main_character",
                out_dir=Path(td),
                fps=24,
                width=640,
                height=360,
                debug_skeleton=True,
            )
            self.assertTrue(mp4_p.exists() and mp4_p.stat().st_size > 1000)
            self.assertTrue(sheet_p.exists() and sheet_p.stat().st_size > 1000)
            self.assertTrue(metrics.ok, metrics.summary())


if __name__ == "__main__":
    unittest.main()

