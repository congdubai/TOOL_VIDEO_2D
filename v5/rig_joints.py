"""Shared 2D Articulated Joint Renderer (V2) for HERO & NPC rigs.

Upgrades shoulders, elbows, wrists, hips, knees, and neck with crisp two-segment
anatomy while preserving the exact iconic chibi-stickman silhouette and flat-outline style.
"""

from __future__ import annotations

import math
import cairo


def _lerp_pt(a: tuple[float, float], b: tuple[float, float], t: float) -> tuple[float, float]:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _bend_angle_deg(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    """Return interior bend deviation in degrees (0 = straight, 90 = right angle)."""
    v1x, v1y = b[0] - a[0], b[1] - a[1]
    v2x, v2y = c[0] - b[0], c[1] - b[1]
    l1, l2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
    if l1 < 1e-4 or l2 < 1e-4:
        return 0.0
    dot = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (l1 * l2)))
    return math.degrees(math.acos(dot))


def draw_articulated_arm(
    ctx: cairo.Context,
    sh_pt: tuple[float, float],
    el_pt: tuple[float, float],
    ha_pt: tuple[float, float],
    s: float,
    outline_rgb: tuple[float, float, float],
    core_rgb: tuple[float, float, float] = (0.20, 0.22, 0.28),
    arm_w: float = 11.2,
    core_w: float = 5.2,
    sleeve_rgb: tuple[float, float, float] | None = None,
) -> None:
    """Draw structured shoulder -> upper arm -> beveled elbow -> tapered forearm -> wrist."""
    # Tight elbow bevel (0.78 toward elbow) avoids wet-noodle curve while keeping cartoon softness
    p_in = _lerp_pt(sh_pt, el_pt, 0.78)
    p_out = _lerp_pt(el_pt, ha_pt, 0.22)
    bend = _bend_angle_deg(sh_pt, el_pt, ha_pt)

    # Optional subtle shoulder sleeve cap anchoring arm into torso
    if sleeve_rgb is not None:
        cap_end = _lerp_pt(sh_pt, el_pt, 0.22)
        ctx.save()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width((arm_w + 2.4) * s)
        ctx.move_to(*sh_pt)
        ctx.line_to(*cap_end)
        ctx.stroke()
        ctx.set_source_rgb(*sleeve_rgb)
        ctx.set_line_width((arm_w - 3.6) * s)
        ctx.move_to(*sh_pt)
        ctx.line_to(*cap_end)
        ctx.stroke()
        ctx.restore()

    def _trace_arm() -> None:
        ctx.move_to(*sh_pt)
        ctx.line_to(*p_in)
        ctx.curve_to(el_pt[0], el_pt[1], el_pt[0], el_pt[1], p_out[0], p_out[1])
        ctx.line_to(*ha_pt)

    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # Outer silhouette stroke
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(arm_w * s)
    _trace_arm()
    ctx.stroke()

    # Inner limb core (slightly slimmer forearm taper toward wrist)
    ctx.set_source_rgb(*core_rgb)
    ctx.set_line_width(core_w * s)
    ctx.move_to(*sh_pt)
    ctx.line_to(*p_in)
    ctx.curve_to(el_pt[0], el_pt[1], el_pt[0], el_pt[1], p_out[0], p_out[1])
    ctx.stroke()

    ctx.set_line_width(max(2.0, core_w * 0.88) * s)
    ctx.move_to(*p_out)
    ctx.line_to(*ha_pt)
    ctx.stroke()

    # Subtle elbow highlight dot when bent sharply so joint reads clearly
    if bend >= 32.0:
        ctx.arc(el_pt[0], el_pt[1], max(1.4, 2.2 * s), 0.0, 6.2832)
        ctx.set_source_rgba(
            min(1.0, core_rgb[0] + 0.14),
            min(1.0, core_rgb[1] + 0.14),
            min(1.0, core_rgb[2] + 0.16),
            0.55,
        )
        ctx.fill()

    ctx.restore()


def draw_articulated_leg(
    ctx: cairo.Context,
    hip_pt: tuple[float, float],
    knee_pt: tuple[float, float],
    foot_pt: tuple[float, float],
    s: float,
    outline_rgb: tuple[float, float, float],
    core_rgb: tuple[float, float, float] = (0.20, 0.22, 0.28),
    leg_w: float = 14.0,
    core_w: float = 7.2,
) -> float:
    """Draw structured hip -> thigh -> beveled knee -> shin -> ankle. Returns subtle shoe pitch rad."""
    p_in = _lerp_pt(hip_pt, knee_pt, 0.80)
    p_out = _lerp_pt(knee_pt, foot_pt, 0.20)

    def _trace_leg() -> None:
        ctx.move_to(*hip_pt)
        ctx.line_to(*p_in)
        ctx.curve_to(knee_pt[0], knee_pt[1], knee_pt[0], knee_pt[1], p_out[0], p_out[1])
        ctx.line_to(*foot_pt)

    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # Outer silhouette stroke
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(leg_w * s)
    _trace_leg()
    ctx.stroke()

    # Thigh core
    ctx.set_source_rgb(*core_rgb)
    ctx.set_line_width(core_w * s)
    ctx.move_to(*hip_pt)
    ctx.line_to(*p_in)
    ctx.curve_to(knee_pt[0], knee_pt[1], knee_pt[0], knee_pt[1], p_out[0], p_out[1])
    ctx.stroke()

    # Slightly tapered shin core down to ankle
    ctx.set_line_width(max(2.4, core_w * 0.90) * s)
    ctx.move_to(*p_out)
    ctx.line_to(*foot_pt)
    ctx.stroke()
    ctx.restore()

    # Subtle natural shoe tilt from shin angle (clamped so grounded feet stay flat)
    shin_dx = foot_pt[0] - knee_pt[0]
    shin_dy = max(1e-3, foot_pt[1] - knee_pt[1])
    shin_rad = math.atan2(shin_dx, shin_dy)
    return max(-0.22, min(0.22, -shin_rad * 0.35))


def draw_neck_connector(
    ctx: cairo.Context,
    neck_pt: tuple[float, float],
    head_rot_rad: float,
    s: float,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    is_back: bool = False,
) -> None:
    """Draw a clean anatomical neck bridge connecting torso collar to head base in all views."""
    ctx.save()
    ctx.translate(neck_pt[0], neck_pt[1])
    ctx.rotate(head_rot_rad * 0.55)
    nw = (12.5 if is_back else 10.5) * s
    nh = (26.0 if is_back else 18.0) * s
    ctx.move_to(-nw, 6.0 * s)
    ctx.line_to(-nw * 0.88, -nh)
    ctx.line_to(nw * 0.88, -nh)
    ctx.line_to(nw, 6.0 * s)
    ctx.close_path()
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    # Subtle soft chin shadow under head when facing front/side
    if not is_back:
        ctx.save()
        ctx.clip()
        ctx.rectangle(-nw * 1.2, -nh, nw * 2.4, nh * 0.52)
        ctx.set_source_rgba(0.18, 0.20, 0.28, 0.14)
        ctx.fill()
        ctx.restore()
        ctx.move_to(-nw, 6.0 * s)
        ctx.line_to(-nw * 0.88, -nh)
        ctx.line_to(nw * 0.88, -nh)
        ctx.line_to(nw, 6.0 * s)
        ctx.close_path()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(3.4 * s)
    ctx.stroke()
    ctx.restore()

