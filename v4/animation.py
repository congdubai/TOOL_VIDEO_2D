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
    "cubic_bezier",
    "bounce",
    "elastic",
)


def _eval_cubic_bezier(u: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """Giải phương trình đường cong Bezier bậc 3 chuẩn CSS cubic-bezier(x1, y1, x2, y2)."""
    u = max(0.0, min(1.0, float(u)))
    if u <= 0.0 or u >= 1.0:
        return u
    cx = 3.0 * x1
    bx = 3.0 * (x2 - x1) - cx
    ax = 1.0 - cx - bx
    cy = 3.0 * y1
    by = 3.0 * (y2 - y1) - cy
    ay = 1.0 - cy - by

    t = u
    for _ in range(6):
        x_t = ((ax * t + bx) * t + cx) * t - u
        if abs(x_t) < 1e-5:
            break
        dx = (3.0 * ax * t + 2.0 * bx) * t + cx
        if abs(dx) < 1e-6:
            break
        t = max(0.0, min(1.0, t - x_t / dx))
    return ((ay * t + by) * t + cy) * t


def apply_easing(t: float, name: str = "ease_in_out", bezier: list[float] | tuple[float, ...] | None = None) -> float:
    """Áp dụng hàm easing cho t trong [0.0, 1.0]."""
    u = max(0.0, min(1.0, float(t)))
    if name == "cubic_bezier" or (isinstance(name, str) and name.startswith("cubic_bezier(")):
        pts = bezier
        if pts is None and isinstance(name, str) and name.startswith("cubic_bezier("):
            try:
                inner = name[len("cubic_bezier("):-1]
                pts = [float(x.strip()) for x in inner.split(",")]
            except Exception:  # noqa: BLE001
                pts = None
        if isinstance(pts, (list, tuple)) and len(pts) >= 4:
            return _eval_cubic_bezier(u, float(pts[0]), float(pts[1]), float(pts[2]), float(pts[3]))
        return _eval_cubic_bezier(u, 0.42, 0.0, 0.58, 1.0)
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
        rep_count = track.get("repeat")
        if rep_count is not None:
            try:
                n_rep = max(1, int(rep_count))
            except (TypeError, ValueError):
                n_rep = 1
            if t_eff >= t_min + span * n_rep:
                return sorted_kfs[-1]["value"] if track.get("hold", True) else None
            t_eff = t_min + ((t_eff - t_min) % span)
        elif track.get("ping_pong"):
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
            bez = k1.get("bezier", track.get("bezier"))
            alpha = apply_easing(raw_u, easing, bezier=bez)
            return _lerp_value(k0["value"], k1["value"], alpha)

    return sorted_kfs[-1]["value"]


def expand_animation_tracks(
    tracks: list[dict[str, Any]],
    presets: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Mở rộng preset, stagger (target_ids) và sequential/chain thành danh sách track keyframe chuẩn."""
    out: list[dict[str, Any]] = []
    presets = presets or {}
    for tr in tracks:
        if not isinstance(tr, dict):
            continue
        seq_list = tr.get("sequence") or tr.get("chain")
        if isinstance(seq_list, list) and seq_list:
            cur_delay = float(tr.get("delay", 0.0))
            for sub in seq_list:
                if not isinstance(sub, dict):
                    continue
                sub_tr = {**{k: v for k, v in tr.items() if k not in ("sequence", "chain")}, **sub}
                sub_tr["delay"] = float(sub.get("delay", cur_delay))
                out.extend(expand_animation_tracks([sub_tr], presets))
                kfs = sub_tr.get("keyframes") or []
                span = (max(float(k["t"]) for k in kfs) - min(float(k["t"]) for k in kfs)) if kfs else float(sub_tr.get("duration", 0.5))
                cur_delay = sub_tr["delay"] + max(0.0, span)
            continue

        target_ids = tr.get("target_ids")
        if isinstance(target_ids, list) and target_ids:
            stagger = float(tr.get("stagger", 0.2))
            base_delay = float(tr.get("delay", 0.0))
            for idx, tid in enumerate(target_ids):
                sub_tr = {**{k: v for k, v in tr.items() if k != "target_ids"}, "target_id": str(tid), "delay": base_delay + idx * stagger}
                out.extend(expand_animation_tracks([sub_tr], presets))
            continue

        pname = tr.get("preset")
        if pname and pname in presets:
            pdef = presets[pname]
            merged = {**pdef, **tr}
            out.append(merged)
        else:
            out.append(tr)
    return out


def evaluate_pose_track(
    track: dict[str, Any],
    local_t: float,
    global_t: float,
) -> tuple[str | None, str, float] | None:
    """Tính (prev_pose, current_pose, pose_blend) cho chuyển tiếp pose mượt mà."""
    kfs = track.get("keyframes", [])
    if not kfs:
        return None
    scope = str(track.get("scope", "scene"))
    t_now = global_t if scope == "absolute" else local_t
    t_eff = t_now - float(track.get("delay", 0.0))
    sorted_kfs = sorted(kfs, key=lambda k: float(k["t"]))

    def _p_val(kf: dict[str, Any]) -> str:
        return str(kf.get("value", kf.get("pose", "idle")))

    if t_eff <= float(sorted_kfs[0]["t"]):
        return (None, _p_val(sorted_kfs[0]), 1.0)

    cur_idx = 0
    for idx, kf in enumerate(sorted_kfs):
        if float(kf["t"]) <= t_eff:
            cur_idx = idx
        else:
            break

    cur_kf = sorted_kfs[cur_idx]
    cur_pose = _p_val(cur_kf)
    if cur_idx == 0:
        return (None, cur_pose, 1.0)

    prev_kf = sorted_kfs[cur_idx - 1]
    prev_pose = _p_val(prev_kf)
    trans_dur = float(cur_kf.get("transition", cur_kf.get("transition_duration", track.get("transition_duration", 0.35))))
    elapsed = t_eff - float(cur_kf["t"])
    if trans_dur > 1e-4 and elapsed < trans_dur and prev_pose != cur_pose:
        easing = str(cur_kf.get("easing", track.get("easing", "ease_in_out")))
        blend = apply_easing(elapsed / trans_dur, easing)
        return (prev_pose, cur_pose, blend)
    return (None, cur_pose, 1.0)


def evaluate_movement_path(
    path_pts: list[dict[str, Any]],
    local_t: float,
    scene_duration: float,
) -> tuple[float, float, float, float]:
    """Nội suy vị trí (x_norm, y_norm, distance_norm, dx_norm) dọc theo movement_path."""
    if not path_pts:
        return (0.5, 0.85, 0.0, 0.0)
    sorted_pts = sorted(
        path_pts,
        key=lambda p: float(p.get("t", 0.0)),
    )
    if len(sorted_pts) == 1:
        return (float(sorted_pts[0].get("x", 0.5)), float(sorted_pts[0].get("y", 0.85)), 0.0, 0.0)

    # Nếu chưa khai báo t, tự chia đều theo scene_duration
    has_t = all("t" in p for p in sorted_pts)
    pts: list[tuple[float, float, float, str]] = []
    for i, p in enumerate(sorted_pts):
        pt_t = float(p["t"]) if has_t else (scene_duration * i / max(1, len(sorted_pts) - 1))
        pts.append((pt_t, float(p.get("x", 0.5)), float(p.get("y", 0.85)), str(p.get("easing", "linear"))))

    if local_t <= pts[0][0]:
        return (pts[0][1], pts[0][2], 0.0, 0.0)

    cum_dist = 0.0
    for i in range(len(pts) - 1):
        t0, x0, y0, _ = pts[i]
        t1, x1, y1, easing = pts[i + 1]
        seg_len = math.hypot(x1 - x0, y1 - y0)
        if local_t <= t1:
            dt = max(1e-6, t1 - t0)
            alpha = apply_easing((local_t - t0) / dt, easing)
            nx = x0 + (x1 - x0) * alpha
            ny = y0 + (y1 - y0) * alpha
            return (nx, ny, cum_dist + seg_len * alpha, x1 - x0)
        cum_dist += seg_len

    last = pts[-1]
    prev = pts[-2]
    return (last[1], last[2], cum_dist, last[1] - prev[1])


def _sample_motion_lut(spec: dict[str, Any]) -> tuple[list[tuple[float, float]], list[float]]:
    """Dựng bảng tra độ dài cung (arc-length LUT) cho straight / polyline / quadratic / cubic Bezier / svg_path."""
    mtype = str(spec.get("type") or "polyline").lower()
    raw_pts = spec.get("points") or []
    pts: list[tuple[float, float]] = []
    for p in raw_pts:
        if isinstance(p, (list, tuple)) and len(p) >= 2:
            pts.append((float(p[0]), float(p[1])))
        elif isinstance(p, dict):
            pts.append((float(p.get("x", 0.5)), float(p.get("y", 0.5))))

    samples: list[tuple[float, float]] = []
    n_sub = 48
    if mtype == "quadratic_bezier" and len(pts) >= 3:
        p0, p1, p2 = pts[0], pts[1], pts[2]
        for i in range(n_sub + 1):
            t = i / n_sub
            u = 1.0 - t
            samples.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    elif mtype == "cubic_bezier" and len(pts) >= 4:
        p0, p1, p2, p3 = pts[0], pts[1], pts[2], pts[3]
        for i in range(n_sub + 1):
            t = i / n_sub
            u = 1.0 - t
            samples.append((
                u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
                u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
            ))
    elif mtype == "svg_path" and spec.get("svg_path"):
        import re
        tokens = re.findall(r"[MLQCZmlqcz]|[-+]?\d*\.?\d+", str(spec["svg_path"]))
        idx, cx, cy, cmd = 0, 0.0, 0.0, "M"
        while idx < len(tokens):
            if tokens[idx].isalpha():
                cmd = tokens[idx]
                idx += 1
                continue
            if cmd in ("M", "L") and idx + 1 < len(tokens):
                cx, cy = float(tokens[idx]), float(tokens[idx + 1])
                samples.append((cx, cy))
                idx += 2
            elif cmd == "Q" and idx + 3 < len(tokens):
                qx, qy, x2, y2 = float(tokens[idx]), float(tokens[idx + 1]), float(tokens[idx + 2]), float(tokens[idx + 3])
                p0 = (cx, cy)
                for i in range(1, n_sub + 1):
                    t = i / n_sub
                    u = 1.0 - t
                    samples.append((u * u * p0[0] + 2 * u * t * qx + t * t * x2, u * u * p0[1] + 2 * u * t * qy + t * t * y2))
                cx, cy = x2, y2
                idx += 4
            elif cmd == "C" and idx + 5 < len(tokens):
                x1, y1, x2, y2, x3, y3 = (float(tokens[idx + k]) for k in range(6))
                p0 = (cx, cy)
                for i in range(1, n_sub + 1):
                    t = i / n_sub
                    u = 1.0 - t
                    samples.append((
                        u**3 * p0[0] + 3 * u**2 * t * x1 + 3 * u * t**2 * x2 + t**3 * x3,
                        u**3 * p0[1] + 3 * u**2 * t * y1 + 3 * u * t**2 * y2 + t**3 * y3,
                    ))
                cx, cy = x3, y3
                idx += 6
            else:
                idx += 1
    else:
        for i in range(max(0, len(pts) - 1)):
            p0, p1 = pts[i], pts[i + 1]
            for j in range(n_sub + (1 if i == len(pts) - 2 else 0)):
                t = j / n_sub
                samples.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))

    if not samples:
        samples = [(0.5, 0.5), (0.5, 0.5)]
    cum = [0.0]
    for i in range(1, len(samples)):
        cum.append(cum[-1] + math.hypot(samples[i][0] - samples[i - 1][0], samples[i][1] - samples[i - 1][1]))
    return samples, cum


def evaluate_motion_path_spec(
    spec: dict[str, Any],
    local_t: float,
    scene_duration: float,
) -> tuple[float, float, float, float, float]:
    """Đánh giá motion_path chuẩn hóa (x, y, dist_norm, dx_norm, angle_deg) với tốc độ đều dọc đường cong."""
    samples, cum = _sample_motion_lut(spec)
    total_len = cum[-1]
    start_t = float(spec.get("start_t", spec.get("time_offset", 0.0)))
    dur = float(spec.get("duration", max(0.01, scene_duration - start_t)))
    if "end_t" in spec:
        dur = max(0.01, float(spec["end_t"]) - start_t)
    elapsed = max(0.0, local_t - start_t)
    raw_u = elapsed / max(1e-4, dur)
    if bool(spec.get("loop", False)):
        raw_u = raw_u % 1.0
    else:
        raw_u = max(0.0, min(1.0, raw_u))
    if bool(spec.get("reverse", False)):
        raw_u = 1.0 - raw_u
    u = apply_easing(raw_u, str(spec.get("easing", "linear")))

    target_d = u * total_len
    idx = 0
    while idx < len(cum) - 2 and cum[idx + 1] < target_d:
        idx += 1
    seg_d = max(1e-6, cum[idx + 1] - cum[idx])
    frac = max(0.0, min(1.0, (target_d - cum[idx]) / seg_d))
    p0, p1 = samples[idx], samples[min(len(samples) - 1, idx + 1)]
    x = p0[0] + (p1[0] - p0[0]) * frac
    y = p0[1] + (p1[1] - p0[1]) * frac
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ang_deg = math.degrees(math.atan2(dy, dx)) if (abs(dx) > 1e-6 or abs(dy) > 1e-6) else 0.0
    return (x, y, target_d, dx, ang_deg)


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
        if prop == "pose":
            p_res = evaluate_pose_track(tr, local_t, global_t)
            if p_res is not None:
                entry = state.setdefault(tid, {})
                entry["pose"] = p_res[1]
                entry["_prev_pose"] = p_res[0]
                entry["_pose_blend"] = p_res[2]
            continue
        val = evaluate_track(tr, local_t, global_t)
        if val is not None:
            state.setdefault(tid, {})[prop] = val
    return state

