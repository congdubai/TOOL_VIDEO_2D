"""Quản lý Project (lưu atomic, mở lại, sao chép, tiếp tục, xuất đầy đủ đầu ra)."""
from __future__ import annotations

import json
import re
import shutil
import threading
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import soundfile as sf

from voice_config import (
    DEFAULT_PARAGRAPH_PAUSE_SEC,
    DEFAULT_SAMPLE_RATE,
    DEFAULT_SENTENCE_PAUSE_SEC,
    OUTPUT_DIR,
    PROJECTS_DIR,
)
from core.audio_processor import concat_segments_streaming, export_mp3_from_wav
from core.pronunciation import PronunciationDictionary
from core.script_parser import parse_script
from core.subtitle_exporter import export_plain_txt, export_srt, export_vtt
from core.text_normalizer import normalize_for_speech
from core.timeline_engine import build_sample_timeline, save_timeline_files

SAFE_PROJECT_RE = re.compile(r"^[a-zA-Z0-9_-]{2,64}$")
_FILE_LOCK = threading.RLock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_")
    return s[:48] or "voice_project"


def _atomic_write_json(path: Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    with _FILE_LOCK:
        tmp.write_text(payload, encoding="utf-8")
        for attempt in range(6):
            try:
                tmp.replace(path)
                return
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.03)


@dataclass
class SentenceItem:
    id: str
    index: int
    original_text: str
    spoken_text: str
    voice_id: str
    emotion: str = "neutral"
    style: str = "narrator"
    speed: float = 1.0
    volume: float = 1.0
    pitch: float = 1.0
    pause_after: float = DEFAULT_SENTENCE_PAUSE_SEC
    nonverbal_tags: List[str] = field(default_factory=list)
    engine: str = "vieneu_v3turbo"
    model_name: str = "VieNeu-TTS v3 Turbo (48kHz)"
    model_version: str = "v3-turbo"
    language: str = "vi"
    requested_emotion: str = "neutral"
    applied_emotion: str = "neutral"
    emotion_method: str = "none"
    requested_speed: float = 1.0
    applied_speed: float = 1.0
    speed_method: str = "none"
    seed: Optional[int] = None
    audio_file: Optional[str] = None
    samples: int = 0
    duration: float = 0.0
    start_sample: int = 0
    end_sample: int = 0
    start: float = 0.0
    end: float = 0.0
    status: str = "pending"  # pending | generating | completed | failed | locked
    locked: bool = False
    error_message: str = ""
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "index": self.index,
            "original_text": self.original_text,
            "spoken_text": self.spoken_text,
            "voice_id": self.voice_id,
            "emotion": self.emotion,
            "style": self.style,
            "speed": self.speed,
            "volume": self.volume,
            "pitch": self.pitch,
            "pause_after": self.pause_after,
            "nonverbal_tags": list(self.nonverbal_tags),
            "engine": self.engine,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "language": self.language,
            "requested_emotion": self.requested_emotion,
            "applied_emotion": self.applied_emotion,
            "emotion_method": self.emotion_method,
            "requested_speed": self.requested_speed,
            "applied_speed": self.applied_speed,
            "speed_method": self.speed_method,
            "seed": self.seed,
            "audio_file": self.audio_file,
            "samples": self.samples,
            "duration": self.duration,
            "start_sample": self.start_sample,
            "end_sample": self.end_sample,
            "start": self.start,
            "end": self.end,
            "status": self.status,
            "locked": self.locked,
            "error_message": self.error_message,
            "warnings": list(self.warnings),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SentenceItem":
        return cls(
            id=d["id"],
            index=int(d["index"]),
            original_text=d["original_text"],
            spoken_text=d.get("spoken_text", d["original_text"]),
            voice_id=d.get("voice_id", "default"),
            emotion=d.get("emotion", "neutral"),
            style=d.get("style", "narrator"),
            speed=float(d.get("speed", 1.0)),
            volume=float(d.get("volume", 1.0)),
            pitch=float(d.get("pitch", 1.0)),
            pause_after=float(d.get("pause_after", DEFAULT_SENTENCE_PAUSE_SEC)),
            nonverbal_tags=list(d.get("nonverbal_tags") or []),
            engine=d.get("engine", "vieneu_v3turbo"),
            model_name=d.get("model_name", d.get("engine", "vieneu_v3turbo")),
            model_version=d.get("model_version", "v3-turbo"),
            language=d.get("language", "vi"),
            requested_emotion=d.get("requested_emotion", d.get("emotion", "neutral")),
            applied_emotion=d.get("applied_emotion", "neutral"),
            emotion_method=d.get("emotion_method", "none"),
            requested_speed=float(d.get("requested_speed", d.get("speed", 1.0))),
            applied_speed=float(d.get("applied_speed", d.get("speed", 1.0))),
            speed_method=d.get("speed_method", "none"),
            seed=d.get("seed"),
            audio_file=d.get("audio_file"),
            samples=int(d.get("samples", 0)),
            duration=float(d.get("duration", 0.0)),
            start_sample=int(d.get("start_sample", 0)),
            end_sample=int(d.get("end_sample", 0)),
            start=float(d.get("start", 0.0)),
            end=float(d.get("end", 0.0)),
            status=d.get("status", "pending"),
            locked=bool(d.get("locked", False)),
            error_message=d.get("error_message", ""),
            warnings=list(d.get("warnings") or []),
        )


