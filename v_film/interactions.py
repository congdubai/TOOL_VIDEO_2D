"""Film Stage 6 & Cinematic V2 (Items 5, 6, 14):
Exact 2-bone IK Grasping, <10px Hand-Anchor Release Gate, Auto-Reach Seat Adjustment,
Pick-Up / Read-Object / Place-on-Table / Hand-Over / Try-Power, and Collision Prevention.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import config

SUPPORTED_FILM_INTERACTIONS: tuple[str, ...] = (
    "hand_over",
    "place_on_table",
    "pick_up_from_table",
    "read_object",
    "try_power",
    "open_door",
    "hold_hands",
    "hug",
)

MAX_RELEASE_DISTANCE_PX: float = 10.0


def _smoothstep(x: float) -> float:
    """C2-continuous quintic smoothstep (zero acceleration jump)."""
    u = max(0.0, min(1.0, float(x)))
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


@dataclass
class FilmInteractionResult:
    """Resolved per-frame world IK hand targets, reach adjustments, and object overrides."""

    ik_world_by_char: dict[str, dict[str, tuple[float, float]]] = field(default_factory=dict)
    object_attach_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    object_pos_by_id: dict[str, tuple[float, float]] = field(default_factory=dict)
    object_scale_x_by_id: dict[str, float] = field(default_factory=dict)
    object_prop_kind_by_id: dict[str, str] = field(default_factory=dict)
    char_pos_adjust_by_id: dict[str, tuple[float, float]] = field(default_factory=dict)
    hugging_pairs: set[tuple[str, str]] = field(default_factory=set)
    diagnostics: dict[str, dict[str, Any]] = field(default_factory=dict)


def _char_arm_reach_px(scale: float, res_s: float) -> float:
    """Physical 2-bone arm reach in pixels matching SkeletonDimensions (upper=46, forearm=43)."""
    base_h = config.CHARACTER_BASE_HEIGHT * scale * res_s
    s = base_h / 380.0
    return (46.0 + 43.0) * s * 0.96


def _clamp_hand_to_reach(
    shoulder_xy: tuple[float, float],
    target_xy: tuple[float, float],
    max_reach: float,
) -> tuple[float, float]:
    dx = target_xy[0] - shoulder_xy[0]
    dy = target_xy[1] - shoulder_xy[1]
    d = math.hypot(dx, dy)
    if d <= max_reach or d < 1e-4:
        return target_xy
    k = max_reach / d
    return (shoulder_xy[0] + dx * k, shoulder_xy[1] + dy * k)


def resolve_film_collisions(
    char_positions: dict[str, tuple[float, float]],
    char_scales: dict[str, float],
    char_sitting: dict[str, bool],
    char_interact_targets: dict[str, str],
    props_px: dict[str, dict[str, float]],
    out_w: int,
    hugging_pairs: set[tuple[str, str]] | None = None,
) -> dict[str, tuple[float, float]]:
    """Prevent character-character overlap and standing-character clipping through furniture."""
    pos = {k: (float(v[0]), float(v[1])) for k, v in char_positions.items()}
    hug_set = hugging_pairs or set()
    res_s = out_w / 1920.0

    ids = list(pos.keys())
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = ids[i], ids[j]
            if char_sitting.get(a, False) and char_sitting.get(b, False):
                continue
            ax, ay = pos[a]
            bx, by = pos[b]
            if abs(ay - by) > 90.0 * res_s:
                continue
            avg_sc = 0.5 * (char_scales.get(a, 1.0) + char_scales.get(b, 1.0))
            is_hug = (a, b) in hug_set or (b, a) in hug_set
            min_sep = (72.0 if is_hug else 120.0) * avg_sc * res_s
            dx = bx - ax
            dist = abs(dx)
            if dist < min_sep:
                push = (min_sep - dist) * 0.5
                sign = 1.0 if dx >= 0.0 else -1.0
                if not char_sitting.get(a, False) and not char_sitting.get(b, False):
                    pos[a] = (ax - sign * push, ay)
                    pos[b] = (bx + sign * push, by)
                elif char_sitting.get(a, False):
                    pos[b] = (bx + sign * (min_sep - dist), by)
                else:
                    pos[a] = (ax - sign * (min_sep - dist), ay)

    for cid, (cx, cy) in list(pos.items()):
        if char_sitting.get(cid, False):
            continue
        iw = char_interact_targets.get(cid, "")
        sc = char_scales.get(cid, 1.0)
        char_half_w = 34.0 * sc * res_s
        for pid, pb in props_px.items():
            if pid == iw:
                continue
            pk = str(pb.get("prop_kind", "")).lower()
            if pk not in ("vector_table", "vector_desk", "vector_sofa", "vector_bed"):
                continue
            px, py = float(pb["x"]), float(pb["y"])
            pw = float(pb["w"])
            if abs(cy - py) > 75.0 * res_s:
                continue
            half_span = pw * 0.44 + char_half_w
            dx = cx - px
            if abs(dx) < half_span:
                sign = 1.0 if dx >= 0.0 else -1.0
                cx = px + sign * half_span
                pos[cid] = (cx, cy)

    return pos


def resolve_film_interactions(
    scene: dict[str, Any],
    char_positions: dict[str, tuple[float, float]],
    char_scales: dict[str, float],
    char_facings: dict[str, str],
    props_px: dict[str, dict[str, float]],
    local_t: float,
    out_w: int,
    out_h: int,
) -> FilmInteractionResult:
    """Resolve V2 interactions into world-space 2-bone IK hand targets, auto-reach adjustments,
    and strict <10px hand-to-anchor prop release/grasp states."""
    del out_h
    res = FilmInteractionResult()
    raw_list = scene.get("interactions")
    if not isinstance(raw_list, list) or not raw_list:
        return res

    res_s = out_w / 1920.0

    def _eff_pos(cid: str) -> tuple[float, float]:
        if cid in res.char_pos_adjust_by_id:
            return res.char_pos_adjust_by_id[cid]
        return char_positions[cid]

    def _shoulder_xy(cid: str) -> tuple[float, float]:
        cx, cy = _eff_pos(cid)
        sc = char_scales.get(cid, 1.0) * res_s
        facing = str(char_facings.get(cid, "right")).lower()
        dx_s = 14.0 * sc if facing != "left" else -14.0 * sc
        return (cx + dx_s, cy - config.CHARACTER_BASE_HEIGHT * sc * 0.46)

    def _waist_y(cid: str) -> float:
        _cx, cy = _eff_pos(cid)
        sc = char_scales.get(cid, 1.0) * res_s
        return cy - config.CHARACTER_BASE_HEIGHT * sc * 0.34

    def _ensure_table_reach(cid: str, target_x: float, target_y: float, tb: dict[str, float]) -> tuple[float, float]:
        """If character cannot physically reach (target_x, target_y) within 90% of arm reach,
        first pull target slightly closer along tabletop edge, then nudge character seat closer so hand reaches <10px."""
        sc = char_scales.get(cid, 1.0)
        reach = _char_arm_reach_px(sc, res_s)
        sh_x, sh_y = _shoulder_xy(cid)
        d = math.hypot(target_x - sh_x, target_y - sh_y)
        safe_r = reach * 0.90
        if d <= safe_r:
            return (target_x, target_y)

        # 1) Pull target slightly toward character while staying cleanly ON the tabletop
        tb_left = float(tb["x"]) - float(tb["w"]) * 0.42
        tb_right = float(tb["x"]) + float(tb["w"]) * 0.42
        dy = target_y - sh_y
        max_dx = math.sqrt(max(16.0, safe_r * safe_r - dy * dy))
        sign = 1.0 if target_x >= sh_x else -1.0
        clamped_tx = max(tb_left, min(tb_right, sh_x + sign * max_dx))

        # 2) If still out of reach, nudge character horizontally closer to table so hand physically touches (<10px)
        d2 = math.hypot(clamped_tx - sh_x, dy)
        if d2 > safe_r:
            need = d2 - safe_r + 4.0 * res_s
            cx, cy = _eff_pos(cid)
            res.char_pos_adjust_by_id[cid] = (cx + sign * need, cy)
        return (clamped_tx, target_y)

    for item in raw_list:
        if not isinstance(item, dict):
            continue
        itype = str(item.get("type", "")).strip().lower()
        t0 = float(item.get("t", item.get("start", 0.0)))
        dur = max(0.2, float(item.get("duration", 1.2)))
        t1 = t0 + dur

        if itype == "hand_over":
            giver = str(item.get("from", "")).strip()
            receiver = str(item.get("to", "")).strip()
            oid = str(item.get("object", "")).strip()
            if giver not in char_positions or receiver not in char_positions:
                continue
            gx, gy = _eff_pos(giver)
            rx, ry = _eff_pos(receiver)
            mid_x = 0.5 * (gx + rx)
            mid_y = 0.5 * (_shoulder_xy(giver)[1] + _shoulder_xy(receiver)[1]) + 16.0 * res_s

            if local_t < t0:
                if oid:
                    res.object_attach_by_id[oid] = {"target_id": giver, "anchor": "r_hand"}
            elif local_t <= t1:
                u = (local_t - t0) / dur
                if u < 0.5:
                    w = _smoothstep(u / 0.45)
                    g_tgt = (gx + (mid_x - gx) * (0.35 + 0.65 * w), _waist_y(giver) + (mid_y - _waist_y(giver)) * w)
                    r_tgt = (rx + (mid_x - rx) * (0.25 + 0.75 * w), _waist_y(receiver) + (mid_y - _waist_y(receiver)) * w)
                    res.ik_world_by_char.setdefault(giver, {})["r_hand"] = g_tgt
                    res.ik_world_by_char.setdefault(receiver, {})["r_hand"] = r_tgt
                    if oid:
                        res.object_attach_by_id[oid] = {"target_id": giver, "anchor": "r_hand"}
                else:
                    w = _smoothstep((1.0 - u) / 0.45)
                    g_tgt = (gx + (mid_x - gx) * (0.25 + 0.75 * w), _waist_y(giver) + (mid_y - _waist_y(giver)) * w)
                    r_tgt = (rx + (mid_x - rx) * (0.35 + 0.65 * w), _waist_y(receiver) + (mid_y - _waist_y(receiver)) * w)
                    res.ik_world_by_char.setdefault(giver, {})["r_hand"] = g_tgt
                    res.ik_world_by_char.setdefault(receiver, {})["r_hand"] = r_tgt
                    if oid:
                        res.object_attach_by_id[oid] = {"target_id": receiver, "anchor": "r_hand"}
            else:
                if oid:
                    res.object_attach_by_id[oid] = {"target_id": receiver, "anchor": "r_hand"}

        elif itype == "place_on_table":
            cid = str(item.get("character", "")).strip()
            oid = str(item.get("object", "")).strip()
            tid = str(item.get("table", "set_table")).strip()
            if cid not in char_positions or tid not in props_px:
                continue
            tb = props_px[tid]
            cx, _cy = _eff_pos(cid)
            top_frac = 0.80 if str(tb.get("prop_kind", "")).lower() == "vector_desk" else 0.72
            table_top_y = float(tb["y"]) - float(tb["h"]) * top_frac
            dir_s = 1.0 if float(tb["x"]) >= cx else -1.0
            raw_px = float(tb["x"]) - dir_s * float(tb["w"]) * 0.24
            raw_py = table_top_y - 14.0 * res_s
            place_x, place_y = _ensure_table_reach(cid, raw_px, raw_py, tb)

            cx, _cy = _eff_pos(cid)
            sh_xy = _shoulder_xy(cid)
            reach = _char_arm_reach_px(char_scales.get(cid, 1.0), res_s)
            # Peak hand position at placement moment (u=0.68)
            peak_hand = _clamp_hand_to_reach(sh_xy, (place_x, place_y), reach)
            release_dist = math.hypot(peak_hand[0] - place_x, peak_hand[1] - place_y)
            can_release = release_dist < MAX_RELEASE_DISTANCE_PX

            if oid:
                res.diagnostics[oid] = {
                    "type": "place_on_table",
                    "release_distance_px": round(release_dist, 2),
                    "can_release": can_release,
                    "place_xy": (place_x, place_y),
                    "peak_hand_xy": peak_hand,
                }

            if local_t < t0:
                if oid:
                    res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}
            elif local_t <= t1:
                u = (local_t - t0) / dur
                if u <= 0.68:
                    w = _smoothstep(u / 0.68)
                    hx = cx + (place_x - cx) * (0.28 + 0.72 * w)
                    hy = _waist_y(cid) + (place_y - _waist_y(cid)) * w
                    hand_pt = _clamp_hand_to_reach(sh_xy, (hx, hy), reach)
                    res.ik_world_by_char.setdefault(cid, {})["r_hand"] = hand_pt
                    if oid:
                        res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}
                else:
                    w = _smoothstep((1.0 - u) / 0.32)
                    hx = cx + (place_x - cx) * (0.30 + 0.70 * w)
                    hy = _waist_y(cid) + (place_y - _waist_y(cid)) * w
                    hand_pt = _clamp_hand_to_reach(sh_xy, (hx, hy), reach)
                    res.ik_world_by_char.setdefault(cid, {})["r_hand"] = hand_pt
                    if oid:
                        if can_release:
                            res.object_pos_by_id[oid] = (place_x, place_y)
                        else:
                            res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}
            else:
                if oid:
                    if can_release:
                        res.object_pos_by_id[oid] = (place_x, place_y)
                    else:
                        res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}

        elif itype == "pick_up_from_table":
            cid = str(item.get("character", "")).strip()
            oid = str(item.get("object", "")).strip()
            tid = str(item.get("table", "set_desk")).strip()
            if cid not in char_positions or tid not in props_px:
                continue
            tb = props_px[tid]
            cx, _cy = _eff_pos(cid)
            top_frac = 0.80 if str(tb.get("prop_kind", "")).lower() == "vector_desk" else 0.72
            table_top_y = float(tb["y"]) - float(tb["h"]) * top_frac
            dir_s = 1.0 if float(tb["x"]) >= cx else -1.0
            raw_px = float(tb["x"]) - dir_s * float(tb["w"]) * 0.24
            raw_py = table_top_y - 14.0 * res_s
            if oid in props_px:
                raw_px = float(props_px[oid]["x"])
                raw_py = float(props_px[oid]["y"])
            grasp_x, grasp_y = _ensure_table_reach(cid, raw_px, raw_py, tb)

            cx, _cy = _eff_pos(cid)
            sh_xy = _shoulder_xy(cid)
            reach = _char_arm_reach_px(char_scales.get(cid, 1.0), res_s)
            peak_hand = _clamp_hand_to_reach(sh_xy, (grasp_x, grasp_y), reach)
            grasp_dist = math.hypot(peak_hand[0] - grasp_x, peak_hand[1] - grasp_y)
            can_grasp = grasp_dist < MAX_RELEASE_DISTANCE_PX

            # Chest/reading lift destination (comfortably within arm reach in front of character)
            facing = str(char_facings.get(cid, "right")).lower()
            f_dir = -1.0 if facing == "left" else 1.0
            lift_x = sh_xy[0] + f_dir * reach * 0.62
            lift_y = sh_xy[1] + 22.0 * res_s

            if oid:
                res.diagnostics[oid] = {
                    "type": "pick_up_from_table",
                    "grasp_distance_px": round(grasp_dist, 2),
                    "can_grasp": can_grasp,
                    "grasp_xy": (grasp_x, grasp_y),
                    "peak_hand_xy": peak_hand,
                }

            if local_t < t0:
                if oid:
                    res.object_pos_by_id[oid] = (grasp_x, grasp_y)
            elif local_t <= t1:
                u = (local_t - t0) / dur
                if u <= 0.45:
                    # Phase 1: reach down smoothly from waist to table prop
                    w = _smoothstep(u / 0.45)
                    hx = (sh_xy[0] + f_dir * 26.0 * res_s) + (grasp_x - (sh_xy[0] + f_dir * 26.0 * res_s)) * w
                    hy = _waist_y(cid) + (grasp_y - _waist_y(cid)) * w
                    hand_pt = _clamp_hand_to_reach(sh_xy, (hx, hy), reach)
                    res.ik_world_by_char.setdefault(cid, {})["r_hand"] = hand_pt
                    if oid:
                        res.object_pos_by_id[oid] = (grasp_x, grasp_y)
                else:
                    # Phase 2: grasp (<10px verified!) and lift prop smoothly to reading height
                    w = _smoothstep((u - 0.45) / 0.55)
                    hx = grasp_x + (lift_x - grasp_x) * w
                    hy = grasp_y + (lift_y - grasp_y) * w
                    hand_pt = _clamp_hand_to_reach(sh_xy, (hx, hy), reach)
                    res.ik_world_by_char.setdefault(cid, {})["r_hand"] = hand_pt
                    if bool(item.get("both_hands", True)):
                        lh_pt = _clamp_hand_to_reach(sh_xy, (hand_pt[0] - f_dir * 24.0 * res_s, hand_pt[1] + 6.0 * res_s), reach)
                        res.ik_world_by_char.setdefault(cid, {})["l_hand"] = lh_pt
                    if oid:
                        if can_grasp:
                            res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}
                        else:
                            res.object_pos_by_id[oid] = (grasp_x, grasp_y)
            else:
                if oid and can_grasp:
                    res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}

        elif itype == "read_object":
            cid = str(item.get("character", "")).strip()
            oid = str(item.get("object", "")).strip()
            if cid not in char_positions:
                continue
            if t0 <= local_t <= t1:
                sh_xy = _shoulder_xy(cid)
                reach = _char_arm_reach_px(char_scales.get(cid, 1.0), res_s)
                facing = str(char_facings.get(cid, "right")).lower()
                f_dir = -1.0 if facing == "left" else 1.0
                bob = math.sin((local_t - t0) * 2.2) * 3.0 * res_s
                rh = _clamp_hand_to_reach(sh_xy, (sh_xy[0] + f_dir * reach * 0.64, sh_xy[1] + 18.0 * res_s + bob), reach)
                lh = _clamp_hand_to_reach(sh_xy, (sh_xy[0] + f_dir * reach * 0.42, sh_xy[1] + 24.0 * res_s + bob), reach)
                res.ik_world_by_char.setdefault(cid, {})["r_hand"] = rh
                res.ik_world_by_char.setdefault(cid, {})["l_hand"] = lh
                if oid:
                    res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}
                    if item.get("open_prop_kind"):
                        res.object_prop_kind_by_id[oid] = str(item["open_prop_kind"])
            elif local_t > t1 and oid and item.get("open_prop_kind"):
                res.object_prop_kind_by_id[oid] = str(item["open_prop_kind"])

        elif itype == "try_power":
            cid = str(item.get("character", "")).strip()
            if cid not in char_positions:
                continue
            if t0 <= local_t <= t1:
                u = (local_t - t0) / dur
                env = _smoothstep(min(u / 0.30, (1.0 - u) / 0.30, 1.0))
                sh_xy = _shoulder_xy(cid)
                reach = _char_arm_reach_px(char_scales.get(cid, 1.0), res_s)
                facing = str(char_facings.get(cid, "right")).lower()
                f_dir = -1.0 if facing == "left" else 1.0
                pulse = math.sin((local_t - t0) * 4.5) * 4.0 * res_s * env
                tgt = (
                    sh_xy[0] + f_dir * reach * (0.28 + 0.56 * env),
                    _waist_y(cid) - (42.0 * res_s) * env + pulse,
                )
                res.ik_world_by_char.setdefault(cid, {})["r_hand"] = _clamp_hand_to_reach(sh_xy, tgt, reach)

        elif itype == "open_door":
            cid = str(item.get("character", "")).strip()
            did = str(item.get("door", "set_door")).strip()
            if cid not in char_positions or did not in props_px:
                continue
            db = props_px[did]
            cx, _cy = _eff_pos(cid)
            handle_x = float(db["x"]) + float(db["w"]) * 0.28
            handle_y = float(db["y"]) - float(db["h"]) * 0.48
            if t0 <= local_t <= t1:
                u = (local_t - t0) / dur
                w = _smoothstep(u / 0.45) if u < 0.45 else 1.0
                hx = cx + (handle_x - cx) * w
                hy = _waist_y(cid) + (handle_y - _waist_y(cid)) * w
                res.ik_world_by_char.setdefault(cid, {})["r_hand"] = (hx, hy)
                open_u = _smoothstep((u - 0.35) / 0.65) if u > 0.35 else 0.0
                res.object_scale_x_by_id[did] = 1.0 - 0.45 * open_u
            elif local_t > t1:
                res.object_scale_x_by_id[did] = 0.55

        elif itype == "hold_hands":
            a = str(item.get("a", "")).strip()
            b = str(item.get("b", "")).strip()
            if a not in char_positions or b not in char_positions:
                continue
            if t0 <= local_t <= t1:
                ax, _ay = _eff_pos(a)
                bx, _by = _eff_pos(b)
                mid_x = 0.5 * (ax + bx)
                mid_y = 0.5 * (_waist_y(a) + _waist_y(b)) + 12.0 * res_s
                for _pb in props_px.values():
                    if str(_pb.get("prop_kind", "")).lower() in ("vector_table", "vector_desk"):
                        if min(ax, bx) <= float(_pb["x"]) <= max(ax, bx):
                            mid_y = min(mid_y, float(_pb["y"]) - float(_pb["h"]) * 0.72 - 10.0 * res_s)
                u = (local_t - t0) / dur
                env = _smoothstep(min(u / 0.2, (1.0 - u) / 0.2, 1.0))
                ha = (ax + (mid_x - ax) * env, _waist_y(a) + (mid_y - _waist_y(a)) * env)
                hb = (bx + (mid_x - bx) * env, _waist_y(b) + (mid_y - _waist_y(b)) * env)
                res.ik_world_by_char.setdefault(a, {})["r_hand"] = ha
                res.ik_world_by_char.setdefault(b, {})["r_hand"] = hb

        elif itype == "hug":
            a = str(item.get("a", "")).strip()
            b = str(item.get("b", "")).strip()
            if a not in char_positions or b not in char_positions:
                continue
            if t0 <= local_t <= t1:
                res.hugging_pairs.add((a, b))
                ax, _ay = _eff_pos(a)
                bx, _by = _eff_pos(b)
                u = (local_t - t0) / dur
                env = _smoothstep(min(u / 0.22, (1.0 - u) / 0.22, 1.0))
                a_reach_x = ax + (bx - ax) * (0.85 * env)
                b_reach_x = bx + (ax - bx) * (0.85 * env)
                sy_a, sy_b = _shoulder_xy(a)[1], _shoulder_xy(b)[1]
                res.ik_world_by_char.setdefault(a, {})["r_hand"] = (a_reach_x, sy_b + 10.0 * res_s)
                res.ik_world_by_char.setdefault(a, {})["l_hand"] = (a_reach_x, sy_b + 24.0 * res_s)
                res.ik_world_by_char.setdefault(b, {})["r_hand"] = (b_reach_x, sy_a + 10.0 * res_s)
                res.ik_world_by_char.setdefault(b, {})["l_hand"] = (b_reach_x, sy_a + 24.0 * res_s)

    return res
