"""V8.2 Smart Visual Quality Validator (heuristic checks for contrast, empty cards, composition & poses)."""
from __future__ import annotations

from typing import Any

from v5.hands import SUPPORTED_HAND_POSES, _HAND_ALIASES
from v5.skeleton import POSE_PRESETS
from v8.color_harmony import contrast_ratio, parse_hex_rgb


def run_v82_visual_validation(data: dict[str, Any], rep: Any, issue_cls: Any) -> None:
    """Kiểm tra heuristic chất lượng hình ảnh V8.2 (không sửa dữ liệu gốc)."""
    scenes = data.get("scenes", [])
    if not isinstance(scenes, list):
        return

    prev_sig: tuple[Any, ...] | None = None
    repeat_streak = 0

    for s_idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id", f"scene_{s_idx + 1}"))
        spath = f"$.scenes[{s_idx}]"
        bg_hex = sc.get("background_color") or (sc.get("background") or {}).get("color") or "#172c43"
        bg_rgb = parse_hex_rgb(bg_hex, (23, 44, 67))

        # 1. Pose & Hand gesture validation
        chars = sc.get("characters", []) or []
        for c_idx, ch in enumerate(chars):
            if not isinstance(ch, dict):
                continue
            pose = str(ch.get("pose", "idle")).strip().lower()
            if pose and pose not in POSE_PRESETS and pose not in ("static", "walking", "running", "standing", "talking"):
                rep.warnings.append(issue_cls("warning", sid, ch.get("id"), "characters.pose", f"{spath}.characters[{c_idx}].pose", pose, f"Pose '{pose}' không nằm trong danh sách chuẩn.", "Kiểm tra POSE_PRESETS trong AI_GUIDE.md."))
            for gk in ("hand_gesture", "l_hand_gesture", "r_hand_gesture"):
                gv = ch.get(gk)
                if gv:
                    g_norm = str(gv).strip().lower()
                    if g_norm not in SUPPORTED_HAND_POSES and g_norm not in _HAND_ALIASES:
                        rep.warnings.append(issue_cls("warning", sid, ch.get("id"), f"characters.{gk}", f"{spath}.characters[{c_idx}].{gk}", gv, f"Hand gesture '{gv}' không hợp lệ.", "Dùng một trong 25 hand poses chuẩn V8.2."))

        # 2. Text contrast & Empty card & Out-of-frame heuristics
        objs = sc.get("objects", []) or []
        cards: list[dict[str, Any]] = []
        non_cards: list[dict[str, Any]] = []
        for o_idx, obj in enumerate(objs):
            if not isinstance(obj, dict):
                continue
            oid = str(obj.get("id", f"obj_{o_idx}"))
            otype = str(obj.get("type", "")).lower()
            ox = obj.get("x")
            oy = obj.get("y")
            if isinstance(ox, (int, float)) and isinstance(oy, (int, float)):
                if (ox < -0.25 or ox > 1.25 or oy < -0.25 or oy > 1.25) and not obj.get("motion_path"):
                    rep.suggestions.append(issue_cls("suggestion", sid, oid, "objects.position", f"{spath}.objects[{o_idx}]", [ox, oy], f"Object '{oid}' nằm ngoài khung hình chuẩn hóa.", "Đưa x, y về [0.05..0.95] nếu không phải hiệu ứng trượt vào."))

            if otype == "text":
                tcol = obj.get("fill") or obj.get("color") or "#ffffff"
                trgb = parse_hex_rgb(tcol, (255, 255, 255))
                # Only warn against scene background when not sitting on a light card
                cr = contrast_ratio(trgb, bg_rgb)
                if cr < 2.2 and float(obj.get("y", 0.5)) < 0.28:
                    rep.warnings.append(issue_cls("warning", sid, oid, "text.contrast", f"{spath}.objects[{o_idx}].fill", tcol, f"Độ tương phản chữ '{oid}' với nền thấp ({cr:.2f}:1), có nguy cơ khó đọc.", "Đổi màu chữ sáng hơn hoặc bật auto_contrast: true."))
            elif "card" in oid.lower() and otype in ("svg", "rect", "rounded_rect", "info_card"):
                cards.append(obj)
            elif oid != "background":
                non_cards.append(obj)

        for card in cards:
            cx, cy = float(card.get("x", 0.5)), float(card.get("y", 0.5))
            cz = int(card.get("z_index", 1))
            has_child = any(
                abs(float(o.get("x", -9.0)) - cx) < 0.14 and abs(float(o.get("y", -9.0)) - cy) < 0.24 and int(o.get("z_index", 20)) >= cz
                for o in non_cards
            )
            if not has_child:
                rep.warnings.append(issue_cls("warning", sid, card.get("id"), "card.empty", f"{spath}.objects", card.get("id"), f"Thẻ thông tin '{card.get('id')}' có thể bị trống hoặc bị che (không thấy icon/nhãn z_index >= {cz} bên trên).", "Đặt icon/text có z_index > card.z_index."))

        # 3. Repeated scene composition heuristic
        sig = (
            str(sc.get("template") or sc.get("background_color") or ""),
            len(chars),
            tuple(str(c.get("pose", "")) for c in chars if isinstance(c, dict)),
        )
        if prev_sig is not None and sig == prev_sig and len(chars) > 0:
            repeat_streak += 1
            if repeat_streak >= 2:
                rep.suggestions.append(issue_cls("suggestion", sid, None, "composition.diversity", spath, sig, "Nhiều cảnh liên tiếp lặp lại cùng bối cảnh và tư thế nhân vật.", "Thay đổi góc máy, bối cảnh hoặc hành động nhân vật."))
        else:
            repeat_streak = 0
        prev_sig = sig

        # 4. Excessive effects heuristic
        if len(sc.get("effects") or []) > 4:
            rep.warnings.append(issue_cls("warning", sid, None, "effects.count", f"{spath}.effects", len(sc["effects"]), "Quá nhiều hiệu ứng môi trường (>4) trong 1 cảnh, dễ gây rối mắt và giảm FPS.", "Giữ <= 3 hiệu ứng/cảnh."))

