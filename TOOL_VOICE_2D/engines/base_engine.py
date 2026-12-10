"""Giao diện chuẩn cho kiến trúc Multi-Engine TTS."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np


@dataclass
class EngineCapabilities:
    """Khai báo trung thực các tính năng thực tế mà engine hỗ trợ."""

    engine_id: str
    display_name: str
    model_version: str
    license_name: str
    supports_gpu: bool = True
    supports_cpu: bool = True
    supports_zero_shot_cloning: bool = False
    supports_reference_transcript: bool = False
    supports_native_emotion_tags: bool = False
    native_emotion_tags: List[str] = field(default_factory=list)
    supports_style_instruction: bool = False
    supports_speed_control: bool = False
    supports_pitch_control: bool = False
    supports_whispering: bool = False
    supports_prosody_simulation: bool = True
    supports_seed: bool = False
    native_sample_rate: int = 48000
    supported_languages: List[str] = field(default_factory=lambda: ["vi"])
    estimated_vram_mb: int = 0
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine_id": self.engine_id,
            "display_name": self.display_name,
            "model_version": self.model_version,
            "license_name": self.license_name,
            "supports_gpu": self.supports_gpu,
            "supports_cpu": self.supports_cpu,
            "supports_zero_shot_cloning": self.supports_zero_shot_cloning,
            "supports_reference_transcript": self.supports_reference_transcript,
            "supports_native_emotion_tags": self.supports_native_emotion_tags,
            "native_emotion_tags": list(self.native_emotion_tags),
            "supports_style_instruction": self.supports_style_instruction,
            "supports_speed_control": self.supports_speed_control,
            "supports_pitch_control": self.supports_pitch_control,
            "supports_whispering": self.supports_whispering,
            "supports_prosody_simulation": self.supports_prosody_simulation,
            "supports_seed": self.supports_seed,
            "native_sample_rate": self.native_sample_rate,
            "supported_languages": list(self.supported_languages),
            "estimated_vram_mb": self.estimated_vram_mb,
            "notes": self.notes,
        }


@dataclass
class SynthesisResult:
    """Kết quả tổng hợp âm thanh thô từ engine."""

    audio: np.ndarray
    sample_rate: int
    inference_seconds: float
    real_time_factor: float
    backend: str
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseTTSEngine(ABC):
    """Lớp cơ sở trừu tượng cho mọi TTS engine trong TOOL_VOICE_2D."""

    engine_id: str = "base"

    @abstractmethod
    def load_model(self, device: str = "auto", **kwargs: Any) -> None:
        """Tải model lên thiết bị mục tiêu."""

    @abstractmethod
    def unload_model(self) -> None:
        """Giải phóng model khỏi RAM/VRAM."""

    @abstractmethod
    def is_loaded(self) -> bool:
        """Kiểm tra model đã được tải hay chưa."""

    @abstractmethod
    def get_capabilities(self) -> EngineCapabilities:
        """Trả về thông tin năng lực thực tế của engine."""

    @abstractmethod
    def get_supported_languages(self) -> List[str]:
        """Danh sách mã ngôn ngữ hỗ trợ."""

    @abstractmethod
    def get_supported_emotions(self) -> Dict[str, str]:
        """Ánh xạ thẻ cảm xúc chuẩn -> cơ chế hỗ trợ ('native', 'reference', 'simulated')."""

    @abstractmethod
    def list_preset_voices(self) -> List[Dict[str, Any]]:
        """Danh sách giọng preset có sẵn (nếu engine cung cấp)."""

    @abstractmethod
    def prepare_reference(
        self,
        ref_audio: Path,
        transcript: Optional[str] = None,
        denoise: bool = True,
    ) -> Any:
        """Chuẩn bị và cache embedding/conditioning từ giọng mẫu."""

    @abstractmethod
    def clone_voice(
        self,
        text: str,
        ref_audio: Path,
        transcript: Optional[str] = None,
        **kwargs: Any,
    ) -> SynthesisResult:
        """Tạo giọng đọc zero-shot trực tiếp từ giọng mẫu."""

    @abstractmethod
    def synthesize(
        self,
        text: str,
        voice_id: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        prepared_ref: Any = None,
        phoneme_dict: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> SynthesisResult:
        """Tổng hợp giọng đọc cho một đoạn văn bản."""

    @abstractmethod
    def estimate_memory(self) -> Dict[str, int]:
        """Ước lượng RAM/VRAM (MB) cần thiết."""

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Kiểm tra trạng thái sẵn sàng của engine."""

