"""Cấu hình mặc định và đường dẫn cho toàn bộ pipeline render video."""

from pathlib import Path

# Thư mục gốc dự án
BASE_DIR: Path = Path(__file__).resolve().parent
ASSETS_DIR: Path = BASE_DIR / "assets"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
MODELS_DIR: Path = BASE_DIR / "models"
CACHE_DIR: Path = BASE_DIR / "cache"
CACHE_IMAGES_DIR: Path = CACHE_DIR / "images"
CACHE_SPRITES_DIR: Path = CACHE_DIR / "sprites"
CACHE_SCENES_DIR: Path = CACHE_DIR / "scenes"
OUTPUT_DIR: Path = BASE_DIR / "output"
GALLERY_DIR: Path = OUTPUT_DIR / "gallery"
STYLE_FILE: Path = BASE_DIR / "style.json"

# Tạo sẵn các thư mục cần thiết
for _dir in (FONTS_DIR, MODELS_DIR, CACHE_IMAGES_DIR, CACHE_SPRITES_DIR, CACHE_SCENES_DIR, OUTPUT_DIR, GALLERY_DIR):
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
SDXL_LORA_PATH: Path | None = None
SDXL_LORA_SCALE: float = 0.8
SDXL_GEN_WIDTH: int = 1344
SDXL_GEN_HEIGHT: int = 768
SDXL_STEPS: int = 25
SDXL_GUIDANCE_SCALE: float = 7.5

# Cấu hình sinh sprite nhân vật Hybrid (sprite_gen.py)
CHARACTERS_FILE: Path = BASE_DIR / "characters.json"
SPRITE_GEN_SIZE: int = 768
SPRITE_GEN_STEPS: int = 25
SPRITE_HEAD_HEIGHT_RATIO: float = 0.34
SPRITE_TORSO_HEIGHT_RATIO: float = 0.28

# Cấu hình nhân vật Hybrid (character.py + pycairo)
POSES_FILE: Path = BASE_DIR / "poses.json"
CHARACTER_LINE_COLOR: tuple[int, int, int, int] = (20, 22, 28, 255)
CHARACTER_LIMB_WIDTH: float = 8.0
CHARACTER_SHADOW_COLOR: tuple[int, int, int, int] = (10, 14, 24, 110)
CHARACTER_AMBIENT_TINT_STRENGTH: float = 0.16
CHARACTER_BASE_HEIGHT: int = 360
CHARACTER_JUMP_HEIGHT: float = 95.0

# Cấu hình hậu kỳ & parallax (sử dụng ở Mốc 4)
ENABLE_PARALLAX: bool = True
PARALLAX_FAR_SPEED: float = 0.72
PARALLAX_NEAR_SPEED: float = 1.15

ENABLE_VIGNETTE: bool = True
VIGNETTE_STRENGTH: float = 0.32
ENABLE_FILM_GRAIN: bool = False
FILM_GRAIN_STRENGTH: float = 0.025
ENABLE_COLOR_GRADE: bool = True
COLOR_GRADE_CONTRAST: float = 1.04
COLOR_GRADE_SATURATION: float = 1.06
ENABLE_LIP_SYNC: bool = True
ENABLE_GPU_RENDER: bool = True

# Cấu hình phụ đề (sử dụng ở Mốc 4)
SUBTITLE_FONT_SIZE_RATIO: float = 0.038  # Tỉ lệ theo chiều cao video (~41px cho 1080p)
SUBTITLE_MAX_WIDTH_RATIO: float = 0.78
SUBTITLE_BOTTOM_MARGIN_RATIO: float = 0.055
SUBTITLE_TEXT_COLOR: tuple[int, int, int, int] = (255, 255, 255, 255)
SUBTITLE_STROKE_COLOR: tuple[int, int, int, int] = (10, 12, 18, 255)
SUBTITLE_STROKE_WIDTH: int = 3
SUBTITLE_BG_COLOR: tuple[int, int, int, int] = (12, 16, 26, 175)

