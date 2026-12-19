"""Performance Budget System – Ước lượng độ phức tạp scene & segment để phát hiện rủi ro tụt FPS."""
from __future__ import annotations

import re
from typing import Any

_SVG_PRIM_RE = re.compile(r"<(?:path|circle|rect|ellipse|polygon|polyline|line)\b", re.IGNORECASE)


def estimate_scene_budget(scene: dict[str, Any], assets: dict[str, Any] | None = None) -> dict[str, Any]:
    """Ước lượng chi phí render của một scene dựa trên số lượng đối tượng, SVG path, FX, blur và shadow."""
    objs = [o for o in (scene.get("objects") or []) if isinstance(o, dict)]
    chars = [c for c in (scene.get("characters") or []) if isinstance(c, dict)]
    anims = [a for a in (scene.get("animations") or []) if isinstance(a, dict)]
    effects = [e for e in (scene.get("effects") or []) if isinstance(e, dict)]
    obj_fx = [e for e in (scene.get("object_effects") or []) if isinstance(e, dict)]
    mgs = [m for m in (scene.get("motion_graphics") or []) if isinstance(m, dict)]
    lighting = [l for l in (scene.get("lighting") or []) if isinstance(l, dict)]
    shadows = [s for s in (scene.get("shadows") or []) if isinstance(s, dict)]
    pp = scene.get("post_processing") if isinstance(scene.get("post_processing"), dict) else {}

    active_objects = len(objs) + len(chars) + len(mgs)
    anim_targets = {str(a.get("target_id", "")) for a in anims if a.get("target_id")}
    animated_objects = len(anim_targets) + sum(1 for c in chars if c.get("motion_path") or c.get("actions") or c.get("clip"))

    svg_complexity = 0
    transparency_count = 0
    for o in objs:
        if float(o.get("opacity", 1.0)) < 0.999:
            transparency_count += 1
        svg_txt = o.get("svg")
        if not svg_txt and o.get("asset_id") and isinstance(assets, dict):
            adef = assets.get(str(o["asset_id"]))
            if isinstance(adef, dict):
                svg_txt = adef.get("svg")
        if isinstance(svg_txt, str):
            svg_complexity += max(1, len(_SVG_PRIM_RE.findall(svg_txt)))

    blur_radius = float(pp.get("bloom", 0.0) or 0.0) * 12.0 + float(pp.get("blur", 0.0) or 0.0)
    for l in lighting:
        blur_radius = max(blur_radius, float(l.get("radius", 0.0) or 0.0) * 20.0)
    shadow_complexity = len(shadows) + (1 if chars else 0)

    effect_count = len(effects) + len(obj_fx) + len(lighting) + (1 if pp else 0)
    layer_count = 2 + len(objs) + len(chars) + len(mgs) + len(effects)

    # Ước lượng chi phí render (ms/frame) ở 1080p chuẩn tham chiếu RTX 3050/4050
    est_ms = (
        4.5
        + len(chars) * 1.6
        + len(objs) * 0.35
        + svg_complexity * 0.06
        + animated_objects * 0.45
        + len(effects) * 2.2
        + len(lighting) * 1.4
        + shadow_complexity * 0.7
        + (2.4 if blur_radius > 4.0 else 0.0)
    )
    est_mem_mb = round(420.0 + layer_count * 7.5 + len(chars) * 18.0 + (24.0 if blur_radius > 0 else 0.0), 1)

    if est_ms >= 33.0:
        grade = "heavy"
    elif est_ms >= 22.0:
        grade = "high"
    elif est_ms >= 14.0:
        grade = "medium"
    else:
        grade = "low"

    return {
        "scene_id": str(scene.get("id", "")),
        "active_object_count": active_objects,
        "svg_path_complexity": svg_complexity,
        "animated_object_count": animated_objects,
        "effect_count": effect_count,
        "layer_count": layer_count,
        "transparency_count": transparency_count,
        "blur_radius": round(blur_radius, 2),
        "shadow_complexity": shadow_complexity,
        "estimated_memory_mb": est_mem_mb,
        "estimated_render_ms": round(est_ms, 2),
        "budget_grade": grade,
        "fps_risk": est_ms > 30.0,
    }


def estimate_document_budget(doc: dict[str, Any]) -> dict[str, Any]:
    """Tổng hợp báo cáo Performance Budget cho toàn bộ video hoặc segment."""
    assets = doc.get("assets") if isinstance(doc.get("assets"), dict) else {}
    scenes = [s for s in (doc.get("scenes") or []) if isinstance(s, dict)]
    per_scene = [estimate_scene_budget(sc, assets=assets) for sc in scenes]
    risk_scenes = [b["scene_id"] for b in per_scene if b["fps_risk"]]
    avg_ms = round(sum(b["estimated_render_ms"] for b in per_scene) / max(1, len(per_scene)), 2)
    max_ms = round(max((b["estimated_render_ms"] for b in per_scene), default=0.0), 2)
    return {
        "scene_count": len(per_scene),
        "avg_estimated_ms": avg_ms,
        "max_estimated_ms": max_ms,
        "estimated_avg_fps": round(1000.0 / max(1.0, avg_ms), 1),
        "risk_scenes": risk_scenes,
        "scenes": per_scene,
    }

