"""Kiểm thử toàn diện Multi-Engine Studio & Chibi Engine (Section 24)."""

from __future__ import annotations

import json
import unittest

import numpy as np

import config
from studio.asset_catalog import build_asset_catalog
from studio.asset_manager import AssetManager
from studio.demo_assets_generator import ensure_chibi_demo_assets
from studio.engine_base import detect_engine_from_json, get_engine, list_engines
import studio.chibi_engine  # noqa: F401
import studio.vector_engine  # noqa: F401


class TestMultiEngineChibiStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.am = ensure_chibi_demo_assets()
        cls.demo_doc = json.loads((config.BASE_DIR / "demos" / "chibi_story_60s_demo.json").read_text(encoding="utf-8"))

    def test_engine_registry_and_legacy_vector_detection(self) -> None:
        ids = {e["id"] for e in list_engines()}
        self.assertIn("vector", ids)
        self.assertIn("chibi", ids)
        self.assertEqual(detect_engine_from_json({"scenes": []}), "vector")
        self.assertEqual(detect_engine_from_json({"engine": "chibi", "scenes": []}), "chibi")

    def test_chibi_validation_and_missing_asset_detection(self) -> None:
        eng = get_engine("chibi")
        eng.initialize(asset_manager=self.am)
        rep = eng.validate(self.demo_doc, asset_manager=self.am)
        self.assertTrue(rep.ok, rep.summary_text())

        bad_doc = {
            "engine": "chibi",
            "schema_version": "1.0",
            "project": {"title": "Bad", "width": 1280, "height": 720, "fps": 30},
            "scenes": [{"id": "s1", "duration": 3, "background": {"asset": "non_existent_bg"}}],
        }
        rep_bad = eng.validate(bad_doc, asset_manager=self.am)
        self.assertFalse(rep_bad.ok)
        self.assertTrue(any("non_existent_bg" in i.reason for i in rep_bad.errors))

    def test_deterministic_rendering_and_prop_transfer_and_camera(self) -> None:
        eng = get_engine("chibi")
        eng.initialize(asset_manager=self.am)
        eng.load_project(self.demo_doc)
        eng.load_assets(self.am)

        # Deterministic render at same timestamp (t=15.0s trong scene 3)
        f1 = eng.render_frame(15.0, width=640, height=360)
        f2 = eng.seek(15.0)
        f2_small = eng.render_frame(15.0, width=640, height=360)
        self.assertEqual(f1.shape, (360, 640, 3))
        self.assertTrue(np.array_equal(f1, f2_small))
        self.assertEqual(f2.shape, (1080, 1920, 3))

        # Scene 4 (t=21..29s): prop transfer & Scene 5 (t=29..37s): fire/smoke/shocked
        f_xfer = eng.render_frame(24.0, width=640, height=360)
        f_fx = eng.render_frame(31.5, width=640, height=360)
        self.assertEqual(f_xfer.shape, (360, 640, 3))
        self.assertEqual(f_fx.shape, (360, 640, 3))
        eng.dispose()

    def test_asset_catalog_and_export_preview_mp4(self) -> None:
        cat = build_asset_catalog(self.am)
        self.assertIn("chibi", cat)
        self.assertIn("vector", cat)
        self.assertTrue(any(c["id"] == "chibi_monk" for c in cat["chibi"]["characters"]))

        eng = get_engine("chibi")
        eng.initialize(asset_manager=self.am)
        eng.load_project(self.demo_doc)
        eng.load_assets(self.am)
        mp4 = eng.export(preview_seconds=2.0, width=640, height=360, fps=15)
        self.assertTrue(mp4.exists())
        self.assertGreater(mp4.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()

