"""Kiểm thử V5: Anti-Jitter pixel consistency, Main Character rig, Dynamic SVG, và Audio validation."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

import character
import renderer
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v5.main_character_rig import draw_main_character


class TestV5Engine(unittest.TestCase):
    def test_static_mode_zero_pixel_delta(self):
        """Test A: Nhân vật static tại các timestamp khác nhau phải cho ra pixel giống hệt nhau 100%."""
        times = [0.0, 0.5, 1.5, 3.55, 7.2, 9.9]
        base_arr = None
        for t in times:
            img = character.draw_character(char_id="main_character", pose="static", expression="neutral", t=t, scale=1.5)
            arr = np.asarray(img)
            if base_arr is None:
                base_arr = arr
            else:
                self.assertTrue(np.array_equal(base_arr, arr), f"Phát hiện pixel thay đổi khi static tại t={t}")

    def test_idle_mode_foot_and_anchor_locked(self):
        """Test B: Nhân vật idle phải giữ nguyên tọa độ bàn chân (foot lock) và ổn định khi không chớp mắt."""
        _, a0 = draw_main_character(pose="idle", expression="happy", t=0.1, scale=1.4)
        _, a1 = draw_main_character(pose="idle", expression="happy", t=1.2, scale=1.4)
        self.assertEqual(a0["foot"], a1["foot"])
        self.assertEqual(a0["l_foot"], a1["l_foot"])
        self.assertEqual(a0["r_foot"], a1["r_foot"])

    def test_missing_audio_raises_clear_error(self):
        """Kiểm thử audio path không tồn tại phải báo lỗi rõ ràng."""
        with self.assertRaises(FileNotFoundError):
            renderer.inspect_audio_file("nonexistent_audio_file_12345.wav")

    def test_dynamic_scene_no_template_with_svg_npc_and_keyframes(self):
        """Kiểm thử dựng cảnh mới hoàn toàn bằng JSON + SVG + main_character + NPC + keyframe."""
        doc = {
            "schema_version": "5.0",
            "title": "Dynamic V5 Test",
            "resolution": "1280x720",
            "fps": 30,
            "assets": {
                "custom_phone": {
                    "type": "svg",
                    "width": 0.09,
                    "height": 0.14,
                    "svg": "<svg viewBox='0 0 80 120'><rect x='14' y='8' width='52' height='104' rx='10' fill='#1e293b' stroke='#111' stroke-width='4'/><rect x='20' y='18' width='40' height='78' rx='4' fill='#38bdf8'/></svg>",
                }
            },
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 4.0,
                    "background_color": "#eef2f8",
                    "characters": [
                        {"id": "main_character", "pose": "static", "expression": "curious", "position": [0.3, 0.86], "scale": 1.4, "facing": "front"},
                        {"id": "npc_friend", "pose": "idle", "expression": "happy", "position": [0.7, 0.86], "scale": 1.35, "facing": "left", "shirt_color": "#10b981"},
                    ],
                    "objects": [
                        {"id": "floor", "type": "rect", "x": 0.5, "y": 0.9, "width": 1.0, "height": 0.2, "fill": "#cbd5e1", "z_index": -5},
                        {"id": "phone_att", "asset_id": "custom_phone", "attach": {"target_id": "main_character", "anchor": "r_hand"}, "z_index": 120},
                        {"id": "pulse_dot", "type": "circle", "x": 0.5, "y": 0.4, "radius": 0.04, "fill": "#f59e0b"},
                    ],
                    "animations": [
                        {"target_id": "pulse_dot", "property": "x", "keyframes": [{"t": 0.0, "value": 0.35}, {"t": 3.0, "value": 0.65}]}
                    ],
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        rng = np.random.default_rng(42)
        frame0 = render_v4_scene_frame(doc, doc["scenes"][0], None, 1280, 720, 0.0, 0.0, 0.0, rng)
        frame1 = render_v4_scene_frame(doc, doc["scenes"][0], None, 1280, 720, 2.0, 2.0, 0.5, rng)
        self.assertEqual(frame0.shape, (720, 1280, 3))
        self.assertFalse(np.array_equal(frame0, frame1))


    def test_hero_and_npc_are_visually_distinct_and_npc_static_no_jitter(self):
        """HERO và NPC phải khác biệt rõ rệt; NPC static không được rung giữa các frame."""
        hero_img = character.draw_character(char_id="main_character", pose="static", expression="happy", t=0.0, scale=1.4)
        npc1_t0 = character.draw_character(char_id="npc_adult_male_01", pose="static", expression="happy", t=0.0, scale=1.4)
        npc1_t5 = character.draw_character(char_id="npc_adult_male_01", pose="static", expression="happy", t=5.2, scale=1.4)
        npc2 = character.draw_character(char_id="npc_adult_female_01", pose="static", expression="happy", t=0.0, scale=1.4)
        self.assertTrue(np.array_equal(np.asarray(npc1_t0), np.asarray(npc1_t5)), "NPC static không được thay đổi pixel!")
        self.assertFalse(np.array_equal(np.asarray(hero_img), np.asarray(npc1_t0)), "NPC không được giống HERO!")
        self.assertFalse(np.array_equal(np.asarray(npc1_t0), np.asarray(npc2)), "Các NPC phải có ngoại hình khác nhau!")

    def test_subtitle_burns_in_from_audio_timeline(self):
        """Kiểm thử phụ đề từ audio_timeline (timeline_simple.json) tự động burn-in lên frame."""
        doc = {
            "schema_version": "5.0",
            "title": "Sub Test",
            "resolution": "1280x720",
            "fps": 30,
            "audio_timeline": "TOOL_VOICE_2D/output/smartphones_v5_demo/timeline_simple.json",
            "scenes": [{"id": "s1", "start": 0.0, "end": 4.0, "background_color": "#ffffff"}],
        }
        rng = np.random.default_rng(1)
        f_with_sub = render_v4_scene_frame(doc, doc["scenes"][0], None, 1280, 720, 1.0, 1.0, 0.25, rng)
        doc_off = {**doc, "subtitle_settings": {"burn_in": False}}
        f_no_sub = render_v4_scene_frame(doc_off, doc_off["scenes"][0], None, 1280, 720, 1.0, 1.0, 0.25, rng)
        self.assertFalse(np.array_equal(f_with_sub, f_no_sub), "Phụ đề phải hiển thị khi burn_in mặc định bật!")


if __name__ == "__main__":
    unittest.main()

