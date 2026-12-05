"""Thư viện đồ vật (props/) với registry tự động và khai báo anchor."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import cairo

from style import RgbColor, StyleContext


@dataclass(frozen=True)
class SeatAnchor:
    """Điểm ngồi cho nhân vật (sit_at)."""

    id: str
    x: float
    y: float
    facing: str = "right"


@dataclass(frozen=True)
class StandAnchor:
    """Điểm đứng gợi ý trong cảnh (stand_at)."""

    id: str
    x: float
    y: float
    facing: str = "right"


@dataclass(frozen=True)
class HandAnchor:
    """Điểm đặt đồ hoặc tay chạm trên bề mặt prop."""

    id: str
    x: float
    y: float


@dataclass(frozen=True)
class OccluderBox:
    """Vùng chữ nhật của lớp foreground che nhân vật."""

    id: str
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class LightSource:
    """Nguồn sáng phát ra từ prop (đèn, cửa sổ) cho lớp lighting."""

    x: float
    y: float
    radius: float
    color: RgbColor
    intensity: float = 1.0


@dataclass
class PropDrawResult:
    """Kết quả anchor và vùng che trả về sau khi vẽ một prop."""

    ground_y: float | None = None
    seat_anchors: list[SeatAnchor] = field(default_factory=list)
    stand_anchors: list[StandAnchor] = field(default_factory=list)
    hand_anchors: list[HandAnchor] = field(default_factory=list)
    occluders: list[OccluderBox] = field(default_factory=list)
    light_sources: list[LightSource] = field(default_factory=list)


PropDrawFn = Callable[..., PropDrawResult]


@dataclass(frozen=True)
class PropSpec:
    """Metadata đăng ký cho một prop trong thư viện."""

    name: str
    layer: str
    draw_fn: PropDrawFn
    description: str = ""


PROP_REGISTRY: dict[str, PropSpec] = {}


def register_prop(name: str, layer: str = "mid", description: str = "") -> Callable[[PropDrawFn], PropDrawFn]:
    """Decorator tự động đăng ký prop vào PROP_REGISTRY."""

    def decorator(fn: PropDrawFn) -> PropDrawFn:
        PROP_REGISTRY[name] = PropSpec(
            name=name,
            layer=layer,
            draw_fn=fn,
            description=description,
        )
        return fn

    return decorator


def list_props() -> list[str]:
    """Trả về danh sách tên prop đã đăng ký (đã sắp xếp)."""
    return sorted(PROP_REGISTRY.keys())


def draw_prop(
    name: str,
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    style: StyleContext,
    palette: dict[str, RgbColor],
    *,
    time_name: str = "day",
    facing: str = "right",
    seed: int = 0,
    anchor_id: str | None = None,
    fg_ctx: cairo.Context | None = None,
    extra: dict[str, Any] | None = None,
) -> PropDrawResult:
    """Gọi hàm vẽ prop theo tên trong registry và trả về anchors."""
    if name not in PROP_REGISTRY:
        raise KeyError(f"Prop '{name}' chưa được đăng ký trong PROP_REGISTRY.")
    spec = PROP_REGISTRY[name]
    return spec.draw_fn(
        ctx=ctx,
        x=x,
        y=y,
        w=w,
        h=h,
        style=style,
        palette=palette,
        time_name=time_name,
        facing=facing,
        seed=seed,
        anchor_id=anchor_id or name,
        fg_ctx=fg_ctx,
        extra=extra or {},
    )


# Nạp các module con để tự động chạy @register_prop
from props import decor as _decor  # noqa: E402, F401
from props import furniture as _furniture  # noqa: E402, F401
from props import outdoor as _outdoor  # noqa: E402, F401

