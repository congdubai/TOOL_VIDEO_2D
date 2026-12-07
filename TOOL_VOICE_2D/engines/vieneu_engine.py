"""Adapter thực tế cho VieNeu-TTS (v3 Turbo GPU/ONNX và v3 Nano CPU ONNX)."""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from voice_config import DEFAULT_BATCH_SIZE
from engines.base_engine import BaseTTSEngine, EngineCapabilities, SynthesisResult

logger = logging.getLogger("TOOL_VOICE_2D.VieNeuEngine")


class VieNeuTTSEngine(BaseTTSEngine):
    """Adapter tích hợp trực tiếp thư viện `vieneu` (VieNeu-TTS v3 Turbo / v3 Nano)."""

    def __init__(self, mode: str = "v3turbo") -> None:
        if mode not in ("v3turbo", "v3nano"):
            raise ValueError(f"Mode VieNeu không hợp lệ: {mode}")
        self.mode = mode
        self.engine_id = f"vieneu_{mode}"
        self._tts: Any = None
        self._device: str = "auto"
        self._backend: str = "unloaded"
        self._ref_cache: Dict[str, Any] = {}

    def load_model(self, device: str = "auto", **kwargs: Any) -> None:
        if self._tts is not None and self._device == device:
            return
        if self._tts is not None:
            self.unload_model()

        from vieneu import Vieneu

        self._device = device
        init_kwargs: Dict[str, Any] = {"mode": self.mode}
        if self.mode == "v3turbo":
            init_kwargs["device"] = device
            init_kwargs["max_batch_size"] = int(kwargs.get("max_batch_size", DEFAULT_BATCH_SIZE))
            if device == "cpu":
                init_kwargs["backend"] = "onnx"
            elif device == "cuda":
                init_kwargs["backend"] = "pytorch"
            else:
                init_kwargs["backend"] = kwargs.get("backend", "auto")
        self._tts = Vieneu(**init_kwargs)
        self._backend = getattr(self._tts, "backend", "onnx" if self.mode == "v3nano" else "pytorch")
        logger.info("Đã tải %s (backend=%s, device=%s)", self.engine_id, self._backend, device)

    def unload_model(self) -> None:
        if self._tts is not None:
            close_fn = getattr(self._tts, "close", None)
            if callable(close_fn):
                try:
                    close_fn()
                except Exception as exc:
                    logger.warning("Lỗi khi đóng VieNeu engine: %s", exc)
            self._tts = None
        self._backend = "unloaded"
        self._ref_cache.clear()

    def is_loaded(self) -> bool:
        return self._tts is not None

    def get_capabilities(self) -> EngineCapabilities:
        if self.mode == "v3nano":
            return EngineCapabilities(
                engine_id=self.engine_id,
                display_name="VieNeu-TTS v3 Nano (ONNX CPU)",
                model_version="v3-nano",
                license_name="Apache-2.0",
                supports_gpu=False,
                supports_cpu=True,
                supports_zero_shot_cloning=True,
                supports_reference_transcript=False,
                supports_native_emotion_tags=False,
                native_emotion_tags=[],
                supports_style_instruction=False,
                supports_speed_control=False,
                supports_pitch_control=False,
                supports_seed=False,
                native_sample_rate=24000,
                supported_languages=["vi"],
                estimated_vram_mb=0,
                notes="Chạy hoàn toàn trên CPU qua ONNX Runtime (không cần PyTorch/VRAM).",
            )
        return EngineCapabilities(
            engine_id=self.engine_id,
            display_name="VieNeu-TTS v3 Turbo (48kHz)",
            model_version="v3-turbo",
            license_name="Apache-2.0",
            supports_gpu=True,
            supports_cpu=True,
            supports_zero_shot_cloning=True,
            supports_reference_transcript=False,
            supports_native_emotion_tags=True,
            native_emotion_tags=["[cười]", "[thở dài]", "[hắng giọng]", "[chuckle]", "[sigh]", "[clear throat]"],
            supports_style_instruction=False,
            supports_speed_control=False,
            supports_pitch_control=False,
            supports_seed=False,
            native_sample_rate=48000,
            supported_languages=["vi", "en"],
            estimated_vram_mb=500,
            notes=(
                "Hỗ trợ clone giọng zero-shot từ clip 3–8 giây, tự động 48kHz, "
                "PyTorch CUDA trên GPU (~475 MB peak VRAM) và ONNX Runtime trên CPU. "
                "Tốc độ/cao độ và cảm xúc ngoài 3 thẻ phi ngôn ngữ được xử lý qua Emotion Adapter (reference audio / hậu xử lý)."
            ),
        )

    def get_supported_languages(self) -> List[str]:
        return self.get_capabilities().supported_languages

    def get_supported_emotions(self) -> Dict[str, str]:
        base = {
            "chuckle": "native",
            "laugh": "native",
            "cười": "native",
            "sigh": "native",
            "thở dài": "native",
            "clear_throat": "native",
            "hắng giọng": "native",
        }
        return base if self.mode == "v3turbo" else {}

    def list_preset_voices(self) -> List[Dict[str, Any]]:
        if self._tts is None:
            return []
        presets = self._tts.list_preset_voices()
        result: List[Dict[str, Any]] = []
        for item in presets:
            if isinstance(item, tuple) and len(item) >= 2:
                label, vid = item[0], item[1]
            else:
                label, vid = str(item), str(item)
            result.append({"voice_id": vid, "label": label, "engine": self.engine_id})
        return result

    def prepare_reference(
        self,
        ref_audio: Path,
        transcript: Optional[str] = None,
        denoise: bool = True,
    ) -> Any:
        if self._tts is None:
            raise RuntimeError("Model chưa được tải. Hãy gọi load_model() trước.")
        key = f"{Path(ref_audio).resolve()}:{int(denoise)}"
        if key in self._ref_cache:
            return self._ref_cache[key]
        encode_fn = getattr(self._tts, "encode_reference", None)
        if callable(encode_fn):
            ref_obj = encode_fn(str(ref_audio), denoise=denoise)
            self._ref_cache[key] = ref_obj
            return ref_obj
        return str(ref_audio)

    def clone_voice(
        self,
        text: str,
        ref_audio: Path,
        transcript: Optional[str] = None,
        **kwargs: Any,
    ) -> SynthesisResult:
        return self.synthesize(text=text, ref_audio=ref_audio, **kwargs)

    def synthesize(
        self,
        text: str,
        voice_id: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        prepared_ref: Any = None,
        phoneme_dict: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> SynthesisResult:
        if self._tts is None:
            raise RuntimeError("Model chưa được tải. Hãy gọi load_model() trước.")

        infer_kwargs: Dict[str, Any] = {
            "text": text,
            "denoise": bool(kwargs.get("denoise", True)),
            "apply_watermark": bool(kwargs.get("apply_watermark", False)),
        }
        if self.mode == "v3turbo":
            infer_kwargs["batch_size"] = int(kwargs.get("batch_size", DEFAULT_BATCH_SIZE))
            if phoneme_dict:
                infer_kwargs["phoneme_dict"] = phoneme_dict

        if ref_audio is not None:
            infer_kwargs["ref_audio"] = str(ref_audio)
        elif voice_id is not None:
            infer_kwargs["voice"] = voice_id

        t0 = time.perf_counter()
        wav = self._tts.infer(**infer_kwargs)
        elapsed = time.perf_counter() - t0

        audio = np.asarray(wav, dtype=np.float32).reshape(-1)
        sr = int(getattr(self._tts, "sample_rate", self.get_capabilities().native_sample_rate))
        audio_dur = len(audio) / sr if sr > 0 else 0.0
        rtf = round(elapsed / audio_dur, 3) if audio_dur > 0 else 0.0

        return SynthesisResult(
            audio=audio,
            sample_rate=sr,
            inference_seconds=round(elapsed, 4),
            real_time_factor=rtf,
            backend=self._backend,
            warnings=[],
            metadata={"mode": self.mode},
        )

    def estimate_memory(self) -> Dict[str, int]:
        caps = self.get_capabilities()
        return {"estimated_vram_mb": caps.estimated_vram_mb, "estimated_ram_mb": 1200}

    def health_check(self) -> Dict[str, Any]:
        return {
            "engine_id": self.engine_id,
            "loaded": self.is_loaded(),
            "backend": self._backend,
            "device": self._device,
        }

