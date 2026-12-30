"""Film Stage 6: 2-bone IK Grasping, Handoff, Door Opening, Hug, Hold Hands & Collision Prevention."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import config

SUPPORTED_FILM_INTERACTIONS: tuple[str, ...] = (
    "hand_over",
    "place_on_table",
    "open_door",
    "hold_hands",
    "hug",
)


def _smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


@dataclass
class FilmInteractionResult:
    """Resolved per-frame world IK hand targets and object overrides."""

    ik_world_by_char: dict[str, dict[str, tuple[float, float]]] = field(default_factory=dict)
    object_attach_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    object_pos_by_id: dict[str, tuple[float, float]] = field(default_factory=dict)
    object_scale_x_by_id: dict[str, float] = field(default_factory=dict)
    hugging_pairs: set[tuple[str, str]] = field(default_factory=set)


def resolve_film_collisions(
    char_positions: dict[str, tuple[float, float]],
    char_scales: dict[str, float],
    char_sitting: dict[str, bool],
    char_interact_targets: dict[str, str],
    props_px: dict[str, dict[str, float]],
    out_w: int,
    hugging_pairs: set[tuple[str, str]] | None = None,
) -> dict[str, tuple[float, float]]:
    """Prevent character-character overlap and standing-character clipping through furniture.

    Returns adjusted copy of `char_positions` (pixel coords).
    """
    pos = {k: (float(v[0]), float(v[1])) for k, v in char_positions.items()}
    hug_set = hugging_pairs or set()
    res_s = out_w / 1920.0

    # 1. Character-character minimum horizontal separation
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

    # 2. Standing character vs solid furniture (table/desk/sofa/bed) horizontal non-clipping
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
    """Resolve GĐ6 interactions into world-space 2-bone IK hand targets and object attachments."""
    del out_h
    res = FilmInteractionResult()
    raw_list = scene.get("interactions")
    if not isinstance(raw_list, list) or not raw_list:
        return res

    res_s = out_w / 1920.0

    def _shoulder_y(cid: str) -> float:
        _cx, cy = char_positions[cid]
        sc = char_scales.get(cid, 1.0) * res_s
        return cy - config.CHARACTER_BASE_HEIGHT * sc * 0.48

    def _waist_y(cid: str) -> float:
        _cx, cy = char_positions[cid]
        sc = char_scales.get(cid, 1.0) * res_s
        return cy - config.CHARACTER_BASE_HEIGHT * sc * 0.34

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
            gx, gy = char_positions[giver]
            rx, ry = char_positions[receiver]
            mid_x = 0.5 * (gx + rx)
            mid_y = 0.5 * (_shoulder_y(giver) + _shoulder_y(receiver)) + 16.0 * res_s

            if local_t < t0:
                if oid:
                    res.object_attach_by_id[oid] = {"target_id": giver, "anchor": "r_hand"}
            elif local_t <= t1:
                u = (local_t - t0) / dur
                if u < 0.5:
                    w = _smoothstep(u / 0.45)
                    g_tgt = (
                        gx + (mid_x - gx) * (0.35 + 0.65 * w),
                        _waist_y(giver) + (mid_y - _waist_y(giver)) * w,
                    )
                    r_tgt = (
                        rx + (mid_x - rx) * (0.25 + 0.75 * w),
                        _waist_y(receiver) + (mid_y - _waist_y(receiver)) * w,
                    )
                    res.ik_world_by_char.setdefault(giver, {})["r_hand"] = g_tgt
                    res.ik_world_by_char.setdefault(receiver, {})["r_hand"] = r_tgt
                    if oid:
                        res.object_attach_by_id[oid] = {"target_id": giver, "anchor": "r_hand"}
                else:
                    w = _smoothstep((1.0 - u) / 0.45)
                    g_tgt = (
                        gx + (mid_x - gx) * (0.25 + 0.75 * w),
                        _waist_y(giver) + (mid_y - _waist_y(giver)) * w,
                    )
                    r_tgt = (
                        rx + (mid_x - rx) * (0.35 + 0.65 * w),
                        _waist_y(receiver) + (mid_y - _waist_y(receiver)) * w,
                    )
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
            cx, _cy = char_positions[cid]
            table_top_y = float(tb["y"]) - float(tb["h"]) * 0.72
            # Target spot on table near character's side (resting cleanly ON TOP of tabletop)
            dir_s = 1.0 if float(tb["x"]) >= cx else -1.0
            place_x = float(tb["x"]) - dir_s * float(tb["w"]) * 0.16
            place_y = table_top_y - 16.0 * res_s

            if local_t < t0:
                if oid:
                    res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}
            elif local_t <= t1:
                u = (local_t - t0) / dur
                if u <= 0.70:
                    w = _smoothstep(u / 0.70)
                    hx = cx + (place_x - cx) * (0.30 + 0.70 * w)
                    hy = _waist_y(cid) + (place_y - _waist_y(cid)) * w
                    res.ik_world_by_char.setdefault(cid, {})["r_hand"] = (hx, hy)
                    if oid:
                        res.object_attach_by_id[oid] = {"target_id": cid, "anchor": "r_hand"}
                else:
                    w = _smoothstep((1.0 - u) / 0.30)
                    hx = cx + (place_x - cx) * (0.35 + 0.65 * w)
                    hy = _waist_y(cid) + (place_y - _waist_y(cid)) * w
                    res.ik_world_by_char.setdefault(cid, {})["r_hand"] = (hx, hy)
                    if oid:
                        res.object_pos_by_id[oid] = (place_x, place_y)
            else:
                if oid:
                    res.object_pos_by_id[oid] = (place_x, place_y)

        elif itype == "open_door":
            cid = str(item.get("character", "")).strip()
            did = str(item.get("door", "set_door")).strip()
            if cid not in char_positions or did not in props_px:
                continue
            db = props_px[did]
            cx, _cy = char_positions[cid]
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
                ax, _ay = char_positions[a]
                bx, _by = char_positions[b]
                mid_x = 0.5 * (ax + bx)
                mid_y = 0.5 * (_waist_y(a) + _waist_y(b)) + 12.0 * res_s
                # If a table sits between A and B, lift meeting hands cleanly above the tabletop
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
                ax, _ay = char_positions[a]
                bx, _by = char_positions[b]
                u = (local_t - t0) / dur
                env = _smoothstep(min(u / 0.22, (1.0 - u) / 0.22, 1.0))
                a_reach_x = ax + (bx - ax) * (0.85 * env)
                b_reach_x = bx + (ax - bx) * (0.85 * env)
                sy_a, sy_b = _shoulder_y(a), _shoulder_y(b)
                res.ik_world_by_char.setdefault(a, {})["r_hand"] = (a_reach_x, sy_b + 10.0 * res_s)
                res.ik_world_by_char.setdefault(a, {})["l_hand"] = (a_reach_x, sy_b + 24.0 * res_s)
                res.ik_world_by_char.setdefault(b, {})["r_hand"] = (b_reach_x, sy_a + 10.0 * res_s)
                res.ik_world_by_char.setdefault(b, {})["l_hand"] = (b_reach_x, sy_a + 24.0 * res_s)

    return res

