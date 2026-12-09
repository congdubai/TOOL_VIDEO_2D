"""Character Package Manager — Quản lý gói nhân vật Chibi V2 (gom gọn bộ phận + sync Cloudflare R2)."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any

from PIL import Image

import config
from studio.character_engine import (
    ChibiCharacterRenderer,
    load_character_manifest,
    save_character_manifest,
)


def get_package_dir(char_id: str) -> Path:
    d = config.ASSETS_DIR / "chibi_characters" / str(char_id).strip()
    d.mkdir(parents=True, exist_ok=True)
    for sub in ("parts", "expressions", "poses"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def _classify_package_files(pkg_dir: Path) -> dict[str, Any]:
    parts: dict[str, str] = {}
    expressions: dict[str, str] = {}
    poses: dict[str, str] = {}
    for p in sorted((pkg_dir / "parts").glob("*.png")):
        parts[p.stem] = str(p)
    for p in sorted((pkg_dir / "expressions").glob("*.png")):
        expressions[p.stem] = str(p)
    for p in sorted((pkg_dir / "poses").glob("*.png")):
        poses[p.stem] = str(p)
    preview_p = pkg_dir / "preview.png"
    full_body_p = pkg_dir / "full_body.png"
    return {
        "preview_image": str(preview_p) if preview_p.exists() else None,
        "full_body": str(full_body_p) if full_body_p.exists() else None,
        "parts": parts,
        "expressions": expressions,
        "poses": poses,
    }


def generate_package_preview(char_id: str, asset_manager: Any | None = None) -> Path | None:
    """Tạo ảnh preview.png cho Character Package từ manifest hiện tại."""
    pkg_dir = get_package_dir(char_id)
    manifest = load_character_manifest(char_id)
    if not manifest:
        return None
    if asset_manager is not None:
        try:
            cr = ChibiCharacterRenderer(asset_manager)
            img = cr.render_character({"id": char_id, "asset": char_id}, emotion="normal", is_talking=False, is_blinking=False, scale=1.0)
            out = pkg_dir / "preview.png"
            img.save(out, format="PNG")
            return out
        except Exception:
            pass
    # Fallback: lấy body hoặc full_body hoặc ảnh đầu tiên trong parts/
    for cand in [pkg_dir / "full_body.png", *sorted((pkg_dir / "parts").glob("*.png")), *sorted((pkg_dir / "poses").glob("*.png"))]:
        if cand.exists():
            with Image.open(cand) as im:
                out = pkg_dir / "preview.png"
                im.convert("RGBA").save(out, format="PNG")
                return out
    return None


def list_character_packages() -> list[dict[str, Any]]:
    root = config.ASSETS_DIR / "chibi_characters"
    root.mkdir(parents=True, exist_ok=True)
    packages: list[dict[str, Any]] = []
    for d in sorted(root.iterdir()):
        if not d.is_dir():
            continue
        mp = d / "manifest.json"
        manifest = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {"id": d.name, "name": d.name, "type": "layered", "layers": [], "expressions": {}}
        files = _classify_package_files(d)
        packages.append({
            "char_id": d.name,
            "name": manifest.get("name", d.name),
            "type": manifest.get("type", "layered"),
            "preview_url": f"/api/chibi/packages/{d.name}/preview" if files["preview_image"] else None,
            "counts": {
                "parts": len(files["parts"]),
                "expressions": len(files["expressions"]),
                "poses": len(files["poses"]),
                "layers": len(manifest.get("layers", [])),
            },
            "manifest": manifest,
            **files,
        })
    return packages


def get_character_package(char_id: str) -> dict[str, Any]:
    pkg_dir = get_package_dir(char_id)
    manifest = load_character_manifest(char_id) or {
        "id": char_id,
        "name": char_id,
        "type": "layered",
        "canvas_width": 360,
        "canvas_height": 440,
        "layers": [],
        "expressions": {},
        "animation_presets": {},
    }
    files = _classify_package_files(pkg_dir)
    return {
        "char_id": char_id,
        "name": manifest.get("name", char_id),
        "preview_url": f"/api/chibi/packages/{char_id}/preview" if files["preview_image"] else None,
        "manifest": manifest,
        **files,
    }


def save_sliced_sprites_to_package(
    char_id: str,
    sprites: list[tuple[str, str, Image.Image]],  # (slot_type: 'parts'|'expressions'|'poses'|'full_body', name, PIL Image)
    *,
    anchor_x: float = 0.5,
    anchor_y: float = 0.5,
) -> dict[str, Any]:
    """Lưu danh sách sprite đã cắt trực tiếp vào Character Package và cập nhật manifest.json."""
    pkg_dir = get_package_dir(char_id)
    manifest = load_character_manifest(char_id) or {
        "id": char_id,
        "name": char_id,
        "type": "layered",
        "canvas_width": 360,
        "canvas_height": 440,
        "layers": [],
        "expressions": {},
        "animation_presets": {},
    }
    layers_by_name = {str(l.get("name")): l for l in manifest.get("layers", []) if isinstance(l, dict) and l.get("name")}
    saved_paths: list[str] = []

    for slot_type, raw_name, img in sprites:
        clean_name = "".join(c if (c.isalnum() or c in ("_", "-")) else "_" for c in str(raw_name).strip()) or "sprite"
        if slot_type == "full_body":
            dest = pkg_dir / "full_body.png"
            img.convert("RGBA").save(dest, format="PNG")
            manifest["full_body"] = str(dest)
        elif slot_type == "expressions":
            dest = pkg_dir / "expressions" / f"{clean_name}.png"
            img.convert("RGBA").save(dest, format="PNG")
            manifest.setdefault("expressions", {})[clean_name] = str(dest)
        elif slot_type == "poses":
            dest = pkg_dir / "poses" / f"{clean_name}.png"
            img.convert("RGBA").save(dest, format="PNG")
            manifest.setdefault("poses", {})[clean_name] = str(dest)
        else:
            dest = pkg_dir / "parts" / f"{clean_name}.png"
            img.convert("RGBA").save(dest, format="PNG")
            default_hidden = clean_name in ("left_hand", "right_hand", "floating_hand")
            if clean_name in layers_by_name:
                layers_by_name[clean_name]["sprite"] = str(dest)
                layers_by_name[clean_name]["anchor_x"] = anchor_x
                layers_by_name[clean_name]["anchor_y"] = anchor_y
            else:
                new_layer = {
                    "name": clean_name,
                    "sprite": str(dest),
                    "x": 0,
                    "y": -40 if clean_name == "head" else (60 if clean_name == "body" else 0),
                    "z_index": 5 if clean_name == "body" else (10 if clean_name == "head" else 14),
                    "parent": "head" if clean_name in ("eyes", "eyebrows", "mouth") else ("body" if clean_name != "body" else None),
                    "anchor_x": anchor_x,
                    "anchor_y": anchor_y,
                    "rotation": 0,
                    "scale": 1.0,
                    "visible": not default_hidden,
                }
                manifest.setdefault("layers", []).append(new_layer)
                layers_by_name[clean_name] = new_layer
        saved_paths.append(str(dest))

    save_character_manifest(char_id, manifest)
    generate_package_preview(char_id)
    return {"char_id": char_id, "saved": saved_paths, "manifest": manifest}


def export_character_package_zip(char_id: str) -> bytes:
    """Đóng gói toàn bộ Character Package thành file .zip."""
    pkg_dir = get_package_dir(char_id)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(pkg_dir.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=str(p.relative_to(pkg_dir)).replace("\\", "/"))
    return buf.getvalue()


def import_character_package_zip(char_id: str, zip_bytes: bytes) -> dict[str, Any]:
    """Giải nén gói Character Package (.zip) vào thư mục nhân vật một cách an toàn."""
    pkg_dir = get_package_dir(char_id)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = Path(info.filename)
            if rel.is_absolute() or ".." in rel.parts:
                continue
            dest = (pkg_dir / rel).resolve()
            if pkg_dir.resolve() not in dest.parents:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(info.filename))
    return get_character_package(char_id)

