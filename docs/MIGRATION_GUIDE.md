# Hướng dẫn nâng cấp & Tương thích ngược V3 -> V4

1. **Tương thích ngược hoàn toàn:** Mọi file JSON V3 (không có `"schema_version": "4.0"`) tiếp tục chạy qua `timeline.py` + `animator.py` + `gpu_compositor.py` mà không cần sửa gì.
2. **Khi muốn dùng tính năng V4** (SVG tùy chỉnh, biểu đồ động, keyframe tự do, `focus_target`, nền LEGO không dùng template): thêm `"schema_version": "4.0"` ở gốc JSON.
3. **Render MP4 không âm thanh:** Ở V4, `audio` là tùy chọn (`audio: null` hoặc bỏ qua hoàn toàn) — `main.py` tự động xuất MP4 không có audio stream khi không truyền audio.
4. **Kiểm tra file trước khi render:**
   ```powershell
   D:\Python311\python.exe main.py my_video.json --validate-only
   ```

