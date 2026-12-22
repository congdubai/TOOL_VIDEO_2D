"""V8 Object Animation Effects: 33 composable object FX (squash/stretch, particle_dissolve, mask_reveal, morph)."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

OBJECT_EFFECT_TYPES: tuple[str, ...] = (
    "pop_in", "pop_out", "bounce_in", "bounce_out", "elastic_in", "elastic_out",
    "fade_in", "fade_out", "slide_in", "slide_out", "rotate_in", "rotate_out",
    "scale_in", "scale_out", "squash_and_stretch", "floating", "breathing",
    "pulsing", "shaking", "vibrating", "wobble", "swinging", "spinning",
    "orbiting", "blinking", "glowing", "flickering", "path_reveal",
    "stroke_reveal", "mask_reveal", "dissolve", "particle_dissolve", "morph",
    "gravity_fall", "bounce_floor", "domino_topple",
)


def _ease_val(u: float, easing: str) -> float:
    u = max(0.0, min(1.0, float(u)))
    if easing == "bounce":
        return 1.0 + 2.70158 * ((u - 1.0) ** 3) + 1.70158 * ((u - 1.0) ** 2)
    if easing == "elastic":
        if u in (0.0, 1.0):
            return u
        return (2.0 ** (-10.0 * u)) * math.sin((u * 10.0 - 0.75) * (2.0 * math.pi / 3.0)) + 1.0
    if easing == "linear":
        return u
    return u * u * (3.0 - 2.0 * u)


def evaluate_object_fx(
    effects: list[dict[str, Any]] | None,
    local_t: float,
    scene_dur: float,
) -> dict[str, Any]:
    """Tính tổng hợp transform/opacity/reveal/dissolve cho 1 object từ danh sách object_effects."""
    out: dict[str, Any] = {
        "dx": 0.0,
        "dy": 0.0,
        "scale_x": 1.0,
        "scale_y": 1.0,
        "rotation": 0.0,
        "opacity": 1.0,
        "reveal": 1.0,
        "dissolve": 0.0,
        "glow": 0.0,
        "morph_u": 0.0,
    }
    if not effects:
        return out

    for eff in effects:
        if not isinstance(eff, dict):
            continue
        etype = str(eff.get("type", "")).strip().lower()
        if etype not in OBJECT_EFFECT_TYPES:
            continue
        delay = float(eff.get("delay", 0.0)) + float(eff.get("stagger", 0.0))
        t0 = float(eff.get("start_t", 0.0)) + delay
        dur = max(0.05, float(eff.get("duration", 0.6)))
        t1 = float(eff.get("end_t", t0 + dur if etype.endswith("_in") or etype.endswith("_out") or "dissolve" in etype or "reveal" in etype or etype == "morph" else scene_dur))
        if local_t < t0:
            if etype.endswith("_in") or etype in ("path_reveal", "stroke_reveal", "mask_reveal"):
                out["opacity"] = 0.0
                out["reveal"] = 0.0
            continue

        loop = bool(eff.get("loop", etype in ("floating", "breathing", "pulsing", "shaking", "vibrating", "wobble", "swinging", "spinning", "orbiting", "blinking", "glowing", "flickering")))
        ping_pong = bool(eff.get("ping_pong", False))
        raw_u = (local_t - t0) / max(0.01, dur)
        if loop and local_t <= t1:
            cyc = raw_u % (2.0 if ping_pong else 1.0)
            u = (2.0 - cyc) if (ping_pong and cyc > 1.0) else cyc
        else:
            u = min(1.0, max(0.0, raw_u))

        eu = _ease_val(u, str(eff.get("easing", "ease_in_out")))
        amp = float(eff.get("intensity", 1.0))

        if etype in ("pop_in", "bounce_in", "elastic_in", "scale_in"):
            e_kind = "elastic" if etype == "elastic_in" else ("bounce" if etype in ("pop_in", "bounce_in") else "ease")
            sv = max(0.02, _ease_val(u, e_kind))
            out["scale_x"] *= sv
            out["scale_y"] *= sv
        elif etype in ("pop_out", "bounce_out", "elastic_out", "scale_out"):
            sv = max(0.0, 1.0 - eu)
            out["scale_x"] *= sv
            out["scale_y"] *= sv
            out["opacity"] *= sv
        elif etype == "fade_in":
            out["opacity"] *= u
        elif etype == "fade_out":
            out["opacity"] *= (1.0 - u)
        elif etype == "slide_in":
            out["dx"] += (1.0 - eu) * float(eff.get("dx", -140.0)) * amp
            out["dy"] += (1.0 - eu) * float(eff.get("dy", 0.0)) * amp
        elif etype == "slide_out":
            out["dx"] += eu * float(eff.get("dx", 140.0)) * amp
            out["dy"] += eu * float(eff.get("dy", 0.0)) * amp
        elif etype == "rotate_in":
            out["rotation"] += (1.0 - eu) * -180.0 * amp
            out["opacity"] *= u
        elif etype == "rotate_out":
            out["rotation"] += eu * 180.0 * amp
            out["opacity"] *= (1.0 - u)
        elif etype == "squash_and_stretch":
            s = math.sin(u * math.tau * 2.0) * 0.22 * amp * (1.0 - 0.4 * u)
            out["scale_x"] *= (1.0 + s)
            out["scale_y"] *= max(0.5, 1.0 - s)
        elif etype == "floating":
            out["dy"] += math.sin((local_t - t0) * 2.2) * 10.0 * amp
        elif etype == "breathing":
            b = math.sin((local_t - t0) * 2.5) * 0.04 * amp
            out["scale_x"] *= (1.0 + b)
            out["scale_y"] *= (1.0 + b)
        elif etype == "pulsing":
            p = abs(math.sin((local_t - t0) * 3.5)) * 0.14 * amp
            out["scale_x"] *= (1.0 + p)
            out["scale_y"] *= (1.0 + p)
        elif etype in ("shaking", "vibrating"):
            freq = 35.0 if etype == "vibrating" else 18.0
            out["dx"] += math.sin((local_t - t0) * freq) * 6.0 * amp
        elif etype in ("wobble", "swinging"):
            out["rotation"] += math.sin((local_t - t0) * 4.0) * 10.0 * amp
        elif etype == "spinning":
            out["rotation"] += (local_t - t0) * 180.0 * amp
        elif etype == "orbiting":
            ang = (local_t - t0) * 2.0 * amp
            rad = float(eff.get("radius", 40.0))
            out["dx"] += math.cos(ang) * rad
            out["dy"] += math.sin(ang) * rad
        elif etype == "blinking":
            out["opacity"] *= (0.25 if int((local_t - t0) * 4.0) % 2 else 1.0)
        elif etype == "glowing":
            out["glow"] = max(out["glow"], (0.5 + 0.5 * math.sin((local_t - t0) * 3.0)) * amp)
        elif etype == "flickering":
            out["opacity"] *= (0.55 + 0.45 * abs(math.sin((local_t - t0) * 17.0)))
        elif etype in ("path_reveal", "stroke_reveal", "mask_reveal"):
            out["reveal"] = min(out["reveal"], eu)
        elif etype in ("dissolve", "particle_dissolve"):
            out["dissolve"] = max(out["dissolve"], eu)
        elif etype == "morph":
            out["morph_u"] = eu
        elif etype == "gravity_fall":
            drop_px = float(eff.get("distance", 220.0)) * amp
            out["dy"] += (u * u - 1.0) * (-drop_px) if eff.get("from_above") else (u * u) * drop_px
        elif etype == "bounce_floor":
            # Mô phỏng nảy trên sàn với hệ số đàn hồi giảm dần
            n_b = max(1, int(eff.get("bounces", 3)))
            bounce_h = float(eff.get("height", 110.0)) * amp
            phase = u * n_b
            b_idx = int(phase)
            frac = phase - b_idx
            decay = 0.55 ** b_idx
            out["dy"] -= abs(math.sin(frac * math.pi)) * bounce_h * decay
        elif etype == "domino_topple":
            target_ang = float(eff.get("angle", 70.0)) * amp
            out["rotation"] += (u * u) * target_ang
    return out


def apply_patch_object_fx(patch: Image.Image, fx_state: dict[str, Any], seed: int = 11) -> Image.Image:
    """Áp dụng mask_reveal / particle_dissolve / opacity lên patch RGBA của object."""
    rev = float(fx_state.get("reveal", 1.0))
    dis = float(fx_state.get("dissolve", 0.0))
    op = float(fx_state.get("opacity", 1.0))
    if rev >= 0.999 and dis <= 0.001 and op >= 0.999:
        return patch

    arr = np.asarray(patch.convert("RGBA"), dtype=np.uint8).copy()
    h, w = arr.shape[:2]
    if rev < 0.999:
        x_cut = max(0, min(w, int(round(w * rev))))
        arr[:, x_cut:, 3] = 0
    if dis > 0.001:
        rng = np.random.default_rng(seed)
        mask = rng.random((h, w)) <= dis
        arr[mask, 3] = 0
    if op < 0.999:
        arr[:, :, 3] = np.clip(arr[:, :, 3].astype(np.float32) * max(0.0, op), 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")

