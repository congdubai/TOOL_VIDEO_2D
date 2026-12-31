"""Cinematic Film Camera & Framing Engine (GĐ4):
- 6 shot types: wide, medium, close_up, over_shoulder, two_shot, insert
- Automatic face/object tracking (no manual coordinates needed)
- Headroom guarantee (never cuts off head/hair) & subtitle safety (bottom subtitles never cover face)
- 180-degree axis preservation (left character stays on left across cuts, look-room rule-of-thirds)."""

from __future__ import annotations

from copy import deepcopy
import math
from typing import Any

SUPPORTED_FILM_SHOTS: tuple[str, ...] = (
    "wide",
    "medium",
    "close_up",
    "over_shoulder",
    "two_shot",
    "insert",
    "pov",
    "reaction",
    "prop_closeup",
)


def prepare_cinematic_shot_scene(scene: dict[str, Any]) -> dict[str, Any]:
    """Transform scene staging for true distinct cinematic angles (OTS, POV, Reaction, Prop Close-up)
    instead of merely cropping a wide shot. Non-destructive: returns a new dict only when needed."""
    shot_cfg = scene.get("shot")
    if not isinstance(shot_cfg, dict):
        return scene
    shot_type = str(shot_cfg.get("type", "")).strip().lower()
    if shot_type not in ("pov", "reaction", "prop_closeup", "insert"):
        return scene
    # Skip 3D scenes (3D uses real perspective camera_3d)
    if str(scene.get("space", "2d")).strip().lower() == "3d":
        return scene

    out = deepcopy(scene)
    chars = out.get("characters") or []
    c25 = dict(out.get("cinematic_25d") or {})

    if shot_type == "pov":
        # First-person POV: remove viewer ('from') character; target looks directly at camera!
        viewer_id = str(shot_cfg.get("from") or "").strip()
        target_id = str(shot_cfg.get("target") or "").strip()
        if viewer_id:
            out["characters"] = [
                c for c in chars if str(c.get("instance_id") or c.get("id") or "") != viewer_id
            ]
        for c in out.get("characters") or []:
            cid = str(c.get("instance_id") or c.get("id") or "")
            if target_id and cid == target_id and not c.get("look_at"):
                c["look_at"] = "camera"
        if c25:
            c25["bg_blur"] = max(float(c25.get("bg_blur", 0.0)), 8.0)
            out["cinematic_25d"] = c25

    elif shot_type == "reaction":
        if c25:
            c25["bg_blur"] = max(float(c25.get("bg_blur", 0.0)), 8.5)
            out["cinematic_25d"] = c25

    elif shot_type in ("insert", "prop_closeup"):
        if c25:
            c25["bg_blur"] = max(float(c25.get("bg_blur", 0.0)), 9.0)
            out["cinematic_25d"] = c25

    return out


def _clamp_box_keep_aspect(
    cx: float,
    cy: float,
    zoom: float,
    out_w: int,
    out_h: int,
) -> tuple[float, float, float, float]:
    """Build a 16:9-preserving crop box (x0, y0, x1, y1) clamped inside [0, out_w] x [0, out_h]."""
    z = max(1.0, min(3.8, float(zoom)))
    cw = float(out_w) / z
    ch = float(out_h) / z
    x0 = cx - cw * 0.5
    y0 = cy - ch * 0.5
    if x0 < 0.0:
        x0 = 0.0
    elif x0 + cw > out_w:
        x0 = float(out_w) - cw
    if y0 < 0.0:
        y0 = 0.0
    elif y0 + ch > out_h:
        y0 = float(out_h) - ch
    return (x0, y0, x0 + cw, y0 + ch)


def _enforce_head_and_subtitle_safety(
    y0: float,
    ch: float,
    head_y: float,
    head_r: float,
    out_h: int,
) -> float:
    """Adjust crop top y0 so head top has >=8% headroom and chin stays strictly above 78% (subtitle zone)."""
    # 1. Headroom: top of hair (head_y - head_r * 1.35) must be >= y0 + 0.08 * ch
    top_hair = head_y - head_r * 1.35
    max_y0_for_head = top_hair - 0.08 * ch
    if y0 > max_y0_for_head:
        y0 = max_y0_for_head

    # 2. Subtitle safety: chin (head_y + head_r * 0.95) must be <= y0 + 0.78 * ch
    chin_y = head_y + head_r * 0.95
    min_y0_for_sub = chin_y - 0.78 * ch
    if y0 < min_y0_for_sub:
        # Only push down as long as we don't chop the top of the head!
        y0 = min(min_y0_for_sub, max_y0_for_head)

    if y0 < 0.0:
        y0 = 0.0
    elif y0 + ch > out_h:
        y0 = float(out_h) - ch
    return y0


