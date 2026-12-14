"""Đọc, kiểm tra hợp lệ (Pydantic) và chuẩn hóa file timeline.json."""

from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import Any, Literal, Union

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

import config
import props as props_lib
import scene_builder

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
    "running",
    "jumping",
    "sitting",
    "pointing",
    "waving",
    "talking",
]

CharacterModeType = Literal["rig", "full_body"]
FacingType = Literal["left", "right"]
NamedPositionType = Literal["left", "center", "right"]
PositionValue = Union[NamedPositionType, list[float]]

VALID_POSES: tuple[str, ...] = (
    "idle",
    "standing_talk",
    "sitting",
    "sitting_talk",
    "phone_call",
    "pointing",
    "waving",
    "shrug",
    "facepalm",
    "thinking",
    "crossed_arms",
    "walking",
    "running",
    "jumping",
    "talking",
)
VALID_EXPRESSIONS: tuple[str, ...] = (
    "neutral",
    "happy",
    "sad",
    "angry",
    "surprised",
    "smug",
    "tired",
    "worried",
    "talking",
    "laughing",
)


def _suggest_name(value: str, candidates: list[str] | tuple[str, ...]) -> str:
    matches = difflib.get_close_matches(value, list(candidates), n=3, cutoff=0.4)
    if matches:
        return f" (Gợi ý gần đúng: {', '.join(matches)})"
    return f" (Hợp lệ: {', '.join(list(candidates)[:8])})"


_PROP_ALIASES: dict[str, str] = {
    "plant": "potted_plant",
    "bench": "park_bench",
}
_POS_ALIASES: dict[str, str] = {
    "ground_left": "left",
    "ground_center": "center",
    "ground_right": "right",
}


def _validate_position_value(value: PositionValue, field_name: str) -> PositionValue:
    """Kiểm tra giá trị vị trí là từ khóa hoặc tọa độ tỉ lệ [x, y] trong [0, 1]."""
    if isinstance(value, str):
        mapped = _POS_ALIASES.get(value, value)
        if mapped not in ("left", "center", "right"):
            raise ValueError(
                f"Trường '{field_name}' chỉ chấp nhận 'left', 'center', 'right' hoặc [x, y]."
            )
        return mapped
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


