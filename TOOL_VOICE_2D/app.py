"""FastAPI Local Server & WebSocket cho TOOL_VOICE_2D V1."""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from voice_config import (
    ALLOWED_AUDIO_EXTENSIONS,
    APP_NAME,
    APP_VERSION,
    MAX_UPLOAD_AUDIO_MB,
    OUTPUT_DIR,
    WEB_DIR,
)
from core.audio_processor import compute_waveform_peaks
from core.cache_manager import CacheManager
from core.generation_queue import GenerationQueue
from core.gpu_manager import get_system_status
from core.project_manager import ProjectManager
from core.pronunciation import PronunciationDictionary
from core.script_parser import (
    EMOTION_TAGS,
    NONVERBAL_TAGS,
    STYLE_TAGS,
    parse_script,
)
from core.voice_registry import VoiceRegistry
from engines.engine_manager import EngineManager

app = FastAPI(title=APP_NAME, version=APP_VERSION)

engine_manager = EngineManager()
voice_registry = VoiceRegistry()
project_manager = ProjectManager()
cache_manager = CacheManager()
pronunciation_dict = PronunciationDictionary()

_ws_clients: Set[WebSocket] = set()
_event_loop: Optional[asyncio.AbstractEventLoop] = None


def _broadcast_progress(payload: Dict[str, Any]) -> None:
    if _event_loop is None or not _ws_clients:
        return
    msg = json.dumps({"type": "queue_progress", "data": payload}, ensure_ascii=False)
    for ws in list(_ws_clients):
        try:
            asyncio.run_coroutine_threadsafe(ws.send_text(msg), _event_loop)
        except Exception:
            _ws_clients.discard(ws)


generation_queue = GenerationQueue(
    engine_manager=engine_manager,
    project_manager=project_manager,
    voice_registry=voice_registry,
    cache_manager=cache_manager,
    on_update=_broadcast_progress,
)


@app.on_event("startup")
async def _on_startup() -> None:
    global _event_loop
    _event_loop = asyncio.get_running_loop()


class ProjectCreateReq(BaseModel):
    project_name: str
    project_id: Optional[str] = None
    language: str = "vi"
    voice_id: str = "Xuân Vĩnh"
    engine: str = "vieneu_v3turbo"
    sample_rate: int = 48000
    script_with_emotions: str = ""


class ScriptApplyReq(BaseModel):
    script_with_emotions: str
    line_mode: bool = True


class SentenceUpdateReq(BaseModel):
    original_text: Optional[str] = None
    spoken_text: Optional[str] = None
    emotion: Optional[str] = None
    style: Optional[str] = None
    voice_id: Optional[str] = None
    speed: Optional[float] = None
    volume: Optional[float] = None
    pitch: Optional[float] = None
    pause_after: Optional[float] = None
    locked: Optional[bool] = None


class QueueStartReq(BaseModel):
    project_id: str
    sentence_ids: Optional[List[str]] = None
    force_regenerate: bool = False
    only_failed_or_pending: bool = False
    device: str = "auto"
    allow_cpu_fallback: bool = False
    release_vram_on_done: bool = False
    context_mode: bool = False
    context_group_size: int = 3


class PronunciationReq(BaseModel):
    term: str
    pronunciation: str


@app.get("/api/health")
def api_health() -> Dict[str, Any]:
    return {"app": APP_NAME, "version": APP_VERSION, "status": "ok"}


@app.get("/api/system/status")
def api_system_status() -> Dict[str, Any]:
    return {
        "engine_status": engine_manager.get_status(),
        "system": get_system_status(),
        "cache": cache_manager.stats(),
        "queue": generation_queue.state.to_dict(),
    }


@app.post("/api/system/release-vram")
def api_release_vram() -> Dict[str, Any]:
    return {"system": engine_manager.unload_all()}


@app.get("/api/tags")
def api_tags() -> Dict[str, Any]:
    return {
        "emotions": sorted(EMOTION_TAGS),
        "styles": sorted(STYLE_TAGS),
        "nonverbal": sorted(NONVERBAL_TAGS),
        "technical": ["slow", "fast", "speed:0.9", "speed:1.1", "pause:0.3", "pause:0.5", "pause:1.0", "reset"],
    }


@app.get("/api/engines")
def api_list_engines() -> List[Dict[str, Any]]:
    return engine_manager.list_engines()


@app.post("/api/engines/load")
def api_load_engine(engine_id: str = "vieneu_v3turbo", device: str = "auto") -> Dict[str, Any]:
    eng = engine_manager.ensure_loaded(engine_id=engine_id, device=device)
    return {"loaded": eng.is_loaded(), "presets": eng.list_preset_voices(), "capabilities": eng.get_capabilities().to_dict()}


