"""Vẽ nhân vật 2D comic stickman bằng code (skeleton + FK + supersampling 4x)."""

from __future__ import annotations

import json
import math

from PIL import Image, ImageDraw, ImageFilter

import config

_POSES_CACHE: dict[str, dict[str, float]] | None = None

_DEFAULT_ANGLES: dict[str, float] = {
    "torso": 0.0,
    "head": 0.0,
    "l_arm": 0.0,
    "l_elbow": 0.0,
    "r_arm": 0.0,
    "r_elbow": 0.0,
    "l_leg": 0.0,
    "l_knee": 0.0,
    "r_leg": 0.0,
    "r_knee": 0.0,
}


def load_poses() -> dict[str, dict[str, float]]:
    """Đọc bảng góc khớp từ poses.json (có cache)."""
    global _POSES_CACHE
    if _POSES_CACHE is None:
        raw = json.loads(config.POSES_FILE.read_text(encoding="utf-8"))
        _POSES_CACHE = {
            name: {k: float(v) for k, v in angles.items()}
            for name, angles in raw.items()
        }
    return _POSES_CACHE


def _ease_in_out(t: float) -> float:
    clamped = max(0.0, min(1.0, t))
    return 0.5 * (1.0 - math.cos(math.pi * clamped))


def interpolate_pose(
    pose_a: dict[str, float],
    pose_b: dict[str, float],
    t: float,
) -> dict[str, float]:
    """Nội suy mượt từng góc khớp giữa 2 pose bằng cosine easing."""
    alpha = _ease_in_out(t)
    keys = set(_DEFAULT_ANGLES) | set(pose_a) | set(pose_b)
    return {
        k: pose_a.get(k, _DEFAULT_ANGLES.get(k, 0.0))
        + (pose_b.get(k, _DEFAULT_ANGLES.get(k, 0.0)) - pose_a.get(k, _DEFAULT_ANGLES.get(k, 0.0)))
        * alpha
        for k in keys
    }


def _compute_pose_and_bob(
    pose: str,
    t: float,
    scale: float,
    distance_px: float,
) -> tuple[dict[str, float], float]:
    """Tính góc khớp tại thời điểm t và độ nhấp nhô (bobbing) theo quãng đường."""
    poses = load_poses()
    bob_y = 0.0

    if pose == "walking":
        walk_a = poses["walk_a"]
        walk_b = poses["walk_b"]
        if distance_px > 1.0:
            stride_px = max(40.0, 95.0 * scale)
            phase = (distance_px / stride_px) * math.pi
        else:
            phase = 2.0 * math.pi * 1.35 * t
        blend = 0.5 * (1.0 + math.sin(phase))
        angles = interpolate_pose(walk_a, walk_b, blend)
        bob_y = -abs(math.cos(phase)) * (6.0 * scale)
        return angles, bob_y

    base = dict(poses.get(pose, poses["idle"]))
    for k, v in _DEFAULT_ANGLES.items():
        base.setdefault(k, v)

    if pose == "waving":
        wave = math.sin(2.0 * math.pi * 2.2 * t)
        base["r_arm"] += wave * 8.0
        base["r_elbow"] += wave * 20.0
    elif pose == "talking":
        base["r_elbow"] += math.sin(2.0 * math.pi * 1.9 * t) * 14.0
        base["l_elbow"] += math.cos(2.0 * math.pi * 1.4 * t) * 10.0
        base["head"] += math.sin(2.0 * math.pi * 1.1 * t) * 3.0
    elif pose == "idle":
        breath = math.sin(2.0 * math.pi * 0.45 * t)
        base["l_arm"] += breath * 2.0
        base["r_arm"] -= breath * 2.0

    return base, bob_y


def _bone_up(origin: tuple[float, float], length: float, angle_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_deg)
    return (origin[0] + length * math.sin(rad), origin[1] - length * math.cos(rad))


def _bone_down(origin: tuple[float, float], length: float, angle_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_deg)
    return (origin[0] + length * math.sin(rad), origin[1] + length * math.cos(rad))


