"""Asset Manager – Quản lý thư viện tài nguyên đa phương tiện với ID ổn định & đường dẫn tương đối."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

import config
from v4.svg_renderer import render_svg_to_pil
from v5.perf_cache import BoundedLRUCache

ASSET_CATEGORIES: tuple[str, ...] = (
    "characters",
    "backgrounds",
    "foregrounds",
    "props",
    "effects",
    "audio",
    "fonts",
    "animations",
    "templates",
)

SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
SUPPORTED_VIDEO_EXTS = {".mp4", ".webm", ".mov"}
SUPPORTED_AUDIO_EXTS = {".wav", ".mp3", ".ogg"}
SUPPORTED_FONT_EXTS = {".ttf", ".otf"}


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_]+", "_", name.strip().lower()).strip("_")
    return s or f"asset_{uuid.uuid4().hex[:6]}"


class AssetManager:
    """Quản lý thư viện asset tập trung tại `assets/library/` với manifest JSON và cache RAM."""

    def __init__(self, library_dir: Path | None = None, cloud_library: Any | None = None) -> None:
        self.library_dir = (library_dir or (config.ASSETS_DIR / "library")).resolve()
        self.library_dir.mkdir(parents=True, exist_ok=True)
        for cat in ASSET_CATEGORIES:
            (self.library_dir / cat).mkdir(parents=True, exist_ok=True)
        self.thumb_dir = (config.CACHE_DIR / "thumbnails").resolve()
        self.thumb_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.library_dir / "manifest.json"
        self.cloud_library = cloud_library
        self._assets: dict[str, dict[str, Any]] = {}
        self._duplicate_warnings: list[str] = []
        self._image_cache: BoundedLRUCache[Image.Image] = BoundedLRUCache(max_items=256)
        self._seq_cache: BoundedLRUCache[list[Image.Image]] = BoundedLRUCache(max_items=48)
        self.load_manifest()

    def load_manifest(self) -> None:
        self._duplicate_warnings.clear()
        if self.manifest_path.exists():
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            items = raw.get("assets", []) if isinstance(raw, dict) else []
            self._assets = {}
            for item in items:
                aid = str(item.get("id", "")).strip()
                if not aid:
                    continue
                if aid in self._assets:
                    self._duplicate_warnings.append(aid)
                    continue
                self._assets[aid] = item
        else:
            self._assets = {}
            self.save_manifest()

    def save_manifest(self) -> None:
        payload = {"version": "1.0", "assets": list(self._assets.values())}
        self.manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def resolve_path(self, asset_id: str) -> Path | None:
        item = self._assets.get(asset_id)
        if not item:
            if self.cloud_library is not None:
                p_cloud = self.cloud_library.get_local_asset_path(asset_id)
                if p_cloud is not None:
                    return p_cloud
            if asset_id:
                p_direct = Path(asset_id)
                if p_direct.is_file():
                    return p_direct
                p_rel = (config.BASE_DIR / asset_id).resolve()
                if p_rel.is_file():
                    return p_rel
            return None
        rel = item.get("relative_path")
        if not rel:
            return None
        p = (self.library_dir / rel).resolve()
        if p.exists():
            return p
        # Fallback tương đối từ BASE_DIR
        p2 = (config.BASE_DIR / rel).resolve()
        return p2 if p2.exists() else None

    def _inspect_media(self, path: Path, kind: str) -> dict[str, Any]:
        ext = path.suffix.lower()
        info: dict[str, Any] = {"width": 0, "height": 0, "has_alpha": False, "duration": 0.0, "frame_count": 1}
        if path.is_dir():
            pngs = sorted([f for f in path.iterdir() if f.suffix.lower() in (".png", ".webp")])
            info["frame_count"] = len(pngs)
            if pngs:
                with Image.open(pngs[0]) as im:
                    info["width"], info["height"] = im.size
                    info["has_alpha"] = "A" in im.getbands()
            return info
        if ext == ".svg":
            info["width"], info["height"], info["has_alpha"] = 512, 512, True
            return info
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            with Image.open(path) as im:
                info["width"], info["height"] = im.size
                info["has_alpha"] = ("A" in im.getbands()) or (im.info.get("transparency") is not None)
                if ext == ".gif":
                    n = getattr(im, "n_frames", 1)
                    info["frame_count"] = int(n)
                    info["duration"] = round(n / 12.0, 2)
            return info
        if ext in SUPPORTED_VIDEO_EXTS:
            cap = cv2.VideoCapture(str(path))
            if cap.isOpened():
                info["width"] = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
                info["height"] = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
                fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1)
                fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
                info["frame_count"] = fc
                info["duration"] = round(fc / max(1.0, fps), 2)
                cap.release()
            info["has_alpha"] = ext == ".webm"
            return info
        if ext in SUPPORTED_AUDIO_EXTS:
            try:
                import soundfile as sf  # type: ignore

                f = sf.SoundFile(str(path))
                info["duration"] = round(len(f) / max(1, f.samplerate), 2)
                f.close()
            except Exception:  # noqa: BLE001
                pass
        return info

    def _generate_thumbnail(self, asset_id: str, path: Path) -> str | None:
        thumb_path = self.thumb_dir / f"{asset_id}.png"
        ext = path.suffix.lower()
        try:
            if path.is_dir():
                pngs = sorted([f for f in path.iterdir() if f.suffix.lower() in (".png", ".webp")])
                if not pngs:
                    return None
                im = Image.open(pngs[0]).convert("RGBA")
            elif ext == ".svg":
                im = render_svg_to_pil(path.read_text(encoding="utf-8"), 160, 160)
            elif ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                im = Image.open(path).convert("RGBA")
            elif ext in SUPPORTED_VIDEO_EXTS:
                cap = cv2.VideoCapture(str(path))
                ok, frame = cap.read()
                cap.release()
                if not ok:
                    return None
                im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA), mode="RGBA")
            else:
                return None
            im.thumbnail((160, 160), Image.Resampling.LANCZOS)
            im.save(thumb_path, format="PNG")
            return f"/cache/thumbnails/{asset_id}.png"
        except Exception:  # noqa: BLE001
            return None

    def _unique_id(self, desired: str) -> str:
        base = _slugify(desired)
        if base not in self._assets:
            return base
        i = 2
        while f"{base}_{i}" in self._assets:
            i += 1
        return f"{base}_{i}"

    def import_file(
        self,
        src_path: Path,
        *,
        category: str = "props",
        asset_id: str | None = None,
        name: str | None = None,
        tags: list[str] | None = None,
        sprite_sheet: dict[str, Any] | None = None,
        copy_to_library: bool = True,
    ) -> dict[str, Any]:
        cat = category if category in ASSET_CATEGORIES else "props"
        src = Path(src_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Không tìm thấy tài nguyên: {src}")

        aid = self._unique_id(asset_id or src.stem)
        if copy_to_library:
            dest = self.library_dir / cat / (f"{aid}{src.suffix.lower()}" if src.is_file() else aid)
            if src.is_dir():
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(src, dest)
            elif src != dest:
                shutil.copy2(src, dest)
        else:
            dest = src

        rel_path = dest.relative_to(self.library_dir).as_posix() if self.library_dir in dest.parents or dest == self.library_dir else dest.as_posix()
        kind = "sequence" if dest.is_dir() else ("sprite_sheet" if sprite_sheet else dest.suffix.lstrip(".").lower())
        meta = self._inspect_media(dest, kind)
        thumb_url = self._generate_thumbnail(aid, dest)

        entry: dict[str, Any] = {
            "id": aid,
            "name": name or src.stem,
            "category": cat,
            "kind": kind,
            "relative_path": rel_path,
            "tags": list(tags or []),
            "width": meta["width"],
            "height": meta["height"],
            "has_alpha": meta["has_alpha"],
            "duration": meta["duration"],
            "frame_count": meta["frame_count"],
            "thumbnail_url": thumb_url,
            "sprite_sheet": sprite_sheet,
        }
        self._assets[aid] = entry
        self._image_cache.clear()
        self._seq_cache.clear()
        self.save_manifest()
        return entry

    def import_bytes(
        self,
        filename: str,
        data: bytes,
        *,
        category: str = "props",
        asset_id: str | None = None,
        name: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        cat = category if category in ASSET_CATEGORIES else "props"
        ext = Path(filename).suffix.lower() or ".png"
        aid = self._unique_id(asset_id or Path(filename).stem)
        dest = self.library_dir / cat / f"{aid}{ext}"
        dest.write_bytes(data)
        return self.import_file(
            dest,
            category=cat,
            asset_id=aid,
            name=name or Path(filename).stem,
            tags=tags,
            copy_to_library=False,
        )

    def import_folder(self, folder: Path, *, category: str = "props", as_sequence: bool = False) -> list[dict[str, Any]]:
        folder = Path(folder).resolve()
        if not folder.is_dir():
            raise FileNotFoundError(f"Thư mục không tồn tại: {folder}")
        if as_sequence:
            return [self.import_file(folder, category=category)]
        imported: list[dict[str, Any]] = []
        allowed = SUPPORTED_IMAGE_EXTS | SUPPORTED_VIDEO_EXTS | SUPPORTED_AUDIO_EXTS | SUPPORTED_FONT_EXTS
        for item in sorted(folder.iterdir()):
            if item.is_file() and item.suffix.lower() in allowed:
                imported.append(self.import_file(item, category=category))
        return imported

    def list_assets(self, category: str | None = None, query: str = "", tag: str | None = None) -> list[dict[str, Any]]:
        q = query.strip().lower()
        out: list[dict[str, Any]] = []
        for item in self._assets.values():
            if category and item.get("category") != category:
                continue
            if tag and tag not in item.get("tags", []):
                continue
            if q and q not in item["id"].lower() and q not in str(item.get("name", "")).lower() and not any(q in str(t).lower() for t in item.get("tags", [])):
                continue
            p = self.resolve_path(item["id"])
            out.append({**item, "missing": p is None})
        return out

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        return self._assets.get(asset_id)

    def rename_asset_id(self, old_id: str, new_id: str) -> dict[str, Any]:
        if old_id not in self._assets:
            raise KeyError(f"Không tìm thấy asset '{old_id}'.")
        clean_new = _slugify(new_id)
        if clean_new in self._assets and clean_new != old_id:
            raise ValueError(f"ID '{clean_new}' đã tồn tại.")
        item = dict(self._assets.pop(old_id))
        item["id"] = clean_new
        self._assets[clean_new] = item
        self.save_manifest()
        return item

    def update_asset_meta(self, asset_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        if asset_id not in self._assets:
            raise KeyError(f"Không tìm thấy asset '{asset_id}'.")
        item = self._assets[asset_id]
        for k in ("name", "category", "tags", "sprite_sheet"):
            if k in patch:
                item[k] = patch[k]
        self.save_manifest()
        return item

    def replace_asset_file(self, asset_id: str, src_path: Path | None = None, data: bytes | None = None, filename: str | None = None) -> dict[str, Any]:
        """Thay thế file vật lý nhưng giữ nguyên ID để không hỏng JSON đang dùng."""
        if asset_id not in self._assets:
            raise KeyError(f"Không tìm thấy asset '{asset_id}'.")
        item = self._assets[asset_id]
        cat = item.get("category", "props")
        ext = Path(filename).suffix.lower() if filename else (src_path.suffix.lower() if src_path else Path(item["relative_path"]).suffix.lower())
        dest = self.library_dir / cat / f"{asset_id}{ext}"
        if data is not None:
            dest.write_bytes(data)
        elif src_path is not None:
            shutil.copy2(src_path, dest)
        item["relative_path"] = dest.relative_to(self.library_dir).as_posix()
        meta = self._inspect_media(dest, item.get("kind", "png"))
        item.update(meta)
        item["thumbnail_url"] = self._generate_thumbnail(asset_id, dest)
        self._image_cache.clear()
        self._seq_cache.clear()
        self.save_manifest()
        return item

    def detect_missing_assets(self, asset_ids: list[str] | None = None) -> list[str]:
        ids = asset_ids if asset_ids is not None else list(self._assets.keys())
        return [aid for aid in ids if self.resolve_path(aid) is None]

    def detect_duplicate_ids(self) -> list[str]:
        return list(self._duplicate_warnings)

    def get_asset_usage(self, asset_id: str, projects_dir: Path | None = None) -> list[str]:
        pdir = projects_dir or (config.BASE_DIR / "projects")
        if not pdir.exists():
            return []
        used_in: list[str] = []
        for jf in pdir.glob("*.json"):
            try:
                txt = jf.read_text(encoding="utf-8")
                if f'"{asset_id}"' in txt:
                    used_in.append(jf.name)
            except Exception:  # noqa: BLE001
                continue
        return used_in

    def load_image_rgba(self, asset_id: str, frame_index: int = 0) -> Image.Image | None:
        """Nạp ảnh RGBA từ cache RAM (không đọc ổ đĩa lặp lại mỗi frame)."""
        ckey = (asset_id, frame_index)
        cached = self._image_cache.get(ckey)
        if cached is not None:
            return cached
        p = self.resolve_path(asset_id)
        if p is None:
            return None
        item = self._assets.get(asset_id, {})
        ext = p.suffix.lower()
        try:
            if p.is_dir():
                seq = self.load_sequence(asset_id)
                if not seq:
                    return None
                img = seq[frame_index % len(seq)]
            elif ext == ".svg":
                w = max(64, int(item.get("width", 512)))
                h = max(64, int(item.get("height", 512)))
                img = render_svg_to_pil(p.read_text(encoding="utf-8"), w, h)
            elif ext == ".gif":
                seq = self.load_sequence(asset_id)
                if not seq:
                    return None
                img = seq[frame_index % len(seq)]
            elif ext in SUPPORTED_VIDEO_EXTS:
                seq = self.load_sequence(asset_id)
                if not seq:
                    return None
                img = seq[frame_index % len(seq)]
            elif item.get("sprite_sheet"):
                seq = self.load_sequence(asset_id)
                if not seq:
                    return None
                img = seq[frame_index % len(seq)]
            else:
                img = Image.open(p).convert("RGBA")
            self._image_cache.put(ckey, img)
            return img
        except Exception:  # noqa: BLE001
            return None

    def load_sequence(self, asset_id: str) -> list[Image.Image]:
        cached = self._seq_cache.get(asset_id)
        if cached is not None:
            return cached
        p = self.resolve_path(asset_id)
        if p is None:
            return []
        item = self._assets.get(asset_id, {})
        frames: list[Image.Image] = []
        if p.is_dir():
            for f in sorted(p.iterdir()):
                if f.suffix.lower() in (".png", ".webp"):
                    frames.append(Image.open(f).convert("RGBA"))
        elif item.get("sprite_sheet"):
            ss = item["sprite_sheet"]
            cols = max(1, int(ss.get("cols", 1)))
            rows = max(1, int(ss.get("rows", 1)))
            count = int(ss.get("frame_count", cols * rows))
            sheet = Image.open(p).convert("RGBA")
            cw, ch = sheet.width // cols, sheet.height // rows
            for idx in range(min(count, cols * rows)):
                r, c = idx // cols, idx % cols
                frames.append(sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)))
        elif p.suffix.lower() == ".gif":
            with Image.open(p) as im:
                n = getattr(im, "n_frames", 1)
                for idx in range(n):
                    im.seek(idx)
                    frames.append(im.convert("RGBA"))
        elif p.suffix.lower() in SUPPORTED_VIDEO_EXTS:
            cap = cv2.VideoCapture(str(p))
            while len(frames) < 300:
                ok, fr = cap.read()
                if not ok:
                    break
                frames.append(Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGBA), mode="RGBA"))
            cap.release()
        self._seq_cache.put(asset_id, frames)
        return frames

