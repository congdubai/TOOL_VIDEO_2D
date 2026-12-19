"""AI Segment Context Package – Đóng gói ngữ cảnh gọn, đủ chuẩn để AI sản xuất từng segment độc lập."""
from __future__ import annotations

import json
from typing import Any

from pipeline.models import SegmentedProject


def _collect_supported_capabilities() -> dict[str, Any]:
    """Đọc danh sách tính năng hỗ trợ thực tế từ engine (không hardcode theo trí nhớ)."""
    from v4.schema_v4 import SUPPORTED_ANIM_PROPS, _get_v9_valid_poses
    from v5.hands import SUPPORTED_HAND_POSES
    from v6.interaction import SUPPORTED_INTERACTIONS
    from v6.vector_props import VECTOR_PROP_DEFAULTS
    from v8.camera_parallax import CAMERA_MODES_V8
    from v8.environment_fx import ENVIRONMENT_EFFECT_TYPES
    from v8.lighting_shadow import LIGHT_TYPES, SHADOW_TYPES
    from v8.motion_graphics import MOTION_GRAPHIC_TYPES
    from v8.object_fx import OBJECT_EFFECT_TYPES
    from v8.post_processing import COLOR_PRESETS
    from v8.sfx_engine import SFX_TYPES
    from v8.transitions import TRANSITION_TYPES
    from timeline import VALID_EXPRESSIONS

    return {
        "poses_sample": sorted(_get_v9_valid_poses()),
        "expressions": list(VALID_EXPRESSIONS),
        "hand_gestures": list(SUPPORTED_HAND_POSES),
        "interactions": list(SUPPORTED_INTERACTIONS),
        "vector_props": list(VECTOR_PROP_DEFAULTS.keys()),
        "animation_properties": list(SUPPORTED_ANIM_PROPS),
        "camera_modes": list(CAMERA_MODES_V8),
        "transitions": list(TRANSITION_TYPES),
        "environment_fx": list(ENVIRONMENT_EFFECT_TYPES),
        "lighting": list(LIGHT_TYPES),
        "shadows": list(SHADOW_TYPES),
        "color_presets": list(COLOR_PRESETS.keys()),
        "motion_graphics": list(MOTION_GRAPHIC_TYPES),
        "object_effects": list(OBJECT_EFFECT_TYPES),
        "sfx": list(SFX_TYPES),
    }


def _collect_used_ids_outside_segment(project: SegmentedProject, target_segment_id: str) -> list[str]:
    used: set[str] = set()
    for seg in project.segments:
        if seg.segment_id == target_segment_id or not seg.json_path:
            continue
        p = project.project_dir / seg.json_path
        if not p.exists():
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for sc in (doc.get("scenes") or []):
            if not isinstance(sc, dict):
                continue
            if sc.get("id"):
                used.add(str(sc["id"]))
            for o in (sc.get("objects") or []):
                if isinstance(o, dict) and o.get("id"):
                    used.add(str(o["id"]))
    return sorted(used)


