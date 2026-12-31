"""Scene Graph V4: Asset Registry, Parent-Child Transform, Attachment khớp nối & Camera."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

import animator
import character
import config
import gpu_compositor
import style as style_lib
import subtitles
from scene_builder import SceneBuildResult
from v4.animation import evaluate_motion_path_spec, evaluate_movement_path, evaluate_pose_track, evaluate_scene_animations, expand_animation_tracks
from v4.graphics import draw_v4_object, to_px
from v4.svg_renderer import parse_color
from v5.perf_cache import (
    COMPILED_SCENE_CACHE,
    SUBTITLE_OVERLAY_CACHE,
    CompiledScene,
    stable_hash,
)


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
    scene_dur: float = 4.0,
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
        if isinstance(obj.get("motion_path"), dict) and "x" not in ov and "y" not in ov:
            mx, my, _, _, mang = evaluate_motion_path_spec(obj["motion_path"], local_t, scene_dur)
            loc["x"] = mx
            loc["y"] = my
            if bool(obj["motion_path"].get("auto_rotate", False)):
                loc["rotation"] = mang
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

        # Attachment vào khớp nhân vật (r_hand, l_hand, head, hip, foot) có hỗ trợ khung thời gian start_t / end_t
        attach = obj.get("attach")
        if isinstance(attach, dict):
            a_start = attach.get("start_t")
            a_end = attach.get("end_t")
            active = True
            if a_start is not None and local_t < float(a_start):
                active = False
            if a_end is not None and local_t > float(a_end):
                active = False
            if active:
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


def _compute_v4_camera_box(
    camera_cfg: Any,
    anim_state: dict[str, dict[str, Any]],
    world_map: dict[str, dict[str, Any]],
    char_world_map: dict[str, tuple[float, float]],
    u: float,
    out_w: int,
    out_h: int,
) -> tuple[float, float, float, float] | None:
    """Tính khung crop camera (None nếu static/không zoom)."""
    shot_zooms = {"wide": 1.0, "wide_shot": 1.0, "medium": 1.35, "medium_shot": 1.35, "close_up": 1.85}
    cam_anim = anim_state.get("camera", {})
    if isinstance(camera_cfg, str) and not cam_anim:
        if camera_cfg == "static":
            return None
        e = animator.ease_in_out(u)
        if camera_cfg in ("slow_zoom_in", "slow_zoom_out"):
            z = 1.0 + (config.CAMERA_ZOOM_FACTOR - 1.0) * (e if camera_cfg == "slow_zoom_in" else (1.0 - e))
            cw, ch = out_w / z, out_h / z
            return ((out_w - cw) * 0.5, (out_h - ch) * 0.5, (out_w + cw) * 0.5, (out_h + ch) * 0.5)
        if camera_cfg in shot_zooms and shot_zooms[camera_cfg] > 1.0:
            z = shot_zooms[camera_cfg]
            cw, ch = out_w / z, out_h / z
            return ((out_w - cw) * 0.5, (out_h - ch) * 0.5, (out_w + cw) * 0.5, (out_h + ch) * 0.5)
        return None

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
        return None

    cw = out_w / zoom
    ch = out_h / zoom
    cx = cx_norm * out_w
    cy = cy_norm * out_h
    x0 = max(0.0, min(out_w - cw, cx - cw * 0.5))
    y0 = max(0.0, min(out_h - ch, cy - ch * 0.5))
    return (x0, y0, x0 + cw, y0 + ch)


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
    box = _compute_v4_camera_box(camera_cfg, anim_state, world_map, char_world_map, u, out_w, out_h)
    if box is None:
        return frame_img
    return frame_img.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=box)


def _resolve_ergonomic_desk_objects(scene: dict[str, Any], out_w: int) -> list[dict[str, Any]]:
    """Tự động căn chỉnh tỷ lệ bàn/ghế theo scale nhân vật khi ngồi bàn, tự vẽ ghế nếu thiếu và căn ghế đúng dưới hông."""
    from v6.vector_props import get_vector_prop_metadata

    raw_scene_objs = list(scene.get("objects", []) or [])
    desk_chars: dict[str, float] = {}
    for ch in (scene.get("characters") or []):
        if (
            isinstance(ch, dict)
            and ch.get("interact_with")
            and str(ch.get("interaction") or "").strip().lower() in ("use_computer", "use_keyboard", "use_mouse", "sit_at_desk")
            and not bool(ch.get("lock_position", False))
        ):
            desk_chars[str(ch["interact_with"])] = float(ch.get("scale", 1.0))
    if not desk_chars:
        return raw_scene_objs

    desk_meta = get_vector_prop_metadata("vector_desk")
    chair_meta = get_vector_prop_metadata("vector_chair")
    chair_base_w = float(chair_meta["width"])
    chair_piv_x = float((chair_meta.get("pivot") or [0.5, 1.0])[0])
    chair_sa_x = float((chair_meta.get("seat_anchor") or [0.54, 0.58])[0])

    # Lưu thông tin từng bàn đang có nhân vật ngồi: (desk_oid, desk_x_px, target_chair_x_norm, desk_y, chair_sc, desk_z, flip_x, depth_z)
    desk_specs: list[dict[str, Any]] = []
    scaled_objs: list[dict[str, Any]] = []
    for o in raw_scene_objs:
        if isinstance(o, dict) and o.get("type") == "vector_prop":
            oid = str(o.get("id", ""))
            if o.get("prop_kind") == "vector_desk" and oid in desk_chars:
                ch_sc = desk_chars[oid]
                if "scale" not in o and "width" not in o and "height" not in o:
                    o = {**o, "scale": round(max(0.70, min(1.30, ch_sc * 0.80)), 4)}
                d_sc = float(o.get("scale", 1.0))
                d_w = to_px(float(o.get("width", desk_meta["width"])), out_w) * d_sc
                d_piv_x = float((o.get("pivot") or desk_meta.get("pivot") or [0.5, 1.0])[0])
                d_sa_x = float((o.get("seat_anchor") or desk_meta.get("seat_anchor") or [0.08, 0.54])[0])
                d_flip = bool(o.get("flip_x", False))
                if d_flip:
                    d_sa_x = 1.0 - d_sa_x
                d_x_px = to_px(float(o.get("x", 0.5)), out_w)
                seat_x_px = d_x_px - d_piv_x * d_w + d_sa_x * d_w
                ch_chair_sc = round(max(0.72, min(1.35, ch_sc * 0.85)), 4)
                c_w = chair_base_w * ch_chair_sc
                c_sa = (1.0 - chair_sa_x) if d_flip else chair_sa_x
                target_chair_x_px = seat_x_px - (c_sa - chair_piv_x) * c_w
                desk_specs.append({
                    "oid": oid,
                    "desk_x_px": d_x_px,
                    "ch_sc": ch_sc,
                    "chair_sc": ch_chair_sc,
                    "target_chair_x_norm": round(target_chair_x_px / max(1, out_w), 5),
                    "y": o.get("y", 0.85),
                    "z_index": int(o.get("z_index", 20)),
                    "flip_x": d_flip,
                    "depth_z": o.get("depth_z", o.get("parallax_factor")),
                    "matched": False,
                })
        scaled_objs.append(o)
    if not desk_specs:
        return scaled_objs

    final_objs: list[dict[str, Any]] = []
    for o in scaled_objs:
        if isinstance(o, dict) and o.get("type") == "vector_prop" and o.get("prop_kind") == "vector_chair":
            cx_ch = to_px(float(o.get("x", 0.5)), out_w)
            for ds in desk_specs:
                if not ds["matched"] and abs(cx_ch - ds["desk_x_px"]) <= 320.0 * max(1.0, ds["ch_sc"]):
                    ds["matched"] = True
                    o_new = dict(o)
                    if "scale" not in o and "width" not in o and "height" not in o:
                        o_new["scale"] = ds["chair_sc"]
                    if not bool(o.get("lock_position", False)):
                        # Căn ghế đúng dưới hông nhân vật theo mặt ghế thực tế
                        c_sc_eff = float(o_new.get("scale", 1.0))
                        c_w_eff = to_px(float(o_new.get("width", chair_base_w)), out_w) * c_sc_eff
                        c_sa_eff = float((o_new.get("seat_anchor") or [chair_sa_x, 0.58])[0])
                        if ds["flip_x"]:
                            c_sa_eff = 1.0 - c_sa_eff
                        d_seat_px = ds["target_chair_x_norm"] * out_w + ((1.0 - chair_sa_x if ds["flip_x"] else chair_sa_x) - chair_piv_x) * (chair_base_w * ds["chair_sc"])
                        o_new["x"] = round((d_seat_px - (c_sa_eff - chair_piv_x) * c_w_eff) / max(1, out_w), 5)
                        o_new["y"] = ds["y"]
                    o = o_new
                    break
        final_objs.append(o)

    # Nếu cảnh ngồi bàn không có sẵn vector_chair gần bàn -> tự thêm ghế dưới nhân vật, không để ngồi lơ lửng
    for ds in desk_specs:
        if not ds["matched"]:
            auto_chair: dict[str, Any] = {
                "id": f"{ds['oid']}__auto_chair",
                "type": "vector_prop",
                "prop_kind": "vector_chair",
                "x": ds["target_chair_x_norm"],
                "y": ds["y"],
                "scale": ds["chair_sc"],
                "z_index": max(1, ds["z_index"] - 2),
            }
            if ds["flip_x"]:
                auto_chair["flip_x"] = True
            if ds["depth_z"] is not None:
                auto_chair["depth_z"] = ds["depth_z"]
            final_objs.append(auto_chair)
    return final_objs


def compile_v4_scene(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    bg_res: SceneBuildResult | None,
    out_w: int,
    out_h: int,
) -> CompiledScene:
    """Biên dịch scene 1 lần: tách static/dynamic objects, dựng sẵn static layer và upload lên GPU."""
    st = style_lib.load_style()
    theme_cfg = v4_doc.get("theme", {})
    palette_name = theme_cfg.get("palette") or (scene.get("background", {}) or {}).get("palette") or st.default_palette
    palette = dict(st.get_palette(palette_name))
    if isinstance(theme_cfg.get("colors"), dict):
        for ck, cv in theme_cfg["colors"].items():
            parsed = parse_color(cv, palette)
            if parsed is not None:
                palette[ck] = (parsed[0], parsed[1], parsed[2])

    presets = v4_doc.get("animation_presets", {})
    tracks = expand_animation_tracks(scene.get("animations", []), presets)
    animated_ids: set[str] = {str(tr.get("target_id", "")) for tr in tracks if tr.get("target_id")}
    _scene_obj_fx_by_id: dict[str, list[dict[str, Any]]] = {}
    for _ofx in (scene.get("object_effects") or []):
        if isinstance(_ofx, dict) and _ofx.get("target_id"):
            _tid = str(_ofx["target_id"])
            animated_ids.add(_tid)
            _scene_obj_fx_by_id.setdefault(_tid, []).append(_ofx)

    assets = v4_doc.get("assets", {})
    _bed_poses_set = {
        "sleeping", "lying", "sleeping_on_back", "sleeping_on_side",
        "lying_on_back", "lying_on_side", "lying_with_phone",
        "lying_with_phone_two_hands", "resting_on_bed",
    }
    _bed_lying_targets: set[str] = {
        str(c.get("interact_with", ""))
        for c in (scene.get("characters") or [])
        if isinstance(c, dict) and (
            str(c.get("interaction", "")).lower() in ("lie_on_bed", "sleep_on_bed")
            or str(c.get("pose", "")).lower() in _bed_poses_set
            or any(isinstance(a, dict) and str(a.get("pose", "")).lower() in _bed_poses_set for a in (c.get("actions") or []))
        )
    }

    _has_blanket_obj = any(
        isinstance(o, dict) and "blanket" in str(o.get("id", "")).lower()
        for o in (scene.get("objects") or [])
    )
    _blanket_re = re.compile(r"(<(?:rect|path)[^>]*?(?:fill\s*=\s*['\"]#6997a0['\"]|id\s*=\s*['\"][^'\"]*blanket[^'\"]*['\"])[^>]*?/?>)", re.IGNORECASE)
    _vb_open_re = re.compile(r"(<svg\b[^>]*>)", re.IGNORECASE)

    raw_scene_objs = _resolve_ergonomic_desk_objects(scene, out_w)

    from v9.spatial import resolve_ground_plane_y, resolve_surface_attachment

    gp_y_norm = resolve_ground_plane_y(scene, default_y=float(bg_res.ground_y / out_h) if bg_res is not None else 0.85)
    scene_objs_resolved = resolve_surface_attachment(raw_scene_objs, out_w, out_h, gp_y_norm)

    raw_objs: list[dict[str, Any]] = []
    for o in scene_objs_resolved:
        if isinstance(o, dict) and o.get("type") == "vector_prop" and o.get("prop_kind") in ("vector_bed", "vector_table", "vector_desk", "vector_sofa", "vector_bicycle") and not o.get("part"):
            raw_objs.append({**o, "part": "rear", "z_index": int(o.get("z_index", 20))})
            if o.get("prop_kind") == "vector_bed" and str(o.get("id", "")) in _bed_lying_targets:
                # Chăn vector_bed có nhân vật nằm được dựng động theo mốc cơ thể và nhịp thở ở bước compositing (z_index=105)
                pass
            elif o.get("prop_kind") == "vector_bicycle":
                raw_objs.append({**o, "id": f"{o.get('id', 'bike')}__front", "part": "front", "depth_sorting": "auto", "z_index": int(o.get("z_index", 20)) + 3})
            else:
                raw_objs.append({**o, "id": f"{o.get('id', 'vprop')}__front", "part": "front", "depth_sorting": "auto", "z_index": max(115, int(o.get("z_index", 20)) + 95)})
        elif (
            isinstance(o, dict)
            and o.get("type") == "svg"
            and not _has_blanket_obj
            and _bed_lying_targets
            and "bed" in str(o.get("id", "")).lower()
            and isinstance(o.get("svg"), str)
        ):
            m_bl = _blanket_re.search(o["svg"])
            m_svg = _vb_open_re.search(o["svg"])
            if m_bl and m_svg:
                bl_elem = m_bl.group(1)
                rear_svg = o["svg"].replace(bl_elem, "", 1)
                # Nâng nhẹ mép chăn SVG lên gần cổ để phủ kín vai áo khi nằm
                if "900 430" in m_svg.group(1) and "x='390'" in bl_elem and "y='138'" in bl_elem:
                    bl_elem = bl_elem.replace("x='390'", "x='352'").replace("y='138'", "y='114'").replace("width='480'", "width='518'").replace("height='175'", "height='199'")
                front_svg = f"{m_svg.group(1)}{bl_elem}</svg>"
                raw_objs.append({**o, "svg": rear_svg})
                raw_objs.append({
                    **o,
                    "id": f"{o.get('id', 'bed')}__blanket_fg",
                    "svg": front_svg,
                    "z_index": 105,
                    "depth_sorting": "manual",
                })
            else:
                raw_objs.append(o)
        else:
            raw_objs.append(o)
    for pkey in ("ai_props", "interactive_props"):
        if isinstance(scene.get(pkey), list):
            for pr in scene[pkey]:
                if isinstance(pr, dict):
                    ptype = pr.get("type", "vector_prop" if pr.get("prop_kind") else "ai_prop")
                    if ptype == "vector_prop" and pr.get("prop_kind") in ("vector_bed", "vector_table", "vector_desk", "vector_sofa", "vector_bicycle") and not pr.get("part"):
                        raw_objs.append({**pr, "type": "vector_prop", "part": "rear", "z_index": int(pr.get("z_index", 20))})
                        _fz = (int(pr.get("z_index", 20)) + 3) if pr.get("prop_kind") == "vector_bicycle" else max(115, int(pr.get("z_index", 20)) + 95)
                        raw_objs.append({**pr, "type": "vector_prop", "id": f"{pr.get('id', 'vprop')}__front", "part": "front", "depth_sorting": "auto", "z_index": _fz})
                        continue
                    p_copy = {**pr, "type": ptype}
                    p_copy.setdefault("z_index", 20)
                    raw_objs.append(p_copy)
                    if pr.get("split_front_y_ratio") is not None:
                        split_r = float(pr["split_front_y_ratio"])
                        raw_objs.append({
                            **p_copy,
                            "id": f"{pr.get('id', pr.get('asset_id', 'prop'))}__front",
                            "crop_top_ratio": split_r,
                            "crop_bottom_ratio": 1.0,
                            "z_index": max(110, int(p_copy.get("z_index", 20)) + 100),
                            "pivot": [float((pr.get("pivot") or [0.5, 1.0])[0]), 1.0],
                        })
    flat_objs = flatten_scene_objects(raw_objs, assets)
    if _scene_obj_fx_by_id:
        for _fo in flat_objs:
            _foid = str(_fo.get("id", ""))
            if _foid in _scene_obj_fx_by_id:
                existing_fx = list(_fo.get("object_effects") or [])
                _fo["object_effects"] = existing_fx + _scene_obj_fx_by_id[_foid]

    parent_map = {str(o.get("id", "")): str(o.get("parent", "")) for o in flat_objs if o.get("parent")}
    changed = True
    while changed:
        changed = False
        for oid, pid in parent_map.items():
            if pid in animated_ids and oid not in animated_ids:
                animated_ids.add(oid)
                changed = True

    scene_depth_mode = str(scene.get("depth_sorting", "auto")).lower()
    _shot_cfg_c = scene.get("shot")
    if isinstance(_shot_cfg_c, dict) and _shot_cfg_c.get("target"):
        animated_ids.add(str(_shot_cfg_c["target"]))
    for _gi in (scene.get("interactions") or []):
        if isinstance(_gi, dict):
            for _gk in ("object", "door", "table"):
                if _gi.get(_gk):
                    animated_ids.add(str(_gi[_gk]))

    def _is_dynamic_obj(o: dict[str, Any]) -> bool:
        oid = str(o.get("id", ""))
        otype = str(o.get("type", "")).lower()
        if oid in animated_ids or o.get("attach") is not None or o.get("motion_path") is not None or int(o.get("z_index", 0)) >= 90:
            return True
        if o.get("depth_z") is not None or (o.get("parallax_factor") is not None and abs(float(o.get("parallax_factor", 1.0)) - 1.0) > 1e-3):
            return True
        if otype in ("flow_particles", "counter"):
            return True
        if o.get("parent") and str(o.get("parent")) in animated_ids:
            return True
        # V7 Dynamic Depth Sorting: đưa các đồ vật tương tác/SVG/prop vào pipeline sắp xếp chiều sâu động
        d_layer = str(o.get("depth_layer", "")).lower()
        o_ds = str(o.get("depth_sorting", scene_depth_mode)).lower()
        if d_layer not in ("background", "foreground") and o_ds == "auto":
            has_depth_meta = (
                o.get("depth_anchor") is not None
                or o.get("ground_contact") is not None
                or o.get("depth_override") is not None
                or o.get("part") is not None
            )
            if otype in ("vector_prop", "ai_prop", "image_layer", "prop") or has_depth_meta:
                return True
            # Chỉ depth-sort SVG/group như prop 2.5D khi có nhân vật trong scene và không đặt z_index nền/overlay rõ ràng
            if otype in ("svg", "group") and scene.get("characters") and "z_index" not in o:
                return True
        return False

    static_under_objs: list[dict[str, Any]] = []
    dynamic_under_objs: list[dict[str, Any]] = []
    static_over_objs: list[dict[str, Any]] = []
    dynamic_over_objs: list[dict[str, Any]] = []

    for o in sorted(flat_objs, key=lambda x: int(x.get("z_index", 0))):
        z = int(o.get("z_index", 0))
        if _is_dynamic_obj(o):
            if z < 100:
                dynamic_under_objs.append(o)
            else:
                dynamic_over_objs.append(o)
        else:
            if z < 100:
                static_under_objs.append(o)
            else:
                static_over_objs.append(o)

    if bg_res is not None:
        base_rgba = Image.new("RGBA", (bg_res.width, bg_res.height), (255, 255, 255, 255))
        for ln in ("backdrop", "floor", "windows_decor", "mid"):
            base_rgba = Image.alpha_composite(base_rgba, bg_res.layers[ln])
        static_under = base_rgba.resize((out_w, out_h), resample=Image.Resampling.LANCZOS)
        ground_y_norm = bg_res.ground_y_norm
    else:
        ai_bg_img: Image.Image | None = None
        bg_cfg = scene.get("background")
        render_mode = str(scene.get("render_mode") or ("ai_background" if isinstance(bg_cfg, dict) and (bg_cfg.get("ai_asset") or bg_cfg.get("prompt") or bg_cfg.get("image_path")) else "vector_only")).lower()
        if render_mode in ("ai_background", "hybrid") and isinstance(bg_cfg, dict):
            from v6.asset_library import find_existing_asset_image
            bg_path_str = bg_cfg.get("image_path")
            if not bg_path_str:
                bg_aid = str((bg_cfg.get("ai_asset") or {}).get("asset_id") or bg_cfg.get("asset_id") or f"bg_{scene.get('id', 'scene')}")
                found_bg = find_existing_asset_image(bg_aid, category="backgrounds")
                if found_bg is not None:
                    bg_path_str = str(found_bg)
            if bg_path_str and Path(str(bg_path_str)).exists():
                with Image.open(str(bg_path_str)) as bim:
                    ai_bg_img = bim.convert("RGBA").resize((out_w, out_h), resample=Image.Resampling.LANCZOS)
        if ai_bg_img is not None:
            static_under = ai_bg_img
            ground_y_norm = float(bg_cfg.get("ground_y_norm", 0.85)) if isinstance(bg_cfg, dict) else 0.85
        else:
            bg_col = parse_color(scene.get("background_color", theme_cfg.get("background_color", "theme:wall")), palette, (242, 244, 248, 1.0))
            assert bg_col is not None
            static_under = Image.new("RGBA", (out_w, out_h), (bg_col[0], bg_col[1], bg_col[2], 255))
            ground_y_norm = 0.85

    if static_under_objs:
        _, wmap = compute_world_transforms(static_under_objs, {}, {}, out_w, out_h, 0.0)
        for o in static_under_objs:
            oid = str(o.get("id", ""))
            tf = wmap.get(oid)
            if tf:
                static_under = draw_v4_object(static_under, o, tf, out_w, out_h, palette, st)

    static_over: Image.Image | None = None
    if bg_res is not None or static_over_objs:
        over = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
        if bg_res is not None:
            over = Image.alpha_composite(over, bg_res.layers["foreground"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS))
            over = Image.alpha_composite(over, bg_res.layers["lighting"].resize((out_w, out_h), resample=Image.Resampling.LANCZOS))
        if static_over_objs:
            _, wmap_o = compute_world_transforms(static_over_objs, {}, {}, out_w, out_h, 0.0)
            for o in static_over_objs:
                oid = str(o.get("id", ""))
                tf = wmap_o.get(oid)
                if tf:
                    over = draw_v4_object(over, o, tf, out_w, out_h, palette, st)
        if over.getbbox() is not None:
            static_over = over

    under_gpu = None
    over_gpu = None
    if gpu_compositor.is_gpu_available():
        gpu_compositor.trim_vram_caches(min_free_mb=1024)
        under_gpu = gpu_compositor.upload_rgb_to_gpu(static_under)
        if static_over is not None:
            over_gpu = gpu_compositor.upload_rgba_to_gpu(static_over)

    return CompiledScene(
        scene_id=str(scene.get("id", "scene")),
        out_w=out_w,
        out_h=out_h,
        ground_y_norm=ground_y_norm,
        palette=palette,
        tracks=tracks,
        dynamic_under_objs=dynamic_under_objs,
        dynamic_over_objs=dynamic_over_objs,
        static_under_rgba=static_under,
        static_over_rgba=static_over,
        static_under_gpu=under_gpu,
        static_over_gpu=over_gpu,
        has_dynamic_camera=("camera" in animated_ids) or (scene.get("camera", "static") != "static"),
    )


def _get_cached_subtitle_overlay(sub_text: str, out_w: int, out_h: int, sub_settings: dict[str, Any]) -> Image.Image:
    skey = (sub_text, out_w, out_h, stable_hash(sub_settings))
    cached = SUBTITLE_OVERLAY_CACHE.get(skey)
    if cached is not None:
        return cached
    ov = subtitles.render_subtitle_overlay(sub_text, out_w, out_h, settings=sub_settings)
    SUBTITLE_OVERLAY_CACHE.put(skey, ov)
    return ov


def _resolve_subtitle_overlay(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    global_t: float,
    out_w: int,
    out_h: int,
) -> Image.Image | None:
    raw_sub_settings = {**(v4_doc.get("subtitle_style") or {}), **(v4_doc.get("subtitle_settings") or {})}
    sub_enabled = bool(raw_sub_settings.get("enabled", True)) and bool(raw_sub_settings.get("burn_in", True))
    if not sub_enabled:
        return None
    from v8.karaoke_subtitle import chunk_words_into_subtitles, render_karaoke_overlay, resolve_karaoke_settings
    sub_settings = resolve_karaoke_settings(raw_sub_settings)
    if str(sub_settings.get("position", "bottom")).lower() == "bottom":
        mg_bottom_ys = [
            float(mg.get("y", 0.5))
            for mg in (scene.get("motion_graphics") or [])
            if isinstance(mg, dict) and 0.88 <= float(mg.get("y", 0.5)) <= 0.96
        ]
        if mg_bottom_ys:
            min_mg_y = min(mg_bottom_ys)
            safe_bm = min(110, max(int(sub_settings.get("bottom_margin", 55)), int(round((1.0 - min_mg_y) * 1080 + 40))))
            sub_settings["bottom_margin"] = safe_bm
    cues = v4_doc.get("_resolved_subtitle_cues")
    if cues is None:
        cues = subtitles.load_subtitle_cues(v4_doc)
        if not cues and any(isinstance(s, dict) and s.get("dialogue") for s in (v4_doc.get("scenes") or [])):
            from v_film.dialogue import extract_dialogue_subtitle_cues
            cues = extract_dialogue_subtitle_cues(v4_doc)
        if sub_settings.get("karaoke_mode") and cues:
            cues = chunk_words_into_subtitles(cues, max_words=int(sub_settings.get("max_words_per_chunk", 10)))
        v4_doc["_resolved_subtitle_cues"] = cues
    active_cue = subtitles.get_subtitle_cue_at_time(cues, global_t) if cues else None
    if active_cue and sub_settings.get("karaoke_mode") and active_cue.get("words"):
        return render_karaoke_overlay(active_cue, global_t, out_w, out_h, sub_settings)
    sub_text = active_cue["text"] if active_cue else scene.get("subtitle")
    if sub_text and str(sub_text).strip():
        return _get_cached_subtitle_overlay(str(sub_text), out_w, out_h, sub_settings)
    return None


def _finalize_v4_frame(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    cam_img: Image.Image,
    out_w: int,
    out_h: int,
    local_t: float,
    scene_dur: float,
    rng: np.random.Generator,
    has_v8_fx: bool,
    sub_overlay: Image.Image | None,
) -> np.ndarray:
    frame_arr = animator._apply_post_processing(np.asarray(cam_img, dtype=np.uint8), rng)
    if has_v8_fx and scene.get("post_processing"):
        from v8.post_processing import apply_cinematic_post_processing
        from v8.quality import resolve_quality_profile
        frame_arr = apply_cinematic_post_processing(
            frame_arr, scene["post_processing"], rng, resolve_quality_profile(v4_doc, scene)
        )
    if has_v8_fx and (scene.get("motion_graphics") or scene.get("animation_cues")):
        from v8.cues import compile_scene_cues
        from v8.motion_graphics import render_motion_graphics_layer
        tl_data = v4_doc.get("timeline_data") or v4_doc.get("_timeline_data")
        compiled_cues, _ = compile_scene_cues(scene, tl_data)
        all_mg = list(scene.get("motion_graphics") or []) + compiled_cues
        mg_layer = render_motion_graphics_layer(all_mg, out_w, out_h, local_t, scene_dur)
        if mg_layer is not None:
            mg_img = Image.fromarray(frame_arr, mode="RGB").convert("RGBA")
            mg_img.alpha_composite(mg_layer)
            frame_arr = np.asarray(mg_img.convert("RGB"), dtype=np.uint8)
    if scene.get("film_graphics"):
        from v_film.graphics_25d import render_film_graphics_overlay
        fg_layer = render_film_graphics_overlay(scene["film_graphics"], out_w, out_h, local_t, scene_dur)
        if fg_layer is not None:
            fg_img = Image.fromarray(frame_arr, mode="RGB").convert("RGBA")
            fg_img.alpha_composite(fg_layer)
            frame_arr = np.asarray(fg_img.convert("RGB"), dtype=np.uint8)
    if scene.get("components"):
        from v_challenge.components import render_challenge_components
        comp_layer = render_challenge_components(list(scene["components"]), out_w, out_h, local_t, scene_dur)
        if comp_layer is not None:
            c_img = Image.fromarray(frame_arr, mode="RGB").convert("RGBA")
            c_img.alpha_composite(comp_layer)
            frame_arr = np.asarray(c_img.convert("RGB"), dtype=np.uint8)
    if sub_overlay is not None:
        frame_img = Image.fromarray(frame_arr, mode="RGB").convert("RGBA")
        frame_img.alpha_composite(sub_overlay)
        return np.asarray(frame_img.convert("RGB"), dtype=np.uint8)
    return frame_arr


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
    """Render 1 frame hoàn chỉnh của scene V4 (Compiled Scene + Multi-Level Cache + GPU Acceleration)."""
    scene_style = str(scene.get("style") or v4_doc.get("style") or "story").strip().lower()
    if scene_style == "challenge":
        from v_challenge.renderer import render_challenge_scene_frame
        scene_dur_ch = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
        canvas_ch = render_challenge_scene_frame(v4_doc, scene, out_w, out_h, local_t, global_t, u)
        if scene.get("effects"):
            from v8.environment_fx import render_environment_effect
            from v8.quality import resolve_quality_profile
            v8_qc = resolve_quality_profile(v4_doc, scene)
            for ef in scene.get("effects", []) or []:
                if isinstance(ef, dict):
                    ef_layer = render_environment_effect(
                        ef, out_w, out_h, local_t, scene_dur_ch, particle_scale=v8_qc.particle_scale,
                    )
                    if ef_layer is not None:
                        canvas_ch.alpha_composite(ef_layer)
        sub_ov_ch = _resolve_subtitle_overlay(v4_doc, scene, global_t, out_w, out_h)
        has_v8_ch = bool(scene.get("post_processing") or scene.get("motion_graphics") or scene.get("animation_cues") or scene.get("effects"))
        return _finalize_v4_frame(
            v4_doc, scene, canvas_ch.convert("RGB"), out_w, out_h,
            local_t, scene_dur_ch, rng, has_v8_ch, sub_ov_ch,
        )

    if scene.get("set_id"):
        from v_film.sets import expand_film_set
        scene = expand_film_set(scene)
    if scene.get("action_chains"):
        from v_film.action_chain import expand_film_action_chains
        scene = expand_film_action_chains(scene)
    if scene.get("shot"):
        from v_film.cinematography import prepare_cinematic_shot_scene
        scene = prepare_cinematic_shot_scene(scene)

    _dialogue_state = None
    if scene.get("dialogue"):
        from v_film.dialogue import resolve_scene_dialogue_state
        _dialogue_state = resolve_scene_dialogue_state(
            v4_doc, scene, local_t, fps=int(v4_doc.get("fps", config.DEFAULT_FPS)),
        )

    _film_setting = str(scene.get("setting") or "").strip().lower() if scene_style == "film" else ""
    if scene_style == "film" and _film_setting == "island_3d":
        from v_challenge.island_3d import render_island_3d_frame
        scene_dur_i3d = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
        canvas_i3d = render_island_3d_frame(scene, local_t, scene_dur_i3d, out_w, out_h)
        if scene.get("effects"):
            from v8.environment_fx import render_environment_effect
            from v8.quality import resolve_quality_profile
            v8_qi = resolve_quality_profile(v4_doc, scene)
            for ef in scene.get("effects", []) or []:
                if isinstance(ef, dict):
                    ef_layer = render_environment_effect(
                        ef, out_w, out_h, local_t, scene_dur_i3d, particle_scale=v8_qi.particle_scale,
                    )
                    if ef_layer is not None:
                        canvas_i3d.alpha_composite(ef_layer)
        if scene.get("lighting"):
            from v8.lighting_shadow import apply_dynamic_lighting
            canvas_i3d = apply_dynamic_lighting(canvas_i3d, scene["lighting"], out_w, out_h, local_t, scene_dur_i3d)
        sub_ov_i3d = _resolve_subtitle_overlay(v4_doc, scene, global_t, out_w, out_h)
        has_v8_i3d = bool(scene.get("post_processing") or scene.get("motion_graphics") or scene.get("animation_cues") or scene.get("effects") or scene.get("lighting"))
        return _finalize_v4_frame(
            v4_doc, scene, canvas_i3d.convert("RGB"), out_w, out_h,
            local_t, scene_dur_i3d, rng, has_v8_i3d, sub_ov_i3d,
        )

    if str(scene.get("space", "2d")).strip().lower() == "3d":
        from v3d.scene3d import render_3d_world_canvas
        scene_dur_3d = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
        canvas_3d, char_centers_3d = render_3d_world_canvas(
            v4_doc, scene, out_w, out_h, local_t, global_t, u, dialogue_state=_dialogue_state,
        )
        if scene.get("effects"):
            from v8.environment_fx import render_environment_effect
            from v8.quality import resolve_quality_profile
            v8_q3d = resolve_quality_profile(v4_doc, scene)
            for ef in scene.get("effects", []) or []:
                if isinstance(ef, dict):
                    t_xy = char_centers_3d.get(str(ef.get("target_id", "")))
                    ef_layer = render_environment_effect(
                        ef, out_w, out_h, local_t, scene_dur_3d,
                        particle_scale=v8_q3d.particle_scale, target_xy=t_xy,
                    )
                    if ef_layer is not None:
                        canvas_3d.alpha_composite(ef_layer)
        if scene.get("lighting"):
            from v8.lighting_shadow import apply_dynamic_lighting
            canvas_3d = apply_dynamic_lighting(
                canvas_3d, scene["lighting"], out_w, out_h, local_t, scene_dur_3d,
                char_centers=char_centers_3d,
            )
        rgb_3d = canvas_3d.convert("RGB")
        if scene.get("shot"):
            from v_film.cinematography import compute_film_shot_box
            _facings_3d = {
                str(c.get("instance_id") or c.get("id") or ""): str(c.get("facing", "")).lower()
                for c in (scene.get("characters") or []) if isinstance(c, dict)
            }
            _shot_box_3d = compute_film_shot_box(
                scene.get("shot"),
                char_anchors={},
                char_centers=char_centers_3d,
                obj_centers={},
                out_w=out_w,
                out_h=out_h,
                u=u,
                active_speaker=_dialogue_state.active_speaker if _dialogue_state is not None else None,
                char_facings=_facings_3d,
            )
            if _shot_box_3d is not None:
                rgb_3d = rgb_3d.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=_shot_box_3d)
        sub_ov_3d = _resolve_subtitle_overlay(v4_doc, scene, global_t, out_w, out_h)
        has_v8_3d = bool(scene.get("post_processing") or scene.get("motion_graphics") or scene.get("animation_cues") or scene.get("effects") or scene.get("lighting"))
        return _finalize_v4_frame(
            v4_doc, scene, rgb_3d, out_w, out_h,
            local_t, scene_dur_3d, rng, has_v8_3d, sub_ov_3d,
        )

    st = style_lib.load_style()
    if bg_res is None and isinstance(scene.get("background"), dict) and scene["background"].get("template"):
        import scene_builder as _sb_auto
        _bg_d = scene["background"]
        bg_res = _sb_auto.build_scene(
            template=str(_bg_d["template"]),
            width=out_w,
            height=out_h,
            palette=_bg_d.get("palette"),
            time_of_day=str(_bg_d.get("time_of_day", "day")),
            weather=str(_bg_d.get("weather", "clear")),
            mood=str(_bg_d.get("mood", "warm")),
            props=_bg_d.get("props"),
            exclude_props=_bg_d.get("exclude_props"),
            seed=int(_bg_d.get("seed", 0)),
        )
    ckey = (
        id(v4_doc),
        str(scene.get("id", "")),
        float(scene.get("start", 0.0)),
        out_w,
        out_h,
        id(bg_res),
    )
    compiled: CompiledScene | None = COMPILED_SCENE_CACHE.get(ckey)
    if compiled is None:
        compiled = compile_v4_scene(v4_doc, scene, bg_res, out_w, out_h)
        COMPILED_SCENE_CACHE.put(ckey, compiled)

    palette = compiled.palette
    ground_y_norm = compiled.ground_y_norm

    anim_state = evaluate_scene_animations(compiled.tracks, local_t, global_t)

    char_anchors: dict[str, dict[str, tuple[float, float]]] = {}
    char_world_centers: dict[str, tuple[float, float]] = {}
    char_debug_focus: dict[str, dict[str, Any]] = {}
    char_patches: list[tuple[Image.Image, tuple[float, float]]] = []
    char_depth_meta: list[dict[str, Any]] = []

    scene_dur = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
    char_defs = v4_doc.get("character_definitions") or v4_doc.get("characters") or {}
    scene_props_by_id: dict[str, dict[str, Any]] = {}
    for src_list in (_resolve_ergonomic_desk_objects(scene, out_w), scene.get("ai_props", []), scene.get("interactive_props", [])):
        if isinstance(src_list, list):
            for item in src_list:
                if isinstance(item, dict) and (item.get("id") or item.get("asset_id")):
                    scene_props_by_id[str(item.get("id") or item.get("asset_id"))] = item

    # Tính trước trạng thái động (x, y, flip_x, wheel_angle, crank_angle) cho vector_bicycle theo local_t
    bike_states: dict[str, dict[str, Any]] = {}
    from v6.vector_props import get_vector_prop_metadata as _get_vpm_bike
    for _pid, _pobj in list(scene_props_by_id.items()):
        if isinstance(_pobj, dict) and _pobj.get("prop_kind") == "vector_bicycle":
            _bm = _get_vpm_bike("vector_bicycle")
            _ov_b = anim_state.get(_pid, {})
            _x0 = to_px(float(_pobj.get("x", 0.5)), out_w)
            _y0 = to_px(float(_pobj.get("y", ground_y_norm)), out_h)
            _bx, _by = _x0, _y0
            if "x" in _ov_b or "y" in _ov_b:
                _bx = to_px(float(_ov_b.get("x", _pobj.get("x", 0.5))), out_w)
                _by = to_px(float(_ov_b.get("y", _pobj.get("y", ground_y_norm))), out_h)
            elif isinstance(_pobj.get("move_to"), (list, tuple)) and len(_pobj["move_to"]) >= 2:
                _mdur = max(0.01, float(_pobj.get("move_duration", scene_dur)))
                _mstart = float(_pobj.get("move_start", 0.0))
                _mu = max(0.0, min(1.0, (local_t - _mstart) / _mdur))
                _x1 = to_px(float(_pobj["move_to"][0]), out_w)
                _y1 = to_px(float(_pobj["move_to"][1]), out_h)
                _bx = _x0 + (_x1 - _x0) * _mu
                _by = _y0 + (_y1 - _y0) * _mu
            _bscale = float(_ov_b.get("scale", _pobj.get("scale", 1.0)))
            _bh_px = to_px(float(_pobj.get("height", _bm["height"])), out_h) * _bscale
            _w_rad_px = max(8.0, float(_pobj.get("wheel_radius_norm", _bm.get("wheel_radius_norm", 0.2829))) * _bh_px)
            _travel = _bx - _x0
            # Xác định hướng xe: ưu tiên flip_x trên prop, sau đó move_to, cuối cùng facing của nhân vật cưỡi xe
            _bflip = bool(_pobj.get("flip_x", False))
            if "flip_x" not in _pobj:
                if isinstance(_pobj.get("move_to"), (list, tuple)) and len(_pobj["move_to"]) >= 2:
                    _tx1 = to_px(float(_pobj["move_to"][0]), out_w)
                    if abs(_tx1 - _x0) > 1.0:
                        _bflip = (_tx1 < _x0)
                else:
                    for _c_chk in scene.get("characters", []):
                        if isinstance(_c_chk, dict) and str(_c_chk.get("interact_with") or "") == _pid and str(_c_chk.get("interaction") or "").lower() == "ride_bicycle":
                            if str(_c_chk.get("facing", "")).lower() == "left":
                                _bflip = True
                            break
            _w_ang = abs(_travel) / _w_rad_px
            _c_ang = _w_ang * float(_pobj.get("crank_gear_ratio", 0.65))
            bike_states[_pid] = {
                "x": _bx,
                "y": _by,
                "x_norm": _bx / max(1.0, float(out_w)),
                "y_norm": _by / max(1.0, float(out_h)),
                "flip_x": _bflip,
                "wheel_angle": _w_ang,
                "crank_angle": _c_ang,
            }
            scene_props_by_id[_pid] = {
                **_pobj,
                "x": _bx,
                "y": _by,
                "flip_x": _bflip,
                "wheel_angle": _w_ang,
                "crank_angle": _c_ang,
            }
    # GĐ6: Film grasping/handoff/door/hug/hold_hands IK & collision prevention
    _film_inter_res = None
    _film_coll_pos: dict[str, tuple[float, float]] = {}
    if scene_style == "film" or scene.get("interactions"):
        from v6.vector_props import get_vector_prop_metadata as _get_vpm_g6
        from v_film.interactions import resolve_film_collisions, resolve_film_interactions
        _g6_props_px: dict[str, dict[str, float]] = {}
        for _gpid, _gpobj in scene_props_by_id.items():
            _gpk = str(_gpobj.get("prop_kind", "")).lower()
            _gm = _get_vpm_g6(_gpk) if _gpk else {"width": 200, "height": 200}
            _gsc = float(_gpobj.get("scale", 1.0))
            _g6_props_px[_gpid] = {
                "x": to_px(float(_gpobj.get("x", 0.5)), out_w),
                "y": to_px(float(_gpobj.get("y", ground_y_norm)), out_h),
                "w": to_px(float(_gpobj.get("width", _gm.get("width", 200))), out_w) * _gsc,
                "h": to_px(float(_gpobj.get("height", _gm.get("height", 200))), out_h) * _gsc,
                "prop_kind": _gpk,
            }
        _g6_cpos: dict[str, tuple[float, float]] = {}
        _g6_cscales: dict[str, float] = {}
        _g6_cfacings: dict[str, str] = {}
        _g6_csitting: dict[str, bool] = {}
        _g6_ciw: dict[str, str] = {}
        for _gc in (scene.get("characters") or []):
            if not isinstance(_gc, dict):
                continue
            _gkid = str(_gc.get("instance_id") or _gc.get("id") or "")
            if not _gkid:
                continue
            _gpos = _gc.get("position", [_gc.get("x", 0.5), _gc.get("y", ground_y_norm)])
            _gxy = character.resolve_position_px(_gpos, out_w, out_h, ground_y=_gc.get("ground_y", ground_y_norm))
            _g6_cpos[_gkid] = (float(_gxy[0]), float(_gxy[1]))
            _g6_cscales[_gkid] = float(_gc.get("scale", 1.0))
            _g6_cfacings[_gkid] = str(_gc.get("facing", "right")).lower()
            _ginter = str(_gc.get("interaction") or "").lower()
            _gpose = str(_gc.get("pose") or "").lower()
            _g6_csitting[_gkid] = _ginter in ("sit_on_chair", "sit_at_desk", "use_computer", "sit_on_sofa", "sit_on_bed", "lie_on_bed", "sleep_on_bed") or _gpose.startswith(("sitting", "sofa_", "typing", "sleeping", "lying"))
            _g6_ciw[_gkid] = str(_gc.get("interact_with") or "")
        _film_inter_res = resolve_film_interactions(
            scene, _g6_cpos, _g6_cscales, _g6_cfacings, _g6_props_px, local_t, out_w, out_h,
        )
        if _film_inter_res.char_pos_adjust_by_id:
            for _adj_cid, _adj_xy in _film_inter_res.char_pos_adjust_by_id.items():
                _g6_cpos[_adj_cid] = _adj_xy
        _film_coll_pos = resolve_film_collisions(
            _g6_cpos, _g6_cscales, _g6_csitting, _g6_ciw, _g6_props_px, out_w,
            hugging_pairs=_film_inter_res.hugging_pairs,
        )

    _top_chars_map = v4_doc.get("characters") if isinstance(v4_doc.get("characters"), dict) else {}
    for cidx, _raw_ch in enumerate(scene.get("characters", [])):
        cid = str(_raw_ch.get("id", "hero"))
        if cid in _top_chars_map and isinstance(_top_chars_map[cid], dict):
            ch = {**_top_chars_map[cid], **_raw_ch}
        else:
            ch = _raw_ch
        key_id = str(ch.get("instance_id", cid))
        ov = anim_state.get(key_id, anim_state.get(cid, {}))
        if not bool(ov.get("visible", ch.get("visible", True))):
            continue

        interaction_res: dict[str, Any] = {}
        if ch.get("interaction"):
            from v6.asset_library import load_asset_metadata
            from v6.interaction import resolve_character_interaction
            from v6.vector_props import get_vector_prop_metadata
            target_pid = str(ch.get("interact_with") or ch.get("target_prop") or "")
            prop_obj = scene_props_by_id.get(target_pid, {})
            if prop_obj:
                p_aid = str(prop_obj.get("asset_id") or prop_obj.get("id") or target_pid)
                p_meta = get_vector_prop_metadata(str(prop_obj["prop_kind"])) if prop_obj.get("prop_kind") else load_asset_metadata(p_aid)
                p_px = {
                    **prop_obj,
                    "x": to_px(float(prop_obj.get("x", 0.5)), out_w),
                    "y": to_px(float(prop_obj.get("y", ground_y_norm)), out_h),
                    "width": to_px(float(prop_obj.get("width", p_meta.get("width", 200))), out_w),
                    "height": to_px(float(prop_obj.get("height", p_meta.get("height", 200))), out_h),
                }
                interaction_res = resolve_character_interaction(ch, p_px, p_meta)
                if (
                    ch.get("interaction") in ("use_computer", "use_keyboard", "use_mouse", "sit_at_desk")
                    and not bool(ch.get("lock_position", False))
                    and p_px.get("prop_kind") == "vector_desk"
                ):
                    # Nếu trong cảnh có sẵn vector_chair gần bàn, căn x nhân vật vào mặt ghế (trong tầm tay với bàn phím) để không ngồi lệch khỏi ghế
                    from v6.interaction import _norm_anchor_to_world
                    _eff_sc_c = float(ch.get("scale", 1.0))
                    _kb_x = interaction_res.get("ik_targets", {}).get("r_hand", (float(p_px["x"]), 0.0))[0]
                    for _oo in scene_props_by_id.values():
                        if isinstance(_oo, dict) and _oo.get("prop_kind") == "vector_chair":
                            _cm = get_vector_prop_metadata("vector_chair")
                            _cs = float(_oo.get("scale", 1.0))
                            _cw = to_px(float(_oo.get("width", _cm["width"])), out_w) * _cs
                            _ch_h = to_px(float(_oo.get("height", _cm["height"])), out_h) * _cs
                            _c_sa = _norm_anchor_to_world(
                                _oo.get("seat_anchor") or _cm.get("seat_anchor"),
                                to_px(float(_oo.get("x", 0.5)), out_w),
                                to_px(float(_oo.get("y", ground_y_norm)), out_h),
                                _cw,
                                _ch_h,
                                _oo.get("pivot") or _cm.get("pivot"),
                            )
                            if abs(_c_sa[0] - float(interaction_res.get("x", _c_sa[0]))) <= 95.0 * max(1.0, _eff_sc_c) and abs(_kb_x - _c_sa[0]) <= 80.0 * _eff_sc_c:
                                interaction_res["x"] = _c_sa[0]
                                break

        # Hỗ trợ pose_sequence / actions trực tiếp trên character ngoài animation tracks
        prev_pose = ov.get("_prev_pose")
        pose_blend = float(ov.get("_pose_blend", 1.0))
        pose = str(ov.get("pose", ch.get("pose", interaction_res.get("pose", "idle"))))
        if pose in ("sleeping", "lying", "sleeping_on_back", "sleeping_on_side", "lying_on_back", "lying_on_side"):
            _has_attached_phone = any(
                isinstance(oo, dict)
                and "phone" in str(oo.get("id", "")).lower()
                and isinstance(oo.get("attach"), dict)
                and str(oo["attach"].get("target_id", "")) == cid
                for oo in (scene.get("objects") or [])
            )
            if _has_attached_phone:
                pose = "lying_with_phone"
        expr = str(ov.get("expression", ch.get("expression", "neutral")))
        facing = str(ov.get("facing", ch.get("facing", interaction_res.get("facing", "right"))))
        seq_focus_target: Any = None
        seq_l_gest: str | None = None
        seq_r_gest: str | None = None
        seq_hold: Any = None
        seq = ch.get("actions") or ch.get("pose_sequence")
        if not seq and ch.get("clip"):
            from v5.skeleton import REUSABLE_ANIMATION_CLIPS
            _clip_pts = REUSABLE_ANIMATION_CLIPS.get(str(ch["clip"]).strip().lower())
            if _clip_pts:
                seq = [{"t": round(float(cp["u"]) * scene_dur, 4), **{k: v for k, v in cp.items() if k != "u"}} for cp in _clip_pts]
        if isinstance(seq, list) and seq and "pose" not in ov:
            p_res = evaluate_pose_track({"keyframes": seq}, local_t, global_t)
            if p_res is not None:
                prev_pose, pose, pose_blend = p_res
            sorted_seq = sorted(seq, key=lambda k: float(k.get("t", 0.0)))
            for skf in sorted_seq:
                if float(skf.get("t", 0.0)) <= local_t:
                    if skf.get("expression"):
                        expr = str(skf["expression"])
                    if skf.get("facing") and "facing" not in ov:
                        facing = str(skf["facing"])
                    if skf.get("focus_target") is not None:
                        seq_focus_target = skf["focus_target"]
                    if skf.get("l_hand_gesture"):
                        seq_l_gest = str(skf["l_hand_gesture"])
                    if skf.get("r_hand_gesture"):
                        seq_r_gest = str(skf["r_hand_gesture"])
                    if "hold" in skf:
                        seq_hold = skf["hold"]

        scale = float(ov.get("scale", ch.get("scale", interaction_res.get("scale", 1.0))))
        walk_speed = ov.get("walk_speed", ov.get("speed", ch.get("walk_speed", ch.get("speed"))))
        travel_dx = 0.0

        if isinstance(ch.get("motion_path"), dict) and "x" not in ov and "y" not in ov:
            nx, ny, d_norm, dx_norm, _ = evaluate_motion_path_spec(ch["motion_path"], local_t, scene_dur)
            fx = to_px(nx, out_w)
            fy = to_px(ny, out_h)
            dist_px = d_norm * out_w
            travel_dx = dx_norm
            if (facing == "auto" or (facing == "front" and pose in ("walking", "running"))) and abs(dx_norm) > 1e-4:
                facing = "right" if dx_norm >= 0 else "left"
        elif isinstance(ch.get("movement_path"), list) and ch["movement_path"] and "x" not in ov and "y" not in ov:
            nx, ny, d_norm, dx_norm = evaluate_movement_path(ch["movement_path"], local_t, scene_dur)
            fx = to_px(nx, out_w)
            fy = to_px(ny, out_h)
            dist_px = d_norm * out_w
            travel_dx = dx_norm
            if (facing == "auto" or (facing == "front" and pose in ("walking", "running"))) and abs(dx_norm) > 1e-4:
                facing = "right" if dx_norm >= 0 else "left"
        elif "x" in ov or "y" in ov:
            fx = to_px(float(ov.get("x", 0.5)), out_w)
            fy = to_px(float(ov.get("y", ground_y_norm)), out_h)
            start_x_px = to_px(float(ch.get("position", [ch.get("x", 0.5), ground_y_norm])[0] if isinstance(ch.get("position"), list) else ch.get("x", 0.5)), out_w)
            dist_px = abs(fx - start_x_px)
        elif "x" in interaction_res and "y" in interaction_res and (
            ("x" not in ch and "position" not in ch and ch.get("move_to") is None)
            or (
                ch.get("interact_with")
                and ch.get("interaction") in ("use_computer", "use_keyboard", "use_mouse", "sit_at_desk", "sit_on_chair", "sit_on_sofa", "sit_on_bed", "lie_on_bed", "sleep_on_bed", "ride_bicycle")
                and ch.get("move_to") is None
                and not bool(ch.get("lock_position", False))
            )
        ):
            fx = float(interaction_res["x"])
            fy = float(interaction_res["y"])
            dist_px = 0.0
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
                move_dur = float(ch.get("move_duration", 0.0))
                if move_dur > 1e-4:
                    move_u = max(0.0, min(1.0, local_t / move_dur))
                else:
                    move_u = u
                fx = start_xy[0] + (end_xy[0] - start_xy[0]) * move_u
                fy = start_xy[1] + (end_xy[1] - start_xy[1]) * move_u
                dist_px = math.hypot(fx - start_xy[0], fy - start_xy[1])
                if (facing == "auto" or (facing == "front" and pose in ("walking", "running"))) and abs(end_xy[0] - start_xy[0]) > 1.0:
                    facing = "right" if end_xy[0] >= start_xy[0] else "left"
            else:
                fx, fy = start_xy
                dist_px = 0.0

        # Hợp nhất joint_overrides + keyframe từng khớp (head_rotation, torso_rotation, l_arm...)
        merged_joints: dict[str, float] = dict(ch.get("joint_overrides") or {})
        if isinstance(ov.get("joint_overrides"), dict):
            merged_joints.update({k: float(v) for k, v in ov["joint_overrides"].items()})
        for jk, src_k in (
            ("head", "head_rotation"), ("head", "head_angle"), ("head", "head"),
            ("torso", "torso_rotation"), ("torso", "torso_angle"), ("torso", "torso"),
            ("l_arm", "l_arm"), ("r_arm", "r_arm"),
            ("l_elbow", "l_elbow"), ("r_elbow", "r_elbow"),
            ("l_leg", "l_leg"), ("r_leg", "r_leg"),
            ("l_knee", "l_knee"), ("r_knee", "r_knee"),
        ):
            if src_k in ov and not isinstance(ov[src_k], dict):
                merged_joints[jk] = float(ov[src_k])

        # Hỗ trợ hand_targets / foot_targets trong hệ tọa độ normalized [nx, ny] -> chuyển về local patch
        resolved_design = ch.get("design") or (char_defs.get(cid) if isinstance(char_defs, dict) else None)
        h_scale = float(resolved_design.get("height_scale", 1.0)) if isinstance(resolved_design, dict) else 1.0
        eff_s = scale * h_scale
        base_h_px = config.CHARACTER_BASE_HEIGHT * eff_s
        patch_w = max(260, int(round(base_h_px * 1.45)))
        patch_h = max(300, int(round(base_h_px * 1.50)))
        patch_cx = patch_w * 0.5
        patch_gy = patch_h * 0.88

        ik_local: dict[str, tuple[float, float]] = {}
        inter_ik = interaction_res.get("ik_targets") or {}
        if ch.get("interaction") == "ride_bicycle" and "seat_y" in interaction_res:
            ik_local["__hip_y"] = (patch_cx, patch_gy + (float(interaction_res["seat_y"]) - fy))
        for tk, tpt in inter_ik.items():
            if isinstance(tpt, (list, tuple)) and len(tpt) >= 2:
                wx = to_px(float(tpt[0]), out_w)
                wy = to_px(float(tpt[1]), out_h)
                lx = patch_cx + (wx - fx)
                if facing == "left":
                    lx = patch_w - lx
                ly = patch_gy + (wy - fy)
                ik_local[str(tk)] = (lx, ly)
        raw_targets = dict(ch.get("hand_targets") or {})
        raw_targets.update(ch.get("foot_targets") or {})
        for tk in ("l_hand", "r_hand", "l_foot", "r_foot"):
            tval = ov.get(f"{tk}_target", raw_targets.get(tk))
            if isinstance(tval, (list, tuple)) and len(tval) >= 2:
                wx = to_px(float(tval[0]), out_w)
                wy = to_px(float(tval[1]), out_h)
                lx = patch_cx + (wx - fx)
                if facing == "left":
                    lx = patch_w - lx
                ly = patch_gy + (wy - fy)
                ik_local[tk] = (lx, ly)

        from v5.pose_library import get_pose_definition
        _pdef = get_pose_definition(pose)
        l_gest = seq_l_gest or ov.get("l_hand_gesture", ch.get("l_hand_gesture", ov.get("hand_gesture", ch.get("hand_gesture", interaction_res.get("l_hand_gesture", _pdef.l_hand if _pdef else None)))))
        r_gest = seq_r_gest or ov.get("r_hand_gesture", ch.get("r_hand_gesture", ov.get("hand_gesture", ch.get("hand_gesture", interaction_res.get("r_hand_gesture", _pdef.r_hand if _pdef else None)))))

        # Tự suy luận vật cầm tay mặc định cho các pose cầm nắm nếu JSON không gắn object riêng
        _has_any_attach = any(
            isinstance(oo, dict)
            and isinstance(oo.get("attach"), dict)
            and str(oo["attach"].get("target_id", "")) == cid
            and (oo["attach"].get("start_t") is None or local_t >= float(oo["attach"]["start_t"]))
            and (oo["attach"].get("end_t") is None or local_t <= float(oo["attach"]["end_t"]))
            for oo in (scene.get("objects") or [])
        )
        _default_pose_holds = {
            "walk_with_phone": {"right": "phone"},
            "holding_phone": {"right": "phone"},
            "reading": {"right": "book"},
            "lying_with_book": {"right": "book"},
            "holding_book": {"right": "book"},
            "walk_with_book": {"right": "book"},
            "drinking": {"right": "coffee_mug"},
            "holding_cup": {"right": "coffee_mug"},
            "walk_with_cup": {"right": "coffee_mug"},
            "walk_with_bag": {"right": "bag"},
            "writing": {"right": "pen"},
        }
        resolved_hold = seq_hold if seq_hold is not None else ch.get("hold")
        if resolved_hold is None:
            resolved_hold = interaction_res.get("hold")
        if resolved_hold is None and not _has_any_attach:
            resolved_hold = _default_pose_holds.get(pose)

        is_sitting_char = bool(ch.get("sit_at") or interaction_res.get("is_sitting") or pose in ("sitting", "sitting_work", "sitting_relaxed", "sofa_relax", "sitting_talk", "sitting_down", "writing", "typing", "eating", "using_mouse"))
        from v9.focus_target import resolve_character_focus
        ov_focus = {**ov}
        if seq_focus_target is not None and "focus_target" not in ov_focus:
            ov_focus["focus_target"] = seq_focus_target
        _icfg_ch = ch.get("idle_config") or {}
        _is_stat_ch = (pose == "static") or (_icfg_ch.get("idle_enabled") is False)
        focus_res = resolve_character_focus(
            char_obj=ch,
            ov=ov_focus,
            pose=pose,
            facing=facing,
            fx=fx,
            fy=fy,
            scale=eff_s,
            scene_props_by_id=scene_props_by_id,
            local_t=local_t,
            out_w=out_w,
            out_h=out_h,
            ground_y_norm=ground_y_norm,
            hold=resolved_hold,
            travel_dx=travel_dx,
            is_static=_is_stat_ch,
        )
        base_lv = dict(ov.get("limb_visibility") or ch.get("limb_visibility") or {})
        _bed_target_obj = scene_props_by_id.get(str(ch.get("interact_with") or ""), {}) if ch.get("interact_with") else {}
        _bed_has_blanket = (
            isinstance(_bed_target_obj, dict)
            and _bed_target_obj.get("prop_kind") == "vector_bed"
            and str(_bed_target_obj.get("blanket_coverage", "cover_waist")).strip().lower() not in ("no_blanket", "none", "off")
        )
        _any_scene_bed_blanket = any(
            isinstance(oo, dict)
            and ("bed" in str(oo.get("id", "")).lower() or oo.get("prop_kind") == "vector_bed")
            and str(oo.get("blanket_coverage", "cover_waist")).strip().lower() not in ("no_blanket", "none", "off")
            for oo in scene_props_by_id.values()
        )
        _is_bed_lying_pose = pose in (
            "sleeping", "lying", "sleeping_on_back", "sleeping_on_side",
            "lying_on_back", "lying_on_side", "lying_on_stomach",
            "lying_with_phone", "lying_with_phone_two_hands", "lying_with_book",
            "resting_on_bed", "reclining_on_bed", "waking_up", "stretching_in_bed",
            "yawning", "checking_phone", "dismiss_alarm",
        )
        _has_bed_blanket = _bed_has_blanket or _any_scene_bed_blanket
        _raised_bed_poses = ("lying_with_phone", "lying_with_phone_two_hands", "lying_with_book", "checking_phone", "dismiss_alarm")
        _raised_active = (
            (pose in _raised_bed_poses and (prev_pose not in _BED_LYING_POSES if False else True) and (prev_pose is None or prev_pose == pose or prev_pose in _raised_bed_poses or pose_blend >= 0.30))
            or (prev_pose in _raised_bed_poses and pose not in _raised_bed_poses and pose_blend < 0.70)
        )
        _split_bed_layers = _has_bed_blanket and _is_bed_lying_pose and not base_lv
        _split_above_blanket = _split_bed_layers and _raised_active
        _two_hand_above = (pose in ("lying_with_phone_two_hands", "lying_with_book")) or (
            prev_pose in ("lying_with_phone_two_hands", "lying_with_book") and pose not in _raised_bed_poses and pose_blend < 0.70
        )
        # Khi nằm dưới chăn (ngủ / thức giấc / nghỉ), ẩn vật cầm tay nếu chưa đưa tay ra khỏi chăn
        _effective_hold = None if (_split_bed_layers and not _split_above_blanket) else resolved_hold
        # Xác định kiểu phủ chăn thực tế để chỉ ẩn toàn bộ thân/tay/chân khi chăn phủ kín tới ngực/cổ
        if isinstance(_bed_target_obj, dict) and _bed_target_obj.get("prop_kind") == "vector_bed":
            _bed_cov_norm = str(_bed_target_obj.get("blanket_coverage", "cover_waist")).strip().lower()
        else:
            _fallback_bed = next(
                (
                    oo for oo in scene_props_by_id.values()
                    if isinstance(oo, dict)
                    and ("bed" in str(oo.get("id", "")).lower() or oo.get("prop_kind") == "vector_bed")
                    and str(oo.get("blanket_coverage", "cover_waist")).strip().lower() not in ("no_blanket", "none", "off")
                ),
                {},
            )
            _bed_cov_norm = str(_fallback_bed.get("blanket_coverage", "cover_waist")).strip().lower()
        _split_bike_layers = (ch.get("interaction") == "ride_bicycle" and not base_lv)
        _under_lv = (
            (
                {
                    "head": False,
                    "torso": False,
                    "shadow": False,
                    "shoes": False,
                    "left_arm": False,
                    "left_hand": False,
                    "right_arm": False,
                    "right_hand": False,
                    "left_leg": False,
                    "right_leg": False,
                    "left_foot": False,
                    "right_foot": False,
                }
                if _bed_cov_norm != "cover_legs"
                else {
                    "head": False,
                    **(
                        {
                            "right_arm": False,
                            "right_hand": False,
                            **({"left_arm": False, "left_hand": False} if _two_hand_above else {}),
                        }
                        if _split_above_blanket
                        else {}
                    ),
                }
            )
            if _split_bed_layers
            else (
                {"left_leg": False, "left_foot": False, "shadow": False}
                if _split_bike_layers
                else (base_lv or None)
            )
        )
        _gaze_vec = focus_res.gaze_vec
        _eye_dir = ov.get("eye_direction", ch.get("eye_direction"))
        if isinstance(_eye_dir, (list, tuple)) and len(_eye_dir) >= 2:
            _gaze_vec = (float(_eye_dir[0]), float(_eye_dir[1]))
        elif isinstance(_eye_dir, str):
            _eye_map = {
                "left": (-1.0, 0.0), "right": (1.0, 0.0),
                "up": (0.0, -1.0), "down": (0.0, 1.0),
                "phone": (0.7, 0.35), "book": (0.65, 0.6),
                "center": (0.0, 0.0),
            }
            if _eye_dir.strip().lower() in _eye_map:
                _gaze_vec = _eye_map[_eye_dir.strip().lower()]

        _char_mouth_ov = None
        _char_speaking = bool(ch.get("speaking", False))
        _eff_expr = expr
        if _dialogue_state is not None:
            _dl_key = key_id if key_id in _dialogue_state.mouth_open_by_char else cid
            if _dl_key in _dialogue_state.mouth_open_by_char:
                _char_mouth_ov = _dialogue_state.mouth_open_by_char[_dl_key]
                _char_speaking = _char_mouth_ov > 0.08
            if _dl_key in _dialogue_state.emotion_by_char:
                _eff_expr = _dialogue_state.emotion_by_char[_dl_key]

        _eff_idle_cfg = ch.get("idle_config")
        _film_speak_env = 0.0
        if scene_style == "film" or ch.get("actions") or ch.get("look_at"):
            from v_film.acting import resolve_character_acting
            _film_char_pos = {}
            for _oc in scene.get("characters", []) or []:
                if isinstance(_oc, dict):
                    _ok = str(_oc.get("instance_id") or _oc.get("id") or "")
                    _op = _oc.get("position") or [_oc.get("x", 0.5), _oc.get("y", ground_y_norm)]
                    if _ok and isinstance(_op, (list, tuple)) and len(_op) >= 2:
                        _film_char_pos[_ok] = (float(_op[0]), float(_op[1]))
            _film_obj_pos: dict[str, tuple[float, float]] = {}
            for _op_id, _op_d in scene_props_by_id.items():
                _ox = float(_op_d.get("x", 0.5))
                _oy = float(_op_d.get("y", ground_y_norm))
                _film_obj_pos[_op_id] = (_ox / out_w if abs(_ox) > 1.5 else _ox, _oy / out_h if abs(_oy) > 1.5 else _oy)
            if _film_inter_res is not None:
                for _op_id, (_px_i, _py_i) in _film_inter_res.object_pos_by_id.items():
                    _film_obj_pos[_op_id] = (_px_i / max(1, out_w), _py_i / max(1, out_h))
            _act_res = resolve_character_acting(
                v4_doc=v4_doc,
                scene=scene,
                ch=ch,
                char_id=key_id,
                local_t=local_t,
                base_pose=pose,
                base_facing=facing,
                base_expression=_eff_expr,
                is_sitting=is_sitting_char,
                is_speaking=_char_speaking,
                mouth_open=float(_char_mouth_ov or 0.0),
                active_speaker=_dialogue_state.active_speaker if _dialogue_state is not None else None,
                speaker_emotion=(
                    _dialogue_state.emotion_by_char.get(_dialogue_state.active_speaker)
                    if (_dialogue_state is not None and _dialogue_state.active_speaker)
                    else None
                ),
                char_positions=_film_char_pos,
                object_positions=_film_obj_pos,
            )
            pose = _act_res.pose
            if _act_res.prev_pose is not None:
                prev_pose = _act_res.prev_pose
                pose_blend = _act_res.pose_blend
            facing = _act_res.facing
            _eff_expr = _act_res.expression
            if _act_res.joint_overrides:
                merged_joints = dict(merged_joints)
                for _jk, _jv in _act_res.joint_overrides.items():
                    merged_joints[_jk] = _jv
            if _act_res.gaze_vector is not None:
                _gaze_vec = _act_res.gaze_vector
            if _act_res.l_hand_gesture is not None:
                l_gest = _act_res.l_hand_gesture
            if _act_res.r_hand_gesture is not None:
                r_gest = _act_res.r_hand_gesture
            _eff_idle_cfg = _act_res.idle_config
            _film_speak_env = float(_act_res.speak_env)

        # Film seated-at-table: at rest hands stay naturally on lap/thighs; during speaking gesture, only r_hand lifts gently below chin level (never covers face!)
        _split_table_layers = False
        _table_depth_y = fy
        if scene_style == "film" and is_sitting_char and not _split_bed_layers and not _split_bike_layers and _film_speak_env > 0.02:
            from v6.vector_props import get_vector_prop_metadata as _get_vpm_tbl
            _best_tbl = None
            _best_dist = 1e9
            for _t_id, _t_obj in scene_props_by_id.items():
                _t_pk = str(_t_obj.get("prop_kind", "")).lower()
                if _t_pk in ("vector_desk", "vector_table") or "table" in _t_id.lower() or "desk" in _t_id.lower():
                    _tx = to_px(float(_t_obj.get("x", 0.5)), out_w)
                    _ty = to_px(float(_t_obj.get("y", ground_y_norm)), out_h)
                    _tm = _get_vpm_tbl(_t_pk) if _t_pk else {"width": 360, "height": 235}
                    _tsc = float(_t_obj.get("scale", 1.0))
                    _tw = to_px(float(_t_obj.get("width", _tm.get("width", 360))), out_w) * _tsc
                    _th = to_px(float(_t_obj.get("height", _tm.get("height", 235))), out_h) * _tsc
                    _dx_t = abs(_tx - fx)
                    if _dx_t < _tw * 0.95 and _dx_t < _best_dist:
                        _best_dist = _dx_t
                        _best_tbl = (_tx, _ty, _tw, _th)
            if _best_tbl is not None:
                _tx, _ty, _tw, _th = _best_tbl
                _table_top_y = _ty - _th * 0.72
                _dir_s = 1.0 if facing != "left" else -1.0
                _edge_x = (_tx - _tw * 0.5) if _dir_s > 0 else (_tx + _tw * 0.5)
                # Gentle speaking gesture strictly below chin/neck (clamped >= shoulder_y + 12px)
                _min_hand_y = fy - config.CHARACTER_BASE_HEIGHT * eff_s * 0.44
                _r_wx = _edge_x + _dir_s * (46.0 * eff_s * _film_speak_env)
                _r_wy = max(_min_hand_y, _table_top_y - (18.0 + 18.0 * _film_speak_env - 6.0 * math.sin(local_t * 3.8)) * eff_s)
                _base_h_t = config.CHARACTER_BASE_HEIGHT * eff_s
                _pw_t = max(260, int(round(_base_h_t * 1.45)))
                _ph_t = max(300, int(round(_base_h_t * 1.50)))
                _pcx_t, _pgy_t = _pw_t * 0.5, _ph_t * 0.88
                _lx_t = _pcx_t + (_r_wx - fx)
                if facing == "left":
                    _lx_t = _pw_t - _lx_t
                _ly_t = _pgy_t + (_r_wy - fy)
                ik_local["r_hand"] = (_lx_t, _ly_t)
                _split_table_layers = True
                _table_depth_y = _ty

        # GĐ6: Apply collision-safe position for standing characters and 2-bone IK hand targets
        if _film_coll_pos and key_id in _film_coll_pos and not is_sitting_char and not ch.get("move_to") and not ch.get("motion_path"):
            fx, fy = _film_coll_pos[key_id]
        if _film_inter_res is not None and key_id in _film_inter_res.char_pos_adjust_by_id:
            fx, fy = _film_inter_res.char_pos_adjust_by_id[key_id]
        if _film_inter_res is not None and key_id in _film_inter_res.ik_world_by_char:
            _base_h_g6 = config.CHARACTER_BASE_HEIGHT * eff_s
            _pw_g6 = max(260, int(round(_base_h_g6 * 1.45)))
            _ph_g6 = max(300, int(round(_base_h_g6 * 1.50)))
            _pcx_g6, _pgy_g6 = _pw_g6 * 0.5, _ph_g6 * 0.88
            for _tk6, (_wx6, _wy6) in _film_inter_res.ik_world_by_char[key_id].items():
                _lx6 = _pcx_g6 + (_wx6 - fx)
                if facing == "left":
                    _lx6 = _pw_g6 - _lx6
                _ly6 = _pgy_g6 + (_wy6 - fy)
                ik_local[_tk6] = (_lx6, _ly6)

        char_rgba = character.draw_character(
            char_id=cid,
            pose=pose,
            t=local_t,
            position=(fx, fy),
            scale=scale,
            facing=facing,
            expression=_eff_expr,
            distance_px=dist_px,
            scene_u=u,
            prev_pose=prev_pose,
            pose_blend=pose_blend,
            speaking=False if _split_bed_layers else _char_speaking,
            hold=None if _split_bed_layers else _effective_hold,
            mouth_open_override=None if _split_bed_layers else _char_mouth_ov,
            is_sitting=is_sitting_char,
            idle_config=_eff_idle_cfg,
            joint_overrides=merged_joints or None,
            shirt_color_override=ch.get("shirt_color"),
            npc_config=ch.get("npc_config") or {k: ch[k] for k in ("age_group", "hair_style", "hair_color", "skin_color", "cheek_color", "iris_color", "glasses", "cheeks", "height_scale", "outfit_style", "body_shape") if k in ch},
            role=ch.get("role"),
            clothing_style=ch.get("clothing_style") or ch.get("outfit_style"),
            design=resolved_design if isinstance(resolved_design, dict) else None,
            walk_speed=walk_speed,
            ik_targets=ik_local or None,
            l_hand_gesture=str(l_gest) if l_gest else None,
            r_hand_gesture=str(r_gest) if r_gest else None,
            limb_visibility=_under_lv,
            hand_lod=str(ov.get("hand_lod", ch.get("hand_lod", "auto"))),
            debug_skeleton=bool(v4_doc.get("debug_skeleton") or scene.get("debug_skeleton")),
            gaze_vector=_gaze_vec,
        )
        char_anchors[key_id] = character.get_character_world_anchors(char_rgba, (fx, fy))
        char_debug_focus[key_id] = {
            "target_xy": focus_res.target_world_xy,
            "label": focus_res.label,
            "pose": pose,
            "facing": facing,
            "joint_angles": dict(char_rgba.info.get("joint_angles") or {}),
        }
        char_world_centers[key_id] = char_anchors[key_id].get("head", (fx, fy - 120))
        char_patches.append((char_rgba, (fx, fy)))
        # Tính depth_y theo điểm tiếp xúc mặt đất (hoặc chiều sâu prop khi ngồi/tương tác)
        ch_depth_y = float(ov.get("depth_override", ch.get("depth_override", fy)))
        if abs(ch_depth_y) <= 1.5 and ("depth_override" in ov or "depth_override" in ch):
            ch_depth_y *= out_h
        elif is_sitting_char and ch.get("interact_with"):
            t_prop = scene_props_by_id.get(str(ch["interact_with"]), {})
            if t_prop:
                # Đặt nhân vật ngay trước rear (-10) và ngay sau front (depth=t_prop.y), để mặt bàn/bàn phím rear ở sau tay và apron/ngăn kéo front che đầu gối
                ch_depth_y = to_px(float(t_prop.get("y", ground_y_norm)), out_h) - 5.0
        elif ch.get("interaction") == "walk_behind_object" and ch.get("interact_with"):
            t_prop = scene_props_by_id.get(str(ch["interact_with"]), {})
            if t_prop:
                ch_depth_y = to_px(float(t_prop.get("y", ground_y_norm)), out_h) - 10.0
        elif ch.get("interaction") == "walk_in_front_of_object" and ch.get("interact_with"):
            t_prop = scene_props_by_id.get(str(ch["interact_with"]), {})
            if t_prop:
                ch_depth_y = to_px(float(t_prop.get("y", ground_y_norm)), out_h) + 10.0
        if scene_style == "film" and scene.get("cinematic_25d"):
            from v_film.cinematic_25d import apply_character_25d_lighting
            char_rgba = apply_character_25d_lighting(char_rgba, scene.get("cinematic_25d"))

        _ch_depth_z = ov.get("depth_z", ch.get("depth_z", ch.get("parallax_factor")))
        if _ch_depth_z is None and ch.get("interact_with"):
            _ip_z = scene_props_by_id.get(str(ch["interact_with"]), {})
            if isinstance(_ip_z, dict):
                _ch_depth_z = _ip_z.get("depth_z", _ip_z.get("parallax_factor"))
        _ch_depth_z_f = float(_ch_depth_z) if _ch_depth_z is not None else 1.0
        _ch_blur = float(ov.get("blur", ch.get("blur", 0.0)) or 0.0)
        char_depth_meta.append({
            "id": key_id,
            "rgba": char_rgba,
            "foot_xy": (fx, fy),
            "depth_y": (_table_depth_y - 6.0) if _split_table_layers else ch_depth_y,
            "depth_z": _ch_depth_z_f,
            "blur": _ch_blur,
            "depth_mode": str(ov.get("depth_layer", ch.get("depth_layer", "auto"))).lower(),
            "z_index": int(ov.get("z_index", ch.get("z_index", interaction_res.get("z_index", 50)))),
            "is_sitting": is_sitting_char,
        })
        if _split_table_layers:
            # Pass 2 (ON TOP of tabletop): near arm (left_arm + left_hand) + far hand (right_hand) cleanly over the table!
            _tbl_over_lv = {
                "shadow": False, "torso": False, "head": False,
                "left_leg": False, "right_leg": False, "left_foot": False, "right_foot": False, "shoes": False,
                "left_arm": True, "left_hand": True, "right_arm": False, "right_hand": True,
            }
            _tbl_arms_rgba = character.draw_character(
                char_id=cid, pose=pose, t=local_t, position=(fx, fy), scale=scale, facing=facing,
                expression=_eff_expr, distance_px=dist_px, scene_u=u, prev_pose=prev_pose, pose_blend=pose_blend,
                speaking=False, hold=_effective_hold, is_sitting=is_sitting_char, idle_config=_eff_idle_cfg,
                joint_overrides=merged_joints or None, shirt_color_override=ch.get("shirt_color"),
                npc_config=ch.get("npc_config") or {k: ch[k] for k in ("age_group", "hair_style", "hair_color", "skin_color", "cheek_color", "iris_color", "glasses", "cheeks", "height_scale", "outfit_style", "body_shape") if k in ch},
                role=ch.get("role"), clothing_style=ch.get("clothing_style") or ch.get("outfit_style"),
                design=resolved_design if isinstance(resolved_design, dict) else None, walk_speed=walk_speed,
                ik_targets=ik_local or None, l_hand_gesture=str(l_gest) if l_gest else None,
                r_hand_gesture=str(r_gest) if r_gest else None, limb_visibility=_tbl_over_lv,
                hand_lod=str(ov.get("hand_lod", ch.get("hand_lod", "auto"))), debug_skeleton=False, gaze_vector=_gaze_vec,
            )
            char_depth_meta.append({
                "id": f"{key_id}__arms_over_table",
                "rgba": _tbl_arms_rgba,
                "foot_xy": (fx, fy),
                "depth_y": _table_depth_y + 12.0,
                "depth_z": _ch_depth_z_f,
                "blur": _ch_blur,
                "depth_mode": "auto",
                "z_index": int(ov.get("z_index", ch.get("z_index", interaction_res.get("z_index", 50)))) + 2,
                "is_sitting": False,
            })
        if _split_bike_layers:
            _bike_pid = str(ch.get("interact_with") or "")
            _bike_obj = scene_props_by_id.get(_bike_pid, {})
            _bike_z = int(_bike_obj.get("z_index", 20))
            _far_leg_lv = {
                "shadow": False, "torso": False, "head": False,
                "left_arm": False, "left_hand": False, "right_arm": False, "right_hand": False,
                "right_leg": False, "right_foot": False, "left_leg": True, "left_foot": True,
            }
            _far_leg_rgba = character.draw_character(
                char_id=cid, pose=pose, t=local_t, position=(fx, fy), scale=scale, facing=facing,
                expression=expr, distance_px=dist_px, scene_u=u, prev_pose=prev_pose, pose_blend=pose_blend,
                speaking=False, hold=None, is_sitting=is_sitting_char, idle_config=ch.get("idle_config"),
                joint_overrides=merged_joints or None, shirt_color_override=ch.get("shirt_color"),
                npc_config=ch.get("npc_config") or {k: ch[k] for k in ("age_group", "hair_style", "hair_color", "skin_color", "cheek_color", "iris_color", "glasses", "cheeks", "height_scale", "outfit_style", "body_shape") if k in ch},
                role=ch.get("role"), clothing_style=ch.get("clothing_style") or ch.get("outfit_style"),
                design=resolved_design if isinstance(resolved_design, dict) else None, walk_speed=walk_speed,
                ik_targets=ik_local or None, l_hand_gesture=str(l_gest) if l_gest else None,
                r_hand_gesture=str(r_gest) if r_gest else None, limb_visibility=_far_leg_lv,
                hand_lod=str(ov.get("hand_lod", ch.get("hand_lod", "auto"))), debug_skeleton=False, gaze_vector=_gaze_vec,
            )
            char_depth_meta.append({
                "id": f"{key_id}__bike_far_leg",
                "rgba": _far_leg_rgba,
                "foot_xy": (fx, fy),
                "depth_y": ch_depth_y - 16.0,
                "depth_z": _ch_depth_z_f,
                "blur": _ch_blur,
                "depth_mode": "manual",
                "z_index": _bike_z - 1,
                "is_sitting": True,
            })

        if _split_bed_layers:
            if isinstance(_bed_target_obj, dict) and _bed_target_obj.get("prop_kind") == "vector_bed":
                from v6.blanket_renderer import render_blanket_world_patch
                from v6.vector_props import get_vector_prop_metadata
                _bmeta = get_vector_prop_metadata("vector_bed")
                _bw_px = max(32, int(round(to_px(float(_bed_target_obj.get("width", _bmeta.get("width", 680))), out_w))))
                _bh_px = max(32, int(round(to_px(float(_bed_target_obj.get("height", _bmeta.get("height", 295))), out_h))))
                _bcx = to_px(float(_bed_target_obj.get("x", 0.5)), out_w)
                _bby = to_px(float(_bed_target_obj.get("y", ground_y_norm)), out_h)
                _bpiv = _bed_target_obj.get("pivot") or _bmeta.get("pivot") or [0.5, 1.0]
                _bx0 = _bcx - _bw_px * float(_bpiv[0])
                _by0 = _bby - _bh_px * float(_bpiv[1])
                _ca = char_anchors[key_id]
                _blm: dict[str, tuple[float, float]] = {}
                for _lk in ("neck", "hip", "torso"):
                    if _lk in _ca:
                        _blm[_lk] = (_ca[_lk][0] - _bx0, _ca[_lk][1] - _by0)
                if "l_knee" in _ca and "r_knee" in _ca:
                    _blm["knee"] = (
                        (_ca["l_knee"][0] + _ca["r_knee"][0]) * 0.5 - _bx0,
                        (_ca["l_knee"][1] + _ca["r_knee"][1]) * 0.5 - _by0,
                    )
                _arm_exit = None
                if _split_above_blanket and "r_elbow" in _ca:
                    _arm_exit = (_ca["r_elbow"][0] - _bx0, _ca["r_elbow"][1] - _by0)
                _blanket_cov = str(_bed_target_obj.get("blanket_coverage", "cover_waist"))
                _blanket_img = render_blanket_world_patch(
                    _bw_px,
                    _bh_px,
                    flip_x=bool(_bed_target_obj.get("flip_x", False)),
                    coverage=_blanket_cov,
                    body_landmarks=_blm,
                    breath_phase=(0.0 if _is_stat_ch else 2.0 * math.pi * 0.32 * local_t),
                    arm_out=_split_above_blanket,
                    arm_exit_xy=_arm_exit,
                )
                _blanket_img.info["anchor"] = (_bw_px * float(_bpiv[0]), _bh_px * float(_bpiv[1]))
                char_depth_meta.append({
                    "id": f"{key_id}__draped_blanket",
                    "rgba": _blanket_img,
                    "foot_xy": (_bcx, _bby),
                    "depth_y": ch_depth_y + 100.0,
                    "depth_mode": "manual",
                    "z_index": 105,
                    "is_sitting": False,
                })

            # Lớp 4 (z=106): Đầu & cổ nhìn thấy được nằm trên gối và mép chăn, tránh bị chăn che mặt
            _head_over_lv = {
                "shadow": False,
                "torso": False,
                "head": True,
                "left_leg": False,
                "right_leg": False,
                "left_foot": False,
                "right_foot": False,
                "shoes": False,
                "left_arm": False,
                "left_hand": False,
                "right_arm": False,
                "right_hand": False,
            }
            char_head_rgba = character.draw_character(
                char_id=cid,
                pose=pose,
                t=local_t,
                position=(fx, fy),
                scale=scale,
                facing=facing,
                expression=_eff_expr,
                distance_px=dist_px,
                scene_u=u,
                prev_pose=prev_pose,
                pose_blend=pose_blend,
                speaking=_char_speaking,
                hold=None,
                mouth_open_override=_char_mouth_ov,
                is_sitting=is_sitting_char,
                idle_config=ch.get("idle_config"),
                joint_overrides=merged_joints or None,
                shirt_color_override=ch.get("shirt_color"),
                npc_config=ch.get("npc_config") or {k: ch[k] for k in ("age_group", "hair_style", "hair_color", "skin_color", "cheek_color", "iris_color", "glasses", "cheeks", "height_scale", "outfit_style", "body_shape") if k in ch},
                role=ch.get("role"),
                clothing_style=ch.get("clothing_style") or ch.get("outfit_style"),
                design=resolved_design if isinstance(resolved_design, dict) else None,
                walk_speed=walk_speed,
                ik_targets=ik_local or None,
                l_hand_gesture=str(l_gest) if l_gest else None,
                r_hand_gesture=str(r_gest) if r_gest else None,
                limb_visibility=_head_over_lv,
                hand_lod=str(ov.get("hand_lod", ch.get("hand_lod", "auto"))),
                debug_skeleton=False,
                gaze_vector=_gaze_vec,
            )
            char_depth_meta.append({
                "id": f"{key_id}__head_over_blanket",
                "rgba": char_head_rgba,
                "foot_xy": (fx, fy),
                "depth_y": ch_depth_y + 110.0,
                "depth_mode": "manual",
                "z_index": 106,
                "is_sitting": False,
            })

        if _split_above_blanket:
            # Lớp 5 (z=108): Chỉ cánh tay đưa ra khỏi chăn + bàn tay + điện thoại
            _over_lv = {
                "shadow": False,
                "torso": False,
                "head": False,
                "left_leg": False,
                "right_leg": False,
                "left_foot": False,
                "right_foot": False,
                "shoes": False,
                "left_arm": _two_hand_above,
                "left_hand": _two_hand_above,
                "right_arm": True,
                "right_hand": True,
            }
            char_over_rgba = character.draw_character(
                char_id=cid,
                pose=pose,
                t=local_t,
                position=(fx, fy),
                scale=scale,
                facing=facing,
                expression=expr,
                distance_px=dist_px,
                scene_u=u,
                prev_pose=prev_pose,
                pose_blend=pose_blend,
                speaking=False,
                hold=_effective_hold,
                is_sitting=is_sitting_char,
                idle_config=ch.get("idle_config"),
                joint_overrides=merged_joints or None,
                shirt_color_override=ch.get("shirt_color"),
                npc_config=ch.get("npc_config") or {k: ch[k] for k in ("age_group", "hair_style", "hair_color", "skin_color", "cheek_color", "iris_color", "glasses", "cheeks", "height_scale", "outfit_style", "body_shape") if k in ch},
                role=ch.get("role"),
                clothing_style=ch.get("clothing_style") or ch.get("outfit_style"),
                design=resolved_design if isinstance(resolved_design, dict) else None,
                walk_speed=walk_speed,
                ik_targets=ik_local or None,
                l_hand_gesture=str(l_gest) if l_gest else None,
                r_hand_gesture=str(r_gest) if r_gest else None,
                limb_visibility=_over_lv,
                hand_lod=str(ov.get("hand_lod", ch.get("hand_lod", "auto"))),
                debug_skeleton=False,
                gaze_vector=_gaze_vec,
            )
            char_depth_meta.append({
                "id": f"{key_id}__above_blanket",
                "rgba": char_over_rgba,
                "foot_xy": (fx, fy),
                "depth_y": ch_depth_y + 120.0,
                "depth_mode": "manual",
                "z_index": 108,
                "is_sitting": False,
            })

    from v7.depth_sort import DepthEntity, draw_depth_debug_overlay, resolve_object_depth_y, sort_depth_entities
    dyn_all = compiled.dynamic_under_objs + compiled.dynamic_over_objs
    world_map: dict[str, dict[str, Any]] = {}
    sorted_dyn: list[tuple[dict[str, Any], dict[str, Any]]] = []
    if dyn_all:
        sorted_dyn, world_map = compute_world_transforms(dyn_all, anim_state, char_anchors, out_w, out_h, local_t, scene_dur=scene_dur)
        if bike_states:
            _new_sorted_dyn = []
            for _o_b, _tf_b in sorted_dyn:
                _oid_b = str(_o_b.get("id", ""))
                _base_bid = _oid_b[:-7] if _oid_b.endswith("__front") else _oid_b
                if _base_bid in bike_states and _o_b.get("prop_kind") == "vector_bicycle":
                    _bst = bike_states[_base_bid]
                    _tf_b = {
                        **_tf_b,
                        "x": _bst["x_norm"],
                        "y": _bst["y_norm"],
                        "flip_x": _bst["flip_x"],
                        "wheel_angle": _bst["wheel_angle"],
                        "crank_angle": _bst["crank_angle"],
                    }
                    _o_b = {
                        **_o_b,
                        "flip_x": _bst["flip_x"],
                        "wheel_angle": _bst["wheel_angle"],
                        "crank_angle": _bst["crank_angle"],
                    }
                    world_map[_oid_b] = _tf_b
                _new_sorted_dyn.append((_o_b, _tf_b))
            sorted_dyn = _new_sorted_dyn
        if _film_inter_res is not None and (
            _film_inter_res.object_attach_by_id
            or _film_inter_res.object_pos_by_id
            or _film_inter_res.object_scale_x_by_id
            or _film_inter_res.object_prop_kind_by_id
        ):
            _g6_dyn = []
            for _o6, _tf6 in sorted_dyn:
                _oid6 = str(_o6.get("id", ""))
                _tf6_new = dict(_tf6)
                if _oid6 in _film_inter_res.object_prop_kind_by_id:
                    _o6 = {**_o6, "prop_kind": _film_inter_res.object_prop_kind_by_id[_oid6]}
                if _oid6 in _film_inter_res.object_attach_by_id:
                    _att6 = _film_inter_res.object_attach_by_id[_oid6]
                    _tid6, _anc6 = str(_att6["target_id"]), str(_att6["anchor"])
                    if _tid6 in char_anchors and _anc6 in char_anchors[_tid6]:
                        _ax6, _ay6 = char_anchors[_tid6][_anc6]
                        _tf6_new["x"] = _ax6 / max(1, out_w)
                        _tf6_new["y"] = _ay6 / max(1, out_h)
                        if _oid6 in _film_inter_res.object_prop_kind_by_id and "open" in _film_inter_res.object_prop_kind_by_id[_oid6]:
                            _tf6_new["scale_x"] = float(_tf6_new.get("scale_x", 1.0)) * 0.62
                            _tf6_new["scale_y"] = float(_tf6_new.get("scale_y", 1.0)) * 0.62
                        _o6 = {**_o6, "depth_layer": "foreground", "z_index": max(int(_o6.get("z_index", 0)), 105)}
                elif _oid6 in _film_inter_res.object_pos_by_id:
                    _px6, _py6 = _film_inter_res.object_pos_by_id[_oid6]
                    _tf6_new["x"] = _px6 / max(1, out_w)
                    _tf6_new["y"] = _py6 / max(1, out_h)
                    _o6 = {**_o6, "depth_layer": "foreground", "z_index": max(int(_o6.get("z_index", 0)), 102)}
                if _oid6 in _film_inter_res.object_scale_x_by_id:
                    _tf6_new["scale_x"] = float(_tf6_new.get("scale_x", 1.0)) * _film_inter_res.object_scale_x_by_id[_oid6]
                world_map[_oid6] = _tf6_new
                _g6_dyn.append((_o6, _tf6_new))
            sorted_dyn = _g6_dyn

    depth_entities: list[DepthEntity] = []
    for idx_c, cm in enumerate(char_depth_meta):
        depth_entities.append(DepthEntity(
            entity_id=f"char:{cm['id']}",
            kind="character",
            depth_y=cm["depth_y"],
            depth_mode=cm["depth_mode"] if cm["depth_mode"] in ("background", "foreground", "manual") else "auto",
            z_index=cm["z_index"],
            stable_order=idx_c,
            payload=cm,
            ground_xy=cm["foot_xy"],
        ))
    seated_dys = [float(cm["depth_y"]) for cm in char_depth_meta if cm.get("is_sitting")]
    has_seated_char = bool(seated_dys)
    min_seated_dy = min(seated_dys) if seated_dys else 0.0
    for idx_o, (o, tf) in enumerate(sorted_dyn):
        oid = str(o.get("id", f"obj_{idx_o}"))
        d_layer = str(o.get("depth_layer", "")).lower()
        d_sort = str(o.get("depth_sorting", scene.get("depth_sorting", "auto"))).lower()
        d_mode = d_layer if d_layer in ("background", "foreground") else ("manual" if (d_sort == "manual" or o.get("attach") is not None or (int(o.get("z_index", 20)) >= 100 and o.get("part") != "front")) else "auto")
        dy = resolve_object_depth_y(o, tf, out_w, out_h)
        if o.get("part") == "rear":
            dy -= 10.0
        elif has_seated_char and o.get("prop_kind") == "vector_chair" and o.get("part") != "front":
            # Chỉ kéo ghế ra sau nhân vật cùng hàng chiều sâu (tránh kéo ghế hàng trước tụt ra sau học sinh hàng sau)
            dy = min(dy - 24.0, min_seated_dy - 5.0) if abs(dy - min_seated_dy) <= 45.0 else (dy - 24.0)
        gx = float(tf.get("x", 0.5)) * (out_w if abs(float(tf.get("x", 0.5))) <= 1.5 else 1.0)
        depth_entities.append(DepthEntity(
            entity_id=f"obj:{oid}",
            kind="object",
            depth_y=dy,
            depth_mode=d_mode,
            z_index=int(o.get("z_index", 20)),
            stable_order=1000 + idx_o,
            payload=(o, tf),
            ground_xy=(gx, dy),
        ))
    ordered_entities = sort_depth_entities(depth_entities, prev_rank_map=scene.get("_v7_prev_depth_ranks"))
    scene["_v7_prev_depth_ranks"] = {e.entity_id: r for r, e in enumerate(ordered_entities)}

    sub_overlay = _resolve_subtitle_overlay(v4_doc, scene, global_t, out_w, out_h)

    cam_box = None
    cam_cfg = scene.get("camera_effects") or scene.get("camera")
    if isinstance(cam_cfg, dict) and (cam_cfg.get("mode") or cam_cfg.get("type") or cam_cfg.get("keyframes") or cam_cfg.get("roll") is not None or cam_cfg.get("roll_from") is not None or cam_cfg.get("shake_at") is not None or cam_cfg.get("handheld_amp")):
        from v8.camera_parallax import compute_v8_camera_box
        obj_centers = {
            str(o.get("id", "")): (
                float(tf.get("x", 0.5)) * (out_w if abs(float(tf.get("x", 0.5))) <= 1.5 else 1.0),
                float(tf.get("y", 0.5)) * (out_h if abs(float(tf.get("y", 0.5))) <= 1.5 else 1.0),
            )
            for o, tf in sorted_dyn if o.get("id")
        }
        cam_box = compute_v8_camera_box(cam_cfg, char_world_centers, obj_centers, u, local_t, out_w, out_h)
    if cam_box is None and scene.get("shot"):
        from v_film.cinematography import compute_film_shot_box
        _shot_obj_centers = {
            str(o.get("id", "")): (
                float(tf.get("x", 0.5)) * (out_w if abs(float(tf.get("x", 0.5))) <= 1.5 else 1.0),
                float(tf.get("y", 0.5)) * (out_h if abs(float(tf.get("y", 0.5))) <= 1.5 else 1.0) - out_h * 0.08,
            )
            for o, tf in sorted_dyn if o.get("id")
        }
        _shot_facings = {
            str(c.get("instance_id") or c.get("id") or ""): str(c.get("facing", "")).lower()
            for c in (scene.get("characters") or []) if isinstance(c, dict)
        }
        cam_box = compute_film_shot_box(
            scene.get("shot"),
            char_anchors=char_anchors,
            char_centers=char_world_centers,
            obj_centers=_shot_obj_centers,
            out_w=out_w,
            out_h=out_h,
            u=u,
            active_speaker=_dialogue_state.active_speaker if _dialogue_state is not None else None,
            char_facings=_shot_facings,
        )
    if cam_box is None:
        cam_box = _compute_v4_camera_box(
            scene.get("camera", "static"),
            anim_state,
            world_map,
            char_world_centers,
            u,
            out_w,
            out_h,
        )

    # V8 Object FX, 2.5D Multi-plane Parallax, Depth Haze, Rack Focus DoF & Camera Roll / Background Veil
    depth_cfg = scene.get("depth_settings") if isinstance(scene.get("depth_settings"), dict) else {}
    dof_strength = float(depth_cfg.get("dof_strength", 0.0) or 0.0)
    haze_strength = float(depth_cfg.get("haze_strength", 0.0) or 0.0)
    haze_col_raw = depth_cfg.get("haze_color") or scene.get("background_color") or "#dce7f2"
    _h_rgba = parse_color(haze_col_raw, palette) or (220, 231, 242, 255)
    haze_rgb = (float(_h_rgba[0]), float(_h_rgba[1]), float(_h_rgba[2]))
    from v8.camera_parallax import (
        apply_camera_roll_gpu,
        apply_camera_roll_pil,
        apply_depth_atmosphere_pil,
        compute_camera_roll_deg,
        compute_parallax_offset,
        resolve_camera_focus_depth,
    )
    focus_depth = resolve_camera_focus_depth(cam_cfg, depth_cfg, u)
    cam_roll_deg = compute_camera_roll_deg(cam_cfg, u, local_t)
    cam_dict = cam_cfg if isinstance(cam_cfg, dict) else {}
    _c25 = scene.get("cinematic_25d") if isinstance(scene.get("cinematic_25d"), dict) else {}
    bg_blur_px = float(cam_dict.get("bg_blur", depth_cfg.get("bg_blur", _c25.get("bg_blur", 0.0))) or 0.0)
    bg_veil_amt = float(cam_dict.get("bg_veil", depth_cfg.get("bg_veil", _c25.get("bg_veil", 0.0))) or 0.0)
    bg_veil_col = parse_color(cam_dict.get("bg_veil_color", depth_cfg.get("bg_veil_color", _c25.get("bg_veil_color", "#120a10"))), palette) or (18, 10, 16, 255)

    if ordered_entities:
        from v8.object_fx import evaluate_object_fx
        for idx_ent, ent in enumerate(ordered_entities):
            if ent.kind == "object":
                o_it, tf_it = ent.payload
                tf_new = dict(tf_it)
                if o_it.get("object_effects"):
                    fx_st = evaluate_object_fx(o_it.get("object_effects"), local_t, scene_dur)
                    tf_new["x"] = float(tf_new.get("x", 0.0)) + fx_st["dx"] / out_w
                    tf_new["y"] = float(tf_new.get("y", 0.0)) + fx_st["dy"] / out_h
                    tf_new["scale_x"] = float(tf_new.get("scale_x", tf_new.get("scale", 1.0))) * fx_st["scale_x"]
                    tf_new["scale_y"] = float(tf_new.get("scale_y", tf_new.get("scale", 1.0))) * fx_st["scale_y"]
                    tf_new["rotation"] = float(tf_new.get("rotation", 0.0)) + fx_st["rotation"]
                    tf_new["opacity"] = float(tf_new.get("opacity", 1.0)) * fx_st["opacity"]
                    if fx_st["reveal"] < 0.999 or fx_st["dissolve"] > 0.001 or fx_st["opacity"] < 0.999:
                        tf_new["_v8_fx_state"] = fx_st
                pf = float(o_it.get("depth_z", o_it.get("parallax_factor", 1.0)))
                if cam_box is not None and abs(pf - 1.0) > 1e-3 and not o_it.get("camera_ignore"):
                    pdx, pdy = compute_parallax_offset(cam_box, pf, out_w, out_h)
                    tf_new["x"] = float(tf_new.get("x", 0.0)) + pdx / out_w
                    tf_new["y"] = float(tf_new.get("y", 0.0)) + pdy / out_h
                if dof_strength > 0.01:
                    base_b = float(o_it.get("blur", tf_new.get("blur", 0.0)) or 0.0)
                    tf_new["blur"] = base_b + abs(pf - focus_depth) * dof_strength
                if haze_strength > 0.005 and pf < 0.92:
                    tf_new["_haze_amt"] = min(0.45, max(0.0, (1.0 - pf) * haze_strength))
                    tf_new["_haze_rgb"] = haze_rgb
                ent.payload = (o_it, tf_new)
            else:
                cm_it = ent.payload
                cz = float(cm_it.get("depth_z", 1.0))
                if cam_box is not None and abs(cz - 1.0) > 1e-3:
                    pdx, pdy = compute_parallax_offset(cam_box, cz, out_w, out_h)
                    fx_c, fy_c = cm_it["foot_xy"]
                    cm_it["foot_xy"] = (fx_c + pdx, fy_c + pdy)
                c_blur = float(cm_it.get("blur", 0.0) or 0.0)
                if c_blur > 0.35 or dof_strength > 0.01 or (haze_strength > 0.005 and cz < 0.92):
                    cm_it["rgba"] = apply_depth_atmosphere_pil(
                        cm_it["rgba"],
                        depth_z=cz,
                        focus_depth=focus_depth,
                        dof_strength=dof_strength,
                        haze_strength=haze_strength,
                        haze_rgb=haze_rgb,
                        explicit_blur=c_blur,
                    )

    has_v8_fx = bool(
        scene.get("effects")
        or scene.get("lighting")
        or scene.get("shadows")
        or scene.get("motion_graphics")
        or scene.get("animation_cues")
        or scene.get("post_processing")
        or scene.get("object_effects")
        or any(isinstance(o, dict) and o.get("object_effects") for o in (scene.get("objects") or []))
    )

    is_ai_scene = str(scene.get("render_mode") or "").lower() in ("ai_background", "hybrid")
    bg_tint_rgb = (255.0, 255.0, 255.0)
    bg_tint_str = 0.0
    if is_ai_scene:
        # Lấy màu trung bình của nền để hòa sắc nhẹ (hết cảm giác dán sticker)
        small = compiled.static_under_rgba.convert("RGB").resize((16, 16), Image.Resampling.BILINEAR)
        arr_sm = np.asarray(small, dtype=np.float32)
        bg_tint_rgb = (float(arr_sm[:, :, 0].mean()), float(arr_sm[:, :, 1].mean()), float(arr_sm[:, :, 2].mean()))
        bg_tint_str = 0.08

    tpl_ground_y = ground_y_norm * out_h
    show_debug_depth = bool(v4_doc.get("debug_depth_overlay", scene.get("debug_depth_overlay", False)))
    show_debug_perf = bool(v4_doc.get("debug_perf_overlay", scene.get("debug_perf_overlay", getattr(config, "ENABLE_PERF_OVERLAY", False))))

    # Film style 2D inheritance: optional Cinematic 2.5D rich backdrop (cafe/bedroom/street), Challenge V4 backdrop ('setting'), and/or distant chibi 'crowd'
    _film_custom_bg_rgba: Image.Image | None = None
    _film_c25_bg_static = False
    if scene_style == "film" and not _film_setting and scene.get("cinematic_25d") and str(scene.get("set_id") or "").strip().lower() in ("cafe", "bedroom", "street"):
        from v_film.backdrops_25d import render_cinematic_backdrop_25d
        _c25_tod = str((_c25.get("time_of_day") if isinstance(_c25, dict) else None) or (scene.get("background") or {}).get("time_of_day") or ("night" if str(scene.get("set_id")).lower() == "bedroom" else "evening"))
        _film_custom_bg_rgba = render_cinematic_backdrop_25d(str(scene.get("set_id")), out_w, out_h, time_of_day=_c25_tod)
        _film_c25_bg_static = _film_custom_bg_rgba is not None
    if scene_style == "film" and (_film_setting or scene.get("crowd")):
        if _film_setting:
            from v_challenge.backgrounds import SUPPORTED_CHALLENGE_BACKGROUNDS, render_challenge_background
            from v_challenge.environments_v4 import SUPPORTED_V4_ENVIRONMENTS, render_v4_environment_frame
            if _film_setting in SUPPORTED_V4_ENVIRONMENTS:
                _bg_sc = {**scene, "characters": [], "chibis": []}
                _film_custom_bg_rgba = render_v4_environment_frame(_film_setting, _bg_sc, local_t, scene_dur, out_w, out_h)
            elif _film_setting in SUPPORTED_CHALLENGE_BACKGROUNDS:
                _film_custom_bg_rgba = render_challenge_background(
                    _film_setting, out_w, out_h, local_t,
                    cfg=scene.get("background") if isinstance(scene.get("background"), dict) else None,
                )
        if scene.get("crowd") and isinstance(scene["crowd"], dict):
            from v_challenge.chibi_crowd import draw_chibi_crowd
            if _film_custom_bg_rgba is None:
                _film_custom_bg_rgba = compiled.static_under_rgba.copy()
            if not _film_setting or _film_setting not in ("beach_wide", "jungle", "cave_interior", "campsite", "beach_storm", "fish_tug_closeup", "reaction_closeup"):
                draw_chibi_crowd(_film_custom_bg_rgba, scene["crowd"], out_w, out_h, local_t)

    if compiled.static_under_gpu is not None and gpu_compositor.is_gpu_available() and not show_debug_depth:
        import time as _time
        _perf_t0 = _time.perf_counter()
        _perf: dict[str, float] = {}
        if _film_custom_bg_rgba is not None:
            if _film_c25_bg_static:
                _c25_key = (id(_film_custom_bg_rgba), round(bg_blur_px, 2), round(bg_veil_amt, 3), bg_veil_col)
                _c25_cache = getattr(compiled, "_c25_bg_gpu_cache", None)
                if _c25_cache is not None and _c25_cache[0] == _c25_key:
                    dst_rgb = _c25_cache[1].clone()
                else:
                    _bg_pil = _film_custom_bg_rgba.copy()
                    if bg_blur_px > 0.35:
                        from PIL import ImageFilter as _IF_bg
                        _bg_pil = _bg_pil.filter(_IF_bg.GaussianBlur(radius=min(24.0, bg_blur_px)))
                    if bg_veil_amt > 0.005:
                        _veil_im = Image.new("RGBA", (out_w, out_h), (int(bg_veil_col[0]), int(bg_veil_col[1]), int(bg_veil_col[2]), int(round(255 * min(0.85, bg_veil_amt)))))
                        _bg_pil = Image.alpha_composite(_bg_pil, _veil_im)
                    _c25_gpu = gpu_compositor.upload_rgb_to_gpu(_bg_pil.convert("RGB"))
                    setattr(compiled, "_c25_bg_gpu_cache", (_c25_key, _c25_gpu))
                    dst_rgb = _c25_gpu.clone()
            else:
                _bg_pil = _film_custom_bg_rgba.copy()
                if bg_blur_px > 0.35:
                    from PIL import ImageFilter as _IF_bg
                    _bg_pil = _bg_pil.filter(_IF_bg.GaussianBlur(radius=min(24.0, bg_blur_px)))
                if bg_veil_amt > 0.005:
                    _veil_im = Image.new("RGBA", (out_w, out_h), (int(bg_veil_col[0]), int(bg_veil_col[1]), int(bg_veil_col[2]), int(round(255 * min(0.85, bg_veil_amt)))))
                    _bg_pil = Image.alpha_composite(_bg_pil, _veil_im)
                dst_rgb = gpu_compositor.upload_rgb_to_gpu(_bg_pil.convert("RGB"))
        else:
            dst_rgb = compiled.static_under_gpu.clone()
        if _film_custom_bg_rgba is None and (bg_blur_px > 0.35 or bg_veil_amt > 0.005):
            _bv_key = (round(bg_blur_px, 2), round(bg_veil_amt, 3), bg_veil_col)
            _bv_cache = getattr(compiled, "_bg_blur_veil_gpu_cache", None)
            if _bv_cache is not None and _bv_cache[0] == _bv_key:
                dst_rgb = _bv_cache[1].clone()
            else:
                from PIL import ImageFilter as _IF_bg
                _bg_pil = compiled.static_under_rgba.copy()
                if bg_blur_px > 0.35:
                    _bg_pil = _bg_pil.filter(_IF_bg.GaussianBlur(radius=min(24.0, bg_blur_px)))
                if bg_veil_amt > 0.005:
                    _veil_im = Image.new("RGBA", (out_w, out_h), (int(bg_veil_col[0]), int(bg_veil_col[1]), int(bg_veil_col[2]), int(round(255 * min(0.85, bg_veil_amt)))))
                    _bg_pil = Image.alpha_composite(_bg_pil, _veil_im)
                _bv_gpu = gpu_compositor.upload_rgb_to_gpu(_bg_pil.convert("RGB"))
                setattr(compiled, "_bg_blur_veil_gpu_cache", (_bv_key, _bv_gpu))
                dst_rgb = _bv_gpu.clone()
        v8_quality = None
        if has_v8_fx:
            from v8.quality import resolve_quality_profile
            v8_quality = resolve_quality_profile(v4_doc, scene)
            if scene.get("shadows"):
                _ts = _time.perf_counter()
                from v8.lighting_shadow import render_dynamic_shadows_layer
                sh_layer = render_dynamic_shadows_layer(
                    scene["shadows"], char_depth_meta, out_w, out_h, shadow_softness=v8_quality.shadow_softness
                )
                if sh_layer is not None:
                    dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, sh_layer)
                _perf["shadow_ms"] = (_time.perf_counter() - _ts) * 1000.0
            if scene.get("effects"):
                _te = _time.perf_counter()
                from v8.environment_fx import render_environment_effect
                for ef in scene.get("effects", []) or []:
                    if isinstance(ef, dict) and int(ef.get("z_index", 60)) < 40:
                        t_xy = char_world_centers.get(str(ef.get("target_id", "")))
                        ef_layer = render_environment_effect(
                            ef, out_w, out_h, local_t, scene_dur,
                            particle_scale=v8_quality.particle_scale, target_xy=t_xy,
                        )
                        if ef_layer is not None:
                            dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, ef_layer)
                _perf["particle_bg_ms"] = (_time.perf_counter() - _te) * 1000.0

        static_over_drawn = compiled.static_over_gpu is None
        pending_objs: list[tuple[dict[str, Any], dict[str, Any]]] = []

        def _flush_gpu_objs() -> None:
            nonlocal dst_rgb
            if not pending_objs:
                return
            p: Image.Image | None = None
            for o_it, tf_it in pending_objs:
                if isinstance(tf_it, dict) and (tf_it.get("visible") is False or float(tf_it.get("opacity", 1.0)) <= 0.004):
                    continue
                if isinstance(tf_it, dict) and str(o_it.get("type", "")).lower() not in ("group", "flow_particles", "line", "polyline", "arrow", "path"):
                    tx_n = float(tf_it.get("x", 0.5))
                    ty_n = float(tf_it.get("y", 0.5))
                    tsc = max(float(tf_it.get("scale", 1.0)), float(tf_it.get("scale_x", 1.0)), float(tf_it.get("scale_y", 1.0)))
                    if tsc <= 3.0 and (tx_n < -0.55 or tx_n > 1.55 or ty_n < -0.55 or ty_n > 1.55):
                        continue
                fx_st_patch = tf_it.get("_v8_fx_state") if isinstance(tf_it, dict) else None
                if fx_st_patch is not None:
                    from v8.object_fx import apply_patch_object_fx
                    if p is None:
                        p = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
                    obj_patch = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
                    obj_patch = draw_v4_object(obj_patch, o_it, tf_it, out_w, out_h, palette, st)
                    obj_patch = apply_patch_object_fx(obj_patch, fx_st_patch, seed=abs(hash(str(o_it.get("id", "obj")))) % 10000)
                    p.alpha_composite(obj_patch)
                else:
                    okey = (
                        id(o_it),
                        str(o_it.get("id", "")),
                        round(float(tf_it.get("x", 0.0)), 4),
                        round(float(tf_it.get("y", 0.0)), 4),
                        round(float(tf_it.get("scale", 1.0)), 4),
                        round(float(tf_it.get("scale_x", 1.0)), 4),
                        round(float(tf_it.get("scale_y", 1.0)), 4),
                        round(float(tf_it.get("rotation", 0.0)), 3),
                        round(float(tf_it.get("opacity", 1.0)), 3),
                        round(float(o_it.get("blur", tf_it.get("blur", 0.0)) or 0.0), 2),
                        round(float(o_it.get("_haze_amt", tf_it.get("_haze_amt", 0.0)) or 0.0), 3),
                        bool(tf_it.get("flip_x", False)),
                        round(float(tf_it.get("wheel_angle", o_it.get("wheel_angle", 0.0)) or 0.0), 2),
                        round(float(tf_it.get("crank_angle", o_it.get("crank_angle", 0.0)) or 0.0), 2),
                        out_w,
                        out_h,
                        id(palette),
                    )
                    cached_obj = gpu_compositor._OBJ_GPU_PATCH_CACHE.get(okey)
                    if cached_obj is None:
                        obj_patch = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
                        obj_patch = draw_v4_object(obj_patch, o_it, tf_it, out_w, out_h, palette, st)
                        if len(gpu_compositor._OBJ_GPU_PATCH_CACHE) > 128:
                            gpu_compositor._OBJ_GPU_PATCH_CACHE.clear()
                        up = gpu_compositor.upload_bbox_patch_gpu(obj_patch)
                        cached_obj = up if up is not None else False
                        gpu_compositor._OBJ_GPU_PATCH_CACHE[okey] = cached_obj
                    if cached_obj and cached_obj is not False:
                        if p is not None:
                            dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, p)
                            p = None
                        dst_rgb = gpu_compositor.alpha_over_cached_gpu(dst_rgb, cached_obj)
            if p is not None:
                dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, p)
            pending_objs.clear()

        for ent in ordered_entities:
            if not static_over_drawn and (ent.depth_mode == "foreground" or ent.z_index >= 106 or (ent.kind == "character" and not ent.payload["is_sitting"] and ent.depth_y >= tpl_ground_y - 2.0)):
                _flush_gpu_objs()
                dst_rgb = gpu_compositor.alpha_over_rgb_gpu(dst_rgb, compiled.static_over_gpu)
                static_over_drawn = True
            if ent.kind == "object":
                pending_objs.append(ent.payload)
            else:
                _flush_gpu_objs()
                dst_rgb = gpu_compositor.paste_character_gpu(dst_rgb, ent.payload["rgba"], ent.payload["foot_xy"], bg_tint_rgb, bg_tint_str)
        _flush_gpu_objs()
        if not static_over_drawn and compiled.static_over_gpu is not None:
            dst_rgb = gpu_compositor.alpha_over_rgb_gpu(dst_rgb, compiled.static_over_gpu)

        if has_v8_fx:
            assert v8_quality is not None
            if scene.get("effects"):
                _te2 = _time.perf_counter()
                from v8.environment_fx import render_environment_effect
                for ef in scene.get("effects", []) or []:
                    if isinstance(ef, dict) and int(ef.get("z_index", 60)) >= 40:
                        t_xy = char_world_centers.get(str(ef.get("target_id", "")))
                        ef_layer = render_environment_effect(
                            ef, out_w, out_h, local_t, scene_dur,
                            particle_scale=v8_quality.particle_scale, target_xy=t_xy,
                        )
                        if ef_layer is not None:
                            dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, ef_layer)
                _perf["particle_fg_ms"] = (_time.perf_counter() - _te2) * 1000.0
            if scene.get("lighting"):
                _tl = _time.perf_counter()
                obj_centers_lt = {
                    str(o.get("id", "")): (
                        float(tf.get("x", 0.5)) * (out_w if abs(float(tf.get("x", 0.5))) <= 1.5 else 1.0),
                        float(tf.get("y", 0.5)) * (out_h if abs(float(tf.get("y", 0.5))) <= 1.5 else 1.0),
                    )
                    for o, tf in sorted_dyn if o.get("id")
                }
                dst_rgb = gpu_compositor.apply_dynamic_lighting_gpu(
                    dst_rgb, scene["lighting"], out_w, out_h, local_t, scene_dur,
                    char_centers=char_world_centers, obj_centers=obj_centers_lt,
                )
                _perf["lighting_ms"] = (_time.perf_counter() - _tl) * 1000.0

        if cam_box is not None:
            dst_rgb = gpu_compositor.crop_resize_rgb_gpu(dst_rgb, cam_box, out_w, out_h)
        if abs(cam_roll_deg) > 0.05:
            dst_rgb = apply_camera_roll_gpu(dst_rgb, cam_roll_deg)

        if has_v8_fx and scene.get("post_processing"):
            _tp = _time.perf_counter()
            assert v8_quality is not None
            dst_rgb = gpu_compositor.apply_cinematic_post_processing_gpu(
                dst_rgb, scene["post_processing"], v8_quality
            )
            _perf["post_ms"] = (_time.perf_counter() - _tp) * 1000.0

        if has_v8_fx and (scene.get("motion_graphics") or scene.get("animation_cues")):
            _tmg = _time.perf_counter()
            from v8.cues import compile_scene_cues
            from v8.motion_graphics import render_motion_graphics_layer
            tl_data = v4_doc.get("timeline_data") or v4_doc.get("_timeline_data")
            compiled_cues, _ = compile_scene_cues(scene, tl_data)
            all_mg = list(scene.get("motion_graphics") or []) + compiled_cues
            mg_layer = render_motion_graphics_layer(all_mg, out_w, out_h, local_t, scene_dur, char_centers=char_world_centers)
            if mg_layer is not None:
                dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, mg_layer)
            _perf["mg_ms"] = (_time.perf_counter() - _tmg) * 1000.0

        if scene.get("components"):
            from v_challenge.components import render_challenge_components
            comp_layer_gpu = render_challenge_components(list(scene["components"]), out_w, out_h, local_t, scene_dur)
            if comp_layer_gpu is not None:
                dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, comp_layer_gpu)

        if scene.get("film_graphics"):
            from v_film.graphics_25d import render_film_graphics_overlay
            fg_layer_gpu = render_film_graphics_overlay(list(scene["film_graphics"]), out_w, out_h, local_t, scene_dur)
            if fg_layer_gpu is not None:
                dst_rgb = gpu_compositor.alpha_over_bbox_gpu(dst_rgb, fg_layer_gpu)

        grain_str = (
            config.FILM_GRAIN_STRENGTH
            if config.ENABLE_FILM_GRAIN
            else (st.paper_grain_strength if st.paper_grain_enabled else 0.0)
        )
        out_frame = gpu_compositor.finalize_frame_gpu(
            dst_rgb=dst_rgb,
            contrast=config.COLOR_GRADE_CONTRAST,
            saturation=config.COLOR_GRADE_SATURATION,
            enable_color_grade=config.ENABLE_COLOR_GRADE,
            vignette_strength=(config.VIGNETTE_STRENGTH if config.ENABLE_VIGNETTE else None),
            grain_strength=grain_str,
            subtitle_overlay=sub_overlay,
        )
        if show_debug_perf:
            tot_ms = (_time.perf_counter() - _perf_t0) * 1000.0
            fps_est = 1000.0 / max(0.1, tot_ms)
            print(f"[PERF GPU] {scene.get('id', '?')} t={local_t:.2f}s total={tot_ms:.1f}ms ({fps_est:.1f} FPS) | " + " ".join(f"{k}={v:.1f}ms" for k, v in _perf.items()))
        return out_frame

    canvas_rgba = _film_custom_bg_rgba.copy() if _film_custom_bg_rgba is not None else compiled.static_under_rgba.copy()
    if bg_blur_px > 0.35:
        from PIL import ImageFilter as _IF_bg
        canvas_rgba = canvas_rgba.filter(_IF_bg.GaussianBlur(radius=min(24.0, bg_blur_px)))
    if bg_veil_amt > 0.005:
        _veil_im = Image.new("RGBA", (out_w, out_h), (int(bg_veil_col[0]), int(bg_veil_col[1]), int(bg_veil_col[2]), int(round(255 * min(0.85, bg_veil_amt)))))
        canvas_rgba = Image.alpha_composite(canvas_rgba, _veil_im)
    if has_v8_fx:
        from v8.quality import resolve_quality_profile
        v8_quality = resolve_quality_profile(v4_doc, scene)
        if scene.get("shadows"):
            from v8.lighting_shadow import render_dynamic_shadows_layer
            sh_layer = render_dynamic_shadows_layer(
                scene["shadows"], char_depth_meta, out_w, out_h, shadow_softness=v8_quality.shadow_softness
            )
            if sh_layer is not None:
                canvas_rgba.alpha_composite(sh_layer)
        # Environment FX có z_index < 40 (phía sau nhân vật/đồ vật chính, ví dụ mưa ngoài cửa sổ)
        for ef in scene.get("effects", []) or []:
            if isinstance(ef, dict) and int(ef.get("z_index", 60)) < 40:
                from v8.environment_fx import render_environment_effect
                t_xy = char_world_centers.get(str(ef.get("target_id", "")))
                ef_layer = render_environment_effect(
                    ef, out_w, out_h, local_t, scene_dur,
                    particle_scale=v8_quality.particle_scale, target_xy=t_xy,
                )
                if ef_layer is not None:
                    canvas_rgba.alpha_composite(ef_layer)
    static_over_drawn_cpu = compiled.static_over_rgba is None
    for ent in ordered_entities:
        if not static_over_drawn_cpu and (ent.depth_mode == "foreground" or ent.z_index >= 106 or (ent.kind == "character" and not ent.payload["is_sitting"] and ent.depth_y >= tpl_ground_y - 2.0)):
            canvas_rgba = Image.alpha_composite(canvas_rgba, compiled.static_over_rgba)
            static_over_drawn_cpu = True
        if ent.kind == "object":
            o_it, tf_it = ent.payload
            fx_st_patch = tf_it.get("_v8_fx_state") if isinstance(tf_it, dict) else None
            if fx_st_patch is not None:
                from v8.object_fx import apply_patch_object_fx
                obj_patch = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
                obj_patch = draw_v4_object(obj_patch, o_it, tf_it, out_w, out_h, palette, st)
                obj_patch = apply_patch_object_fx(obj_patch, fx_st_patch, seed=abs(hash(str(o_it.get("id", "obj")))) % 10000)
                canvas_rgba.alpha_composite(obj_patch)
            else:
                canvas_rgba = draw_v4_object(canvas_rgba, o_it, tf_it, out_w, out_h, palette, st)
        else:
            char_rgba = ent.payload["rgba"]
            foot_xy = ent.payload["foot_xy"]
            ax, ay = char_rgba.info.get("anchor", (char_rgba.width // 2, int(char_rgba.height * 0.88)))
            px = int(round(foot_xy[0] - ax))
            py = int(round(foot_xy[1] - ay))
            canvas_rgba.alpha_composite(char_rgba, dest=(px, py))
    if not static_over_drawn_cpu and compiled.static_over_rgba is not None:
        canvas_rgba = Image.alpha_composite(canvas_rgba, compiled.static_over_rgba)
    if has_v8_fx:
        from v8.quality import resolve_quality_profile
        v8_quality = resolve_quality_profile(v4_doc, scene)
        for ef in scene.get("effects", []) or []:
            if isinstance(ef, dict) and int(ef.get("z_index", 60)) >= 40:
                from v8.environment_fx import render_environment_effect
                t_xy = char_world_centers.get(str(ef.get("target_id", "")))
                ef_layer = render_environment_effect(
                    ef, out_w, out_h, local_t, scene_dur,
                    particle_scale=v8_quality.particle_scale, target_xy=t_xy,
                )
                if ef_layer is not None:
                    canvas_rgba.alpha_composite(ef_layer)
        if scene.get("lighting"):
            from v8.lighting_shadow import apply_dynamic_lighting
            obj_centers_lt = {
                str(o.get("id", "")): (
                    float(tf.get("x", 0.5)) * (out_w if abs(float(tf.get("x", 0.5))) <= 1.5 else 1.0),
                    float(tf.get("y", 0.5)) * (out_h if abs(float(tf.get("y", 0.5))) <= 1.5 else 1.0),
                )
                for o, tf in sorted_dyn if o.get("id")
            }
            canvas_rgba = apply_dynamic_lighting(
                canvas_rgba, scene["lighting"], out_w, out_h, local_t, scene_dur,
                char_centers=char_world_centers, obj_centers=obj_centers_lt,
            )
    if show_debug_depth:
        canvas_rgba = draw_depth_debug_overlay(
            canvas_rgba,
            ordered_entities,
            scene=scene,
            out_w=out_w,
            out_h=out_h,
            debug_options=scene.get("debug_options") or v4_doc.get("debug_options"),
        )
        from PIL import ImageDraw
        _dbg = ImageDraw.Draw(canvas_rgba)
        gp_y_px = int(round(ground_y_norm * out_h))
        _dbg.line([(0, gp_y_px), (out_w, gp_y_px)], fill=(250, 204, 21, 200), width=2)
        for _cid_dbg, _ancs in char_anchors.items():
            for _ak, _acol in (("r_hand", (34, 197, 94, 230)), ("l_hand", (59, 130, 246, 230)), ("hip", (34, 211, 238, 235)), ("foot", (250, 204, 21, 230)), ("head", (244, 63, 94, 200)), ("lip", (244, 114, 182, 245))):
                if _ak in _ancs:
                    _ax, _ay = int(round(_ancs[_ak][0])), int(round(_ancs[_ak][1]))
                    _dbg.ellipse((_ax - 5, _ay - 5, _ax + 5, _ay + 5), outline=_acol, width=2)
            _fdbg = char_debug_focus.get(_cid_dbg) or {}
            _txy = _fdbg.get("target_xy")
            if _txy is not None and "head" in _ancs:
                _hx, _hy = int(round(_ancs["head"][0])), int(round(_ancs["head"][1]))
                _tx, _ty = int(round(_txy[0])), int(round(_txy[1]))
                _dbg.line([(_hx, _hy), (_tx, _ty)], fill=(251, 146, 60, 225), width=2)
                _dbg.ellipse((_tx - 7, _ty - 7, _tx + 7, _ty + 7), outline=(251, 146, 60, 255), width=2)
                _dbg.text((_tx + 10, max(4, _ty - 14)), f"GAZE -> {_fdbg.get('label', 'target')}", fill=(251, 146, 60, 255))
            _jang = _fdbg.get("joint_angles") or {}
            if _jang and "head" in _ancs:
                _jtxt = (
                    f"{_fdbg.get('pose', '')} [{_fdbg.get('facing', '')}] | "
                    f"T:{_jang.get('torso', 0)} H:{_jang.get('head', 0)} "
                    f"LA:{_jang.get('l_arm', 0)}/{_jang.get('l_elbow', 0)} "
                    f"RA:{_jang.get('r_arm', 0)}/{_jang.get('r_elbow', 0)}"
                )
                _jx = max(8, int(round(_ancs["head"][0])) - 140)
                _jy = max(8, int(round(_ancs["head"][1])) - 86)
                _dbg.rectangle([(_jx - 4, _jy - 2), (_jx + len(_jtxt) * 6 + 6, _jy + 14)], fill=(15, 23, 42, 210))
                _dbg.text((_jx, _jy), _jtxt, fill=(167, 243, 208, 255))
        from v6.interaction import _norm_anchor_to_world
        from v6.vector_props import get_vector_prop_metadata
        from v9.world_scale import WorldScaleManager
        wsm = WorldScaleManager(1.0)
        hero_h_px = wsm.hero_h_px
        for _cid_dbg, _ancs in char_anchors.items():
            if "foot" in _ancs:
                _fx, _fy = int(round(_ancs["foot"][0])), int(round(_ancs["foot"][1]))
                _top_y = int(round(_fy - hero_h_px))
                _rx = _fx + 95
                _dbg.line([(_rx, _fy), (_rx, _top_y)], fill=(16, 185, 129, 230), width=2)
                _dbg.line([(_rx - 8, _fy), (_rx + 8, _fy)], fill=(16, 185, 129, 230), width=2)
                _dbg.line([(_rx - 8, _top_y), (_rx + 8, _top_y)], fill=(16, 185, 129, 230), width=2)
                _dbg.text((_rx + 10, _top_y), f"H={int(hero_h_px)}px (1.00H)", fill=(16, 185, 129, 255))
        for _p_idx, (_pid, _pobj) in enumerate(scene_props_by_id.items()):
            _pk = _pobj.get("prop_kind")
            if _pk:
                _pm = get_vector_prop_metadata(str(_pk))
                _px_x = to_px(float(_pobj.get("x", 0.5)), out_w)
                _px_y = to_px(float(_pobj.get("y", ground_y_norm)), out_h)
                _pw = to_px(float(_pobj.get("width", _pm.get("width", 200))), out_w)
                _ph = to_px(float(_pobj.get("height", _pm.get("height", 200))), out_h)
                _bx0 = int(round(_px_x - _pw * 0.5))
                _by0 = int(round(_px_y - _ph))
                _dbg.rectangle([(_bx0, _by0), (int(round(_bx0 + _pw)), int(round(_px_y)))], outline=(56, 189, 248, 170), width=2)
                _lbl_y = max(4, _by0 - 18 - (_p_idx % 2) * 16)
                _dbg.text((_bx0 + 4, _lbl_y), wsm.format_debug_label(str(_pk), _pw, _ph), fill=(56, 189, 248, 255))
                if isinstance(_pm.get("keyboard_region"), (list, tuple)) and len(_pm["keyboard_region"]) >= 4:
                    _kr = _pm["keyboard_region"]
                    _kx0, _ky0 = _norm_anchor_to_world([_kr[0], _kr[1]], _px_x, _px_y, _pw, _ph, _pm.get("pivot"))
                    _kx1, _ky1 = _norm_anchor_to_world([_kr[2], _kr[3]], _px_x, _px_y, _pw, _ph, _pm.get("pivot"))
                    _dbg.rectangle([(int(round(_kx0)), int(round(_ky0))), (int(round(_kx1)), int(round(_ky1)))], outline=(52, 211, 153, 240), width=2)
                    _dbg.text((int(round(_kx0)), max(4, int(round(_ky0)) - 13)), "KB_REGION", fill=(52, 211, 153, 255))
                for _aname, _acol in (("surface_anchor", (56, 189, 248, 230)), ("keyboard_anchor", (232, 121, 249, 230)), ("mouse_anchor", (232, 121, 249, 230)), ("seat_anchor", (249, 115, 22, 230)), ("pelvis_contact", (34, 211, 238, 240)), ("backrest_contact", (167, 139, 250, 230)), ("pillow_anchor", (167, 139, 250, 230)), ("handle_anchor", (52, 211, 153, 240)), ("rim_anchor", (244, 114, 182, 240)), ("ground_contact", (250, 204, 21, 230))):
                    if _aname in _pm:
                        _wx, _wy = _norm_anchor_to_world(_pm[_aname], _px_x, _px_y, _pw, _ph, _pm.get("pivot"))
                        _ix, _iy = int(round(_wx)), int(round(_wy))
                        _dbg.line([(_ix - 7, _iy), (_ix + 7, _iy)], fill=_acol, width=2)
                        _dbg.line([(_ix, _iy - 7), (_ix, _iy + 7)], fill=_acol, width=2)

    cam_img = canvas_rgba.convert("RGB")
    if cam_box is not None:
        cam_img = cam_img.resize((out_w, out_h), resample=Image.Resampling.LANCZOS, box=cam_box)
    if abs(cam_roll_deg) > 0.05:
        cam_img = apply_camera_roll_pil(cam_img, cam_roll_deg)

    return _finalize_v4_frame(
        v4_doc, scene, cam_img, out_w, out_h,
        local_t, scene_dur, rng, has_v8_fx, sub_overlay,
    )

