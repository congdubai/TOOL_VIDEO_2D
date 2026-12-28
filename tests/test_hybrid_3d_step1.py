"""Unit tests for VectorEngine.validate bugfix, pixel-exact 2D regression, and 3D Step 1."""

from __future__ import annotations

import hashlib
import unittest

import numpy as np

from studio.vector_engine import VectorEngine
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document


class TestHybrid3DStep1(unittest.TestCase):
    def test_vector_engine_validate_no_attribute_error(self) -> None:
        eng = VectorEngine()
        valid_doc = {
            "schema_version": "8.0",
            "title": "Valid Test",
            "resolution": "1280x720",
            "fps": 30,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 2.0,
                    "background_color": "#1e293b",
                    "characters": [{"id": "main_character", "pose": "idle", "position": [0.5, 0.85]}],
                }
            ],
        }
        rep_ok = eng.validate(valid_doc)
        self.assertTrue(rep_ok.ok, rep_ok.summary_text())
        self.assertEqual(len(rep_ok.errors), 0)

        invalid_doc = {
            "schema_version": "8.0",
            "title": "Invalid Test",
            "scenes": [
                {
                    "id": "s_bad",
                    "start": 0.0,
                    "end": 2.0,
                    "characters": [{"id": "main_character", "pose": "totally_fake_pose_xyz"}],
                }
            ],
        }
        rep_bad = eng.validate(invalid_doc)
        self.assertFalse(rep_bad.ok)
        self.assertGreaterEqual(len(rep_bad.errors), 1)

    def test_2d_scene_pixel_exact_regression(self) -> None:
        """Prove legacy 2D scene renders bit-for-bit identical to pre-3D baseline."""
        doc = {
            "schema_version": "8.0",
            "title": "Baseline2D",
            "resolution": "640x360",
            "fps": 30,
            "seed": 42,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 3.0,
                    "background_color": "#e9e2d6",
                    "objects": [
                        {"id": "chair1", "type": "vector_prop", "prop_kind": "vector_chair", "x": 0.65, "y": 0.85, "z_index": 20}
                    ],
                    "characters": [
                        {"id": "main_character", "pose": "walking", "position": [0.25, 0.85], "move_to": [0.55, 0.85], "facing": "right", "scale": 1.0}
                    ],
                    "post_processing": {"color_grade": "warm_cozy"},
                    "camera": "static",
                }
            ],
        }
        expected_hashes = [
            "c2733f49ee3ff1dd71551d6c7003bf64f1c28210a7d5d42bf292fd5c9b05edf1",
            "85a068f672bbc4c48023e70101c38afa380cc5165fee83ec0d3886c58e98b973",
            "eae49402e0d738ce5d2c3fc47b191e96684323ef5400e616538786b509dd8e9d",
        ]
        actual_hashes = [
            hashlib.sha256(
                render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, t, t, t / 3.0, np.random.default_rng(42)).tobytes()
            ).hexdigest()
            for t in (0.0, 1.5, 3.0)
        ]
        self.assertEqual(actual_hashes, expected_hashes)

    def test_3d_validator_rejects_unsupported_objects_poses_effects_and_angles(self) -> None:
        bad_3d_doc = {
            "schema_version": "8.0",
            "title": "Bad 3D",
            "scenes": [
                {
                    "id": "s3d_bad",
                    "space": "3d",
                    "start": 0.0,
                    "end": 3.0,
                    "camera_3d": {"yaw_start": -25.0, "yaw_end": 10.0},
                    "objects_3d": [{"id": "ufo", "type": "spaceship_3d", "position": [0, 0, 0]}],
                    "characters": [{"id": "main_character", "pose": "sleeping_on_back", "position_3d": [0, 0, 0]}],
                    "effects": [{"type": "lightning"}],
                }
            ],
        }
        rep = validate_v4_document(bad_3d_doc)
        self.assertFalse(rep.ok)
        fields = {e.field for e in rep.errors}
        self.assertIn("camera_3d.yaw_start", fields)
        self.assertIn("type", fields)
        self.assertIn("pose", fields)
        self.assertIn("effects.type", fields)

    def test_3d_step1_scene_validates_and_renders_motion(self) -> None:
        doc = {
            "schema_version": "8.0",
            "title": "3D Step 1",
            "resolution": "960x540",
            "fps": 30,
            "scenes": [
                {
                    "id": "s3d_walk",
                    "space": "3d",
                    "start": 0.0,
                    "end": 3.0,
                    "room_3d": {"width": 7.4, "depth": 5.6, "height": 3.3},
                    "camera_3d": {"pos_start": [-0.6, 1.45, 5.2], "pos_end": [0.6, 1.45, 4.5], "yaw_start": -8.0, "yaw_end": 8.0},
                    "objects_3d": [
                        {"id": "tbl_fg", "type": "table_3d", "position": [0.4, 0.0, 1.1]},
                        {"id": "shelf_bg", "type": "bookshelf_3d", "position": [2.2, 0.0, -2.3]},
                    ],
                    "characters": [
                        {
                            "id": "main_character",
                            "pose": "walking",
                            "position_3d": [-1.4, 0.0, -0.8],
                            "move_to_3d": [1.2, 0.0, 0.4],
                            "facing": "right",
                            "scale": 1.0,
                        }
                    ],
                    "post_processing": {"color_grade": "clean_explainer"},
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        f0 = render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 0.0, 0.0, 0.0, np.random.default_rng(42))
        f1 = render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 1.5, 1.5, 0.5, np.random.default_rng(42))
        self.assertEqual(f0.shape, (540, 960, 3))
        self.assertGreater(float(np.mean(np.abs(f0.astype(np.int16) - f1.astype(np.int16)))), 8.0)

    def test_3d_step2_desk_sofa_hold_and_validator(self) -> None:
        import json
        from pathlib import Path
        doc = json.loads(Path(r"D:\TOOL_VIDEO_2D\examples\test_3d_step2.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        for idx, sc in enumerate(doc["scenes"]):
            f = render_v4_scene_frame(doc, sc, None, 640, 360, 1.0, float(sc["start"]) + 1.0, 0.4, np.random.default_rng(42))
            self.assertEqual(f.shape, (360, 640, 3), f"scene {idx} failed")

        # Unsupported 3D interaction must still fail validation
        bad_inter = {
            "schema_version": "8.0",
            "title": "Bad 3D Interaction",
            "scenes": [
                {
                    "id": "s_bad_i",
                    "space": "3d",
                    "start": 0.0,
                    "end": 2.0,
                    "objects_3d": [{"id": "d1", "type": "desk_3d", "position": [0, 0, 0]}],
                    "characters": [{"id": "main_character", "pose": "sitting", "interact_with": "d1", "interaction": "ride_bicycle"}],
                }
            ],
        }
        rep_b = validate_v4_document(bad_inter)
        self.assertFalse(rep_b.ok)
        self.assertIn("interaction", {e.field for e in rep_b.errors})

    def test_3d_step3_mixed_2d_and_3d_timeline_via_vector_engine(self) -> None:
        import json
        from pathlib import Path
        doc = json.loads(Path(r"D:\TOOL_VIDEO_2D\examples\test_3d_step3_mixed_2d_3d.json").read_text(encoding="utf-8"))
        eng = VectorEngine()
        rep = eng.validate(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        self.assertEqual(len(rep.errors), 0)
        eng.load_project(doc)
        f_3d_1 = eng.render_frame(1.0, width=640, height=360)
        f_2d_2 = eng.render_frame(4.5, width=640, height=360)
        f_3d_3 = eng.render_frame(7.5, width=640, height=360)
        for f in (f_3d_1, f_2d_2, f_3d_3):
            self.assertEqual(f.shape, (360, 640, 3))
        self.assertGreater(float(np.mean(np.abs(f_3d_1.astype(np.int16) - f_2d_2.astype(np.int16)))), 15.0)
        self.assertGreater(float(np.mean(np.abs(f_2d_2.astype(np.int16) - f_3d_3.astype(np.int16)))), 15.0)

    def test_3d_camera_presets_wide_medium_closeup_and_validator(self) -> None:
        for preset in ("wide", "medium", "close_up"):
            doc = {
                "schema_version": "8.0",
                "title": f"Preset {preset}",
                "resolution": "960x540",
                "fps": 30,
                "scenes": [
                    {
                        "id": f"s_{preset}",
                        "space": "3d",
                        "start": 0.0,
                        "end": 2.0,
                        "camera_3d": {"preset": preset, "yaw_start": -5.0, "yaw_end": 5.0},
                        "characters": [{"id": "main_character", "pose": "standing", "position_3d": [0.0, 0.0, 0.0]}],
                    }
                ],
            }
            rep = validate_v4_document(doc)
            self.assertTrue(rep.ok, rep.summary_text())
            frame = render_v4_scene_frame(doc, doc["scenes"][0], None, 960, 540, 1.0, 1.0, 0.5, np.random.default_rng(42))
            self.assertEqual(frame.shape, (540, 960, 3))

        bad_preset = {
            "schema_version": "8.0",
            "title": "Bad Preset",
            "scenes": [
                {
                    "id": "s_bad_p",
                    "space": "3d",
                    "start": 0.0,
                    "end": 2.0,
                    "camera_3d": {"preset": "drone_flyover"},
                    "characters": [{"id": "main_character", "pose": "standing", "position_3d": [0.0, 0.0, 0.0]}],
                }
            ],
        }
        rep_bad = validate_v4_document(bad_preset)
        self.assertFalse(rep_bad.ok)
        self.assertIn("camera_3d.preset", {e.field for e in rep_bad.errors})


if __name__ == "__main__":
    unittest.main()

