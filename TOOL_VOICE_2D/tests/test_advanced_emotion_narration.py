import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import app as voice_app
from core.emotion_adapter import adapt_emotion_for_engine
from core.emotion_profiles import CORE_25_EMOTIONS, load_emotion_profiles, reset_emotion_profiles, update_emotion_profile
from core.script_parser import parse_script
from core.subtitle_exporter import export_plain_txt, export_srt
from core.timeline_engine import build_sample_timeline
from engines.base_engine import EngineCapabilities


class TestAdvancedEmotionNarration(unittest.TestCase):
    def test_all_25_emotions_and_eq_tags_and_scope(self):
        lines = [f"[{emo}] Sentence for {emo}." for emo in CORE_25_EMOTIONS]
        lines.append("[pause=1.0]")
        lines.append("[emphasis] Highlighted sentence only.")
        lines.append("[speed=1.05] [pitch=-1] [volume=0.9] Adjusted line.")
        lines.append("[reset] Back to neutral.")
        res = parse_script("\n".join(lines), line_mode=True)
        self.assertEqual(len(res.invalid_tags), 0)
        self.assertEqual(len(res.sentences), len(CORE_25_EMOTIONS) + 3)
        # Ensure pause=1.0 attached cleanly to sentence 25 without duplicating
        self.assertEqual(res.sentences[len(CORE_25_EMOTIONS) - 1].pause_after, 1.0)
        self.assertTrue(res.sentences[len(CORE_25_EMOTIONS) - 1].pause_after_explicit)
        # Ensure [emphasis] is single-sentence scope
        emph_idx = len(CORE_25_EMOTIONS)
        self.assertTrue(res.sentences[emph_idx].emphasis_active)
        self.assertFalse(res.sentences[emph_idx + 1].emphasis_active)
        # Ensure [speed=1.05] [pitch=-1] [volume=0.9]
        adj = res.sentences[emph_idx + 1]
        self.assertAlmostEqual(adj.speed, 1.05, places=2)
        self.assertAlmostEqual(adj.pitch_semitones, -1.0, places=2)
        self.assertAlmostEqual(adj.volume, 0.9, places=2)
        # Ensure [reset] restores neutral
        rst = res.sentences[emph_idx + 2]
        self.assertEqual(rst.emotion, "neutral")
        self.assertAlmostEqual(rst.speed, 1.0, places=2)
        self.assertAlmostEqual(rst.pitch_semitones, 0.0, places=2)
        # Ensure no tags leak into clean_text
        for s in res.sentences:
            self.assertNotIn("[", s.clean_text)
            self.assertNotIn("]", s.clean_text)

    def test_emotion_profile_crud_and_smooth_transition(self):
        with tempfile.TemporaryDirectory() as td:
            pfile = Path(td) / "profiles.json"
            profs = load_emotion_profiles(pfile)
            self.assertGreaterEqual(len(profs), 25)
            updated = update_emotion_profile("mysterious", {"speed": 0.85, "pitch_semitones": -1.2}, path=pfile)
            self.assertAlmostEqual(updated["speed"], 0.85, places=2)
            self.assertAlmostEqual(updated["pitch_semitones"], -1.2, places=2)
            reset_emotion_profiles(pfile)
            self.assertFalse(pfile.exists())

        caps = EngineCapabilities(
            engine_id="kokoro_en",
            display_name="Kokoro",
            model_version="1.0",
            license_name="Apache-2.0",
            supports_speed_control=True,
        )
        p1 = adapt_emotion_for_engine(
            spoken_text="First", emotion="neutral", style="narrator", nonverbal_tags=[],
            speed=1.0, volume=1.0, pitch=1.0, capabilities=caps,
        )
        p2 = adapt_emotion_for_engine(
            spoken_text="Second", emotion="ominous", style="narrator", nonverbal_tags=[],
            speed=1.0, volume=1.0, pitch=1.0, capabilities=caps, prev_plan=p1, emotion_engine=True,
        )
        self.assertEqual(p2.emotion_method, "prosody_simulated")
        self.assertLess(p2.applied_speed, 1.0)
        self.assertLess(p2.effective_pitch_semitones, 0.0)

    def test_timeline_includes_voice_pause_and_clean_subtitles(self):
        tl = build_sample_timeline(
            project_id="p1",
            project_name="Demo",
            language="en",
            voice_id="am_adam",
            engine="kokoro_en",
            audio_file="narration.wav",
            sample_rate=48000,
            sentence_entries=[{
                "id": "sentence_001",
                "index": 1,
                "original_text": "Imagine a world without humans.",
                "spoken_text": "Imagine a world without humans.",
                "emotion": "mysterious",
                "requested_emotion": "mysterious",
                "applied_emotion": "mysterious_prosody_sim",
                "emotion_method": "prosody_simulated",
                "start_sample": 0,
                "end_sample": 96000,
                "pause_samples": 48000,
                "audio_file": "segments/sentence_001.wav",
            }],
        )
        self.assertAlmostEqual(tl["duration"], 3.0, places=3)
        seg = tl["segments"][0]
        self.assertEqual(seg["voice_id"], "am_adam")
        self.assertEqual(seg["pause_duration"], 1.0)
        with tempfile.TemporaryDirectory() as td:
            srt = export_srt(tl, Path(td) / "sub.srt")
            txt = export_plain_txt(tl, Path(td) / "clean.txt")
            self.assertNotIn("[mysterious]", srt.read_text(encoding="utf-8"))
            self.assertEqual(txt.read_text(encoding="utf-8").strip(), "Imagine a world without humans.")

    def test_api_emotion_profiles_and_tags(self):
        client = TestClient(voice_app.app)
        r_tags = client.get("/api/tags")
        self.assertEqual(r_tags.status_code, 200)
        self.assertEqual(len(r_tags.json()["core_25_emotions"]), 25)
        r_prof = client.get("/api/emotion-profiles")
        self.assertEqual(r_prof.status_code, 200)
        self.assertIn("mysterious", r_prof.json()["profiles"])


if __name__ == "__main__":
    unittest.main()

