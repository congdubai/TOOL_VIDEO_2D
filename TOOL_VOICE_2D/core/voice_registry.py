"""Quản lý thư viện giọng nói (Voice Registry) và hồ sơ giọng clone theo cảm xúc."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from voice_config import ALLOWED_AUDIO_EXTENSIONS, DEFAULT_SENTENCE_PAUSE_SEC, VOICES_DIR
from core.audio_processor import inspect_audio_quality, read_audio, trim_edge_silence, write_wav

SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{2,64}$")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_")
    return s[:48] or "voice_profile"


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class VoiceProfile:
    voice_id: str
    voice_name: str
    language: str = "vi"
    description: str = ""
    reference_audio: Optional[str] = None
    reference_audio_hash: Optional[str] = None
    reference_transcript: str = ""
    compatible_engine: str = "vieneu_v3turbo"
    model_version: str = "v3-turbo"
    is_preset: bool = False
    preset_voice_id: Optional[str] = None
    emotion_references: Dict[str, str] = field(default_factory=dict)
    default_speed: float = 1.0
    default_pause: float = DEFAULT_SENTENCE_PAUSE_SEC
    consent_confirmed: bool = False
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "voice_id": self.voice_id,
            "voice_name": self.voice_name,
            "language": self.language,
            "description": self.description,
            "reference_audio": self.reference_audio,
            "reference_audio_hash": self.reference_audio_hash,
            "reference_transcript": self.reference_transcript,
            "compatible_engine": self.compatible_engine,
            "model_version": self.model_version,
            "is_preset": self.is_preset,
            "preset_voice_id": self.preset_voice_id,
            "emotion_references": dict(self.emotion_references),
            "default_speed": self.default_speed,
            "default_pause": self.default_pause,
            "consent_confirmed": self.consent_confirmed,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VoiceProfile":
        return cls(
            voice_id=data["voice_id"],
            voice_name=data["voice_name"],
            language=data.get("language", "vi"),
            description=data.get("description", ""),
            reference_audio=data.get("reference_audio"),
            reference_audio_hash=data.get("reference_audio_hash"),
            reference_transcript=data.get("reference_transcript", ""),
            compatible_engine=data.get("compatible_engine", "vieneu_v3turbo"),
            model_version=data.get("model_version", "v3-turbo"),
            is_preset=bool(data.get("is_preset", False)),
            preset_voice_id=data.get("preset_voice_id"),
            emotion_references=dict(data.get("emotion_references") or {}),
            default_speed=float(data.get("default_speed", 1.0)),
            default_pause=float(data.get("default_pause", DEFAULT_SENTENCE_PAUSE_SEC)),
            consent_confirmed=bool(data.get("consent_confirmed", False)),
            created_at=data.get("created_at", _now_iso()),
            updated_at=data.get("updated_at", _now_iso()),
            metadata=dict(data.get("metadata") or {}),
        )


class VoiceRegistry:
    """Quản lý thư mục voices/ với hồ sơ giọng clone và emotion references."""

    def __init__(self, voices_dir: Path = VOICES_DIR) -> None:
        self.voices_dir = Path(voices_dir)
        self.voices_dir.mkdir(parents=True, exist_ok=True)

    def _profile_dir(self, voice_id: str) -> Path:
        if not SAFE_ID_RE.match(voice_id):
            raise ValueError(f"Voice ID không hợp lệ: {voice_id}")
        resolved = (self.voices_dir / voice_id).resolve()
        if resolved.parent != self.voices_dir.resolve():
            raise ValueError("Đường dẫn voice profile không hợp lệ.")
        return resolved

    def list_profiles(self) -> List[VoiceProfile]:
        profiles: List[VoiceProfile] = []
        for p_dir in sorted(self.voices_dir.iterdir()):
            prof_file = p_dir / "profile.json"
            if p_dir.is_dir() and prof_file.exists():
                try:
                    data = json.loads(prof_file.read_text(encoding="utf-8"))
                    profiles.append(VoiceProfile.from_dict(data))
                except Exception:
                    continue
        return profiles

    def get_profile(self, voice_id: str) -> VoiceProfile:
        prof_file = self._profile_dir(voice_id) / "profile.json"
        if not prof_file.exists():
            raise FileNotFoundError(f"Không tìm thấy voice profile '{voice_id}'.")
        return VoiceProfile.from_dict(json.loads(prof_file.read_text(encoding="utf-8")))

    def _save_profile(self, profile: VoiceProfile) -> VoiceProfile:
        p_dir = self._profile_dir(profile.voice_id)
        p_dir.mkdir(parents=True, exist_ok=True)
        profile.updated_at = _now_iso()
        prof_file = p_dir / "profile.json"
        tmp = p_dir / "profile.json.tmp"
        tmp.write_text(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(prof_file)
        return profile

    def create_cloned_profile(
        self,
        *,
        voice_name: str,
        ref_audio_path: Path,
        consent_confirmed: bool,
        voice_id: Optional[str] = None,
        language: str = "vi",
        description: str = "",
        transcript: str = "",
        compatible_engine: str = "vieneu_v3turbo",
        trim_silence: bool = True,
    ) -> VoiceProfile:
        if not consent_confirmed:
            raise PermissionError(
                "Bắt buộc xác nhận bạn là chủ sở hữu giọng nói hoặc có sự đồng ý/quyền sử dụng hợp pháp trước khi tạo hồ sơ clone."
            )
        src = Path(ref_audio_path)
        if not src.exists():
            raise FileNotFoundError(f"Không tìm thấy file giọng mẫu: {src}")
        if src.suffix.lower() not in ALLOWED_AUDIO_EXTENSIONS:
            raise ValueError(f"Định dạng audio không hỗ trợ: {src.suffix}")

        quality = inspect_audio_quality(src)
        if not quality["valid"]:
            raise ValueError("Audio tham chiếu không đạt chuẩn: " + "; ".join(quality["warnings"]))

        vid = voice_id or _slugify(voice_name)
        if not SAFE_ID_RE.match(vid):
            vid = _slugify(vid)
        p_dir = self._profile_dir(vid)
        p_dir.mkdir(parents=True, exist_ok=True)

        # Chuẩn hóa nhẹ về WAV mono giữ nguyên sample rate gốc (tối thiểu 24kHz nếu cần)
        arr, sr = read_audio(src, target_sr=None, mono=True)
        if trim_silence:
            arr = trim_edge_silence(arr, sr)
        dst_wav = p_dir / "neutral.wav"
        write_wav(dst_wav, arr, sr)

        profile = VoiceProfile(
            voice_id=vid,
            voice_name=voice_name.strip(),
            language=language,
            description=description.strip(),
            reference_audio=str(dst_wav),
            reference_audio_hash=_file_sha256(dst_wav),
            reference_transcript=transcript.strip(),
            compatible_engine=compatible_engine,
            is_preset=False,
            emotion_references={"neutral": str(dst_wav)},
            consent_confirmed=True,
            metadata={"quality_report": quality},
        )
        return self._save_profile(profile)

    def add_emotion_reference(
        self,
        voice_id: str,
        emotion: str,
        ref_audio_path: Path,
        trim_silence: bool = True,
    ) -> VoiceProfile:
        profile = self.get_profile(voice_id)
        emo = re.sub(r"[^a-z0-9_-]+", "_", emotion.strip().lower()).strip("_")
        if not emo:
            raise ValueError("Tên cảm xúc không hợp lệ.")
        quality = inspect_audio_quality(ref_audio_path)
        if not quality["valid"]:
            raise ValueError("Audio cảm xúc không đạt chuẩn: " + "; ".join(quality["warnings"]))

        p_dir = self._profile_dir(voice_id)
        arr, sr = read_audio(ref_audio_path, target_sr=None, mono=True)
        if trim_silence:
            arr = trim_edge_silence(arr, sr)
        dst_wav = p_dir / f"{emo}.wav"
        write_wav(dst_wav, arr, sr)

        profile.emotion_references[emo] = str(dst_wav)
        if emo == "neutral" or not profile.reference_audio:
            profile.reference_audio = str(dst_wav)
            profile.reference_audio_hash = _file_sha256(dst_wav)
        return self._save_profile(profile)

    def rename_profile(self, voice_id: str, new_name: str) -> VoiceProfile:
        profile = self.get_profile(voice_id)
        profile.voice_name = new_name.strip()
        return self._save_profile(profile)

    def delete_profile(self, voice_id: str) -> None:
        p_dir = self._profile_dir(voice_id)
        if p_dir.exists():
            shutil.rmtree(p_dir)

    def export_profile_zip(self, voice_id: str, out_zip: Path) -> Path:
        p_dir = self._profile_dir(voice_id)
        if not p_dir.exists():
            raise FileNotFoundError(f"Không tìm thấy voice profile '{voice_id}'.")
        out_zip = Path(out_zip)
        out_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for f in p_dir.rglob("*"):
                if f.is_file():
                    zf.write(f, arcname=f.relative_to(p_dir))
        return out_zip

    def import_profile_zip(self, zip_path: Path, voice_id: Optional[str] = None) -> VoiceProfile:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if "profile.json" not in zf.namelist():
                raise ValueError("File zip thiếu profile.json.")
            data = json.loads(zf.read("profile.json").decode("utf-8"))
            vid = voice_id or data.get("voice_id") or "imported_voice"
            if not SAFE_ID_RE.match(vid):
                vid = _slugify(vid)
            p_dir = self._profile_dir(vid)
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

        profile = VoiceProfile.from_dict(json.loads((p_dir / "profile.json").read_text(encoding="utf-8")))
        profile.voice_id = vid
        if profile.reference_audio:
            ref_name = Path(profile.reference_audio).name
            if (p_dir / ref_name).exists():
                profile.reference_audio = str(p_dir / ref_name)
        new_emos = {}
        for k, v in profile.emotion_references.items():
            fn = Path(v).name
            if (p_dir / fn).exists():
                new_emos[k] = str(p_dir / fn)
        profile.emotion_references = new_emos
        return self._save_profile(profile)

