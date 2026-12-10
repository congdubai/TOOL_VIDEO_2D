"""Hàng đợi xử lý TTS nền (batch_size=1, hỗ trợ pause/resume/cancel/retry/cache)."""
from __future__ import annotations

import logging
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from voice_config import DEFAULT_SAMPLE_RATE
from core.audio_processor import postprocess_segment_audio, write_wav
from core.cache_manager import CacheManager
from core.context_aligner import align_sentences_in_wav
from core.emotion_adapter import adapt_emotion_for_engine
from core.narration_settings import effective_speed, is_emotion_engine_enabled
from core.project_manager import ProjectManager
from core.voice_registry import VoiceRegistry
from engines.engine_manager import EngineManager

logger = logging.getLogger("TOOL_VOICE_2D.GenerationQueue")


@dataclass
class QueueState:
    job_id: Optional[str] = None
    project_id: Optional[str] = None
    running: bool = False
    paused: bool = False
    cancelled: bool = False
    total: int = 0
    completed: int = 0
    failed: int = 0
    current_sentence_id: Optional[str] = None
    started_at: float = 0.0
    elapsed_sec: float = 0.0
    eta_sec: float = 0.0
    last_error: str = ""
    logs: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        remaining = max(0, self.total - self.completed - self.failed)
        return {
            "job_id": self.job_id,
            "project_id": self.project_id,
            "running": self.running,
            "paused": self.paused,
            "cancelled": self.cancelled,
            "total": self.total,
            "completed": self.completed,
            "failed": self.failed,
            "remaining": remaining,
            "current_sentence_id": self.current_sentence_id,
            "elapsed_sec": round(self.elapsed_sec, 1),
            "eta_sec": round(self.eta_sec, 1),
            "last_error": self.last_error,
            "logs": list(self.logs[-30:]),
        }


