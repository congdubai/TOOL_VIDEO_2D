"""Stage 1: Asset Preparation cho V6 Hybrid (JSON-driven SDXL + U2-Net + Cache + OOM Fallback)."""

from __future__ import annotations

import gc
import os
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageEnhance, ImageFilter

import config
from v6.art_direction import StyleDirection
from v6.asset_library import (
    compute_asset_content_hash,
    find_existing_asset_image,
    get_cached_asset_paths,
    import_external_asset,
    load_asset_metadata,
    save_asset_metadata,
)
from v6.sdxl_profiles import (
    apply_vram_optimization,
    configure_pipeline_scheduler,
    get_model_profile,
    resolve_vram_fallback_chain,
)


def _extract_ai_asset_specs(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Thu thập danh sách ai_assets cần chuẩn bị từ root JSON và các scenes."""
    specs_by_id: dict[str, dict[str, Any]] = {}

    def _register(item: dict[str, Any], default_category: str = "backgrounds") -> None:
        if not isinstance(item, dict):
            return
        aid = str(item.get("asset_id") or item.get("id") or "").strip()
        if not aid:
            return
        merged = {**specs_by_id.get(aid, {}), **item, "asset_id": aid}
        if "category" not in merged:
            merged["category"] = (
                "transparent_props"
                if bool(merged.get("background_removal", False)) or merged.get("type") in ("prop", "interactive_prop")
                else default_category
            )
        specs_by_id[aid] = merged

    for item in doc.get("ai_assets", []) if isinstance(doc.get("ai_assets"), list) else []:
        _register(item)

    for sc in doc.get("scenes", []) if isinstance(doc.get("scenes"), list) else []:
        if not isinstance(sc, dict):
            continue
        bg = sc.get("background")
        if isinstance(bg, dict) and (bg.get("ai_asset") or bg.get("prompt")):
            bg_spec = bg.get("ai_asset") if isinstance(bg.get("ai_asset"), dict) else bg
            _register(
                {
                    **bg_spec,
                    "asset_id": str(bg_spec.get("asset_id") or f"bg_{sc.get('id', 'scene')}"),
                    "category": "backgrounds",
                    "background_removal": False,
                },
                default_category="backgrounds",
            )
        for key in ("ai_props", "interactive_props"):
            if isinstance(sc.get(key), list):
                for p in sc[key]:
                    _register({**p, "category": "transparent_props", "background_removal": p.get("background_removal", True)}, "transparent_props")
        for obj in sc.get("objects", []) if isinstance(sc.get("objects"), list) else []:
            if isinstance(obj, dict) and (obj.get("ai_asset") or obj.get("prompt")):
                _register(
                    {
                        **(obj.get("ai_asset") if isinstance(obj.get("ai_asset"), dict) else obj),
                        "asset_id": str(obj.get("asset_id") or obj.get("id") or ""),
                    },
                    default_category="transparent_props" if obj.get("background_removal", True) else "backgrounds",
                )

    return list(specs_by_id.values())


def _align_dim64(val: int) -> int:
    return max(256, (int(val) // 64) * 64)


def prepare_project_assets(
    doc: dict[str, Any],
    *,
    regen: bool = False,
    only_missing: bool = True,
    preferred_vram_mode: str | None = None,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, dict[str, Any]]:
    """Stage 1: Sinh các ảnh còn thiếu bằng SDXL, giải phóng SDXL, rồi tách nền U2-Net và chuẩn bị metadata."""
    specs = _extract_ai_asset_specs(doc)
    if not specs:
        return {}

    style_dir = StyleDirection.from_dict(doc.get("style_direction") if isinstance(doc.get("style_direction"), dict) else None)
    resolved: dict[str, dict[str, Any]] = {}
    pending_sdxl: list[dict[str, Any]] = []
    pending_rembg: list[dict[str, Any]] = []

    def _emit(stage: str, current: int, total: int, message: str) -> None:
        if progress_cb:
            progress_cb({"stage": stage, "current": current, "total": max(1, total), "message": message})

    for spec in specs:
        aid = spec["asset_id"]
        category = str(spec.get("category") or "backgrounds")
        is_prop = category == "transparent_props" or bool(spec.get("background_removal", False))
        ext_src = spec.get("external_image") or spec.get("image_path")
        if ext_src and Path(str(ext_src)).exists() and not spec.get("prompt"):
            dest = import_external_asset(
                asset_id=aid,
                source_path=str(ext_src),
                category=category,
                metadata=spec.get("metadata") or spec,
            )
            resolved[aid] = {"asset_id": aid, "path": str(dest), "category": category, "cached": True, "metadata": load_asset_metadata(aid)}
            continue

        profile = get_model_profile(spec.get("model_profile"))
        width = _align_dim64(int(spec.get("width") or (768 if is_prop else config.SDXL_GEN_WIDTH)))
        height = _align_dim64(int(spec.get("height") or (768 if is_prop else config.SDXL_GEN_HEIGHT)))
        steps = int(spec.get("steps") or profile.steps)
        guidance_scale = float(spec.get("guidance_scale") if spec.get("guidance_scale") is not None else profile.guidance_scale)
        seed = int(spec.get("seed") if spec.get("seed") is not None else doc.get("seed", 42))

        full_prompt = style_dir.build_prompt(
            str(spec.get("prompt") or spec.get("image_prompt") or aid),
            art_style=spec.get("art_style"),
            camera_perspective=spec.get("camera_perspective"),
            is_prop=is_prop,
        )
        full_neg = style_dir.build_negative_prompt(spec.get("negative_prompt"), is_prop=is_prop)

        content_hash = compute_asset_content_hash(
            model_profile=profile.profile_id,
            prompt=full_prompt,
            negative_prompt=full_neg,
            seed=seed,
            width=width,
            height=height,
            scheduler=profile.scheduler_class,
            steps=steps,
            guidance_scale=guidance_scale,
            background_removal=is_prop,
            art_style=f"{spec.get('art_style') or ''}|{style_dir.quality_mode}",
            camera_perspective=str(spec.get("camera_perspective") or ""),
            reference_image=str(spec.get("reference_image") or ""),
        )
        paths = get_cached_asset_paths(aid, content_hash, category=category)
        existing = None if regen else find_existing_asset_image(aid, content_hash=content_hash, category=category)

        if existing is not None and only_missing and not regen:
            meta = load_asset_metadata(aid)
            if not meta:
                meta = _save_default_asset_meta(aid, spec, existing, content_hash, category, is_prop)
            resolved[aid] = {"asset_id": aid, "path": str(existing), "category": category, "cached": True, "content_hash": content_hash, "metadata": meta}
        else:
            pending_sdxl.append({
                "spec": spec,
                "asset_id": aid,
                "category": category,
                "is_prop": is_prop,
                "profile": profile,
                "width": width,
                "height": height,
                "steps": steps,
                "guidance_scale": guidance_scale,
                "seed": seed,
                "full_prompt": full_prompt,
                "full_neg": full_neg,
                "content_hash": content_hash,
                "target_path": paths["image"],
            })

    # Stage 1A: Load SDXL & sinh các ảnh còn thiếu (có fallback OOM)
    if pending_sdxl:
        import torch
        from diffusers import StableDiffusionXLPipeline
        import image_gen

        if not torch.cuda.is_available():
            raise RuntimeError("Không phát hiện GPU CUDA để sinh ảnh AI local.")

        model_path = image_gen._resolve_model_path()
        free_vram_gb = torch.cuda.mem_get_info()[0] / (1024**3)
        fallback_chain = resolve_vram_fallback_chain(preferred_vram_mode, free_vram_gb)

        for idx, job in enumerate(pending_sdxl):
            _emit("asset_generation", idx, len(pending_sdxl), f"Đang sinh ảnh '{job['asset_id']}' ({job['width']}x{job['height']})...")
            prof = job["profile"]
            if prof.lora_filename:
                lora_p = config.MODELS_DIR / "loras" / prof.lora_filename
                if not lora_p.exists():
                    raise FileNotFoundError(
                        f"Profile '{prof.profile_id}' cần file LoRA '{lora_p}'. "
                        "Chưa tự động tải trọng số vì cần xác nhận của người dùng."
                    )

            generated_img: Image.Image | None = None
            last_err: Exception | None = None
            for mode in fallback_chain:
                pipe = None
                try:
                    pipe = StableDiffusionXLPipeline.from_pretrained(
                        str(model_path),
                        torch_dtype=torch.float16,
                        use_safetensors=True,
                        variant="fp16" if (model_path / "unet" / "diffusion_pytorch_model.fp16.safetensors").exists() else None,
                        local_files_only=True,
                    )
                    if prof.lora_filename:
                        pipe.load_lora_weights(str(config.MODELS_DIR / "loras" / prof.lora_filename), local_files_only=True)
                        if hasattr(pipe, "fuse_lora"):
                            pipe.fuse_lora(lora_scale=1.0)
                    configure_pipeline_scheduler(pipe, prof)
                    apply_vram_optimization(pipe, mode)
                    gen = torch.Generator(device="cpu").manual_seed(job["seed"])
                    out = pipe(
                        prompt=job["full_prompt"],
                        negative_prompt=job["full_neg"],
                        width=job["width"],
                        height=job["height"],
                        num_inference_steps=job["steps"],
                        guidance_scale=job["guidance_scale"],
                        generator=gen,
                    )
                    generated_img = out.images[0].convert("RGB")
                    break
                except torch.cuda.OutOfMemoryError as oom_err:
                    last_err = oom_err
                    continue
                finally:
                    if pipe is not None:
                        image_gen.release_vram(pipe, torch)
                    gc.collect()
                    torch.cuda.empty_cache()

            if generated_img is None:
                raise RuntimeError(f"Không thể sinh ảnh '{job['asset_id']}' sau các bước fallback OOM: {last_err}")

            if not job["is_prop"]:
                # Làm sắc nét line-art và cân bằng tương phản nhẹ để không bị mềm/nhòe painterly
                if style_dir.quality_mode == "sharp_line_art":
                    generated_img = generated_img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=155, threshold=2))
                    generated_img = ImageEnhance.Contrast(generated_img).enhance(1.06)
                else:
                    generated_img = generated_img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=3))

            job["target_path"].parent.mkdir(parents=True, exist_ok=True)
            generated_img.save(job["target_path"], format="PNG")
            if job["is_prop"]:
                pending_rembg.append(job)
            else:
                meta = _save_default_asset_meta(job["asset_id"], job["spec"], job["target_path"], job["content_hash"], job["category"], False)
                resolved[job["asset_id"]] = {
                    "asset_id": job["asset_id"],
                    "path": str(job["target_path"]),
                    "category": job["category"],
                    "cached": False,
                    "content_hash": job["content_hash"],
                    "metadata": meta,
                }
        _emit("asset_generation", len(pending_sdxl), len(pending_sdxl), "Hoàn tất sinh ảnh SDXL.")

    # Stage 1B: Giải phóng SDXL xong mới chạy U2-Net tách nền
    if pending_rembg:
        os.environ.setdefault("U2NET_HOME", str(config.MODELS_DIR / "u2net"))
        import rembg

        sess = rembg.new_session("u2net")
        for idx, job in enumerate(pending_rembg):
            _emit("background_removal", idx, len(pending_rembg), f"Đang tách nền U2-Net cho '{job['asset_id']}'...")
            with Image.open(job["target_path"]) as rgb_img:
                rgba = rembg.remove(rgb_img.convert("RGB"), session=sess).convert("RGBA")
            rgba.save(job["target_path"], format="PNG")
            meta = _save_default_asset_meta(job["asset_id"], job["spec"], job["target_path"], job["content_hash"], job["category"], True)
            resolved[job["asset_id"]] = {
                "asset_id": job["asset_id"],
                "path": str(job["target_path"]),
                "category": job["category"],
                "cached": False,
                "content_hash": job["content_hash"],
                "metadata": meta,
            }
        _emit("background_removal", len(pending_rembg), len(pending_rembg), "Hoàn tất tách nền U2-Net.")

    _emit("asset_preparation", len(specs), len(specs), f"Đã chuẩn bị xong {len(resolved)}/{len(specs)} asset V6.")
    return resolved


def _save_default_asset_meta(
    asset_id: str,
    spec: dict[str, Any],
    image_path: Path,
    content_hash: str,
    category: str,
    is_prop: bool,
) -> dict[str, Any]:
    with Image.open(image_path) as img:
        w, h = img.size
        bbox = [0, 0, w, h]
        if is_prop and img.mode == "RGBA":
            alpha_bbox = img.getchannel("A").getbbox()
            if alpha_bbox:
                bbox = list(alpha_bbox)

    anchors = spec.get("anchors") if isinstance(spec.get("anchors"), dict) else {}
    meta = {
        "asset_id": asset_id,
        "category": category,
        "image_path": str(image_path),
        "content_hash": content_hash,
        "width": w,
        "height": h,
        "bounding_box": spec.get("bounding_box") or bbox,
        "pivot": spec.get("pivot") or anchors.get("pivot") or [0.5, 1.0],
        "seat_anchor": spec.get("seat_anchor") or anchors.get("seat_anchor") or [0.5, 0.56],
        "hand_anchor": spec.get("hand_anchor") or anchors.get("hand_anchor") or [0.5, 0.45],
        "foot_anchor": spec.get("foot_anchor") or anchors.get("foot_anchor") or [0.5, 0.95],
        "surface_anchor": spec.get("surface_anchor") or anchors.get("surface_anchor") or [0.5, 0.42],
        "ground_contact": spec.get("ground_contact") or anchors.get("ground_contact") or [0.5, 0.96],
        "backrest_anchor": spec.get("backrest_anchor") or anchors.get("backrest_anchor") or [0.28, 0.35],
        "occlusion_mask": spec.get("occlusion_mask"),
        "depth_layer": spec.get("depth_layer") or ("interactive_props" if is_prop else "background"),
    }
    save_asset_metadata(asset_id, meta)
    return meta

