"""Sinh ảnh nền SDXL chạy 100% local, tối ưu VRAM 6GB và cache theo hash."""

from __future__ import annotations

import gc
import hashlib
from pathlib import Path

from PIL import Image

import config
from timeline import SceneConfig, TimelineConfig


def _compute_cache_key(
    full_prompt: str,
    negative_prompt: str,
    scene_seed: int,
    target_w: int,
    target_h: int,
) -> str:
    """Tạo mã hash SHA-256 duy nhất cho (prompt + style + negative + seed + size)."""
    payload = "|".join(
        [
            full_prompt,
            negative_prompt,
            str(scene_seed),
            f"{config.SDXL_GEN_WIDTH}x{config.SDXL_GEN_HEIGHT}",
            f"{target_w}x{target_h}",
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _get_cache_path(
    timeline: TimelineConfig,
    scene_idx: int,
    scene: SceneConfig,
    target_w: int,
    target_h: int,
) -> Path:
    full_prompt = timeline.get_full_prompt(scene)
    scene_seed = timeline.seed + scene_idx
    key = _compute_cache_key(
        full_prompt=full_prompt,
        negative_prompt=timeline.negative_prompt,
        scene_seed=scene_seed,
        target_w=target_w,
        target_h=target_h,
    )
    return config.CACHE_IMAGES_DIR / f"scene_{key}.png"


def _resolve_model_path() -> Path:
    """Tìm file .safetensors hoặc thư mục model SDXL trong models/."""
    if config.SDXL_MODEL_PATH.exists():
        return config.SDXL_MODEL_PATH

    if config.MODELS_DIR.exists():
        safetensors_files = sorted(config.MODELS_DIR.glob("*.safetensors"))
        if safetensors_files:
            return safetensors_files[0]

        for subdir in sorted(config.MODELS_DIR.iterdir()):
            if subdir.is_dir() and (subdir / "model_index.json").exists():
                return subdir

    raise FileNotFoundError(
        f"Không tìm thấy model SDXL local tại '{config.SDXL_MODEL_PATH}' "
        f"hoặc trong thư mục '{config.MODELS_DIR}'.\n"
        "Vui lòng tải file SDXL (.safetensors) đặt vào thư mục models/ "
        "(ví dụ: models/sdxl_base_1.0.safetensors) rồi chạy lại."
    )


def load_sdxl_pipeline():
    """Nạp StableDiffusionXLPipeline local (+ LoRA tùy chọn) với tối ưu VRAM 6GB."""
    try:
        import torch
        from diffusers import StableDiffusionXLPipeline
    except ImportError as exc:
        raise RuntimeError(
            "Thiếu thư viện sinh ảnh (torch, diffusers, transformers, accelerate, safetensors).\n"
            "Vui lòng cài đặt theo hướng dẫn trong requirements.txt."
        ) from exc

    if not torch.cuda.is_available():
        raise RuntimeError(
            "Không phát hiện GPU CUDA. Tool yêu cầu PyTorch bản CUDA để chạy SDXL trên GPU."
        )

    model_path = _resolve_model_path()
    print(f"[SDXL] Đang nạp model local từ: {model_path}")

    if model_path.is_file() and model_path.suffix.lower() == ".safetensors":
        pipe = StableDiffusionXLPipeline.from_single_file(
            str(model_path),
            torch_dtype=torch.float16,
            use_safetensors=True,
            local_files_only=True,
        )
    else:
        has_fp16_variant = (
            model_path / "unet" / "diffusion_pytorch_model.fp16.safetensors"
        ).exists()
        load_kwargs: dict[str, object] = {
            "torch_dtype": torch.float16,
            "use_safetensors": True,
            "local_files_only": True,
        }
        if has_fp16_variant:
            load_kwargs["variant"] = "fp16"
        pipe = StableDiffusionXLPipeline.from_pretrained(str(model_path), **load_kwargs)

    # Nạp LoRA nếu được cấu hình trong config.py
    if config.SDXL_LORA_PATH is not None:
        lora_path = Path(config.SDXL_LORA_PATH)
        if not lora_path.exists():
            raise FileNotFoundError(f"Không tìm thấy file LoRA tại: {lora_path}")
        print(f"[SDXL] Đang nạp LoRA từ: {lora_path} (scale={config.SDXL_LORA_SCALE})")
        pipe.load_lora_weights(str(lora_path), local_files_only=True)
        if hasattr(pipe, "fuse_lora"):
            pipe.fuse_lora(lora_scale=config.SDXL_LORA_SCALE)

    # Tối ưu VRAM: nếu VRAM trống < 10.0GB dùng sequential_cpu_offload để tránh tràn sang RAM trên GPU 6-8GB
    free_vram_gb = torch.cuda.mem_get_info()[0] / (1024**3)
    if free_vram_gb < 10.0 and hasattr(pipe, "enable_sequential_cpu_offload"):
        print(f"[SDXL] VRAM trống {free_vram_gb:.1f}GB < 10.0GB -> bật sequential_cpu_offload")
        pipe.enable_sequential_cpu_offload()
    else:
        pipe.enable_model_cpu_offload()

    if hasattr(pipe, "enable_attention_slicing"):
        pipe.enable_attention_slicing("max")
    if hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()
    elif hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_slicing"):
        pipe.vae.enable_slicing()

    if hasattr(pipe, "enable_vae_tiling"):
        pipe.enable_vae_tiling()
    elif hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    return pipe, torch


def release_vram(pipe, torch_module) -> None:
    """Giải phóng toàn bộ VRAM sau khi sinh xong ảnh/sprite."""
    del pipe
    gc.collect()
    if torch_module.cuda.is_available():
        torch_module.cuda.empty_cache()
        torch_module.cuda.ipc_collect()


def generate_backgrounds(
    timeline: TimelineConfig,
    regen: bool = False,
    only_scene: int | None = None,
) -> dict[int, Image.Image]:
    """Sinh (hoặc đọc từ cache) ảnh nền kích thước overscan cho từng cảnh."""
    target_w = int(round(timeline.width * config.BACKGROUND_OVERSCAN))
    target_h = int(round(timeline.height * config.BACKGROUND_OVERSCAN))

    cache_paths: dict[int, Path] = {}
    scenes_to_generate: list[int] = []

    for idx, scene in enumerate(timeline.scenes):
        cpath = _get_cache_path(timeline, idx, scene, target_w, target_h)
        cache_paths[idx] = cpath

        is_target_only = only_scene is not None and (idx + 1) == only_scene
        must_regen = regen or is_target_only
        if must_regen or not cpath.exists():
            scenes_to_generate.append(idx)

    if not scenes_to_generate:
        print(f"[CACHE] Đã có sẵn toàn bộ {len(timeline.scenes)} ảnh nền trong cache, bỏ qua SDXL.")
    else:
        print(
            f"[SDXL] Cần sinh {len(scenes_to_generate)}/{len(timeline.scenes)} ảnh nền "
            f"({config.SDXL_GEN_WIDTH}x{config.SDXL_GEN_HEIGHT} -> {target_w}x{target_h})..."
        )
        pipe, torch_module = load_sdxl_pipeline()
        try:
            for idx in scenes_to_generate:
                scene = timeline.scenes[idx]
                full_prompt = timeline.get_full_prompt(scene)
                scene_seed = timeline.seed + idx
                generator = torch_module.Generator(device="cpu").manual_seed(scene_seed)

                print(f"[SDXL] Đang sinh Cảnh {idx + 1}/{len(timeline.scenes)} (seed={scene_seed})...")
                result = pipe(
                    prompt=full_prompt,
                    negative_prompt=timeline.negative_prompt or None,
                    width=config.SDXL_GEN_WIDTH,
                    height=config.SDXL_GEN_HEIGHT,
                    num_inference_steps=config.SDXL_STEPS,
                    guidance_scale=config.SDXL_GUIDANCE_SCALE,
                    generator=generator,
                )
                raw_img: Image.Image = result.images[0].convert("RGB")
                upscaled = raw_img.resize(
                    (target_w, target_h),
                    resample=Image.Resampling.LANCZOS,
                )
                upscaled.save(cache_paths[idx], format="PNG")
        finally:
            release_vram(pipe, torch_module)
            print("[SDXL] Đã giải phóng VRAM.")

    backgrounds: dict[int, Image.Image] = {}
    for idx, cpath in cache_paths.items():
        with Image.open(cpath) as img:
            backgrounds[idx] = img.convert("RGB")
    return backgrounds

