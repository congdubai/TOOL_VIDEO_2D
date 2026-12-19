"""Backend API FastAPI cho giao diện React của TOOL_VIDEO_2D V3."""

from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, ValidationError

import animator
import character
import config
import props as props_lib
import renderer
import scene_builder
import style as style_lib
from timeline import SceneConfig, TimelineConfig, _format_pydantic_error, _normalize_scenes
from v4.runner import generate_v4_frames, render_v4_storyboard
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import is_v4_document, validate_v4_document
from voice_provider import get_voice_provider

app = FastAPI(title="TOOL_VIDEO_2D V3 Studio API", version="3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lưu trạng thái các job render chạy nền
_RENDER_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()

# Anchor hợp lệ gợi ý cho từng template trên UI
_TEMPLATE_ANCHORS: dict[str, dict[str, list[str]]] = {
    "office": {"seat": ["office_chair_1"], "stand": ["desk_front", "center", "left", "right"]},
    "living_room": {"seat": ["sofa_1", "sofa_2"], "stand": ["center", "left", "right"]},
    "bedroom": {"seat": ["bed_1"], "stand": ["left", "center", "right"]},
    "kitchen": {"seat": ["chair_1", "chair_2"], "stand": ["left", "center", "right"]},
    "cafe": {"seat": ["cafe_chair_1", "cafe_chair_2"], "stand": ["left", "center", "right"]},
    "street": {"seat": [], "stand": ["left", "center", "right"]},
    "park": {"seat": ["bench_1", "bench_2"], "stand": ["left", "center", "right"]},
    "classroom": {"seat": ["student_chair_1"], "stand": ["left", "center", "right"]},
    "rooftop": {"seat": ["bench_1", "bench_2"], "stand": ["left", "center", "right"]},
    "empty_void": {"seat": [], "stand": ["left", "center", "right"]},
}


class RenderRequest(BaseModel):
    timeline: dict[str, Any]
    preview_seconds: float | None = None
    regen: bool = False


class ScenePreviewRequest(BaseModel):
    scene: dict[str, Any]
    width: int = 1280
    height: int = 720


def _validate_timeline_dict(raw: dict[str, Any]) -> TimelineConfig:
    try:
        tl = TimelineConfig.model_validate(raw)
        _normalize_scenes(tl)
        return tl
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=_format_pydantic_error(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _build_scenes_for_timeline(tl: TimelineConfig, regen: bool = False) -> dict[int, scene_builder.SceneBuildResult]:
    results: dict[int, scene_builder.SceneBuildResult] = {}
    for idx, sc in enumerate(tl.scenes):
        bg = sc.background
        assert bg is not None
        results[idx] = scene_builder.build_scene(
            template=bg.template,
            width=tl.width,
            height=tl.height,
            palette=bg.palette,
            time_of_day=bg.time_of_day,
            weather=bg.weather,
            mood=bg.mood,
            props=bg.props,
            seed=bg.seed,
            regen=regen,
        )
    return results


@app.get("/api/catalog")
def api_catalog() -> dict[str, Any]:
    """Trả về toàn bộ danh mục template, prop, pose, biểu cảm, nhân vật và timeline mẫu."""
    chars = character.load_character_configs(force_reload=True)
    poses = sorted(
        {
            k
            for k in character.load_poses()
            if k not in ("walk_a", "walk_b", "run_a", "run_b", "jump_air", "jump_land")
        }
        | {"walking", "running", "jumping"}
    )
    st = style_lib.load_style(force_reload=True)
    example_path = config.BASE_DIR / "timeline.example.json"
    example_tl = json.loads(example_path.read_text(encoding="utf-8")) if example_path.exists() else {}

    return {
        "templates": [
            {
                "id": k,
                "description": v,
                "anchors": _TEMPLATE_ANCHORS.get(k, {"seat": [], "stand": ["left", "center", "right"]}),
            }
            for k, v in scene_builder.TEMPLATE_CATALOG.items()
        ],
        "palettes": list(st.palettes.keys()),
        "time_of_day": ["day", "evening", "night"],
        "weather": ["clear", "rain", "snow"],
        "mood": ["warm", "cool", "dim"],
        "poses": poses,
        "expressions": list(character._EXPRESSION_PARAMS.keys()),
        "held_props": ["phone", "coffee_mug", "pizza_slice", "book", "mic"],
        "cameras": ["static", "slow_zoom_in", "slow_zoom_out", "pan_left", "pan_right", "pan_up", "pan_down"],
        "transitions": ["cut", "fade", "crossfade", "slide_left", "slide_right"],
        "props": props_lib.list_props(),
        "characters": [
            {"id": cid, "name": cfg.get("name", cid), "tier": cfg.get("tier", "main")}
            for cid, cfg in chars.items()
        ],
        "example_timeline": example_tl,
    }


@app.post("/api/storyboard")
def api_storyboard(req: RenderRequest) -> dict[str, Any]:
    """Dựng storyboard.png cho toàn bộ timeline Vector (V3/V4/V5) hoặc Chibi gửi từ UI."""
    if detect_engine_from_json(req.timeline) == "chibi":
        eng = get_engine("chibi")
        eng.initialize(asset_manager=_ASSET_MANAGER)
        rep = eng.validate(req.timeline, asset_manager=_ASSET_MANAGER)
        if not rep.ok:
            raise HTTPException(status_code=400, detail=rep.summary_text())
        eng.load_project(req.timeline)
        eng.load_assets(_ASSET_MANAGER)
        out_path = eng.preview()
        return {"ok": True, "image_url": f"/output/{out_path.name}?t={int(time.time() * 1000)}"}
    if is_v4_document(req.timeline):
        rep = validate_v4_document(req.timeline)
        if not rep.ok:
            raise HTTPException(status_code=400, detail=rep.summary_text())
        out_path = render_v4_storyboard(req.timeline)
        return {"ok": True, "image_url": f"/output/{out_path.name}?t={int(time.time() * 1000)}"}

    tl = _validate_timeline_dict(req.timeline)
    try:
        scenes_res = _build_scenes_for_timeline(tl, regen=req.regen)
        out_path = animator.render_storyboard(tl, scenes_res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "image_url": f"/output/{out_path.name}?t={int(time.time() * 1000)}"}


@app.post("/api/scene-preview")
def api_scene_preview(req: ScenePreviewRequest) -> dict[str, Any]:
    """Dựng nhanh 1 frame xem thử cho cảnh đang chỉnh trên UI."""
    try:
        sc = SceneConfig.model_validate(req.scene)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=_format_pydantic_error(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    bg = sc.background
    assert bg is not None
    try:
        res = scene_builder.build_scene(
            template=bg.template,
            width=req.width,
            height=req.height,
            palette=bg.palette,
            time_of_day=bg.time_of_day,
            weather=bg.weather,
            mood=bg.mood,
            props=bg.props,
            seed=bg.seed,
        )
        mid_base = animator._compose_mid_base(res)
        small = np.asarray(mid_base.resize((64, 36)), dtype=np.float32)
        avg_rgb = (float(small[:, :, 0].mean()), float(small[:, :, 1].mean()), float(small[:, :, 2].mean()))
        rng = np.random.default_rng(42)
        frame = animator._render_scene_frame(
            res, mid_base, avg_rgb, sc, 0, sc.duration * 0.5, 0.5, req.width, req.height, rng, draft=True
        )
        out_path = config.OUTPUT_DIR / "ui_scene_preview.png"
        Image.fromarray(frame, mode="RGB").save(out_path, format="PNG")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"ok": True, "image_url": f"/output/{out_path.name}?t={int(time.time() * 1000)}"}


@app.get("/api/character-sheet/{char_id}")
def api_character_sheet(char_id: str) -> dict[str, Any]:
    try:
        out_path = character.render_character_sheet(char_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"ok": True, "image_url": f"/output/{out_path.name}?t={int(time.time() * 1000)}"}


@app.get("/api/pose-sheet/{char_id}")
def api_pose_sheet(char_id: str) -> dict[str, Any]:
    try:
        out_path = character.render_pose_sheet(char_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"ok": True, "image_url": f"/output/{out_path.name}?t={int(time.time() * 1000)}"}


@app.get("/api/scene-gallery")
def api_scene_gallery(regen: bool = False) -> dict[str, Any]:
    out_path = scene_builder.render_scene_gallery(regen=regen)
    return {"ok": True, "image_url": f"/output/{out_path.name}?t={int(time.time() * 1000)}"}


@app.post("/api/export-catalog")
def api_export_catalog() -> dict[str, Any]:
    cat_path = scene_builder.export_catalog()
    return {"ok": True, "path": str(cat_path), "content": cat_path.read_text(encoding="utf-8")}


@app.post("/api/upload-audio")
async def api_upload_audio(request: Request, filename: str = Query("voice.mp3")) -> dict[str, Any]:
    """Lưu file audio upload từ React UI vào assets/audio/."""
    safe_name = Path(filename).name or "voice.mp3"
    audio_dir = config.ASSETS_DIR / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    dest = audio_dir / safe_name
    data = await request.body()
    dest.write_bytes(data)
    rel = f"assets/audio/{safe_name}"
    return {"ok": True, "audio_path": rel}


@app.post("/api/render")
def api_start_render(req: RenderRequest) -> dict[str, Any]:
    """Khởi chạy job render MP4 chạy nền (hỗ trợ Vector V3/V4/V5 & Chibi) và trả về job_id."""
    if detect_engine_from_json(req.timeline) == "chibi":
        eng = get_engine("chibi")
        eng.initialize(asset_manager=_ASSET_MANAGER)
        rep = eng.validate(req.timeline, asset_manager=_ASSET_MANAGER)
        if not rep.ok:
            raise HTTPException(status_code=400, detail=rep.summary_text())
        eng.load_project(req.timeline)
        eng.load_assets(_ASSET_MANAGER)
        fps_c = int(req.timeline.get("project", {}).get("fps", 30))
        tot_dur = sum(float(sc.get("duration", 5.0)) for sc in req.timeline.get("scenes", []))
        if req.preview_seconds is not None:
            tot_dur = min(tot_dur, float(req.preview_seconds))
        total_frames = max(1, int(round(tot_dur * fps_c)))
        job_id = uuid.uuid4().hex[:10]
        with _JOBS_LOCK:
            _RENDER_JOBS[job_id] = {
                "job_id": job_id, "status": "running", "rendered_frames": 0,
                "total_frames": total_frames, "progress": 0.0, "video_url": None, "error": None,
            }

        def _chibi_worker() -> None:
            try:
                def _prog(done: int, tot: int) -> None:
                    if done % 5 == 0 or done == tot:
                        with _JOBS_LOCK:
                            _RENDER_JOBS[job_id]["rendered_frames"] = done
                            _RENDER_JOBS[job_id]["progress"] = round(min(100.0, done * 100.0 / max(1, tot)), 1)

                out_file = eng.export(preview_seconds=req.preview_seconds, progress_cb=_prog)
                with _JOBS_LOCK:
                    _RENDER_JOBS[job_id]["status"] = "done"
                    _RENDER_JOBS[job_id]["rendered_frames"] = total_frames
                    _RENDER_JOBS[job_id]["progress"] = 100.0
                    _RENDER_JOBS[job_id]["video_url"] = f"/output/{out_file.name}?t={int(time.time() * 1000)}"
            except Exception as exc:  # noqa: BLE001
                with _JOBS_LOCK:
                    _RENDER_JOBS[job_id]["status"] = "error"
                    _RENDER_JOBS[job_id]["error"] = str(exc)

        threading.Thread(target=_chibi_worker, daemon=True).start()
        return {"ok": True, "job_id": job_id, "total_frames": total_frames}

    if is_v4_document(req.timeline):
        rep = validate_v4_document(req.timeline)
        if not rep.ok:
            raise HTTPException(status_code=400, detail=rep.summary_text())
        raw_audio = req.timeline.get("audio")
        v4_audio: str | None = None
        if raw_audio:
            ap = Path(str(raw_audio))
            resolved_ap = ap if ap.is_absolute() else (config.BASE_DIR / ap).resolve()
            if not resolved_ap.exists():
                raise HTTPException(status_code=400, detail=f"Không tìm thấy file audio '{raw_audio}' tại {resolved_ap}")
            v4_audio = str(resolved_ap)
        tl_proxy, frames_iter, total_frames = generate_v4_frames(
            req.timeline, preview_seconds=req.preview_seconds, regen=req.regen
        )
        job_id = uuid.uuid4().hex[:10]
        with _JOBS_LOCK:
            _RENDER_JOBS[job_id] = {
                "job_id": job_id, "status": "running", "rendered_frames": 0,
                "total_frames": total_frames, "progress": 0.0, "video_url": None, "error": None,
            }

        def _v4_worker() -> None:
            try:
                def _tracked():
                    count = 0
                    for s_idx, fr in frames_iter:
                        count += 1
                        if count % 5 == 0 or count == total_frames:
                            with _JOBS_LOCK:
                                _RENDER_JOBS[job_id]["rendered_frames"] = count
                                _RENDER_JOBS[job_id]["progress"] = round(min(100.0, count * 100.0 / max(1, total_frames)), 1)
                        yield s_idx, fr

                final_audio = v4_audio
                try:
                    from v8.sfx_engine import render_scene_sfx_track
                    sfx_events: list[dict[str, Any]] = []
                    for sc in req.timeline.get("scenes", []):
                        s_start = float(sc.get("start", 0.0))
                        for ae in sc.get("audio_effects", []) or []:
                            if isinstance(ae, dict):
                                sfx_events.append({**ae, "start_t": s_start + float(ae.get("start_t", ae.get("t", 0.0)))})
                        tr = sc.get("transition")
                        if isinstance(tr, dict) and tr.get("sfx"):
                            sfx_events.append({"sfx": tr["sfx"], "start_t": s_start, "volume": float(tr.get("sfx_volume", 0.5))})
                        if sc.get("animation_cues"):
                            from v8.cues import compile_scene_cues
                            compiled_cues, _ = compile_scene_cues(sc, req.timeline.get("timeline_data") or req.timeline.get("_timeline_data"))
                            for cc in compiled_cues:
                                if cc.get("sfx"):
                                    sfx_events.append({"sfx": cc["sfx"], "start_t": s_start + float(cc["start_t"]), "volume": float(cc.get("sfx_volume", 0.55))})
                    if sfx_events:
                        tot_dur = max(0.5, float(tl_proxy.duration))
                        sfx_wav = config.OUTPUT_DIR / f"sfx_{job_id}.wav"
                        narr_p = Path(v4_audio) if v4_audio and Path(v4_audio).exists() else None
                        mix_wav = (config.OUTPUT_DIR / f"mixed_{job_id}.wav") if narr_p else None
                        render_scene_sfx_track(
                            sfx_events,
                            tot_dur,
                            sfx_wav,
                            narration_wav=narr_p,
                            mixed_out_wav=mix_wav,
                        )
                        if mix_wav and mix_wav.exists():
                            final_audio = str(mix_wav)
                        elif sfx_wav.exists():
                            final_audio = str(sfx_wav)
                except Exception as sfx_exc:
                    print(f"[V8 SFX] Không thể trộn SFX ({sfx_exc}), dùng audio gốc.")

                rs = req.timeline.get("render_settings", {})
                out_file = renderer.render_video(
                    timeline=tl_proxy,
                    frames=_tracked(),
                    total_frames=total_frames,
                    audio_path=final_audio,
                    quality=str(rs.get("quality", "standard")),
                    bitrate=rs.get("bitrate"),
                )
                with _JOBS_LOCK:
                    _RENDER_JOBS[job_id]["status"] = "done"
                    _RENDER_JOBS[job_id]["rendered_frames"] = total_frames
                    _RENDER_JOBS[job_id]["progress"] = 100.0
                    _RENDER_JOBS[job_id]["video_url"] = f"/output/{out_file.name}?t={int(time.time() * 1000)}"
            except Exception as exc:  # noqa: BLE001
                with _JOBS_LOCK:
                    _RENDER_JOBS[job_id]["status"] = "error"
                    _RENDER_JOBS[job_id]["error"] = str(exc)

        threading.Thread(target=_v4_worker, daemon=True).start()
        return {"ok": True, "job_id": job_id, "total_frames": total_frames}

    tl = _validate_timeline_dict(req.timeline)
    job_id = uuid.uuid4().hex[:10]
    total_frames = animator.count_total_frames(tl, preview_seconds=req.preview_seconds)

    with _JOBS_LOCK:
        _RENDER_JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "rendered_frames": 0,
            "total_frames": total_frames,
            "progress": 0.0,
            "video_url": None,
            "error": None,
        }

    def _worker() -> None:
        try:
            scenes_res = _build_scenes_for_timeline(tl, regen=req.regen)
            vp = get_voice_provider(tl, base_dir=config.BASE_DIR)
            audio_path = vp.get_audio(tl)

            def _tracked_frames():
                count = 0
                for scene_idx, frame in animator.generate_frames(
                    tl, scenes_res, preview_seconds=req.preview_seconds, audio_path=audio_path
                ):
                    count += 1
                    if count % 5 == 0 or count == total_frames:
                        with _JOBS_LOCK:
                            _RENDER_JOBS[job_id]["rendered_frames"] = count
                            _RENDER_JOBS[job_id]["progress"] = round(min(100.0, count * 100.0 / max(1, total_frames)), 1)
                    yield scene_idx, frame

            out_file = renderer.render_video(
                timeline=tl,
                frames=_tracked_frames(),
                total_frames=total_frames,
                audio_path=audio_path,
            )
            with _JOBS_LOCK:
                _RENDER_JOBS[job_id]["status"] = "done"
                _RENDER_JOBS[job_id]["rendered_frames"] = total_frames
                _RENDER_JOBS[job_id]["progress"] = 100.0
                _RENDER_JOBS[job_id]["video_url"] = f"/output/{out_file.name}?t={int(time.time() * 1000)}"
        except Exception as exc:  # noqa: BLE001
            with _JOBS_LOCK:
                _RENDER_JOBS[job_id]["status"] = "error"
                _RENDER_JOBS[job_id]["error"] = str(exc)

    threading.Thread(target=_worker, daemon=True).start()
    return {"ok": True, "job_id": job_id, "total_frames": total_frames}


@app.get("/api/render/{job_id}")
def api_render_status(job_id: str) -> dict[str, Any]:
    with _JOBS_LOCK:
        job = _RENDER_JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Không tìm thấy job render.")
        return dict(job)


from studio.asset_catalog import build_asset_catalog, export_asset_catalog_file
from studio.asset_manager import AssetManager
from studio.character_engine import list_character_manifests, load_character_manifest, save_character_manifest
from studio.cloud_library import CloudAssetLibrary
from studio.engine_base import detect_engine_from_json, get_engine, list_engines
import studio.chibi_engine  # noqa: F401
import studio.vector_engine  # noqa: F401
from studio.project_manager import list_projects, load_project, package_project_zip, save_project
from studio.storage_provider import create_storage_provider

_CLOUD_LIBRARY = CloudAssetLibrary()
_ASSET_MANAGER = AssetManager(cloud_library=_CLOUD_LIBRARY)

# Phục vụ file ảnh/video kết quả trong output/
app.mount("/output", StaticFiles(directory=str(config.OUTPUT_DIR)), name="output")
app.mount("/cache/thumbnails", StaticFiles(directory=str(_ASSET_MANAGER.thumb_dir)), name="thumbnails")
app.mount("/assets/library", StaticFiles(directory=str(_ASSET_MANAGER.library_dir)), name="asset_library")

# Tích hợp TOOL_VOICE_2D vào cùng server tại /voice
_VOICE_DIR = config.BASE_DIR / "TOOL_VOICE_2D"
if (_VOICE_DIR / "app.py").exists():
    import sys as _sys

    if str(_VOICE_DIR) not in _sys.path:
        _sys.path.insert(0, str(_VOICE_DIR))
    from app import app as voice_app  # type: ignore

    app.mount("/voice", voice_app)

@app.get("/api/engines")
def api_engines() -> dict[str, Any]:
    return {"engines": list_engines()}


@app.get("/api/assets")
def api_list_assets(category: str | None = None, q: str = "", tag: str | None = None) -> dict[str, Any]:
    return {
        "assets": _ASSET_MANAGER.list_assets(category=category, query=q, tag=tag),
        "duplicates": _ASSET_MANAGER.detect_duplicate_ids(),
        "missing": _ASSET_MANAGER.detect_missing_assets(),
    }


@app.post("/api/assets/upload")
async def api_upload_asset(
    request: Request,
    filename: str = Query("asset.png"),
    category: str = Query("props"),
    asset_id: str | None = Query(None),
    name: str | None = Query(None),
    tags: str = Query(""),
) -> dict[str, Any]:
    data = await request.body()
    if not data:
        raise HTTPException(status_code=400, detail="File rỗng.")
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    entry = _ASSET_MANAGER.import_bytes(filename, data, category=category, asset_id=asset_id, name=name, tags=tag_list)
    return {"ok": True, "asset": entry}


@app.post("/api/assets/{asset_id}/rename")
def api_rename_asset(asset_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        entry = _ASSET_MANAGER.rename_asset_id(asset_id, str(payload.get("new_id", "")))
        return {"ok": True, "asset": entry}
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/assets/{asset_id}")
def api_update_asset(asset_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        entry = _ASSET_MANAGER.update_asset_meta(asset_id, payload)
        return {"ok": True, "asset": entry}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/assets/{asset_id}/replace")
async def api_replace_asset(asset_id: str, request: Request, filename: str = Query("asset.png")) -> dict[str, Any]:
    data = await request.body()
    try:
        entry = _ASSET_MANAGER.replace_asset_file(asset_id, data=data, filename=filename)
        return {"ok": True, "asset": entry}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/assets/{asset_id}/usage")
def api_asset_usage(asset_id: str) -> dict[str, Any]:
    return {"asset_id": asset_id, "used_in_projects": _ASSET_MANAGER.get_asset_usage(asset_id)}


@app.get("/api/chibi/characters")
def api_list_chibi_chars() -> dict[str, Any]:
    return {"characters": list_character_manifests()}


@app.get("/api/chibi/characters/{char_id}")
def api_get_chibi_char(char_id: str) -> dict[str, Any]:
    m = load_character_manifest(char_id)
    if not m:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhân vật.")
    return m


@app.post("/api/chibi/characters/{char_id}")
def api_save_chibi_char(char_id: str, manifest: dict[str, Any]) -> dict[str, Any]:
    from studio.character_package import generate_package_preview
    out = save_character_manifest(char_id, manifest)
    generate_package_preview(char_id, _ASSET_MANAGER)
    return {"ok": True, "path": str(out), "manifest": load_character_manifest(char_id)}


@app.get("/api/chibi/packages")
def api_chibi_packages() -> dict[str, Any]:
    from studio.character_package import list_character_packages
    return {"packages": list_character_packages()}


@app.get("/api/chibi/packages/{char_id}")
def api_chibi_package_detail(char_id: str) -> dict[str, Any]:
    from studio.character_package import get_character_package
    return get_character_package(char_id)


@app.get("/api/chibi/packages/{char_id}/preview")
def api_chibi_package_preview(char_id: str) -> FileResponse:
    from studio.character_package import generate_package_preview, get_package_dir
    prev = get_package_dir(char_id) / "preview.png"
    if not prev.exists():
        generate_package_preview(char_id, _ASSET_MANAGER)
    if not prev.exists():
        raise HTTPException(status_code=404, detail="Chưa có ảnh preview cho gói nhân vật.")
    return FileResponse(prev)


@app.post("/api/chibi/packages/{char_id}/export")
def api_chibi_package_export(char_id: str, sync_r2: bool = False) -> Response:
    from studio.character_package import export_character_package_zip
    data = export_character_package_zip(char_id)
    if sync_r2:
        try:
            _CLOUD_LIBRARY.provider.upload_bytes(f"characters/{char_id}/{char_id}_package.zip", data, "application/zip")
        except Exception:
            pass
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{char_id}_package.zip"'},
    )


@app.post("/api/chibi/packages/import")
async def api_chibi_package_import(request: Request, char_id: str = Query("chibi_imported")) -> dict[str, Any]:
    from studio.character_package import import_character_package_zip
    form = await request.form()
    up = form.get("file")
    if up is None:
        raise HTTPException(status_code=400, detail="Thiếu file .zip để import Character Package.")
    raw = await up.read()
    pkg = import_character_package_zip(char_id, raw)
    return {"ok": True, "package": pkg}


@app.post("/api/chibi/slicer/detect")
async def api_chibi_slicer_detect(request: Request) -> dict[str, Any]:
    import base64
    import io
    from studio.sprite_slicer import crop_and_normalize_sprite, detect_transparent_regions, grid_slice_boxes, render_slicer_preview

    form = await request.form()
    up = form.get("file")
    if up is None:
        raise HTTPException(status_code=400, detail="Thiếu file sprite sheet.")
    raw = await up.read()
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    mode = str(form.get("mode", "auto")).lower()
    padding_px = int(form.get("padding_px", 6))
    rows = int(form.get("rows", 2))
    cols = int(form.get("cols", 4))

    if mode == "grid":
        boxes = grid_slice_boxes(img.width, img.height, rows=rows, cols=cols)
    else:
        boxes = detect_transparent_regions(img, padding_px=padding_px)

    prev_img = render_slicer_preview(img, boxes)
    pbuf = io.BytesIO()
    prev_img.save(pbuf, format="PNG")
    prev_b64 = "data:image/png;base64," + base64.b64encode(pbuf.getvalue()).decode("ascii")

    src_buf = io.BytesIO()
    img.save(src_buf, format="PNG")
    src_b64 = "data:image/png;base64," + base64.b64encode(src_buf.getvalue()).decode("ascii")

    crops: list[dict[str, Any]] = []
    for idx, b in enumerate(boxes):
        patch = crop_and_normalize_sprite(img, b, alpha_trim=(mode != "grid"), padding_px=padding_px)
        cbuf = io.BytesIO()
        patch.save(cbuf, format="PNG")
        crops.append({
            "index": idx,
            "box": b,
            "width": patch.width,
            "height": patch.height,
            "name": f"sprite_{idx + 1}",
            "slot_type": "parts",
            "thumb_base64": "data:image/png;base64," + base64.b64encode(cbuf.getvalue()).decode("ascii"),
        })

    return {"width": img.width, "height": img.height, "boxes": boxes, "preview_base64": prev_b64, "source_base64": src_b64, "crops": crops}


@app.post("/api/chibi/slicer/commit")
def api_chibi_slicer_commit(payload: dict[str, Any]) -> dict[str, Any]:
    import base64
    import io
    from studio.character_package import save_sliced_sprites_to_package
    from studio.sprite_slicer import crop_and_normalize_sprite

    char_id = str(payload.get("char_id") or "chibi_hero").strip()
    b64 = str(payload.get("source_base64") or "")
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    if not b64:
        raise HTTPException(status_code=400, detail="Thiếu source_base64.")
    src_img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")
    padding_px = int(payload.get("padding_px", 6))
    target_max_dim = payload.get("target_max_dim")
    anchor_x = float(payload.get("anchor_x", 0.5))
    anchor_y = float(payload.get("anchor_y", 0.5))

    items = payload.get("items", [])
    sprites: list[tuple[str, str, Image.Image]] = []
    for it in items:
        box = it.get("box")
        if not box or len(box) < 4:
            continue
        patch = crop_and_normalize_sprite(
            src_img,
            box,
            alpha_trim=bool(it.get("alpha_trim", True)),
            padding_px=padding_px,
            target_max_dim=int(target_max_dim) if target_max_dim else None,
        )
        sprites.append((str(it.get("slot_type", "parts")), str(it.get("name", "sprite")), patch))

    res = save_sliced_sprites_to_package(char_id, sprites, anchor_x=anchor_x, anchor_y=anchor_y)
    return {"ok": True, **res}


@app.get("/api/asset-catalog")
def api_get_asset_catalog() -> dict[str, Any]:
    return build_asset_catalog(_ASSET_MANAGER)


@app.post("/api/asset-catalog/export")
def api_export_asset_catalog_json() -> dict[str, Any]:
    out = export_asset_catalog_file(asset_manager=_ASSET_MANAGER)
    return {"ok": True, "url": f"/output/{out.name}?t={int(time.time() * 1000)}", "catalog": build_asset_catalog(_ASSET_MANAGER)}


@app.post("/api/validate")
def api_validate_project(req: RenderRequest) -> dict[str, Any]:
    eng_id = detect_engine_from_json(req.timeline)
    eng = get_engine(eng_id)
    eng.initialize(asset_manager=_ASSET_MANAGER)
    rep = eng.validate(req.timeline, asset_manager=_ASSET_MANAGER)
    return rep.to_dict()


@app.post("/api/frame-preview")
def api_frame_preview(payload: dict[str, Any]) -> dict[str, Any]:
    tl = payload.get("timeline", {})
    t_sec = float(payload.get("time_sec", 0.0))
    w = int(payload.get("width", 1280))
    h = int(payload.get("height", 720))
    eng_id = detect_engine_from_json(tl)
    eng = get_engine(eng_id)
    eng.initialize(asset_manager=_ASSET_MANAGER)
    eng.load_project(tl)
    eng.load_assets(_ASSET_MANAGER)
    fr = eng.render_frame(t_sec, width=w, height=h)
    out = config.OUTPUT_DIR / "studio_frame_preview.png"
    Image.fromarray(fr, mode="RGB").save(out, format="PNG")
    return {"ok": True, "image_url": f"/output/{out.name}?t={int(time.time() * 1000)}", "time_sec": t_sec}


@app.get("/api/projects")
def api_list_projects() -> dict[str, Any]:
    return {"projects": list_projects()}


@app.post("/api/projects/save")
def api_save_project(payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name", "untitled"))
    data = payload.get("timeline", {})
    is_auto = bool(payload.get("autosave", False))
    p = save_project(name, data, is_autosave=is_auto)
    return {"ok": True, "path": str(p)}


@app.get("/api/projects/load/{name}")
def api_load_project(name: str) -> dict[str, Any]:
    try:
        return {"ok": True, "timeline": load_project(name)}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/projects/package/{name}")
def api_package_project(name: str, payload: dict[str, Any]) -> dict[str, Any]:
    out_zip = package_project_zip(name, payload.get("timeline", {}), _ASSET_MANAGER)
    return {"ok": True, "zip_url": f"/output/{out_zip.name}?t={int(time.time() * 1000)}"}


@app.post("/api/open-output")
def api_open_output() -> dict[str, Any]:
    import os
    try:
        os.startfile(str(config.OUTPUT_DIR))
        return {"ok": True, "path": str(config.OUTPUT_DIR)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "path": str(config.OUTPUT_DIR), "detail": str(exc)}


@app.get("/api/cloud/assets")
def api_cloud_list_assets(category: str = "all", q: str = "", tag: str | None = None, refresh: bool = False) -> dict[str, Any]:
    if refresh:
        _CLOUD_LIBRARY.refresh_catalog(force_remote=True)
    return {
        "assets": _CLOUD_LIBRARY.list_cloud_assets(category=category, query=q, tag=tag),
        "usage": _CLOUD_LIBRARY.get_usage_and_cost_status(),
        "cache": _CLOUD_LIBRARY.get_cache_stats(),
    }


@app.post("/api/cloud/refresh")
def api_cloud_refresh() -> dict[str, Any]:
    cat = _CLOUD_LIBRARY.refresh_catalog(force_remote=True)
    return {"ok": True, "catalog_version": cat.get("catalog_version", 0), "usage": _CLOUD_LIBRARY.get_usage_and_cost_status()}


@app.post("/api/cloud/upload")
async def api_cloud_upload(
    request: Request,
    filename: str = Query("asset.png"),
    category: str = Query("props"),
    subpath: str = Query(""),
    asset_id: str | None = Query(None),
    name: str | None = Query(None),
    tags: str = Query(""),
    allow_duplicate: bool = Query(False),
) -> dict[str, Any]:
    data = await request.body()
    if not data:
        raise HTTPException(status_code=400, detail="File rỗng.")
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    try:
        entry = _CLOUD_LIBRARY.upload_asset(
            filename=filename,
            data=data,
            category=category,
            asset_id=asset_id,
            name=name,
            tags=tag_list,
            subpath=subpath,
            allow_duplicate=allow_duplicate,
        )
        return {"ok": True, "asset": entry, "usage": _CLOUD_LIBRARY.get_usage_and_cost_status()}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/cloud/replace/{asset_id}")
async def api_cloud_replace(asset_id: str, request: Request, filename: str = Query("asset.png")) -> dict[str, Any]:
    data = await request.body()
    try:
        entry = _CLOUD_LIBRARY.replace_asset(asset_id, filename=filename, data=data)
        return {"ok": True, "asset": entry}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/cloud/assets/{asset_id}")
def api_cloud_update_meta(asset_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        entry = _CLOUD_LIBRARY.update_asset_metadata(asset_id, payload)
        return {"ok": True, "asset": entry}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/cloud/assets/{asset_id}")
def api_cloud_delete(asset_id: str) -> dict[str, Any]:
    ok = _CLOUD_LIBRARY.delete_asset(asset_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy asset.")
    return {"ok": True}


@app.post("/api/cloud/download/{asset_id}")
def api_cloud_download_to_cache(asset_id: str) -> dict[str, Any]:
    try:
        lp = _CLOUD_LIBRARY.get_local_asset_path(asset_id)
        if lp is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy asset trong catalog.")
        return {"ok": True, "local_path": str(lp), "cache": _CLOUD_LIBRARY.get_cache_stats()}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/cloud/thumbnail/{asset_id}")
def api_cloud_thumbnail(asset_id: str) -> Any:
    tp = _CLOUD_LIBRARY.get_thumbnail_path(asset_id)
    if tp and tp.exists():
        return FileResponse(tp)
    return Response(status_code=404)


@app.post("/api/cloud/pin/{asset_id}")
def api_cloud_pin(asset_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    pins = _CLOUD_LIBRARY.set_pinned_offline(asset_id, bool(payload.get("pinned", True)))
    return {"ok": True, "pinned": pins}


@app.post("/api/cloud/prefetch")
def api_cloud_prefetch(payload: dict[str, Any]) -> dict[str, Any]:
    return _CLOUD_LIBRARY.prefetch_for_project(payload.get("timeline", {}))


@app.get("/api/cloud/settings")
def api_cloud_get_settings() -> dict[str, Any]:
    import os
    return {
        "storage_provider": os.getenv("STORAGE_PROVIDER", "r2"),
        "account_id": os.getenv("R2_ACCOUNT_ID", ""),
        "access_key_id": os.getenv("R2_ACCESS_KEY_ID", ""),
        "secret_access_key_masked": "********" if os.getenv("R2_SECRET_ACCESS_KEY") else "",
        "bucket_name": os.getenv("R2_BUCKET_NAME", "animation-assets"),
        "endpoint": os.getenv("R2_ENDPOINT", ""),
        "region": os.getenv("R2_REGION", "auto"),
        "local_cache_path": str(_CLOUD_LIBRARY.cache_dir),
        "max_cache_mb": _CLOUD_LIBRARY.max_cache_mb,
        "max_upload_gb": _CLOUD_LIBRARY.max_upload_gb,
        "usage": _CLOUD_LIBRARY.get_usage_and_cost_status(),
        "cache": _CLOUD_LIBRARY.get_cache_stats(),
    }


@app.post("/api/cloud/settings")
def api_cloud_save_settings(payload: dict[str, Any]) -> dict[str, Any]:
    import os
    global _CLOUD_LIBRARY
    env_map = {
        "STORAGE_PROVIDER": str(payload.get("storage_provider", os.getenv("STORAGE_PROVIDER", "r2"))),
        "R2_ACCOUNT_ID": str(payload.get("account_id", os.getenv("R2_ACCOUNT_ID", ""))),
        "R2_ACCESS_KEY_ID": str(payload.get("access_key_id", os.getenv("R2_ACCESS_KEY_ID", ""))),
        "R2_BUCKET_NAME": str(payload.get("bucket_name", os.getenv("R2_BUCKET_NAME", "animation-assets"))),
        "R2_ENDPOINT": str(payload.get("endpoint", os.getenv("R2_ENDPOINT", ""))),
        "R2_REGION": str(payload.get("region", os.getenv("R2_REGION", "auto"))),
        "R2_MAX_CACHE_MB": str(payload.get("max_cache_mb", _CLOUD_LIBRARY.max_cache_mb)),
        "R2_MAX_UPLOAD_GB": str(payload.get("max_upload_gb", _CLOUD_LIBRARY.max_upload_gb)),
        "R2_CACHE_DIR": str(payload.get("local_cache_path", _CLOUD_LIBRARY.cache_dir)),
    }
    raw_sec = str(payload.get("secret_access_key", ""))
    if raw_sec and raw_sec != "********":
        env_map["R2_SECRET_ACCESS_KEY"] = raw_sec
    elif os.getenv("R2_SECRET_ACCESS_KEY"):
        env_map["R2_SECRET_ACCESS_KEY"] = os.getenv("R2_SECRET_ACCESS_KEY", "")

    for k, v in env_map.items():
        os.environ[k] = v
    env_file = config.BASE_DIR / ".env"
    env_file.write_text("\n".join(f"{k}={v}" for k, v in env_map.items()) + "\n", encoding="utf-8")

    _CLOUD_LIBRARY = CloudAssetLibrary(provider=create_storage_provider(env_map["STORAGE_PROVIDER"]))
    _ASSET_MANAGER.cloud_library = _CLOUD_LIBRARY
    return {"ok": True}


@app.post("/api/cloud/test-connection")
def api_cloud_test_connection() -> dict[str, Any]:
    return _CLOUD_LIBRARY.provider.test_connection()


@app.post("/api/cloud/clear-cache")
def api_cloud_clear_cache(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    keep_pinned = True if payload is None else bool(payload.get("keep_pinned", True))
    return _CLOUD_LIBRARY.clear_cache(keep_pinned=keep_pinned)


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    """Trả về 204 No Content để trình duyệt không báo lỗi 404 /favicon.ico."""
    return Response(status_code=204)


@app.get("/api/v7/capabilities")
@app.get("/api/v6/profiles")
def api_v6_profiles() -> dict[str, Any]:
    from v5.hands import SUPPORTED_HAND_POSES
    from v6.interaction import LAYER_ORDER, SUPPORTED_INTERACTIONS
    from v6.vector_props import VECTOR_PROP_DEFAULTS

    gpu_info: dict[str, Any] = {"cuda_available": False}
    try:
        import torch
        if torch.cuda.is_available():
            free_b, total_b = torch.cuda.mem_get_info()
            gpu_info = {
                "cuda_available": True,
                "device_name": torch.cuda.get_device_name(0),
                "free_vram_gb": round(free_b / (1024**3), 2),
                "total_vram_gb": round(total_b / (1024**3), 2),
            }
    except Exception:
        pass
    return {
        "engine": "V7 Pure Vector Engine",
        "vector_props": list(VECTOR_PROP_DEFAULTS.keys()),
        "hand_poses": list(SUPPORTED_HAND_POSES),
        "interactions": list(SUPPORTED_INTERACTIONS),
        "layers": list(LAYER_ORDER),
        "gpu": gpu_info,
    }


@app.get("/api/v8/fx/catalog")
def api_v8_fx_catalog() -> dict[str, Any]:
    from v8.camera_parallax import CAMERA_MODES_V8
    from v8.environment_fx import ENVIRONMENT_EFFECT_TYPES
    from v8.lighting_shadow import LIGHT_TYPES, SHADOW_TYPES
    from v8.motion_graphics import MOTION_GRAPHIC_TYPES
    from v8.object_fx import OBJECT_EFFECT_TYPES
    from v8.post_processing import COLOR_PRESETS, POST_EFFECT_TYPES
    from v8.quality import QUALITY_PROFILES
    from v8.sfx_engine import SFX_TYPES
    from v8.transitions import TRANSITION_TYPES

    return {
        "engine": "V8 Cinematic Vector FX Engine",
        "groups": {
            "Environment": list(ENVIRONMENT_EFFECT_TYPES),
            "Lighting": list(LIGHT_TYPES),
            "Shadow": list(SHADOW_TYPES),
            "Camera": list(CAMERA_MODES_V8),
            "Transition": list(TRANSITION_TYPES),
            "Motion Graphics": list(MOTION_GRAPHIC_TYPES),
            "Object Animation": list(OBJECT_EFFECT_TYPES),
            "Post Processing": list(POST_EFFECT_TYPES),
            "Audio SFX": list(SFX_TYPES),
        },
        "color_presets": list(COLOR_PRESETS.keys()),
        "quality_presets": list(QUALITY_PROFILES.keys()),
    }


@app.post("/api/v8/fx/preview")
def api_v8_fx_preview(payload: dict[str, Any]) -> dict[str, Any]:
    import base64
    import io
    import numpy as np
    from PIL import Image
    import scene_builder
    from v4.scene_graph import render_v4_scene_frame

    group = str(payload.get("group", "Environment"))
    fx_type = str(payload.get("type", "rain"))
    intensity = float(payload.get("intensity", 1.0))
    t_sec = float(payload.get("time_sec", 1.2))
    quality = str(payload.get("quality", "preview"))
    extra = payload.get("params") if isinstance(payload.get("params"), dict) else {}

    if group == "Audio SFX":
        from v8.sfx_engine import synthesize_sfx_mono
        import soundfile as sf
        sig = synthesize_sfx_mono(fx_type, volume=min(1.0, 0.7 * intensity), pitch=float(extra.get("pitch", 1.0)))
        buf = io.BytesIO()
        sf.write(buf, sig, 48000, format="WAV", subtype="PCM_16")
        return {
            "ok": True,
            "kind": "audio",
            "audio_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
            "config": {"sfx": fx_type, "volume": round(min(1.0, 0.7 * intensity), 2), **extra},
        }

    scene_cfg: dict[str, Any] = {
        "id": "fx_preview",
        "start": 0.0,
        "end": 3.0,
        "background": {"template": "living_room", "time_of_day": "night" if group == "Lighting" else "day"},
        "characters": [{"id": "hero", "type": "hero", "position": [0.45, 0.85], "pose": "idle"}],
        "objects": [],
    }
    fx_json: dict[str, Any] = {}
    if group == "Environment":
        cfg = {"type": fx_type, "intensity": intensity, "seed": 42, **extra}
        scene_cfg["effects"] = [cfg]
        fx_json = {"effects": [cfg]}
    elif group == "Lighting":
        cfg = {"type": fx_type, "intensity": intensity, "x": 0.5, "y": 0.45, **extra}
        scene_cfg["lighting"] = [cfg]
        fx_json = {"lighting": [cfg]}
    elif group == "Shadow":
        cfg = {"type": fx_type, "opacity": min(0.85, 0.35 * intensity), **extra}
        scene_cfg["shadows"] = [cfg]
        fx_json = {"shadows": [cfg]}
    elif group == "Camera":
        cfg = {"mode": fx_type, "intensity": intensity, "target_id": "hero", **extra}
        scene_cfg["camera_effects"] = cfg
        fx_json = {"camera_effects": cfg}
    elif group == "Motion Graphics":
        cfg = {"type": fx_type, "text": "DOPAMINE +42%", "x": 0.5, "y": 0.28, "start_t": 0.0, "end_t": 3.0, **extra}
        scene_cfg["motion_graphics"] = [cfg]
        fx_json = {"motion_graphics": [cfg]}
    elif group == "Object Animation":
        obj = {"id": "demo_box", "type": "rect", "x": 0.68, "y": 0.65, "width": 0.12, "height": 0.14, "fill": "#3b82f6", "object_effects": [{"type": fx_type, "intensity": intensity, **extra}]}
        scene_cfg["objects"] = [obj]
        fx_json = {"object_effects": obj["object_effects"]}
    elif group == "Post Processing":
        cfg = {fx_type: min(1.0, 0.45 * intensity), **extra} if fx_type not in ("contrast", "saturation") else {fx_type: 1.0 + 0.25 * intensity, **extra}
        scene_cfg["post_processing"] = cfg
        fx_json = {"post_processing": cfg}

    doc = {"schema_version": "4.0", "title": "FX Preview", "quality_settings": {"preset": quality}, "scenes": [scene_cfg]}
    bg_res = scene_builder.build_scene(template=scene_cfg["background"]["template"], width=640, height=360, time_of_day=scene_cfg["background"]["time_of_day"])
    frame = render_v4_scene_frame(doc, scene_cfg, bg_res, 640, 360, t_sec, t_sec, t_sec / 3.0, np.random.default_rng(42))
    if group == "Transition":
        from v8.transitions import apply_v8_transition
        prev = np.full_like(frame, 24, dtype=np.uint8)
        frame = apply_v8_transition(prev, frame, {"type": fx_type, "intensity": intensity, **extra}, min(1.0, t_sec / 2.0))
        fx_json = {"transition": {"type": fx_type, "duration": 0.6, "intensity": intensity}}

    buf = io.BytesIO()
    Image.fromarray(frame, mode="RGB").save(buf, format="PNG")
    return {
        "ok": True,
        "kind": "image",
        "image_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
        "config": fx_json,
    }


@app.post("/api/v8/storyboard/thumbnails")
def api_v8_storyboard_thumbnails(payload: dict[str, Any]) -> dict[str, Any]:
    """Render fast 320x180 storyboard thumbnails per scene + attach V8.2 Visual Validator issues."""
    import base64
    import io
    import numpy as np
    from PIL import Image
    from v4.scene_graph import render_v4_scene_frame

    doc = payload.get("timeline") or payload
    scenes = doc.get("scenes", []) if isinstance(doc, dict) else []
    rep = validate_v4_document(doc) if isinstance(doc, dict) else None
    w = int(payload.get("width", 320))
    h = int(payload.get("height", 180))
    frame_pos = str(payload.get("frame", "mid")).lower()
    rng = np.random.default_rng(42)

    thumbs: list[dict[str, Any]] = []
    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id", f"scene_{idx + 1}"))
        s_start = float(sc.get("start", 0.0))
        s_end = float(sc.get("end", s_start + 1.0))
        dur = max(0.05, s_end - s_start)
        u = 0.05 if frame_pos == "start" else (0.95 if frame_pos == "end" else 0.5)
        lt = u * dur
        fr = render_v4_scene_frame(doc, sc, None, w, h, lt, s_start + lt, u, rng)
        buf = io.BytesIO()
        Image.fromarray(fr, mode="RGB").save(buf, format="PNG")
        sc_warnings = [w_it.reason for w_it in (rep.warnings if rep else []) if w_it.scene_id == sid]
        sc_errors = [e_it.reason for e_it in (rep.errors if rep else []) if e_it.scene_id == sid]
        thumbs.append({
            "index": idx,
            "scene_id": sid,
            "start": s_start,
            "end": s_end,
            "duration": round(dur, 2),
            "image_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
            "errors": sc_errors,
            "warnings": sc_warnings,
        })
    return {"ok": True, "count": len(thumbs), "thumbnails": thumbs}


@app.post("/api/v8/subtitles/parse-srt")
def api_v8_parse_srt(payload: dict[str, Any]) -> dict[str, Any]:
    import subtitles as sub_mod
    srt_text = str(payload.get("srt", ""))
    cues = sub_mod.parse_srt_text(srt_text)
    return {"ok": True, "count": len(cues), "subtitles": cues}


@app.post("/api/v8/subtitles/export-srt")
def api_v8_export_srt(payload: dict[str, Any]) -> dict[str, Any]:
    import subtitles as sub_mod
    doc = payload.get("timeline") or payload
    cues = sub_mod.load_subtitle_cues(doc)
    if not cues:
        for sc in doc.get("scenes", []) if isinstance(doc, dict) else []:
            if isinstance(sc, dict) and sc.get("subtitle"):
                cues.append({"start": float(sc.get("start", 0.0)), "end": float(sc.get("end", 1.0)), "text": str(sc["subtitle"]).strip()})
    out_p = config.OUTPUT_DIR / "exported_subtitles.srt"
    sub_mod.export_srt_from_cues(cues, out_p)
    return {"ok": True, "count": len(cues), "srt": out_p.read_text(encoding="utf-8")}


@app.get("/api/v8/subtitles/presets")
def api_v8_subtitle_presets() -> dict[str, Any]:
    from v8.karaoke_subtitle import SUBTITLE_PRESETS
    return {"ok": True, "presets": SUBTITLE_PRESETS}


@app.post("/api/v8/subtitles/word-timestamps")
def api_v8_generate_word_timestamps(payload: dict[str, Any]) -> dict[str, Any]:
    import subtitles as sub_mod
    from v8.karaoke_subtitle import chunk_words_into_subtitles, generate_word_timestamps

    doc = payload.get("timeline") or payload
    cues = sub_mod.load_subtitle_cues(doc)
    if not cues:
        for sc in doc.get("scenes", []) if isinstance(doc, dict) else []:
            if isinstance(sc, dict) and sc.get("subtitle"):
                cues.append({"start": float(sc.get("start", 0.0)), "end": float(sc.get("end", 1.0)), "text": str(sc["subtitle"]).strip()})
    raw_audio = doc.get("audio") if isinstance(doc, dict) else None
    audio_p = None
    if raw_audio:
        ap = Path(str(raw_audio))
        audio_p = ap if ap.is_absolute() else (config.BASE_DIR / ap).resolve()
    res = generate_word_timestamps(
        cues,
        audio_p,
        language=payload.get("language"),
        allow_estimated_fallback=bool(payload.get("allow_estimated_fallback", True)),
    )
    max_words = int(payload.get("max_words_per_chunk", 7))
    chunks = chunk_words_into_subtitles(res["segments"], max_words=max_words)
    return {
        "ok": res["ok"],
        "source": res["source"],
        "estimated": res["estimated"],
        "warnings": res["warnings"],
        "subtitles": chunks,
    }


@app.post("/api/v8/subtitles/export-ass")
def api_v8_export_ass(payload: dict[str, Any]) -> dict[str, Any]:
    import subtitles as sub_mod
    from v8.karaoke_subtitle import chunk_words_into_subtitles, export_karaoke_ass

    doc = payload.get("timeline") or payload
    cues = sub_mod.load_subtitle_cues(doc)
    sub_cfg = {**(doc.get("subtitle_style") or {}), **(doc.get("subtitle_settings") or {})} if isinstance(doc, dict) else {}
    chunks = chunk_words_into_subtitles(cues, max_words=int(sub_cfg.get("max_words_per_chunk", 7)))
    out_p = config.OUTPUT_DIR / "karaoke_subtitles.ass"
    export_karaoke_ass(chunks, out_p, settings=sub_cfg)
    return {"ok": True, "count": len(chunks), "ass": out_p.read_text(encoding="utf-8-sig")}


@app.post("/api/v8/review-pack")
def api_v8_export_review_pack(payload: dict[str, Any]) -> dict[str, Any]:
    from v4.runner import export_ai_review_pack

    doc = payload.get("timeline") or payload
    zp = export_ai_review_pack(doc, render_report=payload.get("render_report"), render_log=str(payload.get("render_log", "")))
    return {"ok": True, "path": str(zp), "url": f"/output/{zp.name}?t={int(time.time() * 1000)}"}


@app.get("/api/v6/library")
def api_v6_library() -> dict[str, Any]:
    from v6.asset_library import list_v6_library
    return {"library": list_v6_library()}


@app.get("/api/v6/library/file/{category}/{filename}")
def api_v6_library_file(category: str, filename: str) -> FileResponse:
    from v6.asset_library import V6_LIBRARY_DIR, V6_CATEGORIES
    if category not in V6_CATEGORIES:
        raise HTTPException(status_code=404, detail="Danh mục V7 không hợp lệ.")
    target = (V6_LIBRARY_DIR / category / Path(filename).name).resolve()
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy file asset.")
    return FileResponse(target)


@app.post("/api/v6/library/metadata/{asset_id}")
def api_v6_save_metadata(asset_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    from v6.asset_library import load_asset_metadata, save_asset_metadata
    p = save_asset_metadata(asset_id, payload)
    return {"ok": True, "path": str(p), "metadata": load_asset_metadata(asset_id)}


@app.post("/api/v6/library/mask/{asset_id}")
def api_v6_apply_mask(asset_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    import base64
    import io
    from v6.asset_library import apply_custom_mask_to_asset
    b64 = str(payload.get("mask_png_base64") or "")
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    if not b64:
        raise HTTPException(status_code=400, detail="Thiếu mask_png_base64.")
    raw = base64.b64decode(b64)
    mask_img = Image.open(io.BytesIO(raw))
    out_p = apply_custom_mask_to_asset(asset_id, mask_img)
    return {"ok": True, "path": str(out_p)}


@app.delete("/api/v6/library/cache")
def api_v6_clear_cache(asset_id: str | None = None) -> dict[str, Any]:
    from v6.asset_library import delete_asset_cache
    removed = delete_asset_cache(asset_id)
    return {"ok": True, "removed": removed}


# ---------------------------------------------------------------------------
# Segmented JSON Generation & Project Pipeline API
# ---------------------------------------------------------------------------
class SegmentedCreateRequest(BaseModel):
    project_id: str
    title: str
    resolution: str = config.DEFAULT_RESOLUTION
    fps: int = config.DEFAULT_FPS
    audio_path: str = ""
    schema_version: str = "8.0"


class SegmentedTimelineRequest(BaseModel):
    timeline: Any
    audio_path: str | None = None
    total_duration: float | None = None


class SegmentedPlanRequest(BaseModel):
    mode: str = "smart"  # smart | manual | fixed
    target_duration: float = 120.0
    min_duration: float = 15.0
    max_duration: float = 240.0
    cut_points: list[float] | None = None


class SegmentedImportRequest(BaseModel):
    segment_json: dict[str, Any]


class SegmentedAddSegmentRequest(BaseModel):
    segment_json: dict[str, Any] | None = None
    segment_id: str | None = None


def _sync_segment_bounds_from_json(proj: Any, seg: Any, seg_doc: dict[str, Any]) -> None:
    """Cập nhật start/end/frame cho segment thêm thủ công dựa trên scenes trong JSON."""
    from pipeline.models import time_to_frame_range
    scenes = [s for s in (seg_doc.get("scenes") or []) if isinstance(s, dict)]
    if not scenes:
        return
    is_local = str(seg_doc.get("time_mode", "global")).strip().lower() == "segment_local"
    if is_local:
        prev_end = max((s.end for s in proj.segments if s.segment_id != seg.segment_id and s.order < seg.order), default=0.0)
        max_end = max(float(s.get("end", 0.0)) for s in scenes)
        seg.start = round(prev_end, 6)
        seg.end = round(prev_end + max(0.0, max_end), 6)
    else:
        seg.start = round(min(float(s.get("start", 0.0)) for s in scenes), 6)
        seg.end = round(max(float(s.get("end", 0.0)) for s in scenes), 6)
    seg.start_frame, seg.end_frame = time_to_frame_range(seg.start, seg.end, proj.fps)
    if seg.end > float(proj.total_duration or 0.0):
        proj.total_duration = seg.end


def _seg_proj_to_dict(proj: Any) -> dict[str, Any]:
    return {
        "project_id": proj.project_id,
        "title": proj.title,
        "engine_version": proj.engine_version,
        "schema_version": proj.schema_version,
        "resolution": proj.resolution,
        "fps": proj.fps,
        "audio_path": proj.audio_path,
        "total_duration": proj.total_duration,
        "master_timeline": [c.to_dict() for c in proj.master_timeline],
        "storyboard": proj.storyboard.to_dict(),
        "character_registry": proj.character_registry,
        "shared_assets": proj.shared_assets,
        "segments": [s.to_dict() for s in proj.segments],
        "updated_at": proj.updated_at,
    }


@app.get("/api/segmented/projects")
def api_segmented_list() -> dict[str, Any]:
    from pipeline.models import SegmentedProject, segmented_projects_root
    items = []
    for d in sorted(segmented_projects_root().iterdir()):
        if d.is_dir() and (d / "project.json").exists():
            try:
                pr = SegmentedProject.load(d.name)
                items.append({
                    "project_id": pr.project_id,
                    "title": pr.title,
                    "total_duration": pr.total_duration,
                    "segment_count": len(pr.segments),
                    "updated_at": pr.updated_at,
                })
            except Exception:  # noqa: BLE001
                continue
    return {"projects": items}


@app.post("/api/segmented/projects")
def api_segmented_create(req: SegmentedCreateRequest) -> dict[str, Any]:
    from pipeline.continuity import default_character_registry
    from pipeline.models import SegmentedProject
    safe_id = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in req.project_id.strip()) or "project_01"
    proj = SegmentedProject(
        project_id=safe_id,
        title=req.title.strip() or safe_id,
        resolution=req.resolution,
        fps=int(req.fps),
        audio_path=req.audio_path,
        schema_version=req.schema_version,
        character_registry=default_character_registry(),
    )
    proj.save()
    return {"ok": True, "project": _seg_proj_to_dict(proj)}


@app.get("/api/segmented/projects/{pid}")
def api_segmented_get(pid: str) -> dict[str, Any]:
    from pipeline.models import SegmentedProject
    try:
        proj = SegmentedProject.load(pid)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"ok": True, "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/timeline")
def api_segmented_import_timeline(pid: str, req: SegmentedTimelineRequest) -> dict[str, Any]:
    from pipeline.models import SegmentedProject
    from pipeline.planner import parse_master_timeline
    try:
        proj = SegmentedProject.load(pid)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    cues, total_dur = parse_master_timeline(req.timeline)
    if req.total_duration and req.total_duration > total_dur:
        total_dur = float(req.total_duration)
    proj.master_timeline = cues
    proj.total_duration = total_dur
    if req.audio_path is not None:
        proj.audio_path = req.audio_path
    proj.save()
    return {"ok": True, "cue_count": len(cues), "total_duration": total_dur, "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/plan")
def api_segmented_plan(pid: str, req: SegmentedPlanRequest) -> dict[str, Any]:
    from pipeline.models import SegmentedProject
    from pipeline.planner import plan_segments
    try:
        proj = SegmentedProject.load(pid)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    segs = plan_segments(
        proj.master_timeline,
        total_duration=proj.total_duration,
        mode=req.mode,
        target_duration=req.target_duration,
        min_duration=req.min_duration,
        max_duration=req.max_duration,
        cut_points=req.cut_points,
        fps=proj.fps,
    )
    proj.segments = segs
    proj.save()
    return {"ok": True, "segment_count": len(segs), "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/storyboard")
def api_segmented_storyboard(pid: str, payload: dict[str, Any]) -> dict[str, Any]:
    from pipeline.models import GlobalStoryboard, SegmentedProject
    try:
        proj = SegmentedProject.load(pid)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(payload.get("storyboard"), dict):
        proj.storyboard = GlobalStoryboard.from_dict(payload["storyboard"])
    if isinstance(payload.get("character_registry"), dict):
        proj.character_registry.update(payload["character_registry"])
    if isinstance(payload.get("shared_assets"), dict):
        proj.shared_assets.update(payload["shared_assets"])
    proj.save()
    return {"ok": True, "project": _seg_proj_to_dict(proj)}


@app.get("/api/segmented/projects/{pid}/segments/{sid}/context")
def api_segmented_context(pid: str, sid: str) -> dict[str, Any]:
    from pipeline.context_package import build_segment_context_package, format_context_prompt_markdown
    from pipeline.models import SegmentedProject
    try:
        proj = SegmentedProject.load(pid)
        pkg = build_segment_context_package(proj, sid)
    except (FileNotFoundError, KeyError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"ok": True, "context_package": pkg, "prompt_markdown": format_context_prompt_markdown(pkg)}


@app.post("/api/segmented/projects/{pid}/segments/add")
def api_segmented_add_segment(pid: str, req: SegmentedAddSegmentRequest) -> dict[str, Any]:
    from pipeline.continuity import extract_continuity_state
    from pipeline.models import ContinuityState, SegmentMetadata, SegmentStatus, SegmentedProject, time_to_frame_range
    from pipeline.validator import validate_segment_json
    try:
        proj = SegmentedProject.load(pid)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    next_order = max((s.order for s in proj.segments), default=0) + 1
    sid = (req.segment_id or f"part_{next_order:03d}").strip()
    existing_ids = {s.segment_id for s in proj.segments}
    while sid in existing_ids:
        next_order += 1
        sid = f"part_{next_order:03d}"

    prev_end = max((s.end for s in proj.segments), default=0.0)
    sf, ef = time_to_frame_range(prev_end, prev_end, proj.fps)
    seg = SegmentMetadata(
        segment_id=sid,
        order=next_order,
        start=round(prev_end, 6),
        end=round(prev_end, 6),
        start_frame=sf,
        end_frame=ef,
    )
    proj.segments.append(seg)

    if req.segment_json is not None:
        _sync_segment_bounds_from_json(proj, seg, req.segment_json)
        rel_path = f"segments/{sid}.json"
        (proj.project_dir / rel_path).write_text(json.dumps(req.segment_json, indent=2, ensure_ascii=False), encoding="utf-8")
        seg.json_path = rel_path
        seg.scene_count = len(req.segment_json.get("scenes") or [])
        rep = validate_segment_json(proj, sid, req.segment_json)
        seg.validation_errors = rep.errors
        seg.validation_warnings = rep.warnings
        seg.validation_info = rep.info
        seg.status = SegmentStatus.VALIDATED.value if rep.ok else SegmentStatus.VALIDATION_FAILED.value
        seg.continuity_out = ContinuityState.from_dict(extract_continuity_state(req.segment_json))
        proj.save()
        return {"ok": rep.ok, "segment_id": sid, "validation": rep.to_dict(), "project": _seg_proj_to_dict(proj)}

    proj.save()
    return {"ok": True, "segment_id": sid, "project": _seg_proj_to_dict(proj)}


@app.delete("/api/segmented/projects/{pid}/segments/{sid}")
def api_segmented_delete_segment(pid: str, sid: str) -> dict[str, Any]:
    from pipeline.models import SegmentedProject
    try:
        proj = SegmentedProject.load(pid)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    before = len(proj.segments)
    proj.segments = [s for s in proj.segments if s.segment_id != sid]
    if len(proj.segments) == before:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy segment '{sid}'.")
    for idx, s in enumerate(proj.segments, start=1):
        s.order = idx
    proj.save()
    return {"ok": True, "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/segments/{sid}/import")
def api_segmented_import_json(pid: str, sid: str, req: SegmentedImportRequest) -> dict[str, Any]:
    from pipeline.continuity import extract_continuity_state
    from pipeline.models import ContinuityState, SegmentStatus, SegmentedProject
    from pipeline.validator import validate_segment_json
    try:
        proj = SegmentedProject.load(pid)
        seg = proj.get_segment(sid)
    except (FileNotFoundError, KeyError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if seg.end <= seg.start:
        _sync_segment_bounds_from_json(proj, seg, req.segment_json)

    rel_path = f"segments/{sid}.json"
    (proj.project_dir / rel_path).write_text(json.dumps(req.segment_json, indent=2, ensure_ascii=False), encoding="utf-8")
    seg.json_path = rel_path
    seg.scene_count = len(req.segment_json.get("scenes") or [])
    seg.status = SegmentStatus.IMPORTED.value

    rep = validate_segment_json(proj, sid, req.segment_json)
    seg.validation_errors = rep.errors
    seg.validation_warnings = rep.warnings
    seg.validation_info = rep.info
    seg.status = SegmentStatus.VALIDATED.value if rep.ok else SegmentStatus.VALIDATION_FAILED.value
    seg.continuity_out = ContinuityState.from_dict(extract_continuity_state(req.segment_json))
    proj.save()
    return {"ok": rep.ok, "validation": rep.to_dict(), "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/segments/{sid}/validate")
def api_segmented_validate(pid: str, sid: str) -> dict[str, Any]:
    from pipeline.models import SegmentStatus, SegmentedProject
    from pipeline.validator import validate_segment_json
    try:
        proj = SegmentedProject.load(pid)
        seg = proj.get_segment(sid)
    except (FileNotFoundError, KeyError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not seg.json_path or not (proj.project_dir / seg.json_path).exists():
        raise HTTPException(status_code=400, detail=f"Segment '{sid}' chưa import JSON.")
    seg_doc = json.loads((proj.project_dir / seg.json_path).read_text(encoding="utf-8"))
    rep = validate_segment_json(proj, sid, seg_doc)
    seg.validation_errors = rep.errors
    seg.validation_warnings = rep.warnings
    seg.validation_info = rep.info
    seg.status = SegmentStatus.VALIDATED.value if rep.ok else SegmentStatus.VALIDATION_FAILED.value
    proj.save()
    return {"ok": rep.ok, "validation": rep.to_dict(), "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/segments/{sid}/preview")
def api_segmented_preview(pid: str, sid: str) -> dict[str, Any]:
    import numpy as np
    from pipeline.models import SegmentStatus, SegmentedProject
    from v4.runner import _build_v4_backgrounds
    from v4.scene_graph import render_v4_scene_frame
    try:
        proj = SegmentedProject.load(pid)
        seg = proj.get_segment(sid)
    except (FileNotFoundError, KeyError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not seg.json_path or not (proj.project_dir / seg.json_path).exists():
        raise HTTPException(status_code=400, detail=f"Segment '{sid}' chưa import JSON.")
    seg_doc = json.loads((proj.project_dir / seg.json_path).read_text(encoding="utf-8"))
    scenes = seg_doc.get("scenes") or []
    if not scenes:
        raise HTTPException(status_code=400, detail="Segment không có scene nào.")
    doc_full = {
        "schema_version": seg_doc.get("schema_version", proj.schema_version),
        "title": proj.title,
        "resolution": "960x540",
        "fps": proj.fps,
        "assets": {**proj.shared_assets, **(seg_doc.get("assets") or {})},
        "scenes": scenes,
    }
    bg_map = _build_v4_backgrounds(doc_full, 960, 540, regen=False)
    sc0 = scenes[0]
    dur = max(0.05, float(sc0.get("end", 1.0)) - float(sc0.get("start", 0.0)))
    rng = np.random.default_rng(42)
    fr = render_v4_scene_frame(doc_full, sc0, bg_map.get(0), 960, 540, dur * 0.5, float(sc0.get("start", 0.0)) + dur * 0.5, 0.5, rng)
    buf = io.BytesIO()
    Image.fromarray(fr).save(buf, format="PNG")
    b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    if seg.status in (SegmentStatus.IMPORTED.value, SegmentStatus.VALIDATED.value):
        seg.status = SegmentStatus.PREVIEWED.value
        proj.save()
    return {"ok": True, "image_base64": b64, "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/segments/{sid}/approve")
def api_segmented_approve(pid: str, sid: str) -> dict[str, Any]:
    from pipeline.models import SegmentStatus, SegmentedProject
    try:
        proj = SegmentedProject.load(pid)
        seg = proj.get_segment(sid)
    except (FileNotFoundError, KeyError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if seg.validation_errors:
        raise HTTPException(status_code=400, detail="Không thể phê duyệt segment còn lỗi ERROR.")
    seg.status = SegmentStatus.APPROVED.value
    proj.save()
    return {"ok": True, "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/segments/{sid}/render")
def api_segmented_render_one(pid: str, sid: str) -> dict[str, Any]:
    from pipeline.models import SegmentedProject
    from pipeline.segment_renderer import render_single_segment
    try:
        proj = SegmentedProject.load(pid)
        mp4 = render_single_segment(proj, sid, force=True)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "render_path": str(mp4), "project": _seg_proj_to_dict(proj)}


@app.post("/api/segmented/projects/{pid}/merge")
def api_segmented_merge(pid: str, strict: bool = True) -> dict[str, Any]:
    from pipeline.merger import MergeError, merge_project_segments
    from pipeline.models import SegmentedProject
    try:
        proj = SegmentedProject.load(pid)
        master_doc = merge_project_segments(proj, strict=strict)
    except (FileNotFoundError, MergeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "master_json": master_doc, "master_path": str(proj.project_dir / "master_merged.json")}


@app.post("/api/segmented/projects/{pid}/assemble")
def api_segmented_assemble(pid: str) -> dict[str, Any]:
    from pipeline.models import SegmentedProject
    from pipeline.segment_renderer import assemble_rendered_segments
    try:
        proj = SegmentedProject.load(pid)
        out = assemble_rendered_segments(proj)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "output_path": str(out)}


# Phục vụ bản build React (web/dist) nếu đã build
_WEB_DIST = config.BASE_DIR / "web" / "dist"
if _WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=str(_WEB_DIST), html=True), name="web")


@app.get("/")
def api_root() -> Any:
    index_file = _WEB_DIST / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "TOOL_VIDEO_2D V3 API đang chạy. Hãy build web/ hoặc chạy Vite dev server ở web/."}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)

