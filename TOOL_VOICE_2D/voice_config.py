"""Cấu hình trung tâm cho TOOL_VOICE_2D V1."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VOICES_DIR = Path(os.environ.get("TOOL_VOICE_2D_VOICES_DIR", BASE_DIR / "voices"))
MODELS_DIR = Path(os.environ.get("TOOL_VOICE_2D_MODELS_DIR", BASE_DIR / "models"))
PROJECTS_DIR = Path(os.environ.get("TOOL_VOICE_2D_PROJECTS_DIR", BASE_DIR / "projects"))
OUTPUT_DIR = Path(os.environ.get("TOOL_VOICE_2D_OUTPUT_DIR", BASE_DIR / "output"))
CACHE_DIR = Path(os.environ.get("TOOL_VOICE_2D_CACHE_DIR", BASE_DIR / ".cache"))
SCHEMAS_DIR = BASE_DIR / "schemas"
EXAMPLES_DIR = BASE_DIR / "examples"
DOCS_DIR = BASE_DIR / "docs"
WEB_DIR = BASE_DIR / "web"

for _d in (VOICES_DIR, MODELS_DIR, PROJECTS_DIR, OUTPUT_DIR, CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

APP_NAME = "TOOL_VOICE_2D"
APP_VERSION = "1.0.0"

# Thiết lập âm thanh mặc định cho pipeline sản xuất video
DEFAULT_SAMPLE_RATE = 48000
SUPPORTED_SAMPLE_RATES = (22050, 24000, 44100, 48000)
DEFAULT_CHANNELS = 1
DEFAULT_SENTENCE_PAUSE_SEC = 0.25
DEFAULT_PARAGRAPH_PAUSE_SEC = 0.60

# Giới hạn tối ưu cho GPU mục tiêu RTX 4050 6 GB VRAM
TARGET_GPU_NAME = "NVIDIA RTX 4050"
TARGET_VRAM_MB = 6144
DEFAULT_BATCH_SIZE = 1
DEFAULT_MAX_CACHE_MB = 2048

# Bảo mật tải lên & máy chủ local
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}
MAX_UPLOAD_AUDIO_MB = 50
MIN_REF_AUDIO_SEC = 2.0
RECOMMENDED_REF_AUDIO_MIN_SEC = 3.0
RECOMMENDED_REF_AUDIO_MAX_SEC = 10.0
MAX_REF_AUDIO_SEC = 30.0

