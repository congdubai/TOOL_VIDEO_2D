"""Unit tests for V9.5 Natural Character Acting, Hand Library, Pose Library & Object Focus Target."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import cairo
import numpy as np

from v4.schema_v4 import validate_v4_document
from v5.hands import draw_vector_hand_v2
from v5.pose_library import get_pose_definition
from v6.vector_props import get_vector_prop_metadata, render_vector_prop
from v9.focus_target import resolve_character_focus


def _render_hand_arr(pose: str) -> np.ndarray:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64)
    ctx = cairo.Context(surf)
    draw_vector_hand_v2(ctx, 32.0, 24.0, 1.5, pose, hand_lod="expressive")
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((64, 64, 4)).copy()
    return buf


class TestV95NaturalActing(unittest.TestCase):
    def test_ten_hand_states_are_distinct_silhouettes(self) -> None:
        states = (
            "relaxed_hand",
            "open_hand",
            "fist",
            "holding_cup_handle",
            "holding_cup_body",
            "resting_on_table",
            "typing",
            "using_mouse",
            "holding_phone",
            "pointing",
        )
        renders = {s: _render_hand_arr(s) for s in states}
        for s, arr in renders.items():
            self.assertGreater(int((arr[:, :, 3] > 0).sum()), 80, f"{s} should draw non-empty pixels")

        # Kiểm tra các nhóm dễ bị gộp trước đây nay đã thực sự khác hình
        self.assertGreater(float(np.abs(renders["typing"].astype(float) - renders["resting_on_table"].astype(float)).mean()), 0.5)
        self.assertGreater(float(np.abs(renders["typing"].astype(float) - renders["using_mouse"].astype(float)).mean()), 0.5)
        self.assertGreater(float(np.abs(renders["holding_cup_handle"].astype(float) - renders["holding_cup_body"].astype(float)).mean()), 0.5)

    def test_v95_pose_library_entries_exist(self) -> None:
        required = (
            "facing_front", "three_quarter_left", "three_quarter_right",
            "side_left", "side_right", "facing_back",
            "sitting_work", "sitting_relaxed",
            "sleeping_on_back", "sleeping_on_side",
            "leaning_forward", "reaching",
        )
        for name in required:
            pdef = get_pose_definition(name)
            self.assertIsNotNone(pdef, f"Missing pose '{name}' in pose_library")

    def test_object_focus_target_gaze_direction(self) -> None:
        props = {
            "tv_1": {"id": "tv_1", "prop_kind": "vector_tv", "x": 0.80, "y": 0.85},
            "desk_1": {"id": "desk_1", "prop_kind": "vector_desk", "x": 0.62, "y": 0.85},
        }
        res_tv = resolve_character_focus(
            char_obj={"id": "main_character", "focus_target": "tv_1"},
            ov={}, pose="sitting_relaxed", facing="three_quarter_right",
            fx=700.0, fy=870.0, scale=1.0, scene_props_by_id=props,
            local_t=1.0, out_w=1920, out_h=1080, ground_y_norm=0.85,
        )
        self.assertGreater(res_tv.gaze_vec[0], 0.35)
        self.assertIsNotNone(res_tv.target_world_xy)

        res_sleep = resolve_character_focus(
            char_obj={"id": "main_character"},
            ov={}, pose="sleeping_on_back", facing="three_quarter_right",
            fx=960.0, fy=805.0, scale=1.0, scene_props_by_id=props,
            local_t=1.0, out_w=1920, out_h=1080, ground_y_norm=0.85,
        )
        self.assertEqual(res_sleep.label, "closed(sleeping)")

    def test_v95_props_and_demo_json_valid(self) -> None:
        self.assertEqual(render_vector_prop("vector_tv", 240, 290).size, (240, 290))
        self.assertEqual(render_vector_prop("vector_cup", 44, 48).size, (44, 48))
        self.assertEqual(get_vector_prop_metadata("vector_cup")["pivot"], [0.5, 1.0])
        demo = json.loads((Path(__file__).resolve().parent.parent / "demos" / "v9_5_natural_acting_test.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(demo)
        self.assertTrue(rep.ok, rep.summary_text())


if __name__ == "__main__":
    unittest.main()

