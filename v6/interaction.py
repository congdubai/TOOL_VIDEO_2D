"""Hệ thống tương tác Nhân vật <-> Đồ vật AI (Anchors, Scale alignment, Pose & Occlusion)."""

from __future__ import annotations

from typing import Any

INTERACTION_STATES: tuple[str, ...] = (
    "approaching",
    "reaching",
    "grabbing",
    "holding",
    "using",
    "releasing",
    "leaving",
)

INTERACTION_TO_POSE: dict[str, str] = {
    "sit_on_chair": "sitting",
    "sit_on_sofa": "sitting",
    "sit_on_bed": "sitting",
    "lie_on_bed": "lying",
    "stand_beside_table": "standing",
    "hold_phone": "holding_phone",
    "hold_book": "holding_book",
    "read_book": "reading",
    "hold_cup": "standing_talk",
    "drink_cup": "drinking",
    "use_keyboard": "typing",
    "use_computer": "typing",
    "use_mouse": "using_mouse",
    "sit_at_desk": "typing",
    "pick_up_object": "pointing",
    "put_down_object": "pointing",
    "open_door": "pointing",
    "walk_behind_object": "walking",
    "walk_in_front_of_object": "walking",
    "ride_bicycle": "cycling",
}

SUPPORTED_INTERACTIONS: tuple[str, ...] = tuple(INTERACTION_TO_POSE.keys())

LAYER_ORDER: tuple[str, ...] = (
    "background",
    "rear_environment",
    "rear_props",
    "characters",
    "interactive_props",
    "foreground_objects",
    "occlusion_masks",
    "lighting",
    "effects",
    "subtitles",
)


def _norm_anchor_to_world(
    anchor: list[float] | tuple[float, float] | None,
    prop_x: float,
    prop_y: float,
    prop_w: float,
    prop_h: float,
    pivot: list[float] | tuple[float, float] | None = None,
) -> tuple[float, float]:
    ax, ay = (float(anchor[0]), float(anchor[1])) if (anchor and len(anchor) >= 2) else (0.5, 0.5)
    px, py = (float(pivot[0]), float(pivot[1])) if (pivot and len(pivot) >= 2) else (0.5, 1.0)
    # Hỗ trợ cả tọa độ chuẩn hóa [0..1] lẫn pixel tuyệt đối > 1.5
    if 0.0 <= ax <= 1.5 and 0.0 <= ay <= 1.5:
        left = prop_x - px * prop_w
        top = prop_y - py * prop_h
        return (left + ax * prop_w, top + ay * prop_h)
    return (prop_x + ax, prop_y + ay)


