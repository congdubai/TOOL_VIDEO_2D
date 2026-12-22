"""V8 JSON Schema & FX Validator (errors / warnings / suggestions)."""
from __future__ import annotations

from typing import Any

from v8.camera_parallax import CAMERA_MODES_V8
from v8.cues import resolve_cue_time
from v8.environment_fx import ENVIRONMENT_EFFECT_TYPES
from v8.lighting_shadow import LIGHT_TYPES, SHADOW_TYPES
from v8.motion_graphics import MOTION_GRAPHIC_TYPES
from v8.object_fx import OBJECT_EFFECT_TYPES
from v8.post_processing import COLOR_PRESETS
from v8.quality import QUALITY_PROFILES
from v8.sfx_engine import SFX_TYPES
from v8.transitions import TRANSITION_TYPES


def run_v8_validation(data: dict[str, Any], rep: Any, issue_cls: Any) -> None:
    """Validate toàn bộ nhóm trường V8 trong từng scene mà không chặn JSON V4/V5/V7 cũ."""
    qs_doc = data.get("quality_settings")
    if isinstance(qs_doc, dict) and qs_doc.get("preset"):
        p = str(qs_doc["preset"]).lower()
        if p not in QUALITY_PROFILES:
            rep.errors.append(issue_cls("error", None, None, "quality_settings.preset", "$.quality_settings.preset", p, f"Quality preset '{p}' không hợp lệ.", f"Dùng một trong: {', '.join(QUALITY_PROFILES)}"))

    tl_data = data.get("timeline_data") or data.get("_timeline_data")
    scenes = data.get("scenes", [])
    if not isinstance(scenes, list):
        return

    for s_idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id", f"scene_{s_idx + 1}"))
        spath = f"$.scenes[{s_idx}]"
        s_start = float(sc.get("start", 0.0))
        s_end = float(sc.get("end", 1.0))
        dur = max(0.01, s_end - s_start)

        target_ids: set[str] = set()
        for k in ("characters", "objects", "ai_props", "interactive_props"):
            for item in sc.get(k, []) if isinstance(sc.get(k), list) else []:
                if isinstance(item, dict) and item.get("id"):
                    target_ids.add(str(item["id"]))

        # 1. Environment effects
        for idx, ef in enumerate(sc.get("effects", []) if isinstance(sc.get("effects"), list) else []):
            if not isinstance(ef, dict):
                continue
            et = str(ef.get("type", "")).lower()
            if et not in ENVIRONMENT_EFFECT_TYPES:
                rep.errors.append(issue_cls("error", sid, None, "effects.type", f"{spath}.effects[{idx}].type", et, f"Effect type '{et}' không hợp lệ.", f"Chọn trong {len(ENVIRONMENT_EFFECT_TYPES)} effect hỗ trợ."))
            if float(ef.get("density", 1.0)) > 2.5:
                rep.warnings.append(issue_cls("warning", sid, None, "effects.density", f"{spath}.effects[{idx}].density", ef.get("density"), "Mật độ particle quá cao (>2.5), có thể làm giảm FPS render.", "Giảm density về 0.5–1.5."))
            if ef.get("target_id") and str(ef["target_id"]) not in target_ids:
                rep.warnings.append(issue_cls("warning", sid, str(ef["target_id"]), "effects.target_id", f"{spath}.effects[{idx}].target_id", ef["target_id"], f"Không tìm thấy target_id '{ef['target_id']}' trong scene.", "Kiểm tra lại id trong characters[] hoặc objects[]."))

        # 2. Lighting
        for idx, lg in enumerate(sc.get("lighting", []) if isinstance(sc.get("lighting"), list) else []):
            if not isinstance(lg, dict):
                continue
            lt = str(lg.get("type", "point_light")).lower()
            if lt not in LIGHT_TYPES:
                rep.errors.append(issue_cls("error", sid, None, "lighting.type", f"{spath}.lighting[{idx}].type", lt, f"Light type '{lt}' không hợp lệ.", "Dùng point_light, spot_light, window_light, screen_light..."))
            if lg.get("target_id") and str(lg["target_id"]) not in target_ids:
                rep.warnings.append(issue_cls("warning", sid, str(lg["target_id"]), "lighting.target_id", f"{spath}.lighting[{idx}].target_id", lg["target_id"], f"Không tìm thấy target_id '{lg['target_id']}' cho nguồn sáng.", "Kiểm tra lại id trong scene."))

        # 3. Shadows
        for idx, sh in enumerate(sc.get("shadows", []) if isinstance(sc.get("shadows"), list) else []):
            if not isinstance(sh, dict):
                continue
            st = str(sh.get("type", "contact_shadow")).lower()
            if st not in SHADOW_TYPES:
                rep.errors.append(issue_cls("error", sid, None, "shadows.type", f"{spath}.shadows[{idx}].type", st, f"Shadow type '{st}' không hợp lệ.", "Dùng contact_shadow, soft_shadow, long_shadow..."))

        # 4. Post-processing
        pp = sc.get("post_processing")
        if isinstance(pp, dict):
            raw_pr = pp.get("preset") or pp.get("color_grade") or pp.get("style")
            if raw_pr:
                pr = str(raw_pr).lower()
                if pr not in COLOR_PRESETS:
                    rep.warnings.append(issue_cls("warning", sid, None, "post_processing.preset", f"{spath}.post_processing.preset", pr, f"Preset màu '{pr}' không nằm trong danh sách chuẩn.", f"Chọn một trong: {', '.join(COLOR_PRESETS)}"))

        # 5. Transitions
        tr = sc.get("transition")
        if tr:
            tt = str(tr.get("type", "cut") if isinstance(tr, dict) else tr).lower()
            if tt not in TRANSITION_TYPES:
                rep.warnings.append(issue_cls("warning", sid, None, "transition", f"{spath}.transition", tt, f"Transition '{tt}' chưa có trong chuẩn V8; fallback crossfade.", "Dùng một trong 24 transition chuẩn V8."))
        tdur = float((tr.get("duration") if isinstance(tr, dict) and tr.get("duration") is not None else sc.get("transition_duration", 0.0)) or 0.0)
        if tdur > dur:
            rep.warnings.append(issue_cls("warning", sid, None, "transition_duration", f"{spath}.transition_duration", tdur, "Transition duration dài hơn thời lượng scene, có nguy cơ lệch cảm nhận nhịp.", "Đặt transition_duration <= 0.5 * scene duration."))

        # 6. Camera effects
        cam = sc.get("camera_effects") or sc.get("camera")
        if isinstance(cam, dict) and cam.get("mode"):
            cm = str(cam["mode"]).lower()
            if cm != "static" and cm not in CAMERA_MODES_V8:
                rep.warnings.append(issue_cls("warning", sid, None, "camera.mode", f"{spath}.camera.mode", cm, f"Camera mode '{cm}' không chuẩn V8.", "Dùng slow_zoom_in, pan, dolly_in, follow_target..."))

        # 7. Motion Graphics
        for idx, mg in enumerate(sc.get("motion_graphics", []) if isinstance(sc.get("motion_graphics"), list) else []):
            if not isinstance(mg, dict):
                continue
            mt = str(mg.get("type", "pop_label")).lower()
            if mt not in MOTION_GRAPHIC_TYPES:
                rep.errors.append(issue_cls("error", sid, None, "motion_graphics.type", f"{spath}.motion_graphics[{idx}].type", mt, f"Motion graphic '{mt}' không hợp lệ.", f"Chọn trong {len(MOTION_GRAPHIC_TYPES)} motion graphics chuẩn V8."))
            if float(mg.get("start_t", 0.0)) > dur:
                rep.warnings.append(issue_cls("warning", sid, None, "motion_graphics.start_t", f"{spath}.motion_graphics[{idx}].start_t", mg.get("start_t"), "Keyframe/start_t vượt quá thời lượng scene.", f"Đặt trong [0, {dur:.2f}]."))

        # 8. Object animation effects
        for idx, obj in enumerate(sc.get("objects", []) if isinstance(sc.get("objects"), list) else []):
            if not isinstance(obj, dict):
                continue
            for eidx, oef in enumerate(obj.get("object_effects", []) if isinstance(obj.get("object_effects"), list) else []):
                if isinstance(oef, dict):
                    oet = str(oef.get("type", "")).lower()
                    if oet not in OBJECT_EFFECT_TYPES:
                        rep.errors.append(issue_cls("error", sid, str(obj.get("id", idx)), "object_effects.type", f"{spath}.objects[{idx}].object_effects[{eidx}].type", oet, f"Object effect '{oet}' không hợp lệ.", "Chọn trong 33 object effects V8."))

        # 9. Audio SFX
        for idx, ae in enumerate(sc.get("audio_effects", []) if isinstance(sc.get("audio_effects"), list) else []):
            if isinstance(ae, dict):
                st = str(ae.get("sfx", ae.get("type", ""))).lower()
                if st not in SFX_TYPES:
                    rep.errors.append(issue_cls("error", sid, None, "audio_effects.sfx", f"{spath}.audio_effects[{idx}].sfx", st, f"SFX '{st}' không hợp lệ.", f"Chọn trong {len(SFX_TYPES)} SFX hỗ trợ."))

        # 10. Animation cues
        for idx, cue in enumerate(sc.get("animation_cues", []) if isinstance(sc.get("animation_cues"), list) else []):
            if isinstance(cue, dict):
                _, wmsg = resolve_cue_time(cue, s_start, dur, tl_data)
                if wmsg:
                    rep.warnings.append(issue_cls("warning", sid, None, "animation_cues.at", f"{spath}.animation_cues[{idx}].at", cue.get("at"), wmsg, "Kiểm tra sentence_id/word cue khớp timeline.json."))

