import tempfile
import unittest
from pathlib import Path

from core.emotion_adapter import adapt_emotion_for_engine
from core.pronunciation import PronunciationDictionary
from core.script_parser import parse_script
from core.text_normalizer import normalize_for_speech
from engines.kokoro_engine import KokoroTTSEngine


class TestEnglishAndSmartPause(unittest.TestCase):
    def test_smart_pause_eliminates_fixed_0_6s_on_blank_lines(self):
        # Giả lập kịch bản có dòng trống giữa từng câu (lỗi cũ gây 0.6s cho mọi câu)
        script = (
            "[curious] What happens when you check your smartphone?\n\n"
            "[serious] Every notification triggers dopamine in the brain.\n\n"
            "[emphasis] Cognitive attention fragments across humanity.\n\n"
            "[pause:0.8]\n\n"
            "[calm] Technology can still be used mindfully."
        )
        res = parse_script(script, line_mode=True)
        self.assertEqual(len(res.sentences), 4)
        # Không câu nào bị dính 0.6s cố định; câu 3 có explicit pause 0.8s
        self.assertLess(res.sentences[0].pause_after, 0.4)
        self.assertLess(res.sentences[1].pause_after, 0.4)
        self.assertEqual(res.sentences[2].pause_after, 0.8)
        self.assertEqual(res.sentences[3].pause_after, 0.0)

    def test_english_normalization_and_pronunciation_dict(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdict = PronunciationDictionary(Path(tmp) / "en_pron.json", language="en-US")
            orig = "30% of AI users check 500mg caffeine and smartphone notifications on GPU."
            spoken = normalize_for_speech(orig, pdict, language="en-US")
            self.assertIn("30 percent", spoken)
            self.assertIn("500 milligrams", spoken)
            self.assertIn("A I", spoken)
            self.assertIn("G P U", spoken)
            self.assertNotIn("phần trăm", spoken)

    def test_honest_emotion_and_speed_metadata(self):
        caps = KokoroTTSEngine().get_capabilities()
        plan = adapt_emotion_for_engine(
            spoken_text="This is critical for cognitive attention.",
            emotion="dramatic",
            style="emphasis",
            nonverbal_tags=[],
            speed=1.0,
            volume=1.0,
            pitch=1.0,
            capabilities=caps,
            emotion_engine=True,
        )
        self.assertEqual(plan.requested_emotion, "dramatic")
        self.assertEqual(plan.emotion_method, "prosody_simulated")
        self.assertEqual(plan.speed_method, "native_model")
        self.assertLess(plan.applied_speed, 1.0)
        self.assertGreater(plan.effective_volume, 1.0)
        self.assertTrue(len(plan.warnings) > 0)

    def test_kokoro_us_and_uk_presets(self):
        presets = KokoroTTSEngine().list_preset_voices()
        locales = {p["locale"] for p in presets}
        self.assertIn("en-US", locales)
        self.assertIn("en-GB", locales)


if __name__ == "__main__":
    unittest.main()

