"""Kiểm thử hồi quy cho TOOL_VIDEO_2D V6 Hybrid AI Image & Vector Animation System."""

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
from v6.art_direction import StyleDirection
from v6.asset_library import (
    apply_custom_mask_to_asset,
    compute_asset_content_hash,
    delete_asset_cache,
    find_existing_asset_image,
    import_external_asset,
    load_asset_metadata,
)
from v6.interaction import INTERACTION_TO_POSE, resolve_character_interaction
from v6.sdxl_profiles import get_model_profile, list_model_profiles, resolve_vram_fallback_chain


class TestV6HybridSystem(unittest.TestCase):
    def test_sdxl_profiles_and_vram_fallback_chain(self) -> None:
        profiles = {p["profile_id"]: p for p in list_model_profiles()}
        self.assertIn("sdxl_standard", profiles)
        self.assertIn("lightning_8step", profiles)
        self.assertIn("lightning_4step", profiles)
        # Lightning phải dùng CFG=1.0 và trailing spacing, không dùng CFG=7.5 của SDXL Base
        self.assertEqual(profiles["lightning_8step"]["guidance_scale"], 1.0)
        self.assertEqual(profiles["lightning_8step"]["timestep_spacing"], "trailing")
        self.assertEqual(profiles["lightning_4step"]["steps"], 4)
        self.assertTrue(profiles["lightning_8step"]["commercial_allowed"])

        chain_6gb = resolve_vram_fallback_chain(None, free_vram_gb=5.2)
        self.assertEqual(chain_6gb[0], "sequential_cpu_offload")
        self.assertIn("sequential_cpu_offload_sliced", chain_6gb)
        _ = get_model_profile("standard")

    def test_art_direction_and_content_hash_cache_reuse(self) -> None:
        sd = StyleDirection.from_dict({"cartoon_style": "2D flat vector cartoon"})
        prompt = sd.build_prompt("cozy bedroom", is_prop=False)
        neg = sd.build_negative_prompt(is_prop=True)
        self.assertIn("2D flat vector cartoon", prompt)
        self.assertIn("photorealistic", neg)

        h1 = compute_asset_content_hash(
            model_profile="sdxl_standard",
            prompt=prompt,
            negative_prompt=neg,
            seed=42,
            width=1344,
            height=768,
            scheduler="EulerDiscreteScheduler",
            steps=25,
            guidance_scale=7.5,
        )
        h2 = compute_asset_content_hash(
            model_profile="sdxl_standard",
            prompt=prompt,
            negative_prompt=neg,
            seed=43,
            width=1344,
            height=768,
            scheduler="EulerDiscreteScheduler",
            steps=25,
            guidance_scale=7.5,
        )
        self.assertNotEqual(h1, h2)

    def test_external_import_mask_and_hybrid_render_with_interaction(self) -> None:
        tmp_bg = config.CACHE_DIR / "_test_v6_bg.png"
        tmp_prop = config.CACHE_DIR / "_test_v6_chair.png"
        Image.new("RGB", (640, 360), (225, 238, 250)).save(tmp_bg, "PNG")
        Image.new("RGBA", (200, 240), (180, 110, 60, 255)).save(tmp_prop, "PNG")

        try:
            import_external_asset(asset_id="test_v6_bg", source_path=tmp_bg, category="backgrounds")
            import_external_asset(
                asset_id="test_v6_chair",
                source_path=tmp_prop,
                category="transparent_props",
                metadata={"seat_anchor": [0.5, 0.55], "ground_contact": [0.5, 0.95], "pivot": [0.5, 1.0]},
            )
            self.assertIsNotNone(find_existing_asset_image("test_v6_bg", category="backgrounds"))
            apply_custom_mask_to_asset("test_v6_chair", Image.new("L", (200, 240), 200))
            meta = load_asset_metadata("test_v6_chair")
            self.assertEqual(meta["seat_anchor"], [0.5, 0.55])

            doc = {
                "schema_version": "6.0",
                "title": "V6 Unit Hybrid Test",
                "resolution": "640x360",
                "fps": 15,
                "scenes": [
                    {
                        "id": "sc_hybrid",
                        "start": 0.0,
                        "end": 1.0,
                        "render_mode": "hybrid",
                        "background": {"ai_asset": {"asset_id": "test_v6_bg"}},
                        "ai_props": [
                            {
                                "id": "chair_1",
                                "asset_id": "test_v6_chair",
                                "x": 0.5,
                                "y": 0.88,
                                "width": 0.25,
                                "height": 0.4,
                                "split_front_y_ratio": 0.6,
                            }
                        ],
                        "characters": [
                            {
                                "id": "main_character",
                                "interaction": "sit_on_chair",
                                "interact_with": "chair_1",
                                "facing": "right",
                            }
                        ],
                    }
                ],
            }
            self.assertTrue(is_v4_document(doc))
            rep = validate_v4_document(doc)
            self.assertTrue(rep.ok, rep.summary_text())

            _, frame_iter, total = generate_v4_frames(doc, preview_seconds=0.2)
            frames = list(frame_iter)
            self.assertGreaterEqual(len(frames), 1)
            self.assertEqual(frames[0][1].shape, (360, 640, 3))
        finally:
            delete_asset_cache("test_v6_bg")
            delete_asset_cache("test_v6_chair")
            tmp_bg.unlink(missing_ok=True)
            tmp_prop.unlink(missing_ok=True)

    def test_all_character_interactions_resolve_cleanly(self) -> None:
        prop = {"x": 500.0, "y": 600.0, "width": 200.0, "height": 220.0, "z_index": 20}
        for action in INTERACTION_TO_POSE:
            res = resolve_character_interaction({"id": "hero", "interaction": action}, prop)
            self.assertIn("pose", res)

    def test_vector_props_render_and_split_occlusion_layers(self) -> None:
        from v6.vector_props import render_vector_prop
        for kind in ("vector_bed", "vector_chair", "vector_table"):
            img = render_vector_prop(kind, 240, 200, part="full")
            self.assertEqual(img.mode, "RGBA")
            self.assertEqual(img.size, (240, 200))
        front = render_vector_prop("vector_table", 240, 200, part="front")
        self.assertIsNotNone(front.getbbox())

    def test_v6_api_endpoints_and_schema_export(self) -> None:
        schema_path = export_v4_json_schema()
        schema_data = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(schema_data["version"], "6.0")
        self.assertIn("hybrid", schema_data["supported_render_modes"])

        client = TestClient(api_server.app)
        r_prof = client.get("/api/v6/profiles")
        self.assertEqual(r_prof.status_code, 200)
        self.assertEqual(len(r_prof.json()["profiles"]), 3)

        r_lib = client.get("/api/v6/library")
        self.assertEqual(r_lib.status_code, 200)
        self.assertIn("backgrounds", r_lib.json()["library"])


if __name__ == "__main__":
    unittest.main()

