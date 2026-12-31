"""Rig vector chính thức của Main Character (HERO — Chibi + Stickman theo ảnh tham chiếu).

Lớp ngoại hình (Appearance) tách biệt hoàn toàn khỏi lớp xương & chuyển động (v5.skeleton).
"""
from __future__ import annotations

import json
import math
from typing import Any

import cairo
from PIL import Image

import character as v4_char
import config
import style as style_lib
from v5.clothing import draw_torso_with_clothing, get_body_shape, normalize_clothing_style
from v5.cartoon_hands_v911 import HAND_LIBRARY_VERSION as _HAND_LIB_VER, draw_cartoon_hand_v911

RENDERER_VERSION = "V9.11"
from v5.skeleton import SkeletonDimensions, draw_skeleton_debug_overlay, resolve_speed_multiplier, solve_skeleton

_CHAR_DIR = config.ASSETS_DIR / "characters" / "main_character"


def _load_json(name: str) -> dict[str, Any]:
    p = _CHAR_DIR / name
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def _hex_to_rgb01(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _draw_main_hair(
    ctx: cairo.Context,
    cx: float,
    cy: float,
    s: float,
    head_rot_rad: float,
    hair_rgb: tuple[float, float, float],
    hi_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    view: str,
) -> None:
    """Vẽ mái tóc đen hơi rối vuốt lệch đúng chuẩn ảnh tham chiếu (hỗ trợ 5 góc nhìn)."""
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(head_rot_rad)
    ctx.scale(s, s)

    if view == "back":
        # Tóc sau đầu đặc trưng của Hero (nhọn rối ở đỉnh & hai bên, gáy gọn hở cổ, có vệt highlight)
        ctx.move_to(-84, 34)
        ctx.curve_to(-100, 4, -92, -32, -92, -32)
        ctx.line_to(-104, -28)
        ctx.curve_to(-108, -52, -82, -70, -82, -70)
        ctx.curve_to(-96, -82, -86, -100, -86, -100)
        ctx.curve_to(-66, -82, -46, -98, -46, -98)
        ctx.curve_to(-12, -124, 24, -104, 24, -104)
        ctx.line_to(18, -118)
        ctx.curve_to(48, -116, 62, -86, 62, -86)
        ctx.curve_to(90, -100, 106, -60, 106, -60)
        ctx.line_to(92, -58)
        ctx.curve_to(108, -24, 94, 10, 84, 34)
        ctx.curve_to(64, 62, 30, 68, 0, 66)
        ctx.curve_to(-30, 68, -64, 62, -84, 34)
        ctx.close_path()
        ctx.set_source_rgb(*hair_rgb)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(6.0)
        ctx.stroke()
        ctx.set_source_rgb(*hi_rgb)
        ctx.set_line_width(4.4)
        ctx.move_to(-66, -54)
        ctx.curve_to(-32, -74, 26, -74, 62, -52)
        ctx.stroke()
        ctx.move_to(-48, -24)
        ctx.curve_to(-16, -34, 18, -34, 48, -22)
        ctx.stroke()
        ctx.restore()
        return

    ctx.move_to(-85, 11)
    ctx.curve_to(-101, -11, -89, -39, -89, -39)
    ctx.line_to(-102, -32)
    ctx.curve_to(-108, -52, -81, -69, -81, -69)
    ctx.curve_to(-98, -78, -91, -97, -91, -97)
    ctx.curve_to(-75, -76, -55, -92, -55, -92)
    ctx.curve_to(-17, -126, 21, -101, 21, -101)
    ctx.line_to(15, -116)
    ctx.curve_to(45, -115, 59, -84, 59, -84)
    ctx.curve_to(88, -102, 107, -62, 107, -62)
    ctx.line_to(92, -63)
    ctx.curve_to(113, -28, 87, 3, 87, 3)
    ctx.curve_to(85, -22, 60, -47, 60, -47)
    ctx.curve_to(49, -59, 43, -65, 43, -65)
    ctx.curve_to(22, -25, -15, -29, -15, -29)
    ctx.line_to(-3, -48)
    ctx.curve_to(-34, -22, -59, -37, -59, -37)
    ctx.curve_to(-71, -17, -75, 9, -75, 9)
    ctx.close_path()

    ctx.set_source_rgb(*hair_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(6.0)
    ctx.stroke()

    ctx.set_source_rgb(*hi_rgb)
    ctx.set_line_width(4.5)
    ctx.move_to(-77, -69)
    ctx.curve_to(-47, -65, -26, -89, -26, -89)
    ctx.curve_to(4, -109, 27, -90, 27, -90)
    ctx.stroke()
    ctx.move_to(42, -86)
    ctx.curve_to(62, -78, 73, -60, 73, -60)
    ctx.stroke()
    ctx.restore()


def draw_main_character(
    *,
    pose: str = "static",
    expression: str = "neutral",
    t: float = 0.0,
    scale: float = 1.0,
    facing: str = "front",
    distance_px: float = 0.0,
    scene_u: float = 0.0,
    prev_pose: str | None = None,
    pose_blend: float = 1.0,
    speaking: bool = False,
    hold: dict[str, str] | None = None,
    mouth_open_override: float | None = None,
    is_sitting: bool = False,
    idle_config: dict[str, Any] | None = None,
    joint_overrides: dict[str, float] | None = None,
    shirt_color_override: str | None = None,
    clothing_style: str | None = None,
    debug_skeleton: bool = False,
    walk_speed: float | str | None = None,
    ik_targets: dict[str, tuple[float, float]] | None = None,
    l_hand_gesture: str | None = None,
    r_hand_gesture: str | None = None,
    limb_visibility: dict[str, Any] | None = None,
    hand_lod: str = "auto",
    gaze_vector: tuple[float, float] | None = None,
) -> tuple[Image.Image, dict[str, tuple[float, float]]]:
    """Vẽ Main Character vector rig đầy đủ khớp nối FK, trả về (PIL.Image RGBA, local_anchors)."""
    del speaking
    char_meta = _load_json("character.json")
    expressions = _load_json("expressions.json")

    colors = char_meta.get("colors", {})
    skin_rgb = _hex_to_rgb01(colors.get("skin", "#ffffff"))
    shadow_face_rgb = _hex_to_rgb01(colors.get("skin_shadow", "#dcdde5"))
    hair_rgb = _hex_to_rgb01(colors.get("hair", "#292929"))
    hair_hi_rgb = _hex_to_rgb01(colors.get("hair_highlight", "#555555"))
    outline_rgb = _hex_to_rgb01(colors.get("outline", "#111111"))
    shirt_rgb = _hex_to_rgb01(shirt_color_override or colors.get("shirt", "#eab308"))
    cheek_rgb = _hex_to_rgb01(colors.get("cheeks", "#f5b0b8"))
    shoe_rgb = _hex_to_rgb01(colors.get("shoes", "#292929"))
    sole_rgb = _hex_to_rgb01(colors.get("shoe_sole", "#ffffff"))

    icfg = idle_config or {}
    is_static = (pose == "static") or (icfg.get("idle_enabled") is False)
    blink_enabled = bool(icfg.get("blink_enabled", True)) and not is_static
    blink_interval = float(icfg.get("blink_interval", 3.6))

    base_h = config.CHARACTER_BASE_HEIGHT * scale
    s = base_h / 380.0
    w = max(260, int(round(base_h * 1.45)))
    h = max(300, int(round(base_h * 1.50)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    cx = w * 0.5
    ground_y = h * 0.88

    # Khi đi/chạy ở góc nghiêng/3-4, thu hẹp hông và vai để tay chân đánh theo mặt phẳng di chuyển, không bắt chéo chữ X trước ngực
    _walk_set = {
        "walking", "running", "walk_with_phone", "walk_with_book", "walk_with_cup", "walk_with_bag",
        "walk_carrying", "start_walk", "stop_walk", "idle_to_walk", "walk_to_idle",
        "slow_walk", "tired_walk", "sad_walk", "confident_walk",
    }
    is_locomotion = pose in _walk_set
    c_style = normalize_clothing_style(clothing_style or colors.get("clothing_style", "tshirt"))
    b_spec = get_body_shape("standard", c_style)

    eff_facing = str(facing or "front").strip().lower()
    if pose == "facing_back":
        eff_facing = "back"
    elif pose == "facing_front":
        eff_facing = "front"
    elif pose == "three_quarter_left":
        eff_facing = "three_quarter_left"
    elif pose == "three_quarter_right":
        eff_facing = "three_quarter_right"
    elif pose == "side_left":
        eff_facing = "left"
    elif pose == "side_right":
        eff_facing = "right"

    is_left_flip = eff_facing in ("left", "three_quarter_left", "side_left")
    if eff_facing in ("three_quarter", "three_quarter_left", "three_quarter_right"):
        render_facing = "three_quarter"
    elif eff_facing in ("left", "right", "side_left", "side_right"):
        render_facing = "right"
    elif is_locomotion and eff_facing == "front":
        render_facing = "three_quarter"
    else:
        render_facing = eff_facing

    is_profile_view = render_facing in ("right", "three_quarter")
    if pose == "cycling" and is_profile_view:
        profile_shoulder_dx = 6.0 * s
    elif is_locomotion and is_profile_view:
        profile_shoulder_dx = 10.0 * s
    else:
        profile_shoulder_dx = b_spec.shoulder_dx * s
    dims = SkeletonDimensions(
        torso_len=94.0 * s,
        shoulder_dx=profile_shoulder_dx,
        shoulder_up=76.0 * s,
        hip_dx=(6.0 if pose == "cycling" else (11.0 if is_locomotion else 20.0)) * s,
        upper_arm_len=46.0 * s,
        forearm_len=43.0 * s,
        thigh_len=55.0 * s,
        shin_len=55.0 * s,
        shoe_sole_offset=10.0 * s,
        head_offset=60.0 * s,
    )

    speed_mult = resolve_speed_multiplier(walk_speed, default=1.45)
    skel = solve_skeleton(
        pose=pose,
        t=t,
        scale=scale,
        cx=cx,
        ground_y=ground_y,
        dims=dims,
        distance_px=distance_px,
        scene_u=scene_u,
        prev_pose=prev_pose,
        pose_blend=pose_blend,
        is_static=is_static,
        is_sitting_override=is_sitting,
        joint_overrides=joint_overrides,
        walk_speed=speed_mult,
        ik_targets=ik_targets,
        hold=hold,
    )

    lv = limb_visibility or {}
    def _vis(key: str) -> bool:
        val = lv.get(key, True)
        return val is not False and str(val).lower() != "hidden"

    # 1. Bóng đổ dưới chân (bỏ qua khi đang nằm trên giường để tránh bóng loang trên gối/đệm)
    from v5.skeleton import _BED_LYING_POSES
    if pose not in _BED_LYING_POSES and _vis("shadow"):
        sh_scale = max(0.35, 1.0 - 0.55 * skel.jump_norm)
        ctx.save()
        ctx.translate(cx, ground_y + 4 * s)
        ctx.scale(105 * s * sh_scale, 12 * s * sh_scale)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgba(0.6, 0.6, 0.6, 0.28 * sh_scale)
        ctx.fill()

    # 2. Chân stickman đen đặc trưng của HERO + Giày thể thao đen đế trắng
    outline_w = 3.6 * s

    is_barefoot = (lv.get("shoes") is False) or (pose in ("sleeping", "sleeping_on_back", "sleeping_on_side", "lying", "lying_on_back", "lying_on_side", "lying_on_stomach", "lying_with_phone", "lying_with_phone_two_hands", "lying_with_book", "resting_on_bed", "reclining_on_bed"))

    def _draw_leg(hip_pt: tuple[float, float], knee_pt: tuple[float, float], foot_pt: tuple[float, float], side_dir: float, show_foot: bool = True) -> tuple[float, float]:
        # Chân vector semi-flat mượt (Bezier qua khớp gối, viền ngoài + lõi sắc nét)
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(14.0 * s)
        ctx.move_to(*hip_pt)
        ctx.curve_to(knee_pt[0], knee_pt[1], knee_pt[0], knee_pt[1], foot_pt[0], foot_pt[1])
        ctx.stroke()
        ctx.set_source_rgb(0.20, 0.22, 0.28)
        ctx.set_line_width(7.2 * s)
        ctx.move_to(*hip_pt)
        ctx.curve_to(knee_pt[0], knee_pt[1], knee_pt[0], knee_pt[1], foot_pt[0], foot_pt[1])
        ctx.stroke()

        if show_foot:
            if is_barefoot:
                # Chân trần / tất trắng bo tròn khi ngủ hoặc ở trên giường
                ctx.save()
                ctx.translate(foot_pt[0] + side_dir * 2 * s, foot_pt[1] + 2 * s)
                ctx.scale(10.0 * s, 6.5 * s)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgb(*skin_rgb)
                ctx.fill_preserve()
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(3.2 * s)
                ctx.stroke()
            else:
                # Giày đen đế trắng
                ctx.save()
                ctx.translate(foot_pt[0] + side_dir * 3 * s, foot_pt[1] + 6 * s)
                if side_dir < 0:
                    ctx.scale(-s, s)
                else:
                    ctx.scale(s, s)
                ctx.move_to(-20, -9)
                ctx.curve_to(-5, -21, 17, -9, 21, 11)
                ctx.curve_to(0, 18, -24, 11, -20, -9)
                ctx.close_path()
                ctx.set_source_rgb(*shoe_rgb)
                ctx.fill_preserve()
                ctx.set_source_rgb(*outline_rgb)
                ctx.set_line_width(3.8)
                ctx.stroke()
                ctx.set_source_rgb(*sole_rgb)
                ctx.set_line_width(3.6)
                ctx.move_to(-19, 8)
                ctx.curve_to(0, 15, 18, 8, 18, 8)
                ctx.stroke()
                ctx.restore()
        return (foot_pt[0], foot_pt[1] + dims.shoe_sole_offset)

    l_shoe_dir = -1.0 if render_facing == "front" else 1.0
    r_shoe_dir = 1.0
    l_foot_pt = _draw_leg(skel.l_hip, skel.l_knee, skel.l_foot, l_shoe_dir, show_foot=_vis("left_foot")) if _vis("left_leg") else skel.l_foot
    r_foot_pt = _draw_leg(skel.r_hip, skel.r_knee, skel.r_foot, r_shoe_dir, show_foot=_vis("right_foot")) if _vis("right_leg") else skel.r_foot

    arm_w = 11.2 * s

    def _draw_arm_line(sh_pt: tuple[float, float], el_pt: tuple[float, float], ha_pt: tuple[float, float]) -> None:
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(arm_w)
        ctx.move_to(*sh_pt)
        ctx.curve_to(el_pt[0], el_pt[1], el_pt[0], el_pt[1], ha_pt[0], ha_pt[1])
        ctx.stroke()
        ctx.set_source_rgb(0.20, 0.22, 0.28)
        ctx.set_line_width(5.2 * s)
        ctx.move_to(*sh_pt)
        ctx.curve_to(el_pt[0], el_pt[1], el_pt[0], el_pt[1], ha_pt[0], ha_pt[1])
        ctx.stroke()

    def _draw_hand(el_pt: tuple[float, float], ha_pt: tuple[float, float], gesture: str | None = None, side_sign: float = 1.0, target_ctx: cairo.Context | None = None) -> None:
        wrist_deg = math.degrees(math.atan2(ha_pt[1] - el_pt[1], ha_pt[0] - el_pt[0])) - 90.0
        scroll_micro = (math.sin(t * 4.5) * 4.5) if (side_sign > 0 and pose == "lying_with_phone_two_hands" and not is_static) else 0.0
        eff_gest = gesture or "relaxed_hand"
        typing_tap = 0.0
        if pose == "typing" and not is_static:
            burst = 1.0 if ((t % 3.4) < 2.55) else 0.0
            ph_tap = math.sin(t * (7.2 if side_sign < 0 else 8.1) + (0.0 if side_sign < 0 else 1.9))
            typing_tap = ph_tap * 5.0 * burst
            if gesture in (None, "typing", "keyboard_press", "keyboard_rest"):
                eff_gest = "keyboard_press" if (burst > 0.5 and ph_tap < -0.1) else "keyboard_rest"
        mouse_rock = (math.sin(t * 2.4) * 3.5) if (side_sign > 0 and pose == "using_mouse" and not is_static) else 0.0
        hand_view = "back" if render_facing == "back" else ("front" if render_facing == "front" else "side")
        # Các dáng đặt phẳng lên bề mặt (gõ phím, cầm chuột, chống tay) chỉ chuyển động nhẹ cổ tay
        is_surface_hand = eff_gest in ("typing", "keyboard_rest", "keyboard_press", "mouse_grip", "supporting_hand", "using_mouse", "resting_on_table", "resting_hand")
        if is_locomotion and eff_gest not in ("grip", "phone_grip", "holding_phone", "cup_grip", "holding_cup", "book_grip", "holding_book", "pointing", "loose_fist", "relaxed_hand"):
            eff_gest = "relaxed_hand"
        eff_rot = (typing_tap * 0.5 + mouse_rock * 0.5) if is_surface_hand else (wrist_deg + scroll_micro + typing_tap * 0.5 + mouse_rock * 0.5)
        eff_side = 1.0 if is_surface_hand else side_sign
        draw_cartoon_hand_v911(
            target_ctx or ctx,
            ha_pt[0],
            ha_pt[1],
            s * 1.0,
            eff_gest,
            side_sign=eff_side,
            wrist_rotation_deg=eff_rot,
            outline_rgb=outline_rgb,
            skin_rgb=skin_rgb,
        )

    _swipe_hand_over_phone = bool(
        hold
        and pose in ("lying_with_phone", "lying_with_phone_two_hands")
        and _vis("left_hand")
        and _vis("left_arm")
    )

    # 3. Nếu đang đi/chạy hoặc nằm nghiêng, tay trái nằm sau áo; nếu đang NGỒI nghiêng/3-4 (không nằm giường),
    # vai trái (phía lưng ghế) gần camera hơn -> vẽ tay trái TRƯỚC áo, tay phải (mép ngực xa camera) SAU áo!
    _is_bed_pose = pose in (
        "lying_with_phone", "lying_with_phone_two_hands", "lying_with_book",
        "lying_on_back", "lying_on_stomach", "sleeping_on_back", "reclining_on_bed",
        "lying_on_sofa", "waking_up", "sleeping", "lying",
    )
    draw_seated_far_r_behind = is_profile_view and skel.is_sitting and not _is_bed_pose
    draw_far_arm_behind = (not draw_seated_far_r_behind) and is_profile_view and (is_locomotion or pose in (
        "reaching", "reaching_forward", "leaning_forward", "bending_down",
        "lying_with_phone", "lying_with_book", "lying_on_back", "lying_on_stomach",
        "sleeping_on_back", "reclining_on_bed", "lying_on_sofa", "waking_up",
    ))
    draw_both_arms_behind = (render_facing == "back" and skel.is_sitting)
    if draw_far_arm_behind or draw_both_arms_behind:
        if _vis("left_arm"):
            _draw_arm_line(skel.l_shoulder, skel.l_elbow, skel.l_hand)
        if _vis("left_hand") and _vis("left_arm") and not _swipe_hand_over_phone:
            _draw_hand(skel.l_elbow, skel.l_hand, l_hand_gesture, -1.0)
    if draw_seated_far_r_behind or draw_both_arms_behind:
        if _vis("right_arm"):
            _draw_arm_line(skel.r_shoulder, skel.r_elbow, skel.r_hand)
        if _vis("right_hand") and _vis("right_arm"):
            _draw_hand(skel.r_elbow, skel.r_hand, r_hand_gesture, 1.0)

    # Thân 2 lớp: Body Base + Clothing Overlay (áo phông / sơ mi có cổ / vest...)
    if _vis("torso"):
        torso_rad = math.radians(skel.angles["torso"])
        draw_torso_with_clothing(
            ctx,
            neck_xy=skel.neck,
            torso_rad=torso_rad,
            s=s,
            torso_len_units=94.0,
            body_shape="standard",
            clothing_style=c_style,
            primary_rgb=shirt_rgb,
            outline_rgb=outline_rgb,
            outline_w=4.2,
            is_back=(render_facing == "back"),
        )

    # 4. Cánh tay & bàn tay gần vẽ trên áo (hoặc cả hai nếu góc chính diện)
    if not draw_far_arm_behind and not draw_both_arms_behind:
        if _vis("left_arm"):
            _draw_arm_line(skel.l_shoulder, skel.l_elbow, skel.l_hand)
    if not draw_seated_far_r_behind and not draw_both_arms_behind and _vis("right_arm"):
        _draw_arm_line(skel.r_shoulder, skel.r_elbow, skel.r_hand)
    if not draw_far_arm_behind and not draw_both_arms_behind and _vis("left_hand") and _vis("left_arm") and not _swipe_hand_over_phone:
        _draw_hand(skel.l_elbow, skel.l_hand, l_hand_gesture, -1.0)
    if not draw_seated_far_r_behind and not draw_both_arms_behind and _vis("right_hand") and _vis("right_arm"):
        _draw_hand(skel.r_elbow, skel.r_hand, r_hand_gesture, 1.0)

    # 5. Đầu tròn lớn + Bóng mặt + Tóc + Biểu cảm (kích thước đồng bộ với NPC ở cùng scale)
    head_cx, head_cy = skel.head_center
    head_rot_rad = math.radians(skel.angles["torso"] + skel.angles["head"])
    hs = s * 0.78
    view_shift = 0.0

    if _vis("head"):
        if render_facing == "back":
            # Vẽ cổ nối thân và gáy khi nhìn từ sau lưng
            ctx.save()
            ctx.translate(skel.neck[0], skel.neck[1])
            ctx.rotate(head_rot_rad)
            nw = 13.0 * s
            nh = 26.0 * s
            ctx.move_to(-nw, 6.0 * s)
            ctx.line_to(-nw * 0.9, -nh)
            ctx.line_to(nw * 0.9, -nh)
            ctx.line_to(nw, 6.0 * s)
            ctx.close_path()
            ctx.set_source_rgb(*skin_rgb)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(3.6 * s)
            ctx.stroke()
            ctx.restore()
        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.rotate(head_rot_rad)
        ctx.scale(88 * hs, 81 * hs)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*skin_rgb)
        ctx.fill_preserve()

        ctx.save()
        ctx.clip()
        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.rotate(head_rot_rad)
        ctx.scale(hs, hs)
        ctx.move_to(-84, -6)
        ctx.curve_to(-84, 65, -6, 75, -6, 75)
        ctx.curve_to(-60, 51, -72, -16, -72, -16)
        ctx.close_path()
        ctx.set_source_rgb(*shadow_face_rgb)
        ctx.fill()
        ctx.restore()
        ctx.restore()

        ctx.save()
        ctx.translate(head_cx, head_cy)
        ctx.rotate(head_rot_rad)
        ctx.scale(88 * hs, 81 * hs)
        ctx.arc(0, 0, 1.0, 0, 6.2832)
        ctx.restore()
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(4.8 * s)
        ctx.stroke()

        _draw_main_hair(ctx, head_cx, head_cy, hs, head_rot_rad, hair_rgb, hair_hi_rgb, outline_rgb, render_facing)

        # 6. Khuôn mặt theo biểu cảm (vẽ trong hệ tọa độ xoay theo đầu)
        if render_facing != "back":
            ep = expressions.get(expression, expressions.get("neutral", {}))
            if render_facing == "right":
                view_shift = 28.0
                eye_spread = 24.0
            elif render_facing == "three_quarter":
                view_shift = 20.0
                eye_spread = 28.0
            else:
                view_shift = 0.0
                eye_spread = 35.0

            is_sleeping_pose = pose in ("sleeping", "sleeping_on_back", "sleeping_on_side")
            is_blinking = is_sleeping_pose
            if not is_sleeping_pose and blink_enabled:
                b_cycle = t % max(0.5, blink_interval)
                is_blinking = b_cycle >= max(0.0, blink_interval - 0.14)

            eye_rx = float(ep.get("eye_rx", 8.0))
            eye_ry = 1.5 if is_blinking else float(ep.get("eye_ry", 13.0))
            eye_dx = float(ep.get("eye_dx", 0.0)) + (6.0 if pose in ("lying_with_phone", "lying_with_phone_two_hands") else 0.0)
            eye_dy = float(ep.get("eye_dy", 0.0)) + (4.0 if pose in ("lying_with_phone", "lying_with_phone_two_hands") else 0.0)
            if gaze_vector is not None:
                gx_raw = float(gaze_vector[0])
                gy_raw = float(gaze_vector[1])
                gx_local = -gx_raw if is_left_flip else gx_raw
                eye_dx += max(-9.0, min(11.0, gx_local * 9.5))
                eye_dy += max(-6.5, min(8.5, gy_raw * 7.5))
            brow_y = float(ep.get("brow_y", 0.0))
            brow_tilt = float(ep.get("brow_tilt", 0.0))
            cheek_alpha = float(ep.get("cheek_alpha", 0.9))

            ctx.save()
            ctx.translate(head_cx, head_cy)
            ctx.rotate(head_rot_rad)
            ctx.scale(hs, hs)

            for side in (-1.0, 1.0):
                ca = cheek_alpha * (0.20 if (view_shift >= 24.0 and side < 0) else 1.0)
                ctx.save()
                ctx.translate(view_shift * 0.8 + side * (46.0 if view_shift >= 20.0 else 55.0), 25.0)
                ctx.scale(10.0, 6.0)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgba(*cheek_rgb, ca)
                ctx.fill()

            for side in (-1.0, 1.0):
                ex = view_shift + side * eye_spread + eye_dx
                ey = 5.0 + eye_dy
                rx_side = eye_rx * (0.76 if (view_shift >= 24.0 and side > 0) else (0.86 if (view_shift >= 18.0 and side > 0) else 1.0))
                ctx.save()
                ctx.translate(ex, ey)
                ctx.scale(rx_side, eye_ry)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.set_source_rgb(*outline_rgb)
                ctx.fill()

            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(5.2)
            for side in (-1.0, 1.0):
                bx = view_shift + side * (eye_spread + 1.0) + eye_dx * 0.45
                by = -18.0 + brow_y + eye_dy * 0.35
                tilt_rad = math.radians(-brow_tilt * side)
                dx = 12.0 * math.cos(tilt_rad)
                dy = 12.0 * math.sin(tilt_rad)
                ctx.move_to(bx - dx, by - dy)
                ctx.curve_to(bx, by - 8.0, bx + dx * 0.5, by + dy * 0.5 - 4.0, bx + dx, by + dy)
                ctx.stroke()

            mx = view_shift
            my = 33.0
            mouth_kind = ep.get("mouth", "smile_gentle")
            if mouth_open_override is not None and mouth_open_override > 0.08 and not is_static:
                mouth_kind = "talk"
            elif expression == "talking" and not is_static:
                mouth_kind = "talk"

            ctx.set_source_rgb(*outline_rgb)
            ctx.set_line_width(5.2)
            if mouth_kind in ("smile_gentle", "smile_wide"):
                w_m = 18.0 if mouth_kind == "smile_wide" else 14.0
                d_m = 18.0 if mouth_kind == "smile_wide" else 13.0
                ctx.move_to(mx - w_m, my)
                ctx.curve_to(mx - w_m * 0.3, my + d_m, mx + w_m * 0.3, my + d_m, mx + w_m, my)
                ctx.stroke()
            elif mouth_kind in ("frown", "frown_small", "frown_firm"):
                w_m = 14.0 if mouth_kind != "frown_small" else 10.0
                ctx.move_to(mx - w_m, my + 8.0)
                ctx.curve_to(mx - w_m * 0.3, my - 6.0, mx + w_m * 0.3, my - 6.0, mx + w_m, my + 8.0)
                ctx.stroke()
            elif mouth_kind in ("open_o", "open_wide_o", "small_o"):
                rx_o = 11.0 if mouth_kind == "open_wide_o" else (8.0 if mouth_kind == "open_o" else 5.0)
                ry_o = 14.0 if mouth_kind == "open_wide_o" else (10.0 if mouth_kind == "open_o" else 6.0)
                ctx.save()
                ctx.translate(mx, my + 4.0)
                ctx.scale(rx_o, ry_o)
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.fill()
            elif mouth_kind == "laugh_open":
                ctx.move_to(mx - 18.0, my - 2.0)
                ctx.line_to(mx + 18.0, my - 2.0)
                ctx.curve_to(mx + 14.0, my + 20.0, mx - 14.0, my + 20.0, mx - 18.0, my - 2.0)
                ctx.close_path()
                ctx.fill()
            elif mouth_kind == "talk":
                open_amt = mouth_open_override if mouth_open_override is not None else (0.3 + 0.6 * abs(math.sin(2.0 * math.pi * 3.8 * t)))
                ctx.save()
                ctx.translate(mx, my + 3.0)
                ctx.scale(11.0, max(3.0, 12.0 * open_amt))
                ctx.arc(0, 0, 1.0, 0, 6.2832)
                ctx.restore()
                ctx.fill()
            elif mouth_kind in ("wavy", "wavy_open"):
                ctx.move_to(mx - 14.0, my + 3.0)
                ctx.curve_to(mx - 6.0, my - 4.0, mx + 6.0, my + 10.0, mx + 14.0, my + 3.0)
                ctx.stroke()
            elif mouth_kind == "smirk":
                ctx.move_to(mx - 10.0, my + 4.0)
                ctx.curve_to(mx, my + 6.0, mx + 10.0, my + 2.0, mx + 16.0, my - 5.0)
                ctx.stroke()
            else:
                ctx.move_to(mx - 12.0, my + 3.0)
                ctx.line_to(mx + 12.0, my + 3.0)
                ctx.stroke()

            ctx.restore()

    if debug_skeleton:
        draw_skeleton_debug_overlay(ctx, skel, s)

    img = style_lib.surface_to_pil(surf)

    if hold:
        st_loaded = style_lib.load_style()
        held_items: list[tuple[tuple[float, float], str]] = []
        if isinstance(hold, dict):
            if hold.get("prop"):
                h_side = "l" if str(hold.get("hand", "r")).lower() in ("l", "left") else "r"
                held_items.append((skel.l_hand if h_side == "l" else skel.r_hand, str(hold["prop"])))
            else:
                if hold.get("left"):
                    held_items.append((skel.l_hand, str(hold["left"])))
                if hold.get("right"):
                    held_items.append((skel.r_hand, str(hold["right"])))
        for hand_pt, prop_nm in held_items:
            _phone_tilt = (-0.46 if pose in ("lying_with_phone", "lying_with_phone_two_hands") else None)
            _thumb_sw = ((0.0 if is_static else math.sin(2.0 * math.pi * 1.15 * t)) if pose == "lying_with_phone" else None)
            prop_layer = v4_char._draw_held_prop(w, h, hand_pt, prop_nm, scale, st_loaded, tilt_rad=_phone_tilt, thumb_swipe=_thumb_sw)
            img.alpha_composite(prop_layer)

    if _swipe_hand_over_phone:
        # Vẽ bàn tay lướt (trái) lên trên màn hình điện thoại để thấy rõ ngón tay chạm và vuốt
        over_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        over_ctx = cairo.Context(over_surf)
        over_ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        over_ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        _draw_hand(skel.l_elbow, skel.l_hand, l_hand_gesture or "phone_tap", -1.0, target_ctx=over_ctx)
        img.alpha_composite(style_lib.surface_to_pil(over_surf))

    lip_xy = (head_cx, head_cy + 26.0 * hs)
    if render_facing != "back":
        lip_mx = view_shift
        lip_my = 33.0
        lip_xy = (
            head_cx + (lip_mx * math.cos(head_rot_rad) - lip_my * math.sin(head_rot_rad)) * hs,
            head_cy + (lip_mx * math.sin(head_rot_rad) + lip_my * math.cos(head_rot_rad)) * hs,
        )

    anchors: dict[str, tuple[float, float]] = {
        "l_hand": skel.l_hand,
        "r_hand": skel.r_hand,
        "head": skel.head_center,
        "lip": lip_xy,
        "hip": skel.hip_origin,
        "neck": skel.neck,
        "r_shoulder": skel.r_shoulder,
        "r_elbow": skel.r_elbow,
        "l_knee": skel.l_knee,
        "r_knee": skel.r_knee,
        "torso": (skel.neck[0], (skel.neck[1] + skel.hip_origin[1]) * 0.5),
        "l_foot": l_foot_pt,
        "r_foot": r_foot_pt,
        "foot": (cx, ground_y),
    }

    if is_left_flip:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        anchors = {k: (w - v[0], v[1]) for k, v in anchors.items()}

    img.info["joint_angles"] = {k: round(float(v), 1) for k, v in skel.angles.items() if isinstance(v, (int, float))}
    return img, anchors
