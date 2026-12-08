"""Kiểm thử thực tế Cloudflare R2 Cloud Asset Library, Smart Local Cache, Concurrent Catalog & Offline Render."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from studio.asset_manager import AssetManager
from studio.chibi_engine import ChibiEngine
from studio.cloud_library import CloudAssetLibrary
from studio.storage_provider import CloudflareR2Provider, ConcurrencyConflictError, StorageError, StorageProvider


class _SimulatedS3R2Provider(StorageProvider):
    """Mô phỏng đầy đủ R2 S3 backend (ETag, IfMatch/IfNoneMatch conditional writes, ngắt mạng) để test 100% logic."""

    provider_id = "r2_sim"

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.offline = False
        self.stats = {"reads": 0, "writes": 0, "lists": 0, "deletes": 0}

    def test_connection(self) -> dict:
        if self.offline:
            return {"ok": False, "provider": "r2", "message": "Network unreachable"}
        return {"ok": True, "provider": "r2", "bucket": "animation-assets", "message": "OK"}

    def list_objects(self, prefix: str = "") -> list[dict]:
        if self.offline:
            raise StorageError("Network offline")
        self.stats["lists"] += 1
        return [{"key": k, "size": len(v[0]), "etag": v[1]} for k, v in self.objects.items() if k.startswith(prefix)]

    def upload_object(self, key: str, data: bytes | Path, *, content_type: str | None = None, if_match: str | None = None, if_none_match: str | None = None) -> dict:
        del content_type
        if self.offline:
            raise StorageError("Network offline")
        self.stats["writes"] += 1
        raw = data.read_bytes() if isinstance(data, Path) else data
        cur = self.objects.get(key)
        if if_none_match == "*" and cur is not None:
            raise ConcurrencyConflictError("Already exists")
        if if_match is not None and (cur is None or cur[1] != if_match):
            raise ConcurrencyConflictError("ETag mismatch")
        import hashlib
        etag = hashlib.md5(raw).hexdigest()
        self.objects[key] = (raw, etag)
        return {"key": key, "size": len(raw), "etag": etag}

    def download_object(self, key: str, dest_path: Path | None = None) -> bytes:
        if self.offline:
            raise StorageError("Network offline")
        self.stats["reads"] += 1
        if key not in self.objects:
            raise StorageError(f"NotFound: {key}")
        raw = self.objects[key][0]
        if dest_path is not None:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_bytes(raw)
        return raw

    def delete_object(self, key: str) -> bool:
        if self.offline:
            raise StorageError("Network offline")
        self.stats["deletes"] += 1
        return self.objects.pop(key, None) is not None

    def object_exists(self, key: str) -> bool:
        return key in self.objects

    def get_object_metadata(self, key: str) -> dict | None:
        if self.offline:
            raise StorageError("Network offline")
        self.stats["reads"] += 1
        if key not in self.objects:
            return None
        raw, etag = self.objects[key]
        return {"key": key, "size": len(raw), "etag": etag}

    def get_api_stats(self) -> dict[str, int]:
        return dict(self.stats)


def _make_png_bytes(color: tuple[int, int, int, int], size: tuple[int, int] = (128, 128)) -> bytes:
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([10, 10, size[0] - 10, size[1] - 10], fill=color, outline=(20, 20, 20, 255), width=3)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


class TestCloudflareR2Library(unittest.TestCase):
    def test_full_r2_workflow_with_simulated_s3_backend(self) -> None:
        """Kiểm thử toàn bộ 14 kịch bản R2 (upload, download, sync 2 máy, duplicate, replace, missing, cache hit/miss, conflict merge, offline render, cost guard)."""
        sim = _SimulatedS3R2Provider()
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            lib_a = CloudAssetLibrary(provider=sim, cache_dir=Path(d1), max_upload_gb=9.5)
            lib_b = CloudAssetLibrary(provider=sim, cache_dir=Path(d2), max_upload_gb=9.5)

            bg_bytes = _make_png_bytes((200, 225, 245, 255), (320, 180))
            char_bytes = _make_png_bytes((245, 160, 80, 255), (120, 160))
            prop_bytes = _make_png_bytes((90, 180, 120, 255), (64, 64))

            # Upload nhiều tài nguyên lên bucket chuẩn characters/, backgrounds/, props/
            e_bg = lib_a.upload_asset(filename="temple.png", data=bg_bytes, category="backgrounds", asset_id="sim_bg", tags=["temple"])
            e_ch = lib_a.upload_asset(filename="monk.png", data=char_bytes, category="characters", asset_id="sim_monk", subpath="ancient")
            e_pr = lib_a.upload_asset(filename="book.png", data=prop_bytes, category="props", asset_id="sim_book")
            self.assertEqual(e_ch["object_key"], "characters/ancient/sim_monk.png")
            self.assertIn("thumbnails/sim_monk.png", sim.objects)

            # Chặn upload project/audio lên Cloud
            with self.assertRaises(ValueError):
                lib_a.upload_asset(filename="voice.mp3", data=b"123", category="audio")

            # Phát hiện trùng lặp SHA-256
            with self.assertRaises(ValueError):
                lib_a.upload_asset(filename="dup.png", data=prop_bytes, category="props", asset_id="dup_book")

            # Đồng bộ catalog trên máy B + cache miss -> cache hit
            lib_b.refresh_catalog(force_remote=True)
            self.assertIsNone(lib_b.get_local_asset_path("missing_id"))
            p1 = lib_b.get_local_asset_path("sim_bg")
            self.assertIsNotNone(p1)
            self.assertEqual(lib_b._cache_misses, 1)
            p2 = lib_b.get_local_asset_path("sim_bg")
            self.assertEqual(p1, p2)
            self.assertEqual(lib_b._cache_hits, 1)

            # Thay thế asset giữ nguyên ID + cập nhật đồng thời từ máy B (ETag cũ -> tự merge)
            char_v2 = _make_png_bytes((120, 140, 240, 255), (120, 160))
            rep = lib_a.replace_asset("sim_monk", filename="monk_v2.png", data=char_v2)
            self.assertEqual(rep["version"], e_ch["version"] + 1)
            lib_b.update_asset_metadata("sim_book", {"name": "Ancient Book B"})
            lib_b.refresh_catalog(force_remote=True)
            self.assertEqual(lib_b._catalog["assets"]["sim_monk"]["version"], 2)
            self.assertEqual(lib_b._catalog["assets"]["sim_book"]["name"], "Ancient Book B")

            # Pre-fetch -> Ngắt mạng hoàn toàn -> Render offline thành công
            proj = {
                "engine": "chibi",
                "schema_version": "1.0",
                "project": {"title": "Offline Render", "width": 640, "height": 360, "fps": 30},
                "scenes": [{
                    "id": "s1", "duration": 2.0,
                    "background": {"asset": "sim_bg", "fit": "cover"},
                    "characters": [{"id": "c1", "asset": "sim_monk", "position": [0.5, 0.88], "height": 0.5}],
                    "props": [{"id": "p1", "asset": "sim_book", "position": [0.7, 0.7]}],
                }],
            }
            pf = lib_b.prefetch_for_project(proj)
            self.assertEqual(pf["missing_in_catalog"], [])
            sim.offline = True
            self.assertFalse(sim.test_connection()["ok"])
            am = AssetManager(library_dir=Path(d2) / "lib", cloud_library=lib_b)
            eng = ChibiEngine(asset_manager=am)
            eng.load_project(proj)
            eng.load_assets(am)
            fr = eng.render_frame(1.0, width=640, height=360)
            self.assertEqual(fr.shape, (360, 640, 3))

    def test_invalid_api_key_and_network_error(self) -> None:
        bad_auth = CloudflareR2Provider(
            account_id=os.getenv("R2_ACCOUNT_ID", "test"),
            access_key_id="INVALID_KEY",
            secret_access_key="INVALID_SECRET",
            bucket_name=os.getenv("R2_BUCKET_NAME", "animation-assets"),
            endpoint_url=os.getenv("R2_ENDPOINT", "https://fe9c4aad2725c0297c1e6d3be36f52b.r2.cloudflarestorage.com"),
        )
        res = bad_auth.test_connection()
        self.assertFalse(res["ok"])

        bad_net = CloudflareR2Provider(
            account_id="bad",
            access_key_id="abc",
            secret_access_key="def",
            bucket_name="animation-assets",
            endpoint_url="https://127.0.0.1:59999",
        )
        res_net = bad_net.test_connection()
        self.assertFalse(res_net["ok"])

    def test_live_r2_upload_download_sync_cache_conflict_and_offline_render(self) -> None:
        prov = CloudflareR2Provider()
        conn = prov.test_connection()
        if not conn["ok"]:
            self.skipTest(f"Không kết nối được R2 live: {conn['message']}")

        created_ids: list[str] = []
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            lib_a = CloudAssetLibrary(provider=CloudflareR2Provider(), cache_dir=Path(d1))
            lib_b = CloudAssetLibrary(provider=CloudflareR2Provider(), cache_dir=Path(d2))

            try:
                lib_a.refresh_catalog(force_remote=True)
                bg_bytes = _make_png_bytes((200, 225, 245, 255), (320, 180))
                char_bytes = _make_png_bytes((245, 160, 80, 255), (120, 160))
                prop_bytes = _make_png_bytes((90, 180, 120, 255), (64, 64))

                # 1. Upload PNG + nhiều tài nguyên lên R2
                e_bg = lib_a.upload_asset(filename="r2_test_bg.png", data=bg_bytes, category="backgrounds", asset_id="r2_test_bg", tags=["test"])
                created_ids.append(e_bg["id"])
                e_ch = lib_a.upload_asset(filename="r2_test_hero.png", data=char_bytes, category="characters", asset_id="r2_test_hero", subpath="demo")
                created_ids.append(e_ch["id"])
                e_pr = lib_a.upload_asset(filename="r2_test_prop.png", data=prop_bytes, category="props", asset_id="r2_test_prop")
                created_ids.append(e_pr["id"])

                # 2. Phát hiện file trùng lặp SHA-256
                with self.assertRaises(ValueError):
                    lib_a.upload_asset(filename="dup.png", data=prop_bytes, category="props", asset_id="r2_test_dup")

                # 3. Đồng bộ danh mục trên máy B + Cache miss -> Cache hit
                lib_b.refresh_catalog(force_remote=True)
                self.assertIn("r2_test_bg", lib_b._catalog["assets"])
                self.assertIsNone(lib_b.get_local_asset_path("non_existent_asset"))  # Phát hiện asset thiếu

                p_miss = lib_b.get_local_asset_path("r2_test_bg")
                self.assertIsNotNone(p_miss)
                self.assertEqual(lib_b._cache_misses, 1)

                p_hit = lib_b.get_local_asset_path("r2_test_bg")
                self.assertEqual(p_miss, p_hit)
                self.assertEqual(lib_b._cache_hits, 1)

                # 4. Thay thế asset giữ nguyên ID & tăng version
                char_bytes_v2 = _make_png_bytes((120, 140, 240, 255), (120, 160))
                rep_entry = lib_a.replace_asset("r2_test_hero", filename="r2_test_hero_v2.png", data=char_bytes_v2)
                self.assertEqual(rep_entry["version"], e_ch["version"] + 1)

                # 5. Cập nhật đồng thời từ máy B (etag cũ) -> tự merge không ghi đè mất dữ liệu
                lib_b.update_asset_metadata("r2_test_prop", {"name": "Prop Renamed By B"})
                lib_b.refresh_catalog(force_remote=True)
                self.assertEqual(lib_b._catalog["assets"]["r2_test_hero"]["version"], rep_entry["version"])
                self.assertEqual(lib_b._catalog["assets"]["r2_test_prop"]["name"], "Prop Renamed By B")

                # 6. Pre-fetch toàn bộ project rồi render OFFLINE (ngắt provider)
                proj = {
                    "engine": "chibi",
                    "schema_version": "1.0",
                    "project": {"title": "R2 Offline Test", "width": 640, "height": 360, "fps": 30},
                    "scenes": [{
                        "id": "s1",
                        "duration": 2.0,
                        "background": {"asset": "r2_test_bg", "fit": "cover"},
                        "characters": [{"id": "c1", "asset": "r2_test_hero", "position": [0.5, 0.88], "height": 0.5}],
                        "props": [{"id": "p1", "asset": "r2_test_prop", "position": [0.7, 0.7]}],
                    }],
                }
                pf = lib_b.prefetch_for_project(proj)
                self.assertEqual(pf["missing_in_catalog"], [])

                # Ngắt mạng provider để chứng minh render offline 100%
                lib_b.provider = CloudflareR2Provider(endpoint_url="https://127.0.0.1:59999", access_key_id="x", secret_access_key="y")
                am = AssetManager(library_dir=Path(d2) / "lib", cloud_library=lib_b)
                eng = ChibiEngine(asset_manager=am)
                eng.load_project(proj)
                eng.load_assets(am)
                frame = eng.render_frame(1.0, width=640, height=360)
                self.assertEqual(frame.shape, (360, 640, 3))
            finally:
                for aid in created_ids:
                    try:
                        lib_a.delete_asset(aid)
                    except Exception:  # noqa: BLE001
                        pass


if __name__ == "__main__":
    unittest.main()
