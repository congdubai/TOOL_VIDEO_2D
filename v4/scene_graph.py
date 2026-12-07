"""Scene Graph V4: Asset Registry, Parent-Child Transform, Attachment khớp nối & Camera."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

import animator
import character
import config
import style as style_lib
import subtitles
from scene_builder import SceneBuildResult
from v4.animation import evaluate_scene_animations, expand_animation_tracks
from v4.graphics import draw_v4_object, to_px
from v4.svg_renderer import parse_color


def _resolve_safe_svg_file(svg_file: str) -> str:
    """Chỉ cho phép đọc file SVG nằm trong thư mục assets/ hoặc workspace."""
    p = Path(svg_file)
    resolved = (config.BASE_DIR / p).resolve() if not p.is_absolute() else p.resolve()
    assets_root = config.ASSETS_DIR.resolve()
    if assets_root not in resolved.parents and resolved.parent != assets_root:
        raise ValueError(f"svg_file='{svg_file}' phải nằm trong thư mục assets/.")
    if not resolved.exists():
        raise FileNotFoundError(f"Không tìm thấy file SVG: {resolved}")
    return resolved.read_text(encoding="utf-8")


def resolve_object_with_asset(obj: dict[str, Any], assets: dict[str, Any]) -> dict[str, Any]:
    """Gộp định nghĩa asset từ registry với thuộc tính ghi đè ở instance."""
    aid = obj.get("asset_id")
    merged = {**(assets.get(aid, {}) if aid else {}), **obj}
    if merged.get("type") == "svg" or "svg" in merged or "svg_file" in merged:
        merged.setdefault("type", "svg")
        if not merged.get("svg") and merged.get("svg_file"):
            merged["_resolved_svg"] = _resolve_safe_svg_file(str(merged["svg_file"]))
        elif merged.get("svg"):
            merged["_resolved_svg"] = str(merged["svg"])
    return merged


def flatten_scene_objects(
    objects: list[dict[str, Any]],
    assets: dict[str, Any],
    parent_id: str | None = None,
) -> list[dict[str, Any]]:
    """Làm phẳng cây đối tượng (hỗ trợ cả `children` lồng nhau và `parent` tham chiếu)."""
    flat: list[dict[str, Any]] = []
    for raw in objects:
        resolved = resolve_object_with_asset(raw, assets)
        if parent_id and not resolved.get("parent"):
            resolved["parent"] = parent_id
        children = resolved.get("children", [])
        flat.append(resolved)
        if isinstance(children, list) and children and resolved.get("id"):
            flat.extend(flatten_scene_objects(children, assets, parent_id=str(resolved["id"])))
    return flat


def compute_world_transforms(
    flat_objects: list[dict[str, Any]],
    anim_state: dict[str, dict[str, Any]],
    char_anchors: dict[str, dict[str, tuple[float, float]]],
    out_w: int,
    out_h: int,
    local_t: float,
) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], dict[str, dict[str, Any]]]:
    """Tính world transform (x, y, rotation, scale_x, scale_y, opacity, visible) cho mọi node."""
    by_id: dict[str, dict[str, Any]] = {}
    for idx, obj in enumerate(flat_objects):
        oid = str(obj.get("id") or f"__obj_{idx}")
        obj["id"] = oid
        by_id[oid] = obj

    world_map: dict[str, dict[str, Any]] = {}

    def get_local(obj: dict[str, Any]) -> dict[str, Any]:
        oid = obj["id"]
        ov = anim_state.get(oid, {})
        loc = {
            "x": float(ov.get("x", obj.get("x", 0.5))),
            "y": float(ov.get("y", obj.get("y", 0.5))),
            "rotation": float(ov.get("rotation", obj.get("rotation", 0.0))),
            "scale_x": float(ov.get("scale_x", ov.get("scale", obj.get("scale_x", obj.get("scale", 1.0))))),
            "scale_y": float(ov.get("scale_y", ov.get("scale", obj.get("scale_y", obj.get("scale", 1.0))))),
            "opacity": float(ov.get("opacity", obj.get("opacity", 1.0))),
            "visible": bool(ov.get("visible", obj.get("visible", True))),
        }
        return loc

    def resolve_node(oid: str, stack: set[str]) -> dict[str, Any]:
        if oid in world_map:
            return world_map[oid]
        if oid in stack:
            raise ValueError(f"Phát hiện vòng lặp parent-child tại đối tượng '{oid}'.")
        obj = by_id[oid]
        loc = get_local(obj)
        pid = obj.get("parent")
        if pid and pid in by_id:
            ptf = resolve_node(pid, stack | {oid})
            # Biến đổi tọa độ cục bộ theo cha (tính theo pixel rồi quy về normalized)
            px_c, py_c = to_px(ptf["x"], out_w), to_px(ptf["y"], out_h)
            lx_off = to_px(loc["x"], out_w) * ptf["scale_x"]
            ly_off = to_px(loc["y"], out_h) * ptf["scale_y"]
            rad = math.radians(ptf["rotation"])
            wx = px_c + lx_off * math.cos(rad) - ly_off * math.sin(rad)
            wy = py_c + lx_off * math.sin(rad) + ly_off * math.cos(rad)
            tf = {
                "x": wx / max(1, out_w),
                "y": wy / max(1, out_h),
                "rotation": ptf["rotation"] + loc["rotation"],
                "scale_x": ptf["scale_x"] * loc["scale_x"],
                "scale_y": ptf["scale_y"] * loc["scale_y"],
                "opacity": ptf["opacity"] * loc["opacity"],
                "visible": ptf["visible"] and loc["visible"],
            }
        else:
            tf = loc

        # Attachment vào khớp nhân vật (r_hand, l_hand, head, hip, foot)
        attach = obj.get("attach")
        if isinstance(attach, dict):
            tid = str(attach.get("target_id", ""))
            anc = str(attach.get("anchor", "r_hand"))
            if tid in char_anchors and anc in char_anchors[tid]:
                ax, ay = char_anchors[tid][anc]
                off_x = to_px(float(attach.get("offset_x", 0.0)), out_w)
                off_y = to_px(float(attach.get("offset_y", 0.0)), out_h)
                tf["x"] = (ax + off_x) / max(1, out_w)
                tf["y"] = (ay + off_y) / max(1, out_h)

        world_map[oid] = tf
        return tf

    ordered_results: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for order_idx, obj in enumerate(flat_objects):
        oid = obj["id"]
        tf = resolve_node(oid, set())
        ov = anim_state.get(oid, {})
        enriched = dict(obj)
        for prop_k in ("value", "path_reveal", "fill", "stroke", "stroke_width", "text", "color"):
            if prop_k in ov:
                enriched[prop_k] = ov[prop_k]
        if "color" in ov and "fill" not in ov:
            enriched["fill"] = ov["color"]
        enriched["_phase"] = local_t * float(enriched.get("speed", 0.35))
        enriched["_order"] = order_idx
        ordered_results.append((enriched, tf))

    ordered_results.sort(key=lambda pair: (int(pair[0].get("z_index", 0)), pair[0]["_order"]))
    return ordered_results, world_map


def _apply_v4_camera(
    frame_img: Image.Image,
    camera_cfg: Any,
    anim_state: dict[str, dict[str, Any]],
    world_map: dict[str, dict[str, Any]],
    char_world_map: dict[str, tuple[float, float]],
    u: float,
    out_w: int,
    out_h: int,
) -> Image.Image:
    """Áp dụng camera (preset V3, shot wide/medium/close_up, focus_target theo ID, hoặc keyframe camera_x/y/zoom)."""
    shot_zooms = {"wide": 1.0, "wide_shot": 1.0, "medium": 1.35, "medium_shot": 1.35, "close_up": 1.85}
    cam_anim = anim_state.get("camera", {})
    if isinstance(camera_cfg, str) and not cam_anim:
        if camera_cfg == "static":
            return frame_img
        e = animator.ease_in_out(u)
        if camera_cfg in ("slow_zoom_in", "slow_zoom_out"):
            z = 1.0 + (config.CAMERA_ZOOM_FACTOR - 1.0) * (e if camera_cfg == "slow_zoom_in" else (1.0 - e))
            cw, ch = out_w / z, out_h / z
            box = ((out_w - cw) * 0.5, (out_h - ch) * 0.5, (out_w + cw) * 0.5, (out_h + ch) * 0.5)
            return frame_img.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)
        if camera_cfg in shot_zooms and shot_zooms[camera_cfg] > 1.0:
            z = shot_zooms[camera_cfg]
            cw, ch = out_w / z, out_h / z
            box = ((out_w - cw) * 0.5, (out_h - ch) * 0.5, (out_w + cw) * 0.5, (out_h + ch) * 0.5)
            return frame_img.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)
        return frame_img

    cx_norm = float(cam_anim.get("camera_x", cam_anim.get("x", 0.5)))
    cy_norm = float(cam_anim.get("camera_y", cam_anim.get("y", 0.5)))
    zoom = max(1.0, float(cam_anim.get("camera_zoom", cam_anim.get("zoom", 1.0))))

    if isinstance(camera_cfg, dict):
        shot_z = shot_zooms.get(str(camera_cfg.get("shot", "")), 1.0)
        zoom = max(1.0, float(cam_anim.get("camera_zoom", camera_cfg.get("zoom", shot_z))))
        target = camera_cfg.get("focus_target")
        if target:
            if target in world_map:
                cx_norm = float(world_map[target]["x"])
                cy_norm = float(world_map[target]["y"])
            elif target in char_world_map:
                cx_norm = char_world_map[target][0] / max(1, out_w)
                cy_norm = char_world_map[target][1] / max(1, out_h)
        elif "x" in camera_cfg or "y" in camera_cfg:
            cx_norm = float(cam_anim.get("camera_x", camera_cfg.get("x", cx_norm)))
            cy_norm = float(cam_anim.get("camera_y", camera_cfg.get("y", cy_norm)))

    if zoom <= 1.001 and abs(cx_norm - 0.5) < 1e-3 and abs(cy_norm - 0.5) < 1e-3:
        return frame_img

    cw = out_w / zoom
    ch = out_h / zoom
    cx = cx_norm * out_w
    cy = cy_norm * out_h
    x0 = max(0.0, min(out_w - cw, cx - cw * 0.5))
    y0 = max(0.0, min(out_h - ch, cy - ch * 0.5))
    return frame_img.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))


def render_v4_scene_frame(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    bg_res: SceneBuildResult | None,
    out_w: int,
    out_h: int,
    local_t: float,
    global_t: float,
    u: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Render 1 frame hoàn chỉnh của scene V4 (nền động hoặc template + nhân vật + SVG/primitives + camera)."""
    st = style_lib.load_style()
    theme_cfg = v4_doc.get("theme", {})
    palette_name = theme_cfg.get("palette") or (scene.get("background", {}) or {}).get("palette") or st.default_palette
    palette = dict(st.get_palette(palette_name))
    # Cho phép theme toàn cục ghi đè màu palette
    if isinstance(theme_cfg.get("colors"), dict):
        for ck, cv in theme_cfg["colors"].items():
            parsed = parse_color(cv, palette)
            if parsed is not None:
                palette[ck] = (parsed[0], parsed[1], parsed[2])

    # 1. Nền cơ sở (SceneBuildResult nếu dùng template, hoặc nền phẳng/dynamic LEGO)
    if bg_res is not None:
        base_rgba = Image.new("RGBA", (bg_res.width, bg_res.height), (255, 255, 255, 255))
        for ln in ("backdrop", "floor", "windows_decor", "mid"):
            base_rgba = Image.alpha_composite(base_rgba, bg_res.layers[ln])
        canvas_rgba = base_rgba.resize((out_w, out_h), resample=Image.Resampling.LANCZOS)
        ground_y_norm = bg_res.ground_y_norm
    else:
        bg_col = parse_color(scene.get("background_color", theme_cfg.get("background_color", "theme:wall")), palette, (242, 244, 248, 1.0))
        assert bg_col is not None
        canvas_rgba = Image.new("RGBA", (out_w, out_h), (bg_col[0], bg_col[1], bg_col[2], 255))
        ground_y_norm = 0.85

    # 2. Đánh giá Keyframe Animations
    presets = v4_doc.get("animation_presets", {})
    tracks = expand_animation_tracks(scene.get("animations", []), presets)
    anim_state = evaluate_scene_animations(tracks, local_t, global_t)

    # 3. Vẽ nhân vật & thu thập tọa độ khớp (l_hand, r_hand, head, hip, foot) để attachment bám theo
    char_anchors: dict[str, dict[str, tuple[float, float]]] = {}
    char_world_centers: dict[str, tuple[float, float]] = {}

    for cidx, ch in enumerate(scene.get("characters", [])):
        cid = str(ch.get("id", "hero"))
        key_id = str(ch.get("instance_id", cid))
        ov = anim_state.get(key_id, anim_state.get(cid, {}))
        if not bool(ov.get("visible", ch.get("visible", True))):
            continue

        pose = str(ov.get("pose", ch.get("pose", "idle")))
        expr = str(ov.get("expression", ch.get("expression", "neutral")))
        facing = str(ov.get("facing", ch.get("facing", "right")))
        scale = float(ov.get("scale", ch.get("scale", 1.0)))

        # Hỗ trợ tọa độ anchor hoặc position/move_to/keyframe x, y
        if "x" in ov or "y" in ov:
            fx = to_px(float(ov.get("x", 0.5)), out_w)
            fy = to_px(float(ov.get("y", ground_y_norm)), out_h)
            dist_px = abs(fx - to_px(float(ch.get("x", 0.5)), out_w))
        elif ch.get("sit_at") and bg_res is not None:
            seat = next((s for s in bg_res.seat_anchors if s.id == ch["sit_at"]), None)
            if seat is None:
                raise ValueError(f"sit_at='{ch['sit_at']}' không tồn tại trong cảnh.")
            fx = seat.x * (out_w / bg_res.width)
            fy = (seat.y + 0.15 * config.CHARACTER_BASE_HEIGHT * scale) * (out_h / bg_res.height)
            dist_px = 0.0
        elif ch.get("stand_at") and bg_res is not None:
            st_a = next((s for s in bg_res.stand_anchors if s.id == ch["stand_at"]), None)
            if st_a is None:
                raise ValueError(f"stand_at='{ch['stand_at']}' không tồn tại trong cảnh.")
            fx = st_a.x * (out_w / bg_res.width)
            fy = st_a.y * (out_h / bg_res.height)
            dist_px = 0.0
        else:
            pos = ch.get("position", [ch.get("x", 0.5), ch.get("y", ground_y_norm)])
            start_xy = character.resolve_position_px(pos, out_w, out_h, ground_y=ch.get("ground_y", ground_y_norm))
            if ch.get("move_to") is not None:
                end_xy = character.resolve_position_px(ch["move_to"], out_w, out_h, ground_y=ch.get("ground_y", ground_y_norm))
                fx = start_xy[0] + (end_xy[0] - start_xy[0]) * u
                fy = start_xy[1] + (end_xy[1] - start_xy[1]) * u
                dist_px = math.hypot(fx - start_xy[0], fy - start_xy[1])
            else:
                fx, fy = start_xy
                dist_px = 0.0

        char_defs = v4_doc.get("character_definitions") or v4_doc.get("characters") or {}
        resolved_design = ch.get("design") or (char_defs.get(cid) if isinstance(char_defs, dict) else None)
        char_rgba = character.draw_character(
            char_id=cid,
            pose=pose,
            t=local_t,
            position=(fx, fy),
            scale=scale,
            facing=facing,
            expression=expr,
            distance_px=dist_px,
            scene_u=u,
            speaking=bool(ch.get("speaking", False)),
            hold=ch.get("hold"),
            is_sitting=bool(ch.get("sit_at") or pose in ("sitting", "sitting_talk", "writing", "typing", "eating")),
            idle_config=ch.get("idle_config"),
            joint_overrides=ov.get("joint_overrides") or ch.get("joint_overrides"),
            shirt_color_override=ch.get("shirt_color"),
            npc_config=ch.get("npc_config") or {k: ch[k] for k in ("age_group", "hair_style", "hair_color", "glasses", "cheeks", "height_scale", "outfit_style", "body_shape") if k in ch},
            role=ch.get("role"),
            clothing_style=ch.get("clothing_style") or ch.get("outfit_style"),
            design=resolved_design if isinstance(resolved_design, dict) else None,
        )
        char_anchors[key_id] = character.get_character_world_anchors(char_rgba, (fx, fy))
        char_world_centers[key_id] = char_anchors[key_id].get("head", (fx, fy - 120))
        canvas_rgba = character.paste_character(canvas_rgba.convert("RGB"), char_rgba, (fx, fy)).convert("RGBA")

    # 4. Vẽ các đối tượng V4 (SVG, hình học, biểu đồ, text, mũi tên, hạt chuyển động) theo z_index
    assets = v4_doc.get("assets", {})
    flat_objs = flatten_scene_objects(scene.get("objects", []), assets)
    sorted_objs, world_map = compute_world_transforms(flat_objs, anim_state, char_anchors, out_w, out_h, local_t)

    for obj, tf in sorted_objs:
        if int(obj.get("z_index", 0)) < 100:
            canvas_rgba = draw_v4_object(canvas_rgba, obj, tf, out_w, out_h, palette, st)

    if bg_res is not None:
        fg_resized = bg_res.layers["foreground"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS)
        canvas_rgba = Image.alpha_composite(canvas_rgba, fg_resized)
        lt_resized = bg_res.layers["lighting"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS)
        canvas_rgba = Image.alpha_composite(canvas_rgba, lt_resized)

    for obj, tf in sorted_objs:
        if int(obj.get("z_index", 0)) >= 100:
            canvas_rgba = draw_v4_object(canvas_rgba, obj, tf, out_w, out_h, palette, st)

    # 5. Camera (focus_target, zoom, pan)
    cam_img = _apply_v4_camera(
        canvas_rgba.convert("RGB"),
        scene.get("camera", "static"),
        anim_state,
        world_map,
        char_world_centers,
        u,
        out_w,
        out_h,
    )

    # 6. Hậu kỳ & Phụ đề (ưu tiên scene.subtitle -> subtitles/subtitle_file/audio_timeline)
    frame_arr = animator._apply_post_processing(np.asarray(cam_img, dtype=np.uint8), rng)
    sub_settings = v4_doc.get("subtitle_settings", {})
    sub_text = scene.get("subtitle")
    if not sub_text:
        cues = v4_doc.get("_resolved_subtitle_cues")
        if cues is None:
            cues = subtitles.load_subtitle_cues(v4_doc)
            v4_doc["_resolved_subtitle_cues"] = cues
        sub_text = subtitles.get_subtitle_at_time(cues, global_t)

    if sub_text and str(sub_text).strip():
        frame_img = subtitles.apply_subtitle(
            Image.fromarray(frame_arr, mode="RGB"),
            str(sub_text),
            settings=sub_settings,
        )
        frame_arr = np.asarray(frame_img, dtype=np.uint8)

    return frame_arr

