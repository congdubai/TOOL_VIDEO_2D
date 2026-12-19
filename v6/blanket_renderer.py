"""Bộ dựng hình chăn vải mềm 2D (tái sử dụng cho mọi nhân vật, kích thước giường và tư thế nằm).

Thiết kế theo hình dáng tấm vải rủ thực tế bám theo các mốc cơ thể (cổ, vai/ngực, eo, hông, đầu gối, bàn chân),
có cổ chăn gập lật tự nhiên, 5-6 nếp gấp vải bất đối xứng theo trọng lực, mép rủ lượn sóng và nhịp thở nhẹ.
"""
from __future__ import annotations

import math
from typing import Any

import cairo
from PIL import Image


def _stroke_curve(
    ctx: cairo.Context,
    p0: tuple[float, float],
    c1: tuple[float, float],
    c2: tuple[float, float],
    p1: tuple[float, float],
) -> None:
    ctx.move_to(*p0)
    ctx.curve_to(c1[0], c1[1], c2[0], c2[1], p1[0], p1[1])
    ctx.stroke()


def draw_draped_blanket(
    ctx: cairo.Context,
    *,
    view_w: float = 500.0,
    view_h: float = 260.0,
    coverage: str = "cover_waist",
    body_landmarks: dict[str, tuple[float, float]] | None = None,
    breath_phase: float = 0.0,
    arm_out: bool = False,
    arm_exit_xy: tuple[float, float] | None = None,
    blanket_rgb: tuple[float, float, float] = (0.89, 0.55, 0.42),
    cuff_rgb: tuple[float, float, float] = (0.98, 0.89, 0.81),
    outline_rgb: tuple[float, float, float] = (0.11, 0.11, 0.14),
) -> None:
    """Vẽ tấm chăn vải mềm phủ trên giường trong hệ tọa độ cục bộ (mặc định 500x260)."""
    cov = str(coverage or "cover_waist").strip().lower()
    if cov in ("no_blanket", "none", "off"):
        return

    # Giới hạn vùng phủ trên đệm (mattress: x=44..416, y=134..174)
    bed_foot_x = 415.0 * (view_w / 500.0)
    sx = view_w / 500.0
    sy = view_h / 260.0

    # Tính mép trái (cổ/ngực/chân) dựa theo landmarks thật nếu có, fallback theo coverage
    default_bx = {"cover_legs": 248.0, "cover_chest": 166.0}.get(cov, 174.0) * sx
    if body_landmarks and "neck" in body_landmarks and cov != "cover_legs":
        nx, _ = body_landmarks["neck"]
        # Mép chăn đặt sát dưới cằm/cổ để che kín vai áo
        bx = max(160.0 * sx, min(194.0 * sx, nx + 7.0 * sx))
        if cov == "cover_chest":
            bx = max(154.0 * sx, bx - 6.0 * sx)
    else:
        bx = default_bx

    bw = max(90.0 * sx, bed_foot_x - bx)

    # Nhịp thở nhẹ nâng vùng ngực/vai lên xuống 1.8px
    breath = math.sin(breath_phase)
    breath_chest = -1.8 * sy * breath
    breath_waist = -0.9 * sy * breath

    # Các mốc X đơn điệu tăng dần (tránh tự cắt Bézier gây góc nhọn)
    x_chest = bx + bw * 0.20
    x_waist = bx + bw * 0.38
    x_hip = bx + bw * 0.54
    x_knee = bx + bw * 0.72
    if body_landmarks and "knee" in body_landmarks:
        kx, _ = body_landmarks["knee"]
        x_knee = max(x_hip + 32.0 * sx, min(bx + bw * 0.80, kx))
    x_foot = max(x_knee + 28.0 * sx, bx + bw * 0.88)

    # Các mốc Y đường cong trên mặt chăn (từ cổ -> vai/ngực -> eo -> hông -> đầu gối -> bàn chân)
    y_collar = 89.0 * sy
    y_chest = 81.0 * sy + breath_chest
    y_waist = 88.0 * sy + breath_waist
    y_hip = 86.0 * sy + breath_waist * 0.6
    y_knee = 89.0 * sy
    y_foot = 100.0 * sy

    # Biến dạng nhẹ mép chăn khi có một cánh tay đưa ra ngoài (cầm điện thoại / sách)
    arm_dip = 6.5 * sy if arm_out else 0.0
    if arm_out and arm_exit_xy is not None:
        ax = max(bx + 12.0 * sx, min(x_chest - 6.0 * sx, arm_exit_xy[0]))
    else:
        ax = bx + 22.0 * sx

    y_bot = 169.0 * sy
    y_mattress_edge = 136.0 * sy

    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # 1. Bóng đổ mềm dưới gấu chăn rủ lên thành giường
    ctx.move_to(bx - 2.0 * sx, y_bot - 2.0 * sy)
    ctx.curve_to(bx + bw * 0.25, y_bot + 5.0 * sy, bx + bw * 0.65, y_bot + 5.0 * sy, bx + bw - 3.0 * sx, y_bot - 2.0 * sy)
    ctx.line_to(bx + bw - 4.0 * sx, y_bot + 6.0 * sy)
    ctx.curve_to(bx + bw * 0.65, y_bot + 11.0 * sy, bx + bw * 0.25, y_bot + 11.0 * sy, bx - 2.0 * sx, y_bot + 5.0 * sy)
    ctx.close_path()
    ctx.set_source_rgba(0.08, 0.05, 0.03, 0.20)
    ctx.fill()

    # 2. Hình dáng chính của tấm chăn vải (đường cong đơn điệu mượt, không góc nhọn, không khối ống)
    def _trace_blanket_path() -> None:
        ctx.move_to(bx + 4.0 * sx, y_collar)
        if arm_out:
            ctx.curve_to(ax - 6.0 * sx, y_collar + arm_dip, ax + 6.0 * sx, y_collar + arm_dip * 0.6, x_chest, y_chest)
        else:
            ctx.curve_to(bx + (x_chest - bx) * 0.35, y_collar - 4.0 * sy, bx + (x_chest - bx) * 0.65, y_chest, x_chest, y_chest)
        ctx.curve_to(x_chest + (x_waist - x_chest) * 0.45, y_chest, x_waist - (x_waist - x_chest) * 0.45, y_waist, x_waist, y_waist)
        ctx.curve_to(x_waist + (x_hip - x_waist) * 0.45, y_waist, x_hip - (x_hip - x_waist) * 0.45, y_hip, x_hip, y_hip)
        ctx.curve_to(x_hip + (x_knee - x_hip) * 0.45, y_hip, x_knee - (x_knee - x_hip) * 0.45, y_knee - 1.0 * sy, x_knee, y_knee)
        ctx.curve_to(x_knee + (x_foot - x_knee) * 0.45, y_knee + 2.0 * sy, x_foot - (x_foot - x_knee) * 0.40, y_foot - 2.0 * sy, x_foot, y_foot)
        # Rủ mềm xuống mép cuối đệm
        ctx.curve_to(bx + bw - 8.0 * sx, y_foot + 6.0 * sy, bx + bw + 2.0 * sx, y_mattress_edge - 8.0 * sy, bx + bw + 1.0 * sx, y_mattress_edge + 12.0 * sy)
        ctx.curve_to(bx + bw + 1.0 * sx, y_bot - 10.0 * sy, bx + bw - 2.0 * sx, y_bot - 3.0 * sy, bx + bw - 6.0 * sx, y_bot - 1.0 * sy)
        # Gấu chăn dưới lượn sóng mềm 3 nhịp theo trọng lực
        ctx.curve_to(bx + bw * 0.78, y_bot + 3.5 * sy, bx + bw * 0.62, y_bot - 1.5 * sy, bx + bw * 0.48, y_bot + 2.0 * sy)
        ctx.curve_to(bx + bw * 0.34, y_bot + 4.5 * sy, bx + bw * 0.18, y_bot - 1.0 * sy, bx - 4.0 * sx, y_bot - 1.0 * sy)
        # Mép trái rủ xuống thành đệm (taper tự nhiên, không đóng vòng bầu dục)
        ctx.curve_to(bx - 6.0 * sx, y_bot - 18.0 * sy, bx - 3.0 * sx, y_collar + 22.0 * sy, bx + 4.0 * sx, y_collar)
        ctx.close_path()

    _trace_blanket_path()
    ctx.set_source_rgb(*blanket_rgb)
    ctx.fill()

    # 3. Tô bóng chất liệu vải lì (vùng sáng nhẹ trên đỉnh ngực/gối + vùng tối phần rủ xuống thành đệm)
    ctx.save()
    _trace_blanket_path()
    ctx.clip()

    # Bóng rủ phần mặt đứng đệm phía dưới
    grad_drape = cairo.LinearGradient(0, 128.0 * sy, 0, y_bot + 4.0 * sy)
    grad_drape.add_color_stop_rgba(0.0, 0.45, 0.20, 0.12, 0.0)
    grad_drape.add_color_stop_rgba(0.45, 0.45, 0.20, 0.12, 0.16)
    grad_drape.add_color_stop_rgba(1.0, 0.36, 0.15, 0.09, 0.34)
    ctx.set_source(grad_drape)
    ctx.paint()

    # Ánh sáng vải mềm dọc sống ngực -> đầu gối (không bóng nhựa)
    ctx.move_to(x_chest - 10.0 * sx, y_chest + 6.0 * sy)
    ctx.curve_to(x_waist, y_waist + 7.0 * sy, x_hip + 10.0 * sx, y_hip + 6.0 * sy, x_knee + 12.0 * sx, y_knee + 9.0 * sy)
    ctx.curve_to(x_knee - 6.0 * sx, y_knee + 18.0 * sy, x_waist, y_waist + 17.0 * sy, x_chest - 8.0 * sx, y_chest + 16.0 * sy)
    ctx.close_path()
    ctx.set_source_rgba(1.0, 0.92, 0.85, 0.22)
    ctx.fill()

    # Bóng đổ nhẹ bên dưới cổ chăn gập
    ctx.move_to(bx - 4.0 * sx, y_collar + 18.0 * sy)
    ctx.curve_to(bx + 18.0 * sx, y_collar + 22.0 * sy, bx + 34.0 * sx, y_collar + 14.0 * sy, bx + 40.0 * sx, y_collar + 4.0 * sy)
    ctx.line_to(bx + 44.0 * sx, y_collar + 11.0 * sy)
    ctx.curve_to(bx + 32.0 * sx, y_collar + 26.0 * sy, bx + 14.0 * sx, y_collar + 30.0 * sy, bx - 4.0 * sx, y_collar + 24.0 * sy)
    ctx.close_path()
    ctx.set_source_rgba(0.38, 0.16, 0.10, 0.24)
    ctx.fill()

    # Đường may viền mảnh dọc gấu dưới
    ctx.set_source_rgba(0.35, 0.18, 0.12, 0.35)
    ctx.set_line_width(1.2 * sx)
    ctx.set_dash([4.0 * sx, 3.0 * sx])
    ctx.move_to(bx + 2.0 * sx, y_bot - 6.5 * sy)
    ctx.curve_to(bx + bw * 0.35, y_bot - 3.5 * sy, bx + bw * 0.68, y_bot - 7.0 * sy, bx + bw - 8.0 * sx, y_bot - 6.5 * sy)
    ctx.stroke()
    ctx.set_dash([])
    ctx.restore()

    # Viền ngoài chăn mảnh, sạch (giảm độ dày tránh cảm giác khối cứng)
    _trace_blanket_path()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(2.5 * sx)
    ctx.stroke()

    # 4. 5 nếp gấp vải cong bất đối xứng theo hình dáng cơ thể & hướng trọng lực
    ctx.set_source_rgba(0.42, 0.19, 0.12, 0.42)
    ctx.set_line_width(1.8 * sx)
    # Nếp 1: nếp chéo từ vùng vai/ngực rủ xuống giữa thân
    _stroke_curve(
        ctx,
        (bx + 26.0 * sx, y_collar + 24.0 * sy),
        (bx + 38.0 * sx, y_collar + 34.0 * sy),
        (bx + 54.0 * sx, y_collar + 41.0 * sy),
        (bx + 70.0 * sx, y_collar + 44.0 * sy),
    )
    # Nếp 2: nếp cong mềm tại phần eo hơi trũng
    _stroke_curve(
        ctx,
        (x_waist - 10.0 * sx, y_waist + 16.0 * sy),
        (x_waist + 2.0 * sx, y_waist + 28.0 * sy),
        (x_waist + 16.0 * sx, y_waist + 33.0 * sy),
        (x_waist + 28.0 * sx, y_waist + 31.0 * sy),
    )
    # Nếp 3: nếp rủ dọc theo trọng lực từ hông xuống gần gấu chăn
    _stroke_curve(
        ctx,
        (x_hip + 4.0 * sx, y_hip + 26.0 * sy),
        (x_hip + 10.0 * sx, y_hip + 42.0 * sy),
        (x_hip + 18.0 * sx, y_bot - 16.0 * sy),
        (x_hip + 22.0 * sx, y_bot - 8.0 * sy),
    )
    # Nếp 4: nếp căng nhẹ qua đầu gối
    _stroke_curve(
        ctx,
        (x_knee - 18.0 * sx, y_knee + 16.0 * sy),
        (x_knee - 4.0 * sx, y_knee + 11.0 * sy),
        (x_knee + 10.0 * sx, y_knee + 14.0 * sy),
        (x_knee + 22.0 * sx, y_knee + 24.0 * sy),
    )
    # Nếp 5: nếp rủ nhẹ gần vùng bàn chân
    _stroke_curve(
        ctx,
        (x_foot - 24.0 * sx, y_foot + 15.0 * sy),
        (x_foot - 14.0 * sx, y_foot + 26.0 * sy),
        (x_foot - 8.0 * sx, y_foot + 38.0 * sy),
        (x_foot - 4.0 * sx, y_bot - 11.0 * sy),
    )
    if arm_out:
        # Nếp nhăn nhỏ tại khe cổ chăn nơi cánh tay đưa ra ngoài
        _stroke_curve(
            ctx,
            (ax - 6.0 * sx, y_collar + arm_dip + 4.0 * sy),
            (ax + 4.0 * sx, y_collar + arm_dip + 12.0 * sy),
            (ax + 12.0 * sx, y_collar + arm_dip + 15.0 * sy),
            (ax + 20.0 * sx, y_collar + arm_dip + 14.0 * sy),
        )

    # 5. Mép cổ chăn gập lật mềm (dạng góc vải gập xuống trên ngực, KHÔNG phải vòng bầu dục đóng)
    def _trace_collar_lapel() -> None:
        ctx.move_to(bx + 3.0 * sx, y_collar)
        if arm_out:
            ctx.curve_to(ax - 8.0 * sx, y_collar + arm_dip, ax + 6.0 * sx, y_collar + arm_dip * 0.7, bx + 38.0 * sx, y_chest + 3.0 * sy)
        else:
            ctx.curve_to(bx + 16.0 * sx, y_collar - 5.0 * sy, bx + 28.0 * sx, y_chest - 1.0 * sy, bx + 38.0 * sx, y_chest + 3.0 * sy)
        ctx.curve_to(bx + 30.0 * sx, y_collar + 14.0 * sy, bx + 16.0 * sx, y_collar + 21.0 * sy, bx - 3.5 * sx, y_collar + 19.0 * sy)
        ctx.curve_to(bx - 4.5 * sx, y_collar + 10.0 * sy, bx - 1.5 * sx, y_collar + 3.0 * sy, bx + 3.0 * sx, y_collar)
        ctx.close_path()

    _trace_collar_lapel()
    ctx.set_source_rgb(*cuff_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(2.2 * sx)
    ctx.stroke()

    # Đường chỉ may mảnh trên mép gập cổ chăn
    ctx.set_source_rgba(0.45, 0.25, 0.16, 0.32)
    ctx.set_line_width(1.1 * sx)
    ctx.set_dash([3.0 * sx, 2.5 * sx])
    _stroke_curve(
        ctx,
        (bx + 1.0 * sx, y_collar + 14.5 * sy),
        (bx + 14.0 * sx, y_collar + 16.0 * sy),
        (bx + 26.0 * sx, y_collar + 11.0 * sy),
        (bx + 33.0 * sx, y_chest + 5.5 * sy),
    )
    ctx.set_dash([])
    ctx.restore()


_BLANKET_PATCH_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def render_blanket_world_patch(
    width_px: int,
    height_px: int,
    *,
    flip_x: bool = False,
    coverage: str = "cover_waist",
    body_landmarks: dict[str, tuple[float, float]] | None = None,
    breath_phase: float = 0.0,
    arm_out: bool = False,
    arm_exit_xy: tuple[float, float] | None = None,
) -> Image.Image:
    """Render ảnh RGBA của tấm chăn khớp kích thước prop giường (có cache lượng tử hóa nhịp thở)."""
    w = max(32, int(width_px))
    h = max(32, int(height_px))
    q_breath = int(round((breath_phase % (2.0 * math.pi)) / (2.0 * math.pi) * 24.0)) % 24
    lm_key = tuple(
        (k, round(float(v[0]), 0), round(float(v[1]), 0))
        for k, v in sorted((body_landmarks or {}).items())
    )
    arm_key = (round(float(arm_exit_xy[0]), 0), round(float(arm_exit_xy[1]), 0)) if arm_exit_xy is not None else None
    ckey = (w, h, bool(flip_x), str(coverage), lm_key, q_breath, bool(arm_out), arm_key)
    cached = _BLANKET_PATCH_CACHE.get(ckey)
    if cached is not None:
        return cached.copy()

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.save()
    if flip_x:
        ctx.translate(w, 0)
        ctx.scale(-w / 500.0, h / 260.0)
    else:
        ctx.scale(w / 500.0, h / 260.0)

    # Quy đổi landmarks từ pixel patch (0..w, 0..h) về hệ 500x260
    scaled_lm: dict[str, tuple[float, float]] | None = None
    if body_landmarks:
        scaled_lm = {}
        for k, (lx, ly) in body_landmarks.items():
            vx = (w - lx) * (500.0 / w) if flip_x else lx * (500.0 / w)
            vy = ly * (260.0 / h)
            scaled_lm[k] = (vx, vy)
    scaled_arm = None
    if arm_exit_xy is not None:
        ax = (w - arm_exit_xy[0]) * (500.0 / w) if flip_x else arm_exit_xy[0] * (500.0 / w)
        ay = arm_exit_xy[1] * (260.0 / h)
        scaled_arm = (ax, ay)

    draw_draped_blanket(
        ctx,
        view_w=500.0,
        view_h=260.0,
        coverage=coverage,
        body_landmarks=scaled_lm,
        breath_phase=breath_phase,
        arm_out=arm_out,
        arm_exit_xy=scaled_arm,
    )
    ctx.restore()
    buf = bytes(surf.get_data())
    out_img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).copy()
    if len(_BLANKET_PATCH_CACHE) > 128:
        _BLANKET_PATCH_CACHE.clear()
    _BLANKET_PATCH_CACHE[ckey] = out_img
    return out_img.copy()
