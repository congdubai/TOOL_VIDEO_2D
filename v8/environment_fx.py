"""V8 Environment FX Engine: 22+ deterministic particle & atmospheric effects with region clipping."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ENVIRONMENT_EFFECT_TYPES: tuple[str, ...] = (
    "rain", "raindrops", "snow", "dust", "fog", "smoke", "steam", "clouds",
    "stars", "sparkle", "lightning", "wind", "falling_leaves", "bubbles",
    "fireflies", "water_ripple", "water_splash", "embers", "confetti",
    "speed_lines", "shockwave", "floating_particles",
    "sunlight_rays", "day_night_cycle", "stress_scribble",
    "inspiration_bulb", "exhaustion_sweat", "confusion_marks",
    "frozen_drops", "lens_streak", "expanding_rings",
)

_COLOR_PRESETS: dict[str, tuple[int, int, int]] = {
    "rain": (195, 222, 255),
    "raindrops": (185, 220, 255),
    "snow": (245, 250, 255),
    "dust": (255, 238, 200),
    "fog": (225, 232, 240),
    "smoke": (180, 185, 195),
    "steam": (240, 244, 248),
    "clouds": (248, 250, 255),
    "stars": (255, 248, 210),
    "sparkle": (255, 242, 165),
    "lightning": (220, 240, 255),
    "wind": (235, 245, 255),
    "falling_leaves": (215, 118, 48),
    "bubbles": (200, 242, 255),
    "fireflies": (235, 255, 120),
    "water_ripple": (190, 232, 255),
    "water_splash": (205, 240, 255),
    "embers": (255, 130, 42),
    "confetti": (255, 110, 150),
    "speed_lines": (245, 248, 255),
    "shockwave": (225, 242, 255),
    "frozen_drops": (207, 224, 255),
    "lens_streak": (255, 230, 204),
    "expanding_rings": (255, 241, 230),
    "floating_particles": (130, 225, 255),
}


def _parse_rgb(val: Any, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        return (int(val[0]) & 255, int(val[1]) & 255, int(val[2]) & 255)
    if isinstance(val, str) and val.startswith("#") and len(val) in (7, 9):
        return (int(val[1:3], 16), int(val[3:5], 16), int(val[5:7], 16))
    return fallback


def _resolve_region(region: Any, out_w: int, out_h: int) -> tuple[int, int, int, int]:
    if isinstance(region, (list, tuple)) and len(region) >= 4:
        rx, ry, rw, rh = [float(v) for v in region[:4]]
        if abs(rx) <= 1.5 and abs(ry) <= 1.5 and abs(rw) <= 1.5 and abs(rh) <= 1.5:
            return (int(rx * out_w), int(ry * out_h), max(4, int(rw * out_w)), max(4, int(rh * out_h)))
        return (int(rx), int(ry), max(4, int(rw)), max(4, int(rh)))
    if isinstance(region, dict):
        return _resolve_region(
            [region.get("x", 0.0), region.get("y", 0.0), region.get("width", 1.0), region.get("height", 1.0)],
            out_w, out_h,
        )
    return (0, 0, out_w, out_h)


def _envelope(t: float, start_t: float, end_t: float, fade_in: float, fade_out: float) -> float:
    if t < start_t or t > end_t:
        return 0.0
    env = 1.0
    if fade_in > 1e-4 and t - start_t < fade_in:
        env = min(env, (t - start_t) / fade_in)
    if fade_out > 1e-4 and end_t - t < fade_out:
        env = min(env, (end_t - t) / fade_out)
    return max(0.0, min(1.0, env))


def render_environment_effect(
    effect: dict[str, Any],
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
    *,
    particle_scale: float = 1.0,
    target_xy: tuple[float, float] | None = None,
) -> Image.Image | None:
    """Render 1 hiệu ứng môi trường deterministic thành layer RGBA (out_w x out_h)."""
    etype = str(effect.get("type", "")).strip().lower()
    if etype not in ENVIRONMENT_EFFECT_TYPES:
        return None
    if not bool(effect.get("enabled", True)):
        return None

    start_t = float(effect.get("start_t", 0.0))
    end_t = float(effect.get("end_t", scene_dur))
    fade_in = float(effect.get("fade_in", 0.0))
    fade_out = float(effect.get("fade_out", 0.0))
    env = _envelope(local_t, start_t, end_t, fade_in, fade_out)
    if env <= 0.005:
        return None

    intensity = max(0.0, min(2.0, float(effect.get("intensity", 1.0))))
    opacity = max(0.0, min(1.0, float(effect.get("opacity", 0.78)))) * env * min(1.2, intensity)
    if opacity <= 0.005:
        return None

    density = max(0.05, min(3.0, float(effect.get("density", 1.0))))
    speed = max(0.05, min(4.0, float(effect.get("speed", 1.0))))
    size_mul = max(0.2, min(4.0, float(effect.get("size", 1.0))))
    spread = max(0.1, min(3.0, float(effect.get("spread", 1.0))))
    gravity = float(effect.get("gravity", 1.0))
    wind = float(effect.get("wind", 0.0))
    direction = float(effect.get("direction", 10.0 if etype == "rain" else 0.0))
    seed = int(effect.get("seed", 42))
    rgb = _parse_rgb(effect.get("color"), _COLOR_PRESETS.get(etype, (255, 255, 255)))

    rx, ry, rw, rh = _resolve_region(effect.get("region"), out_w, out_h)
    if target_xy is not None:
        cx, cy = target_xy[0], target_xy[1]
    else:
        ex_raw, ey_raw = effect.get("x"), effect.get("y")
        cx = (float(ex_raw) * out_w if abs(float(ex_raw)) <= 1.5 else float(ex_raw)) if ex_raw is not None else (rx + rw * 0.5)
        cy = (float(ey_raw) * out_h if abs(float(ey_raw)) <= 1.5 else float(ey_raw)) if ey_raw is not None else (ry + rh * 0.5)

    layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")
    rng = np.random.default_rng(seed)
    t_eff = max(0.0, local_t - start_t)
    count_base = max(6, int(round(48 * density * intensity * particle_scale)))

    if etype == "rain":
        n = max(12, int(count_base * 1.8))
        px = rng.uniform(0, rw, n)
        py0 = rng.uniform(0, rh, n)
        spd = rng.uniform(520, 920, n) * speed * max(0.4, gravity)
        ang_rad = math.radians(direction + wind * 12.0)
        dx = math.sin(ang_rad) * 26.0 * size_mul
        dy = math.cos(ang_rad) * 32.0 * size_mul
        ys = (py0 + spd * t_eff) % (rh + 40) - 20
        xs = (px + math.sin(ang_rad) * spd * t_eff * 0.35) % (rw + 40) - 20
        alpha = int(210 * opacity)
        for i in range(n):
            x0, y0 = float(xs[i]), float(ys[i])
            draw.line([(x0, y0), (x0 - dx, y0 - dy)], fill=(*rgb, alpha), width=max(1, int(round(1.6 * size_mul))))

    elif etype == "raindrops":
        n = max(8, count_base // 2)
        cx_arr = rng.uniform(0, rw, n)
        cy_arr = rng.uniform(0, rh, n)
        phase = rng.uniform(0, 1.0, n)
        for i in range(n):
            u_cyc = (t_eff * speed * 0.8 + phase[i]) % 1.0
            rad = (4.0 + 26.0 * u_cyc) * size_mul
            a = int(190 * opacity * (1.0 - u_cyc))
            if a > 4:
                draw.ellipse([cx_arr[i] - rad, cy_arr[i] - rad * 0.45, cx_arr[i] + rad, cy_arr[i] + rad * 0.45], outline=(*rgb, a), width=2)

    elif etype in ("snow", "dust", "fireflies", "floating_particles", "sparkle"):
        n = max(10, count_base)
        px = rng.uniform(0, rw, n)
        py = rng.uniform(0, rh, n)
        ph = rng.uniform(0, math.tau, n)
        sz = rng.uniform(2.0, 6.0, n) * size_mul
        for i in range(n):
            if etype == "snow":
                y_i = (py[i] + t_eff * 75 * speed * max(0.3, gravity)) % rh
                x_i = (px[i] + math.sin(t_eff * 1.8 + ph[i]) * 24 * spread + wind * t_eff * 60) % rw
                a = int(220 * opacity)
                r = sz[i]
                draw.ellipse([x_i - r, y_i - r, x_i + r, y_i + r], fill=(*rgb, a))
            elif etype in ("fireflies", "sparkle"):
                x_i = (px[i] + math.sin(t_eff * 1.4 * speed + ph[i]) * 36 * spread) % rw
                y_i = (py[i] + math.cos(t_eff * 1.1 * speed + ph[i]) * 28 * spread) % rh
                pulse = 0.25 + 0.75 * abs(math.sin(t_eff * 3.2 + ph[i]))
                a = int(240 * opacity * pulse)
                r = sz[i] * (1.2 if etype == "fireflies" else 1.4)
                draw.ellipse([x_i - r * 1.8, y_i - r * 1.8, x_i + r * 1.8, y_i + r * 1.8], fill=(*rgb, max(10, a // 4)))
                draw.ellipse([x_i - r * 0.7, y_i - r * 0.7, x_i + r * 0.7, y_i + r * 0.7], fill=(*rgb, a))
            else:  # dust / floating_particles
                x_i = (px[i] + (wind * 40 + 18 * math.sin(t_eff * 0.7 + ph[i])) * t_eff * speed * 0.25) % rw
                y_i = (py[i] - t_eff * 22 * speed * (0.4 + 0.6 * (i % 3 == 0))) % rh
                if target_xy is not None:
                    x_i = (cx - rx + math.cos(t_eff * speed + ph[i]) * 140 * spread * rng.uniform(0.3, 1.0)) % rw
                    y_i = (cy - ry + math.sin(t_eff * 0.9 * speed + ph[i]) * 110 * spread) % rh
                a = int(170 * opacity * (0.5 + 0.5 * math.sin(t_eff * 2.0 + ph[i])))
                r = sz[i] * 0.85
                draw.ellipse([x_i - r, y_i - r, x_i + r, y_i + r], fill=(*rgb, a))

    elif etype in ("fog", "smoke", "steam", "clouds"):
        n_blobs = max(6, count_base // 4)
        bx = rng.uniform(0, rw, n_blobs)
        by = rng.uniform(rh * 0.45 if etype == "fog" else 0, rh, n_blobs)
        br = rng.uniform(70, 180, n_blobs) * size_mul
        for i in range(n_blobs):
            dx_m = t_eff * (28.0 + wind * 40.0) * speed
            dy_m = -t_eff * (36.0 if etype in ("smoke", "steam") else 4.0) * speed
            x_i = (bx[i] + dx_m) % (rw + 180) - 90
            y_i = (by[i] + dy_m) % (rh + 140) - 70
            r = br[i]
            a = int(68 * opacity)
            draw.ellipse([x_i - r, y_i - r * 0.55, x_i + r, y_i + r * 0.55], fill=(*rgb, a))
        layer = layer.filter(ImageFilter.GaussianBlur(radius=max(4, int(14 * size_mul))))

    elif etype == "stars":
        n = max(16, count_base)
        sx = rng.uniform(0, rw, n)
        sy = rng.uniform(0, rh * 0.65, n)
        ph = rng.uniform(0, math.tau, n)
        for i in range(n):
            tw = 0.4 + 0.6 * abs(math.sin(t_eff * 2.2 * speed + ph[i]))
            r = (1.4 + (i % 3)) * size_mul
            a = int(230 * opacity * tw)
            draw.ellipse([sx[i] - r, sy[i] - r, sx[i] + r, sy[i] + r], fill=(*rgb, a))

    elif etype == "lightning":
        flash_cyc = (t_eff * speed) % 2.4
        if flash_cyc < 0.18:
            flash_a = int(110 * opacity * (1.0 - flash_cyc / 0.18))
            draw.rectangle([0, 0, rw, rh], fill=(*rgb, flash_a))
            bx = rw * rng.uniform(0.25, 0.75)
            pts = [(bx, 0.0)]
            y_cur = 0.0
            while y_cur < rh * 0.72:
                y_cur += rng.uniform(28, 65)
                bx += rng.uniform(-38, 38) * spread
                pts.append((bx, y_cur))
            draw.line(pts, fill=(255, 255, 255, int(245 * opacity)), width=max(2, int(4 * size_mul)))

    elif etype in ("wind", "speed_lines"):
        n = max(10, count_base // 2)
        ly = rng.uniform(0, rh, n)
        lx0 = rng.uniform(0, rw, n)
        llen = rng.uniform(90, 260, n) * size_mul
        for i in range(n):
            x_i = (lx0[i] + t_eff * 700 * speed) % (rw + 280) - 240
            a = int(165 * opacity)
            draw.line([(x_i, ly[i]), (x_i + llen[i], ly[i])], fill=(*rgb, a), width=max(1, int(2 * size_mul)))

    elif etype in ("falling_leaves", "confetti"):
        n = max(10, count_base // 2)
        px = rng.uniform(0, rw, n)
        py = rng.uniform(0, rh, n)
        ph = rng.uniform(0, math.tau, n)
        palette = [(235, 95, 95), (250, 196, 66), (72, 185, 130), (88, 156, 240)] if etype == "confetti" else [rgb, (195, 92, 35), (225, 165, 50)]
        for i in range(n):
            y_i = (py[i] + t_eff * 130 * speed * max(0.4, gravity)) % rh
            x_i = (px[i] + math.sin(t_eff * 2.5 + ph[i]) * 42 * spread + wind * t_eff * 50) % rw
            col = palette[i % len(palette)]
            w_l = 8 * size_mul
            h_l = 4 * size_mul
            draw.ellipse([x_i - w_l, y_i - h_l, x_i + w_l, y_i + h_l], fill=(*col, int(230 * opacity)))

    elif etype in ("bubbles", "embers"):
        n = max(10, count_base // 2)
        px = rng.uniform(0, rw, n)
        py = rng.uniform(0, rh, n)
        ph = rng.uniform(0, math.tau, n)
        for i in range(n):
            y_i = (py[i] - t_eff * (140 if etype == "embers" else 90) * speed) % rh
            x_i = (px[i] + math.sin(t_eff * 2.1 + ph[i]) * 26 * spread) % rw
            r = rng.uniform(3.0, 9.0) * size_mul
            a = int(210 * opacity)
            if etype == "bubbles":
                draw.ellipse([x_i - r, y_i - r, x_i + r, y_i + r], outline=(*rgb, a), width=2)
            else:
                draw.ellipse([x_i - r * 0.6, y_i - r * 0.6, x_i + r * 0.6, y_i + r * 0.6], fill=(*rgb, a))

    elif etype == "water_splash":
        n = max(12, count_base // 2)
        ang = rng.uniform(-math.pi * 0.9, -math.pi * 0.1, n)
        spd = rng.uniform(90, 240, n) * speed
        ox, oy = cx - rx, cy - ry
        cyc = (t_eff * speed) % 1.2
        for i in range(n):
            xi = ox + math.cos(ang[i]) * spd[i] * cyc
            yi = oy + math.sin(ang[i]) * spd[i] * cyc + 180 * gravity * cyc * cyc
            r = 3.5 * size_mul
            a = int(220 * opacity * max(0.0, 1.0 - cyc / 1.2))
            draw.ellipse([xi - r, yi - r, xi + r, yi + r], fill=(*rgb, a))

    elif etype in ("water_ripple", "shockwave"):
        ox, oy = cx - rx, cy - ry
        max_r = min(rw, rh) * (0.45 if etype == "shockwave" else 0.25) * spread
        for ring in range(2 if etype == "water_ripple" else 1):
            u_r = ((t_eff * speed * 0.9) + ring * 0.45) % 1.0
            rad = 10.0 + max_r * u_r
            a = int(220 * opacity * (1.0 - u_r))
            yr = rad * (0.42 if etype == "water_ripple" else 1.0)
            draw.ellipse([ox - rad, oy - yr, ox + rad, oy + yr], outline=(*rgb, a), width=max(2, int(5 * size_mul * (1.0 - u_r * 0.6))))

    elif etype == "sunlight_rays":
        # Tia nắng xiên buổi sáng quét nhẹ qua khung cửa sổ
        shift_x = math.sin(t_eff * 0.6 * speed) * 28 * spread
        for b in range(4):
            x_top = rw * (0.15 + b * 0.16) + shift_x
            w_b = rw * (0.09 + (b % 2) * 0.04)
            poly = [(x_top, 0), (x_top + w_b, 0), (x_top + w_b + rh * 0.42, rh), (x_top + rh * 0.32, rh)]
            draw.polygon(poly, fill=(255, 244, 198, int((48 - b * 6) * opacity)))

    elif etype == "day_night_cycle":
        u_prog = min(1.0, max(0.0, t_eff / max(0.1, float(scene_dur))))
        u_cy = 0.5 * (1.0 - math.cos(u_prog * math.pi))
        tint = (24, 38, 72, int(95 * (1.0 - u_cy) * opacity)) if u_cy < 0.5 else (255, 224, 168, int(45 * u_cy * opacity))
        draw.rectangle([0, 0, rw, rh], fill=tint)

    elif etype in ("stress_scribble", "confusion_marks", "exhaustion_sweat", "inspiration_bulb"):
        ox, oy = cx - rx, cy - ry
        pulse = 1.0 + 0.08 * math.sin(t_eff * 6.0 * speed)
        if etype == "stress_scribble":
            pts = [(ox + math.cos(k * 0.9 + t_eff * 4) * (14 + (k % 3) * 6) * size_mul, oy + math.sin(k * 1.1) * 10 * size_mul) for k in range(9)]
            draw.line(pts, fill=(220, 48, 48, int(230 * opacity)), width=max(2, int(3 * size_mul)))
        elif etype == "exhaustion_sweat":
            dy_s = ((t_eff * 24 * speed) % 14) * size_mul
            draw.polygon([(ox, oy - 8 * size_mul + dy_s), (ox - 6 * size_mul, oy + 4 * size_mul + dy_s), (ox + 6 * size_mul, oy + 4 * size_mul + dy_s)], fill=(125, 208, 255, int(225 * opacity)))
        elif etype == "inspiration_bulb":
            r_b = 14 * size_mul * pulse
            draw.ellipse([ox - r_b, oy - r_b, ox + r_b, oy + r_b], fill=(255, 232, 92, int(225 * opacity)), outline=(34, 34, 38, int(230 * opacity)), width=2)
        else:
            r_c = 12 * size_mul * pulse
            draw.arc([ox - r_c, oy - r_c, ox + r_c, oy + r_c], start=210, end=40, fill=(45, 55, 72, int(230 * opacity)), width=max(2, int(3 * size_mul)))
            draw.ellipse([ox - 2, oy + r_c * 0.85, ox + 2, oy + r_c * 0.85 + 4], fill=(45, 55, 72, int(230 * opacity)))

    elif etype == "frozen_drops":
        # Hạt nước / bong bóng treo lơ lửng giữa không trung cho khoảnh khắc đóng băng thời gian (time-stop)
        n = max(18, min(90, int(count_base * 1.1)))
        px = rng.uniform(0, rw, n)
        py = rng.uniform(0, rh, n)
        rad_arr = 3.0 + (rng.uniform(0, 1, n) ** 2) * 12.0 * size_mul
        for i in range(n):
            xi = px[i] + math.sin(t_eff * 0.4 * speed + i) * 4.0 * spread
            yi = py[i] + math.cos(t_eff * 0.3 * speed + i) * 4.0 * spread
            r = float(rad_arr[i])
            draw.ellipse([xi - r, yi - r, xi + r, yi + r], fill=(*rgb, int(52 * opacity)), outline=(*rgb, int(145 * opacity)), width=max(1, int(round(r * 0.14))))
            hr = max(1.2, r * 0.24)
            hx, hy = xi - r * 0.34, yi - r * 0.34
            draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(255, 255, 255, int(220 * opacity)))

    elif etype == "lens_streak":
        # Vệt lóa sáng ngang kiểu ống kính anamorphic (lens streak) qua nguồn sáng mạnh
        from PIL import ImageFilter
        ox, oy = cx - rx, cy - ry
        raw_sw = float(effect.get("width", effect.get("streak_width", 0.52)))
        sw = (raw_sw * rw if raw_sw <= 1.5 else raw_sw) * spread
        sh = max(3.0, 5.5 * size_mul)
        flare = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        fdraw = ImageDraw.Draw(flare, "RGBA")
        for mul_w, mul_h, mul_a in ((1.0, 1.4, 0.28), (0.62, 0.85, 0.58), (0.28, 0.45, 0.92)):
            hw = sw * 0.5 * mul_w
            hh = sh * mul_h
            pts = [(ox - hw, oy), (ox, oy - hh), (ox + hw, oy), (ox, oy + hh)]
            fdraw.polygon(pts, fill=(*rgb, int(255 * mul_a * opacity)))
        core_r = max(6.0, sh * 2.4)
        fdraw.ellipse([ox - core_r, oy - core_r * 0.65, ox + core_r, oy + core_r * 0.65], fill=(255, 255, 255, int(230 * opacity)))
        flare = flare.filter(ImageFilter.GaussianBlur(radius=max(1.5, 2.5 * size_mul)))
        layer.alpha_composite(flare)

    elif etype == "expanding_rings":
        # Các vòng sóng đồng tâm lan tỏa khi nhân vật chợt nhận ra điều gì đó hoặc âm vang lời nói
        ox, oy = cx - rx, cy - ry
        n_rings = max(2, int(effect.get("count", effect.get("ring_count", 3))))
        r0 = float(effect.get("r0", 24.0)) * size_mul
        raw_rad = effect.get("radius")
        if raw_rad is not None:
            rv_f = float(raw_rad)
            r1 = (rv_f * min(rw, rh) if rv_f <= 1.5 else rv_f) * spread
        else:
            r1 = float(effect.get("r1", 135.0)) * size_mul * spread
        for k in range(n_rings):
            ph = (t_eff * 1.35 * speed + k / n_rings) % 1.0
            rk = r0 + ph * (r1 - r0)
            ak = int(215 * opacity * (1.0 - ph))
            if ak > 4:
                draw.ellipse([ox - rk, oy - rk, ox + rk, oy + rk], outline=(*rgb, ak), width=max(2, int(2.6 * size_mul)))

    if rx == 0 and ry == 0 and rw == out_w and rh == out_h:
        return layer
    full = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    full.paste(layer, (rx, ry))
    return full

