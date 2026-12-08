"""Multi-Engine Interface & Registry cho AI Animation Studio."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np


@dataclass
class StudioValidationIssue:
    level: str  # "error" | "warning"
    scene_id: str | None = None
    object_id: str | None = None
    asset_id: str | None = None
    field: str = ""
    json_path: str = ""
    value: Any = None
    reason: str = ""
    fix: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "scene_id": self.scene_id,
            "object_id": self.object_id,
            "asset_id": self.asset_id,
            "field": self.field,
            "json_path": self.json_path,
            "value": self.value,
            "reason": self.reason,
            "fix": self.fix,
        }

    def format_line(self) -> str:
        loc = f"Scene '{self.scene_id}'" if self.scene_id else "Root"
        if self.object_id:
            loc += f" / Object '{self.object_id}'"
        if self.asset_id:
            loc += f" / Asset '{self.asset_id}'"
        return f"[{self.level.upper()}] {loc} ({self.json_path or self.field}): {self.reason} -> Fix: {self.fix}"


@dataclass
class StudioValidationReport:
    engine: str
    schema_version: str = "1.0"
    issues: list[StudioValidationIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.level == "error" for i in self.issues)

    @property
    def errors(self) -> list[StudioValidationIssue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[StudioValidationIssue]:
        return [i for i in self.issues if i.level == "warning"]

    def summary_text(self) -> str:
        if not self.issues:
            return f"[{self.engine.upper()}] Hợp lệ 100%."
        return "\n".join(i.format_line() for i in self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "engine": self.engine,
            "schema_version": self.schema_version,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "issues": [i.to_dict() for i in self.issues],
        }


class AnimationEngine(ABC):
    """Interface thống nhất cho mọi Animation Engine (Vector, Chibi, Future Engines)."""

    engine_id: str = "base"
    display_name: str = "Base Engine"
    description: str = ""
    supported_schema_versions: tuple[str, ...] = ("1.0",)

    @abstractmethod
    def initialize(self, **kwargs: Any) -> None:
        """Khởi tạo tài nguyên engine."""

    @abstractmethod
    def load_project(self, project_data: dict[str, Any], base_dir: Path | None = None) -> None:
        """Nạp dữ liệu JSON project."""

    @abstractmethod
    def load_assets(self, asset_manager: Any | None = None) -> None:
        """Nạp tài nguyên cần thiết cho project."""

    @abstractmethod
    def validate(self, project_data: dict[str, Any], asset_manager: Any | None = None) -> StudioValidationReport:
        """Kiểm tra tính hợp lệ toàn diện và báo lỗi chi tiết."""

    @abstractmethod
    def prepare_scene(self, scene_index: int) -> None:
        """Chuẩn bị trước dữ liệu/cache cho scene_index."""

    @abstractmethod
    def render_frame(self, time_sec: float, width: int | None = None, height: int | None = None) -> np.ndarray:
        """Render deterministically 1 frame RGB uint8 (H, W, 3) tại mốc thời gian `time_sec`."""

    @abstractmethod
    def seek(self, time_sec: float) -> np.ndarray:
        """Tua đến mốc thời gian `time_sec` và trả về frame RGB."""

    @abstractmethod
    def preview(self, scene_index: int = 0, time_sec: float | None = None, width: int = 1280, height: int = 720) -> Path:
        """Xuất ảnh xem trước PNG."""

    @abstractmethod
    def export(
        self,
        out_path: Path | None = None,
        *,
        fps: int | None = None,
        width: int | None = None,
        height: int | None = None,
        preview_seconds: float | None = None,
        quality: str = "standard",
        bitrate: str | None = None,
        progress_cb: Callable[[int, int], None] | None = None,
    ) -> Path:
        """Xuất video MP4 hoàn chỉnh kèm âm thanh."""

    @abstractmethod
    def dispose(self) -> None:
        """Giải phóng bộ nhớ/VRAM/cache."""


class EngineRegistry:
    """Registry trung tâm để đăng ký và truy xuất các Animation Engine."""

    def __init__(self) -> None:
        self._factories: dict[str, Callable[[], AnimationEngine]] = {}
        self._metadata: dict[str, dict[str, Any]] = {}

    def register(
        self,
        engine_id: str,
        factory: Callable[[], AnimationEngine],
        *,
        display_name: str | None = None,
        description: str = "",
        status: str = "active",
    ) -> None:
        key = engine_id.strip().lower()
        self._factories[key] = factory
        self._metadata[key] = {
            "id": key,
            "display_name": display_name or key.title(),
            "description": description,
            "status": status,
        }

    def get(self, engine_id: str) -> AnimationEngine:
        key = engine_id.strip().lower()
        if key not in self._factories:
            raise KeyError(f"Engine '{engine_id}' chưa được đăng ký. Khả dụng: {list(self._factories.keys())}")
        return self._factories[key]()

    def list_engines(self) -> list[dict[str, Any]]:
        return list(self._metadata.values())


_GLOBAL_REGISTRY = EngineRegistry()


def register_engine(
    engine_id: str,
    factory: Callable[[], AnimationEngine],
    *,
    display_name: str | None = None,
    description: str = "",
    status: str = "active",
) -> None:
    _GLOBAL_REGISTRY.register(engine_id, factory, display_name=display_name, description=description, status=status)


def get_engine(engine_id: str) -> AnimationEngine:
    return _GLOBAL_REGISTRY.get(engine_id)


def list_engines() -> list[dict[str, Any]]:
    return _GLOBAL_REGISTRY.list_engines()


def detect_engine_from_json(data: dict[str, Any]) -> str:
    """Nhận diện engine từ JSON; file cũ không có trường `engine` mặc định dùng `vector`."""
    raw = str(data.get("engine", "")).strip().lower()
    if raw:
        return raw
    return "vector"

