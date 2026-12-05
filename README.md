# TOOL_VIDEO_2D (V3)

Tool dựng video hoạt hình 2D **100% local, miễn phí**, chạy trên Windows:
- **Nền vector 6 lớp** (`scene_builder.py` + `props/`): vẽ bằng `pycairo` từ template (`office`, `living_room`, `bedroom`, `kitchen`, `cafe`, `street`, `park`, `classroom`, `rooftop`, `empty_void`), tự động tính anchor (`sit_at`, `stand_at`) và lớp che (`foreground`).
- **Nhân vật vẽ bằng code** (`character.py` + `characters.json` + `poses.json`): chia 2 tier (`main` / `extra`), 10 biểu cảm + chớp mắt + lip-sync audio, 14+ hành động cố định, `hold` đồ vật, `actions` theo thời gian.
- **Thống nhất phong cách** (`style.py` + `style.json`): đổi viền, bảng màu, đổ bóng phẳng, `day`/`evening`/`night`, `paper_grain`, `wobble` mà không sửa code.
- **Không dùng GPU/SDXL khi render thường** (không import `torch`/`diffusers`).

## Cài đặt
```powershell
pip install -r requirements.txt
```
Cần có `ffmpeg` và `ffprobe` trong `PATH`.

## Các lệnh duyệt nhanh
```powershell
# 1. Xuất gallery mẫu toàn bộ 10 template ở day / evening / night
python main.py --scene-gallery

# 2. Xuất bảng biểu cảm + pose của một nhân vật
python main.py --character-sheet hero
python main.py --character-sheet boss

# 3. Xuất bảng toàn bộ 14 hành động cố định của nhân vật
python main.py --pose-sheet hero

# 4. Xuất storyboard ảnh tĩnh toàn bộ cảnh trong timeline
python main.py timeline.example.json --storyboard

# 5. Xuất catalog.md để dán cho ChatGPT viết timeline chuẩn tên
python main.py --export-catalog
```

## Render video
```powershell
# Render thử 20 giây đầu
python main.py timeline.example.json --preview 20

# Render toàn bộ video (output/<title>.mp4)
python main.py timeline.example.json

# Chỉ dựng lại cảnh số N
python main.py timeline.example.json --only-scene 2 --regen
```
