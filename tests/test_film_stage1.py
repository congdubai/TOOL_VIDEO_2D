"""Unit & integration tests for Film style Stage 1 (style='film', dialogue lipsync 2D+3D, audio mix)."""

from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from v4.schema_v4 import is_v4_document, validate_v4_document
from v4.scene_graph import render_v4_scene_frame
from v_film.dialogue import (
    compute_mouth_track_from_audio,
    extract_dialogue_subtitle_cues,
    mix_project_audio,
    resolve_scene_dialogue_state,
)


def _write_speech_burst_wav(path: Path, dur_sec: float = 1.6, burst_ranges: list[tuple[float, float]] | None = None, sr: int = 22050, freq: float = 220.0) -> None:
    """Create a synthetic speech-like WAV with clear active bursts and silent gaps."""
    n = int(round(dur_sec * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    sig = np.zeros(n, dtype=np.float32)
    for b0, b1 in (burst_ranges or [(0.15, 0.65), (0.95, 1.45)]):
        m = (t >= b0) & (t <= b1)
        # Modulated harmonic tone simulating syllable energy
        sig[m] = 0.65 * np.sin(2.0 * np.pi * freq * t[m]) * (0.65 + 0.35 * np.sin(2.0 * np.pi * 6.0 * t[m]))
    pcm = np.clip(sig * 32767.0, -32768.0, 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


class TestFilmStage1(unittest.TestCase):
    def test_schema_accepts_film_and_validates_dialogue(self) -> None:
        doc = {
            "title": "Film_Test",
            "style": "film",
            "resolution": "1280x720",
            "fps": 24,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 4.0,
                    "background": {"template": "cafe"},
                    "characters": [
                        {"id": "main_character", "position": [0.32, 0.85], "facing": "right"},
                        {"id": "npc_girlfriend", "position": [0.68, 0.85], "facing": "left"},
                    ],
                    "dialogue": [
                        {"speaker": "npc_girlfriend", "t": 0.2, "text": "We need to talk.", "emotion": "sad"},
                    ],
                }
            ],
        }
        self.assertTrue(is_v4_document(doc))
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

        # Invalid emotion and out-of-range t must fail validation
        bad_doc = {
            **doc,
            "scenes": [{
                **doc["scenes"][0],
                "dialogue": [{"speaker": "npc_girlfriend", "t": 9.5, "text": "Late", "emotion": "nonexistent_emo"}],
            }],
        }
        bad_rep = validate_v4_document(bad_doc)
        self.assertFalse(bad_rep.ok)
        self.assertGreaterEqual(len(bad_rep.errors), 2)

    def test_audio_rms_exact_fps_and_exclusive_speaker_lipsync(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            wav_a = td_p / "line_a.wav"
            wav_b = td_p / "line_b.wav"
            _write_speech_burst_wav(wav_a, dur_sec=1.5, burst_ranges=[(0.2, 0.7), (0.9, 1.35)], freq=210.0)
            _write_speech_burst_wav(wav_b, dur_sec=1.4, burst_ranges=[(0.15, 0.65), (0.85, 1.25)], freq=310.0)

            # Verify exact FPS track lengths for both 24 FPS and 30 FPS
            tr24, dur24 = compute_mouth_track_from_audio(wav_a, fps=24)
            tr30, dur30 = compute_mouth_track_from_audio(wav_a, fps=30)
            self.assertAlmostEqual(dur24, 1.5, places=2)
            self.assertEqual(len(tr24), 36)
            self.assertEqual(len(tr30), 45)
            # Silent start (t=0.05s) -> closed; mid-burst (t=0.45s) -> open
            self.assertEqual(float(tr24[1]), 0.0)
            self.assertGreater(float(tr24[11]), 0.35)

            doc = {
                "title": "Film_2Speaker",
                "style": "film",
                "resolution": "960x540",
                "fps": 24,
                "_base_dir": str(td_p),
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 4.0,
                        "background": {"template": "cafe"},
                        "characters": [
                            {"id": "main_character", "position": [0.32, 0.86], "facing": "right", "expression": "neutral"},
                            {"id": "npc_girlfriend", "position": [0.68, 0.86], "facing": "left", "expression": "neutral"},
                        ],
                        "dialogue": [
                            {"speaker": "npc_girlfriend", "t": 0.2, "text": "We need to talk.", "audio": "line_a.wav", "emotion": "sad"},
                            {"speaker": "main_character", "t": 2.0, "text": "Wait, what happened?", "audio": "line_b.wav", "emotion": "worried"},
                        ],
                    }
                ],
            }
            sc = doc["scenes"][0]

            # During girlfriend's speech burst (t = 0.2 + 0.45 = 0.65s): ONLY girlfriend opens mouth
            st1 = resolve_scene_dialogue_state(doc, sc, local_t=0.65, fps=24)
            self.assertEqual(st1.active_speaker, "npc_girlfriend")
            self.assertGreater(st1.mouth_open_by_char["npc_girlfriend"], 0.35)
            self.assertEqual(st1.mouth_open_by_char["main_character"], 0.0)
            self.assertEqual(st1.emotion_by_char.get("npc_girlfriend"), "sad")

            # During hero's speech burst (t = 2.0 + 0.40 = 2.40s): ONLY main_character opens mouth
            st2 = resolve_scene_dialogue_state(doc, sc, local_t=2.40, fps=24)
            self.assertEqual(st2.active_speaker, "main_character")
            self.assertGreater(st2.mouth_open_by_char["main_character"], 0.35)
            self.assertEqual(st2.mouth_open_by_char["npc_girlfriend"], 0.0)

            # Subtitle cues extracted cleanly from dialogue[]
            cues = extract_dialogue_subtitle_cues(doc)
            self.assertEqual(len(cues), 2)
            self.assertEqual(cues[0]["text"], "We need to talk.")
            self.assertEqual(cues[1]["text"], "Wait, what happened?")

            # Audio mixer places both dialogue clips at exact timestamps
            mixed_path = mix_project_audio(doc, out_wav=td_p / "mixed.wav")
            self.assertIsNotNone(mixed_path)
            with wave.open(str(mixed_path), "rb") as wf:
                sr = wf.getframerate()
                pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).reshape(-1, 2).mean(axis=1)
            # Energy at 0.65s (line_a) and 2.40s (line_b), silence at 1.85s (between lines)
            e_a = float(np.sqrt(np.mean(pcm[int(0.60 * sr):int(0.70 * sr)] ** 2)))
            e_gap = float(np.sqrt(np.mean(pcm[int(1.80 * sr):int(1.90 * sr)] ** 2)))
            e_b = float(np.sqrt(np.mean(pcm[int(2.35 * sr):int(2.45 * sr)] ** 2)))
            self.assertGreater(e_a, 2000.0)
            self.assertLess(e_gap, 10.0)
            self.assertGreater(e_b, 2000.0)

    def test_2d_and_3d_film_frames_render_with_lipsync(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            wav_a = td_p / "talk.wav"
            _write_speech_burst_wav(wav_a, dur_sec=1.2, burst_ranges=[(0.2, 1.0)], freq=260.0)

            for space_mode in ("2d", "3d"):
                doc = {
                    "title": f"Film_{space_mode}",
                    "style": "film",
                    "resolution": "640x360",
                    "fps": 30,
                    "_base_dir": str(td_p),
                    "scenes": [
                        {
                            "id": f"s_{space_mode}",
                            "space": space_mode,
                            "start": 0.0,
                            "end": 2.0,
                            "background": {"template": "cafe"},
                            "room_3d": {"preset": "warm_home"} if space_mode == "3d" else None,
                            "characters": [
                                {
                                    "id": "main_character",
                                    "position": [-0.8, 0.0, 0.2] if space_mode == "3d" else [0.35, 0.86],
                                    "facing": "right",
                                },
                                {
                                    "id": "npc_girlfriend",
                                    "position": [0.8, 0.0, 0.2] if space_mode == "3d" else [0.65, 0.86],
                                    "facing": "left",
                                },
                            ],
                            "dialogue": [
                                {"speaker": "main_character", "t": 0.2, "text": "Are you sure?", "audio": "talk.wav"},
                            ],
                        }
                    ],
                }
                rng = np.random.default_rng(7)
                # Silent frame (t=0.05) vs active speech frame (t=0.60) must differ (mouth opens + subtitle appears)
                f_quiet = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, 0.05, 0.05, 0.025, rng)
                f_talk = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, 0.60, 0.60, 0.30, rng)
                self.assertEqual(f_quiet.shape, (360, 640, 3))
                self.assertEqual(f_talk.shape, (360, 640, 3))
                self.assertGreater(float(np.abs(f_talk.astype(np.int16) - f_quiet.astype(np.int16)).mean()), 0.5)


if __name__ == "__main__":
    unittest.main()

