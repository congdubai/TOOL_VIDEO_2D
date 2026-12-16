"""Seating System V2 (V9.7) — Khóa hông theo mặt ghế, tiếp xúc chân/lưng và 6 pha ngồi tự nhiên."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from v4.graphics import to_px
from v6.interaction import _norm_anchor_to_world
from v6.vector_props import get_vector_prop_metadata

SEATING_PHASES: tuple[str, ...] = (
    "approach",
    "align",
    "prepare",
    "lower_body",
    "seat_contact",
    "seated_idle",
)


@dataclass(frozen=True)
class SeatContactInfo:
    seat_surface: tuple[float, float]
    pelvis_contact: tuple[float, float]
    backrest_contact: tuple[float, float]
    foot_ground: tuple[float, float]
    armrest_contact: tuple[float, float] | None
    front_occlusion: int
    back_occlusion: int


def resolve_seat_contacts(
    prop_obj: dict[str, Any],
    out_w: int,
    out_h: int,
    ground_y_norm: float,
) -> SeatContactInfo:
    """Tính đầy đủ các điểm tiếp xúc & lớp che khuất của ghế/sofa/giường trong world space."""
    pk = str(prop_obj.get("prop_kind") or "vector_chair")
    meta = get_vector_prop_metadata(pk)
    px = to_px(float(prop_obj.get("x", 0.5)), out_w)
    py = to_px(float(prop_obj.get("y", ground_y_norm)), out_h)
    sc = float(prop_obj.get("scale", 1.0))
    pw = to_px(float(prop_obj.get("width", meta.get("width", 200))), out_w) * sc
    ph = to_px(float(prop_obj.get("height", meta.get("height", 200))), out_h) * sc
    piv = prop_obj.get("pivot") or meta.get("pivot") or [0.5, 1.0]

    def _pt(key: str, fb: list[float]) -> tuple[float, float]:
        raw = prop_obj.get(key) or meta.get(key) or fb
        return _norm_anchor_to_world(raw, px, py, pw, ph, piv)

    seat_surf = _pt("seat_surface", meta.get("seat_anchor", [0.5, 0.54]))
    pelvis_pt = _pt("pelvis_contact", meta.get("seat_anchor", [0.5, 0.54]))
    back_pt = _pt("backrest_contact", [0.26, 0.36])
    foot_pt = _pt("foot_ground", meta.get("ground_contact", [0.5, 0.96]))
    arm_raw = prop_obj.get("armrest_contact") or meta.get("armrest_contact")
    arm_pt = _norm_anchor_to_world(arm_raw, px, py, pw, ph, piv) if arm_raw else None
    base_z = int(prop_obj.get("z_index", 20))
    return SeatContactInfo(
        seat_surface=seat_surf,
        pelvis_contact=pelvis_pt,
        backrest_contact=back_pt,
        foot_ground=foot_pt,
        armrest_contact=arm_pt,
        front_occlusion=max(105, base_z + 90),
        back_occlusion=base_z,
    )


def solve_monotonic_seating_hip_y(
    standing_hip_y: float,
    seat_pelvis_y: float,
    phase: str,
    phase_u: float,
) -> float:
    """Bảo đảm hông hạ đơn điệu xuống mặt ghế và khóa ổn định khi đã chạm ghế (không nhô lên hạ xuống)."""
    u = max(0.0, min(1.0, float(phase_u)))
    p = str(phase or "seated_idle").lower()
    if p in ("approach", "align"):
        return standing_hip_y
    if p == "prepare":
        return standing_hip_y + (seat_pelvis_y - standing_hip_y) * (0.18 * u)
    if p == "lower_body":
        smooth = u * u * (3.0 - 2.0 * u)
        return standing_hip_y + (seat_pelvis_y - standing_hip_y) * (0.18 + 0.82 * smooth)
    return seat_pelvis_y

