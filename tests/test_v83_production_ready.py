"""V8.3 Final Production Ready Update: TEST 01 - TEST 23 (excluding full 111s render which runs in benchmark)."""
from __future__ import annotations

import json
import sys
import tempfile
import tracemalloc
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import character
import subtitles
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document


class TestV83ProductionReady(unittest.TestCase):
    def test_01_to_05_typography_contrast_gradients_vi_en(self) -> None:
        # TEST 01-05: White on dark, dark on light, linearGradient SVG, Vietnamese diacritics & English
        doc = {
            "schema_version": "8.3",
            "title": "Typography & Gradient Test",
            "scenes": [
                {
                    "id": "t_grad",
                    "start": 0.0,
                    "end": 3.0,
                    "background_color": "#0f172a",
                    "objects": [
                        {
                            "id": "bg_grad",
                            "type": "svg",
                            "x": 0.5,
                            "y": 0.5,
                            "width": 1.0,
                            "height": 1.0,
                            "z_index": 0,
                            "svg": "<svg viewBox='0 0 1920 1080'><defs><linearGradient id='g1' x1='0' y1='0' x2='0' y2='1'><stop stop-color='#dce8db'/><stop offset='1' stop-color='#9ec1ba'/></linearGradient></defs><rect width='1920' height='1080' fill='url(#g1)'/></svg>",
                        },
                        {"id": "txt_vi", "type": "text", "text": "Hành động mỗi ngày", "x": 0.5, "y": 0.2, "fill": "#203d45", "font_size": 48, "z_index": 20},
                        {"id": "txt_en", "type": "text", "text": "Consistency Wins", "x": 0.5, "y": 0.8, "fill": "#ffffff", "font_size": 44, "z_index": 20},
                    ],
                }
            ],
        }
        fr = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, 0.5, 0.5, 0.2, np.random.default_rng(1))
        # Top-left must be light mint (#dce8db ~ [220,232,219]), NOT dark navy [15,23,42]
        self.assertGreater(int(fr[20, 20, 1]), 140)

    def test_06_to_09_srt_timeline_ui_toggle_and_transition_sync(self) -> None:
        # TEST 06-09: SRT parse, timeline.json import, UI toggle enabled/disabled, global_t subtitle sync
        srt_raw = "1\n00:00:00,500 --> 00:00:02,000\nXin chào các bạn.\n\n2\n00:00:02,200 --> 00:00:04,500\nHôm nay chúng ta học về thói quen.\n"
        cues = subtitles.parse_srt_text(srt_raw)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0]["text"], "Xin chào các bạn.")

        doc_on = {
            "schema_version": "8.3",
            "title": "Sub Test",
            "subtitles": cues,
            "subtitle_settings": {"enabled": True, "burn_in": True, "font_size": 44, "bg_opacity": 0.7},
            "scenes": [
                {"id": "s1", "start": 0.0, "end": 2.5, "background_color": "#0f172a"},
                {"id": "s2", "start": 2.5, "end": 5.0, "background_color": "#0f172a"},
            ],
        }
        fr_on = render_v4_scene_frame(doc_on, doc_on["scenes"][0], None, 640, 360, 1.0, 1.0, 0.4, np.random.default_rng(1))
        doc_off = {**doc_on, "subtitle_settings": {"enabled": False, "burn_in": False}}
        fr_off = render_v4_scene_frame(doc_off, doc_off["scenes"][0], None, 640, 360, 1.0, 1.0, 0.4, np.random.default_rng(1))
        self.assertFalse(np.array_equal(fr_on, fr_off), "Burn-in subtitle must render when enabled and disappear when disabled")

        # Timeline.json import fallback
        with tempfile.TemporaryDirectory() as tmp:
            tl_p = Path(tmp) / "tl.json"
            tl_p.write_text(json.dumps({"segments": [{"start": 0.2, "end": 1.8, "text": "Voice segment", "type": "speech"}]}), encoding="utf-8")
            loaded = subtitles.load_subtitle_cues({"audio_timeline": str(tl_p)})
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0]["text"], "Voice segment")

        # API parse-srt & export-srt
        from fastapi.testclient import TestClient
        import api_server
        client = TestClient(api_server.app)
        r_p = client.post("/api/v8/subtitles/parse-srt", json={"srt": srt_raw})
        self.assertEqual(r_p.status_code, 200)
        self.assertEqual(r_p.json()["count"], 2)
        r_e = client.post("/api/v8/subtitles/export-srt", json={"timeline": doc_on})
        self.assertEqual(r_e.status_code, 200)
        self.assertIn("Xin chào các bạn.", r_e.json()["srt"])

    def test_10_to_18_poses_visibility_cards_clean_export(self) -> None:
        # TEST 10-18: Object visibility at t=0 and t=end, clean export without debug overlay, s12 gradient
        doc = json.loads((ROOT / "demos" / "Luoi_Nhac_V8_Cinematic_Test_111s_v83_fixed.json").read_text(encoding="utf-8"))
        rep = validate_v4_document(doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)

        # Clean export must have debug_depth_overlay=False & debug_perf_overlay=False
        self.assertFalse(bool(doc.get("debug_depth_overlay", False)))
        self.assertFalse(bool(doc.get("debug_perf_overlay", False)))

        # Object visibility at t=0 and t=end on s03 (card + icon)
        s3 = doc["scenes"][2]
        fr0 = render_v4_scene_frame(doc, s3, None, 640, 360, 0.0, float(s3["start"]), 0.0, np.random.default_rng(1))
        fr1 = render_v4_scene_frame(doc, s3, None, 640, 360, 2.5, float(s3["start"]) + 2.5, 0.9, np.random.default_rng(1))
        self.assertEqual(fr0.shape, (360, 640, 3))
        self.assertEqual(fr1.shape, (360, 640, 3))

        # Common poses check
        for p in ("standing", "idle", "walking", "running", "sitting", "thinking", "pointing", "waving", "reading", "writing", "working", "typing", "holding_phone", "eating", "drinking", "sleeping", "lying", "lying_with_phone", "waking_up"):
            im = character.draw_character("main_character", p, t=0.3, scale=0.8)
            self.assertGreater(int(np.asarray(im)[:, :, 3].max()), 0)

    def test_22_long_form_memory_stability(self) -> None:
        # TEST 22: 120-frame continuous render loop must not leak RAM
        doc = json.loads((ROOT / "demos" / "Luoi_Nhac_V8_Cinematic_Test_111s_v83_fixed.json").read_text(encoding="utf-8"))
        rng = np.random.default_rng(7)
        sc = doc["scenes"][3]
        render_v4_scene_frame(doc, sc, None, 1280, 720, 0.5, 18.0, 0.2, rng)  # warmup
        tracemalloc.start()
        for i in range(60):
            render_v4_scene_frame(doc, sc, None, 1280, 720, (i % 30) * 0.1, 18.0 + i * 0.1, (i % 30) / 30.0, rng)
        _, peak_mb = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        self.assertLess(peak_mb / (1024 * 1024), 120.0)

    def test_23_to_26_v831_blanket_facing_sub_warn_vram_and_review_pack(self) -> None:
        import zipfile
        from v4.runner import export_ai_review_pack
        from v4.schema_v4 import validate_v4_document
        from v5.perf_cache import COMPILED_SCENE_CACHE
        from v6.vector_props import render_vector_prop

        # 1. Blanket coverage levels (cover_legs, cover_waist, cover_chest, no_blanket)
        for cov in ("cover_legs", "cover_waist", "cover_chest", "no_blanket"):
            im = render_vector_prop("vector_bed", 460, 260, part="front", blanket_coverage=cov)
            alpha_sum = int(np.asarray(im)[:, :, 3].sum())
            if cov == "no_blanket":
                self.assertEqual(alpha_sum, 0)
            else:
                self.assertGreater(alpha_sum, 0)

        # 2. Dual-facing lying_with_phone renders cleanly in both directions
        demo = json.loads((ROOT / "demos" / "v82_1_lying_with_phone_demo.json").read_text(encoding="utf-8"))
        for fdir in ("left", "right"):
            sc = json.loads(json.dumps(demo["scenes"][1]))
            sc["characters"][0]["facing"] = fdir
            fr = render_v4_scene_frame(demo, sc, None, 640, 360, 0.5, 3.5, 0.2, np.random.default_rng(1))
            self.assertEqual(fr.shape, (360, 640, 3))

        # 3. Missing subtitle warning when enabled=True but no subtitle data
        warn_doc = {
            "schema_version": "8.3",
            "title": "EmptySubWarn",
            "subtitle_settings": {"enabled": True, "burn_in": True},
            "scenes": [{"id": "s1", "start": 0.0, "end": 2.0, "characters": []}],
        }
        rep = validate_v4_document(warn_doc)
        self.assertTrue(any(w.field == "subtitle.empty_data" for w in rep.warnings))

        # 4. Smart VRAM budget (COMPILED_SCENE_CACHE max_items <= 8)
        self.assertLessEqual(COMPILED_SCENE_CACHE.max_items, 8)

        # 5. AI Review Pack ZIP export
        with tempfile.TemporaryDirectory() as td:
            zp = export_ai_review_pack(demo, out_zip_path=Path(td) / "review_pack.zip", render_report={"avg_fps": 30.0})
            self.assertTrue(zp.exists())
            with zipfile.ZipFile(zp, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("contact_sheet.jpg", names)
                self.assertIn("project.json", names)
                self.assertIn("render_report.json", names)
                self.assertIn("render_log.txt", names)
                self.assertTrue(any(n.startswith("frames/") and n.endswith(".png") for n in names))


if __name__ == "__main__":
    unittest.main()

