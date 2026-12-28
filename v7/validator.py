"""Smart Pose, Interaction & Collision Validator (3 cấp độ: ERROR / WARNING / SUGGESTION)."""

from __future__ import annotations

from typing import Any


def _point_in_box(px: float, py: float, box: dict[str, Any]) -> bool:
    bx = float(box.get("x", 0.5))
    by = float(box.get("y", 0.5))
    bw = float(box.get("width", 0.1))
    bh = float(box.get("height", 0.1))
    piv = box.get("pivot") or [0.5, 1.0]
    left = bx - float(piv[0]) * bw
    top = by - float(piv[1]) * bh
    return (left <= px <= left + bw) and (top <= py <= top + bh)


def run_smart_validation(data: dict[str, Any], rep: Any, issue_cls: Any) -> None:
    """Kiểm tra tính hợp lý về tư thế, tương tác, va chạm và gợi ý thẩm mỹ (không sửa JSON gốc)."""
    scenes = data.get("scenes", [])
    if not isinstance(scenes, list):
        return

    for s_idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id", f"scene_{s_idx + 1}"))
        spath = f"$.scenes[{s_idx}]"
        dur = max(0.01, float(sc.get("end", 1.0)) - float(sc.get("start", 0.0)))

        props_all: list[dict[str, Any]] = []
        for k in ("objects", "objects_3d", "ai_props", "interactive_props"):
            if isinstance(sc.get(k), list):
                props_all.extend(p for p in sc[k] if isinstance(p, dict))
        prop_ids = {str(p.get("id") or p.get("asset_id")) for p in props_all if (p.get("id") or p.get("asset_id"))}
        has_seat_prop = any("chair" in str(p.get("prop_kind", p.get("id", ""))).lower() or "sofa" in str(p.get("prop_kind", p.get("id", ""))).lower() or "bed" in str(p.get("prop_kind", p.get("id", ""))).lower() or "bicycle" in str(p.get("prop_kind", p.get("id", ""))).lower() for p in props_all) or bool((sc.get("background") or {}).get("template") in ("living_room", "office", "bedroom", "cafe", "kitchen", "classroom", "park", "rooftop"))
        has_bed_prop = any("bed" in str(p.get("prop_kind", p.get("id", ""))).lower() for p in props_all) or bool((sc.get("background") or {}).get("template") == "bedroom")
        has_desk_prop = any("desk" in str(p.get("prop_kind", p.get("id", ""))).lower() or "table" in str(p.get("prop_kind", p.get("id", ""))).lower() for p in props_all) or bool((sc.get("background") or {}).get("template") in ("office", "classroom", "cafe"))

        obstacles = sc.get("obstacle_zones") or sc.get("collision_boundaries") or []
        walkable = sc.get("walkable_area")

        chars = sc.get("characters", [])
        for c_idx, ch in enumerate(chars if isinstance(chars, list) else []):
            if not isinstance(ch, dict):
                continue
            cid = str(ch.get("id", f"char_{c_idx}"))
            cpath = f"{spath}.characters[{c_idx}]"
            pose = str(ch.get("pose", "idle")).lower()
            scale = float(ch.get("scale", 1.0))

            # 1. Kiểm tra tham chiếu interact_with
            iw = ch.get("interact_with") or ch.get("target_prop")
            if iw and str(iw) not in prop_ids:
                rep.warnings.append(issue_cls(
                    "warning", sid, cid, "interact_with", f"{cpath}.interact_with", iw,
                    f"Đối tượng tương tác '{iw}' không thấy trong cảnh.",
                    "Khai báo object/prop có id tương ứng trong objects[] hoặc interactive_props[].",
                ))

            # 2. Kiểm tra tư thế ngồi / nằm / làm việc
            if pose in ("sitting", "sitting_talk", "eating") and not ch.get("sit_at") and not iw and not ch.get("floor_sit") and not has_seat_prop:
                rep.warnings.append(issue_cls(
                    "warning", sid, cid, "pose", f"{cpath}.pose", pose,
                    "Nhân vật ở tư thế ngồi nhưng cảnh chưa có ghế/sofa/giường hỗ trợ (nguy cơ ngồi lơ lửng).",
                    "Thêm vector_chair/vector_sofa + interact_with hoặc đặt floor_sit: true.",
                ))

            if pose in ("lying", "sleeping") and not iw and not ch.get("floor_lie") and not has_bed_prop:
                rep.warnings.append(issue_cls(
                    "warning", sid, cid, "pose", f"{cpath}.pose", pose,
                    "Nhân vật nằm nhưng chưa có giường hoặc bề mặt hỗ trợ.",
                    "Thêm vector_bed + interact_with hoặc đặt floor_lie: true.",
                ))

            if pose in ("typing", "writing") and not iw and not has_desk_prop:
                rep.warnings.append(issue_cls(
                    "warning", sid, cid, "pose", f"{cpath}.pose", pose,
                    f"Tư thế '{pose}' nhưng chưa thấy bàn làm việc/laptop trong cảnh.",
                    "Thêm vector_desk hoặc đặt ở ngữ cảnh bàn làm việc phù hợp.",
                ))

            # 3. Kiểm tra va chạm obstacle_zones & walkable_area
            pos = ch.get("position")
            check_pts: list[tuple[float, float]] = []
            if isinstance(pos, (list, tuple)) and len(pos) >= 2:
                check_pts.append((float(pos[0]), float(pos[1])))
            if isinstance(ch.get("move_to"), (list, tuple)) and len(ch["move_to"]) >= 2:
                check_pts.append((float(ch["move_to"][0]), float(ch["move_to"][1])))
            for pt_x, pt_y in check_pts:
                if isinstance(walkable, dict):
                    if not (float(walkable.get("x_min", 0.0)) <= pt_x <= float(walkable.get("x_max", 1.0)) and float(walkable.get("y_min", 0.0)) <= pt_y <= float(walkable.get("y_max", 1.0))):
                        rep.warnings.append(issue_cls(
                            "warning", sid, cid, "position", f"{cpath}.position", [pt_x, pt_y],
                            f"Điểm [{pt_x:.2f}, {pt_y:.2f}] nằm ngoài walkable_area.",
                            "Điều chỉnh tọa độ nằm trong vùng walkable_area.",
                        ))
                for ob in obstacles if isinstance(obstacles, list) else []:
                    if isinstance(ob, dict) and _point_in_box(pt_x, pt_y, ob):
                        rep.warnings.append(issue_cls(
                            "warning", sid, cid, "position", f"{cpath}.position", [pt_x, pt_y],
                            f"Vị trí [{pt_x:.2f}, {pt_y:.2f}] có nguy cơ xuyên qua vật cản '{ob.get('id', 'obstacle')}'.",
                            "Dùng movement_path / motion_path vòng qua vật cản hoặc chỉnh tọa độ.",
                        ))

            # 4. Kiểm tra tốc độ đi bộ nếu có move_to
            if pose == "walking" and len(check_pts) == 2:
                dist = abs(check_pts[1][0] - check_pts[0][0]) + abs(check_pts[1][1] - check_pts[0][1])
                if dist < 0.02 and dur > 2.5:
                    rep.warnings.append(issue_cls(
                        "warning", sid, cid, "move_to", f"{cpath}.move_to", check_pts[1],
                        "Nhân vật đi bộ gần như đứng yên tại chỗ (quãng đường quá ngắn so với thời lượng).",
                        "Tăng khoảng cách move_to hoặc chuyển sang pose idle/standing.",
                    ))

            # 5. Gợi ý thẩm mỹ (SUGGESTION)
            if scale < 0.55:
                rep.suggestions.append(issue_cls(
                    "suggestion", sid, cid, "scale", f"{cpath}.scale", scale,
                    f"Tỷ lệ nhân vật ({scale}) khá nhỏ so với khung hình.",
                    "Cân nhắc tăng scale lên khoảng 0.75–1.05 trừ khi là cảnh toàn rộng.",
                ))

        if not props_all and str(sc.get("camera", "static")) == "static" and dur > 5.0 and not (sc.get("background") or {}).get("template"):
            rep.suggestions.append(issue_cls(
                "suggestion", sid, None, "objects", f"{spath}.objects", None,
                "Cảnh kéo dài >5s nhưng chưa có đồ vật nền hoặc chuyển động camera.",
                "Có thể thêm đồ vật vector hoặc camera zoom nhẹ để tăng sức sống.",
            ))

