"""Kiểm thử nâng cấp MASTER UPGRADE V2 – Cinematic 2D Vector Storytelling Engine."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline.context_package import build_segment_context_package
from pipeline.models import SegmentMetadata, SegmentedProject
from v4.schema_v4 import validate_v4_document
from v4.scene_graph import render_v4_scene_frame
from v5.skeleton import REUSABLE_ANIMATION_CLIPS, _CANONICAL_POSES
from v6.blanket_renderer import _BLANKET_PATCH_CACHE, render_blanket_world_patch
from v6.vector_props import VECTOR_PROP_DEFAULTS, render_vector_prop
from v8.camera_parallax import CAMERA_MODES_V8, compute_v8_camera_box
from v8.environment_fx import ENVIRONMENT_EFFECT_TYPES, render_environment_effect
from v9.performance_budget import estimate_document_budget, estimate_scene_budget


ROOT = Path(__file__).resolve().parent.parent


class TestCinematicV2Upgrade(unittest.TestCase):
    def test_blanket_patch_cache_quantized(self) -> None:
        _BLANKET_PATCH_CACHE.clear()
        img1 = render_blanket_world_patch(300, 160, coverage="cover_waist", breath_phase=0.01)
        size_after_first = len(_BLANKET_PATCH_CACHE)
        img2 = render_blanket_world_patch(300, 160, coverage="cover_waist", breath_phase=0.02)
        self.assertEqual(size_after_first, 1)
        self.assertEqual(len(_BLANKET_PATCH_CACHE), 1)
        self.assertEqual(img1.size, (300, 160))
        self.assertEqual(img2.size, (300, 160))

    def test_new_vector_props_render_cleanly(self) -> None:
        for kind in ("vector_clock", "vector_window", "vector_bedside_table", "vector_phone", "vector_book"):
            self.assertIn(kind, VECTOR_PROP_DEFAULTS)
            img = render_vector_prop(kind, 120, 120)
            self.assertIsInstance(img, Image.Image)
            self.assertEqual(img.size, (120, 120))
            self.assertGreater(img.getbbox()[2], 0)

    def test_new_camera_shots(self) -> None:
        for mode in ("tilt_up", "tilt_down", "close_up", "extreme_close_up", "medium_shot", "wide_shot"):
            self.assertIn(mode, CAMERA_MODES_V8)
            box = compute_v8_camera_box({"mode": mode, "x": 0.5, "y": 0.5}, {}, {}, 0.5, 1.0, 1920, 1080)
            if mode == "wide_shot":
                self.assertIsNone(box)
            else:
                self.assertEqual(len(box), 4)
                x0, y0, x1, y1 = box
                self.assertLess(x0, x1)
                self.assertLess(y0, y1)

    def test_new_environment_fx(self) -> None:
        for fx_type in (
            "sunlight_rays",
            "day_night_cycle",
            "stress_scribble",
            "inspiration_bulb",
            "exhaustion_sweat",
            "confusion_marks",
        ):
            self.assertIn(fx_type, ENVIRONMENT_EFFECT_TYPES)
            layer = render_environment_effect(
                {"type": fx_type, "region": [0.1, 0.1, 0.9, 0.9], "opacity": 0.8},
                320,
                180,
                1.2,
                5.0,
            )
            self.assertIsInstance(layer, Image.Image)
            self.assertEqual(layer.size, (320, 180))

    def test_new_poses_and_reusable_clips(self) -> None:
        for pose in ("yawning", "stretching", "checking_phone", "dismiss_alarm", "nodding", "head_shake", "leaning_back"):
            self.assertIn(pose, _CANONICAL_POSES)
        for clip_name in (
            "morning_wake_yawn",
            "check_and_dismiss_phone",
            "idle_breathe_blink",
            "walk_and_stop",
            "head_nod_agree",
            "thinking_ponder",
        ):
            self.assertIn(clip_name, REUSABLE_ANIMATION_CLIPS)
            self.assertGreater(len(REUSABLE_ANIMATION_CLIPS[clip_name]), 0)

    def test_performance_budget_and_context_package(self) -> None:
        heavy_scene = {
            "id": "heavy",
            "start": 0.0,
            "end": 12.0,
            "objects": [{"id": f"o{i}", "type": "rect", "x": 0.5, "y": 0.5, "opacity": 0.5} for i in range(40)],
            "effects": [{"type": "rain"} for _ in range(5)],
            "post_processing": {"bloom": 0.8, "blur": 2.0},
            "camera_effects": {"mode": "shake", "intensity": 0.9},
        }
        budget = estimate_scene_budget(heavy_scene)
        self.assertGreater(budget["estimated_render_ms"], 15.0)
        self.assertIn(budget["budget_grade"], ("medium", "high", "heavy"))

        doc_budget = estimate_document_budget({"scenes": [heavy_scene]})
        self.assertEqual(doc_budget["scene_count"], 1)
        self.assertGreater(len(doc_budget["risk_scenes"]), 0)

        proj = SegmentedProject(
            project_id="test",
            title="Test",
            total_duration=10.0,
            segments=[SegmentMetadata.from_dict({"segment_id": "seg_01", "order": 1, "start": 0.0, "end": 10.0})],
        )
        pkg = build_segment_context_package(proj, "seg_01")
        self.assertIn("performance_budget", pkg)

    def test_visual_validator_heuristics(self) -> None:
        doc = {
            "schema_version": "8.0",
            "title": "Heuristic Test",
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 12.0,
                    "objects": [{"id": f"o{i}", "type": "rect", "x": 2.2, "y": 0.5} for i in range(36)],
                },
                {
                    "id": "s2",
                    "start": 12.0,
                    "end": 15.0,
                    "camera_effects": {"mode": "camera_shake", "intensity": 2.2},
                },
            ],
        }
        report = validate_v4_document(doc)
        codes = {i.field for i in (report.warnings + report.suggestions)}
        self.assertIn("visual.excessive_objects", codes)
        self.assertIn("visual.prolonged_static_scene", codes)
        self.assertIn("camera.excessive_shake", codes)
        self.assertIn("visual.out_of_frame", codes)

    def test_v10_morning_alarm_demo_valid_and_renders_all_presets(self) -> None:
        demo_path = ROOT / "demos" / "v10_morning_alarm_cinematic.json"
        doc = json.loads(demo_path.read_text(encoding="utf-8"))
        report = validate_v4_document(doc)
        self.assertTrue(report.ok, f"Errors: {[e.format_line() for e in report.errors]}")
        self.assertEqual(len(report.errors), 0)

        budget = estimate_document_budget(doc)
        self.assertEqual(budget["risk_scenes"], [])

        sc = doc["scenes"][2]
        rng = np.random.default_rng(42)
        for preset in ("preview", "standard", "ultra"):
            d = dict(doc)
            d["quality_preset"] = preset
            arr = render_v4_scene_frame(d, sc, None, 1920, 1080, 1.0, 10.5, 0.25, rng)
            self.assertEqual(arr.shape[:2], (1080, 1920))


if __name__ == "__main__":
    unittest.main()
