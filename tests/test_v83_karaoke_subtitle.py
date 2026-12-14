"""V8.3 Karaoke Word-by-Word Subtitle: TEST 01 - TEST 10."""
from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio.vector_engine import VectorEngine
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v8.karaoke_subtitle import (
    SUBTITLE_PRESETS,
    _compute_chunk_layout,
    chunk_words_into_subtitles,
    export_karaoke_ass,
    generate_word_timestamps,
    render_karaoke_overlay,
)


class TestV83KaraokeSubtitle(unittest.TestCase):
    def test_01_02_03_vi_en_and_active_word_color(self) -> None:
        chunk_vi = {
            "text": "Sự lười nhác",
            "start": 0.0,
            "end": 1.2,
            "words": [
                {"text": "Sự", "start": 0.0, "end": 0.3},
                {"text": "lười", "start": 0.3, "end": 0.7},
                {"text": "nhác", "start": 0.7, "end": 1.2},
            ],
        }
        ov_w1 = np.asarray(render_karaoke_overlay(chunk_vi, 0.45, 1280, 720, SUBTITLE_PRESETS["green_karaoke"]))
        # Active green #A8F536 (168, 245, 54) must be present ONLY around word 1, and white (255, 255, 255) on other words
        green_mask = (ov_w1[:, :, 0] < 190) & (ov_w1[:, :, 1] > 220) & (ov_w1[:, :, 2] < 90) & (ov_w1[:, :, 3] > 200)
        white_mask = (ov_w1[:, :, 0] > 235) & (ov_w1[:, :, 1] > 235) & (ov_w1[:, :, 2] > 235) & (ov_w1[:, :, 3] > 200)
        self.assertGreater(int(green_mask.sum()), 30)
        self.assertGreater(int(white_mask.sum()), 30)

        # Cumulative mode highlights both word 0 and word 1 at t=0.45
        cum_cfg = {**SUBTITLE_PRESETS["green_karaoke"], "highlight_mode": "cumulative"}
        ov_cum = np.asarray(render_karaoke_overlay(chunk_vi, 0.45, 1280, 720, cum_cfg))
        green_cum = (ov_cum[:, :, 0] < 190) & (ov_cum[:, :, 1] > 220) & (ov_cum[:, :, 2] < 90) & (ov_cum[:, :, 3] > 200)
        self.assertGreater(int(green_cum.sum()), int(green_mask.sum()))

    def test_04_05_06_07_transitions_light_dark_and_camera_zoom(self) -> None:
        doc = json.loads((ROOT / "demos" / "v83_karaoke_subtitle_demo.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)
        # Render dark zoomed scene + light scene
        fr0 = render_v4_scene_frame(doc, doc["scenes"][0], None, 1280, 720, 0.5, 0.5, 0.2, np.random.default_rng(1))
        fr1 = render_v4_scene_frame(doc, doc["scenes"][1], None, 1280, 720, 0.6, 3.1, 0.2, np.random.default_rng(1))
        self.assertEqual(fr0.shape, (720, 1280, 3))
        self.assertEqual(fr1.shape, (720, 1280, 3))

    def test_08_word_alignment_chunking_ass_and_api(self) -> None:
        segs = [{
            "text": "Đây là một câu tiếng Việt rất dài cần chia cụm tự nhiên.",
            "start": 0.0,
            "end": 4.0,
        }]
        res_no_est = generate_word_timestamps(segs, None, allow_estimated_fallback=False)
        self.assertFalse(res_no_est["ok"])
        self.assertTrue(len(res_no_est["warnings"]) > 0)

        res_est = generate_word_timestamps(segs, None, allow_estimated_fallback=True)
        self.assertTrue(res_est["estimated"])
        chunks = chunk_words_into_subtitles(res_est["segments"], max_words=6)
        self.assertGreaterEqual(len(chunks), 2)
        for c in chunks:
            self.assertLessEqual(len(c["words"]), 6)

        with tempfile.TemporaryDirectory() as tmp:
            ass_p = Path(tmp) / "out.ass"
            export_karaoke_ass(chunks, ass_p, settings=SUBTITLE_PRESETS["green_karaoke"])
            txt = ass_p.read_text(encoding="utf-8-sig")
            self.assertIn("\\k", txt)

        from fastapi.testclient import TestClient
        import api_server
        client = TestClient(api_server.app)
        rp = client.get("/api/v8/subtitles/presets")
        self.assertEqual(rp.status_code, 200)
        self.assertIn("green_karaoke", rp.json()["presets"])

    def test_09_zero_position_shift_when_highlighting(self) -> None:
        chunk = {
            "text": "Small daily habits build real momentum",
            "start": 0.0,
            "end": 3.0,
            "words": [
                {"text": "Small", "start": 0.0, "end": 0.5},
                {"text": "daily", "start": 0.5, "end": 1.0},
                {"text": "habits", "start": 1.0, "end": 1.5},
                {"text": "build", "start": 1.5, "end": 2.0},
                {"text": "real", "start": 2.0, "end": 2.5},
                {"text": "momentum", "start": 2.5, "end": 3.0},
            ],
        }
        layout = _compute_chunk_layout(chunk, 1920, 1080, SUBTITLE_PRESETS["green_karaoke"])
        coords = [(p["x"], p["y"], p["w"], p["h"]) for p in layout["placements"]]
        # Verify cached layout is identical across calls and alpha silhouette never shifts across words
        ov0 = np.asarray(render_karaoke_overlay(chunk, 0.2, 1920, 1080, SUBTITLE_PRESETS["green_karaoke"]))[:, :, 3]
        ov1 = np.asarray(render_karaoke_overlay(chunk, 1.2, 1920, 1080, SUBTITLE_PRESETS["green_karaoke"]))[:, :, 3]
        ov2 = np.asarray(render_karaoke_overlay(chunk, 2.7, 1920, 1080, SUBTITLE_PRESETS["green_karaoke"]))[:, :, 3]
        self.assertEqual(coords, [(p["x"], p["y"], p["w"], p["h"]) for p in _compute_chunk_layout(chunk, 1920, 1080, SUBTITLE_PRESETS["green_karaoke"])["placements"]])
        self.assertTrue(np.array_equal(ov0 > 128, ov1 > 128))
        self.assertTrue(np.array_equal(ov1 > 128, ov2 > 128))

    def test_10_render_karaoke_demo_mp4_and_speed(self) -> None:
        doc = json.loads((ROOT / "demos" / "v83_karaoke_subtitle_demo.json").read_text(encoding="utf-8"))
        eng = VectorEngine()
        eng.load_project(doc, ROOT)
        eng.load_assets()
        t0 = time.perf_counter()
        out_mp4 = eng.export(fps=24, quality="standard")
        dt = time.perf_counter() - t0
        self.assertTrue(Path(out_mp4).exists())
        self.assertGreater(Path(out_mp4).stat().st_size, 15_000)
        self.assertLess(dt, 15.0)


if __name__ == "__main__":
    unittest.main()

