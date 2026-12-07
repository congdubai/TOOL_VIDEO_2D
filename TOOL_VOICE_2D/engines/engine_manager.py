"""Quản lý vòng đời Multi-Engine TTS, VRAM và xử lý OOM an toàn."""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.gpu_manager import get_system_status, is_oom_error, release_cuda_memory
from engines.base_engine import BaseTTSEngine, SynthesisResult
from engines.kokoro_engine import KokoroTTSEngine
from engines.vieneu_engine import VieNeuTTSEngine

logger = logging.getLogger("TOOL_VOICE_2D.EngineManager")


class EngineManager:
    """Đảm bảo chỉ một model lớn được tải vào GPU tại một thời điểm."""

    def __init__(self) -> None:
        self._engines: Dict[str, BaseTTSEngine] = {
            "vieneu_v3turbo": VieNeuTTSEngine(mode="v3turbo"),
            "vieneu_v3nano": VieNeuTTSEngine(mode="v3nano"),
            "kokoro_en": KokoroTTSEngine(),
        }
        self._active_engine_id: Optional[str] = None
        self._active_device: str = "auto"
        self._lock = threading.Lock()

    def register_engine(self, engine: BaseTTSEngine) -> None:
        with self._lock:
            self._engines[engine.engine_id] = engine

    def list_engines(self) -> List[Dict[str, Any]]:
        out = []
        for eid, eng in self._engines.items():
            caps = eng.get_capabilities().to_dict()
            caps["loaded"] = eng.is_loaded()
            caps["active"] = eid == self._active_engine_id
            out.append(caps)
        return out

    def get_engine(self, engine_id: str = "vieneu_v3turbo") -> BaseTTSEngine:
        if engine_id not in self._engines:
            raise ValueError(f"Engine '{engine_id}' không tồn tại. Hiện có: {list(self._engines.keys())}")
        return self._engines[engine_id]

    def ensure_loaded(self, engine_id: str = "vieneu_v3turbo", device: str = "auto") -> BaseTTSEngine:
        with self._lock:
            target = self.get_engine(engine_id)
            if self._active_engine_id and self._active_engine_id != engine_id:
                prev = self._engines[self._active_engine_id]
                if prev.is_loaded():
                    logger.info("Giải phóng engine cũ %s trước khi tải %s", self._active_engine_id, engine_id)
                    prev.unload_model()
                    release_cuda_memory()
            if not target.is_loaded():
                target.load_model(device=device)
            self._active_engine_id = engine_id
            self._active_device = device
            return target

    def unload_all(self) -> Dict[str, Any]:
        with self._lock:
            for eng in self._engines.values():
                if eng.is_loaded():
                    eng.unload_model()
            self._active_engine_id = None
            return release_cuda_memory()

    def synthesize(
        self,
        *,
        engine_id: str = "vieneu_v3turbo",
        device: str = "auto",
        allow_cpu_fallback: bool = False,
        text: str,
        voice_id: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        phoneme_dict: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> SynthesisResult:
        with self._lock:
            eng = self.get_engine(engine_id)
            if self._active_engine_id and self._active_engine_id != engine_id:
                prev = self._engines[self._active_engine_id]
                if prev.is_loaded():
                    prev.unload_model()
                    release_cuda_memory()
            if not eng.is_loaded():
                eng.load_model(device=device)
            self._active_engine_id = engine_id
            self._active_device = device

            try:
                return eng.synthesize(
                    text=text,
                    voice_id=voice_id,
                    ref_audio=ref_audio,
                    phoneme_dict=phoneme_dict,
                    **kwargs,
                )
            except Exception as exc:
                if is_oom_error(exc):
                    logger.error("CUDA Out of Memory khi chạy %s: %s", engine_id, exc)
                    eng.unload_model()
                    release_cuda_memory()
                    if allow_cpu_fallback:
                        logger.warning("Người dùng đã bật CPU fallback: chuyển sang CPU ONNX.")
                        eng.load_model(device="cpu")
                        res = eng.synthesize(
                            text=text,
                            voice_id=voice_id,
                            ref_audio=ref_audio,
                            phoneme_dict=phoneme_dict,
                            **kwargs,
                        )
                        res.warnings.append("Đã chuyển sang CPU sau lỗi CUDA Out of Memory (tốc độ sẽ chậm hơn GPU).")
                        return res
                    raise RuntimeError(
                        "CUDA Out of Memory trên GPU. Đã giải phóng VRAM và giữ nguyên các câu đã hoàn thành. "
                        "Bạn có thể giải phóng VRAM hoặc bật tùy chọn CPU fallback."
                    ) from exc
                raise

    def get_status(self) -> Dict[str, Any]:
        sys_stat = get_system_status()
        active_caps = None
        active_health = None
        if self._active_engine_id and self._active_engine_id in self._engines:
            eng = self._engines[self._active_engine_id]
            active_caps = eng.get_capabilities().to_dict()
            active_health = eng.health_check()
        return {
            "active_engine": self._active_engine_id,
            "active_device": self._active_device,
            "active_capabilities": active_caps,
            "active_health": active_health,
            "system": sys_stat,
        }

