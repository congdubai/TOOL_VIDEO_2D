"""Kiểm thử V5: Walking Speed, Unified White Skin & Blush, Smooth Pose Transitions, Hand Gestures, IK & Suite."""

from __future__ import annotations

import json
import math
import unittest

import numpy as np

import character
import config
from v4.animation import evaluate_movement_path, evaluate_pose_track
from v4.runner import _build_v4_backgrounds
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v5.skeleton import SkeletonDimensions, resolve_speed_multiplier, solve_skeleton


class TestV5DynamicAnimationAndStyle(unittest.TestCase):
    def test_npc_unified_white_skin_and_blush_not_gray(self) -> None:
        """NPC mặc định phải có da trắng (#FFFFFF), má hồng (#F5B1BC), không bị xám xịt."""
        img = character.draw_character(
            char_id="npc_commuter",
            pose="standing",
            expression="neutral",
            t=0.0,
            scale=1.0,
            facing="front",
        )
        arr = np.asarray(img)
        hx, hy = img.info["joints_local"]["head"]
        cx_i, cy_i = int(round(hx)), int(round(hy))
        # Kiểm tra vùng mặt quanh tâm đầu (giữa hai mắt & dưới trán) có pixel trắng sáng #FFFFFF
        head_band = arr[max(0, cy_i - 18):cy_i + 18, max(0, cx_i - 18):cx_i + 18]
        white_pixels = (head_band[:, :, 0] > 245) & (head_band[:, :, 1] > 245) & (head_band[:, :, 2] > 245) & (head_band[:, :, 3] > 200)
        self.assertGreater(int(white_pixels.sum()), 30, "NPC phải có vùng da trắng #FFFFFF, không bị phủ xám.")

        # Kiểm tra có pixel má hồng (#F5B1BC -> R > G, R > 210)
        face_band = arr[max(0, cy_i - 10):cy_i + 35, max(0, cx_i - 55):cx_i + 55]
        blush_pixels = (face_band[:, :, 0] > 215) & (face_band[:, :, 0] > face_band[:, :, 1] + 25) & (face_band[:, :, 3] > 180)
        self.assertGreater(int(blush_pixels.sum()), 15, "NPC mặc định phải có má hồng.")

    def test_dynamic_npc_custom_skin_override_still_works(self) -> None:
        """Dynamic NPC giữ nguyên khả năng ghi đè skin_color trong JSON."""
        design = {
            "body": {"torso_length": 96, "fill": "#3b82f6"},
            "head": {"rx": 60, "ry": 58, "skin_color": "#fde68a", "cheeks": True},
        }
        img = character.draw_character(
            char_id="npc_custom_skin",
            design=design,
            pose="standing",
            t=0.0,
            facing="front",
        )
        arr = np.asarray(img)
        h, w, _ = arr.shape
        face_band = arr[int(h * 0.24):int(h * 0.36), int(w * 0.40):int(w * 0.60)]
        warm_pixels = (face_band[:, :, 0] > 235) & (face_band[:, :, 1] > 210) & (face_band[:, :, 2] < 180) & (face_band[:, :, 3] > 200)
        self.assertGreater(int(warm_pixels.sum()), 20)

    def test_walking_speed_presets_and_ground_sync(self) -> None:
        """Kiểm tra mức tốc độ slow/normal/fast/hurry/run, tùy chỉnh số thực và đồng bộ distance_px."""
        self.assertAlmostEqual(resolve_speed_multiplier("slow"), 0.72)
        self.assertAlmostEqual(resolve_speed_multiplier("normal"), 1.45)
        self.assertAlmostEqual(resolve_speed_multiplier("fast"), 1.90)
        self.assertAlmostEqual(resolve_speed_multiplier(2.25), 2.25)

        dims = SkeletonDimensions(94, 28, 76, 13, 46, 43, 55, 55, 10, 60)
        # Chân không trượt: ở walking với distance_px, pha phụ thuộc trực tiếp vào distance_px
        sk1 = solve_skeleton(pose="walking", t=0.1, scale=1.0, cx=200, ground_y=400, dims=dims, distance_px=0.0, walk_speed=1.45)
        sk2 = solve_skeleton(pose="walking", t=0.1, scale=1.0, cx=200, ground_y=400, dims=dims, distance_px=44.0, walk_speed=1.45)
        self.assertNotAlmostEqual(sk1.angles["l_leg"], sk2.angles["l_leg"], places=1)

        # Running khác rõ với walking
        sk_run = solve_skeleton(pose="running", t=0.25, scale=1.0, cx=200, ground_y=400, dims=dims, distance_px=0.0)
        sk_walk = solve_skeleton(pose="walking", t=0.25, scale=1.0, cx=200, ground_y=400, dims=dims, distance_px=0.0)
        self.assertNotEqual(round(sk_run.angles["torso"], 1), round(sk_walk.angles["torso"], 1))

    def test_smooth_pose_transition_and_2bone_ik_preserves_lengths(self) -> None:
        """Chuyển tiếp pose mượt và IK 2 xương phải bảo toàn tuyệt đối chiều dài xương."""
        track = {
            "keyframes": [
                {"t": 0.0, "pose": "sleeping"},
                {"t": 1.0, "pose": "sitting", "transition": 0.5, "easing": "ease_in_out"},
                {"t": 2.0, "pose": "standing", "transition": 0.4},
            ]
        }
        p0 = evaluate_pose_track(track, 0.5, 0.5)
        p_mid = evaluate_pose_track(track, 1.25, 1.25)
        p_done = evaluate_pose_track(track, 1.6, 1.6)
        self.assertEqual(p0, (None, "sleeping", 1.0))
        assert p_mid is not None
        self.assertEqual(p_mid[0], "sleeping")
        self.assertEqual(p_mid[1], "sitting")
        self.assertGreater(p_mid[2], 0.1)
        self.assertLess(p_mid[2], 0.9)
        self.assertEqual(p_done, (None, "sitting", 1.0))

        # IK 2 xương bảo toàn chiều dài upper_arm và forearm
        dims = SkeletonDimensions(94, 28, 76, 13, 46, 43, 55, 55, 10, 60)
        sk = solve_skeleton(
            pose="standing", t=0.0, scale=1.0, cx=250, ground_y=450, dims=dims,
            ik_targets={"r_hand": (315.0, 290.0)},
        )
        ua = math.hypot(sk.r_elbow[0] - sk.r_shoulder[0], sk.r_elbow[1] - sk.r_shoulder[1])
        fa = math.hypot(sk.r_hand[0] - sk.r_elbow[0], sk.r_hand[1] - sk.r_elbow[1])
        self.assertAlmostEqual(ua, 46.0, places=2)
        self.assertAlmostEqual(fa, 43.0, places=2)

    def test_hand_gestures_and_movement_path(self) -> None:
        """Tất cả 8 hand gestures render sạch và movement_path tính đúng quãng đường."""
        for g in ("relaxed", "open_palm", "fist", "pointing", "holding", "grabbing", "thumbs_up", "waving"):
            im = character.draw_character(char_id="npc_commuter", pose="standing", r_hand_gesture=g, t=0.0)
            self.assertIsNotNone(im.getbbox())

        nx, ny, d_norm, dx = evaluate_movement_path(
            [{"t": 0.0, "x": 0.2, "y": 0.84}, {"t": 2.0, "x": 0.8, "y": 0.84}],
            local_t=1.0,
            scene_duration=2.0,
        )
        self.assertAlmostEqual(nx, 0.5, places=3)
        self.assertAlmostEqual(d_norm, 0.3, places=3)
        self.assertGreater(dx, 0.0)

    def test_v5_dynamic_animation_suite_validates_and_renders(self) -> None:
        """Bộ demo 4 phần (Lineup, Walking, Action Sequence, Interaction) validate và render thành công."""
        doc = json.loads((config.BASE_DIR / "demos" / "v5_dynamic_animation_suite.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

        bg_map = _build_v4_backgrounds(doc, 1280, 720)
        rng = np.random.default_rng(42)
        for i, sc in enumerate(doc["scenes"]):
            dur = float(sc["end"]) - float(sc["start"])
            frame = render_v4_scene_frame(doc, sc, bg_map[i], 1280, 720, dur * 0.5, float(sc["start"]) + dur * 0.5, 0.5, rng)
            self.assertEqual(frame.shape, (720, 1280, 3))


if __name__ == "__main__":
    unittest.main()
