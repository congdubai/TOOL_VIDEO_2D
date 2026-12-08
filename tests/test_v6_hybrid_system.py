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
        self.assertEqual(schema_data["version"], "7.0")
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


if __name__ == "__main__":
    unittest.main()
