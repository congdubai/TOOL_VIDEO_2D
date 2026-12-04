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
            # Chu kỳ bước phụ thuộc quãng đường di chuyển để chân không trượt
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


def _draw_sleeve(
    draw: ImageDraw.ImageDraw,
    shoulder: tuple[float, float],
    elbow: tuple[float, float],
    sleeve_w: float,
    outline_w: int,
    fill_color: tuple[int, int, int, int],
    outline_color: tuple[int, int, int, int],
) -> None:
    """Vẽ tay áo ngắn bo tròn theo hướng cánh tay trên."""
    sleeve_end = _lerp_pt(shoulder, elbow, 0.52)
    dx = sleeve_end[0] - shoulder[0]
    dy = sleeve_end[1] - shoulder[1]
    length = max(1e-4, math.hypot(dx, dy))
    nx, ny = -dy / length * sleeve_w * 0.5, dx / length * sleeve_w * 0.5
    poly = [
        (shoulder[0] + nx, shoulder[1] + ny),
        (sleeve_end[0] + nx * 0.92, sleeve_end[1] + ny * 0.92),
        (sleeve_end[0] - nx * 0.92, sleeve_end[1] - ny * 0.92),
        (shoulder[0] - nx, shoulder[1] - ny),
    ]
    draw.polygon(poly, fill=fill_color, outline=outline_color, width=outline_w)


def _draw_shirt_torso(
    draw: ImageDraw.ImageDraw,
    hip: tuple[float, float],
    neck: tuple[float, float],
    torso_angle: float,
    base_h: float,
    ss: int,
    outline_w: int,
    line_color: tuple[int, int, int, int],
) -> None:
    """Vẽ thân áo thun 2D comic tô màu phẳng + dải bóng + viền đen đậm."""
    rad = math.radians(torso_angle)
    px, py = math.cos(rad), math.sin(rad)

    shoulder_half = base_h * 0.082 * ss
    hip_half = base_h * 0.095 * ss

    hem = (hip[0] - math.sin(rad) * (base_h * 0.02 * ss), hip[1] + math.cos(rad) * (base_h * 0.02 * ss))
    top_l = (neck[0] - px * shoulder_half, neck[1] - py * shoulder_half)
    top_r = (neck[0] + px * shoulder_half, neck[1] + py * shoulder_half)
    bot_r = (hem[0] + px * hip_half, hem[1] + py * hip_half)
    bot_l = (hem[0] - px * hip_half, hem[1] - py * hip_half)

    draw.polygon([top_l, top_r, bot_r, bot_l], fill=config.CHARACTER_SHIRT_COLOR)

    shadow_top_r = _lerp_pt(top_l, top_r, 0.30)
    shadow_bot_r = _lerp_pt(bot_l, bot_r, 0.28)
    draw.polygon([top_l, shadow_top_r, shadow_bot_r, bot_l], fill=config.CHARACTER_SHIRT_SHADOW)

    draw.polygon([top_l, top_r, bot_r, bot_l], outline=line_color, width=outline_w)


