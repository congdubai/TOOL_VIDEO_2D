"""JSON Merger – Hợp nhất tất cả segment JSON thành 1 Master JSON deterministic bằng code."""
from __future__ import annotations

import copy
import json
from typing import Any

from pipeline.models import SegmentedProject
from pipeline.validator import validate_master_project, validate_segment_json


class MergeError(RuntimeError):
    """Lỗi dừng quá trình hợp nhất khi phát hiện xung đột dữ liệu, thiếu segment hoặc lỗi timeline."""


def _offset_scene_if_local(scene: dict[str, Any], seg_start: float, is_local_mode: bool) -> dict[str, Any]:
    sc = copy.deepcopy(scene)
    if is_local_mode:
        sc["start"] = round(float(sc["start"]) + float(seg_start), 6)
        sc["end"] = round(float(sc["end"]) + float(seg_start), 6)
    return sc


def merge_project_segments(project: SegmentedProject, *, strict: bool = True) -> dict[str, Any]:
    """Hợp nhất tất cả segment của project theo đúng thứ tự thời gian thành Master JSON chuẩn V8."""
    if not project.segments:
        raise MergeError("Project chưa có segment nào để hợp nhất.")

    ordered = sorted(project.segments, key=lambda s: (s.order, s.start))

    # 1. Kiểm tra tính liên tục chuỗi segment (không thiếu segment, không chồng lấn/gián đoạn ở mức segment)
    for idx, seg in enumerate(ordered):
        if not seg.json_path:
            raise MergeError(f"Thiếu file JSON cho segment '{seg.segment_id}' (order={seg.order}).")
        p = project.project_dir / seg.json_path
        if not p.exists():
            raise MergeError(f"Không tìm thấy file JSON '{p}' cho segment '{seg.segment_id}'.")
        if idx > 0:
            prev = ordered[idx - 1]
            if seg.start < prev.end - 1e-4:
                raise MergeError(f"Segment '{seg.segment_id}' ({seg.start}s) chồng lấn segment trước '{prev.segment_id}' ({prev.end}s).")
            if seg.start > prev.end + 0.05:
                raise MergeError(f"Phát hiện khoảng trống timeline giữa '{prev.segment_id}' ({prev.end}s) và '{seg.segment_id}' ({seg.start}s).")

    merged_assets: dict[str, Any] = copy.deepcopy(project.shared_assets)
    merged_chars: dict[str, Any] = {}
    merged_scenes: list[dict[str, Any]] = []
    seen_scene_ids: set[str] = set()

    for seg in ordered:
        p = project.project_dir / seg.json_path
        seg_doc = json.loads(p.read_text(encoding="utf-8"))

        if strict:
            s_rep = validate_segment_json(project, seg.segment_id, seg_doc)
            if not s_rep.ok:
                first_err = s_rep.errors[0]
                raise MergeError(f"Segment '{seg.segment_id}' có lỗi validation: {first_err.get('reason')} ({first_err.get('json_path')})")

        # Hợp nhất assets (phát hiện xung đột định nghĩa)
        seg_assets = seg_doc.get("assets") or {}
        if isinstance(seg_assets, dict):
            for aid, adef in seg_assets.items():
                if aid in merged_assets and merged_assets[aid] != adef:
                    raise MergeError(f"Xung đột asset '{aid}' tại segment '{seg.segment_id}'.")
                merged_assets[aid] = copy.deepcopy(adef)

        # Hợp nhất character definitions (nếu có)
        for ckey in ("characters", "character_definitions"):
            cdefs = seg_doc.get(ckey)
            if isinstance(cdefs, dict):
                for cid, cdef in cdefs.items():
                    if cid in merged_chars and merged_chars[cid] != cdef:
                        raise MergeError(f"Xung đột định nghĩa nhân vật '{cid}' tại segment '{seg.segment_id}'.")
                    merged_chars[cid] = copy.deepcopy(cdef)

        is_local = str(seg_doc.get("time_mode", "global")).strip().lower() == "segment_local"
        for sc in (seg_doc.get("scenes") or []):
            if not isinstance(sc, dict):
                continue
            sc_out = _offset_scene_if_local(sc, seg.start, is_local)
            sid = str(sc_out.get("id", ""))
            if not sid:
                raise MergeError(f"Phát hiện scene thiếu 'id' trong segment '{seg.segment_id}'.")
            if sid in seen_scene_ids:
                raise MergeError(f"Trùng Scene ID '{sid}' khi hợp nhất segment '{seg.segment_id}'.")
            seen_scene_ids.add(sid)
            merged_scenes.append(sc_out)

    merged_scenes.sort(key=lambda s: (float(s.get("start", 0.0)), float(s.get("end", 0.0))))

    master_doc: dict[str, Any] = {
        "schema_version": project.schema_version,
        "title": project.title,
        "resolution": project.resolution,
        "fps": int(project.fps),
        "audio": project.audio_path or None,
        "assets": merged_assets,
        "scenes": merged_scenes,
    }
    if merged_chars:
        master_doc["characters"] = merged_chars
    if project.subtitle_settings:
        master_doc["subtitle_settings"] = copy.deepcopy(project.subtitle_settings)
    if project.master_timeline:
        master_doc["timeline_data"] = [c.to_dict() for c in project.master_timeline]

    # Kiểm tra Master JSON cuối cùng
    m_rep = validate_master_project(project, master_doc)
    if strict and not m_rep.ok:
        first_err = m_rep.errors[0]
        raise MergeError(f"Master JSON không hợp lệ sau khi merge: {first_err.get('reason')} ({first_err.get('json_path')})")

    out_path = project.project_dir / "master_merged.json"
    out_path.write_text(json.dumps(master_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return master_doc

