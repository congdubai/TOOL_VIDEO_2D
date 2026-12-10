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
    BASE_DIR,
    DEFAULT_SAMPLE_RATE,
    MAX_UPLOAD_AUDIO_MB,
    OUTPUT_DIR,
    WEB_DIR,
)
from core.audio_processor import compute_waveform_peaks, postprocess_segment_audio, write_wav
from core.cache_manager import CacheManager
from core.emotion_adapter import adapt_emotion_for_engine
from core.narration_settings import (
    is_emotion_engine_enabled,
    load_narration_settings,
    save_narration_settings,
)
from core.emotion_profiles import (
    CORE_25_EMOTIONS,
    list_core_25_profiles,
    load_emotion_profiles,
    reset_emotion_profiles,
    save_emotion_profiles,
    update_emotion_profile,
)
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
        "core_25_emotions": list(CORE_25_EMOTIONS),
        "emotions": sorted(EMOTION_TAGS),
        "styles": sorted(STYLE_TAGS),
        "nonverbal": sorted(NONVERBAL_TAGS),
        "technical": [
            "pause=0.5", "pause=1.0", "pause=2.0",
            "slow", "fast", "normal", "emphasis", "soft", "strong", "reset",
            "speed=1.05", "pitch=-1", "volume=0.9",
        ],
        "profiles": load_emotion_profiles(),
    }


class EmotionProfilePatchReq(BaseModel):
    speed: Optional[float] = None
    pitch_semitones: Optional[float] = None
    energy: Optional[float] = None
    volume: Optional[float] = None
    sentence_pause: Optional[float] = None
    phrase_pause: Optional[float] = None
    emphasis: Optional[float] = None
    dynamic_range: Optional[float] = None
    whisper_mode: Optional[bool] = None
    description: Optional[str] = None


class EmotionProfilesImportReq(BaseModel):
    profiles: Dict[str, Dict[str, Any]]


class NarrationSettingsReq(BaseModel):
    emotion_engine_enabled: Optional[bool] = None
    default_speed: Optional[float] = None
    pause_scale: Optional[float] = None


@app.get("/api/narration-settings")
def api_get_narration_settings() -> Dict[str, Any]:
    return load_narration_settings()


@app.put("/api/narration-settings")
def api_put_narration_settings(req: NarrationSettingsReq) -> Dict[str, Any]:
    return save_narration_settings(req.model_dump(exclude_none=True))


class VoicePreviewReq(BaseModel):
    text: str
    emotion: str = "neutral"
    style: str = "narrator"
    engine_id: str = "kokoro_en"
    voice_id: Optional[str] = None
    speed: float = 1.0
    pitch_semitones: Optional[float] = None
    volume: float = 1.0
    compare_neutral: bool = True
    device: str = "auto"


@app.get("/api/emotion-profiles")
def api_get_emotion_profiles() -> Dict[str, Any]:
    return {
        "core_25": list(CORE_25_EMOTIONS),
        "profiles": load_emotion_profiles(),
        "core_list": list_core_25_profiles(),
    }


@app.put("/api/emotion-profiles/{emotion_id}")
def api_update_emotion_profile(emotion_id: str, req: EmotionProfilePatchReq) -> Dict[str, Any]:
    updated = update_emotion_profile(emotion_id, req.model_dump(exclude_none=True))
    return {"profile": updated, "profiles": load_emotion_profiles()}


@app.post("/api/emotion-profiles/reset")
def api_reset_emotion_profiles() -> Dict[str, Any]:
    profiles = reset_emotion_profiles()
    return {"profiles": profiles, "core_list": list_core_25_profiles(profiles)}


@app.get("/api/emotion-profiles/export")
def api_export_emotion_profiles() -> JSONResponse:
    return JSONResponse(
        content={"version": "2.0", "core_emotions": list(CORE_25_EMOTIONS), "profiles": load_emotion_profiles()},
        headers={"Content-Disposition": 'attachment; filename="emotion_profiles.json"'},
    )


@app.post("/api/emotion-profiles/import")
def api_import_emotion_profiles(req: EmotionProfilesImportReq) -> Dict[str, Any]:
    save_emotion_profiles(req.profiles)
    profiles = load_emotion_profiles()
    return {"ok": True, "profiles": profiles, "core_list": list_core_25_profiles(profiles)}


