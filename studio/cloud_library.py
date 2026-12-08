"""Cloudflare R2 Cloud Asset Library: Smart Local Cache, Concurrent Catalog & Cost Guard."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from PIL import Image

import config
from studio.storage_provider import (
    CloudflareR2Provider,
    ConcurrencyConflictError,
    LocalStorageProvider,
    StorageError,
    StorageProvider,
    create_storage_provider,
)

ALLOWED_CLOUD_CATEGORIES: tuple[str, ...] = ("characters", "backgrounds", "props", "effects")
COST_WARNING_THRESHOLDS_GB: tuple[float, ...] = (8.0, 9.0, 9.5, 10.0)
GB_BYTES = 1024 * 1024 * 1024
MB_BYTES = 1024 * 1024


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_]+", "_", name.strip().lower()).strip("_")
    return s or f"asset_{uuid.uuid4().hex[:6]}"


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class CloudAssetLibrary:
    """Quản lý thư viện tài nguyên Cloudflare R2 + Smart Local Cache + Catalog đồng bộ."""

    def __init__(
        self,
        *,
        provider: StorageProvider | None = None,
        cache_dir: Path | None = None,
        max_cache_mb: float | None = None,
        max_upload_gb: float | None = None,
    ) -> None:
        load_dotenv(config.BASE_DIR / ".env", override=False)
        self.provider: StorageProvider = provider or create_storage_provider()
        raw_cache = cache_dir or Path(os.getenv("R2_CACHE_DIR", str(config.CACHE_DIR / "r2_assets")))
        self.cache_dir = (raw_cache if raw_cache.is_absolute() else (config.BASE_DIR / raw_cache)).resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_cache_mb = float(max_cache_mb if max_cache_mb is not None else os.getenv("R2_MAX_CACHE_MB", "2048"))
        self.max_upload_gb = float(max_upload_gb if max_upload_gb is not None else os.getenv("R2_MAX_UPLOAD_GB", "9.5"))
        self._catalog_cache_path = self.cache_dir / "_catalog_cache.json"
        self._pins_path = self.cache_dir / "_pinned_offline.json"
        self._catalog: dict[str, Any] = {"catalog_version": 0, "updated_at": "", "assets": {}}
        self._catalog_etag: str | None = None
        self._cache_hits = 0
        self._cache_misses = 0
        self._load_local_catalog_cache()

    def _load_local_catalog_cache(self) -> None:
        if self._catalog_cache_path.exists():
            try:
                raw = json.loads(self._catalog_cache_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and "assets" in raw:
                    self._catalog = raw
            except Exception:  # noqa: BLE001
                pass

    def _save_local_catalog_cache(self) -> None:
        self._catalog_cache_path.write_text(json.dumps(self._catalog, ensure_ascii=False, indent=2), encoding="utf-8")

    def _get_pins(self) -> set[str]:
        if self._pins_path.exists():
            try:
                return set(json.loads(self._pins_path.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                return set()
        return set()

    def set_pinned_offline(self, asset_id: str, pinned: bool = True) -> list[str]:
        pins = self._get_pins()
        if pinned:
            pins.add(asset_id)
        else:
            pins.discard(asset_id)
        out = sorted(pins)
        self._pins_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        return out

    def refresh_catalog(self, *, force_remote: bool = True) -> dict[str, Any]:
        """Nạp `catalog.json` từ R2 về cache cục bộ (hỗ trợ offline fallback nếu mất mạng)."""
        if not force_remote:
            return self._catalog
        try:
            meta = self.provider.get_object_metadata("catalog.json")
            if meta is None:
                self._catalog = {"catalog_version": 0, "updated_at": _now_iso(), "assets": {}}
                self._catalog_etag = None
                self._save_local_catalog_cache()
                return self._catalog
            if self._catalog_etag and meta.get("etag") == self._catalog_etag and self._catalog.get("assets"):
                return self._catalog
            raw = self.provider.download_object("catalog.json")
            parsed = json.loads(raw.decode("utf-8"))
            if isinstance(parsed, dict):
                self._catalog = parsed
                self._catalog_etag = meta.get("etag")
                self._save_local_catalog_cache()
            return self._catalog
        except StorageError:
            # Offline fallback: dùng catalog đã cache cục bộ
            return self._catalog

    def _update_catalog_concurrent(self, mutator: Callable[[dict[str, Any]], None], max_retries: int = 4) -> dict[str, Any]:
        """Cập nhật `catalog.json` trên R2 với conditional write (IfMatch ETag) + retry merge khi xung đột."""
        for attempt in range(max_retries):
            meta = self.provider.get_object_metadata("catalog.json")
            if meta is None:
                cur_cat: dict[str, Any] = {"catalog_version": 0, "updated_at": "", "assets": {}}
                etag = None
                if_none = "*"
            else:
                raw = self.provider.download_object("catalog.json")
                cur_cat = json.loads(raw.decode("utf-8"))
                etag = meta.get("etag")
                if_none = None

            mutator(cur_cat)
            cur_cat["catalog_version"] = int(cur_cat.get("catalog_version", 0)) + 1
            cur_cat["updated_at"] = _now_iso()
            payload = json.dumps(cur_cat, ensure_ascii=False, indent=2).encode("utf-8")

            try:
                res = self.provider.upload_object(
                    "catalog.json",
                    payload,
                    content_type="application/json",
                    if_match=etag if etag else None,
                    if_none_match=if_none,
                )
                self._catalog = cur_cat
                self._catalog_etag = res.get("etag")
                self._save_local_catalog_cache()
                return cur_cat
            except ConcurrencyConflictError:
                if attempt == max_retries - 1:
                    raise
                time.sleep(0.15 * (attempt + 1))
        return self._catalog

    def get_usage_and_cost_status(self) -> dict[str, Any]:
        assets = self._catalog.get("assets", {})
        total_bytes = sum(int(a.get("file_size", 0)) for a in assets.values())
        used_gb = total_bytes / GB_BYTES
        warnings: list[str] = []
        for thr in COST_WARNING_THRESHOLDS_GB:
            if used_gb >= thr:
                warnings.append(f"Dung lượng thư viện đã đạt ngưỡng {thr} GB ({used_gb:.3f} GB).")
        return {
            "total_assets": len(assets),
            "total_bytes": total_bytes,
            "used_gb": round(used_gb, 4),
            "max_upload_gb": self.max_upload_gb,
            "blocked": used_gb >= self.max_upload_gb,
            "warnings": warnings,
            "api_stats": self.provider.get_api_stats(),
            "disclaimer": "Giới hạn dung lượng của tool chỉ là mức kiểm soát phía client, không phải giới hạn thanh toán chính thức của Cloudflare.",
        }

    def _inspect_image_bytes(self, data: bytes, ext: str) -> tuple[int, int, bytes | None]:
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            try:
                im = Image.open(io.BytesIO(data))
                w, h = im.size
                th_im = im.convert("RGBA")
                th_im.thumbnail((160, 160), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                th_im.save(buf, format="PNG")
                return w, h, buf.getvalue()
            except Exception:  # noqa: BLE001
                pass
        return 0, 0, None

    def find_duplicate_by_sha256(self, sha256_hex: str) -> dict[str, Any] | None:
        for item in self._catalog.get("assets", {}).values():
            if item.get("sha256") == sha256_hex:
                return item
        return None

    def upload_asset(
        self,
        *,
        filename: str,
        data: bytes,
        category: str = "props",
        asset_id: str | None = None,
        name: str | None = None,
        tags: list[str] | None = None,
        subpath: str = "",
        character_manifest: dict[str, Any] | None = None,
        allow_duplicate: bool = False,
    ) -> dict[str, Any]:
        cat = category.strip().lower()
        if cat not in ALLOWED_CLOUD_CATEGORIES:
            raise ValueError(f"Cloud R2 chỉ lưu {ALLOWED_CLOUD_CATEGORIES}, không lưu '{category}' (project/audio/video/render cache).")

        usage = self.get_usage_and_cost_status()
        if (usage["total_bytes"] + len(data)) > (self.max_upload_gb * GB_BYTES):
            raise StorageError(f"Vượt giới hạn upload {self.max_upload_gb} GB. Hãy tăng giới hạn trong Cloud Settings hoặc xóa bớt tài nguyên.")

        sha = _sha256_bytes(data)
        if not allow_duplicate:
            dup = self.find_duplicate_by_sha256(sha)
            if dup is not None and (not asset_id or asset_id != dup.get("id")):
                raise ValueError(f"Phát hiện file trùng lặp SHA-256 với asset '{dup['id']}' ({dup.get('name')}).")

        ext = Path(filename).suffix.lower() or ".png"
        aid = _slugify(asset_id or Path(filename).stem)
        clean_sub = subpath.strip("/").replace("..", "")
        obj_key = f"{cat}/{clean_sub}/{aid}{ext}" if clean_sub else f"{cat}/{aid}{ext}"
        thumb_key = f"thumbnails/{aid}.png"

        w, h, thumb_bytes = self._inspect_image_bytes(data, ext)
        self.provider.upload_object(obj_key, data)
        if thumb_bytes:
            self.provider.upload_object(thumb_key, thumb_bytes, content_type="image/png")

        # Lưu bản local cache ngay để dùng offline
        local_obj = self._cache_file_path(obj_key)
        local_obj.parent.mkdir(parents=True, exist_ok=True)
        local_obj.write_bytes(data)

        now = _now_iso()
        existing = self._catalog.get("assets", {}).get(aid, {})
        ver = int(existing.get("version", 0)) + 1
        entry: dict[str, Any] = {
            "id": aid,
            "name": name or existing.get("name") or Path(filename).stem,
            "category": cat,
            "subpath": clean_sub,
            "tags": list(tags if tags is not None else existing.get("tags", [])),
            "object_key": obj_key,
            "thumbnail_key": thumb_key if thumb_bytes else "",
            "file_format": ext.lstrip("."),
            "width": w,
            "height": h,
            "file_size": len(data),
            "sha256": sha,
            "version": ver,
            "created_at": existing.get("created_at") or now,
            "updated_at": now,
            "character_manifest": character_manifest or existing.get("character_manifest"),
        }

        def _mut(c: dict[str, Any]) -> None:
            c.setdefault("assets", {})[aid] = entry

        self._update_catalog_concurrent(_mut)
        self._write_cache_meta(obj_key, sha, ver)
        return entry

    def replace_asset(self, asset_id: str, *, filename: str, data: bytes) -> dict[str, Any]:
        """Thay thế file vật lý trên R2 nhưng giữ nguyên `asset_id` ổn định."""
        existing = self._catalog.get("assets", {}).get(asset_id)
        if not existing:
            raise KeyError(f"Không tìm thấy asset '{asset_id}' trong catalog.")
        return self.upload_asset(
            filename=filename,
            data=data,
            category=existing["category"],
            asset_id=asset_id,
            name=existing.get("name"),
            tags=existing.get("tags"),
            subpath=existing.get("subpath", ""),
            character_manifest=existing.get("character_manifest"),
            allow_duplicate=True,
        )

    def update_asset_metadata(self, asset_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        """Đổi tên hiển thị / tags / category trong catalog mà vẫn giữ nguyên `id` ổn định."""
        if asset_id not in self._catalog.get("assets", {}):
            raise KeyError(f"Không tìm thấy asset '{asset_id}'.")

        def _mut(c: dict[str, Any]) -> None:
            item = c.get("assets", {}).get(asset_id)
            if not item:
                raise KeyError(f"Asset '{asset_id}' không còn tồn tại.")
            for k in ("name", "tags", "category"):
                if k in patch:
                    item[k] = patch[k]
            item["updated_at"] = _now_iso()

        updated = self._update_catalog_concurrent(_mut)
        return updated["assets"][asset_id]

    def delete_asset(self, asset_id: str) -> bool:
        existing = self._catalog.get("assets", {}).get(asset_id)
        if not existing:
            return False
        if existing.get("object_key"):
            self.provider.delete_object(existing["object_key"])
        if existing.get("thumbnail_key"):
            self.provider.delete_object(existing["thumbnail_key"])

        def _mut(c: dict[str, Any]) -> None:
            c.get("assets", {}).pop(asset_id, None)

        self._update_catalog_concurrent(_mut)
        lp = self._cache_file_path(existing["object_key"])
        if lp.exists():
            lp.unlink()
        mp = self._cache_meta_path(existing["object_key"])
        if mp.exists():
            mp.unlink()
        return True

    def _cache_file_path(self, obj_key: str) -> Path:
        return (self.cache_dir / obj_key.lstrip("/")).resolve()

    def _cache_meta_path(self, obj_key: str) -> Path:
        p = self._cache_file_path(obj_key)
        return p.with_suffix(p.suffix + ".meta.json")

    def _write_cache_meta(self, obj_key: str, sha256_hex: str, version: int) -> None:
        mp = self._cache_meta_path(obj_key)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps({"sha256": sha256_hex, "version": version, "last_used": time.time()}), encoding="utf-8")

    def _is_cached_valid(self, entry: dict[str, Any]) -> Path | None:
        obj_key = entry.get("object_key", "")
        if not obj_key:
            return None
        lp = self._cache_file_path(obj_key)
        mp = self._cache_meta_path(obj_key)
        if not lp.exists() or not mp.exists():
            return None
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
            if int(meta.get("version", -1)) == int(entry.get("version", 0)) and meta.get("sha256") == entry.get("sha256"):
                meta["last_used"] = time.time()
                mp.write_text(json.dumps(meta), encoding="utf-8")
                return lp
        except Exception:  # noqa: BLE001
            return None
        return None

    def get_local_asset_path(self, asset_id: str) -> Path | None:
        """Smart Local Cache: kiểm tra cache cục bộ -> tải R2 nếu thiếu -> kiểm tra SHA-256 -> lưu cache."""
        entry = self._catalog.get("assets", {}).get(asset_id)
        if not entry:
            return None
        cached_p = self._is_cached_valid(entry)
        if cached_p is not None:
            self._cache_hits += 1
            return cached_p

        self._cache_misses += 1
        obj_key = entry["object_key"]
        raw = self.provider.download_object(obj_key)
        actual_sha = _sha256_bytes(raw)
        expected_sha = entry.get("sha256", "")
        if expected_sha and actual_sha != expected_sha:
            raise StorageError(f"Checksum SHA-256 không khớp cho asset '{asset_id}' (expected {expected_sha[:12]}, got {actual_sha[:12]}).")

        lp = self._cache_file_path(obj_key)
        lp.parent.mkdir(parents=True, exist_ok=True)
        lp.write_bytes(raw)
        self._write_cache_meta(obj_key, actual_sha, int(entry.get("version", 1)))
        self._evict_cache_if_needed()
        return lp

    def get_thumbnail_path(self, asset_id: str) -> Path | None:
        entry = self._catalog.get("assets", {}).get(asset_id)
        if not entry or not entry.get("thumbnail_key"):
            return None
        tkey = entry["thumbnail_key"]
        tp = self._cache_file_path(tkey)
        if tp.exists():
            return tp
        try:
            raw = self.provider.download_object(tkey)
            tp.parent.mkdir(parents=True, exist_ok=True)
            tp.write_bytes(raw)
            return tp
        except StorageError:
            return None

    def prefetch_for_project(self, project_data: dict[str, Any]) -> dict[str, Any]:
        """Quét toàn bộ JSON để tải trước các tài nguyên R2 còn thiếu trước khi render offline."""
        needed: set[str] = set()
        for sc in project_data.get("scenes", []):
            bg = sc.get("background")
            if isinstance(bg, dict):
                if bg.get("asset"):
                    needed.add(str(bg["asset"]))
                for lay in bg.get("layers", []):
                    if lay.get("asset"):
                        needed.add(str(lay["asset"]))
            fg = sc.get("foreground")
            if isinstance(fg, dict) and fg.get("asset"):
                needed.add(str(fg["asset"]))
            for ch in sc.get("characters", []):
                if ch.get("asset"):
                    needed.add(str(ch["asset"]))
            for pr in sc.get("props", []):
                if pr.get("asset"):
                    needed.add(str(pr["asset"]))
            for ef in sc.get("effects", []):
                if ef.get("asset"):
                    needed.add(str(ef["asset"]))

        downloaded: list[str] = []
        cached: list[str] = []
        missing: list[str] = []
        for aid in sorted(needed):
            entry = self._catalog.get("assets", {}).get(aid)
            if not entry:
                missing.append(aid)
                continue
            if self._is_cached_valid(entry) is not None:
                cached.append(aid)
            else:
                self.get_local_asset_path(aid)
                downloaded.append(aid)
        return {"needed": sorted(needed), "cached": cached, "downloaded": downloaded, "missing_in_catalog": missing}

    def _evict_cache_if_needed(self) -> None:
        limit_bytes = self.max_cache_mb * MB_BYTES
        pins = self._get_pins()
        pinned_keys = {self._catalog.get("assets", {}).get(aid, {}).get("object_key", "") for aid in pins}
        files: list[tuple[float, int, Path]] = []
        total = 0
        for p in self.cache_dir.rglob("*"):
            if not p.is_file() or p.name.endswith(".meta.json") or p.name.startswith("_"):
                continue
            rel = p.relative_to(self.cache_dir).as_posix()
            if rel.startswith("thumbnails/"):
                continue
            sz = p.stat().st_size
            total += sz
            if rel not in pinned_keys:
                mp = p.with_suffix(p.suffix + ".meta.json")
                last_used = p.stat().st_mtime
                if mp.exists():
                    try:
                        last_used = float(json.loads(mp.read_text(encoding="utf-8")).get("last_used", last_used))
                    except Exception:  # noqa: BLE001
                        pass
                files.append((last_used, sz, p))
        if total <= limit_bytes:
            return
        files.sort(key=lambda x: x[0])
        for _, sz, p in files:
            if total <= limit_bytes:
                break
            p.unlink(missing_ok=True)
            p.with_suffix(p.suffix + ".meta.json").unlink(missing_ok=True)
            total -= sz

    def clear_cache(self, *, keep_pinned: bool = True) -> dict[str, Any]:
        pins = self._get_pins() if keep_pinned else set()
        pinned_keys = {self._catalog.get("assets", {}).get(aid, {}).get("object_key", "") for aid in pins}
        removed = 0
        for p in list(self.cache_dir.rglob("*")):
            if not p.is_file() or p.name.startswith("_"):
                continue
            rel = p.relative_to(self.cache_dir).as_posix()
            if rel in pinned_keys or rel.replace(".meta.json", "") in pinned_keys:
                continue
            p.unlink(missing_ok=True)
            removed += 1
        return {"removed_files": removed}

    def list_cloud_assets(self, category: str | None = None, query: str = "", tag: str | None = None) -> list[dict[str, Any]]:
        q = query.strip().lower()
        pins = self._get_pins()
        out: list[dict[str, Any]] = []
        for item in self._catalog.get("assets", {}).values():
            if category and category != "all" and item.get("category") != category:
                continue
            if tag and tag not in item.get("tags", []):
                continue
            if q and q not in item["id"].lower() and q not in str(item.get("name", "")).lower() and not any(q in str(t).lower() for t in item.get("tags", [])):
                continue
            is_cached = self._is_cached_valid(item) is not None
            out.append({
                **item,
                "cached": is_cached,
                "pinned_offline": item["id"] in pins,
                "cache_status": "cached" if is_cached else "cloud_only",
                "thumbnail_url": f"/api/cloud/thumbnail/{item['id']}" if item.get("thumbnail_key") else None,
            })
        return out

    def get_cache_stats(self) -> dict[str, Any]:
        total_bytes = sum(p.stat().st_size for p in self.cache_dir.rglob("*") if p.is_file() and not p.name.endswith(".meta.json") and not p.name.startswith("_"))
        return {
            "cache_dir": str(self.cache_dir),
            "cache_used_mb": round(total_bytes / MB_BYTES, 2),
            "max_cache_mb": self.max_cache_mb,
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
        }

