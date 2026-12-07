# CHANGELOG — TOOL_VIDEO_2D

## V5.0 (Current)
- **Main Character Vector Rig (`main_character`)**: Xây dựng rig vector phân cấp bằng PyCairo dựa trên thiết kế Chibi-Stickman chuẩn (`assets/characters/main_character/`), hỗ trợ 21 biểu cảm, 28+ tư thế/hành động và 5 góc nhìn (`front`, `three_quarter`, `right`, `left`, `back`).
- **NPC Standardization (`npc_*`)**: Hỗ trợ tạo NPC phong cách Chibi-Stickman đồng bộ nhưng tách biệt màu áo/nhận diện với nhân vật chính.
- **True Static Mode & Anti-Jitter**: `pose: "static"` khóa hoàn toàn chớp mắt, miệng và mọi dao động (0% sai lệch pixel giữa các frame); `pose: "idle"` khóa bàn chân và điểm neo.
- **Audio Import, Merge & FFprobe Validation**: Sửa lỗi V4 bỏ qua `audio` ở `api_server.py` và `v4/runner.py`. Hỗ trợ kiểm tra audio đầu vào (`inspect_audio_file`), giữ lại video hình ảnh `_silent.mp4` nếu lỗi ghép để retry, và xác thực file MP4 đầu ra bằng `ffprobe` (`verify_output_mp4`).
- **Schema & Validator V5**: Hỗ trợ `schema_version: "5.0"`, kiểm tra `main_character`, `npc_*`, 21 biểu cảm, 28+ tư thế và cảnh báo rõ ràng.

## V4.0
- Dynamic Vector Graphics Engine, Custom SVG (chặn script/XXE), Keyframe Animation Engine, Camera zoom/pan/focus_target, Motion Graphics (`flow_particles`, `arrow`, `highlight_circle`, charts), `render_settings` (`quality`, `bitrate`).

