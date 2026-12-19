"""JSON Validator mở rộng cho Segmented Pipeline (Structural, Timeline, Asset, Animation, Continuity)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

from pipeline.models import SegmentedProject, time_to_frame_range
from v4.schema_v4 import ValidationIssue, validate_v4_document


@dataclass
class SegmentValidationReport:
    segment_id: str | None
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    info: list[dict[str, Any]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def add(self, level: str, scene_id: str | None, object_id: str | None, field_name: str, json_path: str, value: Any, reason: str, fix: str) -> None:
        item = asdict(ValidationIssue(level, scene_id, object_id, field_name, json_path, value, reason, fix))
        if level == "error":
            self.errors.append(item)
        elif level == "warning":
            self.warnings.append(item)
        else:
            self.info.append(item)

    def to_dict(self) -> dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "ok": self.ok,
            "errors": self.errors,
            "warnings": self.warnings,
            "info": self.info,
        }


def _check_schema_and_version(doc: dict[str, Any], rep: SegmentValidationReport) -> None:
    sv = str(doc.get("schema_version", "8.0")).strip()
    major_str = sv.split(".")[0]
    if not major_str.isdigit() or int(major_str) < 4 or int(major_str) > 8:
        rep.add(
            "error", None, None, "schema_version", "$.schema_version", sv,
            f"schema_version '{sv}' không tương thích với engine V4–V8/V9.13.",
            "Đặt schema_version = '8.0' (hoặc '4.0'..'8.0').",
        )


def validate_segment_json(
    project: SegmentedProject,
    segment_id: str,
    segment_json: dict[str, Any],
) -> SegmentValidationReport:
    """Kiểm tra toàn diện một segment JSON (cấu trúc, timeline, asset, animation, continuity)."""
    seg = project.get_segment(segment_id)
    rep = SegmentValidationReport(segment_id=segment_id)

    if not isinstance(segment_json, dict):
        rep.add("error", None, None, "root", "$", type(segment_json).__name__, "Segment JSON phải là object.", "Bọc nội dung trong JSON object {...}.")
        return rep

    _check_schema_and_version(segment_json, rep)

    # Tạm gộp shared_assets & character_registry của project để validate_v4_document nhận diện asset/character dùng chung
    merged_assets = {**project.shared_assets, **(segment_json.get("assets") or {})}
    doc_for_v4 = {
        "schema_version": segment_json.get("schema_version", project.schema_version),
        "title": segment_json.get("title") or f"{project.title} - {seg.segment_id}",
        "resolution": segment_json.get("resolution", project.resolution),
        "fps": segment_json.get("fps", project.fps),
        **segment_json,
        "assets": merged_assets,
    }
    base_rep = validate_v4_document(doc_for_v4)
    for err in base_rep.errors:
        rep.errors.append({**asdict(err), "segment_id": segment_id})
    for wrn in base_rep.warnings:
        rep.warnings.append({**asdict(wrn), "segment_id": segment_id})
    for sug in base_rep.suggestions:
        rep.info.append({**asdict(sug), "level": "info", "segment_id": segment_id})

    # Kiểm tra xung đột Shared Asset Registry
    seg_assets = segment_json.get("assets") or {}
    if isinstance(seg_assets, dict):
        for aid, adef in seg_assets.items():
            if aid in project.shared_assets and project.shared_assets[aid] != adef:
                rep.add(
                    "error", None, aid, "shared_assets.conflict", f"$.assets.{aid}", aid,
                    f"Asset '{aid}' định nghĩa lại khác với Shared Asset Registry của project.",
                    "Dùng đúng định nghĩa từ Shared Asset Registry hoặc đặt asset_id mới.",
                )

    # Kiểm tra Timeline bounds (hỗ trợ cả absolute global [seg.start, seg.end] và segment_local [0, seg.duration])
    scenes = segment_json.get("scenes") or []
    is_local_mode = str(segment_json.get("time_mode", "global")).strip().lower() == "segment_local"
    exp_start = 0.0 if is_local_mode else seg.start
    exp_end = seg.duration if is_local_mode else seg.end

    if isinstance(scenes, list) and scenes:
        valid_ranges: list[tuple[float, float, str]] = []
        for idx, sc in enumerate(scenes):
            if not isinstance(sc, dict):
                continue
            sid = str(sc.get("id", f"scene_{idx + 1}"))
            s0 = sc.get("start")
            s1 = sc.get("end")
            if isinstance(s0, (int, float)) and isinstance(s1, (int, float)):
                fs, fe = float(s0), float(s1)
                if fs < exp_start - 0.05 or fe > exp_end + 0.05:
                    rep.add(
                        "error", sid, None, "timeline.bounds", f"$.scenes[{idx}].start", [fs, fe],
                        f"Cảnh '{sid}' [{fs}, {fe}] vượt ngoài biên segment [{exp_start}, {exp_end}] (time_mode={segment_json.get('time_mode', 'global')}).",
                        f"Điều chỉnh start/end nằm gọn trong [{exp_start}, {exp_end}].",
                    )
                valid_ranges.append((fs, fe, sid))

        if valid_ranges:
            valid_ranges.sort(key=lambda x: x[0])
            if valid_ranges[0][0] > exp_start + 0.15:
                rep.add(
                    "warning", valid_ranges[0][2], None, "timeline.leading_gap", "$.scenes[0].start", valid_ranges[0][0],
                    f"Có khoảng trống đầu segment từ {exp_start:.2f}s đến {valid_ranges[0][0]:.2f}s.",
                    f"Đặt start cảnh đầu bằng {exp_start:.2f}s.",
                )
            if valid_ranges[-1][1] < exp_end - 0.15:
                rep.add(
                    "warning", valid_ranges[-1][2], None, "timeline.trailing_gap", f"$.scenes[{len(scenes)-1}].end", valid_ranges[-1][1],
                    f"Có khoảng trống cuối segment từ {valid_ranges[-1][1]:.2f}s đến {exp_end:.2f}s.",
                    f"Đặt end cảnh cuối bằng {exp_end:.2f}s.",
                )
            for k in range(len(valid_ranges) - 1):
                gap = valid_ranges[k + 1][0] - valid_ranges[k][1]
                if gap > 0.08:
                    rep.add(
                        "error", valid_ranges[k + 1][2], None, "timeline.gap", f"$.scenes[{k+1}].start", gap,
                        f"Khoảng trống {gap:.3f}s giữa cảnh '{valid_ranges[k][2]}' và '{valid_ranges[k+1][2]}'.",
                        "Nối sát start cảnh sau với end cảnh trước.",
                    )

    # Kiểm tra trùng ID scene/object với các segment khác
    other_scene_ids: set[str] = set()
    for other in project.segments:
        if other.segment_id == segment_id or not other.json_path:
            continue
        p = project.project_dir / other.json_path
        if p.exists():
            try:
                odoc = json.loads(p.read_text(encoding="utf-8"))
                for osc in (odoc.get("scenes") or []):
                    if isinstance(osc, dict) and osc.get("id"):
                        other_scene_ids.add(str(osc["id"]))
            except Exception:  # noqa: BLE001
                pass
    for idx, sc in enumerate(scenes):
        if isinstance(sc, dict) and sc.get("id") and str(sc["id"]) in other_scene_ids:
            rep.add(
                "error", str(sc["id"]), None, "duplicate_scene_id", f"$.scenes[{idx}].id", sc["id"],
                f"Scene ID '{sc['id']}' bị trùng với segment khác trong project.",
                f"Đổi ID với tiền tố 'p{seg.order:02d}_'.",
            )

    # Kiểm tra Continuity với segment trước
    prev_seg = next((s for s in project.segments if s.order == seg.order - 1), None)
    if prev_seg is not None and scenes and isinstance(scenes[0], dict):
        first_sc = scenes[0]
        prev_c = prev_seg.continuity_out
        if not prev_c.reset_continuity and not first_sc.get("reset_continuity"):
            prev_tpl = (prev_c.background or {}).get("template")
            cur_tpl = (first_sc.get("background") or {}).get("template") if isinstance(first_sc.get("background"), dict) else None
            if prev_tpl and cur_tpl and prev_tpl == cur_tpl:
                for ch in (first_sc.get("characters") or []):
                    if not isinstance(ch, dict):
                        continue
                    cid = str(ch.get("instance_id") or ch.get("id") or "")
                    if cid in prev_c.character_poses:
                        cur_pose = str(ch.get("pose", "idle"))
                        prev_pose = prev_c.character_poses[cid]
                        if cur_pose != prev_pose and str(first_sc.get("transition", "cut")) == "cut":
                            rep.add(
                                "warning", str(first_sc.get("id")), cid, "continuity.pose_jump", "$.scenes[0].characters[]", [prev_pose, cur_pose],
                                f"Nhân vật '{cid}' đổi đột ngột từ pose '{prev_pose}' (cuối {prev_seg.segment_id}) sang '{cur_pose}' tại điểm nối cùng bối cảnh '{cur_tpl}'.",
                                "Dùng chung pose mở đầu hoặc đặt prev_pose/transition phù hợp hoặc đánh dấu reset_continuity=true.",
                            )

    # Kiểm tra Character Registry (bảo vệ nhận diện HERO)
    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        for c_idx, ch in enumerate(sc.get("characters") or []):
            if isinstance(ch, dict) and str(ch.get("id")) == "main_character" and ch.get("shirt_color"):
                if str(ch["shirt_color"]).upper() != "#F4B400":
                    rep.add(
                        "warning", str(sc.get("id")), "main_character", "continuity.hero_shirt", f"$.scenes[{idx}].characters[{c_idx}].shirt_color", ch["shirt_color"],
                        "Đang ghi đè màu áo HERO khác màu chuẩn #F4B400.",
                        "Giữ nguyên nhận diện áo vàng HERO trừ khi kịch bản yêu cầu rõ.",
                    )

    sf, ef = time_to_frame_range(seg.start, seg.end, project.fps)
    rep.add("info", None, None, "frame_range", "$", [sf, ef], f"Segment khớp {ef - sf} frames tại {project.fps} FPS.", "Không cần sửa.")
    return rep


def validate_master_project(project: SegmentedProject, merged_doc: dict[str, Any]) -> SegmentValidationReport:
    """Kiểm tra Master JSON sau khi merge."""
    rep = SegmentValidationReport(segment_id="MASTER")
    _check_schema_and_version(merged_doc, rep)
    base_rep = validate_v4_document(merged_doc)
    for err in base_rep.errors:
        rep.errors.append(asdict(err))
    for wrn in base_rep.warnings:
        rep.warnings.append(asdict(wrn))

    scenes = merged_doc.get("scenes") or []
    if scenes:
        exp_sf, exp_ef = time_to_frame_range(0.0, project.total_duration, project.fps)
        rep.add("info", None, None, "master.frames", "$.scenes", exp_ef - exp_sf, f"Tổng thời lượng Master: {project.total_duration:.2f}s ({exp_ef - exp_sf} frames).", "OK")
    return rep