def compute_film_shot_box(
    shot_cfg: dict[str, Any] | str | None,
    *,
    char_anchors: dict[str, dict[str, tuple[float, float]]],
    char_centers: dict[str, tuple[float, float]],
    obj_centers: dict[str, tuple[float, float]],
    out_w: int,
    out_h: int,
    u: float = 0.0,
    active_speaker: str | None = None,
    char_facings: dict[str, str] | None = None,
) -> tuple[float, float, float, float] | None:
    """Compute (x0, y0, x1, y1) crop box for a cinematic Film shot using real character head/object anchors."""
    if not shot_cfg:
        return None
    if isinstance(shot_cfg, str):
        shot_type = shot_cfg.strip().lower()
        cfg: dict[str, Any] = {"type": shot_type}
    elif isinstance(shot_cfg, dict):
        shot_type = str(shot_cfg.get("type", "wide")).strip().lower()
        cfg = shot_cfg
    else:
        return None

    if shot_type not in SUPPORTED_FILM_SHOTS:
        return None

    # Gentle camera drift: subtle push-in and/or horizontal pan (triggers 2.5D parallax!)
    u_c = max(0.0, min(1.0, float(u)))
    # Smooth ease-in-out on u for cinema-grade camera movement
    u_ease = u_c * u_c * (3.0 - 2.0 * u_c)
    push_amt = float(cfg.get("push_in", 0.0))
    pan_x = float(cfg.get("pan_x", 0.0)) * float(out_w)
    push_mul = 1.0 + push_amt * u_ease

    if shot_type == "wide":
        if abs(push_amt) < 1e-4 and abs(pan_x) < 0.5:
            return None
        z = max(1.0, float(cfg.get("zoom", 1.02)) * push_mul)
        cx = float(out_w) * 0.5 + pan_x * (u_ease - 0.5)
        cy = float(out_h) * 0.5
        return _clamp_box_keep_aspect(cx, cy, z, out_w, out_h)

    def _get_head(cid: str) -> tuple[float, float, float] | None:
        anc = char_anchors.get(cid)
        if anc and "head" in anc:
            hx, hy = anc["head"]
            fy = anc["foot"][1] if "foot" in anc else hy + out_h * 0.28
            hr = max(32.0, min(120.0, abs(fy - hy) * 0.24))
            return (float(hx), float(hy), hr)
        if cid in char_centers:
            cx, cy = char_centers[cid]
            return (float(cx), float(cy) - out_h * 0.06, out_h * 0.065)
        return None

    target_id = str(cfg.get("target") or "").strip()
    if not target_id and shot_type in ("medium", "close_up", "over_shoulder", "reaction", "pov"):
        if shot_type == "reaction":
            # Auto-target the listening character (not the active speaker)
            all_ids = list(char_anchors.keys()) or list(char_centers.keys())
            non_sp = [k for k in all_ids if k != active_speaker]
            target_id = non_sp[0] if non_sp else (all_ids[0] if all_ids else "")
        elif active_speaker and active_speaker != "narrator" and (active_speaker in char_anchors or active_speaker in char_centers):
            target_id = active_speaker
        elif char_anchors:
            target_id = next(iter(char_anchors.keys()))
        elif char_centers:
            target_id = next(iter(char_centers.keys()))

    # 1. INSERT / PROP_CLOSEUP (object close-up)
    if shot_type in ("insert", "prop_closeup"):
        oxy = obj_centers.get(target_id)
        if oxy is None and obj_centers:
            oxy = next(iter(obj_centers.values()))
        if oxy is None:
            return None
        z = float(cfg.get("zoom", 2.25)) * push_mul
        return _clamp_box_keep_aspect(oxy[0], oxy[1], z, out_w, out_h)

    # 2. TWO_SHOT (tighter conversation framing — zero wasted margins)
    if shot_type == "two_shot":
        ids = list(char_anchors.keys()) or list(char_centers.keys())
        heads = [h for cid in ids if (h := _get_head(cid)) is not None]
        if not heads:
            return None
        xs = [h[0] for h in heads]
        ys = [h[1] for h in heads]
        max_r = max(h[2] for h in heads)
        cx = 0.5 * (min(xs) + max(xs))
        top_y = min(ys)
        span_x = max(xs) - min(xs) + max_r * 4.4
        auto_z = min(1.72, max(1.18, (float(out_w) / max(1.0, span_x)) * 0.94))
        z = float(cfg.get("zoom", auto_z)) * push_mul
        x0, y0, x1, y1 = _clamp_box_keep_aspect(cx, top_y + max_r * 1.4, z, out_w, out_h)
        ch = y1 - y0
        y0 = _enforce_head_and_subtitle_safety(y0, ch, top_y, max_r, out_h)
        return (x0, y0, x1, y0 + ch)

    # 2b. POV (first-person point-of-view: character or prop with subtle handheld breathing)
    if shot_type == "pov":
        sway_x = math.sin(u_c * math.pi * 2.0) * (out_w * 0.003)
        sway_y = math.cos(u_c * math.pi * 1.5) * (out_h * 0.003)
        if target_id in obj_centers and target_id not in char_anchors:
            ox, oy = obj_centers[target_id]
            z = float(cfg.get("zoom", 2.25)) * push_mul
            return _clamp_box_keep_aspect(ox + sway_x, oy + sway_y, z, out_w, out_h)
        hd_p = _get_head(target_id)
        if hd_p is None:
            return None
        hx, hy, hr = hd_p
        z = float(cfg.get("zoom", 2.55)) * push_mul
        x0, y0, x1, y1 = _clamp_box_keep_aspect(hx + sway_x, hy + hr * 0.55 + sway_y, z, out_w, out_h)
        ch_b = y1 - y0
        y0 = _enforce_head_and_subtitle_safety(y0, ch_b, hy, hr, out_h)
        return (x0, y0, x1, y0 + ch_b)

    # 3. MEDIUM / CLOSE_UP / OVER_SHOULDER (target-character face-centered with 180-deg look-room!)
    hd = _get_head(target_id)
    if hd is None:
        return None
    hx, hy, hr = hd

    # Respect 180-degree axis look-room:
    # Character on LEFT (facing right) stays slightly left of center (~44% X) looking into right space;
    # Character on RIGHT (facing left) stays slightly right of center (~56% X) looking into left space.
    facing_t = (char_facings or {}).get(target_id, "")
    is_left_side = (facing_t == "right") or (not facing_t and hx < out_w * 0.5)

    if shot_type in ("close_up", "reaction"):
        anc_c = char_anchors.get(target_id) or {}
        if "head" in anc_c and "hip" in anc_c:
            head_torso_c = max(70.0, abs(float(anc_c["hip"][1]) - (float(anc_c["head"][1]) - hr * 1.35)))
            auto_cu_z = max(2.45, min(3.40, (0.86 * float(out_h)) / head_torso_c))
        else:
            auto_cu_z = 2.85
        z = float(cfg.get("zoom", auto_cu_z * (0.94 if shot_type == "reaction" else 1.0))) * push_mul
        cw = float(out_w) / z
        ch = float(out_h) / z
        # Look-room shift: keep left character slightly left, right character slightly right
        x_bias = 0.44 if is_left_side else 0.56
        cx = hx + (0.50 - x_bias) * cw + pan_x * (u_ease - 0.5)
        cy = hy + hr * (0.55 if shot_type == "reaction" else 0.45)
        x0, y0, x1, y1 = _clamp_box_keep_aspect(cx, cy, z, out_w, out_h)
        ch_b = y1 - y0
        y0 = _enforce_head_and_subtitle_safety(y0, ch_b, hy, hr, out_h)
        return (x0, y0, x1, y0 + ch_b)

    if shot_type == "medium":
        # Section 2 (Cinematic 2.5D): head + torso occupy >= 60% of frame height (waist-up framing, legs cropped out)
        anc_m = char_anchors.get(target_id) or {}
        if "head" in anc_m and "hip" in anc_m:
            head_torso_h = max(70.0, abs(float(anc_m["hip"][1]) - (float(anc_m["head"][1]) - hr * 1.35)))
            auto_med_z = max(2.15, min(2.95, (0.68 * float(out_h)) / head_torso_h))
        else:
            auto_med_z = 2.45
        z = float(cfg.get("zoom", auto_med_z)) * push_mul
        cw = float(out_w) / z
        x_bias = 0.44 if is_left_side else 0.56
        cx = hx + (0.50 - x_bias) * cw + pan_x * (u_ease - 0.5)
        cy = hy + hr * 0.95
        x0, y0, x1, y1 = _clamp_box_keep_aspect(cx, cy, z, out_w, out_h)
        ch_b = y1 - y0
        y0 = _enforce_head_and_subtitle_safety(y0, ch_b, hy, hr, out_h)
        return (x0, y0, x1, y0 + ch_b)

    if shot_type == "over_shoulder":
        z = float(cfg.get("zoom", 1.85)) * push_mul
        over_id = str(cfg.get("over") or "").strip()
        if not over_id:
            others = [k for k in (list(char_anchors.keys()) or list(char_centers.keys())) if k != target_id]
            over_id = others[0] if others else ""
        ohd = _get_head(over_id) if over_id else None
        if ohd is not None:
            # Frame biased 70% toward target's face, 30% keeping partner on their 180-deg side
            cx = hx * 0.72 + ohd[0] * 0.28 + pan_x * (u_ease - 0.5)
            cy = hy * 0.75 + ohd[1] * 0.25 + hr * 0.85
        else:
            cx, cy = hx + pan_x * (u_ease - 0.5), hy + hr * 0.9
        x0, y0, x1, y1 = _clamp_box_keep_aspect(cx, cy, z, out_w, out_h)
        ch_b = y1 - y0
        y0 = _enforce_head_and_subtitle_safety(y0, ch_b, hy, hr, out_h)
        return (x0, y0, x1, y0 + ch_b)

    return None