class BackgroundConfig(BaseModel):
    """Cấu hình nền vector V3 cho từng cảnh."""

    template: str = "office"
    palette: str | None = None
    time_of_day: Literal["day", "evening", "night"] = "day"
    weather: Literal["clear", "rain", "snow"] = "clear"
    mood: Literal["warm", "cool", "dim"] = "warm"
    props: list[str] | None = None
    seed: int = 0

    @field_validator("template")
    @classmethod
    def check_template(cls, v: str) -> str:
        valid = list(scene_builder.TEMPLATE_CATALOG.keys())
        if v not in valid:
            raise ValueError(
                f"Template nền '{v}' không tồn tại.{_suggest_name(v, valid)}"
            )
        return v

    @field_validator("props")
    @classmethod
    def check_props(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        valid = props_lib.list_props()
        normalized: list[str] = []
        for item in v:
            mapped = _PROP_ALIASES.get(item, item)
            if mapped not in valid:
                raise ValueError(
                    f"Prop '{item}' không tồn tại trong thư viện props/.{_suggest_name(item, valid)}"
                )
            normalized.append(mapped)
        return normalized


def _get_valid_poses() -> tuple[str, ...]:
    """Đọc danh sách pose hợp lệ trực tiếp từ poses.json + các pose di chuyển."""
    names = {
        "walking", "running", "jumping",
        "sleeping_on_side", "sleeping_on_back", "lying_on_back", "lying_on_side",
        "lying_with_phone", "lying_with_phone_two_hands",
        "resting_on_bed", "sitting_on_bed", "waking_up", "stretching_in_bed", "getting_out_of_bed",
    }
    if config.POSES_FILE.exists():
        raw = json.loads(config.POSES_FILE.read_text(encoding="utf-8"))
        for k in raw:
            if k not in ("walk_a", "walk_b", "run_a", "run_b", "jump_air", "jump_land"):
                names.add(str(k))
    return tuple(sorted(names))


class HoldConfig(BaseModel):
    """Cấu hình cầm đồ vật theo tay (ví dụ: {hand: 'r', prop: 'phone'})."""

    hand: Literal["l", "r"] = "r"
    prop: str = Field(min_length=1)

    @field_validator("prop")
    @classmethod
    def normalize_prop(cls, v: str) -> str:
        return "pizza_slice" if v == "pizza" else v


class ActionStep(BaseModel):
    """Một mốc hành động theo thời gian tương đối (giây tính từ đầu cảnh) cho nhân vật."""

    start: float = Field(ge=0.0)
    end: float = Field(gt=0.0)
    pose: str | None = None
    expression: str | None = None
    hold: HoldConfig | None = None
    move_to: PositionValue | None = None

    @model_validator(mode="before")
    @classmethod
    def normalize_from_to(cls, data: Any) -> Any:
        if isinstance(data, dict):
            patched = dict(data)
            if "from" in patched and "start" not in patched:
                patched["start"] = patched.pop("from")
            if "to" in patched and "end" not in patched:
                patched["end"] = patched.pop("to")
            return patched
        return data

    @field_validator("move_to", mode="before")
    @classmethod
    def check_action_move_to(cls, v: PositionValue | None) -> PositionValue | None:
        if v is None:
            return None
        return _validate_position_value(v, "move_to")

    @field_validator("pose")
    @classmethod
    def check_action_pose(cls, v: str | None) -> str | None:
        if v is None:
            return None
        valid = _get_valid_poses()
        if v not in valid:
            raise ValueError(f"Pose '{v}' trong actions không tồn tại.{_suggest_name(v, valid)}")
        return v

    @field_validator("expression")
    @classmethod
    def check_action_expression(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if v not in VALID_EXPRESSIONS:
            raise ValueError(
                f"Biểu cảm '{v}' trong actions không tồn tại.{_suggest_name(v, VALID_EXPRESSIONS)}"
            )
        return v

    @model_validator(mode="after")
    def check_step_time(self) -> ActionStep:
        if self.end <= self.start:
            raise ValueError(f"ActionStep có end={self.end} <= start={self.start}.")
        return self


class CharacterConfig(BaseModel):
    """Cấu hình một nhân vật trong cảnh (hỗ trợ anchor sit_at/stand_at, hold, actions)."""

    id: str = Field(default="hero", min_length=1)
    mode: CharacterModeType = "rig"
    pose: str = "idle"
    expression: str = "neutral"
    facing: FacingType = "right"
    position: PositionValue = "center"
    move_to: PositionValue | None = None
    sit_at: str | None = None
    stand_at: str | None = None
    speaking: bool = False
    hold: HoldConfig | None = None
    actions: list[ActionStep] = Field(default_factory=list)
    scale: float = Field(default=1.0, gt=0.0, le=5.0)
    ground_y: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("stand_at")
    @classmethod
    def normalize_stand_at(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return _POS_ALIASES.get(v, v)

    @field_validator("pose")
    @classmethod
    def check_pose(cls, v: str) -> str:
        valid = _get_valid_poses()
        if v not in valid:
            raise ValueError(f"Pose '{v}' không tồn tại.{_suggest_name(v, valid)}")
        return v

    @field_validator("expression")
    @classmethod
    def check_expression(cls, v: str) -> str:
        if v not in VALID_EXPRESSIONS:
            raise ValueError(
                f"Biểu cảm '{v}' không tồn tại.{_suggest_name(v, VALID_EXPRESSIONS)}"
            )
        return v

    @field_validator("position", mode="before")
    @classmethod
    def check_position(cls, v: PositionValue) -> PositionValue:
        return _validate_position_value(v, "position")

    @field_validator("move_to", mode="before")
    @classmethod
    def check_move_to(cls, v: PositionValue | None) -> PositionValue | None:
        if v is None:
            return None
        return _validate_position_value(v, "move_to")


class SceneConfig(BaseModel):
    """Cấu hình cho một cảnh trong timeline V3 (tương thích ngược v2)."""

    start: float = Field(ge=0.0)
    end: float = Field(gt=0.0)
    background: BackgroundConfig | None = None
    background_prompt: str | None = None
    character: list[CharacterConfig] = Field(default_factory=list)
    camera: CameraType = "static"
    transition: TransitionType = "cut"
    transition_duration: float = Field(default=config.DEFAULT_TRANSITION_DURATION, ge=0.0)
    subtitle: str | None = None

    @model_validator(mode="before")
    @classmethod
    def normalize_v2_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            patched = dict(data)
            if "characters" in patched and "character" not in patched:
                patched["character"] = patched.pop("characters")
            return patched
        return data

    @field_validator("character", mode="before")
    @classmethod
    def normalize_character_list(cls, v: object) -> list[object]:
        if v is None:
            return []
        if isinstance(v, dict):
            return [v]
        if isinstance(v, list):
            return v
        raise ValueError("Trường 'characters' phải là danh sách nhân vật (hoặc null).")

    @model_validator(mode="after")
    def check_scene_integrity(self) -> SceneConfig:
        if self.end <= self.start:
            raise ValueError(
                f"Thời gian kết thúc (end={self.end}) phải lớn hơn thời gian bắt đầu (start={self.start})."
            )
        if self.background is None:
            if self.background_prompt:
                low = self.background_prompt.lower()
                tmpl = "living_room" if any(k in low for k in ("living", "sofa", "couch", "home")) else "office"
                print(
                    f"[TƯƠNG THÍCH V2] Tự map background_prompt='{self.background_prompt[:40]}...' -> template='{tmpl}'."
                )
                self.background = BackgroundConfig(template=tmpl)
            else:
                raise ValueError("Cảnh phải khai báo trường 'background' (ví dụ: {\"template\": \"office\"}).")
        return self

    @property
    def characters(self) -> list[CharacterConfig]:
        return self.character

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
        """Nối style chung vào background_prompt (nếu dùng v2) hoặc tên template V3."""
        base = scene.background_prompt or (scene.background.template if scene.background else "office")
        style = self.style.strip()
        return f"{base}, {style}" if style else base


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

