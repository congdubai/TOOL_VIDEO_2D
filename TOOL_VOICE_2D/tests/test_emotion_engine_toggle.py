import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import app as voice_app
from core import narration_settings as ns
from core.emotion_adapter import adapt_emotion_for_engine
from core.script_parser import parse_script
from core.smart_pause import compute_smart_pause
from engines.base_engine import EngineCapabilities


def _caps(native_speed: bool) -> EngineCapabilities:
    return EngineCapabilities(
        engine_id="x", display_name="X", model_version="1", license_name="MIT",
        supports_speed_control=native_speed,
    )


class TestEmotionEngineDisabledByDefault(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._orig = ns.SETTINGS_FILE
        ns.SETTINGS_FILE = Path(self._tmp.name) / "narration_settings.json"

    def tearDown(self):
        ns.SETTINGS_FILE = self._orig
        self._tmp.cleanup()

    def test_defaults_off_and_speed_1_15(self):
        cfg = ns.load_narration_settings()
        self.assertFalse(cfg["emotion_engine_enabled"])
        self.assertAlmostEqual(cfg["default_speed"], 1.15, places=3)

    def test_disabled_adapter_ignores_profiles_and_keeps_pitch_volume(self):
        for caps in (_caps(True), _caps(False)):
            plan = adapt_emotion_for_engine(
                spoken_text="Every single person has disappeared.",
                emotion="ominous", style="whispering", nonverbal_tags=["laugh"],
                speed=1.0, volume=0.7, pitch=1.3, pitch_semitones=-2.0,
                emphasis_active=True, capabilities=caps,
            )
            self.assertEqual(plan.emotion_method, "none")
            self.assertEqual(plan.effective_pitch_semitones, 0.0)
            self.assertEqual(plan.effective_volume, 1.0)
            self.assertFalse(plan.whisper_mode)
            self.assertAlmostEqual(plan.applied_speed, 1.15, places=3)
            self.assertEqual(plan.text_for_engine, "Every single person has disappeared.")
            self.assertEqual(plan.speed_method, "native_model" if caps.supports_speed_control else "ffmpeg_atempo")

    def test_custom_speed_and_relative_tags(self):
        ns.save_narration_settings({"default_speed": 1.25})
        plan = adapt_emotion_for_engine(
            spoken_text="Hi", emotion="neutral", style="narrator", nonverbal_tags=[],
            speed=0.88, volume=1.0, pitch=1.0, capabilities=_caps(True),
        )
        self.assertAlmostEqual(plan.applied_speed, round(1.25 * 0.88, 3), places=3)
        ns.save_narration_settings({"default_speed": 9.0})
        self.assertEqual(ns.load_narration_settings()["default_speed"], 1.5)

    def test_tags_never_in_text_and_enabled_mode_still_works(self):
        res = parse_script("[dramatic] [whispering] [pitch=-1] [volume=0.8] [laugh] Old script line.\n[pause=0.5]\n[mysterious] Next line.")
        for s in res.sentences:
            self.assertNotIn("[", s.clean_text)
        plan_on = adapt_emotion_for_engine(
            spoken_text="Old", emotion="dramatic", style="narrator", nonverbal_tags=[],
            speed=1.0, volume=1.0, pitch=1.0, capabilities=_caps(True), emotion_engine=True,
        )
        self.assertEqual(plan_on.emotion_method, "prosody_simulated")

    def test_natural_pauses_and_explicit_pause_exact(self):
        short = compute_smart_pause(text="Short sentence here.", emotion="dramatic")
        longer = compute_smart_pause(text=" ".join(["word"] * 25) + ".", emotion="neutral")
        self.assertEqual(short, compute_smart_pause(text="Short sentence here.", emotion="sad"))
        self.assertGreater(longer, short)
        self.assertEqual(compute_smart_pause(text="x.", explicit_pause=1.0), 1.0)
        self.assertEqual(compute_smart_pause(text="x.", is_last_sentence=True), 0.0)

    def test_api_settings_roundtrip(self):
        client = TestClient(voice_app.app)
        r = client.get("/api/narration-settings")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["emotion_engine_enabled"])
        r2 = client.put("/api/narration-settings", json={"default_speed": 1.2, "emotion_engine_enabled": True})
        self.assertTrue(r2.json()["emotion_engine_enabled"])
        self.assertAlmostEqual(r2.json()["default_speed"], 1.2, places=3)


if __name__ == "__main__":
    unittest.main()

