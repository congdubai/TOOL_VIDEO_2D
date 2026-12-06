# TOOL_VOICE_2D V1

Công cụ tạo giọng đọc AI chạy local trên Windows, tối ưu cho GPU phổ thông (**RTX 4050 6 GB VRAM**), hỗ trợ zero-shot voice cloning, thẻ cảm xúc, chỉnh sửa từng câu và xuất timeline chính xác theo số audio samples thực tế để kết nối với **TOOL_VIDEO_2D**.

## Tính năng chính
- **Multi-Engine Architecture**: Tích hợp thực tế **VieNeu-TTS v3 Turbo** (48 kHz, PyTorch CUDA GPU / ONNX CPU) và **VieNeu-TTS v3 Nano** (24 kHz ONNX CPU).
- **Zero-Shot Voice Cloning & Voice Registry**: Clone giọng từ clip 3–8 giây, hỗ trợ nhiều file tham chiếu theo cảm xúc, yêu cầu xác nhận quyền sử dụng.
- **Script Parser & Emotion Adapter**: Phân tích thẻ kiểu ElevenLabs (`[curious]`, `[serious]`, `[pause:0.5]`, `[laugh]`, `[slow]`, ...), không bao giờ đọc thành tiếng thẻ lạ.
- **Text Normalization & Pronunciation Dictionary**: Chuẩn hóa số, %, đơn vị (`500mg`), ngày giờ, thuật ngữ (`Caffeine`, `Adenosine`, `GPU`) sang `spoken_text` mà vẫn giữ nguyên `original_text` cho timeline và phụ đề.
- **Sample-Based Timeline Engine**: Tính `start`, `end`, `duration` từ số integer audio samples thực tế của từng file WAV; xuất `timeline.json`, `timeline_simple.json`, `subtitles.srt`, `subtitles.vtt`, `narration.wav`, `narration.mp3`.
- **Web UI Local (FastAPI + WebSocket)**: Giao diện tiếng Việt gồm 8 khu vực trực quan, waveform thực tế, hàng đợi pause/resume/cancel, cache audio, giải phóng VRAM chủ động.

## Khởi chạy nhanh
```bat
install.bat
run.bat
```
Xem thêm tài liệu tại thư mục `docs/`.

