"""Adapter thực tế cho Kokoro-82M (English US & English UK, Apache-2.0)."""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from engines.base_engine import BaseTTSEngine, EngineCapabilities, SynthesisResult

logger = logging.getLogger("TOOL_VOICE_2D.KokoroEngine")

KOKORO_PRESET_VOICES: List[Dict[str, str]] = [
    {"voice_id": "af_heart", "label": "EN-US Female • Heart (Warm & Natural)", "lang_code": "a", "locale": "en-US"},
    {"voice_id": "af_bella", "label": "EN-US Female • Bella (Clear Explainer)", "lang_code": "a", "locale": "en-US"},
    {"voice_id": "af_nicole", "label": "EN-US Female • Nicole (Soft)", "lang_code": "a", "locale": "en-US"},
    {"voice_id": "am_adam", "label": "EN-US Male • Adam (Documentary)", "lang_code": "a", "locale": "en-US"},
    {"voice_id": "am_michael", "label": "EN-US Male • Michael (Narrator)", "lang_code": "a", "locale": "en-US"},
    {"voice_id": "bf_emma", "label": "EN-GB Female • Emma (British Crisp)", "lang_code": "b", "locale": "en-GB"},
    {"voice_id": "bf_isabella", "label": "EN-GB Female • Isabella (British Calm)", "lang_code": "b", "locale": "en-GB"},
    {"voice_id": "bm_george", "label": "EN-GB Male • George (British Narrator)", "lang_code": "b", "locale": "en-GB"},
    {"voice_id": "bm_lewis", "label": "EN-GB Male • Lewis (British Deep)", "lang_code": "b", "locale": "en-GB"},
]


class KokoroTTSEngine(BaseTTSEngine):
    """Engine chuyên tiếng Anh bản xứ (US & UK) dựa trên Kokoro-82M (Apache-2.0)."""

    engine_id: str = "kokoro_en"

    def __init__(self) -> None:
        self._pipelines: Dict[str, Any] = {}
        self._device: str = "auto"

    def _resolve_device(self, device: str) -> str:
        if device in ("auto", None, ""):
            try:
                import torch
                return "cuda" if torch.cuda.is_available() else "cpu"
            except Exception:
                return "cpu"
        return "cuda" if "cuda" in str(device).lower() else "cpu"

    def _get_pipeline(self, lang_code: str) -> Any:
        if lang_code not in self._pipelines:
            from kokoro import KPipeline

            dev = self._resolve_device(self._device)
            self._pipelines[lang_code] = KPipeline(
                lang_code=lang_code,
                repo_id="hexgrad/Kokoro-82M",
                device=dev,
            )
            logger.info("Đã tải Kokoro-82M (lang_code=%s, device=%s)", lang_code, dev)
        return self._pipelines[lang_code]

    def load_model(self, device: str = "auto", **kwargs: Any) -> None:
        resolved = self._resolve_device(device)
        if self._pipelines and self._device == resolved:
            return
        if self._pipelines:
            self.unload_model()
        self._device = resolved
        # Tải mặc định US ('a') trước; UK ('b') tải lười khi chọn giọng b*
        self._get_pipeline("a")

    def unload_model(self) -> None:
        self._pipelines.clear()

    def is_loaded(self) -> bool:
        return len(self._pipelines) > 0

    def get_capabilities(self) -> EngineCapabilities:
        return EngineCapabilities(
            engine_id=self.engine_id,
            display_name="Kokoro-82M (English US & UK)",
            model_version="kokoro-82m-v1.0",
            license_name="Apache-2.0",
            supports_gpu=True,
            supports_cpu=True,
            supports_zero_shot_cloning=False,
            supports_reference_transcript=False,
            supports_native_emotion_tags=False,
            native_emotion_tags=[],
            supports_style_instruction=False,
            supports_speed_control=True,
            supports_pitch_control=False,
            supports_seed=False,
            native_sample_rate=24000,
            supported_languages=["en", "en-US", "en-GB"],
            estimated_vram_mb=450,
            notes=(
                "Engine chuyên tiếng Anh bản xứ (US & UK) 82M tham số, hỗ trợ điều chỉnh tốc độ native (`speed`). "
                "Dùng giọng preset US/UK chất lượng cao; không hỗ trợ zero-shot voice cloning."
            ),
        )

    def get_supported_languages(self) -> List[str]:
        return ["en", "en-US", "en-GB"]

    def get_supported_emotions(self) -> Dict[str, str]:
        return {}

    def list_preset_voices(self) -> List[Dict[str, Any]]:
        return [dict(v, engine=self.engine_id) for v in KOKORO_PRESET_VOICES]

    def prepare_reference(self, ref_audio: Path, transcript: Optional[str] = None, denoise: bool = True) -> Any:
        raise NotImplementedError("Kokoro-82M chỉ hỗ trợ giọng preset US/UK, không hỗ trợ clone giọng.")

    def clone_voice(self, text: str, ref_audio: Path, transcript: Optional[str] = None, **kwargs: Any) -> SynthesisResult:
        raise NotImplementedError("Kokoro-82M không hỗ trợ zero-shot voice cloning.")

    def synthesize(
        self,
        text: str,
        voice_id: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        prepared_ref: Any = None,
        phoneme_dict: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> SynthesisResult:
        if ref_audio is not None:
            raise ValueError("Kokoro-82M không hỗ trợ ref_audio clone; hãy dùng giọng preset US/UK hoặc chọn VieNeu-TTS.")

        vid = voice_id or "af_heart"
        lang_code = "b" if vid.startswith("b") else "a"
        pipe = self._get_pipeline(lang_code)
        speed = max(0.5, min(2.0, float(kwargs.get("speed", 1.0))))

        t0 = time.perf_counter()
        chunks: List[np.ndarray] = []
        for _, _, audio in pipe(text, voice=vid, speed=speed):
            if audio is not None and len(audio) > 0:
                chunks.append(np.asarray(audio, dtype=np.float32).reshape(-1))
        elapsed = time.perf_counter() - t0

        wav = np.concatenate(chunks) if chunks else np.array([], dtype=np.float32)
        sr = 24000
        audio_dur = len(wav) / sr if sr > 0 else 0.0
        rtf = round(elapsed / audio_dur, 3) if audio_dur > 0 else 0.0

        return SynthesisResult(
            audio=wav,
            sample_rate=sr,
            inference_seconds=round(elapsed, 4),
            real_time_factor=rtf,
            backend=f"kokoro_{self._resolve_device(self._device)}",
            warnings=[],
            metadata={"lang_code": lang_code, "voice": vid, "native_speed": speed},
        )

    def estimate_memory(self) -> Dict[str, int]:
        return {"estimated_vram_mb": 450, "estimated_ram_mb": 900}

    def health_check(self) -> Dict[str, Any]:
        return {
            "engine_id": self.engine_id,
            "loaded": self.is_loaded(),
            "loaded_lang_codes": list(self._pipelines.keys()),
            "device": self._device,
        }

