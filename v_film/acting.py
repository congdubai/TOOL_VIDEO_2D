"""Deterministic Film Acting Engine (GĐ3): smooth 0.30s interpolation on all gestures/poses,
blinking, look_at gaze, 8-deg neck-pivoted head cap returning to straight, relaxed default arms,
speaking gestures, and restrained listener reactions (blink + gaze + gentle nod only)."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import config
from v_film.dialogue import compute_mouth_track_from_audio, resolve_dialogue_audio_path

SUPPORTED_FILM_GESTURES: tuple[str, ...] = (
    "nod",
    "head_shake",
    "look_down",
    "look_up",
    "look_away",
    "bow_head",
    "shrug",
    "point",
    "wave",
    "sigh",
    "lean_in",
    "lean_back",
    "clasp_hands",
    "chin_rest",
    "hesitate",
    "startle",
    "react_listen",
    "turn_around",
)

# Combined expression + subtle body posture & gaze reinforcement (Item 11)
_EXPRESSION_POSTURE_BIAS: dict[str, tuple[float, float, float]] = {
    # expression -> (torso_deg, head_deg, gaze_dy)
    "sad": (3.2, 4.0, 0.35),
    "tired": (3.8, 4.5, 0.40),
    "worried": (2.0, 2.5, 0.15),
    "scared": (-2.5, -1.5, 0.0),
    "surprised": (-2.2, -2.5, -0.10),
    "confident": (-2.5, -1.5, -0.05),
    "angry": (3.0, -1.5, 0.0),
    "thinking": (1.5, 2.0, 0.18),
    "curious": (2.2, -1.5, 0.0),
    "happy": (-1.2, -1.0, 0.0),
}

# Restrained empathetic listener expression cue when listener has default 'neutral' expression (Item 12)
_LISTENER_EMPATHY_EXPR: dict[str, str] = {
    "sad": "worried",
    "worried": "worried",
    "angry": "worried",
    "surprised": "curious",
    "happy": "happy",
}

_MAX_HEAD_DEG = 8.0
_RELAXED_IDLE_POSES = frozenset({"idle", "standing", "static", "facing_front"})


def _det_float(seed: int, *tokens: str) -> float:
    """Deterministic float in [0.0, 1.0) from seed + string tokens (stable across processes)."""
    h = hashlib.sha256(f"{seed}|{'|'.join(tokens)}".encode("utf-8")).digest()
    val = int.from_bytes(h[:4], "big")
    return float(val) / float(0x100000000)


def _smoothstep(u: float) -> float:
    """C2-continuous quintic smoothstep (zero acceleration jump at start/end)."""
    x = max(0.0, min(1.0, float(u)))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def _trapezoid_env(rel: float, dur: float, ramp_in: float = 0.30, ramp_out: float = 0.32) -> float:
    """Smooth 0 -> 1 -> 0 envelope with guaranteed >=0.25s ease-in and ease-out (zero 1-frame pops)."""
    if rel <= 0.0 or rel >= dur or dur <= 0.01:
        return 0.0
    ri = min(ramp_in, dur * 0.45)
    ro = min(ramp_out, dur * 0.45)
    if rel < ri:
        return _smoothstep(rel / max(1e-4, ri))
    if rel > dur - ro:
        return _smoothstep((dur - rel) / max(1e-4, ro))
    return 1.0


def anticipate_overshoot_ease(u: float, *, anticipate: float = 0.05, overshoot: float = 0.04) -> float:
    """Smooth transition curve with gentle anticipation & follow-through."""
    u = max(0.0, min(1.0, float(u)))
    s = _smoothstep(u)
    anti = -anticipate * math.sin(min(1.0, u / 0.30) * math.pi) if u < 0.30 else 0.0
    over = overshoot * math.sin(max(0.0, (u - 0.65) / 0.35) * math.pi) if u > 0.65 else 0.0
    return s + anti + over


def _compute_speaking_envelope(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    char_id: str,
    local_t: float,
    ramp_in: float = 0.30,
    ramp_out: float = 0.34,
) -> float:
    """Compute smooth [0, 1] speaking gesture envelope for char_id across scene dialogue[] (never snaps in 1 frame)."""
    dialogue = scene.get("dialogue")
    if not isinstance(dialogue, list) or not dialogue:
        return 0.0
    eff_fps = max(1, int(v4_doc.get("fps", config.DEFAULT_FPS)))
    eff_base = Path(str(v4_doc["_base_dir"])) if v4_doc.get("_base_dir") else None
    env = 0.0
    for item in dialogue:
        if not isinstance(item, dict):
            continue
        if str(item.get("speaker", "")).strip() != char_id:
            continue
        t0 = float(item.get("t", item.get("start", 0.0)))
        adur = 0.0
        if item.get("audio"):
            ap = resolve_dialogue_audio_path(item.get("audio"), base_dir=eff_base)
            if ap is not None:
                _, adur = compute_mouth_track_from_audio(ap, eff_fps)
        if isinstance(item.get("duration"), (int, float)) and float(item["duration"]) > 0.05:
            dur = float(item["duration"])
        elif adur > 0.05:
            dur = adur
        else:
            dur = max(1.0, len(str(item.get("text", "")).split()) * 0.36)
        # Smooth ramp-in from t0 and smooth ramp-out extending ramp_out seconds after line end
        e_line = _trapezoid_env(local_t - t0, dur + ramp_out, ramp_in=ramp_in, ramp_out=ramp_out)
        if e_line > env:
            env = e_line
    return env


@dataclass
class ActingFrameResult:
    """Computed acting overrides for 1 character at local_t."""

    pose: str
    prev_pose: str | None = None
    pose_blend: float = 1.0
    facing: str = "front"
    expression: str = "neutral"
    joint_overrides: dict[str, float] = field(default_factory=dict)
    gaze_vector: tuple[float, float] | None = None
    l_hand_gesture: str | None = None
    r_hand_gesture: str | None = None
    idle_config: dict[str, Any] = field(default_factory=dict)
    speak_env: float = 0.0


def _add_joint(j: dict[str, float], key: str, delta: float) -> None:
    j[key] = j.get(key, 0.0) + delta


def resolve_character_acting(
    *,
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    ch: dict[str, Any],
    char_id: str,
    local_t: float,
    base_pose: str,
    base_facing: str,
    base_expression: str,
    is_sitting: bool = False,
    is_speaking: bool = False,
    mouth_open: float = 0.0,
    active_speaker: str | None = None,
    speaker_emotion: str | None = None,
    char_positions: dict[str, tuple[float, float]] | None = None,
    object_positions: dict[str, tuple[float, float]] | None = None,
) -> ActingFrameResult:
    """Resolve deterministic blinking, look_at (char & prop), smooth timed actions[], speaking gestures,
    cohesive expression+posture bias, and restrained listener reactions (full NPC parity)."""
    seed = int(v4_doc.get("seed", 42))
    sid = str(scene.get("id", "scene"))
    phase = _det_float(seed, sid, char_id, "phase") * 2.0 * math.pi
    blink_int = 2.6 + _det_float(seed, sid, char_id, "blink") * 1.6

    base_icfg = dict(ch.get("idle_config") or {})
    if "blink_enabled" not in base_icfg:
        base_icfg["blink_enabled"] = True
    if "blink_interval" not in base_icfg:
        base_icfg["blink_interval"] = round(blink_int, 2)

    # Base pose angles (v5.skeleton.solve_skeleton replaces ang[k] = joint_overrides[k], so we compute absolute angles!)
    from v5.skeleton import _CANONICAL_POSES
    _eff_sitting = bool(is_sitting or base_pose in ("sitting", "sitting_relaxed", "sitting_talk", "sitting_work", "sofa_relax"))
    _base_pose_dict = dict(_CANONICAL_POSES.get(base_pose, _CANONICAL_POSES["idle"]))
    if _eff_sitting and base_pose in _RELAXED_IDLE_POSES | {"sitting", "sitting_relaxed", "sitting_talk"}:
        # Seated resting pose: near arm hangs straight beside torso onto thigh/lap (ZERO crossing over shirt!), far arm rests softly down on lap
        _base_pose_dict["l_arm"] = -6.0
        _base_pose_dict["l_elbow"] = 10.0
        _base_pose_dict["r_arm"] = 10.0
        _base_pose_dict["r_elbow"] = 12.0
    elif base_pose in _RELAXED_IDLE_POSES:
        # Film standing default resting arms: relaxed hanging straight at sides (NOT hands-on-hips!)
        _base_pose_dict["l_arm"] = -6.0
        _base_pose_dict["l_elbow"] = 8.0
        _base_pose_dict["r_arm"] = 6.0
        _base_pose_dict["r_elbow"] = -8.0

    # Relative deltas accumulated by gaze, speaking gestures, listener nod, and timed actions[]
    deltas: dict[str, float] = {}
    arm_touched = (base_pose in _RELAXED_IDLE_POSES) or (_eff_sitting and base_pose in _RELAXED_IDLE_POSES | {"sitting", "sitting_relaxed", "sitting_talk"})

    res = ActingFrameResult(
        pose=base_pose,
        prev_pose=None,
        pose_blend=1.0,
        facing=base_facing,
        expression=base_expression,
        idle_config=base_icfg,
    )

    # 1. Look-at gaze (explicit look_at char/prop/direction, active interaction object, or auto-look toward speaker/partner)
    look_target = ch.get("look_at")
    if look_target is None and object_positions:
        # Auto-look at active interaction prop (pick_up / place_on_table / read_object) when char is interacting with it
        for _inter in (scene.get("interactions") or []):
            if not isinstance(_inter, dict):
                continue
            _it0 = float(_inter.get("t", _inter.get("start", 0.0)))
            _idur = max(0.2, float(_inter.get("duration", 1.2)))
            if _it0 <= local_t <= _it0 + _idur:
                if str(_inter.get("character", "")).strip() == char_id and _inter.get("object"):
                    _oid_l = str(_inter["object"]).strip()
                    if _oid_l in object_positions:
                        look_target = _oid_l
                        break
    if look_target is None and char_positions and len(char_positions) >= 2:
        if active_speaker and active_speaker not in (char_id, "narrator") and active_speaker in char_positions:
            look_target = active_speaker
        elif is_speaking:
            others = [k for k in char_positions if k != char_id]
            if others:
                look_target = others[0]

    if isinstance(look_target, str):
        lt_low = look_target.strip().lower()
        if lt_low == "down":
            res.gaze_vector = (0.0, 0.80)
            _add_joint(deltas, "head", 6.0)
        elif lt_low == "up":
            res.gaze_vector = (0.0, -0.80)
            _add_joint(deltas, "head", -6.0)
        elif lt_low == "away":
            res.gaze_vector = (-0.80 if base_facing == "right" else 0.80, 0.1)
            _add_joint(deltas, "head", -5.0 if base_facing == "right" else 5.0)
        elif lt_low == "camera":
            res.gaze_vector = (0.0, 0.0)
        elif char_positions and look_target in char_positions and char_id in char_positions:
            mx, my = char_positions[char_id]
            tx, ty = char_positions[look_target]
            dx, dy = tx - mx, ty - my
            dist = max(1e-4, math.hypot(dx, dy))
            gx = max(-1.0, min(1.0, dx / dist))
            gy = max(-0.5, min(0.5, dy / dist))
            res.gaze_vector = (gx, gy)
            _add_joint(deltas, "head", 2.0 if dx >= 0 else -2.0)
        elif object_positions and look_target in object_positions and char_positions and char_id in char_positions:
            mx, my = char_positions[char_id]
            # Character eyes sit roughly 0.22 screen-height above foot anchor
            eye_y = my - 0.22
            tx, ty = object_positions[look_target]
            dx, dy = tx - mx, ty - eye_y
            dist = max(1e-4, math.hypot(dx, dy))
            gx = max(-1.0, min(1.0, dx / dist))
            gy = max(-0.65, min(0.85, dy / dist))
            res.gaze_vector = (gx, gy)
            _add_joint(deltas, "head", max(-6.0, min(6.5, gy * 6.5)))

    # 2. Smooth speaking hand gestures (bounded 1.5s gesture pulse: 0.30s in, 0.90s hold, 0.30s out back to lap; never covers face!)
    raw_speak_env = _compute_speaking_envelope(v4_doc, scene, char_id, local_t, ramp_in=0.30, ramp_out=0.30)
    if not scene.get("dialogue") and is_speaking:
        raw_speak_env = max(0.35, min(1.0, float(mouth_open)))
    # Cap each gesture burst to 1.5s from the start of each dialogue line so hands always return to lap!
    speak_env = 0.0
    if raw_speak_env > 0.005:
        best_pulse = 0.0
        for _ditem in (scene.get("dialogue") or []):
            if isinstance(_ditem, dict) and str(_ditem.get("speaker", "")).strip() == char_id:
                _t0 = float(_ditem.get("t", _ditem.get("start", 0.0)))
                _g_dur = min(1.6, max(1.0, float(_ditem.get("gesture_duration", 1.5))))
                _p = _trapezoid_env(local_t - _t0, _g_dur, ramp_in=0.30, ramp_out=0.32)
                if _p > best_pulse:
                    best_pulse = _p
        speak_env = best_pulse if scene.get("dialogue") else raw_speak_env
    res.speak_env = speak_env
    if speak_env > 0.005:
        arm_touched = True
        w1 = math.sin(local_t * 3.4 + phase)
        w2 = math.cos(local_t * 2.6 + phase * 1.2)
        # Speaking: near arm (l_arm) stays calmly resting on lap; ONLY far arm (r_arm) gestures gently below chin level with wrist follow-through!
        _add_joint(deltas, "r_arm", (18.0 + 6.0 * w1) * speak_env)
        _add_joint(deltas, "r_elbow", (16.0 + 8.0 * w2) * speak_env)
        _add_joint(deltas, "r_wrist", (8.0 * math.sin(local_t * 3.4 + phase - 0.45)) * speak_env)
        if speak_env > 0.45:
            res.r_hand_gesture = "open"
        _add_joint(deltas, "head", 2.8 * w1 * speak_env)
    elif active_speaker and active_speaker not in (char_id, "narrator"):
        # 3. Listener reaction: ONLY blink + eye-track + gentle periodic head nod + subtle empathetic expression cue (ZERO hand gestures, ZERO torso lean!)
        nod_period = 2.8 + _det_float(seed, sid, char_id, "listen_nod") * 1.2
        cyc = (local_t + phase * 0.25) % nod_period
        if cyc < 0.72:
            env_n = _trapezoid_env(cyc, 0.72, ramp_in=0.26, ramp_out=0.26)
            nod_deg = math.sin((cyc / 0.72) * math.pi * 2.0) * 4.2 * env_n
            _add_joint(deltas, "head", nod_deg)
        if speaker_emotion and res.expression == "neutral":
            emp = _LISTENER_EMPATHY_EXPR.get(str(speaker_emotion).strip().lower())
            if emp:
                res.expression = emp

    # 4. Timed actions[] — EVERY gesture & pose transition smoothly interpolates >=0.30s and returns cleanly to straight!
    actions = ch.get("actions")
    if isinstance(actions, list) and actions:
        sorted_acts = sorted(
            [a for a in actions if isinstance(a, dict)],
            key=lambda a: float(a.get("t", a.get("start", 0.0))),
        )
        cur_pose = res.pose
        cur_facing = res.facing
        for act in sorted_acts:
            t0 = float(act.get("t", act.get("start", 0.0)))
            if local_t < t0:
                continue
            dur = max(0.65, float(act.get("duration", 1.1)))
            rel = local_t - t0
            u_act = min(1.0, rel / dur)

            if act.get("expression"):
                res.expression = str(act["expression"]).strip().lower()

            # Smooth pose transition (>= 0.35s)
            if act.get("pose"):
                next_pose = str(act["pose"]).strip().lower()
                pose_dur = max(0.35, float(act.get("duration", 0.65)))
                u_p = min(1.0, rel / pose_dur)
                if next_pose != cur_pose:
                    if u_p < 1.0:
                        res.prev_pose = cur_pose
                        res.pose = next_pose
                        res.pose_blend = max(0.0, min(1.0, _smoothstep(u_p)))
                    else:
                        res.prev_pose = None
                        res.pose = next_pose
                        res.pose_blend = 1.0
                    cur_pose = next_pose

            gest = str(act.get("gesture") or "").strip().lower()
            if gest:
                env = _trapezoid_env(rel, dur, ramp_in=0.36, ramp_out=0.36)
                if gest == "turn_around":
                    target_f = str(act.get("to_facing") or ("left" if cur_facing == "right" else "right")).strip().lower()
                    if u_act < 0.32:
                        res.facing = cur_facing
                        _add_joint(deltas, "head", (-5.0 if cur_facing == "right" else 5.0) * _smoothstep(u_act / 0.32))
                    elif u_act < 0.66:
                        res.facing = "front"
                        _add_joint(deltas, "head", 0.0)
                    else:
                        res.facing = target_f
                        rem = 1.0 - _smoothstep((u_act - 0.66) / 0.34)
                        _add_joint(deltas, "head", (5.0 if target_f == "right" else -5.0) * rem)
                    if u_act >= 1.0:
                        cur_facing = target_f
                elif env > 0.0:
                    if gest == "nod":
                        _add_joint(deltas, "head", 7.0 * math.sin(u_act * math.pi * 4.0) * env)
                    elif gest == "head_shake":
                        sw = math.sin(u_act * math.pi * 4.0) * env
                        _add_joint(deltas, "head", 7.0 * sw)
                        res.gaze_vector = (max(-1.0, min(1.0, sw * 0.65)), 0.0)
                    elif gest == "look_down":
                        _add_joint(deltas, "head", 7.5 * env)
                        res.gaze_vector = (0.0, 0.85 * env)
                    elif gest == "look_up":
                        _add_joint(deltas, "head", -7.5 * env)
                        res.gaze_vector = (0.0, -0.80 * env)
                    elif gest == "look_away":
                        sign = -1.0 if cur_facing == "right" else 1.0
                        _add_joint(deltas, "head", sign * 7.0 * env)
                        res.gaze_vector = (sign * 0.85 * env, 0.12 * env)
                    elif gest == "shrug":
                        arm_touched = True
                        _add_joint(deltas, "l_arm", -12.0 * env)
                        _add_joint(deltas, "r_arm", 22.0 * env)
                        _add_joint(deltas, "l_elbow", 42.0 * env)
                        _add_joint(deltas, "r_elbow", 42.0 * env)
                        _add_joint(deltas, "head", 6.0 * env)
                        if env > 0.4:
                            res.l_hand_gesture = "open"
                            res.r_hand_gesture = "open"
                    elif gest == "point":
                        arm_touched = True
                        _add_joint(deltas, "r_arm", 58.0 * env)
                        _add_joint(deltas, "r_elbow", -10.0 * env)
                        if env > 0.4:
                            res.r_hand_gesture = "point"
                    elif gest == "wave":
                        arm_touched = True
                        _add_joint(deltas, "r_arm", 105.0 * env)
                        _add_joint(deltas, "r_elbow", (18.0 + 16.0 * math.sin(rel * 12.0)) * env)
                        if env > 0.4:
                            res.r_hand_gesture = "open"
                    elif gest == "sigh":
                        # Gentle inhale chest lift followed by slow exhale drop + head bow
                        inhale = math.sin(min(1.0, u_act / 0.35) * math.pi) if u_act < 0.35 else 0.0
                        exhale = _smoothstep(max(0.0, (u_act - 0.30) / 0.50)) * env
                        _add_joint(deltas, "torso", (-2.2 * inhale + 3.8 * exhale) * env)
                        _add_joint(deltas, "head", (6.5 * exhale - 1.5 * inhale) * env)
                        res.gaze_vector = (0.0, 0.45 * exhale)
                    elif gest == "bow_head":
                        _add_joint(deltas, "torso", 4.5 * env)
                        _add_joint(deltas, "head", 7.8 * env)
                        res.gaze_vector = (0.0, 0.85 * env)
                    elif gest == "lean_in":
                        _add_joint(deltas, "torso", 7.5 * env)
                        _add_joint(deltas, "head", -3.5 * env)
                    elif gest == "lean_back":
                        _add_joint(deltas, "torso", -7.0 * env)
                        _add_joint(deltas, "head", 3.0 * env)
                    elif gest == "clasp_hands":
                        arm_touched = True
                        _add_joint(deltas, "l_arm", 18.0 * env)
                        _add_joint(deltas, "l_elbow", 44.0 * env)
                        _add_joint(deltas, "r_arm", 12.0 * env)
                        _add_joint(deltas, "r_elbow", 42.0 * env)
                        _add_joint(deltas, "l_wrist", 12.0 * env)
                        _add_joint(deltas, "r_wrist", -12.0 * env)
                        _add_joint(deltas, "head", 3.0 * env)
                    elif gest == "chin_rest":
                        arm_touched = True
                        _add_joint(deltas, "r_arm", 34.0 * env)
                        _add_joint(deltas, "r_elbow", 92.0 * env)
                        _add_joint(deltas, "r_wrist", 18.0 * env)
                        _add_joint(deltas, "head", 4.5 * env)
                        _add_joint(deltas, "torso", 2.5 * env)
                    elif gest == "hesitate":
                        arm_touched = True
                        # Half-reach then subtle pull-back + side glance
                        pulse = math.sin(u_act * math.pi * 1.5) * env
                        _add_joint(deltas, "r_arm", (22.0 * max(0.0, pulse)) * env)
                        _add_joint(deltas, "r_elbow", (26.0 * max(0.0, pulse)) * env)
                        _add_joint(deltas, "head", -4.0 * env)
                        sign = -0.65 if cur_facing == "right" else 0.65
                        res.gaze_vector = (sign * env, 0.25 * env)
                    elif gest == "startle":
                        arm_touched = True
                        # Crisp but smooth C2 recoil (zero 1-frame pop)
                        jolt = _trapezoid_env(rel, min(dur, 0.95), ramp_in=0.26, ramp_out=0.36)
                        _add_joint(deltas, "torso", -5.5 * jolt)
                        _add_joint(deltas, "head", -4.5 * jolt)
                        _add_joint(deltas, "l_arm", -10.0 * jolt)
                        _add_joint(deltas, "r_arm", 18.0 * jolt)
                        _add_joint(deltas, "r_elbow", 28.0 * jolt)
                        if jolt > 0.35 and not act.get("expression"):
                            res.expression = "surprised"
                    elif gest == "react_listen":
                        nod_s = math.sin(u_act * math.pi * 2.0) * 5.2 * env
                        _add_joint(deltas, "head", nod_s)

    # 4.5 Cohesive expression + subtle body posture bias (Item 11 — only when not listening passively & not lying/walking)
    _is_passive_listener = bool(active_speaker and active_speaker not in (char_id, "narrator") and not (isinstance(actions, list) and actions))
    if not _is_passive_listener and "walk" not in res.pose and "sleep" not in res.pose and "lying" not in res.pose:
        eb = _EXPRESSION_POSTURE_BIAS.get(res.expression)
        if eb is not None:
            t_bias, h_bias, g_bias = eb
            if "torso" not in deltas and abs(t_bias) > 0.1:
                _add_joint(deltas, "torso", t_bias)
            if "head" not in deltas and abs(h_bias) > 0.1:
                _add_joint(deltas, "head", h_bias)
            if res.gaze_vector is None and abs(g_bias) > 0.01:
                res.gaze_vector = (0.0, g_bias)

    # 5. Convert relative deltas into ABSOLUTE joint_overrides (matching v5.skeleton's ang[k] = val semantics!)
    # Only emit keys that actually differ from pose defaults (or relaxed idle arms).
    def _resolved_base(p_name: str) -> dict[str, Any]:
        d = dict(_CANONICAL_POSES.get(p_name, _CANONICAL_POSES["idle"]))
        is_sit_p = _eff_sitting or p_name in ("sitting", "sitting_relaxed", "sitting_talk", "sitting_work", "sofa_relax")
        if is_sit_p and p_name in _RELAXED_IDLE_POSES | {"sitting", "sitting_relaxed", "sitting_talk"}:
            d.update({"l_arm": -6.0, "l_elbow": 10.0, "r_arm": 10.0, "r_elbow": 12.0})
        elif p_name in _RELAXED_IDLE_POSES:
            d.update({"l_arm": -6.0, "l_elbow": 8.0, "r_arm": 6.0, "r_elbow": -8.0})
        return d

    if res.prev_pose is not None and res.pose_blend < 1.0:
        _p_prev = _resolved_base(res.prev_pose)
        _p_cur = _resolved_base(res.pose)
        eff_base = {
            k: float(_p_prev.get(k, 0.0)) * (1.0 - res.pose_blend) + float(_p_cur.get(k, 0.0)) * res.pose_blend
            for k in ("torso", "head", "l_arm", "l_elbow", "r_arm", "r_elbow")
        }
    else:
        _p_cur = _resolved_base(res.pose)
        eff_base = {k: float(_p_cur.get(k, 0.0)) for k in ("torso", "head", "l_arm", "l_elbow", "r_arm", "r_elbow")}

    if arm_touched:
        for ak in ("l_arm", "l_elbow", "r_arm", "r_elbow"):
            res.joint_overrides[ak] = eff_base[ak] + deltas.get(ak, 0.0)
    for wk in ("l_wrist", "r_wrist"):
        if wk in deltas:
            res.joint_overrides[wk] = max(-55.0, min(55.0, deltas[wk]))
    if "torso" in deltas:
        res.joint_overrides["torso"] = eff_base["torso"] + deltas["torso"]
    if "head" in deltas:
        # Strict head angle cap: max +/- 8.0 degrees around neck!
        res.joint_overrides["head"] = max(-_MAX_HEAD_DEG, min(_MAX_HEAD_DEG, deltas["head"]))

    return res
