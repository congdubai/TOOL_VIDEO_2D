"""Engine Keyframe Animation xác định (deterministic) cho mọi đối tượng & camera V4."""

from __future__ import annotations

import math
from typing import Any

from v4.svg_renderer import parse_color

SUPPORTED_EASINGS: tuple[str, ...] = (
    "linear",
    "ease_in",
    "ease_out",
    "ease_in_out",
    "smoothstep",
    "cubic",
    "bounce",
    "elastic",
)


def apply_easing(t: float, name: str = "ease_in_out") -> float:
    """Áp dụng hàm easing cho t trong [0.0, 1.0]."""
    u = max(0.0, min(1.0, float(t)))
    if name == "linear":
        return u
    if name == "ease_in":
        return u * u
    if name == "ease_out":
        return 1.0 - (1.0 - u) ** 2
    if name == "ease_in_out":
        return 0.5 * (1.0 - math.cos(math.pi * u))
    if name == "smoothstep":
        return u * u * (3.0 - 2.0 * u)
    if name == "cubic":
        return 4 * u * u * u if u < 0.5 else 1.0 - ((-2 * u + 2) ** 3) / 2.0
    if name == "bounce":
        n1, d1 = 7.5625, 2.75
        if u < 1.0 / d1:
            return n1 * u * u
        if u < 2.0 / d1:
            u -= 1.5 / d1
            return n1 * u * u + 0.75
        if u < 2.5 / d1:
            u -= 2.25 / d1
            return n1 * u * u + 0.9375
        u -= 2.625 / d1
        return n1 * u * u + 0.984375
    if name == "elastic":
        if u in (0.0, 1.0):
            return u
        return (2.0 ** (-10.0 * u)) * math.sin((u * 10.0 - 0.75) * (2.0 * math.pi / 3.0)) + 1.0
    return u


def _lerp_value(v0: Any, v1: Any, alpha: float) -> Any:
    if isinstance(v0, bool) or isinstance(v1, bool):
        return v1 if alpha >= 0.5 else v0
    if isinstance(v0, (int, float)) and isinstance(v1, (int, float)):
        return float(v0) + (float(v1) - float(v0)) * alpha
    if isinstance(v0, str) and isinstance(v1, str):
        c0 = parse_color(v0)
        c1 = parse_color(v1)
        if c0 is not None and c1 is not None:
            r = int(round(c0[0] + (c1[0] - c0[0]) * alpha))
            g = int(round(c0[1] + (c1[1] - c0[1]) * alpha))
            b = int(round(c0[2] + (c1[2] - c0[2]) * alpha))
            return f"#{r:02x}{g:02x}{b:02x}"
        return v1 if alpha >= 0.5 else v0
    if isinstance(v0, list) and isinstance(v1, list) and len(v0) == len(v1):
        return [_lerp_value(a, b, alpha) for a, b in zip(v0, v1)]
    return v1 if alpha >= 0.5 else v0


def evaluate_track(track: dict[str, Any], local_t: float, global_t: float) -> Any | None:
    """Tính giá trị của một animation track tại thời điểm local_t / global_t."""
    kfs = track.get("keyframes", [])
    if not kfs:
        return None

    scope = str(track.get("scope", "scene"))
    t_now = global_t if scope == "absolute" else local_t
    delay = float(track.get("delay", 0.0))
    t_eff = t_now - delay

    sorted_kfs = sorted(kfs, key=lambda k: float(k["t"]))
    t_min = float(sorted_kfs[0]["t"])
    t_max = float(sorted_kfs[-1]["t"])
    span = t_max - t_min

    if t_eff < t_min:
        return sorted_kfs[0]["value"] if track.get("hold", True) else None

    if span > 1e-6 and t_eff > t_max:
        if track.get("ping_pong"):
            cycle = (t_eff - t_min) / span
            idx_c = int(cycle)
            frac = cycle - idx_c
            t_eff = t_min + (1.0 - frac if idx_c % 2 == 1 else frac) * span
        elif track.get("loop"):
            t_eff = t_min + ((t_eff - t_min) % span)
        else:
            return sorted_kfs[-1]["value"] if track.get("hold", True) else None

    if t_eff <= t_min:
        return sorted_kfs[0]["value"]
    if t_eff >= t_max:
        return sorted_kfs[-1]["value"]

    for i in range(len(sorted_kfs) - 1):
        k0, k1 = sorted_kfs[i], sorted_kfs[i + 1]
        t0, t1 = float(k0["t"]), float(k1["t"])
        if t0 <= t_eff <= t1:
            dt = max(1e-6, t1 - t0)
            raw_u = (t_eff - t0) / dt
            easing = str(k1.get("easing", track.get("easing", "ease_in_out")))
            alpha = apply_easing(raw_u, easing)
            return _lerp_value(k0["value"], k1["value"], alpha)

    return sorted_kfs[-1]["value"]


def expand_animation_tracks(
    tracks: list[dict[str, Any]],
    presets: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Mở rộng các track dùng `preset` thành danh sách track keyframe chuẩn."""
    out: list[dict[str, Any]] = []
    presets = presets or {}
    for tr in tracks:
        pname = tr.get("preset")
        if pname and pname in presets:
            pdef = presets[pname]
            merged = {**pdef, **tr}
            out.append(merged)
        else:
            out.append(tr)
    return out


def evaluate_scene_animations(
    tracks: list[dict[str, Any]],
    local_t: float,
    global_t: float,
) -> dict[str, dict[str, Any]]:
    """Trả về {target_id: {property: value}} tại thời điểm hiện tại (track sau ghi đè track trước)."""
    state: dict[str, dict[str, Any]] = {}
    for tr in tracks:
        tid = str(tr.get("target_id", ""))
        prop = str(tr.get("property", ""))
        if not tid or not prop:
            continue
        val = evaluate_track(tr, local_t, global_t)
        if val is not None:
            state.setdefault(tid, {})[prop] = val
    return state