@app.get("/api/engines/{engine_id}/presets")
def api_engine_presets(engine_id: str) -> List[Dict[str, Any]]:
    eng = engine_manager.get_engine(engine_id)
    if engine_id == "kokoro_en" or not eng.is_loaded():
        presets = eng.list_preset_voices()
        if presets:
            return presets
        return [
            {"voice_id": "Xuân Vĩnh", "label": "Xuân Vĩnh [Preset]", "engine": engine_id},
            {"voice_id": "Hải Đăng", "label": "Hải Đăng [Preset]", "engine": engine_id},
            {"voice_id": "Thanh Bình", "label": "Thanh Bình [Preset]", "engine": engine_id},
            {"voice_id": "Ngọc Huyền", "label": "Ngọc Huyền [Preset]", "engine": engine_id},
            {"voice_id": "Trúc Ly", "label": "Trúc Ly [Preset]", "engine": engine_id},
            {"voice_id": "Đoan Trang", "label": "Đoan Trang [Preset]", "engine": engine_id},
        ]
    return eng.list_preset_voices()


# ── Voice Registry ─────────────────────────────────────────────────────────────
@app.get("/api/voices")
def api_list_voices() -> List[Dict[str, Any]]:
    return [v.to_dict() for v in voice_registry.list_profiles()]


