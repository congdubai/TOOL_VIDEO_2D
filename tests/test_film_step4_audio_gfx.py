"""Unit tests for Cinematic Story Step 4: Audio Auto-Ducking, Ambience & 3 In-Scene Graphics."""

from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path
import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v_film.dialogue import mix_project_audio
from v_film.graphics_25d import SUPPORTED_FILM_GRAPHICS, render_film_graphics_overlay


def _write_tone_wav(path: Path, dur_s: float, freq: float, amp: float = 0.6, sr: int = 44100) -> None:
    t = np.linspace(0.0, dur_s, int(sr * dur_s), endpoint=False)
    sig = (np.sin(2.0 * np.pi * freq * t) * amp * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(sig.tobytes())


class TestFilmStep4AudioGraphics(unittest.TestCase):
    def test_bgm_auto_ducks_during_dialogue(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            bgm_wav = tdir / "bgm.wav"
            dlg_wav = tdir / "dlg.wav"
            out_wav = tdir / "mixed.wav"
            # Constant 220Hz BGM for 4s, silent dialogue clip (amplitude 0.001) at t=1.5..2.5s so we directly measure BGM ducking!
            _write_tone_wav(bgm_wav, 4.0, 220.0, amp=0.5)
            _write_tone_wav(dlg_wav, 1.0, 440.0, amp=0.001)
            doc = {
                "title": "Duck Test",
                "style": "film",
                "audio_volume": 0.8,
                "bgm_duck_level": 0.25,
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 4.0,
                        "dialogue": [
                            {"speaker": "main_character", "t": 1.5, "text": "Hi", "audio": str(dlg_wav)}
                        ],
                    }
                ],
            }
            mixed_path = mix_project_audio(doc, base_audio_path=str(bgm_wav), out_wav=out_wav)
            self.assertIsNotNone(mixed_path)
            with wave.open(str(mixed_path), "rb") as wf:
                sr = wf.getframerate()
                pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
                mono = pcm[::wf.getnchannels()]
            rms_unducked = float(np.sqrt(np.mean(mono[int(0.3 * sr):int(1.0 * sr)] ** 2)))
            rms_ducked = float(np.sqrt(np.mean(mono[int(1.7 * sr):int(2.3 * sr)] ** 2)))
            # Must duck by at least 60% (ratio < 0.40) during speech!
            self.assertLess(rms_ducked / max(1e-6, rms_unducked), 0.40)

    def test_all_3_in_scene_graphics_render_and_validate(self) -> None:
        items = [
            {"type": "probability_card", "t": 0.0, "duration": 2.0, "title": "SUCCESS", "from_value": 12, "to_value": 94, "unit": "%", "cost_text": "-1 DAY"},
            {"type": "phone_notification", "t": 0.0, "duration": 2.0, "app": "MAIL", "title": "HR Update", "message": "We regret to inform you..."},
            {"type": "days_lost_counter", "t": 0.0, "duration": 2.0, "label": "LIFESPAN", "from_days": 0, "to_days": -1},
        ]
        ov = render_film_graphics_overlay(items, 1280, 720, 1.0, 2.0)
        self.assertIsNotNone(ov)
        arr = np.asarray(ov)
        self.assertGreater(int(np.count_nonzero(arr[:, :, 3] > 200)), 50000)

        doc = {
            "title": "Gfx Valid",
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                {
                    "id": "s1",
                    "style": "film",
                    "set_id": "bedroom",
                    "start": 0.0,
                    "end": 2.0,
                    "cinematic_25d": {"bg_blur": 6.0},
                    "film_graphics": items,
                    "characters": [{"id": "main_character", "spot": "desk"}],
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())
        fr = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, 1.0, 1.0, 0.5, np.random.default_rng(4))
        self.assertEqual(fr.shape, (360, 640, 3))

    def test_validator_rejects_unknown_film_graphics_type_and_field(self) -> None:
        bad_doc = {
            "title": "Bad Gfx",
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                {
                    "id": "s1",
                    "style": "film",
                    "start": 0.0,
                    "end": 2.0,
                    "film_graphics": [
                        {"type": "hologram_unknown", "t": 0.0},
                        {"type": "probability_card", "t": 0.0, "unknown_key_xyz": 123},
                    ],
                    "characters": [{"id": "main_character"}],
                }
            ],
        }
        rep = validate_v4_document(bad_doc)
        self.assertFalse(rep.ok)
        fields = [e.field for e in rep.errors]
        self.assertIn("film_graphics.type", fields)
        self.assertIn("film_graphics.unknown_key_xyz", fields)

    def test_sad_walk_steps_without_cache_freeze_and_3d_high_angle_city(self) -> None:
        import character
        im_a = character.draw_character(char_id="main_character", pose="sad_walk", t=0.2, position=(300, 400), scale=1.0, facing="right", distance_px=20.0)
        im_b = character.draw_character(char_id="main_character", pose="sad_walk", t=0.8, position=(380, 400), scale=1.0, facing="right", distance_px=95.0)
        diff = float(np.mean(np.abs(np.asarray(im_a, dtype=np.float32) - np.asarray(im_b, dtype=np.float32))))
        self.assertGreater(diff, 1.5, f"sad_walk frame appeared frozen/cached (mean diff={diff:.3f})")

        doc3d = {
            "title": "City 3D High Angle",
            "schema_version": "7.0",
            "style": "film",
            "scenes": [
                {
                    "id": "s_city_3d",
                    "style": "film",
                    "space": "3d",
                    "set_id": "street",
                    "start": 0.0,
                    "end": 3.0,
                    "room_3d": {"outdoor": True, "ground_mode": "street", "time_of_day": "evening"},
                    "camera_3d": {"preset": "high_angle", "pitch_start": -28.0, "pitch_end": -25.0},
                    "characters": [{"id": "main_character", "position": [-1.5, 0.08, -1.4], "move_to": [1.0, 0.08, -1.4], "pose": "sad_walk"}],
                }
            ],
        }
        rep = validate_v4_document(doc3d)
        self.assertTrue(rep.ok, rep.summary_text())
        fr = render_v4_scene_frame(doc3d, doc3d["scenes"][0], None, 640, 360, 1.2, 1.2, 0.4, np.random.default_rng(7))
        self.assertEqual(fr.shape, (360, 640, 3))


if __name__ == "__main__":
    unittest.main()