def validate_180_degree_axis(
    scenes: list[dict[str, Any]],
    rep: Any,
    issue_cls: Any,
) -> None:
    """Check 180-degree axis consistency across consecutive Film scenes in the same location.

    If character A is strictly to the left of character B in scene N, then flips to the right of B
    in scene N+1 within the same set/template, emit a clear warning so the director never breaks the 180-deg line.
    """
    prev_loc: str | None = None
    prev_order: dict[tuple[str, str], int] = {}

    for s_idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        loc = str(sc.get("set_id") or (sc.get("background") or {}).get("template") or sc.get("setting") or "").strip().lower()
        chars = sc.get("characters") or []
        # Resolve approximate X for each character (from position or interact_with prop)
        props_x: dict[str, float] = {}
        for o in sc.get("objects") or []:
            if isinstance(o, dict) and o.get("id") and o.get("x") is not None:
                props_x[str(o["id"])] = float(o["x"])
        cx_map: dict[str, float] = {}
        for ch in chars:
            if not isinstance(ch, dict):
                continue
            cid = str(ch.get("instance_id") or ch.get("id") or "").strip()
            if not cid:
                continue
            pos = ch.get("position")
            if isinstance(pos, (list, tuple)) and len(pos) >= 2:
                cx_map[cid] = float(pos[0])
            elif ch.get("x") is not None:
                cx_map[cid] = float(ch["x"])
            elif ch.get("interact_with") and str(ch["interact_with"]) in props_x:
                cx_map[cid] = props_x[str(ch["interact_with"])]

        cur_order: dict[tuple[str, str], int] = {}
        cids = sorted(cx_map.keys())
        for i in range(len(cids)):
            for j in range(i + 1, len(cids)):
                a, b = cids[i], cids[j]
                if abs(cx_map[a] - cx_map[b]) > 0.04:
                    cur_order[(a, b)] = -1 if cx_map[a] < cx_map[b] else 1

        if loc and loc == prev_loc and prev_order and cur_order:
            sid = str(sc.get("id", s_idx + 1))
            spath = f"$.scenes[{s_idx}]"
            for pair, sgn in cur_order.items():
                if pair in prev_order and prev_order[pair] != sgn:
                    rep.warnings.append(issue_cls(
                        "warning", sid, None, "shot.axis_180", f"{spath}.characters", list(pair),
                        f"Vi phạm trục 180° giữa '{pair[0]}' và '{pair[1]}': vị trí trái/phải bị đảo ngược so với cảnh trước cùng bối cảnh '{loc}'.",
                        "Giữ nguyên người bên trái ở bên trái giữa các cú cắt trong cùng không gian.",
                    ))

        prev_loc = loc
        if cur_order:
            prev_order = cur_order

