"""Cấu hình mặc định và đường dẫn cho toàn bộ pipeline render video."""

from pathlib import Path

# Thư mục gốc dự án
BASE_DIR: Path = Path(__file__).resolve().parent
ASSETS_DIR: Path = BASE_DIR / "assets"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
MODELS_DIR: Path = BASE_DIR / "models"
CACHE_DIR: Path = BASE_DIR / "cache"
CACHE_IMAGES_DIR: Path = CACHE_DIR / "images"
OUTPUT_DIR: Path = BASE_DIR / "output"

# Tạo sẵn các thư mục cần thiết
for _dir in (FONTS_DIR, MODELS_DIR, CACHE_IMAGES_DIR, OUTPUT_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Tham số video mặc định
DEFAULT_RESOLUTION: str = "1920x1080"
DEFAULT_FPS: int = 30
DEFAULT_SEED: int = 12345
DEFAULT_TRANSITION: str = "cut"
DEFAULT_TRANSITION_DURATION: float = 0.5

# Hệ số overscan cho ảnh nền (lớn hơn khung hình 20% để zoom/pan không lộ viền)
BACKGROUND_OVERSCAN: float = 1.20

# Tham số camera
CAMERA_ZOOM_FACTOR: float = 1.12  # Mức zoom tối đa khi slow_zoom_in / slow_zoom_out
CAMERA_PAN_CROP_SCALE: float = 1.05  # Tỉ lệ khung crop khi pan so với đầu ra

# Cấu hình sinh ảnh SDXL (sử dụng ở Mốc 2)
SDXL_MODEL_PATH: Path = MODELS_DIR / "sdxl_base_1.0.safetensors"
SDXL_GEN_WIDTH: int = 1344
SDXL_GEN_HEIGHT: int = 768
SDXL_STEPS: int = 25
SDXL_GUIDANCE_SCALE: float = 7.5

# Cấu hình nhân vật (sử dụng ở Mốc 3)
POSES_FILE: Path = BASE_DIR / "poses.json"
CHARACTER_LINE_COLOR: tuple[int, int, int, int] = (20, 22, 28, 255)
CHARACTER_HEAD_FILL: tuple[int, int, int, int] = (252, 252, 255, 255)
CHARACTER_HEAD_SHADOW: tuple[int, int, int, int] = (224, 228, 238, 255)
CHARACTER_SHIRT_COLOR: tuple[int, int, int, int] = (242, 198, 72, 255)
CHARACTER_SHIRT_SHADOW: tuple[int, int, int, int] = (212, 162, 48, 255)
CHARACTER_SHADOW_COLOR: tuple[int, int, int, int] = (10, 14, 24, 110)
CHARACTER_LINE_WIDTH: int = 9
CHARACTER_OUTLINE_WIDTH: int = 6
CHARACTER_SUPERSAMPLE: int = 4
CHARACTER_BASE_HEIGHT: int = 350

# Cấu hình hậu kỳ (sử dụng ở Mốc 4)
ENABLE_VIGNETTE: bool = True
VIGNETTE_STRENGTH: float = 0.35
ENABLE_FILM_GRAIN: bool = False
FILM_GRAIN_STRENGTH: float = 0.03
ENABLE_COLOR_GRADE: bool = False

