"""Trình chạy V4: validate, dựng storyboard, render frame theo timestamp và xuất MP4 không âm thanh."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import animator
import config
import renderer
import scene_builder
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import ValidationReport, validate_v4_document


def _infer_excluded_bg_props(sc: dict[str, Any], template: str) -> list[str]:
    """Loại bỏ nội thất mặc định trùng lặp khi scene đã khai báo objects/vector_props tương ứng."""
    bg = sc.get("background")
    if not isinstance(bg, dict) or bg.get("keep_default_furniture") or bg.get("props") is not None:
        return []

    objs = [
        o for lst_k in ("objects", "ai_props", "interactive_props")
        for o in (sc.get(lst_k) or [])
        if isinstance(o, dict)
    ]
    if not objs:
        return []

    tokens = " ".join(
        f"{o.get('prop_kind', '')} {o.get('asset_id', '')} {o.get('id', '')}".lower()
        for o in objs
    )
    excluded: set[str] = set()
    if "bed" in tokens and "bedside" not in tokens:
        excluded.update({"bed"})
        if template == "bedroom":
            excluded.update({"desk", "desk_lamp", "laptop"})
    if "desk" in tokens or "laptop" in tokens:
        excluded.update({"desk", "office_chair", "school_desk", "desk_lamp", "laptop", "monitor", "coffee_mug"})
        if template == "bedroom":
            excluded.update({"bed"})
    if "sofa" in tokens or "couch" in tokens:
        excluded.update({"sofa", "coffee_table", "pizza_box", "coffee_mug"})
    if "table" in tokens:
        excluded.update({"cafe_table", "coffee_table", "chair", "coffee_mug", "soda_can", "laptop"})
    if "chair" in tokens:
        excluded.update({"chair", "office_chair"})
        if template == "classroom":
            excluded.update({"school_desk", "book"})
    if "tv" in tokens:
        excluded.update({"tv_stand"})
    return sorted(excluded)


def _build_v4_backgrounds(v4_doc: dict[str, Any], out_w: int, out_h: int, regen: bool = False) -> dict[int, scene_builder.SceneBuildResult | None]:
    results: dict[int, scene_builder.SceneBuildResult | None] = {}
    for idx, sc in enumerate(v4_doc.get("scenes", [])):
        eff_sc = sc
        if isinstance(sc, dict) and sc.get("set_id"):
            from v_film.sets import expand_film_set
            eff_sc = expand_film_set(sc)
        bg = eff_sc.get("background") if isinstance(eff_sc, dict) else None
        if isinstance(bg, dict) and bg.get("template") and str(eff_sc.get("space", "2d")).strip().lower() != "3d":
            ex_props = set(_infer_excluded_bg_props(eff_sc, str(bg["template"])))
            if isinstance(bg.get("exclude_props"), list):
                ex_props.update(str(p) for p in bg["exclude_props"])
            ex_list = sorted(ex_props)
            results[idx] = scene_builder.build_scene(
                template=bg["template"],
                width=out_w,
                height=out_h,
                palette=bg.get("palette"),
                time_of_day=bg.get("time_of_day", "day"),
                weather=bg.get("weather", "clear"),
                mood=bg.get("mood", "warm"),
                props=bg.get("props"),
                exclude_props=ex_list or None,
                seed=int(bg.get("seed", 0)),
                regen=regen,
            )
        else:
            results[idx] = None
    return results


def generate_v4_frames(
    v4_doc: dict[str, Any],
    *,
    preview_seconds: float | None = None,
    only_scene: int | None = None,
    regen: bool = False,
) -> tuple[Any, Iterator[tuple[int, np.ndarray]], int]:
    """Sinh tuần tự từng frame RGB của timeline V4 để stream vào FFmpeg."""
    res_str = str(v4_doc.get("resolution", config.DEFAULT_RESOLUTION))
    out_w, out_h = (int(x) for x in res_str.lower().split("x"))
    fps = int(v4_doc.get("fps", config.DEFAULT_FPS))
    seed = int(v4_doc.get("seed", config.DEFAULT_SEED))
    scenes = v4_doc["scenes"]

    if only_scene is not None:
        scenes_to_run = [(only_scene - 1, scenes[only_scene - 1])]
        total_dur = float(scenes[only_scene - 1]["end"]) - float(scenes[only_scene - 1]["start"])
    else:
        scenes_to_run = list(enumerate(scenes))
        total_dur = float(scenes[-1]["end"])

    if preview_seconds is not None:
        total_dur = min(total_dur, preview_seconds)
    total_frames = max(1, int(round(total_dur * fps)))

    bg_map = _build_v4_backgrounds(v4_doc, out_w, out_h, regen=regen)
    tl_proxy = SimpleNamespace(
        title=str(v4_doc.get("title", "video_v4")),
        width=out_w,
        height=out_h,
        fps=fps,
        scenes=scenes,
    )

    def _iter() -> Iterator[tuple[int, np.ndarray]]:
        rng = np.random.default_rng(seed)
        prev_last: np.ndarray | None = None
        rendered = 0
        for s_idx, sc in scenes_to_run:
            if rendered >= total_frames:
                break
            s_start = float(sc["start"])
            s_end = float(sc["end"])
            s_frames = max(1, int(round(s_end * fps)) - int(round(s_start * fps)))
            trans = sc.get("transition", "cut")
            trans_name = str(trans.get("type", "cut") if isinstance(trans, dict) else trans)
            trans_dur = float((trans.get("duration") if isinstance(trans, dict) and trans.get("duration") is not None else sc.get("transition_duration", config.DEFAULT_TRANSITION_DURATION)) or config.DEFAULT_TRANSITION_DURATION)
            trans_frames = int(round(trans_dur * fps)) if trans_name != "cut" else 0
            last_f: np.ndarray | None = None

            for li in range(s_frames):
                if rendered >= total_frames:
                    break
                u = li / max(1, s_frames - 1)
                local_t = li / fps
                global_t = s_start + local_t
                frame = render_v4_scene_frame(
                    v4_doc, sc, bg_map[s_idx], out_w, out_h, local_t, global_t, u, rng
                )
                if trans_frames > 0 and li < trans_frames:
                    from v8.transitions import apply_v8_transition
                    frame = apply_v8_transition(prev_last, frame, trans, (li + 1) / trans_frames)
                last_f = frame
                rendered += 1
                yield s_idx, frame
            prev_last = last_f

    return tl_proxy, _iter(), total_frames


def render_v4_storyboard(v4_doc: dict[str, Any], out_path: Path | None = None) -> Path:
    """Xuất storyboard.png cho JSON V4."""
    target = out_path or (config.OUTPUT_DIR / "storyboard.png")
    res_str = str(v4_doc.get("resolution", config.DEFAULT_RESOLUTION))
    out_w, out_h = (int(x) for x in res_str.lower().split("x"))
    scenes = v4_doc["scenes"]
    bg_map = _build_v4_backgrounds(v4_doc, out_w, out_h)
    rng = np.random.default_rng(int(v4_doc.get("seed", config.DEFAULT_SEED)))

    cols = 2 if len(scenes) > 1 else 1
    rows = (len(scenes) + cols - 1) // cols
    cell_w, cell_h, pad = 640, 360, 16
    sheet = Image.new("RGB", (cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad), (22, 24, 30))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for idx, sc in enumerate(scenes):
        dur = float(sc["end"]) - float(sc["start"])
        frame = render_v4_scene_frame(
            v4_doc, sc, bg_map[idx], out_w, out_h, dur * 0.5, float(sc["start"]) + dur * 0.5, 0.5, rng
        )
        thumb = Image.fromarray(frame, mode="RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        r, c = idx // cols, idx % cols
        x, y = pad + c * (cell_w + pad), pad + r * (cell_h + pad)
        sheet.paste(thumb, (x, y))
        draw.rectangle([(x + 8, y + 8), (x + 340, y + 32)], fill=(15, 18, 24))
        draw.text((x + 14, y + 14), f"Canh {idx + 1} ({sc['start']:.1f}s-{sc['end']:.1f}s) | V4", fill=(255, 255, 255), font=font)

    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target, format="PNG")
    return target


def _resolve_audio_path(raw_audio: str | None, json_path: Path | None = None) -> str | None:
    if not raw_audio:
        return None
    p = Path(raw_audio)
    if p.is_absolute():
        return str(p)
    if json_path is not None:
        cand = (json_path.parent / p).resolve()
        if cand.exists():
            return str(cand)
    return str((config.BASE_DIR / p).resolve())


def run_v4_pipeline(
    json_path: Path,
    *,
    validate_only: bool = False,
    storyboard: bool = False,
    preview_seconds: float | None = None,
    only_scene: int | None = None,
    regen: bool = False,
    quality: str | None = None,
    bitrate: str | None = None,
    audio_override: str | None = None,
) -> tuple[int, ValidationReport]:
    """Chạy toàn bộ luồng V4: validate -> storyboard hoặc render MP4 không âm thanh."""
    v4_doc = json.loads(json_path.read_text(encoding="utf-8"))
    v4_doc["_base_dir"] = str(json_path.parent)
    report = validate_v4_document(v4_doc)
    for w in report.warnings:
        print(w.format_line())
    if not report.ok:
        for e in report.errors:
            print(e.format_line())
        return 1, report

    if validate_only:
        print(f"[HỢP LỆ] File JSON V4 '{json_path.name}' đạt chuẩn ({len(v4_doc['scenes'])} cảnh).")
        return 0, report

    if storyboard:
        sb = render_v4_storyboard(v4_doc)
        print(f"[HOÀN TẤT] Đã xuất storyboard V4 tại: {sb}")
        return 0, report

    tl_proxy, frames_iter, total_frames = generate_v4_frames(
        v4_doc, preview_seconds=preview_seconds, only_scene=only_scene, regen=regen
    )
    rs = v4_doc.get("render_settings", {})
    eff_quality = quality or str(rs.get("quality", "standard"))
    eff_bitrate = bitrate or rs.get("bitrate")
    eff_audio = _resolve_audio_path(audio_override or v4_doc.get("audio"), json_path=json_path)
    from v_film.dialogue import mix_project_audio
    eff_audio = mix_project_audio(v4_doc, base_audio_path=eff_audio, base_dir=json_path.parent)
    out_file = renderer.render_video(
        timeline=tl_proxy,
        frames=frames_iter,
        total_frames=total_frames,
        audio_path=eff_audio,
        quality=eff_quality,
        bitrate=eff_bitrate,
    )
    sub_cfg = v4_doc.get("subtitle_settings", {})
    if sub_cfg.get("export_srt", True):
        import subtitles as _sub_lib
        cues = _sub_lib.load_subtitle_cues(v4_doc, base_dir=json_path.parent)
        if not cues:
            from v_film.dialogue import extract_dialogue_subtitle_cues
            cues = extract_dialogue_subtitle_cues(v4_doc, base_dir=json_path.parent)
        if not cues:
            cues = [
                {"start": float(sc["start"]), "end": float(sc["end"]), "text": str(sc["subtitle"])}
                for sc in v4_doc.get("scenes", [])
                if sc.get("subtitle")
            ]
        if cues:
            srt_out = out_file.with_suffix(".srt")
            _sub_lib.export_srt_from_cues(cues, srt_out)
            print(f"[PHỤ ĐỀ] Đã xuất SRT: {srt_out}")
    print(f"[HOÀN TẤT] Đã xuất video ({'có âm thanh' if eff_audio else 'không âm thanh'}): {out_file}")
    return 0, report


def export_ai_review_pack(
    v4_doc: dict[str, Any],
    *,
    out_zip_path: Path | None = None,
    render_report: dict[str, Any] | None = None,
    render_log: str = "",
) -> Path:
    """Xuất gói kiểm tra AI Review Pack (ZIP) sau khi render: contact_sheet, frames/, project.json, timeline/srt/words, report."""
    import tempfile
    import zipfile
    import subtitles as _sub_lib

    title = str(v4_doc.get("title", "video_v4")).strip() or "video_v4"
    safe_title = "".join(c if c.isalnum() or c in "-_" else "_" for c in title)[:48]
    zip_path = out_zip_path or (config.OUTPUT_DIR / f"ai_review_pack_{safe_title}.zip")
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    res_str = str(v4_doc.get("resolution", config.DEFAULT_RESOLUTION))
    out_w, out_h = (int(x) for x in res_str.lower().split("x"))
    preview_w, preview_h = min(960, out_w), min(540, out_h)
    scenes = v4_doc.get("scenes", [])
    bg_map = _build_v4_backgrounds(v4_doc, preview_w, preview_h, regen=False)
    clean_doc = {**v4_doc, "debug_perf_overlay": False, "debug_depth_overlay": False}
    rep = validate_v4_document(v4_doc)

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        frames_dir = tmp / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        rng = np.random.default_rng(int(v4_doc.get("seed", config.DEFAULT_SEED)))

        for s_idx, sc in enumerate(scenes):
            sid = str(sc.get("id", f"s{s_idx + 1:02d}"))
            s0 = float(sc.get("start", 0.0))
            s1 = float(sc.get("end", s0 + 1.0))
            dur = max(0.05, s1 - s0)
            for tag_n, u_val in (("start", 0.02), ("mid", 0.50), ("end", 0.96)):
                lt = dur * u_val
                fr = render_v4_scene_frame(clean_doc, sc, bg_map.get(s_idx), preview_w, preview_h, lt, s0 + lt, u_val, rng)
                Image.fromarray(fr).save(frames_dir / f"{s_idx + 1:02d}_{sid}_{tag_n}.png")

        cs_path = render_v4_storyboard(v4_doc, out_path=tmp / "contact_sheet.jpg")
        (tmp / "project.json").write_text(json.dumps(v4_doc, indent=2, ensure_ascii=False), encoding="utf-8")

        tl_data = v4_doc.get("timeline_data") or v4_doc.get("_timeline_data")
        if tl_data is not None:
            (tmp / "timeline.json").write_text(json.dumps(tl_data, indent=2, ensure_ascii=False), encoding="utf-8")

        cues = _sub_lib.load_subtitle_cues(v4_doc)
        if cues:
            _sub_lib.export_srt_from_cues(cues, tmp / "subtitles.srt")
            if any(isinstance(c, dict) and c.get("words") for c in cues):
                (tmp / "words.json").write_text(json.dumps(cues, indent=2, ensure_ascii=False), encoding="utf-8")

        rep_payload = {
            "title": title,
            "resolution": res_str,
            "fps": int(v4_doc.get("fps", config.DEFAULT_FPS)),
            "scene_count": len(scenes),
            "validator": {
                "ok": rep.ok,
                "errors": [e.format_line() for e in rep.errors],
                "warnings": [w.format_line() for w in rep.warnings],
            },
            **(render_report or {}),
        }
        (tmp / "render_report.json").write_text(json.dumps(rep_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        (tmp / "render_log.txt").write_text(render_log or f"AI Review Pack generated for {title} ({len(scenes)} scenes).\n", encoding="utf-8")

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(tmp.rglob("*")):
                if item.is_file():
                    zf.write(item, arcname=item.relative_to(tmp).as_posix())
    return zip_path


