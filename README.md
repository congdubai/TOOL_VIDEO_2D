# Tool Render Video 2D Tự Động (100% Local)

Công cụ Python đọc kịch bản từ `timeline.json` và tự động:
1. Sinh ảnh nền bằng **SDXL chạy local** (có cache theo hash, tối ưu cho GPU **6GB VRAM**).
2. Vẽ nhân vật 2D bằng **code** (skeleton + forward kinematics + Bezier + supersampling 4x, không dùng SVG).
3. Tạo chuyển động camera (`static`, `slow_zoom_in/out`, `pan_left/right/up/down`), parallax nhiều lớp, hiệu ứng hậu kỳ và chuyển cảnh.
4. Vẽ phụ đề tiếng Việt có dấu và stream trực tiếp vào **FFmpeg** (`h264_nvenc` / `libx264`) ra file MP4.

---

## 1. Yêu cầu hệ thống
- **Python**: 3.10+
- **GPU**: NVIDIA CUDA (từ 6GB VRAM trở lên, ví dụ RTX 3050 / RTX 4050)
- **FFmpeg** & **ffprobe**: đã cài đặt và nằm trong `PATH`

---

## 2. Cài đặt

1. Cài PyTorch bản CUDA (ví dụ CUDA 12.6):
```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cu126
```

2. Cài các thư viện còn lại:
```powershell
python -m pip install -r requirements.txt
```

3. Đặt model **SDXL** vào thư mục `models/`:
   - Hỗ trợ file đơn `.safetensors` (ví dụ `models/sdxl_base_1.0.safetensors`), **hoặc**
   - Thư mục model SDXL local (ví dụ `models/sdxl_base_1.0/` chứa `model_index.json`).
   - Ví dụ tải SDXL Base 1.0 (fp16) về chạy offline:
     ```powershell
     python -c "from huggingface_hub import snapshot_download; snapshot_download('stabilityai/stable-diffusion-xl-base-1.0', local_dir='models/sdxl_base_1.0', allow_patterns=['*.json', '*.txt', '*fp16.safetensors'])"
     ```

4. Font phụ đề tiếng Việt:
   - Đặt file `.ttf` / `.otf` vào `assets/fonts/` (đã có sẵn `assets/fonts/subtitle_font.ttf`).

---

## 3. Cách sử dụng

```powershell
# Chạy đầy đủ (sinh ảnh SDXL + cache + render MP4 1080p)
python main.py timeline.example.json

# Test nhanh animation với ảnh nền placeholder (không nạp SDXL)
python main.py timeline.example.json --draft

# Chỉ render thử 5 giây đầu
python main.py timeline.example.json --draft --preview 5

# Chỉ sinh lại ảnh nền cho cảnh số 3
python main.py timeline.example.json --only-scene 3

# Ép sinh lại toàn bộ ảnh nền, bỏ qua cache
python main.py timeline.example.json --regen
```

File video xuất ra nằm tại `output/<title>.mp4`.

---

## 4. Cấu trúc project

```text
├── main.py                  # CLI, điều phối pipeline
├── config.py                # Đường dẫn, tham số mặc định
├── timeline.py              # Đọc, validate Pydantic (báo lỗi tiếng Việt), chuẩn hóa
├── image_gen.py             # Sinh ảnh nền SDXL local + cache SHA-256
├── character.py             # Vẽ nhân vật 2D bằng code (FK + Bezier)
├── poses.json               # Định nghĩa pose bằng góc khớp (độ)
├── animator.py              # Camera, parallax, hậu kỳ, chuyển cảnh, stream frame
├── subtitles.py             # Phụ đề tiếng Việt có dấu + xuất .ass
├── voice_provider.py        # Module giữ chỗ cho voice (dễ mở rộng sang Piper TTS)
├── renderer.py              # Gọi FFmpeg (h264_nvenc / libx264) xuất MP4
├── assets/fonts/            # Font tiếng Việt
├── models/                  # Model SDXL local
├── cache/images/            # Cache ảnh nền đã sinh
├── output/                  # Video MP4 đầu ra
├── timeline.example.json    # Kịch bản mẫu 5 cảnh
└── requirements.txt
```

---

## 5. Mở rộng Voice sang TTS local (Piper)
Hiện tại [voice_provider.py](voice_provider.py) có sẵn `FileVoiceProvider` (đọc file audio khai báo trong `timeline.json`) và `SilentVoiceProvider`. Để tích hợp TTS local sau này, chỉ cần tạo lớp con kế thừa `VoiceProvider` (ví dụ `PiperVoiceProvider`) mà không cần sửa các module khác.

