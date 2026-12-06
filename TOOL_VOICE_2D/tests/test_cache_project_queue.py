import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.audio_processor import write_wav
from core.cache_manager import CacheManager
from core.project_manager import ProjectManager
from core.voice_registry import VoiceRegistry


class TestCacheProjectVoice(unittest.TestCase):
    def test_cache_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            cm = CacheManager(Path(tmp) / "cache")
            wav = Path(tmp) / "a.wav"
            write_wav(wav, np.ones(2400, dtype=np.float32) * 0.1, 48000)
            k1 = cm.compute_key({"text": "Xin chào", "speed": 1.0})
            k2 = cm.compute_key({"text": "Xin chào", "speed": 1.1})
            self.assertNotEqual(k1, k2)
            cm.put(k1, wav)
            self.assertIsNotNone(cm.get(k1))
            self.assertIsNone(cm.get(k2))

    def test_voice_registry_requires_consent_and_valid_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            vr = VoiceRegistry(Path(tmp) / "voices")
            wav = Path(tmp) / "ref.wav"
            t = np.linspace(0, 3.0, 48000 * 3, dtype=np.float32)
            write_wav(wav, 0.2 * np.sin(2 * np.pi * 220 * t), 48000)

            with self.assertRaises(PermissionError):
                vr.create_cloned_profile(
                    voice_name="NoConsent",
                    ref_audio_path=wav,
                    consent_confirmed=False,
                )

            prof = vr.create_cloned_profile(
                voice_name="MyVoice",
                ref_audio_path=wav,
                consent_confirmed=True,
            )
            self.assertTrue(Path(prof.reference_audio).exists())

    def test_project_persistence_and_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            pm = ProjectManager(Path(tmp) / "projects", Path(tmp) / "output")
            proj = pm.create_project(
                project_name="Demo P",
                script_with_emotions="[curious] Câu một.\n[serious] Câu hai.",
            )
            pid = proj["project_id"]
            pm.update_sentence(pid, "sentence_001", {"locked": True})
            reloaded = pm.load_project(pid)
            self.assertTrue(reloaded["sentences"][0]["locked"])


if __name__ == "__main__":
    unittest.main()

