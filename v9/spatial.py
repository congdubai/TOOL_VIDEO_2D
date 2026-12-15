"""V9 World Space, Ground Plane, Unified Proportions & Surface Attachment System."""
from __future__ import annotations

from typing import Any

# Tỷ lệ chuẩn hóa theo chiều cao đứng HERO = 1.0 đơn vị
HERO_STANDING_HEIGHT_UNIT: float = 1.0

PROPORTION_TABLE: dict[str, dict[str, Any]] = {
    "door": {"rel_height": 1.25, "rel_width": 0.48, "ground_anchor": [0.5, 1.0]},
    "desk": {"rel_height": 0.46, "rel_width": 0.85, "ground_anchor": [0.5, 1.0], "surface_y": 0.28},
    "table": {"rel_height": 0.45, "rel_width": 0.72, "ground_anchor": [0.5, 1.0], "surface_y": 0.28},
    "coffee_table": {"rel_height": 0.26, "rel_width": 0.52, "ground_anchor": [0.5, 1.0], "surface_y": 0.22},
    "nightstand": {"rel_height": 0.34, "rel_width": 0.30, "ground_anchor": [0.5, 1.0], "surface_y": 0.14},
    "chair": {"rel_height": 0.52, "rel_width": 0.34, "ground_anchor": [0.5, 1.0], "seat_y": 0.55},
    "sofa": {"rel_height": 0.54, "rel_width": 1.10, "ground_anchor": [0.5, 1.0], "seat_y": 0.58},
    "bed": {"rel_height": 0.56, "rel_width": 1.18, "ground_anchor": [0.5, 1.0], "surface_y": 0.54},
    "bookshelf": {"rel_height": 1.15, "rel_width": 0.68, "ground_anchor": [0.5, 1.0], "surface_y": 0.32},
    "bench": {"rel_height": 0.46, "rel_width": 0.95, "ground_anchor": [0.5, 1.0], "seat_y": 0.54},
    "laptop": {"rel_height": 0.14, "rel_width": 0.20, "ground_anchor": [0.5, 1.0], "facing": "side"},
    "monitor": {"rel_height": 0.22, "rel_width": 0.26, "ground_anchor": [0.5, 1.0], "facing": "side"},
    "keyboard": {"rel_height": 0.04, "rel_width": 0.16, "ground_anchor": [0.5, 1.0], "facing": "side"},
    "mouse": {"rel_height": 0.03, "rel_width": 0.05, "ground_anchor": [0.5, 1.0]},
    "smartphone": {"rel_height": 0.11, "rel_width": 0.06, "ground_anchor": [0.5, 0.5]},
    "book": {"rel_height": 0.10, "rel_width": 0.14, "ground_anchor": [0.5, 1.0]},
    "cup": {"rel_height": 0.07, "rel_width": 0.06, "ground_anchor": [0.5, 1.0]},
    "backpack": {"rel_height": 0.26, "rel_width": 0.20, "ground_anchor": [0.5, 1.0]},
    "dumbbell": {"rel_height": 0.08, "rel_width": 0.18, "ground_anchor": [0.5, 0.5]},
    "bicycle": {"rel_height": 0.62, "rel_width": 0.95, "ground_anchor": [0.5, 1.0]},
    "car": {"rel_height": 0.88, "rel_width": 2.10, "ground_anchor": [0.5, 1.0]},
    "tree": {"rel_height": 1.75, "rel_width": 1.05, "ground_anchor": [0.5, 1.0]},
    "plant": {"rel_height": 0.42, "rel_width": 0.28, "ground_anchor": [0.5, 1.0]},
    "alarm_clock": {"rel_height": 0.08, "rel_width": 0.08, "ground_anchor": [0.5, 1.0]},
}

