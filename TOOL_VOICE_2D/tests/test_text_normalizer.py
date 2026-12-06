import tempfile
import unittest
from pathlib import Path

from core.pronunciation import PronunciationDictionary
from core.text_normalizer import normalize_for_speech


class TestTextNormalizer(unittest.TestCase):
    def test_units_percent_date_time_and_terms(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdict = PronunciationDictionary(Path(tmp) / "pron.json")
            orig = "Ngày 06/12/2026 lúc 14:30, 500mg Caffeine chiếm 30% trên GPU RTX."
            spoken = normalize_for_speech(orig, pdict)
            self.assertIn("ba mươi phần trăm", spoken)
            self.assertIn("năm trăm miligam", spoken)
            self.assertIn("ca-phê-in", spoken)
            self.assertIn("mười bốn giờ ba mươi phút", spoken)
            # Original text không bị sửa
            self.assertIn("500mg Caffeine", orig)


if __name__ == "__main__":
    unittest.main()

