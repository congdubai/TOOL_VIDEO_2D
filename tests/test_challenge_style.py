"""Unit tests for style='challenge' (Chibi 100+ crowd, backgrounds, components, validator, and story invariance)."""

from __future__ import annotations

import json
import time
import unittest
from pathlib import Path

import numpy as np

from studio.vector_engine import VectorEngine
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document


class TestChallengeStyle(unittest.TestCase):
    def test_30s_challenge_sample_validates_cleanly(self) -> None:
        doc = json.loads(Path(r"D:\TOOL_VIDEO_2D\examples\test_challenge_30s.json").read_text(encoding="utf-8"))
        rep = VectorEngine().validate(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        self.assertEqual(len(rep.errors), 0)

    def test_120_chibi_crowd_renders_fast(self) -> None:
        doc = json.loads(Path(r"D:\TOOL_VIDEO_2D\examples\test_challenge_30s.json").read_text(encoding="utf-8"))
        sc = doc["scenes"][0]
        rng = np.random.default_rng(42)
        # Warm sprite cache on frame 0
        f0 = render_v4_scene_frame(doc, sc, None, 1280, 720, 0.0, 0.0, 0.0, rng)
        t0 = time.perf_counter()
        for i in range(1, 6):
            lt = i * 0.2
            render_v4_scene_frame(doc, sc, None, 1280, 720, lt, lt, lt / 2.0, rng)
        avg_ms = (time.perf_counter() - t0) * 1000.0 / 5.0
        self.assertEqual(f0.shape, (720, 1280, 3))
        self.assertLess(avg_ms, 250.0, f"120-chibi crowd took too long: {avg_ms:.1f}ms")

    def test_challenge_validator_rejects_invalid_items(self) -> None:
        bad = {
            "schema_version": "8.0",
            "style": "challenge",
            "title": "Bad Challenge",
            "scenes": [
                {
                    "id": "bad_c",
                    "style": "challenge",
                    "setting": "mars_base",
                    "start": 0.0,
                    "end": 2.0,
                    "chibis": [{"id": "c1", "hair_style": "unknown_hair", "expression": "weird_expr"}],
                    "components": [{"type": "unknown_widget"}],
                }
            ],
        }
        rep = validate_v4_document(bad)
        self.assertFalse(rep.ok)
        fields = {e.field for e in rep.errors}
        self.assertIn("setting", fields)
        self.assertIn("hair_style", fields)
        self.assertIn("expression", fields)
        self.assertIn("components.type", fields)


if __name__ == "__main__":
    unittest.main()

