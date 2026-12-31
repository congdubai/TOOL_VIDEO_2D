"""Schema V4 & Bộ kiểm tra JSON V4 nghiêm ngặt (phân biệt Error / Warning, báo rõ JSON path & cách sửa)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import character
import config
import scene_builder
import style as style_lib
from timeline import VALID_EXPRESSIONS, _get_valid_poses
from v4.animation import SUPPORTED_EASINGS
from v4.graphics import SUPPORTED_OBJECT_TYPES
from v4.svg_renderer import SvgSecurityError, parse_color, validate_svg_safe

SUPPORTED_ANIM_PROPS: tuple[str, ...] = (
    "x", "y", "scale", "scale_x", "scale_y", "rotation", "opacity", "visible",
    "color", "fill", "stroke", "stroke_width", "path_reveal", "value",
    "camera_x", "camera_y", "camera_zoom", "zoom", "pose", "expression", "facing",
    "walk_speed", "speed", "head_rotation", "torso_rotation", "head_angle", "torso_angle",
    "head", "torso", "l_arm", "r_arm", "l_elbow", "r_elbow", "l_leg", "r_leg", "l_knee", "r_knee",
    "l_hand_target", "r_hand_target", "l_foot_target", "r_foot_target",
    "hand_gesture", "l_hand_gesture", "r_hand_gesture",
    "depth_override", "z_index",
)


@dataclass
class ValidationIssue:
    level: str  # "error" | "warning"
    scene_id: str | None
    object_id: str | None
    field: str
    json_path: str
    value: Any
    reason: str
    fix: str

    def format_line(self) -> str:
        loc = f"Cảnh {self.scene_id}" if self.scene_id else "Gốc"
        if self.object_id:
            loc += f" / Đối tượng '{self.object_id}'"
        return f"[{self.level.upper()}] {loc} ({self.json_path}): {self.reason} -> Gợi ý sửa: {self.fix}"


@dataclass
class ValidationReport:
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)
    suggestions: list[ValidationIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def summary_text(self) -> str:
        lines = (
            [e.format_line() for e in self.errors]
            + [w.format_line() for w in self.warnings]
            + [s.format_line() for s in self.suggestions]
        )
        return "\n".join(lines)


def _get_v9_valid_poses() -> set[str]:
    from v5.skeleton import POSE_PRESETS
    return set(_get_valid_poses()) | set(POSE_PRESETS.keys()) | {
        "static", "walking", "running", "standing", "talking",
        "slow_walk", "tired_walk", "sad_walk", "confident_walk",
        "walk_with_phone", "walk_with_book", "walk_with_cup", "walk_with_bag", "walk_carrying",
        "idle_to_walk", "walk_to_idle", "start_walk", "stop_walk", "turn_around",
        "using_mouse", "worried", "frustrated", "disappointed", "focused",
    }


def is_v4_document(data: dict[str, Any]) -> bool:
    """Nhận diện JSON V4/V5/V6/V7 (schema_version='4.x'..'7.x' hoặc có objects/assets/theme)."""
    sv = str(data.get("schema_version", ""))
    if sv.startswith(("4", "5", "6", "7", "8")):
        return True
    if str(data.get("style", "")).strip().lower() in ("challenge", "film"):
        return True
    if "assets" in data or "animation_presets" in data:
        return True
    scenes = data.get("scenes", [])
    if isinstance(scenes, list):
        for sc in scenes:
            if isinstance(sc, dict) and (
                "objects" in sc
                or "animations" in sc
                or "background_color" in sc
                or "dialogue" in sc
                or str(sc.get("style", "")).strip().lower() in ("challenge", "film")
            ):
                return True
    return False


def _detect_cycle(parent_map: dict[str, str], start_id: str) -> bool:
    seen: set[str] = set()
    cur: str | None = start_id
    while cur and cur in parent_map:
        if cur in seen:
            return True
        seen.add(cur)
        cur = parent_map[cur]
    return False


def validate_v4_document(data: dict[str, Any]) -> ValidationReport:
    """Kiểm tra toàn diện JSON V4: cú pháp, ID trùng, tham chiếu, vòng lặp, thời gian, keyframe, SVG."""
    rep = ValidationReport()
    st = style_lib.load_style()
    palette = st.get_palette()
    valid_poses = _get_v9_valid_poses() | {"standing_up"}
    valid_exprs = set(VALID_EXPRESSIONS)
    mc_expr_file = config.ASSETS_DIR / "characters" / "main_character" / "expressions.json"
    mc_pose_file = config.ASSETS_DIR / "characters" / "main_character" / "poses.json"
    if mc_expr_file.exists():
        valid_exprs |= set(json.loads(mc_expr_file.read_text(encoding="utf-8")).keys())
    if mc_pose_file.exists():
        valid_poses |= set(json.loads(mc_pose_file.read_text(encoding="utf-8")).keys())
    char_configs = character.load_character_configs(force_reload=True)
    # Gộp thêm nhân vật khai báo inline trong v4_doc['characters'] hoặc main_character
    char_configs = {**char_configs, "main_character": {"id": "main_character"}}
    if isinstance(data.get("characters"), dict):
        char_configs = {**char_configs, **data["characters"]}
    if isinstance(data.get("character_definitions"), dict):
        char_configs = {**char_configs, **data["character_definitions"]}

    if not data.get("title"):
        rep.errors.append(ValidationIssue("error", None, None, "title", "$.title", data.get("title"), "Thiếu tiêu đề video.", "Thêm chuỗi 'title'."))

    res = str(data.get("resolution", config.DEFAULT_RESOLUTION))
    parts = res.lower().split("x")
    if len(parts) != 2 or not all(p.isdigit() and int(p) > 0 and int(p) % 2 == 0 for p in parts):
        rep.errors.append(ValidationIssue("error", None, None, "resolution", "$.resolution", res, "Độ phân giải phải là số chẵn dạng 'RỘNGxCAO'.", "Ví dụ: '1920x1080' hoặc '1080x1920'."))

    fps = data.get("fps", config.DEFAULT_FPS)
    if not isinstance(fps, int) or not (1 <= fps <= 120):
        rep.errors.append(ValidationIssue("error", None, None, "fps", "$.fps", fps, "FPS phải là số nguyên từ 1 đến 120.", "Đặt fps = 30."))

    assets = data.get("assets", {})
    if not isinstance(assets, dict):
        rep.errors.append(ValidationIssue("error", None, None, "assets", "$.assets", type(assets).__name__, "'assets' phải là object {asset_id: {...}}.", "Đổi thành dictionary."))
        assets = {}
    else:
        for aid, adef in assets.items():
            if isinstance(adef, dict) and adef.get("svg"):
                try:
                    validate_svg_safe(str(adef["svg"]))
                except SvgSecurityError as exc:
                    rep.errors.append(ValidationIssue("error", None, aid, "svg", f"$.assets.{aid}.svg", "...", str(exc), "Sửa cú pháp XML hoặc bỏ thẻ/thuộc tính không an toàn."))

    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        rep.errors.append(ValidationIssue("error", None, None, "scenes", "$.scenes", scenes, "'scenes' phải là danh sách có ít nhất 1 cảnh.", "Thêm mảng scenes."))
        return rep

    prev_end: float | None = None
    for s_idx, sc in enumerate(scenes):
        sid = str(sc.get("id", s_idx + 1))
        spath = f"$.scenes[{s_idx}]"
        if not isinstance(sc, dict):
            rep.errors.append(ValidationIssue("error", sid, None, "scene", spath, sc, "Mỗi cảnh phải là object.", "Kiểm tra lại định dạng object."))
            continue

        style_raw = sc.get("style", data.get("style", "story"))
        style_val = str(style_raw).strip().lower()
        if style_val not in ("story", "challenge", "film"):
            rep.errors.append(ValidationIssue("error", sid, None, "style", f"{spath}.style", style_raw, f"Style '{style_raw}' không hợp lệ.", "Chỉ dùng 'story', 'challenge' hoặc 'film' (không ghi mặc định 'story')."))
            style_val = "story"
        if style_val == "challenge":
            from v_challenge.validator import validate_challenge_scene
            validate_challenge_scene(sc, spath, sid, rep, ValidationIssue)
        elif style_val == "film" or sc.get("dialogue") is not None or sc.get("set_id") is not None:
            from v_film.validator import validate_film_scene
            base_dir = Path(str(data["_base_dir"])) if data.get("_base_dir") else None
            validate_film_scene(sc, spath, sid, rep, ValidationIssue, valid_exprs, base_dir=base_dir)

        eff_sc = sc
        if sc.get("set_id"):
            from v_film.sets import expand_film_set
            eff_sc = expand_film_set(sc)

        space_raw = eff_sc.get("space", "2d")
        space_val = str(space_raw).strip().lower()
        if space_val not in ("2d", "3d"):
            rep.errors.append(ValidationIssue("error", sid, None, "space", f"{spath}.space", space_raw, f"Giá trị space '{space_raw}' không hợp lệ.", "Chỉ dùng '2d' hoặc '3d' (bỏ trống mặc định '2d')."))
            space_val = "2d"
        if space_val == "3d":
            from v3d.validator3d import validate_3d_scene
            validate_3d_scene(eff_sc, spath, sid, rep, ValidationIssue)

        start = sc.get("start")
        end = sc.get("end")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)) or start < 0 or end <= start:
            rep.errors.append(ValidationIssue("error", sid, None, "start/end", f"{spath}.start", (start, end), "Mốc thời gian không hợp lệ (start >= 0 và end > start).", "Đặt start < end và >= 0."))
            dur = 1.0
        else:
            dur = float(end) - float(start)
            if prev_end is not None and float(start) < prev_end - 1e-6:
                # Cho phép overlap nếu có transition khác cut, ngược lại báo lỗi
                if sc.get("transition", "cut") == "cut":
                    rep.errors.append(ValidationIssue("error", sid, None, "start", f"{spath}.start", start, f"Cảnh chồng lấn cảnh trước ({start} < {prev_end}).", "Đặt start >= end của cảnh trước hoặc dùng transition."))
            prev_end = float(end)

        bg = sc.get("background")
        if style_val != "challenge" and isinstance(bg, dict) and bg.get("template"):
            if bg["template"] not in scene_builder.TEMPLATE_CATALOG:
                rep.errors.append(ValidationIssue("error", sid, None, "template", f"{spath}.background.template", bg["template"], "Template nền không tồn tại.", f"Chọn trong: {', '.join(scene_builder.TEMPLATE_CATALOG)}"))

        # Kiểm tra characters
        obj_ids: set[str] = set()
        for c_idx, ch in enumerate(sc.get("characters", [])):
            if style_val == "challenge":
                continue
            cid = str(ch.get("id", ""))
            inst_id = str(ch.get("instance_id", cid))
            is_dynamic_npc = cid.startswith("npc_") or ch.get("type") == "npc" or ch.get("role") == "npc" or isinstance(ch.get("design"), dict)
            if cid not in char_configs and not is_dynamic_npc:
                rep.errors.append(ValidationIssue("error", sid, inst_id, "id", f"{spath}.characters[{c_idx}].id", cid, f"Nhân vật '{cid}' chưa khai báo.", f"Dùng: 'main_character' (HERO), 'npc_*' (NPC), hoặc: {', '.join(sorted(char_configs))}"))
            if ch.get("pose", "idle") not in valid_poses:
                rep.errors.append(ValidationIssue("error", sid, inst_id, "pose", f"{spath}.characters[{c_idx}].pose", ch.get("pose"), "Pose không hỗ trợ.", f"Dùng: {', '.join(sorted(valid_poses))}"))
            if ch.get("expression", "neutral") not in valid_exprs:
                rep.errors.append(ValidationIssue("error", sid, inst_id, "expression", f"{spath}.characters[{c_idx}].expression", ch.get("expression"), "Biểu cảm không hỗ trợ.", f"Dùng: {', '.join(sorted(valid_exprs))}"))
            obj_ids.add(inst_id)

        # Kiểm tra objects & ID trùng & vòng lặp parent
        parent_map: dict[str, str] = {}
        for o_idx, obj in enumerate(sc.get("objects", [])):
            oid = obj.get("id")
            opath = f"{spath}.objects[{o_idx}]"
            if oid:
                oid_s = str(oid)
                if oid_s in obj_ids:
                    rep.errors.append(ValidationIssue("error", sid, oid_s, "id", f"{opath}.id", oid_s, f"Trùng ID '{oid_s}' trong cùng cảnh.", "Đặt ID duy nhất cho mỗi đối tượng."))
                obj_ids.add(oid_s)
                if obj.get("parent"):
                    parent_map[oid_s] = str(obj["parent"])

            aid = obj.get("asset_id")
            if aid and aid not in assets:
                rep.errors.append(ValidationIssue("error", sid, str(oid), "asset_id", f"{opath}.asset_id", aid, f"Không tìm thấy asset '{aid}' trong $.assets.", "Khai báo asset trong $.assets hoặc sửa asset_id."))

            otype = obj.get("type") or (assets.get(aid, {}).get("type") if aid else None)
            if space_val != "3d" and otype and otype not in SUPPORTED_OBJECT_TYPES:
                rep.errors.append(ValidationIssue("error", sid, str(oid), "type", f"{opath}.type", otype, f"Loại đối tượng '{otype}' không được hỗ trợ.", f"Chọn trong: {', '.join(SUPPORTED_OBJECT_TYPES)}"))

            if obj.get("svg"):
                try:
                    validate_svg_safe(str(obj["svg"]))
                except SvgSecurityError as exc:
                    rep.errors.append(ValidationIssue("error", sid, str(oid), "svg", f"{opath}.svg", "...", str(exc), "Kiểm tra cú pháp XML và bảo mật SVG."))

            for col_k in ("fill", "stroke", "color"):
                if obj.get(col_k) is not None and str(obj[col_k]).lower() not in ("none", "transparent"):
                    if parse_color(obj[col_k], palette) is None:
                        rep.warnings.append(ValidationIssue("warning", sid, str(oid), col_k, f"{opath}.{col_k}", obj[col_k], "Màu không nhận diện được.", "Dùng hex '#RRGGBB' hoặc 'theme:accent_cool'."))

        for oid_s, pid in parent_map.items():
            if pid not in obj_ids:
                rep.errors.append(ValidationIssue("error", sid, oid_s, "parent", f"{spath}.objects", pid, f"Parent '{pid}' không tồn tại trong cảnh.", "Kiểm tra lại ID cha."))
            elif _detect_cycle(parent_map, oid_s):
                rep.errors.append(ValidationIssue("error", sid, oid_s, "parent", f"{spath}.objects", pid, "Phát hiện vòng lặp parent-child.", "Gỡ tham chiếu vòng."))

        # Kiểm tra camera target
        cam = sc.get("camera")
        if isinstance(cam, dict) and cam.get("focus_target"):
            ft = str(cam["focus_target"])
            if ft not in obj_ids:
                rep.errors.append(ValidationIssue("error", sid, ft, "focus_target", f"{spath}.camera.focus_target", ft, f"Camera focus_target '{ft}' không tồn tại trong cảnh.", "Đặt ID nhân vật hoặc đối tượng có trong cảnh."))

        # Kiểm tra animation tracks
        for a_idx, tr in enumerate(sc.get("animations", [])):
            apath = f"{spath}.animations[{a_idx}]"
            tid = str(tr.get("target_id", ""))
            prop = str(tr.get("property", ""))
            if tid and tid != "camera" and tid not in obj_ids:
                rep.warnings.append(ValidationIssue("warning", sid, tid, "target_id", f"{apath}.target_id", tid, f"Target '{tid}' chưa thấy trong objects/characters của cảnh.", "Kiểm tra lại ID mục tiêu."))
            if prop and prop not in SUPPORTED_ANIM_PROPS:
                rep.errors.append(ValidationIssue("error", sid, tid, "property", f"{apath}.property", prop, f"Thuộc tính animation '{prop}' không hỗ trợ.", f"Dùng: {', '.join(SUPPORTED_ANIM_PROPS)}"))
            for k_idx, kf in enumerate(tr.get("keyframes", [])):
                eas = kf.get("easing", tr.get("easing", "ease_in_out"))
                if eas not in SUPPORTED_EASINGS:
                    rep.errors.append(ValidationIssue("error", sid, tid, "easing", f"{apath}.keyframes[{k_idx}].easing", eas, f"Easing '{eas}' không hỗ trợ.", f"Dùng: {', '.join(SUPPORTED_EASINGS)}"))
                kt = kf.get("t", 0.0)
                if tr.get("scope", "scene") == "scene" and isinstance(kt, (int, float)) and (kt < -1e-6 or kt > dur + 1e-3):
                    rep.warnings.append(ValidationIssue("warning", sid, tid, "t", f"{apath}.keyframes[{k_idx}].t", kt, f"Keyframe t={kt} nằm ngoài thời lượng cảnh [0, {dur:.2f}].", "Điều chỉnh t nằm trong [0, duration]."))

    from v7.validator import run_smart_validation
    run_smart_validation(data, rep, ValidationIssue)
    from v8.validator import run_v8_validation
    run_v8_validation(data, rep, ValidationIssue)
    from v8.visual_validator import run_v82_visual_validation
    from v9.validator_v9 import run_v9_spatial_validation
    run_v82_visual_validation(data, rep, ValidationIssue)
    run_v9_spatial_validation(data, rep, ValidationIssue)

    raw_sub = {**(data.get("subtitle_style") or {}), **(data.get("subtitle_settings") or {})}
    if bool(raw_sub.get("enabled", False)) and bool(raw_sub.get("burn_in", True)):
        import subtitles as _sub_mod
        has_cues = bool(_sub_mod.load_subtitle_cues(data))
        has_scene_txt = any(
            isinstance(sc, dict) and (str(sc.get("subtitle") or "").strip() or str(sc.get("narration") or "").strip())
            for sc in scenes
        )
        if not has_cues and not has_scene_txt:
            rep.warnings.append(
                ValidationIssue(
                    "warning", None, None, "subtitle.empty_data", "$.subtitle_settings",
                    raw_sub, "Phụ đề đang bật nhưng chưa có dữ liệu subtitles/SRT/timeline_data — video xuất ra sẽ không có phụ đề.",
                    "Import SRT/timeline.json hoặc thêm trường subtitles / scene.subtitle."
                )
            )
    # V9.13: Kiểm tra bố trí nội thất (chồng lấn ghế/tủ TV, cửa lơ lửng)
    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id") or "")
        objs = [o for o in (sc.get("objects") or []) if isinstance(o, dict) and o.get("prop_kind")]
        for i, a in enumerate(objs):
            ak = str(a.get("prop_kind", ""))
            ax = float(a.get("x", 0.5))
            ay = float(a.get("y", 0.85))
            if ak == "vector_door" and ay < 0.78:
                rep.warnings.append(ValidationIssue("warning", sid, str(a.get("id")), "furniture.door_floor", "$.scenes[].objects[]", ay, "Cửa đang đặt cao hơn mặt sàn.", "Đặt y gần mặt sàn (0.85)."))
            for b in objs[i + 1:]:
                bk = str(b.get("prop_kind", ""))
                bx = float(b.get("x", 0.5))
                by = float(b.get("y", 0.85))
                if {ak, bk} == {"vector_chair", "vector_tv"} and abs(ax - bx) < 0.14 and abs(ay - by) < 0.06:
                    rep.warnings.append(ValidationIssue("warning", sid, str(a.get("id")), "furniture.overlap", "$.scenes[].objects[]", [ax, bx], "Ghế và tủ TV chồng lấn nhau.", "Tách tọa độ x của ghế và TV."))

    if str(data.get("style", "")).strip().lower() == "film" or any(
        isinstance(sc, dict) and str(sc.get("style", "")).strip().lower() == "film" for sc in scenes
    ):
        from v_film.cinematography import validate_180_degree_axis
        from v_film.continuity import check_film_continuity
        validate_180_degree_axis(scenes, rep, ValidationIssue)
        check_film_continuity(scenes, rep=rep, issue_cls=ValidationIssue)

    return rep


def export_v4_json_schema(out_path: Path | None = None) -> Path:
    """Xuất file schema_v4.json mô tả cấu trúc chuẩn V8 Cinematic Vector FX cho AI bên ngoài."""
    from v5.hands import SUPPORTED_HAND_POSES
    from v6.interaction import LAYER_ORDER, SUPPORTED_INTERACTIONS
    from v6.vector_props import VECTOR_PROP_DEFAULTS
    from v8.camera_parallax import CAMERA_MODES_V8
    from v8.environment_fx import ENVIRONMENT_EFFECT_TYPES
    from v8.lighting_shadow import LIGHT_TYPES, SHADOW_TYPES
    from v8.motion_graphics import MOTION_GRAPHIC_TYPES
    from v8.object_fx import OBJECT_EFFECT_TYPES
    from v8.post_processing import COLOR_PRESETS, POST_EFFECT_TYPES
    from v8.quality import QUALITY_PROFILES
    from v8.sfx_engine import SFX_TYPES
    from v8.transitions import TRANSITION_TYPES
    target = out_path or (config.BASE_DIR / "schema_v4.json")
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "TOOL_VIDEO_2D V8 Cinematic Vector FX Timeline Schema",
        "version": "8.0",
        "supported_render_modes": ["vector_only", "hybrid_vector"],
        "supported_vector_props": list(VECTOR_PROP_DEFAULTS.keys()),
        "supported_hand_poses": list(SUPPORTED_HAND_POSES),
        "supported_motion_path_types": ["straight", "polyline", "quadratic_bezier", "cubic_bezier", "svg_path"],
        "supported_interactions": list(SUPPORTED_INTERACTIONS),
        "supported_layers": list(LAYER_ORDER),
        "supported_object_types": list(SUPPORTED_OBJECT_TYPES),
        "supported_animation_properties": list(SUPPORTED_ANIM_PROPS),
        "supported_easings": list(SUPPORTED_EASINGS),
        "supported_poses": sorted(_get_v9_valid_poses()),
        "supported_expressions": list(VALID_EXPRESSIONS),
        "supported_templates": list(scene_builder.TEMPLATE_CATALOG.keys()),
        "supported_environment_fx": list(ENVIRONMENT_EFFECT_TYPES),
        "supported_lighting": list(LIGHT_TYPES),
        "supported_shadows": list(SHADOW_TYPES),
        "supported_post_processing": list(POST_EFFECT_TYPES),
        "supported_color_presets": list(COLOR_PRESETS.keys()),
        "supported_transitions": list(TRANSITION_TYPES),
        "supported_camera_modes": list(CAMERA_MODES_V8),
        "supported_motion_graphics": list(MOTION_GRAPHIC_TYPES),
        "supported_object_effects": list(OBJECT_EFFECT_TYPES),
        "supported_sfx": list(SFX_TYPES),
        "supported_quality_presets": list(QUALITY_PROFILES.keys()),
        "required": ["schema_version", "title", "scenes"],
    }
    target.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target

