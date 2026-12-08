"""Cấu hình Profile SDXL (Standard / Lightning 8-step / Lightning 4-step), tối ưu VRAM & fallback OOM."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import config


@dataclass(frozen=True)
class ModelProfileSpec:
    profile_id: str
    label: str
    base_model: str
    lora_filename: str | None
    steps: int
    guidance_scale: float
    scheduler_class: str
    timestep_spacing: str
    license_name: str
    commercial_allowed: bool
    notes: str

    def to_dict(self) -> dict[str, Any]:
        lora_path = (config.MODELS_DIR / "loras" / self.lora_filename) if self.lora_filename else None
        return {
            "profile_id": self.profile_id,
            "label": self.label,
            "base_model": self.base_model,
            "lora_filename": self.lora_filename,
            "lora_path": str(lora_path) if lora_path else None,
            "weights_ready": True if lora_path is None else lora_path.exists(),
            "steps": self.steps,
            "guidance_scale": self.guidance_scale,
            "scheduler_class": self.scheduler_class,
            "timestep_spacing": self.timestep_spacing,
            "license_name": self.license_name,
            "commercial_allowed": self.commercial_allowed,
            "notes": self.notes,
        }


MODEL_PROFILES: dict[str, ModelProfileSpec] = {
    "sdxl_standard": ModelProfileSpec(
        profile_id="sdxl_standard",
        label="SDXL Base 1.0 (Standard 25-step)",
        base_model="stabilityai/stable-diffusion-xl-base-1.0",
        lora_filename=None,
        steps=25,
        guidance_scale=7.5,
        scheduler_class="EulerDiscreteScheduler",
        timestep_spacing="leading",
        license_name="CreativeML Open RAIL++-M",
        commercial_allowed=True,
        notes="Model gốc đã có sẵn local; chất lượng nền ổn định, phù hợp prompt chi tiết.",
    ),
    "lightning_8step": ModelProfileSpec(
        profile_id="lightning_8step",
        label="SDXL-Lightning 8-step LoRA",
        base_model="stabilityai/stable-diffusion-xl-base-1.0",
        lora_filename="sdxl_lightning_8step_lora.safetensors",
        steps=8,
        guidance_scale=1.0,
        scheduler_class="EulerDiscreteScheduler",
        timestep_spacing="trailing",
        license_name="CreativeML Open RAIL++-M",
        commercial_allowed=True,
        notes="ByteDance SDXL-Lightning 8-step: nhanh hơn ~3x, giữ chi tiết tốt hơn bản 4-step; yêu cầu CFG=1.0 & timestep_spacing='trailing'.",
    ),
    "lightning_4step": ModelProfileSpec(
        profile_id="lightning_4step",
        label="SDXL-Lightning 4-step LoRA",
        base_model="stabilityai/stable-diffusion-xl-base-1.0",
        lora_filename="sdxl_lightning_4step_lora.safetensors",
        steps=4,
        guidance_scale=1.0,
        scheduler_class="EulerDiscreteScheduler",
        timestep_spacing="trailing",
        license_name="CreativeML Open RAIL++-M",
        commercial_allowed=True,
        notes="ByteDance SDXL-Lightning 4-step: nhanh nhất (~6x), phù hợp nháp/preview nhanh; yêu cầu CFG=1.0 & timestep_spacing='trailing'.",
    ),
}

# Thứ tự fallback khi gặp CUDA OutOfMemoryError (từ nhanh nhất -> tiết kiệm VRAM nhất)
VRAM_OPTIMIZATION_MODES: tuple[str, ...] = (
    "model_cpu_offload",
    "group_offload",
    "sequential_cpu_offload",
    "sequential_cpu_offload_sliced",
)


def get_model_profile(profile_id: str | None) -> ModelProfileSpec:
    key = str(profile_id or "sdxl_standard").strip().lower()
    if key in ("standard", "base", "sdxl", "sdxl_base_1.0"):
        key = "sdxl_standard"
    elif key in ("lightning_8", "8step", "sdxl_lightning_8step"):
        key = "lightning_8step"
    elif key in ("lightning_4", "4step", "sdxl_lightning_4step"):
        key = "lightning_4step"
    if key not in MODEL_PROFILES:
        raise ValueError(f"Model profile không hợp lệ: '{profile_id}'. Hỗ trợ: {list(MODEL_PROFILES.keys())}")
    return MODEL_PROFILES[key]


def list_model_profiles() -> list[dict[str, Any]]:
    return [spec.to_dict() for spec in MODEL_PROFILES.values()]


def resolve_vram_fallback_chain(preferred_mode: str | None = None, free_vram_gb: float = 8.0) -> list[str]:
    """Chọn chuỗi chế độ tối ưu VRAM phù hợp GPU (6GB/8GB) kèm fallback tự động khi OOM."""
    if preferred_mode and preferred_mode in VRAM_OPTIMIZATION_MODES:
        idx = VRAM_OPTIMIZATION_MODES.index(preferred_mode)
        return list(VRAM_OPTIMIZATION_MODES[idx:])
    # Kiểm chứng thực tế trên RTX 3050 8GB: sequential_cpu_offload + SDPA (không attention_slicing)
    # đạt 97.14s (nhanh hơn 41% so với 164.65s) và chỉ chiếm 2.83GB allocated / 2.90GB reserved VRAM.
    if free_vram_gb < 10.0:
        return ["sequential_cpu_offload", "sequential_cpu_offload_sliced"]
    return ["model_cpu_offload", "group_offload", "sequential_cpu_offload", "sequential_cpu_offload_sliced"]


def configure_pipeline_scheduler(pipe: Any, profile: ModelProfileSpec) -> None:
    """Cấu hình đúng scheduler theo tài liệu model (đặc biệt trailing spacing cho Lightning)."""
    if profile.timestep_spacing == "trailing":
        from diffusers import EulerDiscreteScheduler
        pipe.scheduler = EulerDiscreteScheduler.from_config(
            pipe.scheduler.config,
            timestep_spacing="trailing",
        )


def apply_vram_optimization(pipe: Any, mode: str) -> str:
    """Áp dụng một chế độ tối ưu VRAM sạch (không bật chồng chéo attention_slicing khi SDPA đang chạy)."""
    if mode == "model_cpu_offload":
        pipe.enable_model_cpu_offload()
    elif mode == "group_offload":
        if hasattr(pipe, "enable_group_offload"):
            import torch
            pipe.enable_group_offload(onload_device=torch.device("cuda"), offload_device=torch.device("cpu"), offload_type="leaf_level")
        else:
            pipe.enable_sequential_cpu_offload()
            mode = "sequential_cpu_offload"
    elif mode == "sequential_cpu_offload":
        pipe.enable_sequential_cpu_offload()
    elif mode == "sequential_cpu_offload_sliced":
        pipe.enable_sequential_cpu_offload()
        if hasattr(pipe, "enable_attention_slicing"):
            pipe.enable_attention_slicing("max")
    else:
        raise ValueError(f"Chế độ tối ưu VRAM không hỗ trợ: {mode}")

    # Luôn bật VAE slicing + tiling (nhẹ, không ảnh hưởng SDPA ở UNet)
    if hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()
    elif hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_slicing"):
        pipe.vae.enable_slicing()

    if hasattr(pipe, "enable_vae_tiling"):
        pipe.enable_vae_tiling()
    elif hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    return mode