def _lerp_pt(p1: tuple[float, float], p2: tuple[float, float], ratio: float) -> tuple[float, float]:
    return (p1[0] + (p2[0] - p1[0]) * ratio, p1[1] + (p2[1] - p1[1]) * ratio)


def _draw_round_segment(
    draw: ImageDraw.ImageDraw,
    p1: tuple[float, float],
    p2: tuple[float, float],
    width: int,
    color: tuple[int, int, int, int],
) -> None:
    """Vẽ đoạn xương với đầu tròn (round cap) khử răng cưa."""
    draw.line([p1, p2], fill=color, width=width)
    r = width * 0.5
    draw.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=color)
    draw.ellipse([p2[0] - r, p2[1] - r, p2[0] + r, p2[1] + r], fill=color)


def _draw_rounded_limb_cap(
    draw: ImageDraw.ImageDraw,
    center: tuple[float, float],
    radius: float,
    color: tuple[int, int, int, int],
) -> None:
    draw.ellipse(
        [center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius],
        fill=color,
    )


def _quad_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    steps: int = 12,
) -> list[tuple[float, float]]:
    """Lấy mẫu đường cong Bezier bậc 2 mượt mà."""
    pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _sleeve_endpoints(
    shoulder: tuple[float, float],
    elbow: tuple[float, float],
    sleeve_w: float,
    armpit: tuple[float, float],
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Tính (end_top, end_bot, mid_cuff) cho ống tay áo, không bao giờ xoắn ở mọi góc."""
    end = _lerp_pt(shoulder, elbow, 0.48)
    dx, dy = end[0] - shoulder[0], end[1] - shoulder[1]
    ln = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / ln * sleeve_w * 0.48, dx / ln * sleeve_w * 0.48

    p_a = (end[0] + nx, end[1] + ny)
    p_b = (end[0] - nx, end[1] - ny)
    # Điểm gần nách hơn luôn là end_bot, điểm còn lại là end_top
    if math.hypot(p_a[0] - armpit[0], p_a[1] - armpit[1]) <= math.hypot(p_b[0] - armpit[0], p_b[1] - armpit[1]):
        end_bot, end_top = p_a, p_b
    else:
        end_bot, end_top = p_b, p_a

    mid_cuff = (
        (end_top[0] + end_bot[0]) * 0.5 + dx / ln * sleeve_w * 0.06,
        (end_top[1] + end_bot[1]) * 0.5 + dy / ln * sleeve_w * 0.06,
    )
    return end_top, end_bot, mid_cuff


def _draw_pants(
    draw: ImageDraw.ImageDraw,
    l_hip: tuple[float, float],
    r_hip: tuple[float, float],
    l_knee: tuple[float, float],
    r_knee: tuple[float, float],
    l_foot: tuple[float, float],
    r_foot: tuple[float, float],
    pant_w: int,
    outline_w: int,
    line_color: tuple[int, int, int, int],
) -> None:
    """Vẽ quần dài 2D comic (2-pass: viền đen toàn khối -> tô màu ống quần sau & trước)."""
    l_ankle = _lerp_pt(l_knee, l_foot, 0.88)
    r_ankle = _lerp_pt(r_knee, r_foot, 0.88)

    # PASS 1: Viền đen ngoài cho cả cạp quần và 2 ống quần
    _draw_round_segment(draw, l_hip, r_hip, pant_w + outline_w * 2, line_color)
    for hip_pt, knee_pt, ankle_pt in ((l_hip, l_knee, l_ankle), (r_hip, r_knee, r_ankle)):
        _draw_round_segment(draw, hip_pt, knee_pt, pant_w + outline_w * 2, line_color)
        _draw_round_segment(draw, knee_pt, ankle_pt, pant_w + outline_w * 2, line_color)

    # PASS 2: Tô màu ống quần sau (tối hơn nhẹ) rồi cạp quần + ống quần trước
    _draw_round_segment(draw, l_hip, l_knee, pant_w, config.CHARACTER_PANTS_SHADOW)
    _draw_round_segment(draw, l_knee, l_ankle, pant_w, config.CHARACTER_PANTS_SHADOW)
    _draw_round_segment(draw, l_hip, r_hip, pant_w, config.CHARACTER_PANTS_COLOR)
    _draw_round_segment(draw, r_hip, r_knee, pant_w, config.CHARACTER_PANTS_COLOR)
    _draw_round_segment(draw, r_knee, r_ankle, pant_w, config.CHARACTER_PANTS_COLOR)


def _draw_unified_shirt(
    draw: ImageDraw.ImageDraw,
    hip: tuple[float, float],
    neck: tuple[float, float],
    l_shoulder: tuple[float, float],
    r_shoulder: tuple[float, float],
    l_elbow: tuple[float, float],
    r_elbow: tuple[float, float],
    torso_angle: float,
    base_h: float,
    ss: int,
    sleeve_w: int,
    outline_w: int,
    line_color: tuple[int, int, int, int],
) -> None:
    """Vẽ toàn bộ áo thun + 2 tay áo như MỘT đa giác Bezier duy nhất, liền mạch 100%."""
    rad = math.radians(torso_angle)
    ux, uy = math.sin(rad), -math.cos(rad)
    px, py = math.cos(rad), math.sin(rad)

    shoulder_half = base_h * 0.088 * ss
    hem_half = base_h * 0.105 * ss
    torso_len = math.hypot(neck[0] - hip[0], neck[1] - hip[1])

    def pt(up_ratio: float, right_dist: float) -> tuple[float, float]:
        bx = hip[0] + ux * (torso_len * up_ratio)
        by = hip[1] + uy * (torso_len * up_ratio)
        return (bx + px * right_dist, by + py * right_dist)

    c_l = pt(0.96, -shoulder_half * 0.50)
    c_r = pt(0.96, shoulder_half * 0.50)
    sh_l_ctrl = pt(0.94, -shoulder_half * 1.05)
    sh_r_ctrl = pt(0.94, shoulder_half * 1.05)
    armpit_l = pt(0.60, -shoulder_half * 0.92)
    armpit_r = pt(0.60, shoulder_half * 0.92)
    hem_l = pt(0.02, -hem_half)
    hem_r = pt(0.02, hem_half)

    l_top, l_bot, l_cuff = _sleeve_endpoints(l_shoulder, l_elbow, sleeve_w, armpit_l)
    r_top, r_bot, r_cuff = _sleeve_endpoints(r_shoulder, r_elbow, sleeve_w, armpit_r)

    # Một đường bao Bezier khép kín duy nhất cho cả thân áo + 2 tay áo
    shirt_pts = (
        _quad_bezier(c_l, pt(1.00, 0.0), c_r, 8)
        + _quad_bezier(c_r, sh_r_ctrl, r_top, 10)[1:]
        + _quad_bezier(r_top, r_cuff, r_bot, 6)[1:]
        + _quad_bezier(r_bot, _lerp_pt(r_bot, armpit_r, 0.5), armpit_r, 6)[1:]
        + _quad_bezier(armpit_r, pt(0.30, shoulder_half * 0.96), hem_r, 8)[1:]
        + _quad_bezier(hem_r, pt(-0.05, 0.0), hem_l, 10)[1:]
        + _quad_bezier(hem_l, pt(0.30, -shoulder_half * 0.96), armpit_l, 8)[1:]
        + _quad_bezier(armpit_l, _lerp_pt(armpit_l, l_bot, 0.5), l_bot, 6)[1:]
        + _quad_bezier(l_bot, l_cuff, l_top, 6)[1:]
        + _quad_bezier(l_top, sh_l_ctrl, c_l, 10)[1:]
    )

    # Viền đen ngoài duy nhất
    draw.polygon(shirt_pts, fill=line_color)
    draw.line(shirt_pts + [shirt_pts[0]], fill=line_color, width=outline_w * 2, joint="curve")

    # Tô màu vàng liền khối bên trong
    draw.polygon(shirt_pts, fill=config.CHARACTER_SHIRT_COLOR)

    # Dải cel-shadow nhẹ bên trái áo
    shadow_pts = (
        _quad_bezier(c_l, pt(0.96, -shoulder_half * 0.25), pt(0.96, -shoulder_half * 0.22), 4)
        + _quad_bezier(pt(0.96, -shoulder_half * 0.22), pt(0.45, -shoulder_half * 0.48), pt(0.02, -hem_half * 0.45), 8)[1:]
        + [hem_l]
        + _quad_bezier(hem_l, pt(0.30, -shoulder_half * 0.96), armpit_l, 8)[1:]
        + _quad_bezier(armpit_l, _lerp_pt(armpit_l, l_bot, 0.5), l_bot, 6)[1:]
        + _quad_bezier(l_bot, l_cuff, l_top, 6)[1:]
        + _quad_bezier(l_top, sh_l_ctrl, c_l, 10)[1:]
    )
    draw.polygon(shadow_pts, fill=config.CHARACTER_SHIRT_SHADOW)

    # Đường cổ áo U cong mềm
    collar_curve = _quad_bezier(pt(0.95, -shoulder_half * 0.46), pt(0.83, 0.0), pt(0.95, shoulder_half * 0.46), 10)
    draw.line(collar_curve, fill=line_color, width=max(2, int(outline_w * 0.9)), joint="curve")


def _draw_comic_head_and_face(
    draw: ImageDraw.ImageDraw,
    head_center: tuple[float, float],
    head_r: float,
    expression: str,
    outline_w: int,
    line_color: tuple[int, int, int, int],
) -> None:
    """Vẽ đầu tròn trắng cel-shaded + mắt tròng trắng sạch + mí mắt comic + miệng."""
    cx, cy = head_center

    # Đầu tròn trắng + cel-shadow nhẹ bên trái
    draw.ellipse(
        [cx - head_r, cy - head_r, cx + head_r, cy + head_r],
        fill=config.CHARACTER_HEAD_SHADOW,
    )
    draw.ellipse(
        [cx - head_r * 0.85, cy - head_r * 0.96, cx + head_r * 0.99, cy + head_r * 0.96],
        fill=config.CHARACTER_HEAD_FILL,
    )
    draw.ellipse(
        [cx - head_r, cy - head_r, cx + head_r, cy + head_r],
        outline=line_color,
        width=outline_w,
    )

    # Mắt 2D comic lớn, cách đều, có lông mày và má cười nhẹ
    eye_y = cy - head_r * 0.08
    eye_l_x = cx - head_r * 0.08
    eye_r_x = cx + head_r * 0.46
    eye_rx = head_r * 0.21
    eye_ry = head_r * (0.22 if expression == "surprised" else 0.175)
    eye_stroke = max(2, int(outline_w * 0.62))

    for ex in (eye_l_x, eye_r_x):
        bbox = [ex - eye_rx, eye_y - eye_ry, ex + eye_rx, eye_y + eye_ry]
        draw.ellipse(bbox, fill=(255, 255, 255, 255))

        pupil_r = max(2.0, head_r * (0.055 if expression == "surprised" else 0.072))
        px = ex + eye_rx * 0.28
        py = eye_y + (eye_ry * 0.12 if expression == "neutral" else 0.0)
        draw.ellipse([px - pupil_r, py - pupil_r, px + pupil_r, py + pupil_r], fill=line_color)

        if expression == "neutral":
            lid_y = eye_y - eye_ry * 0.18
            draw.chord(bbox, start=185, end=355, fill=config.CHARACTER_HEAD_FILL)
            draw.line([ex - eye_rx * 0.95, lid_y, ex + eye_rx * 0.95, lid_y], fill=line_color, width=eye_stroke)
        elif expression == "happy":
            draw.arc(
                [ex - eye_rx * 0.85, eye_y + eye_ry * 0.1, ex + eye_rx * 0.85, eye_y + eye_ry * 1.1],
                start=190,
                end=350,
                fill=line_color,
                width=eye_stroke,
            )

        draw.ellipse(bbox, outline=line_color, width=eye_stroke)

    # Lông mày phía trên mắt
    brow_w = max(2, int(outline_w * 0.60))
    if expression == "sad":
        draw.line(
            [eye_l_x - eye_rx, eye_y - eye_ry * 1.25, eye_l_x + eye_rx * 0.9, eye_y - eye_ry * 1.85],
            fill=line_color,
            width=brow_w,
        )
        draw.line(
            [eye_r_x - eye_rx * 0.9, eye_y - eye_ry * 1.85, eye_r_x + eye_rx, eye_y - eye_ry * 1.25],
            fill=line_color,
            width=brow_w,
        )
    else:
        brow_lift = 2.15 if expression == "surprised" else 1.80
        for ex in (eye_l_x, eye_r_x):
            draw.arc(
                [ex - eye_rx * 0.85, eye_y - eye_ry * brow_lift, ex + eye_rx * 0.85, eye_y - eye_ry * (brow_lift - 0.9)],
                start=195,
                end=345,
                fill=line_color,
                width=brow_w,
            )

    mouth_cx = cx + head_r * 0.18
    mouth_cy = cy + head_r * 0.40
    mouth_w = max(2, int(outline_w * 0.65))

    if expression == "happy":
        draw.arc(
            [mouth_cx - head_r * 0.28, mouth_cy - head_r * 0.16, mouth_cx + head_r * 0.28, mouth_cy + head_r * 0.18],
            start=10,
            end=170,
            fill=line_color,
            width=mouth_w,
        )
    elif expression == "sad":
        draw.arc(
            [mouth_cx - head_r * 0.24, mouth_cy - head_r * 0.02, mouth_cx + head_r * 0.24, mouth_cy + head_r * 0.26],
            start=195,
            end=345,
            fill=line_color,
            width=mouth_w,
        )
    elif expression == "surprised":
        mr_x = head_r * 0.15
        mr_y = head_r * 0.18
        draw.ellipse(
            [mouth_cx - mr_x, mouth_cy - mr_y, mouth_cx + mr_x, mouth_cy + mr_y],
            fill=(45, 30, 35, 255),
            outline=line_color,
            width=mouth_w,
        )
    else:
        draw.arc(
            [mouth_cx - head_r * 0.20, mouth_cy - head_r * 0.06, mouth_cx + head_r * 0.20, mouth_cy + head_r * 0.10],
            start=15,
            end=165,
            fill=line_color,
            width=mouth_w,
        )


def draw_character(
    pose: str,
    t: float,
    position: tuple[float, float] | list[float] | str,
    scale: float,
    facing: str,
    expression: str,
    distance_px: float = 0.0,
) -> Image.Image:
    """Vẽ nhân vật 2D comic stickman (RGBA) bằng forward kinematics và supersampling 4x."""
    ss = config.CHARACTER_SUPERSAMPLE
    base_h = config.CHARACTER_BASE_HEIGHT * scale

    out_w = max(64, int(round(base_h * 1.25)))
    out_h = max(64, int(round(base_h * 1.32)))
    hi_w, hi_h = out_w * ss, out_h * ss

    angles, bob_y = _compute_pose_and_bob(pose, t, scale, distance_px)

    torso_len = base_h * 0.25 * ss
    neck_len = base_h * 0.008 * ss
    head_r = base_h * 0.175 * ss
    upper_arm_len = base_h * 0.155 * ss
    forearm_len = base_h * 0.15 * ss
    thigh_len = base_h * 0.18 * ss
    shin_len = base_h * 0.18 * ss
    stroke_w = max(2, int(round(config.CHARACTER_LINE_WIDTH * scale * ss)))
    outline_w = max(2, int(round(config.CHARACTER_OUTLINE_WIDTH * scale * ss)))
    sleeve_w = max(4, int(round(stroke_w * 1.9)))

    ground_y = hi_h * 0.88
    cx = hi_w * 0.50

    hip_rel = (0.0, 0.0)
    l_knee_rel = _bone_down(hip_rel, thigh_len, angles["l_leg"])
    l_foot_rel = _bone_down(l_knee_rel, shin_len, angles["l_leg"] + angles["l_knee"])
    r_knee_rel = _bone_down(hip_rel, thigh_len, angles["r_leg"])
    r_foot_rel = _bone_down(r_knee_rel, shin_len, angles["r_leg"] + angles["r_knee"])
    lowest_foot_rel = max(l_foot_rel[1], r_foot_rel[1])

    hip = (cx, ground_y - lowest_foot_rel + bob_y * ss)
    neck = _bone_up(hip, torso_len, angles["torso"])
    head_center = _bone_up(neck, neck_len + head_r, angles["torso"] + angles["head"])

    shoulder_offset = base_h * 0.085 * ss
    torso_rad = math.radians(angles["torso"])
    perp_x = math.cos(torso_rad) * shoulder_offset
    perp_y = math.sin(torso_rad) * shoulder_offset
    # Đặt khớp vai thấp hơn đỉnh cổ áo một chút để vai áo xuôi tự nhiên, không nhô cao hơn cổ
    shoulder_pivot = _lerp_pt(hip, neck, 0.78)
    l_shoulder = (shoulder_pivot[0] - perp_x, shoulder_pivot[1] - perp_y)
    r_shoulder = (shoulder_pivot[0] + perp_x, shoulder_pivot[1] + perp_y)

    l_elbow = _bone_down(l_shoulder, upper_arm_len, angles["l_arm"])
    l_hand = _bone_down(l_elbow, forearm_len, angles["l_arm"] + angles["l_elbow"])
    r_elbow = _bone_down(r_shoulder, upper_arm_len, angles["r_arm"])
    r_hand = _bone_down(r_elbow, forearm_len, angles["r_arm"] + angles["r_elbow"])

    hip_offset = base_h * 0.044 * ss
    l_hip = (hip[0] - perp_x * (hip_offset / shoulder_offset), hip[1] - perp_y * (hip_offset / shoulder_offset))
    r_hip = (hip[0] + perp_x * (hip_offset / shoulder_offset), hip[1] + perp_y * (hip_offset / shoulder_offset))

    l_knee = (l_hip[0] + l_knee_rel[0], l_hip[1] + l_knee_rel[1])
    l_foot = (l_hip[0] + l_foot_rel[0], l_hip[1] + l_foot_rel[1])
    r_knee = (r_hip[0] + r_knee_rel[0], r_hip[1] + r_knee_rel[1])
    r_foot = (r_hip[0] + r_foot_rel[0], r_hip[1] + r_foot_rel[1])

    shadow_layer = Image.new("RGBA", (hi_w, hi_h), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)
    shadow_rx = base_h * 0.21 * ss
    shadow_ry = base_h * 0.032 * ss
    shadow_draw.ellipse(
        [cx - shadow_rx, ground_y - shadow_ry, cx + shadow_rx, ground_y + shadow_ry],
        fill=config.CHARACTER_SHADOW_COLOR,
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=max(1, int(6 * scale * ss))))

    char_layer = Image.new("RGBA", (hi_w, hi_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(char_layer)
    line_col = config.CHARACTER_LINE_COLOR

    # Tay sau & tay trước & chân (vẽ phía sau áo)
    _draw_round_segment(draw, _lerp_pt(l_shoulder, l_elbow, 0.30), l_elbow, stroke_w, line_col)
    _draw_round_segment(draw, l_elbow, l_hand, stroke_w, line_col)
    _draw_round_segment(draw, _lerp_pt(r_shoulder, r_elbow, 0.30), r_elbow, stroke_w, line_col)
    _draw_round_segment(draw, r_elbow, r_hand, stroke_w, line_col)

    # Bàn chân bo tròn hướng về phía nhìn (vẽ trước gấu quần)
    foot_rx = stroke_w * 1.25
    foot_ry = stroke_w * 0.62
    for fx, fy in (l_foot, r_foot):
        draw.ellipse(
            [fx - foot_rx * 0.35, fy - foot_ry * 0.4, fx + foot_rx * 1.45, fy + foot_ry * 1.2],
            fill=line_col,
        )

    if config.ENABLE_CHARACTER_PANTS:
        pant_w = max(4, int(round(stroke_w * 2.1)))
        _draw_pants(draw, l_hip, r_hip, l_knee, r_knee, l_foot, r_foot, pant_w, outline_w, line_col)
    else:
        _draw_round_segment(draw, l_hip, l_knee, stroke_w, line_col)
        _draw_round_segment(draw, l_knee, l_foot, stroke_w, line_col)
        _draw_round_segment(draw, r_hip, r_knee, stroke_w, line_col)
        _draw_round_segment(draw, r_knee, r_foot, stroke_w, line_col)

    # Cổ trắng có viền đen vẽ trước thân áo (để cổ chui tự nhiên từ trong cổ áo lên đầu)
    neck_base = _lerp_pt(hip, neck, 0.90)
    neck_w = max(4, int(round(base_h * 0.052 * ss)))
    _draw_round_segment(draw, neck_base, head_center, neck_w + outline_w * 2, line_col)
    _draw_round_segment(draw, neck_base, head_center, neck_w, config.CHARACTER_HEAD_SHADOW)

    # Áo thun + 2 tay áo vẽ thành 1 khối Bezier duy nhất liền mạch
    _draw_unified_shirt(
        draw,
        hip,
        neck,
        l_shoulder,
        r_shoulder,
        l_elbow,
        r_elbow,
        angles["torso"],
        base_h,
        ss,
        sleeve_w,
        outline_w,
        line_col,
    )

    # Bàn tay tròn
    hand_r = stroke_w * 0.72
    for hx, hy in (l_hand, r_hand):
        _draw_rounded_limb_cap(draw, (hx, hy), hand_r, line_col)

    # Đầu tròn trắng cel-shaded + biểu cảm comic
    _draw_comic_head_and_face(draw, head_center, head_r, expression, outline_w, line_col)

    combined = Image.alpha_composite(shadow_layer, char_layer)
    if facing == "left":
        combined = combined.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    final_img = combined.resize((out_w, out_h), resample=Image.Resampling.LANCZOS)
    final_img.info["anchor"] = (int(round(out_w * 0.50)), int(round(out_h * 0.88)))
    return final_img


def resolve_position_px(
    pos: str | list[float],
    frame_w: int,
    frame_h: int,
) -> tuple[float, float]:
    """Chuyển position ('left'/'center'/'right' hoặc [x, y]) sang tọa độ pixel."""
    if isinstance(pos, str):
        mapping = {
            "left": (0.22 * frame_w, 0.86 * frame_h),
            "center": (0.50 * frame_w, 0.86 * frame_h),
            "right": (0.78 * frame_w, 0.86 * frame_h),
        }
        return mapping.get(pos, mapping["center"])
    return (float(pos[0]) * frame_w, float(pos[1]) * frame_h)


def paste_character(
    frame_rgb: Image.Image,
    char_rgba: Image.Image,
    foot_xy: tuple[float, float],
) -> Image.Image:
    """Dán ảnh nhân vật RGBA lên khung hình nền tại tọa độ bàn chân foot_xy."""
    anchor_x, anchor_y = char_rgba.info.get(
        "anchor", (char_rgba.width // 2, int(char_rgba.height * 0.88))
    )
    paste_x = int(round(foot_xy[0] - anchor_x))
    paste_y = int(round(foot_xy[1] - anchor_y))

    frame_rgba = frame_rgb.convert("RGBA")
    frame_rgba.alpha_composite(char_rgba, dest=(paste_x, paste_y))
    return frame_rgba.convert("RGB")