def build_segment_context_package(project: SegmentedProject, segment_id: str) -> dict[str, Any]:
    """Tạo Context Package đầy đủ cho AI Agent thiết kế riêng segment được chọn."""
    seg = project.get_segment(segment_id)
    prev_seg = next((s for s in project.segments if s.order == seg.order - 1), None)
    next_seg = next((s for s in project.segments if s.order == seg.order + 1), None)

    prev_continuity: dict[str, Any] = {}
    if prev_seg is not None:
        prev_continuity = prev_seg.continuity_out.to_dict()

    ns_prefix = f"p{seg.order:02d}_"
    pkg: dict[str, Any] = {
        "package_version": "1.0",
        "project": {
            "project_id": project.project_id,
            "title": project.title,
            "engine_version": project.engine_version,
            "schema_version": project.schema_version,
            "resolution": project.resolution,
            "fps": int(project.fps),
            "total_duration": round(float(project.total_duration), 6),
        },
        "global_storyboard": project.storyboard.to_dict(),
        "character_registry": project.character_registry,
        "shared_assets": project.shared_assets,
        "segment": {
            "segment_id": seg.segment_id,
            "order": seg.order,
            "start": seg.start,
            "end": seg.end,
            "duration": seg.duration,
            "start_frame": seg.start_frame,
            "end_frame": seg.end_frame,
            "time_convention": "absolute_global_seconds",
            "direction_note": seg.direction_note,
            "cues": [c.to_dict() for c in seg.cues],
        },
        "continuity": {
            "previous_segment_id": prev_seg.segment_id if prev_seg else None,
            "previous_end_state": prev_continuity,
            "next_segment_id": next_seg.segment_id if next_seg else None,
            "next_segment_summary": next_seg.narration_summary if next_seg else "",
        },
        "namespace": {
            "recommended_prefix": ns_prefix,
            "scene_id_pattern": f"{ns_prefix}s01_<slug>",
            "used_ids_other_segments": _collect_used_ids_outside_segment(project, segment_id),
        },
        "engine_capabilities": _collect_supported_capabilities(),
        "performance_budget": {
            "target_fps": int(project.fps),
            "target_frame_budget_ms": round(1000.0 / max(1, int(project.fps)), 2),
            "recommended_max_active_objects_per_scene": 18,
            "recommended_max_simultaneous_particles": 2,
            "prefer_vector_fx_over_heavy_blur": True,
        },
        "technical_constraints": [
            f"Mọi scene.start và scene.end phải nằm trong khoảng tuyệt đối [{seg.start}, {seg.end}] (tổng thời lượng {seg.duration}s).",
            "Keyframe animations[].keyframes[].t, motion_graphics[].start_t và audio_effects[].t dùng thời gian TƯƠNG ĐỐI trong scene [0, scene.end - scene.start].",
            "Không tự sửa lời thuyết minh hoặc mốc thời gian Master Timeline.",
            "Không dùng placeholder; mỗi phân đoạn phải có thiết kế hoàn chỉnh (bối cảnh, nhân vật/ẩn dụ, chuyển động, camera, lighting/fx, SFX).",
            "Giữ nguyên nhận diện main_character (áo vàng #F4B400); tái sử dụng asset_id từ shared_assets nếu đã có.",
            f"Đặt tiền tố ID '{ns_prefix}' cho scene.id và object.id cục bộ để tránh trùng ID khi merge.",
            "Không dùng comment JSON hoặc thuộc tính không có trong engine_capabilities.",
        ],
        "ai_quality_gate": [
            "Hình ảnh có bám sát lời thuyết minh và có mục đích kể chuyện rõ ràng không?",
            "Có đa dạng bố cục (nhân vật, ẩn dụ, infographic, so sánh) thay vì lặp cảnh tĩnh không?",
            "Tương tác nhân vật - đồ vật, tỷ lệ, hướng nhìn và logic vật lý có hợp lý không?",
            "Timeline có phủ kín [start, end] không có khoảng trống hoặc chồng lấn ngoài chủ đích?",
            "Có dùng tính năng engine chưa hỗ trợ hoặc placeholder nào không?",
        ],
    }
    return pkg


def format_context_prompt_markdown(pkg: dict[str, Any]) -> str:
    """Chuyển Context Package thành prompt Markdown sẵn sàng copy cho AI Agent bên ngoài."""
    proj = pkg["project"]
    seg = pkg["segment"]
    ns = pkg["namespace"]
    lines = [
        f"# AI SEGMENT PROMPT — {proj['title']} ({seg['segment_id']})",
        "",
        "## 1. THÔNG SỐ KỸ THUẬT & TIMELINE",
        f"- Engine: `{proj['engine_version']}` | Schema: `{proj['schema_version']}` | `{proj['resolution']}` @ `{proj['fps']} FPS`",
        f"- Segment: `{seg['segment_id']}` (Thứ tự {seg['order']})",
        f"- Khoảng thời gian tuyệt đối: **{seg['start']}s → {seg['end']}s** (Thời lượng: **{seg['duration']}s**, Frame `{seg['start_frame']}..{seg['end_frame']}`)",
        f"- Tiền tố ID bắt buộc cho scene/object: `{ns['recommended_prefix']}` (ví dụ: `{ns['scene_id_pattern']}`)",
        "",
        "## 2. ĐỊNH HƯỚNG NGHỆ THUẬT & STORYBOARD TỔNG THỂ",
        "```json",
        json.dumps(pkg["global_storyboard"], indent=2, ensure_ascii=False),
        "```",
        "",
        "## 3. LỜI THUYẾT MINH & MỐC THỜI GIAN CỦA SEGMENT NÀY",
        "```json",
        json.dumps(seg["cues"], indent=2, ensure_ascii=False),
        "```",
        "",
        "## 4. TRẠNG THÁI LIÊN TỤC TỪ SEGMENT TRƯỚC",
        "```json",
        json.dumps(pkg["continuity"], indent=2, ensure_ascii=False),
        "```",
        "",
        "## 5. CHARACTER REGISTRY & SHARED ASSETS",
        "```json",
        json.dumps({"characters": pkg["character_registry"], "shared_assets": pkg["shared_assets"]}, indent=2, ensure_ascii=False),
        "```",
        "",
        "## 6. RÀNG BUỘC KỸ THUẬT & AI QUALITY GATE",
    ]
    for c in pkg["technical_constraints"]:
        lines.append(f"- {c}")
    lines.append("")
    lines.append("### Tự kiểm tra trước khi xuất JSON:")
    for q in pkg["ai_quality_gate"]:
        lines.append(f"- [ ] {q}")
    lines.append("")
    lines.append("Chỉ xuất ra 1 JSON object hợp lệ chuẩn TOOL_VIDEO_2D cho riêng segment này.")
    return "\n".join(lines)

