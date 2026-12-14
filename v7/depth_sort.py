"""Hệ thống sắp xếp chiều sâu động (Dynamic Depth Sorting) theo điểm tiếp xúc mặt đất + chống nhấp nháy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageDraw

DEPTH_HYSTERESIS_PX: float = 4.0


@dataclass
class DepthEntity:
    entity_id: str
    kind: str  # "character" | "object"
    depth_y: float
    depth_mode: str  # "auto" | "background" | "foreground" | "manual"
    z_index: int
    stable_order: int
    payload: Any
    ground_xy: tuple[float, float] | None = None


def resolve_object_depth_y(
    obj: dict[str, Any],
    world_tf: dict[str, Any],
    out_w: int,
    out_h: int,
) -> float:
    """Tính tọa độ Y của điểm tiếp xúc mặt đất (depth_anchor / ground_contact / pivot), không dùng đỉnh đầu hay tâm."""
    if obj.get("depth_override") is not None:
        val = float(obj["depth_override"])
        return val * out_h if abs(val) <= 1.5 else val

    cy = float(world_tf.get("y", 0.5))
    if abs(cy) <= 1.5:
        cy *= out_h

    da = obj.get("depth_anchor") or obj.get("ground_contact")
    if isinstance(da, (int, float)):
        v = float(da)
        return v * out_h if abs(v) <= 1.5 else v
    if isinstance(da, (list, tuple)) and len(da) >= 2:
        ay = float(da[1])
        if 0.0 <= ay <= 1.5:
            # Chuyển anchor chuẩn hóa sang tọa độ Y thế giới dựa trên height & pivot
            h_raw = obj.get("height")
            h_px = float(h_raw) * out_h if (h_raw is not None and abs(float(h_raw)) <= 1.5) else float(h_raw or 200.0)
            h_px *= float(world_tf.get("scale_y", 1.0))
            piv = obj.get("pivot") or [0.5, 1.0]
            top = cy - float(piv[1]) * h_px
            return top + ay * h_px
        return ay

    # Nếu pivot là đáy [0.5, 1.0] thì cy chính là ground contact; nếu pivot giữa [0.5, 0.5] thì cộng nửa chiều cao
    piv = obj.get("pivot")
    if isinstance(piv, (list, tuple)) and len(piv) >= 2 and float(piv[1]) < 0.9 and obj.get("height") is not None:
        h_raw = float(obj["height"])
        h_px = (h_raw * out_h if abs(h_raw) <= 1.5 else h_raw) * float(world_tf.get("scale_y", 1.0))
        return cy + (1.0 - float(piv[1])) * h_px
    return cy


def sort_depth_entities(
    entities: list[DepthEntity],
    prev_rank_map: dict[str, int] | None = None,
    hysteresis_px: float = DEPTH_HYSTERESIS_PX,
) -> list[DepthEntity]:
    """Sắp xếp ổn định theo (layer_bucket, depth_y, z_index) có ngưỡng trễ chống nhấp nháy."""
    def _bucket(ent: DepthEntity) -> int:
        if ent.depth_mode == "background":
            return 0
        if ent.depth_mode == "foreground":
            return 2
        if ent.z_index >= 100 and ent.depth_mode == "manual":
            return 2
        if ent.z_index < 0 and ent.depth_mode == "manual":
            return 0
        # Các thẻ/nền 2D có z_index < 10 luôn vẽ ở lớp nền dưới icon/nhân vật
        if ent.kind == "object" and ent.z_index < 10:
            return 0
        return 1

    # Sắp xếp ban đầu theo bucket -> depth_y -> z_index -> stable_order
    # Với các object manual không phải prop tương tác, ưu tiên z_index trước depth_y
    ordered = sorted(
        entities,
        key=lambda e: (
            _bucket(e),
            e.z_index if e.depth_mode == "manual" else round(e.depth_y, 2),
            round(e.depth_y, 2) if e.depth_mode == "manual" else e.z_index,
            e.stable_order,
        ),
    )

    # Anti-flickering: nếu hai entity cạnh nhau có |depth_y_a - depth_y_b| <= hysteresis_px
    # và cùng bucket, giữ nguyên thứ tự của frame trước nếu có
    if prev_rank_map and len(ordered) > 1:
        swapped = True
        while swapped:
            swapped = False
            for i in range(len(ordered) - 1):
                a, b = ordered[i], ordered[i + 1]
                if _bucket(a) != _bucket(b):
                    continue
                if abs(a.depth_y - b.depth_y) <= hysteresis_px:
                    ra = prev_rank_map.get(a.entity_id)
                    rb = prev_rank_map.get(b.entity_id)
                    if ra is not None and rb is not None and ra > rb:
                        ordered[i], ordered[i + 1] = b, a
                        swapped = True
    return ordered


def draw_depth_debug_overlay(
    canvas_rgba: Image.Image,
    ordered_entities: list[DepthEntity],
    scene: dict[str, Any] | None = None,
    out_w: int = 1280,
    out_h: int = 720,
    debug_options: dict[str, bool] | None = None,
) -> Image.Image:
    """Vẽ debug overlay (depth anchor, ground contact, render order, collision, walkable area, motion path)."""
    ov = canvas_rgba.copy()
    draw = ImageDraw.Draw(ov)
    opts = debug_options or {}
    show_all = not opts

    if scene and (show_all or opts.get("walkable_area", True)):
        wa = scene.get("walkable_area")
        if isinstance(wa, dict):
            x0, y0 = float(wa.get("x_min", 0.0)) * out_w, float(wa.get("y_min", 0.0)) * out_h
            x1, y1 = float(wa.get("x_max", 1.0)) * out_w, float(wa.get("y_max", 1.0)) * out_h
            draw.rectangle([x0, y0, x1, y1], outline=(34, 197, 94, 220), width=2)

    if scene and (show_all or opts.get("collision", True)):
        for ob in (scene.get("obstacle_zones") or scene.get("collision_boundaries") or []):
            if not isinstance(ob, dict):
                continue
            bx = float(ob.get("x", 0.5)) * out_w
            by = float(ob.get("y", 0.5)) * out_h
            bw = float(ob.get("width", 0.1)) * out_w
            bh = float(ob.get("height", 0.1)) * out_h
            piv = ob.get("pivot") or [0.5, 1.0]
            left, top = bx - float(piv[0]) * bw, by - float(piv[1]) * bh
            draw.rectangle([left, top, left + bw, top + bh], outline=(239, 68, 68, 220), width=2)

    if show_all or opts.get("depth", True) or opts.get("anchors", True):
        for rank, ent in enumerate(ordered_entities):
            gx, gy = ent.ground_xy if ent.ground_xy is not None else (60.0 + rank * 12.0, ent.depth_y)
            col = (16, 185, 129, 255) if ent.kind == "character" else (245, 158, 11, 255)
            draw.line([(gx - 26, ent.depth_y), (gx + 26, ent.depth_y)], fill=col, width=2)
            draw.ellipse([gx - 5, ent.depth_y - 5, gx + 5, ent.depth_y + 5], fill=col, outline=(255, 255, 255, 255))
            label = f"#{rank} {ent.entity_id} (y={int(round(ent.depth_y))})"
            draw.rectangle([gx + 8, ent.depth_y - 16, gx + 8 + len(label) * 6 + 6, ent.depth_y - 2], fill=(15, 23, 42, 200))
            draw.text((gx + 11, ent.depth_y - 15), label, fill=(255, 255, 255, 255))
    return ov

