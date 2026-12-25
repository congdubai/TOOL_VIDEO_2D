"""Automated Animation Engine V2 Test Suite (renders actual frames & checks pixel diffs)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from pipeline.merger import merge_project_segments
from pipeline.models import SegmentMetadata, SegmentedProject
from v4.animation import apply_easing, evaluate_track, expand_animation_tracks
from v4.schema_v4 import validate_v4_document
from v4.scene_graph import render_v4_scene_frame
from v8.object_fx import OBJECT_EFFECT_TYPES, evaluate_object_fx


ROOT = Path(__file__).resolve().parent.parent


def _frame_diff(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(np.abs(a.astype(np.int16) - b.astype(np.int16))))


class TestAnimationEngineV2(unittest.TestCase):
    def test_keyframe_cubic_bezier_repeat_stagger_chain(self) -> None:
        self.assertAlmostEqual(apply_easing(0.0, "cubic_bezier", bezier=[0.42, 0.0, 0.58, 1.0]), 0.0, places=3)
        self.assertAlmostEqual(apply_easing(1.0, "cubic_bezier", bezier=[0.42, 0.0, 0.58, 1.0]), 1.0, places=3)
        mid = apply_easing(0.5, "cubic_bezier(0.25, 0.1, 0.25, 1.0)")
        self.assertGreater(mid, 0.65)

        tr_rep = {"property": "x", "repeat": 2, "keyframes": [{"t": 0.0, "value": 0.0}, {"t": 1.0, "value": 1.0}], "easing": "linear"}
        self.assertAlmostEqual(evaluate_track(tr_rep, 0.5, 0.5), 0.5, places=3)
        self.assertAlmostEqual(evaluate_track(tr_rep, 1.5, 1.5), 0.5, places=3)
        self.assertAlmostEqual(evaluate_track(tr_rep, 2.5, 2.5), 1.0, places=3)

        expanded = expand_animation_tracks([
            {"target_ids": ["a", "b", "c"], "stagger": 0.3, "property": "opacity", "keyframes": [{"t": 0.0, "value": 0}, {"t": 0.5, "value": 1}]},
            {"target_id": "d", "sequence": [
                {"property": "x", "keyframes": [{"t": 0.0, "value": 0.2}, {"t": 0.5, "value": 0.5}]},
                {"property": "y", "keyframes": [{"t": 0.0, "value": 0.5}, {"t": 0.4, "value": 0.3}]},
            ]},
        ])
        self.assertEqual(len(expanded), 5)
        self.assertAlmostEqual(expanded[1]["delay"], 0.3, places=4)
        self.assertAlmostEqual(expanded[2]["delay"], 0.6, places=4)
        self.assertAlmostEqual(expanded[4]["delay"], 0.5, places=4)

    def test_object_transforms_and_scene_object_effects_render_diff(self) -> None:
        doc = {
            "schema_version": "8.0",
            "title": "Object Animation Test",
            "resolution": "640x360",
            "fps": 30,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 4.0,
                    "background_color": "#182436",
                    "objects": [
                        {"id": "box_anim", "type": "rounded_rect", "x": 0.25, "y": 0.5, "width": 0.1, "height": 0.15, "fill": "#3B82F6", "origin": [0.5, 1.0], "z_index": 20},
                        {"id": "box_fx", "type": "rounded_rect", "x": 0.70, "y": 0.5, "width": 0.1, "height": 0.15, "fill": "#F59E0B", "z_index": 20},
                    ],
                    "animations": [
                        {"target_id": "box_anim", "property": "x", "easing": "cubic_bezier", "bezier": [0.25, 0.1, 0.25, 1.0], "keyframes": [{"t": 0.0, "value": 0.25}, {"t": 3.0, "value": 0.50}]},
                        {"target_id": "box_anim", "property": "rotation", "keyframes": [{"t": 0.0, "value": 0}, {"t": 3.0, "value": 65}]},
                        {"target_id": "box_anim", "property": "scale_x", "keyframes": [{"t": 0.0, "value": 1.0}, {"t": 3.0, "value": 1.5}]},
                        {"target_id": "box_anim", "property": "opacity", "keyframes": [{"t": 0.0, "value": 1.0}, {"t": 3.0, "value": 0.4}]},
                        {"target_id": "box_anim", "property": "color", "keyframes": [{"t": 0.0, "value": "#3B82F6"}, {"t": 3.0, "value": "#EF4444"}]},
                    ],
                    "object_effects": [
                        {"target_id": "box_fx", "type": "shaking", "start_t": 0.0, "duration": 4.0},
                    ],
                }
            ],
        }
        sc = doc["scenes"][0]
        rng = np.random.default_rng(7)
        f0 = render_v4_scene_frame(doc, sc, None, 640, 360, 0.1, 0.1, 0.025, rng)
        f1 = render_v4_scene_frame(doc, sc, None, 640, 360, 2.5, 2.5, 0.625, rng)
        f0_repeat = render_v4_scene_frame(doc, sc, None, 640, 360, 0.1, 0.1, 0.025, np.random.default_rng(7))
        self.assertGreater(_frame_diff(f0, f1), 1.5)
        self.assertEqual(_frame_diff(f0, f0_repeat), 0.0)  # deterministic

    def test_physical_object_fx_modes(self) -> None:
        for mode in ("gravity_fall", "bounce_floor", "domino_topple"):
            self.assertIn(mode, OBJECT_EFFECT_TYPES)
        st_dom = evaluate_object_fx([{"type": "domino_topple", "start_t": 0.0, "duration": 1.0, "angle": 70.0}], 1.0, 2.0)
        self.assertAlmostEqual(st_dom["rotation"], 70.0, places=2)
        st_bounce = evaluate_object_fx([{"type": "bounce_floor", "start_t": 0.0, "duration": 1.5, "height": 100.0}], 0.25, 2.0)
        self.assertLess(st_bounce["dy"], -10.0)

    def test_character_actions_hold_gaze_and_lighting_particles(self) -> None:
        doc = {
            "schema_version": "8.0",
            "title": "Char Lighting FX Test",
            "resolution": "640x360",
            "fps": 30,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 5.0,
                    "background": {"template": "office", "time_of_day": "night"},
                    "objects": [
                        {"id": "chair_1", "type": "vector_prop", "prop_kind": "vector_chair", "x": 0.30, "y": 0.85, "z_index": 16},
                        {"id": "desk_1", "type": "vector_prop", "prop_kind": "vector_desk", "x": 0.46, "y": 0.85, "z_index": 18},
                    ],
                    "characters": [
                        {
                            "id": "main_character",
                            "pose": "sitting_work",
                            "facing": "right",
                            "interact_with": "chair_1",
                            "interaction": "sit_at_desk",
                            "eye_direction": "phone",
                            "actions": [
                                {"t": 0.0, "pose": "sitting_work", "expression": "tired"},
                                {"t": 2.0, "pose": "sitting_phone", "expression": "surprised", "hold": {"right": "phone"}},
                            ],
                        }
                    ],
                    "lighting": [
                        {"type": "screen_light", "x": 0.38, "y": 0.55, "radius": 0.40, "intensity": 0.65, "color": "#7FE5FF"}
                    ],
                    "effects": [
                        {"type": "dust", "region": [0.1, 0.1, 0.9, 0.9], "opacity": 0.5, "seed": 99}
                    ],
                    "motion_graphics": [
                        {"type": "animated_progress_bar", "label": "Tiến độ", "value": 90, "start_t": 0.2, "duration": 2.5, "x": 0.72, "y": 0.35},
                        {"type": "animated_checklist", "items": ["A", "B"], "bg_color": "#1E293B", "start_t": 0.5, "duration": 2.5, "x": 0.72, "y": 0.55},
                    ],
                    "camera_effects": {"mode": "slow_zoom_in", "zoom_to": 1.15},
                }
            ],
        }
        sc = doc["scenes"][0]
        f_early = render_v4_scene_frame(doc, sc, None, 640, 360, 0.5, 0.5, 0.1, np.random.default_rng(1))
        f_late = render_v4_scene_frame(doc, sc, None, 640, 360, 3.2, 3.2, 0.64, np.random.default_rng(1))
        self.assertGreater(_frame_diff(f_early, f_late), 2.0)

    def test_backward_compatibility_and_segmented_merge(self) -> None:
        for rel in ("demos/v9_13_quality_test.json", "demos/v10_morning_alarm_cinematic.json"):
            p = ROOT / rel
            if p.exists():
                doc = json.loads(p.read_text(encoding="utf-8"))
                rep = validate_v4_document(doc)
                self.assertTrue(rep.ok, f"{rel} failed: {[e.format_line() for e in rep.errors]}")

        # Segment merge preserves animation & continuity
        tmp_id = "_test_anim_v2_seg"
        proj = SegmentedProject(
            project_id=tmp_id,
            title="Seg Anim V2",
            total_duration=6.0,
            segments=[
                SegmentMetadata.from_dict({"segment_id": "part_001", "order": 1, "start": 0.0, "end": 3.0}),
                SegmentMetadata.from_dict({"segment_id": "part_002", "order": 2, "start": 3.0, "end": 6.0}),
            ],
        )
        proj.save()
        (proj.project_dir / "segments" / "part_001.json").write_text(
            json.dumps({"schema_version": "8.0", "scenes": [{"id": "p01_s1", "start": 0.0, "end": 3.0, "background_color": "#182436"}]}),
            encoding="utf-8",
        )
        (proj.project_dir / "segments" / "part_002.json").write_text(
            json.dumps({"schema_version": "8.0", "scenes": [{"id": "p02_s1", "start": 3.0, "end": 6.0, "background_color": "#182436"}]}),
            encoding="utf-8",
        )
        proj.segments[0].json_path = "segments/part_001.json"
        proj.segments[1].json_path = "segments/part_002.json"
        proj.save()
        master = merge_project_segments(proj, strict=True)
        self.assertEqual(len(master["scenes"]), 2)
        import shutil
        shutil.rmtree(proj.project_dir, ignore_errors=True)

    def test_2d_studio_plugin_effects_and_ui2d(self) -> None:
        doc = {
            "schema_version": "8.0",
            "title": "2D Studio FX & UI2D Test",
            "resolution": "1920x1080",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_dusk_fx",
                    "start": 0.0,
                    "end": 4.0,
                    "background_color": "#131826",
                    "characters": [
                        {"id": "main_character", "pose": "thinking", "expression": "neutral", "position": [0.46, 0.78], "scale": 1.0}
                    ],
                    "objects": [
                        {"id": "fg_plant", "type": "vector_prop", "prop_kind": "vector_plant", "x": 0.10, "y": 0.96, "scale": 1.5, "blur": 7.0, "z_index": 60}
                    ],
                    "effects": [
                        {"type": "frozen_drops", "density": 1.1, "opacity": 0.9},
                        {"type": "lens_streak", "x": 0.72, "y": 0.28, "width": 0.42, "color": "#FFD166"},
                        {"type": "expanding_rings", "x": 0.46, "y": 0.50, "count": 3, "radius": 0.22},
                    ],
                    "lighting": [
                        {"type": "light_pool", "x": 0.46, "y": 0.82, "radius": 0.30, "aspect_y": 0.22, "color": "#FFB703", "intensity": 0.65}
                    ],
                    "motion_graphics": [
                        {"type": "corner_badge", "text": "SLOW-MO 100x", "x": 0.88, "y": 0.12, "accent": "#FFB703"},
                        {"type": "glowing_title", "lines": ["THỜI GIAN", "PHẢN XẠ"], "subtitle": "Khi não bộ đóng băng khoảnh khắc", "x": 0.5, "y": 0.24},
                        {"type": "readout", "label": "TỐC ĐỘ XUNG", "from_value": 0, "to_value": 120, "unit": " m/s", "x": 0.16, "y": 0.15},
                    ],
                    "post_processing": {
                        "color_grade": "cinematic_dusk",
                        "grain": 0.055,
                        "letterbox": "wide",
                    },
                },
                {
                    "id": "s_blueprint_ui",
                    "start": 4.0,
                    "end": 8.0,
                    "background_color": "#0A1422",
                    "motion_graphics": [
                        {"type": "blueprint_grid", "opacity": 0.95},
                        {"type": "data_card", "shape": "bolt", "title": "ĐỘ TRỄ THẦN KINH", "from_value": 0, "to_value": 250, "unit": " ms", "subtitle": "Từ võng mạc tới cơ tay", "x": 0.24, "y": 0.32},
                        {"type": "callout", "at": [0.45, 0.52], "to": [0.64, 0.34], "text": "Vỏ não vận động kích hoạt", "color": "#4CC9F0"},
                        {"type": "dimension_line", "x1": 0.20, "y1": 0.58, "x2": 0.45, "y2": 0.58, "text": "0.75 m dây thần kinh"},
                        {"type": "compare_bars", "x": 0.68, "y": 0.62, "width": 0.44, "max_value": 300, "unit": " ms", "rows": [
                            {"label": "Phản xạ chớp mắt", "value": 100, "color": "#4ADE80"},
                            {"label": "Phản xạ thị giác", "value": 250, "color": "#4CC9F0"},
                        ]},
                        {"type": "timeline_meter", "x": 0.50, "y": 0.86, "width": 0.72, "label": "CHUỖI PHẢN XẠ", "ticks": ["0ms", "80ms", "170ms", "250ms"]},
                    ],
                    "post_processing": {"color_grade": "midnight_blue"},
                },
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        self.assertEqual(len(rep.warnings), 0, rep.summary_text())

        rng = np.random.default_rng(42)
        arr1 = np.asarray(render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 1.8, 1.8, 0.45, rng))
        arr2 = np.asarray(render_v4_scene_frame(doc, doc["scenes"][1], None, 960, 540, 2.2, 6.2, 0.55, rng))
        self.assertEqual(arr1.shape[:2], (540, 960))
        self.assertEqual(arr2.shape[:2], (540, 960))
        # Letterbox "wide" at 540p -> 30px top & bottom black bars
        self.assertLess(float(arr1[:26, :, :3].mean()), 3.0)
        self.assertLess(float(arr1[-26:, :, :3].mean()), 3.0)
        self.assertGreater(float(arr1[100:440, :, :3].mean()), 12.0)
        self.assertGreater(float(arr2[:, :, :3].std()), 15.0)

    def test_25d_multiplane_depth_parallax_rack_focus_and_back_facing(self) -> None:
        doc = {
            "schema_version": "8.0",
            "title": "Classroom 2.5D Multiplane Test",
            "resolution": "960x540",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_depth_orbit",
                    "start": 0.0,
                    "end": 4.0,
                    "background_color": "#dce6ee",
                    "depth_settings": {
                        "dof_strength": 6.0,
                        "haze_strength": 0.25,
                        "focus_depth_from": 1.42,
                        "focus_depth_to": 1.00,
                    },
                    "camera_effects": {"mode": "orbit_2d", "from_x": 0.38, "to_x": 0.62, "zoom": 1.18},
                    "objects": [
                        {"id": "t_far", "type": "vector_prop", "prop_kind": "vector_table", "x": 0.5, "y": 0.72, "scale": 0.7, "depth_z": 0.65, "z_index": 12},
                        {"id": "t_fg", "type": "vector_prop", "prop_kind": "vector_table", "x": 0.3, "y": 0.98, "scale": 1.2, "depth_z": 1.42, "z_index": 70},
                    ],
                    "characters": [
                        {"id": "main_character", "pose": "sitting_work", "position": [0.52, 0.84], "scale": 1.0, "facing": "front", "depth_z": 1.0, "z_index": 30},
                        {"id": "npc_fg", "type": "npc", "pose": "sitting_work", "position": [0.30, 0.98], "scale": 1.35, "facing": "back", "depth_z": 1.42, "z_index": 80, "depth_layer": "foreground"},
                    ],
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        rng = np.random.default_rng(17)
        f_start = render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 0.2, 0.2, 0.05, rng)
        f_end = render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 3.8, 3.8, 0.95, rng)
        self.assertGreater(_frame_diff(f_start, f_end), 8.0)

    def test_2d_studio_camera_roll_keyframes_impact_shake_and_bg_veil(self) -> None:
        doc = {
            "schema_version": "8.0",
            "title": "Camera Roll Keyframes Veil Test",
            "resolution": "960x540",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_cam_timefreeze",
                    "start": 0.0,
                    "end": 4.0,
                    "background_color": "#26354c",
                    "objects": [
                        {"id": "win", "type": "vector_prop", "prop_kind": "vector_window", "x": 0.25, "y": 0.4, "z_index": -5}
                    ],
                    "characters": [
                        {"id": "main_character", "pose": "thinking", "expression": "surprised", "position": [0.5, 0.82], "scale": 1.1}
                    ],
                    "camera_effects": {
                        "mode": "time_freeze_push",
                        "roll_from": -3.5,
                        "roll_to": 2.0,
                        "shake_at": 1.0,
                        "shake_duration": 0.5,
                        "shake_amp": 16.0,
                        "bg_blur": 10.0,
                        "bg_veil": 0.35,
                        "bg_veil_color": "#120a10",
                    },
                },
                {
                    "id": "s_cam_keyframes",
                    "start": 4.0,
                    "end": 8.0,
                    "background_color": "#1e293b",
                    "characters": [
                        {"id": "main_character", "pose": "standing", "position": [0.5, 0.84], "scale": 1.0}
                    ],
                    "camera_effects": {
                        "mode": "keyframes",
                        "keyframes": [
                            {"t": 0.0, "x": 0.42, "y": 0.50, "zoom": 1.05, "roll": -2.5},
                            {"t": 2.0, "x": 0.56, "y": 0.46, "zoom": 1.30, "roll": 2.0},
                            {"t": 4.0, "x": 0.50, "y": 0.50, "zoom": 1.10, "roll": 0.0},
                        ],
                    },
                },
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        self.assertEqual(len(rep.warnings), 0, rep.summary_text())
        rng = np.random.default_rng(21)
        a0 = render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 0.2, 0.2, 0.05, rng)
        a1 = render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 3.8, 3.8, 0.95, rng)
        self.assertGreater(_frame_diff(a0, a1), 6.0)
        b0 = render_v4_scene_frame(doc, doc["scenes"][1], None, 960, 540, 0.1, 4.1, 0.025, rng)
        b1 = render_v4_scene_frame(doc, doc["scenes"][1], None, 960, 540, 2.0, 6.0, 0.50, rng)
        self.assertGreater(_frame_diff(b0, b1), 6.0)


if __name__ == "__main__":
    unittest.main()