# Metadata định hướng sử dụng vật thể (phân biệt hướng hiển thị SVG với hướng người dùng tương tác)
ORIENTATION_CAPABLE_TYPES: frozenset[str] = frozenset({
    "monitor", "laptop", "keyboard", "mouse", "phone", "smartphone",
    "book", "television", "tv", "chair", "sofa", "bed", "door", "vehicle", "car", "bicycle",
    "vector_computer", "vector_desk", "vector_chair", "vector_sofa", "vector_bed", "vector_laptop",
})


def resolve_ground_plane_y(scene: dict[str, Any], default_y: float = 0.85) -> float:
    """Xác định tọa độ mặt sàn chuẩn hóa [0..1] của scene."""
    gp = scene.get("ground_plane")
    if isinstance(gp, dict) and gp.get("y") is not None:
        return max(0.2, min(0.98, float(gp["y"])))
    if scene.get("ground_y") is not None:
        return max(0.2, min(0.98, float(scene["ground_y"])))
    return float(default_y)


def resolve_surface_attachment(
    objects: list[dict[str, Any]],
    out_w: int,
    out_h: int,
    ground_y_norm: float,
) -> list[dict[str, Any]]:
    """Neo các vật thể có `on_surface` / `snap_to_ground` lên đúng mặt phẳng hỗ trợ hoặc mặt sàn."""
    from v6.vector_props import get_vector_prop_metadata

    by_id: dict[str, dict[str, Any]] = {
        str(o.get("id")): o for o in objects if isinstance(o, dict) and o.get("id")
    }
    resolved: list[dict[str, Any]] = []

    for o in objects:
        if not isinstance(o, dict):
            resolved.append(o)
            continue
        item = dict(o)
        if item.get("snap_to_ground") and not item.get("on_surface"):
            item["y"] = ground_y_norm

        parent_id = item.get("on_surface") or item.get("surface_target")
        if parent_id and str(parent_id) in by_id:
            par = by_id[str(parent_id)]
            pkind = str(par.get("prop_kind") or par.get("kind") or "")
            p_meta = get_vector_prop_metadata(pkind) if pkind else {}
            p_scale = float(par.get("scale", 1.0))
            pw_px = float(par.get("width", p_meta.get("width", 240) / max(1, out_w))) * out_w * p_scale
            ph_px = float(par.get("height", p_meta.get("height", 180) / max(1, out_h))) * out_h * p_scale
            piv = par.get("pivot") or p_meta.get("pivot") or [0.5, 1.0]
            surf = par.get("surface_anchor") or p_meta.get("surface_anchor") or [0.5, 0.30]
            px_w = float(par.get("x", 0.5)) * out_w
            py_w = float(par.get("y", ground_y_norm)) * out_h
            surf_x = (px_w - float(piv[0]) * pw_px) + float(surf[0]) * pw_px
            surf_y = (py_w - float(piv[1]) * ph_px) + float(surf[1]) * ph_px

            off_x = float(item.get("surface_offset_x", 0.0)) * pw_px
            off_y = float(item.get("surface_offset_y", 0.0)) * ph_px
            item["x"] = round((surf_x + off_x) / max(1, out_w), 5)
            item["y"] = round((surf_y + off_y) / max(1, out_h), 5)
            item.setdefault("z_index", int(par.get("z_index", 20)) + 5)
            if item.get("inherit_parent_scale", True) and "scale" not in o:
                item["scale"] = p_scale
        resolved.append(item)
    return resolved


def get_prop_facing_vector(obj: dict[str, Any]) -> str:
    """Trả về hướng mặt sử dụng thực tế ('left'|'right'|'front'|'back') có tính flip_x."""
    from v6.vector_props import VECTOR_PROP_DEFAULTS
    pkind = str(obj.get("prop_kind") or obj.get("kind") or "")
    meta_face = VECTOR_PROP_DEFAULTS.get(pkind, {}).get("front_direction")
    raw = str(obj.get("facing") or obj.get("front_direction") or meta_face or "right").strip().lower()
    if bool(obj.get("flip_x", False)):
        if raw == "left":
            return "right"
        if raw == "right":
            return "left"
    return raw

