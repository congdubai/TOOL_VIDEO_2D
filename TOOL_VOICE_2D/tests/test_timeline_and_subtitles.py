import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from core.audio_processor import concat_segments_streaming, write_wav
from core.subtitle_exporter import export_srt, export_vtt
from core.timeline_engine import build_sample_timeline
from core.validator import validate_timeline_data


class TestTimelineAndSubtitles(unittest.TestCase):
    def test_sample_exact_timeline_and_subtitles(self):
        sr = 48000
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            seg1 = tmp_p / "sentence_001.wav"
            seg2 = tmp_p / "sentence_002.wav"
            write_wav(seg1, np.zeros(48000, dtype=np.float32), sr)  # 1.0s
            write_wav(seg2, np.zeros(72000, dtype=np.float32), sr)  # 1.5s

            out_wav = tmp_p / "narration.wav"
            recs = concat_segments_streaming([(seg1, 0.5), (seg2, 0.0)], out_wav, sample_rate=sr)

            entries = [
                {
                    "id": "sentence_001",
                    "index": 1,
                    "original_text": "Câu thứ nhất.",
                    "spoken_text": "Câu thứ nhất.",
                    "emotion": "curious",
                    "style": "narrator",
                    "speed": 1.0,
                    "audio_file": "segments/sentence_001.wav",
                    "start_sample": recs[0]["start_sample"],
                    "end_sample": recs[0]["end_sample"],
                    "pause_samples": recs[0]["pause_samples"],
                },
                {
                    "id": "sentence_002",
                    "index": 2,
                    "original_text": "Câu thứ hai.",
                    "spoken_text": "Câu thứ hai.",
                    "emotion": "serious",
                    "style": "narrator",
                    "speed": 1.0,
                    "audio_file": "segments/sentence_002.wav",
                    "start_sample": recs[1]["start_sample"],
                    "end_sample": recs[1]["end_sample"],
                    "pause_samples": recs[1]["pause_samples"],
                },
            ]
            tl = build_sample_timeline(
                project_id="test_p",
                project_name="Test",
                language="vi",
                voice_id="v1",
                engine="vieneu_v3turbo",
                audio_file="narration.wav",
                sample_rate=sr,
                sentence_entries=entries,
            )
            self.assertEqual(tl["total_samples"], sf.info(str(out_wav)).frames)
            self.assertEqual(tl["total_samples"], 144000)
            self.assertEqual(tl["duration"], 3.0)
            self.assertEqual(validate_timeline_data(tl), [])

            srt_path = export_srt(tl, tmp_p / "subtitles.srt")
            vtt_path = export_vtt(tl, tmp_p / "subtitles.vtt")
            srt_txt = srt_path.read_text(encoding="utf-8")
            self.assertIn("00:00:00,000 --> 00:00:01,000", srt_txt)
            self.assertIn("00:00:01,500 --> 00:00:03,000", srt_txt)
            self.assertTrue(vtt_path.read_text(encoding="utf-8").startswith("WEBVTT"))


if __name__ == "__main__":
    unittest.main()

