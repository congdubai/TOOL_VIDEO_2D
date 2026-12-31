"""Validator for Film-style scenes ('style': 'film')."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from v_film.acting import SUPPORTED_FILM_GESTURES
from v_film.cinematography import SUPPORTED_FILM_SHOTS
from v_film.compatibility import check_film_effect_compatibility
from v_film.dialogue import resolve_dialogue_audio_path
from v_film.graphics_25d import ALLOWED_FILM_GRAPHIC_KEYS, SUPPORTED_FILM_GRAPHICS
from v_film.action_chain import SUPPORTED_CHAIN_BEATS
from v_film.interactions import SUPPORTED_FILM_INTERACTIONS
from v_film.sets import SUPPORTED_FILM_SETS, get_set_spots


def validate_film_scene(
    scene: dict[str, Any],
    spath: str,
    sid: str,
    rep: Any,
    issue_cls: Any,
    valid_exprs: set[str],
    base_dir: Path | None = None,
) -> None:
    """Validate set_id, spots, shot, dialogue[], actions[], speaker references, audio paths, emotions, and 2D/3D effect compatibility."""
    check_film_effect_compatibility(scene, spath, sid, rep, issue_cls)
    raw_set_id = scene.get("set_id")
    valid_spots: dict[str, Any] = {}
    space_val = str(scene.get("space", "2d")).strip().lower()
    if raw_set_id is not None:
        set_id_s = str(raw_set_id).strip().lower()
        if set_id_s not in SUPPORTED_FILM_SETS:
            rep.errors.append(issue_cls(
                "error", sid, None, "set_id", f"{spath}.set_id", raw_set_id,
                f"Bối cảnh tái sử dụng set_id='{raw_set_id}' chưa hỗ trợ.",
                f"Chọn trong: {', '.join(SUPPORTED_FILM_SETS)}.",
            ))
        else:
            valid_spots = get_set_spots(set_id_s, space=space_val)
    c25_raw = scene.get("cinematic_25d")
    if c25_raw is not None:
        if isinstance(c25_raw, dict):
            _allowed_c25 = {"bg_blur", "bg_veil", "bg_veil_color", "rim_color", "rim_strength", "shadow_strength", "light_dir", "time_of_day"}
            for _ck in c25_raw:
                if _ck not in _allowed_c25:
                    rep.errors.append(issue_cls(
                        "error", sid, None, f"cinematic_25d.{_ck}", f"{spath}.cinematic_25d.{_ck}", c25_raw[_ck],
                        f"Trường lạ '{_ck}' trong cinematic_25d.",
                        f"Chỉ dùng: {', '.join(sorted(_allowed_c25))}.",
                    ))
        elif not isinstance(c25_raw, bool):
            rep.errors.append(issue_cls(
                "error", sid, None, "cinematic_25d", f"{spath}.cinematic_25d", type(c25_raw).__name__,
                "'cinematic_25d' phải là bool hoặc object cấu hình 2.5D.",
                "Dùng {bg_blur, rim_color, rim_strength, shadow_strength, light_dir}.",
            ))
    shot = scene.get("shot")
    if shot is not None:
        if isinstance(shot, str):
            st_s = shot.strip().lower()
            if st_s not in SUPPORTED_FILM_SHOTS:
                rep.errors.append(issue_cls(
                    "error", sid, None, "shot", f"{spath}.shot", shot,
                    f"Loại cú máy '{shot}' chưa hỗ trợ.",
                    f"Chọn trong: {', '.join(SUPPORTED_FILM_SHOTS)}.",
                ))
        elif isinstance(shot, dict):
            st_s = str(shot.get("type", "wide")).strip().lower()
            if st_s not in SUPPORTED_FILM_SHOTS:
                rep.errors.append(issue_cls(
                    "error", sid, None, "shot.type", f"{spath}.shot.type", st_s,
                    f"Loại cú máy '{st_s}' chưa hỗ trợ.",
                    f"Chọn trong: {', '.join(SUPPORTED_FILM_SHOTS)}.",
                ))
        else:
            rep.errors.append(issue_cls(
                "error", sid, None, "shot", f"{spath}.shot", type(shot).__name__,
                "'shot' phải là chuỗi hoặc object {type, target, ...}.",
                "Ví dụ: {\"type\": \"close_up\", \"target\": \"main_character\"}.",
            ))
    chars = scene.get("characters") or []
    char_ids: set[str] = set()
    s_dur_v = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
    for c_idx, ch in enumerate(chars):
        if isinstance(ch, dict):
            cid = str(ch.get("instance_id") or ch.get("id") or "").strip()
            if cid:
                char_ids.add(cid)
            sp_val = ch.get("spot")
            if sp_val is not None:
                if raw_set_id is None:
                    rep.errors.append(issue_cls(
                        "error", sid, cid or None, "spot", f"{spath}.characters[{c_idx}].spot", sp_val,
                        f"Dùng spot='{sp_val}' nhưng cảnh chưa khai báo 'set_id'.",
                        f"Thêm 'set_id' vào cảnh (chọn trong: {', '.join(SUPPORTED_FILM_SETS)}).",
                    ))
                elif valid_spots and str(sp_val).strip().lower() not in valid_spots:
                    rep.errors.append(issue_cls(
                        "error", sid, cid or None, "spot", f"{spath}.characters[{c_idx}].spot", sp_val,
                        f"Vị trí spot='{sp_val}' không có trong bối cảnh set_id='{raw_set_id}'.",
                        f"Chọn trong: {', '.join(sorted(valid_spots.keys()))}.",
                    ))
            acts = ch.get("actions")
            if isinstance(acts, list):
                for a_idx, act in enumerate(acts):
                    apath = f"{spath}.characters[{c_idx}].actions[{a_idx}]"
                    if not isinstance(act, dict):
                        continue
                    at = act.get("t", act.get("start"))
                    if not isinstance(at, (int, float)) or float(at) < 0.0 or float(at) > s_dur_v:
                        rep.errors.append(issue_cls(
                            "error", sid, cid or None, "actions.t", f"{apath}.t", at,
                            f"Mốc thời gian hành động 't' ({at}) nằm ngoài [0, {s_dur_v:.2f}].",
                            "Đặt 't' là số giây tính từ đầu cảnh.",
                        ))
                    gest = act.get("gesture")
                    if gest is not None and str(gest).strip().lower() not in SUPPORTED_FILM_GESTURES:
                        rep.errors.append(issue_cls(
                            "error", sid, cid or None, "actions.gesture", f"{apath}.gesture", gest,
                            f"Cử chỉ diễn xuất '{gest}' chưa hỗ trợ.",
                            f"Chọn trong: {', '.join(SUPPORTED_FILM_GESTURES)}.",
                        ))
                    a_emo = act.get("expression")
                    if a_emo is not None and str(a_emo).strip().lower() not in valid_exprs:
                        rep.errors.append(issue_cls(
                            "error", sid, cid or None, "actions.expression", f"{apath}.expression", a_emo,
                            f"Biểu cảm trong actions[] '{a_emo}' chưa hỗ trợ.",
                            f"Chọn trong: {', '.join(sorted(valid_exprs))}.",
                        ))

    # Bước 4: film_graphics[] strict validation (rejects unknown graphic types & unknown fields)
    fg_list = scene.get("film_graphics")
    if fg_list is not None:
        if not isinstance(fg_list, list):
            rep.errors.append(issue_cls(
                "error", sid, None, "film_graphics", f"{spath}.film_graphics", type(fg_list).__name__,
                "'film_graphics' phải là danh sách.",
                f"Dùng mảng các đối tượng loại: {', '.join(SUPPORTED_FILM_GRAPHICS)}.",
            ))
        else:
            for g_idx, g_item in enumerate(fg_list):
                gpath = f"{spath}.film_graphics[{g_idx}]"
                if not isinstance(g_item, dict):
                    continue
                gtype = str(g_item.get("type", "")).strip().lower()
                if gtype not in SUPPORTED_FILM_GRAPHICS:
                    rep.errors.append(issue_cls(
                        "error", sid, None, "film_graphics.type", f"{gpath}.type", g_item.get("type"),
                        f"Loại đồ họa film_graphics '{g_item.get('type')}' chưa hỗ trợ.",
                        f"Chọn trong: {', '.join(SUPPORTED_FILM_GRAPHICS)}.",
                    ))
                    continue
                allowed_k = ALLOWED_FILM_GRAPHIC_KEYS.get(gtype, set())
                for gk in g_item:
                    if gk not in allowed_k:
                        rep.errors.append(issue_cls(
                            "error", sid, None, f"film_graphics.{gk}", f"{gpath}.{gk}", g_item[gk],
                            f"Trường lạ '{gk}' trong film_graphics ({gtype}).",
                            f"Chỉ dùng: {', '.join(sorted(allowed_k))}.",
                        ))

    # Bước 4: ambience validation
    amb_raw = scene.get("ambience")
    if amb_raw is not None:
        if isinstance(amb_raw, dict):
            for ak in amb_raw:
                if ak not in ("audio", "volume"):
                    rep.errors.append(issue_cls(
                        "error", sid, None, f"ambience.{ak}", f"{spath}.ambience.{ak}", amb_raw[ak],
                        f"Trường lạ '{ak}' trong ambience.",
                        "Chỉ dùng 'audio' và 'volume'.",
                    ))
        elif not isinstance(amb_raw, str):
            rep.errors.append(issue_cls(
                "error", sid, None, "ambience", f"{spath}.ambience", type(amb_raw).__name__,
                "'ambience' phải là đường dẫn chuỗi hoặc object {audio, volume}.",
                "Ví dụ: {\"audio\": \"ambience/street.wav\", \"volume\": 0.22}.",
            ))

    # GĐ6: interactions[] validation
    interactions = scene.get("interactions")
    if interactions is not None:
        if not isinstance(interactions, list):
            rep.errors.append(issue_cls(
                "error", sid, None, "interactions", f"{spath}.interactions", type(interactions).__name__,
                "'interactions' phải là danh sách.",
                "Dùng mảng [{type, ...}].",
            ))
        else:
            for i_idx, inter in enumerate(interactions):
                ipath = f"{spath}.interactions[{i_idx}]"
                if not isinstance(inter, dict):
                    continue
                itype = str(inter.get("type", "")).strip().lower()
                if itype not in SUPPORTED_FILM_INTERACTIONS:
                    rep.errors.append(issue_cls(
                        "error", sid, None, "interactions.type", f"{ipath}.type", inter.get("type"),
                        f"Loại tương tác GĐ6 '{inter.get('type')}' chưa hỗ trợ.",
                        f"Chọn trong: {', '.join(SUPPORTED_FILM_INTERACTIONS)}.",
                    ))
                it_val = inter.get("t", inter.get("start", 0.0))
                if not isinstance(it_val, (int, float)) or float(it_val) < 0.0 or float(it_val) > s_dur_v:
                    rep.errors.append(issue_cls(
                        "error", sid, None, "interactions.t", f"{ipath}.t", it_val,
                        f"Mốc thời gian tương tác 't' ({it_val}) nằm ngoài [0, {s_dur_v:.2f}].",
                        "Đặt 't' là số giây tính từ đầu cảnh.",
                    ))

    # V2: action_chains[] validation
    chains = scene.get("action_chains")
    if chains is not None:
        if not isinstance(chains, list):
            rep.errors.append(issue_cls(
                "error", sid, None, "action_chains", f"{spath}.action_chains", type(chains).__name__,
                "'action_chains' phải là danh sách chuỗi hành động.",
                "Dùng mảng [{character, object, table, t, steps: [{beat, duration, ...}]}].",
            ))
        else:
            for c_idx, chn in enumerate(chains):
                cpath = f"{spath}.action_chains[{c_idx}]"
                if not isinstance(chn, dict):
                    continue
                steps = chn.get("steps")
                if not isinstance(steps, list) or not steps:
                    rep.errors.append(issue_cls(
                        "error", sid, None, "action_chains.steps", f"{cpath}.steps", steps,
                        "Chuỗi hành động cần ít nhất 1 bước trong 'steps'.",
                        f"Các beat hỗ trợ: {', '.join(SUPPORTED_CHAIN_BEATS)}.",
                    ))
                    continue
                for s_idx, stp in enumerate(steps):
                    if not isinstance(stp, dict):
                        continue
                    b = str(stp.get("beat") or stp.get("type") or "").strip().lower()
                    if b not in SUPPORTED_CHAIN_BEATS:
                        rep.errors.append(issue_cls(
                            "error", sid, None, "action_chains.beat", f"{cpath}.steps[{s_idx}].beat", b,
                            f"Beat '{b}' chưa hỗ trợ trong action_chains.",
                            f"Chọn trong: {', '.join(SUPPORTED_CHAIN_BEATS)}.",
                        ))

    dialogue = scene.get("dialogue")
    if dialogue is None:
        return
    if not isinstance(dialogue, list):
        rep.errors.append(issue_cls(
            "error", sid, None, "dialogue", f"{spath}.dialogue", type(dialogue).__name__,
            "'dialogue' phải là danh sách các câu thoại.",
            "Đổi 'dialogue' thành mảng [{speaker, t, text, audio, emotion}].",
        ))
        return

    s_dur = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
    for d_idx, item in enumerate(dialogue):
        dpath = f"{spath}.dialogue[{d_idx}]"
        if not isinstance(item, dict):
            rep.errors.append(issue_cls(
                "error", sid, None, "dialogue", dpath, item,
                "Mỗi phần tử trong dialogue[] phải là object.",
                "Dùng định dạng {speaker, t, text, audio}.",
            ))
            continue

        speaker = str(item.get("speaker", "")).strip()
        if not speaker:
            rep.errors.append(issue_cls(
                "error", sid, None, "speaker", f"{dpath}.speaker", speaker,
                "Câu thoại thiếu 'speaker'.",
                "Ghi id nhân vật đang nói hoặc 'narrator'.",
            ))
        elif speaker.lower() != "narrator" and char_ids and speaker not in char_ids:
            rep.warnings.append(issue_cls(
                "warning", sid, speaker, "speaker", f"{dpath}.speaker", speaker,
                f"Người nói '{speaker}' chưa có trong characters[] của cảnh.",
                f"Thêm '{speaker}' vào characters[] hoặc dùng một trong: {', '.join(sorted(char_ids))}.",
            ))

        t_val = item.get("t", item.get("start"))
        if not isinstance(t_val, (int, float)) or float(t_val) < 0.0 or float(t_val) >= s_dur:
            rep.errors.append(issue_cls(
                "error", sid, speaker or None, "t", f"{dpath}.t", t_val,
                f"Mốc thời gian thoại 't' ({t_val}) phải nằm trong [0, {s_dur:.2f}).",
                "Đặt 't' là số giây tính từ đầu cảnh.",
            ))

        if not str(item.get("text", "")).strip():
            rep.warnings.append(issue_cls(
                "warning", sid, speaker or None, "text", f"{dpath}.text", item.get("text"),
                "Câu thoại chưa có nội dung 'text' (sẽ không hiện phụ đề).",
                "Thêm chuỗi 'text' cho câu thoại.",
            ))

        emo = item.get("emotion")
        if emo is not None and str(emo).strip().lower() not in valid_exprs:
            rep.errors.append(issue_cls(
                "error", sid, speaker or None, "emotion", f"{dpath}.emotion", emo,
                f"Biểu cảm thoại '{emo}' chưa hỗ trợ.",
                f"Chọn trong: {', '.join(sorted(valid_exprs))}.",
            ))

        raw_audio = item.get("audio")
        if raw_audio:
            resolved = resolve_dialogue_audio_path(str(raw_audio), base_dir=base_dir)
            if resolved is None:
                rep.warnings.append(issue_cls(
                    "warning", sid, speaker or None, "audio", f"{dpath}.audio", raw_audio,
                    f"Không tìm thấy file âm thanh thoại '{raw_audio}'.",
                    "Kiểm tra đường dẫn tương đối/tuyệt đối của file WAV/MP3.",
                ))

