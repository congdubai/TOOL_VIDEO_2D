"""Thư viện Asset & Cache theo Asset ID + Content Hash cho TOOL_VIDEO_2D V6 Hybrid."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from PIL import Image

import config

V6_LIBRARY_DIR: Path = config.ASSETS_DIR / "library" / "v6"
V6_CATEGORIES: tuple[str, ...] = (
    "backgrounds",
    "transparent_props",
    "vector_objects",
    "characters",
    "effects",
    "masks",
    "interaction_metadata",
)


def ensure_v6_library_dirs() -> dict[str, Path]:
    V6_LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for cat in V6_CATEGORIES:
        p = V6_LIBRARY_DIR / cat
        p.mkdir(parents=True, exist_ok=True)
        paths[cat] = p
    return paths


def compute_asset_content_hash(
    *,
    model_profile: str,
    prompt: str,
    negative_prompt: str,
    seed: int,
    width: int,
    height: int,
    scheduler: str,
    steps: int,
    guidance_scale: float,
    background_removal: bool = False,
    art_style: str = "",
    camera_perspective: str = "",
    reference_image: str = "",
) -> str:
    """Tính SHA-256 rút gọn (24 ký tự) từ toàn bộ tham số sinh ảnh."""
    payload = json.dumps(
        {
            "model_profile": model_profile,
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "seed": int(seed),
            "width": int(width),
            "height": int(height),
            "scheduler": scheduler,
            "steps": int(steps),
            "guidance_scale": round(float(guidance_scale), 4),
            "background_removal": bool(background_removal),
            "art_style": art_style,
            "camera_perspective": camera_perspective,
            "reference_image": reference_image,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _safe_id(asset_id: str) -> str:
    clean = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in str(asset_id).strip())
    return clean or "asset"


def get_cached_asset_paths(asset_id: str, content_hash: str, category: str = "backgrounds") -> dict[str, Path]:
    dirs = ensure_v6_library_dirs()
    aid = _safe_id(asset_id)
    cat_dir = dirs.get(category, dirs["backgrounds"])
    image_path = cat_dir / f"{aid}__{content_hash}.png"
    meta_path = dirs["interaction_metadata"] / f"{aid}.json"
    mask_path = dirs["masks"] / f"{aid}_mask.png"
    return {
        "image": image_path,
        "metadata": meta_path,
        "mask": mask_path,
    }


def find_existing_asset_image(asset_id: str, content_hash: str | None = None, category: str | None = None) -> Path | None:
    """Tìm ảnh đã cache theo (asset_id, content_hash) hoặc mới nhất theo asset_id."""
    dirs = ensure_v6_library_dirs()
    aid = _safe_id(asset_id)
    search_cats = [category] if category and category in dirs else ["backgrounds", "transparent_props", "effects", "masks"]
    for cat in search_cats:
        cdir = dirs[cat]
        if content_hash:
            exact = cdir / f"{aid}__{content_hash}.png"
            if exact.exists():
                return exact
        # Hỗ trợ external import đặt trực tiếp <asset_id>.png hoặc <asset_id>__*.png
        direct = cdir / f"{aid}.png"
        if direct.exists():
            return direct
        matches = sorted(cdir.glob(f"{aid}__*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        if matches:
            return matches[0]
    return None


def load_asset_metadata(asset_id: str) -> dict[str, Any]:
    dirs = ensure_v6_library_dirs()
    meta_path = dirs["interaction_metadata"] / f"{_safe_id(asset_id)}.json"
    if not meta_path.exists():
        return {}
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_asset_metadata(asset_id: str, metadata: dict[str, Any]) -> Path:
    dirs = ensure_v6_library_dirs()
    aid = _safe_id(asset_id)
    meta_path = dirs["interaction_metadata"] / f"{aid}.json"
    existing = load_asset_metadata(aid)
    merged = {**existing, **metadata, "asset_id": asset_id}
    meta_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta_path


def import_external_asset(
    *,
    asset_id: str,
    source_path: str | Path,
    category: str = "transparent_props",
    metadata: dict[str, Any] | None = None,
) -> Path:
    """Nhập ảnh từ công cụ bên ngoài vào thư viện V6 để tái sử dụng giữa các project."""
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"Không tìm thấy ảnh nguồn để nhập: {src}")
    dirs = ensure_v6_library_dirs()
    cat = category if category in dirs else "transparent_props"
    aid = _safe_id(asset_id)
    dest = dirs[cat] / f"{aid}.png"
    with Image.open(src) as img:
        mode = "RGBA" if cat in ("transparent_props", "effects") else "RGB"
        img.convert(mode).save(dest, format="PNG")
    save_asset_metadata(
        asset_id,
        {
            **(metadata or {}),
            "category": cat,
            "image_path": str(dest),
            "source": "external_import",
            "width": img.width,
            "height": img.height,
        },
    )
    return dest


def apply_custom_mask_to_asset(asset_id: str, mask_image: Image.Image) -> Path:
    """Cập nhật alpha mask tùy chỉnh cho prop tách nền khi U2-Net chưa chuẩn."""
    dirs = ensure_v6_library_dirs()
    aid = _safe_id(asset_id)
    img_path = find_existing_asset_image(asset_id, category="transparent_props") or find_existing_asset_image(asset_id)
    if img_path is None or not img_path.exists():
        raise FileNotFoundError(f"Không tìm thấy asset '{asset_id}' để áp dụng mask.")
    mask_path = dirs["masks"] / f"{aid}_mask.png"
    with Image.open(img_path) as base_img:
        rgba = base_img.convert("RGBA")
        alpha = mask_image.convert("L").resize(rgba.size, Image.Resampling.BILINEAR)
        alpha.save(mask_path, format="PNG")
        rgba.putalpha(alpha)
        rgba.save(img_path, format="PNG")
    save_asset_metadata(asset_id, {"occlusion_mask": str(mask_path), "custom_alpha_mask": str(mask_path)})
    return img_path


def delete_asset_cache(asset_id: str | None = None) -> int:
    """Xóa cache của một asset cụ thể hoặc toàn bộ cache V6."""
    dirs = ensure_v6_library_dirs()
    removed = 0
    for cat in ("backgrounds", "transparent_props", "effects", "masks", "interaction_metadata"):
        cdir = dirs[cat]
        if asset_id:
            aid = _safe_id(asset_id)
            for p in list(cdir.glob(f"{aid}*.png")) + list(cdir.glob(f"{aid}.json")):
                if p.is_file():
                    p.unlink()
                    removed += 1
        else:
            for p in cdir.iterdir():
                if p.is_file():
                    p.unlink()
                    removed += 1
    return removed


def list_v6_library() -> dict[str, list[dict[str, Any]]]:
    """Liệt kê toàn bộ tài nguyên trong thư viện V6 theo từng nhóm."""
    dirs = ensure_v6_library_dirs()
    result: dict[str, list[dict[str, Any]]] = {cat: [] for cat in V6_CATEGORIES}
    for cat in V6_CATEGORIES:
        cdir = dirs[cat]
        for p in sorted(cdir.iterdir()):
            if not p.is_file():
                continue
            stem = p.stem.split("__")[0]
            item: dict[str, Any] = {
                "filename": p.name,
                "asset_id": stem,
                "path": str(p),
                "size_kb": round(p.stat().st_size / 1024.0, 1),
                "category": cat,
            }
            if cat in ("backgrounds", "transparent_props", "effects", "masks"):
                item["url"] = f"/api/v6/library/file/{cat}/{p.name}"
                meta = load_asset_metadata(stem)
                if meta:
                    item["metadata"] = meta
            elif cat == "interaction_metadata" and p.suffix == ".json":
                try:
                    item["metadata"] = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    item["metadata"] = {}
            result[cat].append(item)
    return result