def _draw_comic_head_and_face(
    draw: ImageDraw.ImageDraw,
    head_center: tuple[float, float],
    head_r: float,
    expression: str,
    outline_w: int,
    line_color: tuple[int, int, int, int],
) -> None:
    """Vẽ đầu tròn trắng cel-shaded + mắt tròng trắng + mí mắt + miệng biểu cảm."""
    cx, cy = head_center

    draw.ellipse(
        [cx - head_r, cy - head_r, cx + head_r, cy + head_r],
        fill=config.CHARACTER_HEAD_SHADOW,
    )
    draw.ellipse(
        [cx - head_r * 0.84, cy - head_r * 0.96, cx + head_r * 0.99, cy + head_r * 0.96],
        fill=config.CHARACTER_HEAD_FILL,
    )
    draw.ellipse(
        [cx - head_r, cy - head_r, cx + head_r, cy + head_r],
        outline=line_color,
        width=outline_w,
    )

    eye_y = cy - head_r * 0.08
    eye_l_x = cx - head_r * 0.06
    eye_r_x = cx + head_r * 0.42
    eye_rx = head_r * 0.19
    eye_ry = head_r * (0.21 if expression == "surprised" else 0.16)
    eye_stroke = max(2, int(outline_w * 0.65))

    for ex in (eye_l_x, eye_r_x):
        bbox = [ex - eye_rx, eye_y - eye_ry, ex + eye_rx, eye_y + eye_ry]
        draw.ellipse(bbox, fill=(255, 255, 255, 255), outline=line_color, width=eye_stroke)

        pupil_r = max(2.0, head_r * (0.06 if expression == "surprised" else 0.075))
        px = ex + eye_rx * 0.25
        py = eye_y + (eye_ry * 0.10 if expression == "neutral" else 0.0)
        draw.ellipse([px - pupil_r, py - pupil_r, px + pupil_r, py + pupil_r], fill=line_color)

        if expression == "neutral":
            lid_y = eye_y - eye_ry * 0.22
            draw.chord(bbox, start=180, end=360, fill=config.CHARACTER_HEAD_FILL, outline=line_color, width=eye_stroke)
            draw.line([ex - eye_rx, lid_y, ex + eye_rx, lid_y], fill=line_color, width=eye_stroke)
        elif expression == "happy":
            draw.arc(
                [ex - eye_rx * 0.9, eye_y, ex + eye_rx * 0.9, eye_y + eye_ry * 1.1],
                start=190,
                end=350,
                fill=line_color,
                width=eye_stroke,
            )

    brow_w = max(2, int(outline_w * 0.65))
    if expression == "sad":
        draw.line(
            [eye_l_x - eye_rx, eye_y - eye_ry * 1.2, eye_l_x + eye_rx * 0.9, eye_y - eye_ry * 1.8],
            fill=line_color,
            width=brow_w,
        )
        draw.line(
            [eye_r_x - eye_rx * 0.9, eye_y - eye_ry * 1.8, eye_r_x + eye_rx, eye_y - eye_ry * 1.2],
            fill=line_color,
            width=brow_w,
        )
    elif expression == "surprised":
        draw.arc(
            [eye_l_x - eye_rx, eye_y - eye_ry * 2.1, eye_l_x + eye_rx, eye_y - eye_ry * 1.2],
            start=190,
            end=350,
            fill=line_color,
            width=brow_w,
        )
        draw.arc(
            [eye_r_x - eye_rx, eye_y - eye_ry * 2.1, eye_r_x + eye_rx, eye_y - eye_ry * 1.2],
            start=190,
            end=350,
            fill=line_color,
            width=brow_w,
        )

    mouth_cx = cx + head_r * 0.18
    mouth_cy = cy + head_r * 0.38
    mouth_w = max(2, int(outline_w * 0.68))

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
            [mouth_cx - head_r * 0.22, mouth_cy - head_r * 0.08, mouth_cx + head_r * 0.22, mouth_cy + head_r * 0.12],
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

    out_w = max(64, int(round(base_h * 1.20)))
    out_h = max(64, int(round(base_h * 1.28)))
    hi_w, hi_h = out_w * ss, out_h * ss

    angles, bob_y = _compute_pose_and_bob(pose, t, scale, distance_px)

    torso_len = base_h * 0.26 * ss
    neck_len = base_h * 0.035 * ss
    head_r = base_h * 0.165 * ss
    upper_arm_len = base_h * 0.16 * ss
    forearm_len = base_h * 0.155 * ss
    thigh_len = base_h * 0.185 * ss
    shin_len = base_h * 0.185 * ss
    stroke_w = max(2, int(round(config.CHARACTER_LINE_WIDTH * scale * ss)))
    outline_w = max(2, int(round(config.CHARACTER_OUTLINE_WIDTH * scale * ss)))
    sleeve_w = stroke_w * 2.1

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

    shoulder_offset = base_h * 0.072 * ss
    torso_rad = math.radians(angles["torso"])
    perp_x = math.cos(torso_rad) * shoulder_offset
    perp_y = math.sin(torso_rad) * shoulder_offset
    l_shoulder = (neck[0] - perp_x, neck[1] - perp_y)
    r_shoulder = (neck[0] + perp_x, neck[1] + perp_y)

    l_elbow = _bone_down(l_shoulder, upper_arm_len, angles["l_arm"])
    l_hand = _bone_down(l_elbow, forearm_len, angles["l_arm"] + angles["l_elbow"])
    r_elbow = _bone_down(r_shoulder, upper_arm_len, angles["r_arm"])
    r_hand = _bone_down(r_elbow, forearm_len, angles["r_arm"] + angles["r_elbow"])

    hip_offset = base_h * 0.042 * ss
    l_hip = (hip[0] - perp_x * (hip_offset / shoulder_offset), hip[1] - perp_y * (hip_offset / shoulder_offset))
    r_hip = (hip[0] + perp_x * (hip_offset / shoulder_offset), hip[1] + perp_y * (hip_offset / shoulder_offset))

    l_knee = (l_hip[0] + l_knee_rel[0], l_hip[1] + l_knee_rel[1])
    l_foot = (l_hip[0] + l_foot_rel[0], l_hip[1] + l_foot_rel[1])
    r_knee = (r_hip[0] + r_knee_rel[0], r_hip[1] + r_knee_rel[1])
    r_foot = (r_hip[0] + r_foot_rel[0], r_hip[1] + r_foot_rel[1])

    shadow_layer = Image.new("RGBA", (hi_w, hi_h), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)
    shadow_rx = base_h * 0.20 * ss
    shadow_ry = base_h * 0.032 * ss
    shadow_draw.ellipse(
        [cx - shadow_rx, ground_y - shadow_ry, cx + shadow_rx, ground_y + shadow_ry],
        fill=config.CHARACTER_SHADOW_COLOR,
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=max(1, int(6 * scale * ss))))

    char_layer = Image.new("RGBA", (hi_w, hi_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(char_layer)
    line_col = config.CHARACTER_LINE_COLOR

    _draw_round_segment(draw, l_shoulder, l_elbow, stroke_w, line_col)
    _draw_round_segment(draw, l_elbow, l_hand, stroke_w, line_col)
    _draw_sleeve(draw, l_shoulder, l_elbow, sleeve_w, outline_w, config.CHARACTER_SHIRT_SHADOW, line_col)
    _draw_round_segment(draw, l_hip, l_knee, stroke_w, line_col)
    _draw_round_segment(draw, l_knee, l_foot, stroke_w, line_col)

    _draw_round_segment(draw, r_hip, r_knee, stroke_w, line_col)
    _draw_round_segment(draw, r_knee, r_foot, stroke_w, line_col)

    _draw_shirt_torso(draw, hip, neck, angles["torso"], base_h, ss, outline_w, line_col)

    _draw_round_segment(draw, r_shoulder, r_elbow, stroke_w, line_col)
    _draw_round_segment(draw, r_elbow, r_hand, stroke_w, line_col)
    _draw_sleeve(draw, r_shoulder, r_elbow, sleeve_w, outline_w, config.CHARACTER_SHIRT_COLOR, line_col)

    hand_r = stroke_w * 0.72
    for hx, hy in (l_hand, r_hand):
        draw.ellipse([hx - hand_r, hy - hand_r, hx + hand_r, hy + hand_r], fill=line_col)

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
