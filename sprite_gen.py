"""Sinh sprite đầu, thân và full_body cho nhân vật bằng SDXL local + rembg, lưu cache PNG."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

import config
import image_gen
from timeline import TimelineConfig

# Trỏ U2NET_HOME vào thư mục models/u2net để rembg chạy 100% offline trong workspace
os.environ.setdefault("U2NET_HOME", str(config.MODELS_DIR / "u2net"))

_EXPRESSION_PROMPTS: dict[str, str] = {
    "neutral": "calm relaxed expression, half-lidded eyes, slight neutral mouth",
    "happy": "happy smiling expression, cheerful bright eyes, big smile",
    "sad": "sad worried expression, drooping eyebrows, frowning mouth",
    "surprised": "surprised shocked expression, wide open eyes, open O mouth",
}

_POSE_PROMPTS: dict[str, str] = {
    "sitting": "sitting comfortably, relaxed posture",
    "talking": "standing and talking with slight hand gesture",
    "idle": "standing relaxed, arms at sides",
    "waving": "standing and waving hand cheerfully",
    "pointing": "standing and pointing forward",
    "walking": "walking forward",
    "running": "running forward",
    "jumping": "jumping in the air",
}


@dataclass
class CharacterSpec:
    """Thông tin cấu hình của một nhân vật trong characters.json."""

    id: str
    description: str
    seed: int
    shirt_color: str
    expressions: list[str]
    joints: dict[str, tuple[float, float]]


def load_characters() -> dict[str, CharacterSpec]:
    """Đọc danh sách nhân vật từ characters.json."""
    if not config.CHARACTERS_FILE.exists():
        raise FileNotFoundError(f"Không tìm thấy file cấu hình nhân vật: {config.CHARACTERS_FILE}")

    raw: dict[str, Any] = json.loads(config.CHARACTERS_FILE.read_text(encoding="utf-8"))
    specs: dict[str, CharacterSpec] = {}
    for key, item in raw.items():
        cid = str(item.get("id", key))
        joints_raw = item.get("joints", {})
        joints = {
            jname: (float(coords[0]), float(coords[1]))
            for jname, coords in joints_raw.items()
        }
        specs[cid] = CharacterSpec(
            id=cid,
            description=str(item["description"]),
            seed=int(item.get("seed", config.DEFAULT_SEED)),
            shirt_color=str(item.get("shirt_color", "yellow t-shirt")),
            expressions=[str(e) for e in item.get("expressions", ["neutral"])],
            joints=joints,
        )
    return specs


def _trim_transparent(img: Image.Image, pad: int = 8) -> Image.Image:
    """Cắt sát vùng có alpha > 12 để khớp tọa độ khớp nối chuẩn xác."""
    rgba = img.convert("RGBA")
    alpha = rgba.getchannel("A")
    mask = alpha.point(lambda p: 255 if p > 12 else 0)
    bbox = mask.getbbox()
    if bbox is None:
        return rgba
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(rgba.width, bbox[2] + pad)
    y1 = min(rgba.height, bbox[3] + pad)
    return rgba.crop((x0, y0, x1, y1))


def get_head_sprite_path(char_id: str, expression: str) -> Path:
    return config.CACHE_SPRITES_DIR / char_id / f"head_{expression}.png"


def get_torso_sprite_path(char_id: str) -> Path:
    return config.CACHE_SPRITES_DIR / char_id / "torso.png"


def get_full_body_sprite_path(char_id: str, pose: str, expression: str) -> Path:
    return config.CACHE_SPRITES_DIR / char_id / f"full_{pose}_{expression}.png"


def _collect_required_tasks(
    timeline: TimelineConfig | None,
    specs: dict[str, CharacterSpec],
    regen: bool,
) -> list[tuple[str, str, str, str, Path]]:
    """Liệt kê các sprite cần sinh: (char_id, kind, pose, expression, output_path)."""
    tasks: list[tuple[str, str, str, str, Path]] = []
    seen_paths: set[Path] = set()

    def add_task(cid: str, kind: str, pose: str, expr: str, path: Path) -> None:
        if path in seen_paths:
            return
        seen_paths.add(path)
        if regen or not path.exists():
            tasks.append((cid, kind, pose, expr, path))

    if timeline is None:
        # --sprites-only không kèm timeline hoặc sinh toàn bộ nhân vật trong characters.json
        for cid, spec in specs.items():
            add_task(cid, "torso", "", "", get_torso_sprite_path(cid))
            for expr in spec.expressions:
                add_task(cid, "head", "", expr, get_head_sprite_path(cid, expr))
        return tasks

    for scene_idx, scene in enumerate(timeline.scenes):
        for ch in scene.character:
            if ch.id not in specs:
                raise ValueError(
                    f"Cảnh {scene_idx + 1}: nhân vật id='{ch.id}' chưa được khai báo trong {config.CHARACTERS_FILE.name}."
                )
            if ch.mode == "full_body":
                add_task(
                    ch.id,
                    "full_body",
                    ch.pose,
                    ch.expression,
                    get_full_body_sprite_path(ch.id, ch.pose, ch.expression),
                )
            else:
                add_task(ch.id, "torso", "", "", get_torso_sprite_path(ch.id))
                add_task(
                    ch.id,
                    "head",
                    "",
                    ch.expression,
                    get_head_sprite_path(ch.id, ch.expression),
                )
    return tasks


def ensure_sprites(
    timeline: TimelineConfig | None = None,
    regen: bool = False,
) -> dict[str, CharacterSpec]:
    """Sinh các sprite còn thiếu bằng SDXL + rembg, lưu cache và giải phóng VRAM."""
    specs = load_characters()
    tasks = _collect_required_tasks(timeline, specs, regen=regen)

    if not tasks:
        print("[SPRITES] Đã có sẵn toàn bộ sprite nhân vật trong cache/sprites/, bỏ qua SDXL.")
        return specs

    try:
        import rembg
    except ImportError as exc:
        raise RuntimeError(
            "Thiếu thư viện 'rembg' để tách nền sprite. Vui lòng chạy: pip install rembg"
        ) from exc

    print(f"[SPRITES] Cần sinh {len(tasks)} sprite nhân vật bằng SDXL ({config.SPRITE_GEN_SIZE}x{config.SPRITE_GEN_SIZE})...")
    pipe, torch_module = image_gen.load_sdxl_pipeline()

    base_neg = (
        "text, watermark, signature, blurry, deformed, extra limbs, multiple characters, "
        "model sheet, turnaround, multiple views, 3d render, realistic, photorealistic, "
        "complex background, gradient background, shadow on background"
    )
    art_style = (
        "2D vector cartoon illustration, bold uniform black ink outlines, "
        "flat cel shading, clean solid colors, modern meme comic style"
    )

    raw_results: list[tuple[Path, Image.Image]] = []
    try:
        for idx, (cid, kind, pose, expr, out_path) in enumerate(tasks):
            spec = specs[cid]
            out_path.parent.mkdir(parents=True, exist_ok=True)

            if kind == "head":
                expr_desc = _EXPRESSION_PROMPTS.get(expr, expr)
                prompt = (
                    f"{spec.description}, {expr_desc}, single floating round cartoon head icon only, "
                    "facing right, centered with white margin, isolated on solid pure white background"
                )
                neg_prompt = (
                    f"{base_neg}, neck, collar, shoulders, chest, torso, shirt, suit, tie, "
                    "body, arms, hands, legs, full body"
                )
                seed = spec.seed + 10 + sum(ord(c) for c in expr)
            elif kind == "torso":
                prompt = (
                    f"{art_style}, {spec.shirt_color}, single front-facing empty torso garment only, "
                    "floating shirt from collar to waist, centered with white margin, isolated on solid pure white background"
                )
                neg_prompt = (
                    f"{base_neg}, head, face, eyes, hair, neck, arms, sleeves with hands, "
                    "hands, legs, feet, pants, shoes, mannequin, character"
                )
                seed = spec.seed + 50
            else:
                expr_desc = _EXPRESSION_PROMPTS.get(expr, expr)
                pose_desc = _POSE_PROMPTS.get(pose, pose)
                prompt = (
                    f"{spec.description}, {spec.shirt_color}, thin black stick arms, thin black stick legs, "
                    f"black rounded hands, full body wide shot from head to toe, {pose_desc}, {expr_desc}, "
                    "facing right, small centered character with large white margin, isolated on solid pure white background"
                )
                neg_prompt = (
                    f"{base_neg}, cropped, cut off, close-up, headless, missing head, out of frame"
                )
                seed = spec.seed + 100 + sum(ord(c) for c in f"{pose}_{expr}")

            print(f"[SPRITES] ({idx + 1}/{len(tasks)}) Đang sinh {cid}/{out_path.name} (seed={seed})...")
            generator = torch_module.Generator(device="cpu").manual_seed(seed)
            result = pipe(
                prompt=prompt,
                negative_prompt=neg_prompt,
                width=config.SPRITE_GEN_SIZE,
                height=config.SPRITE_GEN_SIZE,
                num_inference_steps=config.SPRITE_GEN_STEPS,
                guidance_scale=config.SDXL_GUIDANCE_SCALE,
                generator=generator,
            )
            raw_results.append((out_path, result.images[0].convert("RGB")))
    finally:
        image_gen.release_vram(pipe, torch_module)
        print("[SPRITES] Đã giải phóng VRAM.")

    # Tách nền bằng rembg SAU khi đã giải phóng VRAM của SDXL
    print(f"[SPRITES] Đang tách nền trong suốt cho {len(raw_results)} sprite bằng rembg...")
    rembg_session = rembg.new_session("u2net")
    for out_path, raw_rgb in raw_results:
        removed = rembg.remove(raw_rgb, session=rembg_session)
        trimmed = _trim_transparent(removed)
        trimmed.save(out_path, format="PNG")

    return specs

