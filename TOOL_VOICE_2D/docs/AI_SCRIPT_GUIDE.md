# AI SCRIPT GUIDE — Hướng dẫn viết kịch bản cho TOOL_VOICE_2D V1

Tài liệu này dành cho AI bên ngoài (ChatGPT, Claude, Gemini) khi viết kịch bản thuyết minh tương thích với **TOOL_VOICE_2D V1** (sử dụng engine mặc định **VieNeu-TTS v3 Turbo**, 48 kHz).

## 1. Quy tắc chia câu
- **Mỗi dòng là một câu/đơn vị đọc** (`line_mode = true`). Điều này giúp AI đạo diễn hình ảnh đồng bộ 1-1 với `timeline_simple.json` trong `TOOL_VIDEO_2D`.
- Mỗi câu nên dài vừa phải (10–25 từ) để giữ nhịp thở tự nhiên và tiết kiệm VRAM.
- Đặt thẻ `[pause:0.5]` hoặc `[pause:1.0]` trên **một dòng riêng** giữa các ý chuyển đoạn quan trọng.

## 2. Phân loại thẻ điều khiển (trung thực theo năng lực engine)

### A. Hỗ trợ trực tiếp (Native trong VieNeu-TTS v3 Turbo)
- `[laugh]` / `[chuckle]` / `[cười]` → ánh xạ thành thẻ native `[cười]`
- `[sigh]` / `[thở dài]` → ánh xạ thành thẻ native `[thở dài]`
- `[clear_throat]` / `[hắng giọng]` → ánh xạ thành thẻ native `[hắng giọng]`

### B. Hỗ trợ qua Emotion Reference Audio (nếu người dùng có tải file mẫu cảm xúc)
Nếu Voice Profile có file `<emotion>.wav` (ví dụ `curious.wav`, `serious.wav`, `dramatic.wav`), tool sẽ tự chọn audio tham chiếu tương ứng:
- `[neutral]`, `[curious]`, `[happy]`, `[serious]`, `[excited]`, `[dramatic]`, `[sad]`, `[calm]`, `[whisper]`, `[warm]`, `[confident]`

### C. Mô phỏng hậu xử lý nhẹ (khi chưa có file reference cảm xúc riêng)
Nếu chưa có audio tham chiếu cảm xúc riêng, tool sẽ dùng giọng trung tính kết hợp điều chỉnh nhẹ tốc độ và âm lượng (và hiển thị cảnh báo mô phỏng):
- `[curious]`, `[surprised]`, `[serious]`, `[dramatic]`, `[calm]`, `[excited]`, `[happy]`, `[sad]`, `[worried]`, `[confident]`, `[warm]`, `[whisper]`, `[soft]`, `[strong]`, `[emphasis]`

### D. Điều khiển kỹ thuật (áp dụng bằng xử lý audio / samples thực tế)
- `[slow]` (speed `0.88`), `[fast]` (speed `1.15`), `[speed:0.9]`, `[speed:1.1]`
- `[pause:0.3]`, `[pause:0.5]`, `[pause:1.0]` (tạo khoảng lặng bằng số audio samples chính xác)
- `[volume:0.8]`
- `[reset]` (đặt lại cảm xúc/tốc độ về mặc định)

### E. Thẻ chưa được model hỗ trợ trực tiếp
- `[breath]`, `[gasp]`, `[cough]`, hoặc thẻ tự chế không nằm trong danh sách sẽ bị **bỏ qua** trước khi đưa vào model để tránh đọc thành tiếng tên thẻ.

## 3. Ví dụ kịch bản chuẩn

```text
[curious] Bạn có bao giờ tự hỏi điều gì xảy ra sau khi bạn uống một cốc cà phê?
[pause:0.5]
[serious] Caffeine được hấp thụ vào máu và có thể tác động đến não bộ.
[emphasis] Một trong những tác động quan trọng của nó là làm giảm cảm giác buồn ngủ thông qua việc cản trở hoạt động của adenosine tại các thụ thể.
[pause:0.3]
[surprised] Tuy nhiên, cảm giác tỉnh táo không có nghĩa là cơ thể bạn đã được nghỉ ngơi đầy đủ.
[dramatic] Nếu uống cà phê quá muộn, bạn có thể gặp khó khăn khi đi vào giấc ngủ.
[calm] Vì vậy, hãy chú ý đến lượng caffeine và thời điểm sử dụng.
```

