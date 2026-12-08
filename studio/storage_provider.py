"""Storage Provider Interface: Local Storage & Cloudflare R2 (S3-compatible via boto3)."""

from __future__ import annotations

import mimetypes
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

import config

# Nạp .env nếu tồn tại (không ghi đè biến môi trường đã set sẵn nếu override=False)
load_dotenv(config.BASE_DIR / ".env", override=False)


class StorageError(RuntimeError):
    """Lỗi thao tác Storage Provider (kết nối, xác thực, conflict)."""


class ConcurrencyConflictError(StorageError):
    """Xung đột phiên bản khi ghi đồng thời (ETag mismatch / 412 PreconditionFailed)."""


class StorageProvider(ABC):
    """Interface thống nhất cho Local Storage và Cloudflare R2."""

    provider_id: str = "base"

    @abstractmethod
    def test_connection(self) -> dict[str, Any]:
        """Kiểm tra kết nối và quyền đọc/ghi."""

    @abstractmethod
    def list_objects(self, prefix: str = "") -> list[dict[str, Any]]:
        """Liệt kê object theo prefix."""

    @abstractmethod
    def upload_object(
        self,
        key: str,
        data: bytes | Path,
        *,
        content_type: str | None = None,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ) -> dict[str, Any]:
        """Upload bytes hoặc file lên storage, hỗ trợ conditional write."""

    @abstractmethod
    def download_object(self, key: str, dest_path: Path | None = None) -> bytes:
        """Tải object về bytes (và ghi ra `dest_path` nếu truyền)."""

    @abstractmethod
    def delete_object(self, key: str) -> bool:
        """Xóa object theo key."""

    @abstractmethod
    def object_exists(self, key: str) -> bool:
        """Kiểm tra object tồn tại."""

    @abstractmethod
    def get_object_metadata(self, key: str) -> dict[str, Any] | None:
        """Lấy metadata (size, etag, content_type, last_modified)."""

    def batch_upload(self, items: list[tuple[str, bytes | Path, str | None]]) -> list[dict[str, Any]]:
        return [self.upload_object(k, d, content_type=ct) for k, d, ct in items]

    def batch_download(self, keys: list[str], dest_dir: Path) -> dict[str, Path]:
        dest_dir.mkdir(parents=True, exist_ok=True)
        out: dict[str, Path] = {}
        for k in keys:
            target = dest_dir / k
            target.parent.mkdir(parents=True, exist_ok=True)
            self.download_object(k, dest_path=target)
            out[k] = target
        return out

    def get_api_stats(self) -> dict[str, int]:
        return {"reads": 0, "writes": 0, "lists": 0, "deletes": 0}