@app.post("/api/voices/clone")
async def api_clone_voice(
    voice_name: str = Form(...),
    consent_confirmed: bool = Form(...),
    language: str = Form("vi"),
    description: str = Form(""),
    transcript: str = Form(""),
    compatible_engine: str = Form("vieneu_v3turbo"),
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Định dạng audio không hỗ trợ: {ext}")
    content = await file.read()
    if len(content) > MAX_UPLOAD_AUDIO_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File vượt quá {MAX_UPLOAD_AUDIO_MB} MB.")

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        profile = voice_registry.create_cloned_profile(
            voice_name=voice_name,
            ref_audio_path=tmp_path,
            consent_confirmed=consent_confirmed,
            language=language,
            description=description,
            transcript=transcript,
            compatible_engine=compatible_engine,
        )
        return profile.to_dict()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        tmp_path.unlink(missing_ok=True)


@app.post("/api/voices/{voice_id}/emotion")
async def api_add_emotion_ref(
    voice_id: str,
    emotion: str = Form(...),
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Định dạng audio không hỗ trợ: {ext}")
    content = await file.read()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        prof = voice_registry.add_emotion_reference(voice_id, emotion, tmp_path)
        return prof.to_dict()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        tmp_path.unlink(missing_ok=True)


@app.get("/api/voices/{voice_id}/preview")
def api_preview_voice(voice_id: str) -> FileResponse:
    prof = voice_registry.get_profile(voice_id)
    if not prof.reference_audio or not Path(prof.reference_audio).exists():
        raise HTTPException(status_code=404, detail="Không có file audio tham chiếu.")
    return FileResponse(prof.reference_audio, media_type="audio/wav")


@app.delete("/api/voices/{voice_id}")
def api_delete_voice(voice_id: str) -> Dict[str, str]:
    voice_registry.delete_profile(voice_id)
    return {"status": "deleted", "voice_id": voice_id}


# ── Pronunciation ──────────────────────────────────────────────────────────────
@app.get("/api/pronunciation")
def api_get_pronunciation() -> Dict[str, str]:
    return pronunciation_dict.entries


@app.post("/api/pronunciation")
def api_set_pronunciation(req: PronunciationReq) -> Dict[str, str]:
    pronunciation_dict.set_term(req.term, req.pronunciation)
    return pronunciation_dict.entries


@app.delete("/api/pronunciation/{term}")
def api_delete_pronunciation(term: str) -> Dict[str, str]:
    pronunciation_dict.remove_term(term)
    return pronunciation_dict.entries


# ── Projects ───────────────────────────────────────────────────────────────────
@app.get("/api/projects")
def api_list_projects() -> List[Dict[str, Any]]:
    return project_manager.list_projects()


@app.post("/api/projects")
def api_create_project(req: ProjectCreateReq) -> Dict[str, Any]:
    return project_manager.create_project(
        project_name=req.project_name,
        project_id=req.project_id,
        language=req.language,
        voice_id=req.voice_id,
        engine=req.engine,
        sample_rate=req.sample_rate,
        script_with_emotions=req.script_with_emotions,
    )


@app.get("/api/projects/{project_id}")
def api_get_project(project_id: str) -> Dict[str, Any]:
    try:
        return project_manager.load_project(project_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/projects/{project_id}/script")
def api_apply_script(project_id: str, req: ScriptApplyReq) -> Dict[str, Any]:
    proj = project_manager.load_project(project_id)
    project_manager.apply_script(
        proj,
        req.script_with_emotions,
        line_mode=req.line_mode,
        pronunciation_dict=pronunciation_dict,
    )
    return project_manager.save_project(proj)


@app.post("/api/script/preview-parse")
def api_preview_parse(req: ScriptApplyReq) -> Dict[str, Any]:
    parsed = parse_script(req.script_with_emotions, line_mode=req.line_mode)
    d = parsed.to_dict()
    # Ước lượng sơ bộ trước khi tạo (ghi nhãn rõ estimated)
    est_words = sum(len(s.clean_text.split()) for s in parsed.sentences)
    d["estimated_duration_sec"] = round(est_words / 2.6, 1)
    return d


@app.put("/api/projects/{project_id}/sentences/{sentence_id}")
def api_update_sentence(project_id: str, sentence_id: str, req: SentenceUpdateReq) -> Dict[str, Any]:
    proj = project_manager.update_sentence(project_id, sentence_id, req.model_dump(exclude_none=True))
    project_manager.recompute_timeline_only(project_id)
    return project_manager.load_project(project_id)


@app.get("/api/projects/{project_id}/segments/{sentence_id}/audio")
def api_get_segment_audio(project_id: str, sentence_id: str) -> FileResponse:
    p_dir = project_manager.project_dir(project_id)
    wav_p = p_dir / "segments" / f"{sentence_id}.wav"
    if not wav_p.exists():
        raise HTTPException(status_code=404, detail="Chưa có audio cho câu này.")
    return FileResponse(wav_p, media_type="audio/wav")


@app.get("/api/projects/{project_id}/waveform")
def api_get_waveform(project_id: str, bins: int = 240) -> Dict[str, Any]:
    out_wav = OUTPUT_DIR / project_id / "narration.wav"
    if out_wav.exists():
        return {"source": "narration.wav", "peaks": compute_waveform_peaks(out_wav, num_bins=bins)}
    return {"source": None, "peaks": []}


@app.get("/api/projects/{project_id}/narration.wav")
def api_get_narration_wav(project_id: str) -> FileResponse:
    wav_p = OUTPUT_DIR / project_id / "narration.wav"
    if not wav_p.exists():
        raise HTTPException(status_code=404, detail="Chưa xuất narration.wav.")
    return FileResponse(wav_p, media_type="audio/wav", filename=f"{project_id}_narration.wav")


@app.post("/api/projects/{project_id}/export")
def api_export_project(project_id: str, export_mp3: bool = True) -> Dict[str, Any]:
    try:
        return project_manager.build_and_export_all(project_id, export_mp3=export_mp3)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/projects/{project_id}/download/{filename}")
def api_download_export_file(project_id: str, filename: str) -> FileResponse:
    allowed = {
        "narration.wav",
        "narration.mp3",
        "timeline.json",
        "timeline_simple.json",
        "subtitles.srt",
        "subtitles.vtt",
        "script.txt",
        "script_with_emotions.txt",
    }
    if filename not in allowed:
        raise HTTPException(status_code=400, detail="Tên file không hợp lệ.")
    target = (OUTPUT_DIR / project_id / filename).resolve()
    if not target.exists():
        raise HTTPException(status_code=404, detail="File chưa được xuất.")
    return FileResponse(target, filename=filename)


# ── Queue ──────────────────────────────────────────────────────────────────────
@app.post("/api/queue/start")
def api_queue_start(req: QueueStartReq) -> Dict[str, Any]:
    try:
        job_id = generation_queue.start_job(
            project_id=req.project_id,
            sentence_ids=req.sentence_ids,
            force_regenerate=req.force_regenerate,
            only_failed_or_pending=req.only_failed_or_pending,
            device=req.device,
            allow_cpu_fallback=req.allow_cpu_fallback,
            release_vram_on_done=req.release_vram_on_done,
            context_mode=req.context_mode,
            context_group_size=req.context_group_size,
        )
        return {"job_id": job_id, "state": generation_queue.state.to_dict()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/queue/pause")
def api_queue_pause() -> Dict[str, Any]:
    return generation_queue.pause()


@app.post("/api/queue/resume")
def api_queue_resume() -> Dict[str, Any]:
    return generation_queue.resume()


@app.post("/api/queue/cancel")
def api_queue_cancel() -> Dict[str, Any]:
    return generation_queue.cancel()


@app.get("/api/queue/status")
def api_queue_status() -> Dict[str, Any]:
    return generation_queue.state.to_dict()


@app.post("/api/cache/clear")
def api_cache_clear() -> Dict[str, Any]:
    removed = cache_manager.clear()
    return {"removed_files": removed, "stats": cache_manager.stats()}


@app.websocket("/ws/progress")
async def ws_progress(websocket: WebSocket) -> None:
    global _event_loop
    if _event_loop is None:
        _event_loop = asyncio.get_running_loop()
    await websocket.accept()
    _ws_clients.add(websocket)
    try:
        await websocket.send_text(
            json.dumps({"type": "queue_progress", "data": generation_queue.state.to_dict()}, ensure_ascii=False)
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        _ws_clients.discard(websocket)
    except Exception:
        _ws_clients.discard(websocket)


if WEB_DIR.exists():
    app.mount("/web", StaticFiles(directory=str(WEB_DIR)), name="web")


@app.get("/")
def root_index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")
