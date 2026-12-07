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
    """Dựng storyboard.png cho toàn bộ timeline V3 hoặc V4 gửi từ UI."""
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
    """Khởi chạy job render MP4 chạy nền (hỗ trợ cả V3 và V4) và trả về job_id."""
    if is_v4_document(req.timeline):
        rep = validate_v4_document(req.timeline)
        if not rep.ok:
            raise HTTPException(status_code=400, detail=rep.summary_text())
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

                raw_audio = req.timeline.get("audio")
                v4_audio = None
                if raw_audio:
                    ap = Path(str(raw_audio))
                    v4_audio = str(ap if ap.is_absolute() else (config.BASE_DIR / ap).resolve())
                rs = req.timeline.get("render_settings", {})
                out_file = renderer.render_video(
                    timeline=tl_proxy,
                    frames=_tracked(),
                    total_frames=total_frames,
                    audio_path=v4_audio,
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


# Phục vụ file ảnh/video kết quả trong output/
app.mount("/output", StaticFiles(directory=str(config.OUTPUT_DIR)), name="output")

# Tích hợp TOOL_VOICE_2D vào cùng server tại /voice
_VOICE_DIR = config.BASE_DIR / "TOOL_VOICE_2D"
if (_VOICE_DIR / "app.py").exists():
    import sys as _sys

    if str(_VOICE_DIR) not in _sys.path:
        _sys.path.insert(0, str(_VOICE_DIR))
    from app import app as voice_app  # type: ignore

    app.mount("/voice", voice_app)

@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    """Trả về 204 No Content để trình duyệt không báo lỗi 404 /favicon.ico."""
    return Response(status_code=204)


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

