"""V9.5 Object Focus Target & Gaze Solver — điều khiển hướng nhìn mắt, đầu và phối cảnh tương tác."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from v4.graphics import to_px
from v6.interaction import _norm_anchor_to_world
from v6.vector_props import get_vector_prop_metadata


@dataclass(frozen=True)
class FocusResult:
    gaze_vec: tuple[float, float]
    target_world_xy: tuple[float, float] | None
    head_pitch_delta: float
    label: str


def _estimate_head_world_xy(
    pose: str,
    fx: float,
    fy: float,
    scale: float,
    facing: str,
) -> tuple[float, float]:
    p = str(pose or "idle").lower()
    if p in ("sleeping", "sleeping_on_back", "sleeping_on_side", "lying", "lying_on_back", "lying_on_side", "lying_with_phone", "lying_with_phone_two_hands", "lying_with_book"):
        sign = 1.0 if facing in ("left", "three_quarter_left") else -1.0
        return (fx + sign * 145.0 * scale, fy - 24.0 * scale)
    if p in ("sitting", "sitting_work", "sitting_relaxed", "sofa_relax", "typing", "using_mouse", "writing", "sitting_on_bed"):
        return (fx, fy - 220.0 * scale)
    return (fx, fy - 268.0 * scale)


def _resolve_prop_point(
    prop_obj: dict[str, Any],
    anchor_key: str,
    out_w: int,
    out_h: int,
    ground_y_norm: float,
) -> tuple[float, float]:
    pk = str(prop_obj.get("prop_kind") or "")
    meta = get_vector_prop_metadata(pk) if pk else {}
    px = to_px(float(prop_obj.get("x", 0.5)), out_w)
    py = to_px(float(prop_obj.get("y", ground_y_norm)), out_h)
    pw = to_px(float(prop_obj.get("width", meta.get("width", 200))), out_w) * float(prop_obj.get("scale", 1.0))
    ph = to_px(float(prop_obj.get("height", meta.get("height", 200))), out_h) * float(prop_obj.get("scale", 1.0))
    piv = prop_obj.get("pivot") or meta.get("pivot") or [0.5, 1.0]
    anc = prop_obj.get(anchor_key) or meta.get(anchor_key)
    if isinstance(anc, (list, tuple)) and len(anc) >= 2:
        if bool(prop_obj.get("flip_x", False)) and 0.0 <= float(anc[0]) <= 1.5:
            anc = [1.0 - float(anc[0]), float(anc[1])]
        return _norm_anchor_to_world(anc, px, py, pw, ph, piv)
    return (px, py - ph * 0.55)


def resolve_character_focus(
    *,
    char_obj: dict[str, Any],
    ov: dict[str, Any],
    pose: str,
    facing: str,
    fx: float,
    fy: float,
    scale: float,
    scene_props_by_id: dict[str, dict[str, Any]],
    local_t: float,
    out_w: int,
    out_h: int,
    ground_y_norm: float,
    hold: dict[str, Any] | None = None,
    travel_dx: float = 0.0,
    is_static: bool = False,
) -> FocusResult:
    """Tính hướng nhìn (gaze_vec, target_world_xy, head_pitch_delta, label) cho nhân vật tại frame hiện tại."""
    p = str(pose or "idle").strip().lower()
    head_xy = _estimate_head_world_xy(p, fx, fy, scale, facing)
    is_left = facing in ("left", "three_quarter_left", "side_left")
    face_dir = -1.0 if is_left else 1.0

    if p in ("sleeping", "sleeping_on_back", "sleeping_on_side"):
        return FocusResult((face_dir * 0.25, 0.2), None, 0.0, "closed(sleeping)")

    if facing == "back" or p == "facing_back":
        return FocusResult((0.0, 0.0), None, 0.0, "away(back)")

    raw_ft = ov.get("focus_target", ov.get("look_at", char_obj.get("focus_target", char_obj.get("look_at"))))
    target_xy: tuple[float, float] | None = None
    label = ""

    # 1. Mục tiêu chỉ định tường minh trong JSON hoặc animation track
    if isinstance(raw_ft, (list, tuple)) and len(raw_ft) >= 2:
        target_xy = (to_px(float(raw_ft[0]), out_w), to_px(float(raw_ft[1]), out_h))
        label = f"point({int(target_xy[0])},{int(target_xy[1])})"
    elif isinstance(raw_ft, str) and raw_ft.strip():
        ft_key = raw_ft.strip()
        ft_low = ft_key.lower()
        if ft_low in ("camera", "front", "viewer"):
            return FocusResult((0.0, 0.0), None, 0.0, "camera")
        if ft_low in ("travel", "forward"):
            target_xy = (head_xy[0] + face_dir * 260.0 * scale, head_xy[1] + 20.0 * scale)
            label = "travel"
        elif ft_key in scene_props_by_id:
            pr = scene_props_by_id[ft_key]
            akey = "screen_focus_anchor" if any(k in ft_low for k in ("desk", "tv", "laptop", "screen")) else "surface_anchor"
            target_xy = _resolve_prop_point(pr, akey, out_w, out_h, ground_y_norm)
            label = f"prop:{ft_key}"
        elif ft_low == "screen" and str(char_obj.get("interact_with") or "") in scene_props_by_id:
            pr = scene_props_by_id[str(char_obj["interact_with"])]
            target_xy = _resolve_prop_point(pr, "screen_focus_anchor", out_w, out_h, ground_y_norm)
            label = "screen"

    # 2. Tự động suy luận hướng nhìn tự nhiên theo hành động / tư thế
    if target_xy is None:
        tid = str(char_obj.get("interact_with") or "")
        prop = scene_props_by_id.get(tid)
        if p in ("typing", "using_mouse", "sitting_work", "writing"):
            if prop:
                scr = _resolve_prop_point(prop, "screen_focus_anchor", out_w, out_h, ground_y_norm)
                kbd = _resolve_prop_point(prop, "keyboard_anchor", out_w, out_h, ground_y_norm)
                # Liếc mắt tự nhiên giữa màn hình và bàn phím theo chu kỳ nhẹ (không đơ cứng)
                glance_u = 0.0 if is_static else max(0.0, math.sin(local_t * 1.45 - 0.8)) * 0.42
                target_xy = (
                    scr[0] + (kbd[0] - scr[0]) * glance_u,
                    scr[1] + (kbd[1] - scr[1]) * glance_u,
                )
                label = "keyboard_glance" if glance_u > 0.18 else "screen"
            else:
                target_xy = (head_xy[0] + face_dir * 165.0 * scale, head_xy[1] + 40.0 * scale)
                label = "screen"
        elif p in ("drinking", "holding_cup"):
            target_xy = (head_xy[0] + face_dir * 80.0 * scale, head_xy[1] + (10.0 if p == "drinking" else 55.0) * scale)
            label = "cup"
        elif p in ("reading", "holding_book", "lying_with_book"):
            target_xy = (head_xy[0] + face_dir * 95.0 * scale, head_xy[1] + 95.0 * scale)
            label = "book"
        elif p in ("lying_with_phone", "lying_with_phone_two_hands", "walk_with_phone", "holding_phone"):
            target_xy = (head_xy[0] + face_dir * 72.0 * scale, head_xy[1] + (-18.0 if "lying" in p else 75.0) * scale)
            label = "phone"
        elif p in ("sitting_relaxed", "sofa_relax"):
            tv_prop = next(
                (o for oid, o in scene_props_by_id.items() if "tv" in oid.lower() or o.get("prop_kind") == "vector_tv"),
                None,
            )
            if tv_prop is not None:
                target_xy = _resolve_prop_point(tv_prop, "screen_focus_anchor", out_w, out_h, ground_y_norm)
                label = f"tv:{tv_prop.get('id', 'tv')}"
            else:
                target_xy = (head_xy[0] + face_dir * 260.0 * scale, head_xy[1] + 10.0 * scale)
                label = "sofa_forward"
        elif p in ("walking", "running", "slow_walk", "tired_walk", "sad_walk", "confident_walk", "start_walk", "stop_walk", "idle_to_walk", "walk_to_idle") or abs(travel_dx) > 1e-4:
            dir_x = (1.0 if travel_dx >= 0 else -1.0) if abs(travel_dx) > 1e-4 else face_dir
            target_xy = (head_xy[0] + dir_x * 260.0 * scale, head_xy[1] + 22.0 * scale)
            label = "travel"
        elif facing in ("right", "left", "three_quarter_right", "three_quarter_left", "three_quarter", "side_right", "side_left"):
            target_xy = (head_xy[0] + face_dir * 210.0 * scale, head_xy[1] + 10.0 * scale)
            label = facing
        else:
            return FocusResult((0.0, 0.0), None, 0.0, "front")

    dx = target_xy[0] - head_xy[0]
    dy = target_xy[1] - head_xy[1]
    dist = max(40.0, math.hypot(dx, dy))
    gx = max(-1.0, min(1.0, dx / max(120.0 * scale, dist * 0.65)))
    gy = max(-1.0, min(1.0, dy / max(120.0 * scale, dist * 0.75)))

    # Góc ngẩng/cúi đầu nhẹ tự nhiên theo độ cao mục tiêu (không bẻ gãy cổ)
    pitch_raw = math.degrees(math.atan2(dy, max(60.0, abs(dx)))) * 0.22
    if p == "drinking":
        pitch_raw -= 4.0
    head_pitch = max(-8.0, min(10.0, pitch_raw))
    return FocusResult((gx, gy), target_xy, head_pitch, label or "target")

