# TIMELINE SCHEMA V1.0 — Kết nối TOOL_VOICE_2D với TOOL_VIDEO_2D

Schema chính thức nằm tại [../schemas/timeline_schema.json](../schemas/timeline_schema.json).

## Nguyên tắc tính thời gian
- Đơn vị nội bộ là **số nguyên samples** đo trực tiếp từ file WAV sau xử lý (`duration = samples / sample_rate`).
- `start_sample` của câu kế tiếp = `end_sample` của câu trước + `pause_samples`.
- Không ước lượng bằng số từ hay số ký tự.
- Tổng `total_samples` khớp chính xác số frames của `narration.wav` (48,000 Hz).
- Hiện tại độ chính xác là **theo từng câu (sentence-level sample-exact)**; chưa hỗ trợ forced alignment đến từng từ.

## Hai file đầu ra
1. `timeline.json`: Đầy đủ thông tin (`start_sample`, `end_sample`, `start`, `end`, `duration`, `spoken_text`, `audio_file`, các segment `silence`).
2. `timeline_simple.json`: Phiên bản rút gọn (`id`, `index`, `text`, `start`, `end`, `duration`, `emotion`) để gửi cho AI đạo diễn hình ảnh của `TOOL_VIDEO_2D` tiết kiệm token.

