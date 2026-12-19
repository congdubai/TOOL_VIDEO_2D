"""V9 Smart Spatial, Orientation, Proportion & Scene Similarity Validator."""
from __future__ import annotations

from typing import Any

from v9.spatial import get_prop_facing_vector, resolve_ground_plane_y


def run_v9_spatial_validation(data: dict[str, Any], rep: Any, issue_cls: Any) -> None:
    """Kiểm tra logic không gian, hướng sử dụng, tỷ lệ, và lặp cảnh V9 (chỉ cảnh báo/gợi ý)."""
    scenes = data.get("scenes", [])
    if not isinstance(scenes, list):
        return

    raw_sub = {**(data.get("subtitle_style") or {}), **(data.get("subtitle_settings") or {})}
    sub_on = bool(raw_sub.get("enabled", False)) and bool(raw_sub.get("burn_in", True))
    sub_pos = str(raw_sub.get("position", "bottom")).lower()

    prev_sig: tuple[Any, ...] | None = None
    repeat_streak = 0

    for s_idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id", f"scene_{s_idx + 1}"))
        spath = f"$.scenes[{s_idx}]"
        gp_y = resolve_ground_plane_y(sc, default_y=0.85)

        objs = sc.get("objects", []) or []
        obj_by_id: dict[str, dict[str, Any]] = {
            str(o.get("id")): o for o in objs if isinstance(o, dict) and o.get("id")
        }

        # 1. Surface attachment & scale checks
        for o_idx, obj in enumerate(objs):
            if not isinstance(obj, dict):
                continue
            oid = str(obj.get("id", f"obj_{o_idx}"))
            surf_tid = obj.get("on_surface") or obj.get("surface_target")
            if surf_tid and str(surf_tid) not in obj_by_id:
                rep.warnings.append(issue_cls(
                    "warning", sid, oid, "spatial.missing_surface_target",
                    f"{spath}.objects[{o_idx}].on_surface", surf_tid,
                    f"Object '{oid}' neo lên bề mặt '{surf_tid}' nhưng không tìm thấy trong scene.",
                    "Kiểm tra lại id của bàn/tủ/kệ mục tiêu.",
                ))
            osc = obj.get("scale")
            if isinstance(osc, (int, float)) and (osc < 0.25 or osc > 3.2):
                rep.warnings.append(issue_cls(
                    "warning", sid, oid, "proportion.object_scale",
                    f"{spath}.objects[{o_idx}].scale", osc,
                    f"Tỷ lệ object '{oid}' ({osc}) bất thường so với không gian chuẩn.",
                    "Giữ scale trong khoảng [0.4..2.2] nếu không phải cảnh ẩn dụ.",
                ))

        # 2. Character spatial, orientation & scale checks
        chars = sc.get("characters", []) or []
        for c_idx, ch in enumerate(chars):
            if not isinstance(ch, dict):
                continue
            cid = str(ch.get("id", f"char_{c_idx}"))
            pose = str(ch.get("pose", "idle")).strip().lower()
            inter = str(ch.get("interaction") or "").strip().lower()
            csc = ch.get("scale")
            if isinstance(csc, (int, float)) and (csc < 0.25 or csc > 2.2):
                rep.warnings.append(issue_cls(
                    "warning", sid, cid, "proportion.character_scale",
                    f"{spath}.characters[{c_idx}].scale", csc,
                    f"Tỷ lệ nhân vật '{cid}' ({csc}) quá nhỏ hoặc quá lớn.",
                    "Giữ scale nhân vật trong khoảng [0.45..1.5].",
                ))

            cy = ch.get("y")
            if (
                isinstance(cy, (int, float))
                and not inter
                and pose not in ("jumping", "flying", "sleeping", "lying", "sleeping_on_back", "sleeping_on_side", "lying_on_back", "lying_on_side", "lying_with_phone", "lying_with_phone_two_hands", "resting_on_bed")
                and float(cy) < min(0.50, gp_y - 0.30)
                and not ch.get("motion_path")
            ):
                rep.warnings.append(issue_cls(
                    "warning", sid, cid, "spatial.floating_character",
                    f"{spath}.characters[{c_idx}].y", cy,
                    f"Nhân vật '{cid}' ở y={cy} cao hơn mặt sàn ({gp_y}), có nguy cơ lơ lửng.",
                    "Đặt y khớp mặt sàn hoặc khai báo interact_with / pose nhảy.",
                ))

            # Orientation check for computer/keyboard/mouse/desk
            tid = str(ch.get("interact_with") or "")
            if inter in ("use_computer", "use_keyboard", "use_mouse", "sit_at_desk") and tid in obj_by_id:
                prop = obj_by_id[tid]
                p_face = get_prop_facing_vector(prop)
                cx = float(ch.get("x", prop.get("x", 0.5)))
                px = float(prop.get("x", 0.5))
                c_face = str(ch.get("facing", "right")).lower()
                if p_face == "left" and (cx > px + 0.08 or c_face == "left"):
                    rep.warnings.append(issue_cls(
                        "warning", sid, cid, "orientation.wrong_side",
                        f"{spath}.characters[{c_idx}]", {"char_x": cx, "facing": c_face, "prop_x": px, "prop_facing": p_face},
                        f"Nhân vật '{cid}' có nguy cơ ngồi sai phía hoặc quay lưng lại màn hình/bàn phím '{tid}'.",
                        "Đặt nhân vật ở phía trước màn hình và quay facing về phía bàn phím.",
                    ))

        # 3. Subtitle overlap risk
        if sub_on and sub_pos == "bottom":
            for m_idx, mg in enumerate(sc.get("motion_graphics") or []):
                if isinstance(mg, dict) and float(mg.get("y", 0.5)) >= 0.88:
                    rep.suggestions.append(issue_cls(
                        "suggestion", sid, None, "subtitle.overlap_risk",
                        f"{spath}.motion_graphics[{m_idx}].y", mg.get("y"),
                        "Motion graphic đặt sát mép dưới có nguy cơ chồng lên phụ đề.",
                        "Đặt y <= 0.82 để chừa vùng an toàn phụ đề YouTube.",
                    ))

        # 4. Scene Similarity Audit (excluding explicit continuity_group)
        if not sc.get("continuity_group"):
            bg_sig = str((sc.get("background") or {}).get("template") or sc.get("template") or sc.get("background_color") or "")
            cam_sig = str((sc.get("camera_effects") or {}).get("mode") or sc.get("camera") or "static")
            poses_sig = tuple(str(c.get("pose", "")) for c in chars if isinstance(c, dict))
            sig = (bg_sig, cam_sig, poses_sig)
            if prev_sig is not None and sig == prev_sig and len(chars) > 0:
                repeat_streak += 1
                if repeat_streak >= 2:
                    rep.suggestions.append(issue_cls(
                        "suggestion", sid, None, "storytelling.scene_repetition",
                        spath, sig,
                        "3+ cảnh liên tiếp lặp lại cùng bối cảnh, góc máy và tư thế nhân vật.",
                        "Đổi góc máy (Close-up/Wide), đổi bối cảnh hoặc cho nhân vật thực hiện hành động khác.",
                    ))
            else:
                repeat_streak = 0
            prev_sig = sig
        else:
            repeat_streak = 0
            prev_sig = None

        # 5. Visual Quality & Performance Budget Heuristic Checks (chỉ Warning / Suggestion)
        from v9.performance_budget import estimate_scene_budget
        assets_dict = data.get("assets") if isinstance(data.get("assets"), dict) else {}
        budget = estimate_scene_budget(sc, assets=assets_dict)
        if budget["fps_risk"]:
            rep.warnings.append(issue_cls(
                "warning", sid, None, "performance.budget_risk",
                spath, budget["estimated_render_ms"],
                f"Cảnh '{sid}' có độ phức tạp cao (~{budget['estimated_render_ms']}ms/frame, grade={budget['budget_grade']}), có nguy cơ giảm FPS.",
                "Giảm số particle/blur hoặc gom các SVG tĩnh thành asset dùng chung.",
            ))
        if budget["active_object_count"] > 18:
            rep.warnings.append(issue_cls(
                "warning", sid, None, "visual.excessive_objects",
                f"{spath}.objects", budget["active_object_count"],
                f"Cảnh '{sid}' có {budget['active_object_count']} đối tượng cùng lúc (>18), dễ gây rối bố cục.",
                "Tách thành 2 phân cảnh hoặc gom nhóm đối tượng nền.",
            ))

        dur = float(sc.get("end", 0.0) or 0.0) - float(sc.get("start", 0.0) or 0.0)
        has_cam_move = bool(sc.get("camera_effects") or (sc.get("camera") and sc.get("camera") != "static"))
        if dur > 9.0 and budget["animated_object_count"] == 0 and not has_cam_move and budget["effect_count"] == 0:
            rep.suggestions.append(issue_cls(
                "suggestion", sid, None, "visual.prolonged_static_scene",
                spath, round(dur, 2),
                f"Cảnh '{sid}' kéo dài {dur:.1f}s nhưng hoàn toàn tĩnh (không animation, camera hoặc FX).",
                "Thêm slow_zoom_in, motion_graphics hoặc hành động nhân vật.",
            ))

        cam_fx = sc.get("camera_effects") if isinstance(sc.get("camera_effects"), dict) else {}
        if str(cam_fx.get("mode", "")).lower() == "camera_shake" and float(cam_fx.get("intensity", 1.0)) > 1.8:
            rep.warnings.append(issue_cls(
                "warning", sid, None, "camera.excessive_shake",
                f"{spath}.camera_effects.intensity", cam_fx.get("intensity"),
                "Cường độ rung camera > 1.8 có thể gây khó chịu cho người xem.",
                "Giữ intensity trong khoảng 0.4..1.4.",
            ))

        for o_idx, obj in enumerate(objs):
            if not isinstance(obj, dict) or obj.get("motion_path"):
                continue
            ox, oy = obj.get("x"), obj.get("y")
            if isinstance(ox, (int, float)) and isinstance(oy, (int, float)):
                if float(ox) < -0.10 or float(ox) > 1.10 or float(oy) < -0.10 or float(oy) > 1.10:
                    rep.warnings.append(issue_cls(
                        "warning", sid, str(obj.get("id", f"obj_{o_idx}")), "visual.out_of_frame",
                        f"{spath}.objects[{o_idx}]", [ox, oy],
                        f"Đối tượng '{obj.get('id')}' nằm ngoài khung hình chuẩn [0..1].",
                        "Đưa x, y vào trong [0.05..0.95] nếu không dùng motion_path.",
                    ))

