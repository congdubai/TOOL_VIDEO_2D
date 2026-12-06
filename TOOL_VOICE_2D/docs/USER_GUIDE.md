# USER GUIDE — Hướng dẫn sử dụng TOOL_VOICE_2D V1

## 1. Cài đặt trên Windows
1. Đảm bảo đã cài Python 3.10–3.12 và FFmpeg trong PATH.
2. Chạy `install.bat` (hoặc `pip install -r requirements.txt`).
3. Chạy `check_gpu.bat` để kiểm tra GPU, CUDA và VRAM.

## 2. Khởi chạy
- Chạy `run.bat` (hoặc `python main.py`).
- Trình duyệt sẽ mở tại `http://127.0.0.1:8765`.

## 3. Quy trình tạo giọng đọc & Timeline
1. **Tạo Project**: Đặt tên dự án, chọn engine (`VieNeu-TTS v3 Turbo`) và giọng mặc định.
2. **Clone giọng (tùy chọn)**: Mở mục *Clone giọng mới*, tải file WAV/MP3 3–8 giây, xác nhận bản quyền và lưu hồ sơ.
3. **Nhập kịch bản**: Dán kịch bản có thẻ cảm xúc vào *Script Editor* → bấm **Phân tích & Cập nhật câu**.
4. **Tạo giọng đọc**: Bấm **▶ Tạo tất cả**. Bạn có thể nghe thử từng câu, sửa chữ/cảm xúc/tốc độ/khoảng nghỉ, bấm `↻` tạo lại riêng câu đó hoặc `🔒` khóa câu đã đạt yêu cầu.
5. **Xuất file**: Bấm **📦 Ghép Audio & Xuất Tất cả** để nhận:
   - `narration.wav` (48 kHz) & `narration.mp3`
   - `timeline.json` & `timeline_simple.json` (gửi sang quy trình `TOOL_VIDEO_2D`)
   - `subtitles.srt` & `subtitles.vtt`
   - `segments/*.wav`
6. **Giải phóng VRAM**: Bấm nút **Giải phóng VRAM** trên thanh trên cùng (hoặc bật *Giải phóng VRAM khi xong*) trước khi chạy `TOOL_VIDEO_2D` render video.