@app.post("/api/voice-preview")
def api_voice_preview(req: VoicePreviewReq) -> Dict[str, Any]:
    clean_text = (req.text or "").strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Vui lòng nhập câu cần nghe thử.")

    eng = engine_manager.get_engine(req.engine_id)
    caps = eng.get_capabilities()
    ref_audio: Optional[Path] = None
    preset_voice: Optional[str] = req.voice_id
    emotion_refs: Dict[str, str] = {}
    if req.voice_id:
        try:
            prof = voice_registry.get_profile(req.voice_id)
            if prof.reference_audio:
                ref_audio = Path(prof.reference_audio)
            emotion_refs = prof.emotion_references
            preset_voice = prof.preset_voice_id if prof.is_preset else None
        except (FileNotFoundError, ValueError):
            pass

    preview_dir = BASE_DIR / ".cache" / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    import uuid

    def _render_one(emo_name: str, spd: float, pst: Optional[float], vol: float) -> Dict[str, Any]:
        plan = adapt_emotion_for_engine(
            spoken_text=clean_text,
            emotion=emo_name,
            style=req.style,
            nonverbal_tags=[],
            speed=spd,
            volume=vol,
            pitch=1.0,
            pitch_semitones=pst,
            capabilities=caps,
            default_ref_audio=ref_audio,
            emotion_references=emotion_refs,
        )
        synth_kwargs: Dict[str, Any] = {}
        if plan.speed_method == "native_model":
            synth_kwargs["speed"] = plan.applied_speed
        res = engine_manager.synthesize(
            engine_id=req.engine_id,
            device=req.device,
            allow_cpu_fallback=True,
            text=plan.text_for_engine,
            voice_id=preset_voice if plan.selected_ref_audio is None else None,
            ref_audio=plan.selected_ref_audio,
            **synth_kwargs,
        )
        post_speed = plan.applied_speed if plan.speed_method == "ffmpeg_atempo" else 1.0
        proc_audio, proc_sr = postprocess_segment_audio(
            res.audio,
            res.sample_rate,
            target_sr=DEFAULT_SAMPLE_RATE,
            speed=post_speed,
            volume=plan.effective_volume,
            trim_silence=True,
            pitch_semitones=plan.effective_pitch_semitones,
            energy=plan.effective_energy,
            dynamic_range=plan.dynamic_range,
            emphasis_boost=plan.emphasis_boost,
            whisper_mode=plan.whisper_mode,
        )
        fname = f"preview_{uuid.uuid4().hex[:10]}.wav"
        fpath = preview_dir / fname
        n_samples = write_wav(fpath, proc_audio, proc_sr)
        return {
            "filename": fname,
            "url": f"api/voice-preview/file/{fname}",
            "duration": round(n_samples / proc_sr, 3) if proc_sr > 0 else 0.0,
            "requested_emotion": plan.requested_emotion,
            "applied_emotion": plan.applied_emotion,
            "emotion_method": plan.emotion_method,
            "applied_speed": plan.applied_speed,
            "effective_pitch_semitones": plan.effective_pitch_semitones,
            "effective_volume": plan.effective_volume,
            "whisper_mode": plan.whisper_mode,
            "warnings": plan.warnings,
        }

    if not is_emotion_engine_enabled():
        # Emotion Engine tắt: nghe thử giọng gốc (chỉ tốc độ narration), không nhân đôi speed profile
        styled = _render_one("neutral", 1.0, 0.0, 1.0)
        return {"preview": styled, "baseline": None, "capabilities": caps.to_dict(), "emotion_engine_enabled": False}
    styled = _render_one(req.emotion, req.speed, req.pitch_semitones, req.volume)
    baseline = _render_one("neutral", 1.0, 0.0, 1.0) if req.compare_neutral and req.emotion != "neutral" else None
    return {"preview": styled, "baseline": baseline, "capabilities": caps.to_dict(), "emotion_engine_enabled": True}


@app.get("/api/voice-preview/file/{filename}")
def api_get_voice_preview_file(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    fpath = BASE_DIR / ".cache" / "previews" / safe_name
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy file nghe thử.")
    return FileResponse(fpath, media_type="audio/wav")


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