def resolve_character_interaction(
    char_obj: dict[str, Any],
    prop_obj: dict[str, Any],
    prop_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Căn chỉnh vị trí, tỷ lệ, pose và lớp che khuất giữa nhân vật và đồ vật qua anchor."""
    interaction = str(char_obj.get("interaction") or "").strip().lower()
    if interaction not in INTERACTION_TO_POSE:
        return {}

    meta = prop_meta or {}
    prop_x = float(prop_obj.get("x", 960.0))
    prop_y = float(prop_obj.get("y", 950.0))
    prop_scale = float(prop_obj.get("scale", 1.0))
    raw_w = float(prop_obj.get("width") or meta.get("width") or 400.0) * prop_scale
    raw_h = float(prop_obj.get("height") or meta.get("height") or 400.0) * prop_scale
    pivot = prop_obj.get("pivot") or meta.get("pivot") or [0.5, 1.0]

    target_pose = INTERACTION_TO_POSE[interaction]
    out: dict[str, Any] = {
        "pose": char_obj.get("pose") or target_pose,
        "interaction": interaction,
    }

    if interaction in ("sit_on_chair", "sit_on_sofa", "sit_on_bed"):
        seat_pt = _norm_anchor_to_world(
            prop_obj.get("seat_anchor") or meta.get("seat_anchor"),
            prop_x, prop_y, raw_w, raw_h, pivot,
        )
        ground_pt = _norm_anchor_to_world(
            prop_obj.get("ground_contact") or meta.get("ground_contact"),
            prop_x, prop_y, raw_w, raw_h, pivot,
        )
        # Đặt hông ngồi khớp lên mặt ghế/giường và bàn chân chạm sàn (shin+sole ≈ 76.6*scale) để không lơ lửng
        seat_height = max(50.0, ground_pt[1] - seat_pt[1])
        auto_scale = max(0.75, min(1.25, seat_height / 76.6))
        eff_scale = float(char_obj.get("scale", auto_scale if char_obj.get("auto_scale_from_prop", False) else 1.0))
        out["x"] = seat_pt[0]
        if 64.0 * eff_scale <= seat_height <= 96.0 * eff_scale:
            out["y"] = ground_pt[1]
        else:
            out["y"] = seat_pt[1] + 76.6 * eff_scale
        out["is_sitting"] = True
        if char_obj.get("auto_scale_from_prop", False):
            out["scale"] = round(auto_scale, 3)
        out["layer"] = "characters"
        out["z_index"] = int(prop_obj.get("z_index", 20)) + 1

    elif interaction in ("lie_on_bed", "sleep_on_bed"):
        surf_pt = _norm_anchor_to_world(
            prop_obj.get("hip_rest_anchor") or prop_obj.get("mattress_surface") or prop_obj.get("surface_anchor") or meta.get("hip_rest_anchor") or meta.get("surface_anchor"),
            prop_x, prop_y, raw_w, raw_h, pivot,
        )
        bed_scale = max(0.75, min(1.35, raw_w / 680.0))
        eff_bed_scale = float(char_obj.get("scale", bed_scale if char_obj.get("auto_scale_from_prop", False) else 1.0))
        out["x"] = surf_pt[0]
        out["y"] = surf_pt[1]
        if char_obj.get("auto_scale_from_prop", False):
            out["scale"] = round(bed_scale, 3)
        out["z_index"] = int(prop_obj.get("z_index", 20)) + 1

    elif interaction == "stand_beside_table":
        ground_pt = _norm_anchor_to_world(
            prop_obj.get("ground_contact") or meta.get("ground_contact"),
            prop_x, prop_y, raw_w, raw_h, pivot,
        )
        out["x"] = ground_pt[0] - raw_w * 0.42
        out["y"] = ground_pt[1]
        out["z_index"] = int(prop_obj.get("z_index", 20)) - 1

    elif interaction in ("hold_phone", "hold_book", "hold_cup", "read_book", "drink_cup"):
        item_name = "phone" if interaction == "hold_phone" else ("book" if interaction in ("hold_book", "read_book") else "cup")
        out["hold"] = {"right": item_name, "hand": "both" if interaction == "read_book" else "right"}
        out["r_hand_gesture"] = "holding_book" if interaction in ("hold_book", "read_book") else ("holding_cup" if interaction in ("hold_cup", "drink_cup") else "holding_phone")
        if interaction == "read_book":
            out["l_hand_gesture"] = "holding_book"

    elif interaction in ("use_keyboard", "use_computer", "use_mouse", "sit_at_desk"):
        anc_key = "mouse_anchor" if interaction == "use_mouse" else "keyboard_anchor"
        kb_pt = _norm_anchor_to_world(
            prop_obj.get(anc_key) or prop_obj.get("surface_anchor") or meta.get(anc_key) or meta.get("surface_anchor"),
            prop_x, prop_y, raw_w, raw_h, pivot,
        )
        scr_pt = _norm_anchor_to_world(
            prop_obj.get("screen_focus_anchor") or meta.get("screen_focus_anchor") or [0.64, 0.16],
            prop_x, prop_y, raw_w, raw_h, pivot,
        )
        seat_raw = prop_obj.get("seat_anchor") or meta.get("seat_anchor")
        if isinstance(seat_raw, (list, tuple)) and len(seat_raw) >= 2:
            seat_pt = _norm_anchor_to_world(seat_raw, prop_x, prop_y, raw_w, raw_h, pivot)
            surf_pt = _norm_anchor_to_world(
                prop_obj.get("surface_anchor") or meta.get("surface_anchor") or [0.36, 0.25],
                prop_x, prop_y, raw_w, raw_h, pivot,
            )
            ground_pt = _norm_anchor_to_world(
                prop_obj.get("ground_contact") or meta.get("ground_contact") or [0.50, 0.96],
                prop_x, prop_y, raw_w, raw_h, pivot,
            )
            eff_scale = float(char_obj.get("scale", 1.0))
            leg_drop = 78.3 * eff_scale
            shoulder_up = 76.0 * eff_scale
            floor_y = ground_pt[1]
            tabletop_y = surf_pt[1]
            ideal_hip_y = floor_y - leg_drop
            # Giữ vai và thân trên cao hơn mặt bàn ít nhất 16*eff_scale px để không bị bàn che ngang cằm
            max_hip_y = tabletop_y + shoulder_up - 16.0 * eff_scale
            out["x"] = seat_pt[0]
            if ideal_hip_y <= max_hip_y:
                out["y"] = floor_y
            else:
                target_hip_y = min(seat_pt[1], max_hip_y)
                out["y"] = target_hip_y + leg_drop
        out["is_sitting"] = True
        if interaction == "use_mouse":
            out["ik_targets"] = {"r_hand": kb_pt}
            out["r_hand_gesture"] = "mouse_grip"
        else:
            out["ik_targets"] = {"r_hand": (kb_pt[0] + 6.0, kb_pt[1]), "l_hand": (kb_pt[0] - 20.0, kb_pt[1])}
            out["r_hand_gesture"] = "keyboard_press"
            out["l_hand_gesture"] = "keyboard_rest"
        if "facing" not in char_obj:
            out["facing"] = "three_quarter_right" if scr_pt[0] >= kb_pt[0] else "three_quarter_left"

    elif interaction in ("pick_up_object", "put_down_object", "open_door"):
        anc_key = "door_handle_anchor" if interaction == "open_door" else ("grip_anchor" if "grip_anchor" in prop_obj else "hand_anchor")
        hand_pt = _norm_anchor_to_world(
            prop_obj.get(anc_key) or prop_obj.get("hand_anchor") or meta.get("hand_anchor"),
            prop_x, prop_y, raw_w, raw_h, pivot,
        )
        out["ik_targets"] = {"r_hand": hand_pt}
        out["r_hand_gesture"] = "gripping" if interaction == "pick_up_object" else "touching"

    elif interaction == "walk_behind_object":
        out["z_index"] = int(prop_obj.get("z_index", 20)) - 2
        out["layer"] = "characters"

    elif interaction == "walk_in_front_of_object":
        out["z_index"] = int(prop_obj.get("z_index", 20)) + 5
        out["layer"] = "characters"

    elif interaction == "ride_bicycle":
        import math as _math
        flip_x = bool(prop_obj.get("flip_x", False))
        crank_angle = float(prop_obj.get("crank_angle", 0.0))

        def _bike_pt(anc_key: str, default_pt: list[float]) -> tuple[float, float]:
            a = prop_obj.get(anc_key) or meta.get(anc_key) or default_pt
            ax_v = float(a[0])
            ay_v = float(a[1])
            if flip_x:
                ax_v = 1.0 - ax_v
            return _norm_anchor_to_world([ax_v, ay_v], prop_x, prop_y, raw_w, raw_h, pivot)

        seat_pt = _bike_pt("seat_anchor", [0.3875, 0.3805])
        hb_pt = _bike_pt("handlebar_anchor", [0.6625, 0.2927])
        crank_pt = _bike_pt("crank_anchor", [0.4625, 0.7220])
        ground_pt = _bike_pt("ground_contact", [0.50, 0.9854])

        # Bán kính đùi đĩa tính từ trục viewbox (23 / 205 ≈ 0.1122 * raw_h)
        cr_norm = float(prop_obj.get("crank_radius_norm") or meta.get("crank_radius_norm") or 0.1122)
        cr_px = cr_norm * raw_h
        # Khi flip_x (đi sang trái), hình xe đã bị lật ngang nên tọa độ cục bộ x phải đảo dấu
        dir_sign = -1.0 if flip_x else 1.0
        near_pedal = (
            crank_pt[0] + dir_sign * _math.cos(crank_angle) * cr_px,
            crank_pt[1] + _math.sin(crank_angle) * cr_px,
        )
        far_pedal = (
            crank_pt[0] + dir_sign * _math.cos(crank_angle + _math.pi) * cr_px,
            crank_pt[1] + _math.sin(crank_angle + _math.pi) * cr_px,
        )

        # Quy ước lớp nhân vật: bên phải là phía gần (r_leg/r_hand), bên trái là phía xa (l_leg/l_hand)
        out["x"] = seat_pt[0]
        # y đặt tại ground_pt[1] để giữ thứ tự chiều sâu; hip_y được khóa thẳng lên seat_pt[1] qua ik_targets/hip_target_y
        out["y"] = ground_pt[1]
        out["seat_y"] = seat_pt[1]
        out["is_sitting"] = True
        out["facing"] = "left" if flip_x else "right"
        out["pose"] = "cycling"
        out["l_hand_gesture"] = "grip"
        out["r_hand_gesture"] = "grip"
        out["ik_targets"] = {
            "l_hand": (hb_pt[0] - dir_sign * 4.0, hb_pt[1] - 1.0),
            "r_hand": (hb_pt[0] + dir_sign * 2.0, hb_pt[1] + 1.0),
            "l_foot": far_pedal,
            "r_foot": near_pedal,
        }
        out["layer"] = "characters"
        out["z_index"] = int(prop_obj.get("z_index", 20)) + 2

    return out

