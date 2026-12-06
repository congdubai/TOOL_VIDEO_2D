import unittest

from core.script_parser import parse_script


class TestScriptParser(unittest.TestCase):
    def test_empty_script(self):
        res = parse_script("   \n  ")
        self.assertEqual(len(res.sentences), 0)
        self.assertTrue(len(res.warnings) > 0)

    def test_emotion_pause_and_invalid_tags(self):
        script = (
            "[curious] Bạn có biết không?\n"
            "[pause:0.5]\n"
            "[nonexistent_tag] Câu này vẫn giữ nguyên nội dung.\n"
            "[slow] Đọc chậm lại một chút."
        )
        res = parse_script(script, line_mode=True)
        self.assertEqual(len(res.sentences), 3)
        self.assertEqual(res.sentences[0].emotion, "curious")
        self.assertEqual(res.sentences[0].pause_after, 0.5)
        self.assertTrue(res.sentences[0].pause_after_explicit)
        self.assertIn("[nonexistent_tag]", res.invalid_tags)
        self.assertNotIn("nonexistent_tag", res.sentences[1].clean_text)
        self.assertLess(res.sentences[2].speed, 1.0)

    def test_vietnamese_sentence_splitting_protects_decimals_urls_abbrev(self):
        text = (
            "Tại TP.HCM ngày 06/12/2026, tỷ lệ tăng 3,5% theo báo cáo tại https://example.com/a.html. "
            "Dr. Nam nói điều đó rất quan trọng!"
        )
        res = parse_script(text, line_mode=False)
        self.assertEqual(len(res.sentences), 2)
        self.assertIn("3,5%", res.sentences[0].original_text)
        self.assertIn("https://example.com/a.html", res.sentences[0].original_text)
        self.assertIn("Dr. Nam", res.sentences[1].original_text)

    def test_long_script_stability(self):
        lines = [f"[neutral] Đây là câu số {i} trong kịch bản dài." for i in range(1, 201)]
        res = parse_script("\n".join(lines), line_mode=True)
        self.assertEqual(len(res.sentences), 200)
        self.assertEqual(res.sentences[0].id, "sentence_001")
        self.assertEqual(res.sentences[-1].id, "sentence_200")


if __name__ == "__main__":
    unittest.main()

