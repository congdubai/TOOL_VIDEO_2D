# VOICE GUIDE — Hướng dẫn Clone Giọng Nói An Toàn

## 1. Yêu cầu audio tham chiếu
- Định dạng hỗ trợ: `WAV`, `MP3`, `FLAC`, `M4A`, `OGG`.
- Thời lượng khuyến nghị cho **VieNeu-TTS v3 Turbo**: **3–8 giây** (tối thiểu 2 giây), sạch tiếng, ít vang, không nhạc nền, không clipping.
- Không cần huấn luyện lại model (Zero-shot cloning).

## 2. Thư viện giọng theo cảm xúc
Mỗi hồ sơ trong `voices/<voice_id>/` có thể chứa nhiều file tham chiếu của cùng một người nói:
- `neutral.wav` (mặc định)
- `curious.wav`, `serious.wav`, `dramatic.wav`, `calm.wav`, `excited.wav`, ...

## 3. Quyền riêng tư & Bản quyền
- Bắt buộc tích xác nhận quyền sử dụng hợp pháp khi tạo hồ sơ giọng.
- Toàn bộ audio và xử lý chạy 100% local trên máy của bạn, không gửi lên máy chủ bên ngoài.

