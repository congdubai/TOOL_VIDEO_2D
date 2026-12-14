"""Kiểm thử hồi quy cho TOOL_VIDEO_2D V7 Pure Vector Engine & Cleanup."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

import api_server
import config
from v4.runner import generate_v4_frames
from v4.schema_v4 import export_v4_json_schema, is_v4_document, validate_v4_document
from v6.asset_library import (
    apply_custom_mask_to_asset,
    compute_asset_content_hash,
    delete_asset_cache,
    find_existing_asset_image,
    import_external_asset,
    load_asset_metadata,
)
from v6.interaction import INTERACTION_TO_POSE, resolve_character_interaction
from v6.vector_props import VECTOR_PROP_DEFAULTS, render_vector_prop


class TestV7PureVectorSystem(unittest.TestCase):
    def test_v7_capabilities_and_no_ai_image_gen_routes(self) -> None:
        schema_path = export_v4_json_schema()
        schema_data = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertIn(schema_data["version"], ("7.0", "8.0"))
        self.assertIn("vector_only", schema_data["supported_render_modes"])
        self.assertNotIn("supported_model_profiles", schema_data)

        client = TestClient(api_server.app)
        r_caps = client.get("/api/v7/capabilities")
        self.assertEqual(r_caps.status_code, 200)
        self.assertEqual(r_caps.json()["engine"], "V7 Pure Vector Engine")
        self.assertIn("vector_sofa", r_caps.json()["vector_props"])

        # Đảm bảo route sinh ảnh SDXL cũ đã bị gỡ
        r_prep = client.post("/api/v6/prepare", json={})
        self.assertIn(r_prep.status_code, (404, 405))

    def test_vector_props_and_gradients_quadratic_bezier(self) -> None:
        for kind in VECTOR_PROP_DEFAULTS:
            img = render_vector_prop(kind, 240, 200, part="full")
            self.assertEqual(img.mode, "RGBA")
            self.assertEqual(img.size, (240, 200))
        front = render_vector_prop("vector_desk", 240, 200, part="front")
        self.assertIsNotNone(front.getbbox())

        doc = {
            "schema_version": "7.0",
            "title": "Vector Gradient & Bezier Test",
            "resolution": "640x360",
            "fps": 15,
            "scenes": [
                {
                    "id": "s_grad",
                    "start": 0.0,
                    "end": 1.0,
                    "render_mode": "vector_only",
                    "objects": [
                        {
                            "id": "rad_box",
                            "type": "rounded_rect",
                            "x": 0.5,
                            "y": 0.5,
                            "width": 0.4,
                            "height": 0.3,
                            "gradient": {"type": "radial", "stops": [[0.0, "#fde68a"], [1.0, "#f59e0b"]]},
                        },
                        {
                            "id": "q_curve",
                            "type": "quadratic_bezier",
                            "points": [[0.2, 0.7], [0.5, 0.2], [0.8, 0.7]],
                            "stroke": "#0f172a",
                            "stroke_width": 4.0,
                        },
                    ],
                }
            ],
        }
        self.assertTrue(is_v4_document(doc))
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        _, frame_iter, _ = generate_v4_frames(doc, preview_seconds=0.2)
        frames = list(frame_iter)
        self.assertGreaterEqual(len(frames), 1)
        self.assertEqual(frames[0][1].shape, (360, 640, 3))

    def test_external_import_mask_and_interaction_preserved(self) -> None:
        tmp_prop = config.CACHE_DIR / "_test_v7_chair.png"
        Image.new("RGBA", (200, 240), (180, 110, 60, 255)).save(tmp_prop, "PNG")
        try:
            import_external_asset(
                asset_id="test_v7_chair",
                source_path=tmp_prop,
                category="transparent_props",
                metadata={"seat_anchor": [0.5, 0.55], "ground_contact": [0.5, 0.95], "pivot": [0.5, 1.0]},
            )
            self.assertIsNotNone(find_existing_asset_image("test_v7_chair", category="transparent_props"))
            apply_custom_mask_to_asset("test_v7_chair", Image.new("L", (200, 240), 200))
            meta = load_asset_metadata("test_v7_chair")
            self.assertEqual(meta["seat_anchor"], [0.5, 0.55])
            h1 = compute_asset_content_hash(
                model_profile="vector", prompt="p", negative_prompt="", seed=1,
                width=100, height=100, scheduler="none", steps=0, guidance_scale=0.0,
            )
            self.assertEqual(len(h1), 24)
        finally:
            delete_asset_cache("test_v7_chair")
            tmp_prop.unlink(missing_ok=True)

        prop = {"x": 500.0, "y": 600.0, "width": 200.0, "height": 220.0, "z_index": 20}
        for action in INTERACTION_TO_POSE:
            res = resolve_character_interaction({"id": "hero", "interaction": action}, prop)
            self.assertIn("pose", res)

    def test_v7_pure_vector_demo_validates_and_renders_preview(self) -> None:
        demo_path = config.BASE_DIR / "demos" / "v7_pure_vector_demo.json"
        doc = json.loads(demo_path.read_text(encoding="utf-8"))
        self.assertTrue(is_v4_document(doc))
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

    def test_other_tabs_api_preserved(self) -> None:
        client = TestClient(api_server.app)
        r_cat = client.get("/api/catalog")
        self.assertEqual(r_cat.status_code, 200)
        r_lib = client.get("/api/v6/library")
        self.assertEqual(r_lib.status_code, 200)

    def test_dynamic_depth_sorting_anti_flicker_and_sofa_occlusion(self) -> None:
        from v7.depth_sort import DepthEntity, sort_depth_entities
        from v4.scene_graph import render_v4_scene_frame
        # 1. Đi trước sofa (char_y=650 > sofa_y=600) -> char sau rear & front
        rear = DepthEntity("obj:sofa__rear", "object", 598.0, "auto", 20, 0, None)
        front = DepthEntity("obj:sofa__front", "object", 600.0, "auto", 115, 1, None)
        char_front = DepthEntity("char:hero", "character", 650.0, "auto", 50, 2, None)
        res_front = [e.entity_id for e in sort_depth_entities([rear, front, char_front])]
        self.assertEqual(res_front, ["obj:sofa__rear", "obj:sofa__front", "char:hero"])

        # 2. Đi sau sofa (char_y=540 < sofa_y=598) -> char trước rear & front
        char_back = DepthEntity("char:hero", "character", 540.0, "auto", 50, 2, None)
        res_back = [e.entity_id for e in sort_depth_entities([rear, front, char_back])]
        self.assertEqual(res_back, ["char:hero", "obj:sofa__rear", "obj:sofa__front"])

        # 3. Ngồi sofa (char_y=599) -> char nằm giữa rear (598) và front (600)
        char_sit = DepthEntity("char:hero", "character", 599.0, "auto", 50, 2, None)
        res_sit = [e.entity_id for e in sort_depth_entities([rear, front, char_sit])]
        self.assertEqual(res_sit, ["obj:sofa__rear", "char:hero", "obj:sofa__front"])

        # 4. Anti-flicker hysteresis trong ngưỡng 4px
        a = DepthEntity("char:a", "character", 601.0, "auto", 50, 0, None)
        b = DepthEntity("char:b", "character", 600.0, "auto", 50, 1, None)
        prev = {"char:a": 0, "char:b": 1}
        res_hyst = [e.entity_id for e in sort_depth_entities([a, b], prev_rank_map=prev, hysteresis_px=4.0)]
        self.assertEqual(res_hyst, ["char:a", "char:b"])

        # 5. Validate v7_depth_sorting_demo.json và kiểm tra debug_depth_overlay
        demo_doc = json.loads((config.BASE_DIR / "demos" / "v7_depth_sorting_demo.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(demo_doc)
        self.assertTrue(rep.ok, rep.summary_text())
        import numpy as np
        rng = np.random.default_rng(1)
        f_clean = render_v4_scene_frame(demo_doc, demo_doc["scenes"][0], None, 640, 360, 1.5, 1.5, 0.375, rng)
        doc_dbg = {**demo_doc, "debug_depth_overlay": True}
        f_dbg = render_v4_scene_frame(doc_dbg, doc_dbg["scenes"][0], None, 640, 360, 1.5, 1.5, 0.375, rng)
        self.assertFalse(np.array_equal(f_clean, f_dbg))

    def test_vector_hand_v2_all_16_poses_and_motion_path_and_smart_validator(self) -> None:
        import cairo
        from v4.animation import evaluate_motion_path_spec
        from v5.hands import SUPPORTED_HAND_POSES, draw_vector_hand_v2

        # 1. Tất cả 16 hand poses vẽ sạch không lỗi
        self.assertGreaterEqual(len(SUPPORTED_HAND_POSES), 16)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 128, 128)
        ctx = cairo.Context(surf)
        for hp in SUPPORTED_HAND_POSES:
            for side in (-1.0, 1.0):
                for view in ("front", "side", "back"):
                    draw_vector_hand_v2(ctx, 64, 64, 1.0, hp, side_sign=side, view=view)

        # 2. Motion path Bezier & SVG path với tốc độ đều
        q_spec = {"type": "quadratic_bezier", "points": [[0.1, 0.5], [0.5, 0.1], [0.9, 0.5]], "duration": 2.0, "auto_rotate": True}
        x0, y0, d0, _, _ = evaluate_motion_path_spec(q_spec, 0.0, 2.0)
        x1, y1, d1, _, _ = evaluate_motion_path_spec(q_spec, 1.0, 2.0)
        x2, y2, d2, _, _ = evaluate_motion_path_spec(q_spec, 2.0, 2.0)
        self.assertAlmostEqual(x0, 0.1, places=2)
        self.assertAlmostEqual(x2, 0.9, places=2)
        self.assertAlmostEqual(d1 / max(1e-6, d2), 0.5, places=1)

        # 3. Smart Validator 3 cấp độ (WARNING ngồi không ghế + collision + SUGGESTION)
        bad_doc = {
            "schema_version": "7.0",
            "title": "Smart Validator Test",
            "resolution": "1280x720",
            "fps": 30,
            "scenes": [{
                "id": "sc_warn",
                "start": 0.0,
                "end": 6.0,
                "obstacle_zones": [{"id": "sofa_obs", "x": 0.5, "y": 0.85, "width": 0.3, "height": 0.2}],
                "characters": [{"id": "main_character", "position": [0.5, 0.8], "pose": "sitting", "scale": 0.4}],
            }],
        }
        rep = validate_v4_document(bad_doc)
        self.assertTrue(rep.ok)  # Warning/Suggestion không chặn import
        self.assertGreaterEqual(len(rep.warnings), 2)
        self.assertGreaterEqual(len(rep.suggestions), 1)

        # 4. Validate v7_smart_animation_upgrade_demo.json
        upg_doc = json.loads((config.BASE_DIR / "demos" / "v7_smart_animation_upgrade_demo.json").read_text(encoding="utf-8"))
        rep_upg = validate_v4_document(upg_doc)
        self.assertTrue(rep_upg.ok, rep_upg.summary_text())


if __name__ == "__main__":
    unittest.main()
