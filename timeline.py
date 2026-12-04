"""Đọc, kiểm tra hợp lệ (Pydantic) và chuẩn hóa file timeline.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, Union

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

import config

CameraType = Literal[
    "static",
    "slow_zoom_in",
    "slow_zoom_out",
    "pan_left",
    "pan_right",
    "pan_up",
    "pan_down",
]

TransitionType = Literal[
    "cut",
    "fade",
    "crossfade",
    "slide_left",
    "slide_right",
]

PoseType = Literal[
    "idle",
    "walking",
    "sitting",
    "pointing",
    "waving",
    "talking",
]

ExpressionType = Literal["neutral", "happy", "sad", "surprised"]
FacingType = Literal["left", "right"]
NamedPositionType = Literal["left", "center", "right"]
PositionValue = Union[NamedPositionType, list[float]]


def _validate_position_value(value: PositionValue, field_name: str) -> PositionValue:
    """Kiểm tra giá trị vị trí là từ khóa hoặc tọa độ tỉ lệ [x, y] trong [0, 1]."""
    if isinstance(value, str):
        if value not in ("left", "center", "right"):
            raise ValueError(
                f"Trường '{field_name}' chỉ chấp nhận 'left', 'center', 'right' hoặc [x, y]."
            )
        return value
    if isinstance(value, (list, tuple)):
        if len(value) != 2:
            raise ValueError(
                f"Trường '{field_name}' dạng tọa độ phải có đúng 2 phần tử [x, y]."
            )
        x, y = float(value[0]), float(value[1])
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            raise ValueError(
                f"Trường '{field_name}' có tọa độ [{x}, {y}] nằm ngoài khoảng [0.0, 1.0]."
            )
        return [x, y]
    raise ValueError(
        f"Trường '{field_name}' phải là chuỗi ('left'/'center'/'right') hoặc danh sách [x, y]."
    )


class CharacterConfig(BaseModel):
    """Cấu hình nhân vật trong một cảnh."""

    pose: PoseType = "idle"
    expression: ExpressionType = "neutral"
    facing: FacingType = "right"
    position: PositionValue = "center"
    move_to: PositionValue | None = None
    scale: float = Field(default=1.0, gt=0.0, le=5.0)

    @field_validator("position")
    @classmethod
    def check_position(cls, v: PositionValue) -> PositionValue:
        return _validate_position_value(v, "position")

    @field_validator("move_to")
    @classmethod
    def check_move_to(cls, v: PositionValue | None) -> PositionValue | None:
        if v is None:
            return None
        return _validate_position_value(v, "move_to")


class SceneConfig(BaseModel):
    """Cấu hình cho một cảnh trong timeline."""

    start: float = Field(ge=0.0)
    end: float = Field(gt=0.0)
    background_prompt: str = Field(min_length=1)
    character: CharacterConfig | None = None
    camera: CameraType = "static"
    transition: TransitionType = "cut"
    transition_duration: float = Field(default=config.DEFAULT_TRANSITION_DURATION, ge=0.0)
    subtitle: str | None = None

    @field_validator("background_prompt")
    @classmethod
    def check_prompt(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Trường 'background_prompt' không được để trống.")
        return stripped

    @model_validator(mode="after")
    def check_time_range(self) -> SceneConfig:
        if self.end <= self.start:
            raise ValueError(
                f"Thời gian kết thúc (end={self.end}) phải lớn hơn thời gian bắt đầu (start={self.start})."
            )
        return self

    @property
    def duration(self) -> float:
        """Thời lượng của cảnh (giây)."""
        return self.end - self.start


class TimelineConfig(BaseModel):
    """Cấu hình toàn bộ kịch bản video."""

    title: str = Field(min_length=1)
    resolution: str = config.DEFAULT_RESOLUTION
    fps: int = Field(default=config.DEFAULT_FPS, ge=1, le=120)
    style: str = ""
    negative_prompt: str = ""
    seed: int = config.DEFAULT_SEED
    audio: str | None = None
    scenes: list[SceneConfig] = Field(min_length=1)

    @field_validator("title")
    @classmethod
    def check_title(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Trường 'title' không được để trống.")
        return stripped

    @field_validator("resolution")
    @classmethod
    def check_resolution(cls, v: str) -> str:
        parts = v.lower().split("x")
        if len(parts) != 2:
            raise ValueError("Trường 'resolution' phải có dạng 'RỘNGxCAO', ví dụ '1920x1080'.")
        try:
            w, h = int(parts[0]), int(parts[1])
        except ValueError as exc:
            raise ValueError("Trường 'resolution' chứa kích thước không phải số nguyên.") from exc
        if w <= 0 or h <= 0:
            raise ValueError("Chiều rộng và chiều cao trong 'resolution' phải lớn hơn 0.")
        if w % 2 != 0 or h % 2 != 0:
            raise ValueError(
                f"Độ phân giải '{v}' phải là số chẵn để tương thích bộ mã hóa H.264 (yuv420p)."
            )
        return f"{w}x{h}"

    @property
    def width(self) -> int:
        return int(self.resolution.split("x")[0])

    @property
    def height(self) -> int:
        return int(self.resolution.split("x")[1])

    @property
    def total_duration(self) -> float:
        return self.scenes[-1].end

    def get_full_prompt(self, scene: SceneConfig) -> str:
        """Nối style chung vào background_prompt của từng cảnh."""
        style = self.style.strip()
        if style:
            return f"{scene.background_prompt}, {style}"
        return scene.background_prompt


def _format_pydantic_error(err: ValidationError) -> str:
    """Chuyển lỗi Pydantic sang thông báo tiếng Việt chỉ rõ cảnh và trường bị sai."""
    lines: list[str] = ["Lỗi cấu trúc timeline.json:"]
    for item in err.errors():
        loc = item.get("loc", ())
        msg = item.get("msg", "Giá trị không hợp lệ")
        # Tách thông tin cảnh nếu lỗi nằm trong scenes[idx]
        if len(loc) >= 2 and loc[0] == "scenes" and isinstance(loc[1], int):
            scene_num = loc[1] + 1
            field_path = ".".join(str(p) for p in loc[2:]) or "(cảnh)"
            lines.append(f"  - Cảnh {scene_num}, trường '{field_path}': {msg}")
        else:
            field_path = ".".join(str(p) for p in loc) or "(gốc)"
            lines.append(f"  - Trường '{field_path}': {msg}")
    return "\n".join(lines)


def _normalize_scenes(timeline: TimelineConfig) -> None:
    """Kiểm tra tính liên tục thời gian; báo lỗi nếu chồng lấn, kéo dài cảnh trước nếu hở."""
    scenes = timeline.scenes
    if scenes[0].start > 0.0:
        print(
            f"[CẢNH BÁO] Cảnh 1 bắt đầu ở {scenes[0].start:.2f}s (> 0.0s). "
            "Tự động điều chỉnh start = 0.0s để video liên tục từ đầu."
        )
        scenes[0].start = 0.0

    for idx in range(1, len(scenes)):
        prev_scene = scenes[idx - 1]
        curr_scene = scenes[idx]
        gap = curr_scene.start - prev_scene.end

        if gap < -1e-6:
            raise ValueError(
                f"Lỗi thời gian tại Cảnh {idx} và Cảnh {idx + 1}: "
                f"Cảnh {idx} kết thúc ở {prev_scene.end:.2f}s nhưng Cảnh {idx + 1} "
                f"lại bắt đầu ở {curr_scene.start:.2f}s (bị chồng lấn {-gap:.2f}s)."
            )
        if gap > 1e-6:
            print(
                f"[CẢNH BÁO] Khoảng hở {gap:.2f}s giữa Cảnh {idx} (end={prev_scene.end:.2f}s) "
                f"và Cảnh {idx + 1} (start={curr_scene.start:.2f}s). "
                f"Tự động kéo dài Cảnh {idx} đến {curr_scene.start:.2f}s."
            )
            prev_scene.end = curr_scene.start

    # Đảm bảo transition_duration không vượt quá nửa thời lượng cảnh
    for idx, scene in enumerate(scenes):
        if scene.transition != "cut" and scene.transition_duration > scene.duration * 0.5:
            new_dur = round(scene.duration * 0.5, 3)
            print(
                f"[CẢNH BÁO] Cảnh {idx + 1}: transition_duration ({scene.transition_duration:.2f}s) "
                f"quá dài so với thời lượng cảnh ({scene.duration:.2f}s), tự động giảm còn {new_dur:.2f}s."
            )
            scene.transition_duration = new_dur


def load_timeline(path: Path) -> TimelineConfig:
    """Đọc, validate và chuẩn hóa file timeline.json."""
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file timeline: {path}")

    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"File JSON không hợp lệ tại dòng {exc.lineno}, cột {exc.colno}: {exc.msg}"
        ) from exc

    try:
        timeline = TimelineConfig.model_validate(data)
    except ValidationError as exc:
        raise ValueError(_format_pydantic_error(exc)) from exc

    _normalize_scenes(timeline)
    return timeline