class LocalStorageProvider(StorageProvider):
    """Lưu trữ cục bộ trên thư mục `assets/library`."""

    provider_id = "local"

    def __init__(self, root_dir: Path | None = None) -> None:
        self.root = (root_dir or (config.ASSETS_DIR / "library")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._stats = {"reads": 0, "writes": 0, "lists": 0, "deletes": 0}

    def _path_for(self, key: str) -> Path:
        clean = key.lstrip("/").replace("..", "")
        return (self.root / clean).resolve()

    def test_connection(self) -> dict[str, Any]:
        return {"ok": self.root.exists(), "provider": "local", "bucket": str(self.root), "latency_ms": 0.1, "message": "Local Storage sẵn sàng."}

    def list_objects(self, prefix: str = "") -> list[dict[str, Any]]:
        self._stats["lists"] += 1
        out: list[dict[str, Any]] = []
        base = self.root
        for p in sorted(base.rglob("*")):
            if p.is_file():
                rel = p.relative_to(base).as_posix()
                if prefix and not rel.startswith(prefix.lstrip("/")):
                    continue
                st = p.stat()
                out.append({"key": rel, "size": st.st_size, "etag": f"{st.st_size}-{int(st.st_mtime)}", "last_modified": st.st_mtime})
        return out

    def upload_object(
        self,
        key: str,
        data: bytes | Path,
        *,
        content_type: str | None = None,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ) -> dict[str, Any]:
        del content_type, if_match, if_none_match
        self._stats["writes"] += 1
        target = self._path_for(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = data.read_bytes() if isinstance(data, Path) else data
        target.write_bytes(raw)
        st = target.stat()
        return {"key": key, "size": st.st_size, "etag": f"{st.st_size}-{int(st.st_mtime)}"}

    def download_object(self, key: str, dest_path: Path | None = None) -> bytes:
        self._stats["reads"] += 1
        p = self._path_for(key)
        if not p.exists():
            raise StorageError(f"Không tìm thấy object cục bộ: {key}")
        raw = p.read_bytes()
        if dest_path is not None:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_bytes(raw)
        return raw

    def delete_object(self, key: str) -> bool:
        self._stats["deletes"] += 1
        p = self._path_for(key)
        if p.exists():
            p.unlink()
            return True
        return False

    def object_exists(self, key: str) -> bool:
        return self._path_for(key).exists()

    def get_object_metadata(self, key: str) -> dict[str, Any] | None:
        self._stats["reads"] += 1
        p = self._path_for(key)
        if not p.exists():
            return None
        st = p.stat()
        return {"key": key, "size": st.st_size, "etag": f"{st.st_size}-{int(st.st_mtime)}", "last_modified": st.st_mtime}

    def get_api_stats(self) -> dict[str, int]:
        return dict(self._stats)


class CloudflareR2Provider(StorageProvider):
    """Lưu trữ Cloudflare R2 qua giao thức S3-compatible (boto3)."""

    provider_id = "r2"

    def __init__(
        self,
        *,
        account_id: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        bucket_name: str | None = None,
        endpoint_url: str | None = None,
        region_name: str | None = None,
    ) -> None:
        load_dotenv(config.BASE_DIR / ".env", override=False)
        self.account_id = (account_id or os.getenv("R2_ACCOUNT_ID", "")).strip()
        self.access_key_id = (access_key_id or os.getenv("R2_ACCESS_KEY_ID", "")).strip()
        self.secret_access_key = (secret_access_key or os.getenv("R2_SECRET_ACCESS_KEY", "")).strip()
        self.bucket_name = (bucket_name or os.getenv("R2_BUCKET_NAME", "animation-assets")).strip()
        self.region_name = (region_name or os.getenv("R2_REGION", "auto")).strip() or "auto"
        self.endpoint_url = (
            endpoint_url
            or os.getenv("R2_ENDPOINT", "")
            or (f"https://{self.account_id}.r2.cloudflarestorage.com" if self.account_id else "")
        ).strip()
        self._stats = {"reads": 0, "writes": 0, "lists": 0, "deletes": 0}
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self.endpoint_url or not self.access_key_id or not self.secret_access_key:
            raise StorageError("Thiếu thông tin kết nối Cloudflare R2 (endpoint / access_key_id / secret_access_key).")
        import boto3
        from botocore.config import Config as BotoConfig

        self._client = boto3.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key_id,
            aws_secret_access_key=self.secret_access_key,
            region_name=self.region_name,
            config=BotoConfig(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=8,
                read_timeout=25,
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        )
        return self._client

    def test_connection(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        try:
            client = self._get_client()
            self._stats["lists"] += 1
            client.list_objects_v2(Bucket=self.bucket_name, MaxKeys=1)
            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "ok": True,
                "provider": "r2",
                "bucket": self.bucket_name,
                "endpoint": self.endpoint_url,
                "latency_ms": ms,
                "message": f"Kết nối R2 bucket '{self.bucket_name}' thành công ({ms} ms).",
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "provider": "r2",
                "bucket": self.bucket_name,
                "endpoint": self.endpoint_url,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "message": f"Lỗi kết nối R2: {type(exc).__name__}: {exc}",
            }

    def list_objects(self, prefix: str = "") -> list[dict[str, Any]]:
        client = self._get_client()
        out: list[dict[str, Any]] = []
        token: str | None = None
        while True:
            self._stats["lists"] += 1
            kwargs: dict[str, Any] = {"Bucket": self.bucket_name, "Prefix": prefix.lstrip("/")}
            if token:
                kwargs["ContinuationToken"] = token
            try:
                resp = client.list_objects_v2(**kwargs)
            except Exception as exc:  # noqa: BLE001
                raise StorageError(f"Lỗi list_objects R2: {exc}") from exc
            for obj in resp.get("Contents", []):
                out.append({
                    "key": obj["Key"],
                    "size": int(obj.get("Size", 0)),
                    "etag": str(obj.get("ETag", "")).strip('"'),
                    "last_modified": obj["LastModified"].timestamp() if obj.get("LastModified") else 0.0,
                })
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
        return out

    def upload_object(
        self,
        key: str,
        data: bytes | Path,
        *,
        content_type: str | None = None,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ) -> dict[str, Any]:
        from botocore.exceptions import ClientError

        client = self._get_client()
        clean_key = key.lstrip("/")
        raw = data.read_bytes() if isinstance(data, Path) else data
        ct = content_type or mimetypes.guess_type(clean_key)[0] or "application/octet-stream"
        kwargs: dict[str, Any] = {
            "Bucket": self.bucket_name,
            "Key": clean_key,
            "Body": raw,
            "ContentType": ct,
        }
        if if_match:
            kwargs["IfMatch"] = f'"{if_match.strip(chr(34))}"'
        if if_none_match:
            kwargs["IfNoneMatch"] = if_none_match
        self._stats["writes"] += 1
        try:
            resp = client.put_object(**kwargs)
            etag = str(resp.get("ETag", "")).strip('"')
            return {"key": clean_key, "size": len(raw), "etag": etag}
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if code in ("PreconditionFailed", "ConditionalRequestConflict") or status == 412:
                raise ConcurrencyConflictError(f"Xung đột cập nhật đồng thời tại '{clean_key}' (ETag không khớp).") from exc
            raise StorageError(f"Lỗi upload R2 '{clean_key}': {exc}") from exc
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Lỗi mạng/upload R2 '{clean_key}': {exc}") from exc

    def download_object(self, key: str, dest_path: Path | None = None) -> bytes:
        client = self._get_client()
        clean_key = key.lstrip("/")
        self._stats["reads"] += 1
        try:
            resp = client.get_object(Bucket=self.bucket_name, Key=clean_key)
            raw = resp["Body"].read()
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Lỗi download R2 '{clean_key}': {exc}") from exc
        if dest_path is not None:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_bytes(raw)
        return raw

    def delete_object(self, key: str) -> bool:
        client = self._get_client()
        clean_key = key.lstrip("/")
        self._stats["deletes"] += 1
        try:
            client.delete_object(Bucket=self.bucket_name, Key=clean_key)
            return True
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Lỗi delete R2 '{clean_key}': {exc}") from exc

    def object_exists(self, key: str) -> bool:
        return self.get_object_metadata(key) is not None

    def get_object_metadata(self, key: str) -> dict[str, Any] | None:
        from botocore.exceptions import ClientError

        client = self._get_client()
        clean_key = key.lstrip("/")
        self._stats["reads"] += 1
        try:
            resp = client.head_object(Bucket=self.bucket_name, Key=clean_key)
            return {
                "key": clean_key,
                "size": int(resp.get("ContentLength", 0)),
                "etag": str(resp.get("ETag", "")).strip('"'),
                "content_type": resp.get("ContentType", ""),
                "last_modified": resp["LastModified"].timestamp() if resp.get("LastModified") else 0.0,
            }
        except ClientError as exc:
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if status == 404 or exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return None
            raise StorageError(f"Lỗi metadata R2 '{clean_key}': {exc}") from exc
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Lỗi kết nối R2 '{clean_key}': {exc}") from exc

    def get_api_stats(self) -> dict[str, int]:
        return dict(self._stats)


def create_storage_provider(provider_name: str | None = None, **kwargs: Any) -> StorageProvider:
    load_dotenv(config.BASE_DIR / ".env", override=False)
    mode = (provider_name or os.getenv("STORAGE_PROVIDER", "local")).strip().lower()
    if mode == "r2":
        return CloudflareR2Provider(**kwargs)
    return LocalStorageProvider()