class ProjectManager:
    """Quản lý vòng đời dự án TOOL_VOICE_2D."""

    def __init__(
        self,
        projects_dir: Path = PROJECTS_DIR,
        output_dir: Path = OUTPUT_DIR,
    ) -> None:
        self.projects_dir = Path(projects_dir)
        self.output_dir = Path(output_dir)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def project_dir(self, project_id: str) -> Path:
        if not SAFE_PROJECT_RE.match(project_id):
            raise ValueError(f"Project ID không hợp lệ: {project_id}")
        resolved = (self.projects_dir / project_id).resolve()
        if resolved.parent != self.projects_dir.resolve():
            raise ValueError("Đường dẫn project không hợp lệ.")
        return resolved

    def list_projects(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in sorted(self.projects_dir.iterdir()):
            meta_file = p / "project.json"
            if p.is_dir() and meta_file.exists():
                try:
                    data = json.loads(meta_file.read_text(encoding="utf-8"))
                    out.append(data)
                except Exception:
                    continue
        return out

    def create_project(
        self,
        *,
        project_name: str,
        project_id: Optional[str] = None,
        language: str = "vi",
        voice_id: str = "Xuân Vĩnh",
        engine: str = "vieneu_v3turbo",
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        script_with_emotions: str = "",
    ) -> Dict[str, Any]:
        pid = project_id or _slugify(project_name)
        if not SAFE_PROJECT_RE.match(pid):
            pid = _slugify(pid)
        p_dir = self.project_dir(pid)
        for sub in ("segments", "cache", "output", "logs"):
            (p_dir / sub).mkdir(parents=True, exist_ok=True)

        now = _now_iso()
        project_data: Dict[str, Any] = {
            "project_id": pid,
            "project_name": project_name.strip(),
            "language": language,
            "voice_id": voice_id,
            "engine": engine,
            "model_version": "v3-turbo" if engine == "vieneu_v3turbo" else "v3-nano",
            "audio_settings": {
                "sample_rate": int(sample_rate),
                "channels": 1,
                "default_sentence_pause": DEFAULT_SENTENCE_PAUSE_SEC,
                "default_paragraph_pause": DEFAULT_PARAGRAPH_PAUSE_SEC,
                "mp3_bitrate": "192k",
            },
            "script_with_emotions": script_with_emotions,
            "sentences": [],
            "invalid_tags": [],
            "created_at": now,
            "updated_at": now,
        }
        if script_with_emotions.strip():
            self.apply_script(project_data, script_with_emotions)
        self.save_project(project_data)
        return project_data

    def load_project(self, project_id: str) -> Dict[str, Any]:
        p_dir = self.project_dir(project_id)
        meta_file = p_dir / "project.json"
        if not meta_file.exists():
            raise FileNotFoundError(f"Không tìm thấy project '{project_id}'.")
        with _FILE_LOCK:
            return json.loads(meta_file.read_text(encoding="utf-8"))

    def save_project(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        pid = project_data["project_id"]
        p_dir = self.project_dir(pid)
        p_dir.mkdir(parents=True, exist_ok=True)
        project_data["updated_at"] = _now_iso()

        _atomic_write_json(p_dir / "project.json", project_data)
        (p_dir / "script_with_emotions.txt").write_text(
            project_data.get("script_with_emotions", ""),
            encoding="utf-8",
        )
        plain_lines = [s.get("original_text", "") for s in project_data.get("sentences", [])]
        (p_dir / "script.txt").write_text("\n".join(plain_lines), encoding="utf-8")
        _atomic_write_json(p_dir / "sentence_settings.json", project_data.get("sentences", []))
        return project_data

    def apply_script(
        self,
        project_data: Dict[str, Any],
        script_with_emotions: str,
        *,
        line_mode: bool = True,
        pronunciation_dict: Optional[PronunciationDictionary] = None,
    ) -> Dict[str, Any]:
        lang = project_data.get("language", "vi")
        pdict = pronunciation_dict or PronunciationDictionary(language=lang)
        audio_cfg = project_data.get("audio_settings", {})
        parsed = parse_script(
            script_with_emotions,
            line_mode=line_mode,
            default_sentence_pause=float(audio_cfg.get("default_sentence_pause", DEFAULT_SENTENCE_PAUSE_SEC)),
            default_paragraph_pause=float(audio_cfg.get("default_paragraph_pause", DEFAULT_PARAGRAPH_PAUSE_SEC)),
        )

        existing_by_id = {s["id"]: s for s in project_data.get("sentences", [])}
        new_sentences: List[Dict[str, Any]] = []
        default_voice = project_data.get("voice_id", "Xuân Vĩnh")
        engine = project_data.get("engine", "vieneu_v3turbo")
        model_ver = project_data.get("model_version", "v3-turbo")

        for ps in parsed.sentences:
            prev = existing_by_id.get(ps.id)
            spoken = normalize_for_speech(ps.clean_text, pdict, language=lang)
            if (
                prev
                and prev.get("locked")
                and prev.get("original_text") == ps.original_text
                and prev.get("emotion") == ps.emotion
            ):
                new_sentences.append(prev)
                continue

            item = SentenceItem(
                id=ps.id,
                index=ps.index,
                original_text=ps.original_text,
                spoken_text=spoken,
                voice_id=prev.get("voice_id", default_voice) if prev else default_voice,
                emotion=ps.emotion,
                style=ps.style,
                speed=ps.speed,
                volume=ps.volume,
                pitch=ps.pitch,
                pause_after=ps.pause_after,
                nonverbal_tags=ps.nonverbal_tags,
                engine=engine,
                model_version=model_ver,
                language=lang,
                requested_emotion=ps.emotion,
                requested_speed=ps.speed,
                warnings=ps.warnings,
            )
            new_sentences.append(item.to_dict())

        project_data["script_with_emotions"] = script_with_emotions
        project_data["sentences"] = new_sentences
        project_data["invalid_tags"] = parsed.invalid_tags
        return project_data

    def update_sentence(self, project_id: str, sentence_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        proj = self.load_project(project_id)
        lang = proj.get("language", "vi")
        pdict = PronunciationDictionary(language=lang)
        found = False
        for s in proj.get("sentences", []):
            if s["id"] == sentence_id:
                found = True
                if "locked" in updates:
                    s["locked"] = bool(updates["locked"])
                    if s["locked"] and s.get("status") == "completed":
                        s["status"] = "locked"
                    elif not s["locked"] and s.get("status") == "locked":
                        s["status"] = "completed"
                for k in ("emotion", "style", "voice_id", "speed", "volume", "pitch", "pause_after"):
                    if k in updates and updates[k] is not None:
                        s[k] = updates[k]
                if "original_text" in updates and updates["original_text"] is not None:
                    s["original_text"] = str(updates["original_text"]).strip()
                    s["spoken_text"] = normalize_for_speech(s["original_text"], pdict, language=lang)
                    if not s.get("locked"):
                        s["status"] = "pending"
                if "spoken_text" in updates and updates["spoken_text"] is not None:
                    s["spoken_text"] = str(updates["spoken_text"]).strip()
                    if not s.get("locked"):
                        s["status"] = "pending"
                break
        if not found:
            raise KeyError(f"Không tìm thấy câu '{sentence_id}'.")
        return self.save_project(proj)

    def rename_project(self, project_id: str, new_name: str) -> Dict[str, Any]:
        proj = self.load_project(project_id)
        proj["project_name"] = new_name.strip()
        return self.save_project(proj)

    def clone_project(self, project_id: str, new_project_id: str, new_name: str) -> Dict[str, Any]:
        src_dir = self.project_dir(project_id)
        dst_dir = self.project_dir(new_project_id)
        if dst_dir.exists():
            raise FileExistsError(f"Project '{new_project_id}' đã tồn tại.")
        shutil.copytree(src_dir, dst_dir)
        proj = self.load_project(new_project_id)
        proj["project_id"] = new_project_id
        proj["project_name"] = new_name.strip()
        proj["created_at"] = _now_iso()
        return self.save_project(proj)

    def export_project_zip(self, project_id: str, out_zip: Path) -> Path:
        p_dir = self.project_dir(project_id)
        out_zip = Path(out_zip)
        out_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for f in p_dir.rglob("*"):
                if f.is_file():
                    zf.write(f, arcname=f.relative_to(p_dir))
        return out_zip

    def import_project_zip(self, zip_path: Path, project_id: Optional[str] = None) -> Dict[str, Any]:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if "project.json" not in zf.namelist():
                raise ValueError("File zip thiếu project.json.")
            data = json.loads(zf.read("project.json").decode("utf-8"))
            pid = project_id or data.get("project_id") or "imported_project"
            if not SAFE_PROJECT_RE.match(pid):
                pid = _slugify(pid)
            p_dir = self.project_dir(pid)
            p_dir.mkdir(parents=True, exist_ok=True)
            for member in zf.infolist():
                if member.is_dir():
                    continue
                target = (p_dir / member.filename).resolve()
                if not str(target).startswith(str(p_dir.resolve())):
                    raise ValueError("Phát hiện path traversal trong file zip.")
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src_f, open(target, "wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f)
        proj = self.load_project(pid)
        proj["project_id"] = pid
        return self.save_project(proj)

    def recompute_timeline_only(self, project_id: str) -> Dict[str, Any]:
        """Tính lại start/end sample của các câu đã hoàn thành mà không cần render lại."""
        proj = self.load_project(project_id)
        p_dir = self.project_dir(project_id)
        sr = int(proj.get("audio_settings", {}).get("sample_rate", DEFAULT_SAMPLE_RATE))

        cursor = 0
        entries: List[Dict[str, Any]] = []
        for s in proj.get("sentences", []):
            rel = s.get("audio_file")
            if not rel:
                continue
            wav_p = p_dir / rel
            if not wav_p.exists():
                continue
            info = sf.info(str(wav_p))
            n_samples = int(info.frames)
            pause_samples = max(0, int(round(float(s.get("pause_after", 0.0)) * sr)))

            s["samples"] = n_samples
            s["duration"] = round(n_samples / sr, 6)
            s["start_sample"] = cursor
            s["end_sample"] = cursor + n_samples
            s["start"] = round(s["start_sample"] / sr, 6)
            s["end"] = round(s["end_sample"] / sr, 6)
            cursor = s["end_sample"] + pause_samples

            entries.append(
                {
                    "id": s["id"],
                    "index": s["index"],
                    "original_text": s["original_text"],
                    "spoken_text": s["spoken_text"],
                    "model_name": s.get("model_name", proj.get("engine")),
                    "model_version": s.get("model_version", proj.get("model_version")),
                    "language": s.get("language", proj.get("language", "vi")),
                    "emotion": s.get("emotion", "neutral"),
                    "requested_emotion": s.get("requested_emotion", s.get("emotion", "neutral")),
                    "applied_emotion": s.get("applied_emotion", "neutral"),
                    "emotion_method": s.get("emotion_method", "none"),
                    "style": s.get("style", "narrator"),
                    "speed": s.get("applied_speed", s.get("speed", 1.0)),
                    "requested_speed": s.get("requested_speed", s.get("speed", 1.0)),
                    "applied_speed": s.get("applied_speed", s.get("speed", 1.0)),
                    "speed_method": s.get("speed_method", "none"),
                    "warnings": s.get("warnings", []),
                    "audio_file": rel,
                    "start_sample": s["start_sample"],
                    "end_sample": s["end_sample"],
                    "pause_samples": pause_samples,
                }
            )

        timeline = build_sample_timeline(
            project_id=proj["project_id"],
            project_name=proj["project_name"],
            language=proj.get("language", "vi"),
            voice_id=proj.get("voice_id", ""),
            engine=proj.get("engine", "vieneu_v3turbo"),
            audio_file="narration.wav",
            sample_rate=sr,
            sentence_entries=entries,
        )
        _atomic_write_json(p_dir / "timeline.json", timeline)
        self.save_project(proj)
        return timeline

    def build_and_export_all(self, project_id: str, export_mp3: bool = True) -> Dict[str, Any]:
        """Ghép audio hoàn chỉnh (streaming), tính timeline theo samples thật và xuất đầy đủ file."""
        proj = self.load_project(project_id)
        p_dir = self.project_dir(project_id)
        sr = int(proj.get("audio_settings", {}).get("sample_rate", DEFAULT_SAMPLE_RATE))
        mp3_bitrate = str(proj.get("audio_settings", {}).get("mp3_bitrate", "192k"))

        sentences = proj.get("sentences", [])
        incomplete = [
            s["id"]
            for s in sentences
            if s.get("status") not in ("completed", "locked") or not s.get("audio_file") or not (p_dir / s["audio_file"]).exists()
        ]
        if incomplete:
            raise RuntimeError(
                f"Chưa thể xuất timeline hoàn chỉnh vì còn {len(incomplete)} câu chưa tạo xong: {', '.join(incomplete[:5])}"
            )

        seg_items = [((p_dir / s["audio_file"]), float(s.get("pause_after", 0.0))) for s in sentences]

        out_bundle = self.output_dir / project_id
        out_segs = out_bundle / "segments"
        out_segs.mkdir(parents=True, exist_ok=True)
        narration_wav = out_bundle / "narration.wav"

        records = concat_segments_streaming(seg_items, narration_wav, sample_rate=sr)

        entries: List[Dict[str, Any]] = []
        for s, rec in zip(sentences, records):
            src_seg = p_dir / s["audio_file"]
            dst_seg = out_segs / f"{s['id']}.wav"
            shutil.copy2(src_seg, dst_seg)

            s["start_sample"] = rec["start_sample"]
            s["end_sample"] = rec["end_sample"]
            s["samples"] = rec["speech_samples"]
            s["start"] = round(rec["start_sample"] / sr, 6)
            s["end"] = round(rec["end_sample"] / sr, 6)
            s["duration"] = round(rec["speech_samples"] / sr, 6)

            entries.append(
                {
                    "id": s["id"],
                    "index": s["index"],
                    "original_text": s["original_text"],
                    "spoken_text": s["spoken_text"],
                    "model_name": s.get("model_name", proj.get("engine")),
                    "model_version": s.get("model_version", proj.get("model_version")),
                    "language": s.get("language", proj.get("language", "vi")),
                    "emotion": s.get("emotion", "neutral"),
                    "requested_emotion": s.get("requested_emotion", s.get("emotion", "neutral")),
                    "applied_emotion": s.get("applied_emotion", "neutral"),
                    "emotion_method": s.get("emotion_method", "none"),
                    "style": s.get("style", "narrator"),
                    "speed": s.get("applied_speed", s.get("speed", 1.0)),
                    "requested_speed": s.get("requested_speed", s.get("speed", 1.0)),
                    "applied_speed": s.get("applied_speed", s.get("speed", 1.0)),
                    "speed_method": s.get("speed_method", "none"),
                    "warnings": s.get("warnings", []),
                    "audio_file": f"segments/{s['id']}.wav",
                    "start_sample": rec["start_sample"],
                    "end_sample": rec["end_sample"],
                    "pause_samples": rec["pause_samples"],
                }
            )

        timeline = build_sample_timeline(
            project_id=proj["project_id"],
            project_name=proj["project_name"],
            language=proj.get("language", "vi"),
            voice_id=proj.get("voice_id", ""),
            engine=proj.get("engine", "vieneu_v3turbo"),
            audio_file="narration.wav",
            sample_rate=sr,
            sentence_entries=entries,
        )

        # Kiểm chứng tổng số samples khớp narration.wav
        wav_info = sf.info(str(narration_wav))
        if int(wav_info.frames) != int(timeline["total_samples"]):
            raise AssertionError(
                f"Sai lệch tổng samples giữa WAV ({wav_info.frames}) và timeline ({timeline['total_samples']})."
            )

        save_timeline_files(timeline, out_bundle / "timeline.json", out_bundle / "timeline_simple.json")
        export_srt(timeline, out_bundle / "subtitles.srt")
        export_vtt(timeline, out_bundle / "subtitles.vtt")
        export_plain_txt(timeline, out_bundle / "script.txt")
        (out_bundle / "script_with_emotions.txt").write_text(
            proj.get("script_with_emotions", ""), encoding="utf-8"
        )
        _atomic_write_json(
            out_bundle / "project_metadata.json",
            {
                "project_id": proj["project_id"],
                "project_name": proj["project_name"],
                "engine": proj.get("engine"),
                "voice_id": proj.get("voice_id"),
                "sample_rate": sr,
                "mp3_note": "Timeline được căn cứ trên narration.wav (MP3 có thể có encoder delay nhỏ).",
                "exported_at": _now_iso(),
            },
        )

        narration_mp3 = None
        if export_mp3:
            narration_mp3 = export_mp3_from_wav(narration_wav, out_bundle / "narration.mp3", bitrate=mp3_bitrate)

        # Đồng bộ bản sao vào project/output/
        proj_out = p_dir / "output"
        proj_out.mkdir(parents=True, exist_ok=True)
        for fn in ("timeline.json", "timeline_simple.json", "subtitles.srt", "subtitles.vtt"):
            shutil.copy2(out_bundle / fn, proj_out / fn)

        self.save_project(proj)
        return {
            "output_dir": str(out_bundle),
            "narration_wav": str(narration_wav),
            "narration_mp3": str(narration_mp3) if narration_mp3 else None,
            "timeline_json": str(out_bundle / "timeline.json"),
            "timeline_simple_json": str(out_bundle / "timeline_simple.json"),
            "subtitles_srt": str(out_bundle / "subtitles.srt"),
            "subtitles_vtt": str(out_bundle / "subtitles.vtt"),
            "duration": timeline["duration"],
            "total_samples": timeline["total_samples"],
        }
