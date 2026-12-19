"""Các mô hình dữ liệu cốt lõi & hàm chuyển đổi thời gian chính xác cho Segmented Pipeline."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import config


class SegmentStatus(str, Enum):
    PENDING = "pending"
    GENERATING = "generating"
    IMPORTED = "imported"
    VALIDATION_FAILED = "validation_failed"
    VALIDATED = "validated"
    PREVIEWED = "previewed"
    APPROVED = "approved"
    RENDERED = "rendered"


def time_to_frame_range(start_sec: float, end_sec: float, fps: int = 30) -> tuple[int, int]:
    """Chuyển đổi mốc giây tuyệt đối sang khoảng frame không chồng lấn [start_frame, end_frame)."""
    sf = max(0, int(round(float(start_sec) * int(fps))))
    ef = max(sf + 1, int(round(float(end_sec) * int(fps))))
    return sf, ef


def global_to_segment_local(global_t: float, seg_start: float) -> float:
    return round(float(global_t) - float(seg_start), 6)


def segment_local_to_global(local_t: float, seg_start: float) -> float:
    return round(float(local_t) + float(seg_start), 6)


def global_to_scene_local(global_t: float, scene_start: float) -> float:
    return round(float(global_t) - float(scene_start), 6)


@dataclass
class TimelineCue:
    index: int
    start: float
    end: float
    text: str
    words: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "index": self.index,
            "start": round(float(self.start), 6),
            "end": round(float(self.end), 6),
            "text": self.text,
        }
        if self.words:
            d["words"] = self.words
        return d

    @classmethod
    def from_dict(cls, raw: dict[str, Any], idx: int = 0) -> TimelineCue:
        return cls(
            index=int(raw.get("index", idx)),
            start=float(raw.get("start", 0.0)),
            end=float(raw.get("end", 0.0)),
            text=str(raw.get("text", "")),
            words=list(raw.get("words") or []),
        )


@dataclass
class ContinuityState:
    character_poses: dict[str, str] = field(default_factory=dict)
    character_positions: dict[str, list[float]] = field(default_factory=dict)
    character_expressions: dict[str, str] = field(default_factory=dict)
    character_facings: dict[str, str] = field(default_factory=dict)
    active_objects: list[str] = field(default_factory=list)
    camera_state: dict[str, Any] = field(default_factory=dict)
    background: dict[str, Any] = field(default_factory=dict)
    lighting: list[dict[str, Any]] = field(default_factory=list)
    effects: list[dict[str, Any]] = field(default_factory=list)
    reset_continuity: bool = False
    last_scene_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> ContinuityState:
        if not isinstance(raw, dict):
            return cls()
        return cls(
            character_poses=dict(raw.get("character_poses") or {}),
            character_positions=dict(raw.get("character_positions") or {}),
            character_expressions=dict(raw.get("character_expressions") or {}),
            character_facings=dict(raw.get("character_facings") or {}),
            active_objects=list(raw.get("active_objects") or []),
            camera_state=dict(raw.get("camera_state") or {}),
            background=dict(raw.get("background") or {}),
            lighting=list(raw.get("lighting") or []),
            effects=list(raw.get("effects") or []),
            reset_continuity=bool(raw.get("reset_continuity", False)),
            last_scene_id=raw.get("last_scene_id"),
        )


@dataclass
class SegmentMetadata:
    segment_id: str
    order: int
    start: float
    end: float
    start_frame: int
    end_frame: int
    cues: list[TimelineCue] = field(default_factory=list)
    narration_summary: str = ""
    status: str = SegmentStatus.PENDING.value
    scene_count: int = 0
    json_path: str = ""
    preview_path: str = ""
    render_path: str = ""
    validation_errors: list[dict[str, Any]] = field(default_factory=list)
    validation_warnings: list[dict[str, Any]] = field(default_factory=list)
    validation_info: list[dict[str, Any]] = field(default_factory=list)
    continuity_out: ContinuityState = field(default_factory=ContinuityState)
    direction_note: str = ""
    complexity: str = "normal"

    @property
    def duration(self) -> float:
        return round(max(0.0, float(self.end) - float(self.start)), 6)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["duration"] = self.duration
        d["cues"] = [c.to_dict() for c in self.cues]
        d["continuity_out"] = self.continuity_out.to_dict()
        return d

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> SegmentMetadata:
        cues = [TimelineCue.from_dict(c, i) for i, c in enumerate(raw.get("cues") or [])]
        return cls(
            segment_id=str(raw.get("segment_id", "part_001")),
            order=int(raw.get("order", 1)),
            start=float(raw.get("start", 0.0)),
            end=float(raw.get("end", 0.0)),
            start_frame=int(raw.get("start_frame", 0)),
            end_frame=int(raw.get("end_frame", 1)),
            cues=cues,
            narration_summary=str(raw.get("narration_summary", "")),
            status=str(raw.get("status", SegmentStatus.PENDING.value)),
            scene_count=int(raw.get("scene_count", 0)),
            json_path=str(raw.get("json_path", "")),
            preview_path=str(raw.get("preview_path", "")),
            render_path=str(raw.get("render_path", "")),
            validation_errors=list(raw.get("validation_errors") or []),
            validation_warnings=list(raw.get("validation_warnings") or []),
            validation_info=list(raw.get("validation_info") or []),
            continuity_out=ContinuityState.from_dict(raw.get("continuity_out")),
            direction_note=str(raw.get("direction_note", "")),
            complexity=str(raw.get("complexity", "normal")),
        )


@dataclass
class GlobalStoryboard:
    theme: str = ""
    visual_narrative: str = ""
    art_direction: str = "Clean 2D Cartoon Vector Explainer, soft depth lighting, V8 Cinematic FX"
    color_palette: dict[str, str] = field(default_factory=lambda: {
        "bg_day": "#ECEFF4",
        "bg_night": "#182436",
        "hero_shirt": "#F4B400",
        "accent_cool": "#3B82F6",
        "accent_warm": "#EA7B4E",
    })
    camera_language: str = "Medium shots for acting, dynamic_focus on props, subtle slow_zoom_in"
    animation_style: str = "Natural cartoon acting with breathing, blink, and ease_in_out"
    visual_metaphors: list[str] = field(default_factory=list)
    key_environments: list[str] = field(default_factory=list)
    transition_plan: str = "Cut within same scene, crossfade 0.25s on time/location shift"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> GlobalStoryboard:
        if not isinstance(raw, dict):
            return cls()
        return cls(
            theme=str(raw.get("theme", "")),
            visual_narrative=str(raw.get("visual_narrative", "")),
            art_direction=str(raw.get("art_direction", cls.art_direction)),
            color_palette=dict(raw.get("color_palette") or cls().color_palette),
            camera_language=str(raw.get("camera_language", cls.camera_language)),
            animation_style=str(raw.get("animation_style", cls.animation_style)),
            visual_metaphors=list(raw.get("visual_metaphors") or []),
            key_environments=list(raw.get("key_environments") or []),
            transition_plan=str(raw.get("transition_plan", cls.transition_plan)),
        )


def segmented_projects_root() -> Path:
    root = config.BASE_DIR / "projects" / "segmented"
    root.mkdir(parents=True, exist_ok=True)
    return root


@dataclass
class SegmentedProject:
    project_id: str
    title: str
    engine_version: str = "V9.13"
    schema_version: str = "8.0"
    resolution: str = config.DEFAULT_RESOLUTION
    fps: int = config.DEFAULT_FPS
    audio_path: str = ""
    total_duration: float = 0.0
    master_timeline: list[TimelineCue] = field(default_factory=list)
    storyboard: GlobalStoryboard = field(default_factory=GlobalStoryboard)
    character_registry: dict[str, dict[str, Any]] = field(default_factory=dict)
    shared_assets: dict[str, dict[str, Any]] = field(default_factory=dict)
    segments: list[SegmentMetadata] = field(default_factory=list)
    subtitle_settings: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%S"))
    updated_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%S"))

    @property
    def project_dir(self) -> Path:
        d = segmented_projects_root() / self.project_id
        d.mkdir(parents=True, exist_ok=True)
        (d / "segments").mkdir(parents=True, exist_ok=True)
        return d

    def get_segment(self, segment_id: str) -> SegmentMetadata:
        for seg in self.segments:
            if seg.segment_id == segment_id:
                return seg
        raise KeyError(f"Không tìm thấy segment '{segment_id}' trong project '{self.project_id}'.")

    def save(self) -> Path:
        self.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S")
        p = self.project_dir / "project.json"
        payload = {
            "project_id": self.project_id,
            "title": self.title,
            "engine_version": self.engine_version,
            "schema_version": self.schema_version,
            "resolution": self.resolution,
            "fps": int(self.fps),
            "audio_path": self.audio_path,
            "total_duration": round(float(self.total_duration), 6),
            "master_timeline": [c.to_dict() for c in self.master_timeline],
            "storyboard": self.storyboard.to_dict(),
            "character_registry": self.character_registry,
            "shared_assets": self.shared_assets,
            "segments": [s.to_dict() for s in self.segments],
            "subtitle_settings": self.subtitle_settings,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return p

    @classmethod
    def load(cls, project_id: str) -> SegmentedProject:
        p = segmented_projects_root() / project_id / "project.json"
        if not p.exists():
            raise FileNotFoundError(f"Không tìm thấy segmented project '{project_id}'.")
        raw = json.loads(p.read_text(encoding="utf-8"))
        return cls(
            project_id=str(raw.get("project_id", project_id)),
            title=str(raw.get("title", project_id)),
            engine_version=str(raw.get("engine_version", "V9.13")),
            schema_version=str(raw.get("schema_version", "8.0")),
            resolution=str(raw.get("resolution", config.DEFAULT_RESOLUTION)),
            fps=int(raw.get("fps", config.DEFAULT_FPS)),
            audio_path=str(raw.get("audio_path", "")),
            total_duration=float(raw.get("total_duration", 0.0)),
            master_timeline=[TimelineCue.from_dict(c, i) for i, c in enumerate(raw.get("master_timeline") or [])],
            storyboard=GlobalStoryboard.from_dict(raw.get("storyboard")),
            character_registry=dict(raw.get("character_registry") or {}),
            shared_assets=dict(raw.get("shared_assets") or {}),
            segments=[SegmentMetadata.from_dict(s) for s in (raw.get("segments") or [])],
            subtitle_settings=dict(raw.get("subtitle_settings") or {}),
            created_at=str(raw.get("created_at", "")),
            updated_at=str(raw.get("updated_at", "")),
        )