class GenerationQueue:
    """Điều phối worker tạo giọng đọc từng câu an toàn cho GPU 6 GB VRAM."""

    def __init__(
        self,
        *,
        engine_manager: EngineManager,
        project_manager: ProjectManager,
        voice_registry: VoiceRegistry,
        cache_manager: CacheManager,
        on_update: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self.engine_manager = engine_manager
        self.project_manager = project_manager
        self.voice_registry = voice_registry
        self.cache_manager = cache_manager
        self.on_update = on_update
        self.state = QueueState()
        self._lock = threading.Lock()
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._worker: Optional[threading.Thread] = None

    def _emit(self) -> None:
        if self.on_update:
            try:
                self.on_update(self.state.to_dict())
            except Exception:
                pass

    def _log(self, msg: str) -> None:
        self.state.logs.append(msg)
        if len(self.state.logs) > 200:
            self.state.logs = self.state.logs[-200:]
        logger.info(msg)

    def start_job(
        self,
        *,
        project_id: str,
        sentence_ids: Optional[List[str]] = None,
        force_regenerate: bool = False,
        only_failed_or_pending: bool = False,
        device: str = "auto",
        allow_cpu_fallback: bool = False,
        release_vram_on_done: bool = False,
        context_mode: bool = False,
        context_group_size: int = 3,
    ) -> str:
        with self._lock:
            if self.state.running:
                raise RuntimeError("Đang có một tác vụ render giọng nói khác đang chạy.")
            proj = self.project_manager.load_project(project_id)
            targets: List[str] = []
            for s in proj.get("sentences", []):
                if s.get("locked"):
                    continue
                if sentence_ids is not None and s["id"] not in sentence_ids:
                    continue
                if only_failed_or_pending and s.get("status") == "completed":
                    continue
                targets.append(s["id"])

            job_id = uuid.uuid4().hex[:10]
            self.state = QueueState(
                job_id=job_id,
                project_id=project_id,
                running=True,
                paused=False,
                cancelled=False,
                total=len(targets),
                started_at=time.perf_counter(),
            )
            self._pause_event.set()
            self._log(f"Bắt đầu job {job_id} cho project '{project_id}' ({len(targets)} câu).")
            self._emit()

            self._worker = threading.Thread(
                target=self._run_worker,
                args=(
                    project_id,
                    targets,
                    force_regenerate,
                    device,
                    allow_cpu_fallback,
                    release_vram_on_done,
                    context_mode,
                    context_group_size,
                ),
                daemon=True,
            )
            self._worker.start()
            return job_id

    def pause(self) -> Dict[str, Any]:
        self.state.paused = True
        self._pause_event.clear()
        self._log("Đã tạm dừng hàng đợi.")
        self._emit()
        return self.state.to_dict()

    def resume(self) -> Dict[str, Any]:
        self.state.paused = False
        self._pause_event.set()
        self._log("Đã tiếp tục hàng đợi.")
        self._emit()
        return self.state.to_dict()

    def cancel(self) -> Dict[str, Any]:
        self.state.cancelled = True
        self.state.paused = False
        self._pause_event.set()
        self._log("Đã yêu cầu hủy hàng đợi (các câu đã hoàn thành vẫn được giữ lại).")
        self._emit()
        return self.state.to_dict()

    def _synthesize_one_sentence(
        self,
        *,
        proj: Dict[str, Any],
        sentence: Dict[str, Any],
        force_regenerate: bool,
        device: str,
        allow_cpu_fallback: bool,
    ) -> None:
        pid = proj["project_id"]
        p_dir = self.project_manager.project_dir(pid)
        sr = int(proj.get("audio_settings", {}).get("sample_rate", DEFAULT_SAMPLE_RATE))
        engine_id = sentence.get("engine") or proj.get("engine", "vieneu_v3turbo")

        eng = self.engine_manager.get_engine(engine_id)
        caps = eng.get_capabilities()

        voice_id = sentence.get("voice_id") or proj.get("voice_id")
        ref_audio: Optional[Path] = None
        ref_hash = ""
        ref_transcript = ""
        emotion_refs: Dict[str, str] = {}
        preset_voice: Optional[str] = voice_id

        try:
            prof = self.voice_registry.get_profile(voice_id)
            if prof.reference_audio:
                ref_audio = Path(prof.reference_audio)
            ref_hash = prof.reference_audio_hash or ""
            ref_transcript = prof.reference_transcript
            emotion_refs = prof.emotion_references
            preset_voice = prof.preset_voice_id if prof.is_preset else None
        except (FileNotFoundError, ValueError):
            # Dùng trực tiếp preset voice của engine (ví dụ: "Bình (nam miền Bắc)")
            pass

        plan = adapt_emotion_for_engine(
            spoken_text=sentence.get("spoken_text") or sentence["original_text"],
            emotion=sentence.get("emotion", "neutral"),
            style=sentence.get("style", "narrator"),
            nonverbal_tags=list(sentence.get("nonverbal_tags") or []),
            speed=float(sentence.get("speed", 1.0)),
            volume=float(sentence.get("volume", 1.0)),
            pitch=float(sentence.get("pitch", 1.0)),
            pitch_semitones=sentence.get("pitch_semitones"),
            emphasis_active=bool(sentence.get("emphasis_active", False)),
            capabilities=caps,
            default_ref_audio=ref_audio,
            emotion_references=emotion_refs,
        )

        seg_rel = f"segments/{sentence['id']}.wav"
        seg_abs = p_dir / seg_rel

        cache_params = {
            "engine": engine_id,
            "model_version": caps.model_version,
            "voice_id": voice_id,
            "ref_audio": str(plan.selected_ref_audio) if plan.selected_ref_audio else "",
            "ref_hash": ref_hash,
            "ref_transcript": ref_transcript,
            "text": plan.text_for_engine,
            "speed": plan.applied_speed,
            "speed_method": plan.speed_method,
            "volume": plan.effective_volume,
            "pitch": plan.effective_pitch,
            "pitch_semitones": plan.effective_pitch_semitones,
            "energy": plan.effective_energy,
            "dynamic_range": plan.dynamic_range,
            "emphasis_boost": plan.emphasis_boost,
            "whisper_mode": plan.whisper_mode,
            "sample_rate": sr,
            "seed": sentence.get("seed"),
        }
        cache_key = self.cache_manager.compute_key(cache_params)

        sentence["model_name"] = caps.display_name
        sentence["model_version"] = caps.model_version
        sentence["language"] = proj.get("language", "vi")
        sentence["requested_emotion"] = plan.requested_emotion
        sentence["applied_emotion"] = plan.applied_emotion
        sentence["emotion_method"] = plan.emotion_method
        sentence["requested_speed"] = plan.requested_speed
        sentence["applied_speed"] = plan.applied_speed
        sentence["speed_method"] = plan.speed_method

        if not force_regenerate:
            cached = self.cache_manager.get(cache_key)
            if cached is not None:
                seg_abs.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cached, seg_abs)
                sentence["audio_file"] = seg_rel
                sentence["status"] = "completed"
                sentence["error_message"] = ""
                sentence["warnings"] = plan.warnings
                return

        synth_kwargs: Dict[str, Any] = {}
        if plan.speed_method == "native_model":
            synth_kwargs["speed"] = plan.applied_speed

        res = self.engine_manager.synthesize(
            engine_id=engine_id,
            device=device,
            allow_cpu_fallback=allow_cpu_fallback,
            text=plan.text_for_engine,
            voice_id=preset_voice if plan.selected_ref_audio is None else None,
            ref_audio=plan.selected_ref_audio,
            **synth_kwargs,
        )

        post_speed = plan.applied_speed if plan.speed_method == "ffmpeg_atempo" else 1.0
        proc_audio, proc_sr = postprocess_segment_audio(
            res.audio,
            res.sample_rate,
            target_sr=sr,
            speed=post_speed,
            volume=plan.effective_volume,
            trim_silence=True,
            pitch_semitones=plan.effective_pitch_semitones,
            energy=plan.effective_energy,
            dynamic_range=plan.dynamic_range,
            emphasis_boost=plan.emphasis_boost,
            whisper_mode=plan.whisper_mode,
        )
        n_samples = write_wav(seg_abs, proc_audio, proc_sr)
        if n_samples <= 0:
            raise RuntimeError("Audio đầu ra rỗng (0 samples).")

        self.cache_manager.put(cache_key, seg_abs, metadata=cache_params)
        sentence["audio_file"] = seg_rel
        sentence["samples"] = n_samples
        sentence["duration"] = round(n_samples / proc_sr, 6)
        sentence["status"] = "completed"
        sentence["error_message"] = ""
        sentence["warnings"] = plan.warnings + res.warnings

    def _synthesize_context_group(
        self,
        *,
        proj: Dict[str, Any],
        group_sentences: List[Dict[str, Any]],
        device: str,
        allow_cpu_fallback: bool,
    ) -> None:
        """Context Mode: tạo audio cho cụm nhiều câu rồi dùng forced alignment tách từng câu."""
        pid = proj["project_id"]
        p_dir = self.project_manager.project_dir(pid)
        sr = int(proj.get("audio_settings", {}).get("sample_rate", DEFAULT_SAMPLE_RATE))
        lang = proj.get("language", "vi")
        engine_id = group_sentences[0].get("engine") or proj.get("engine", "vieneu_v3turbo")
        eng = self.engine_manager.get_engine(engine_id)
        caps = eng.get_capabilities()

        voice_id = group_sentences[0].get("voice_id") or proj.get("voice_id")
        ref_audio: Optional[Path] = None
        preset_voice: Optional[str] = voice_id
        try:
            prof = self.voice_registry.get_profile(voice_id)
            if prof.reference_audio:
                ref_audio = Path(prof.reference_audio)
            preset_voice = prof.preset_voice_id if prof.is_preset else None
        except (FileNotFoundError, ValueError):
            pass

        texts = [s.get("spoken_text") or s["original_text"] for s in group_sentences]
        joined_text = " ".join(texts)
        avg_speed = float(group_sentences[0].get("speed", 1.0))
        if not is_emotion_engine_enabled():
            avg_speed = effective_speed(avg_speed)

        synth_kwargs: Dict[str, Any] = {}
        speed_method = "native_model" if (caps.supports_speed_control and abs(avg_speed - 1.0) > 0.01) else ("ffmpeg_atempo" if abs(avg_speed - 1.0) > 0.01 else "none")
        if speed_method == "native_model":
            synth_kwargs["speed"] = avg_speed

        res = self.engine_manager.synthesize(
            engine_id=engine_id,
            device=device,
            allow_cpu_fallback=allow_cpu_fallback,
            text=joined_text,
            voice_id=preset_voice if ref_audio is None else None,
            ref_audio=ref_audio,
            **synth_kwargs,
        )
        post_speed = avg_speed if speed_method == "ffmpeg_atempo" else 1.0
        proc_audio, proc_sr = postprocess_segment_audio(
            res.audio, res.sample_rate, target_sr=sr, speed=post_speed, trim_silence=True
        )
        group_wav = p_dir / "segments" / f"_ctx_{group_sentences[0]['id']}.wav"
        total_samples = write_wav(group_wav, proc_audio, proc_sr)

        bounds = align_sentences_in_wav(group_wav, texts, proc_sr, total_samples, language=lang)
        for s, (s0, s1) in zip(group_sentences, bounds):
            seg_rel = f"segments/{s['id']}.wav"
            seg_abs = p_dir / seg_rel
            chunk = proc_audio[s0:s1]
            n_samples = write_wav(seg_abs, chunk, proc_sr)
            s["audio_file"] = seg_rel
            s["samples"] = n_samples
            s["duration"] = round(n_samples / proc_sr, 6)
            s["status"] = "completed"
            s["error_message"] = ""
            s["model_name"] = caps.display_name
            s["model_version"] = caps.model_version
            s["language"] = lang
            s["requested_emotion"] = s.get("emotion", "neutral")
            s["applied_emotion"] = "context_prosody"
            s["emotion_method"] = "context_mode"
            s["requested_speed"] = float(s.get("speed", 1.0))
            s["applied_speed"] = avg_speed
            s["speed_method"] = speed_method
            s["warnings"] = ["Context Mode: sử dụng forced alignment (faster-whisper) để tách câu từ cụm."]
        group_wav.unlink(missing_ok=True)

    def _run_worker(
        self,
        project_id: str,
        target_ids: List[str],
        force_regenerate: bool,
        device: str,
        allow_cpu_fallback: bool,
        release_vram_on_done: bool,
        context_mode: bool = False,
        context_group_size: int = 3,
    ) -> None:
        try:
            if context_mode and len(target_ids) > 1:
                gsize = max(2, min(5, int(context_group_size)))
                for start_idx in range(0, len(target_ids), gsize):
                    self._pause_event.wait()
                    if self.state.cancelled:
                        break
                    chunk_ids = target_ids[start_idx : start_idx + gsize]
                    proj = self.project_manager.load_project(project_id)
                    group = [s for s in proj.get("sentences", []) if s["id"] in chunk_ids and not s.get("locked")]
                    if not group:
                        continue
                    self.state.current_sentence_id = f"{group[0]['id']}..{group[-1]['id']}"
                    for s in group:
                        s["status"] = "generating"
                    self.project_manager.save_project(proj)
                    self._emit()
                    try:
                        self._synthesize_context_group(
                            proj=proj,
                            group_sentences=group,
                            device=device,
                            allow_cpu_fallback=allow_cpu_fallback,
                        )
                        self.state.completed += len(group)
                    except Exception as exc:
                        for s in group:
                            s["status"] = "failed"
                            s["error_message"] = str(exc)
                        self.state.failed += len(group)
                        self.state.last_error = str(exc)
                    self.project_manager.save_project(proj)
                    self.project_manager.recompute_timeline_only(project_id)
                    self.state.elapsed_sec = time.perf_counter() - self.state.started_at
                    self._emit()
                return

            for idx, sid in enumerate(target_ids):
                self._pause_event.wait()
                if self.state.cancelled:
                    break

                self.state.current_sentence_id = sid
                proj = self.project_manager.load_project(project_id)
                sentence = next((s for s in proj.get("sentences", []) if s["id"] == sid), None)
                if sentence is None or sentence.get("locked"):
                    continue

                sentence["status"] = "generating"
                self.project_manager.save_project(proj)
                self._emit()

                try:
                    self._synthesize_one_sentence(
                        proj=proj,
                        sentence=sentence,
                        force_regenerate=force_regenerate,
                        device=device,
                        allow_cpu_fallback=allow_cpu_fallback,
                    )
                    self.state.completed += 1
                    self._log(f"Hoàn thành {sid} ({sentence.get('duration', 0):.2f}s).")
                except Exception as exc:
                    sentence["status"] = "failed"
                    sentence["error_message"] = str(exc)
                    self.state.failed += 1
                    self.state.last_error = f"{sid}: {exc}"
                    self._log(f"Lỗi tại {sid}: {exc}")

                self.project_manager.save_project(proj)
                try:
                    self.project_manager.recompute_timeline_only(project_id)
                except Exception as tl_exc:
                    self._log(f"Cảnh báo khi cập nhật timeline tạm: {tl_exc}")

                done_cnt = self.state.completed + self.state.failed
                elapsed = time.perf_counter() - self.state.started_at
                self.state.elapsed_sec = elapsed
                if done_cnt > 0:
                    avg = elapsed / done_cnt
                    self.state.eta_sec = avg * max(0, self.state.total - done_cnt)
                self._emit()

            if release_vram_on_done:
                self.engine_manager.unload_all()
                self._log("Đã tự động giải phóng VRAM sau khi hoàn tất hàng đợi.")
        except Exception as fatal_exc:
            self.state.last_error = f"Lỗi hàng đợi: {fatal_exc}"
            self._log(self.state.last_error)
            logger.exception("Lỗi không mong muốn trong _run_worker")
        finally:
            self.state.running = False
            self.state.current_sentence_id = None
            self.state.elapsed_sec = time.perf_counter() - self.state.started_at
            self._emit()
