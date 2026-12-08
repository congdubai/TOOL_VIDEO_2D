# PERFORMANCE GUIDE (RTX 3050 / RTX 4050)

- **Cache đa tầng**: `AssetManager` giữ ảnh RGBA và chuỗi frame hiệu ứng trong `BoundedLRUCache` RAM, tránh đọc ổ đĩa mỗi frame.
- **GPU Compositing & NVENC**: Camera crop/zoom dùng `gpu_compositor.crop_resize_rgb_gpu` trên CUDA, encoding dùng `h264_nvenc` qua pipe zero-copy `renderer.py` (tự động fallback `libx264` nếu không có GPU).
- **Preview vs Export**: `previewFps` (5/15/30 FPS) chỉ giảm số frame xem trước, không làm thay đổi tốc độ hay thời lượng animation (tính hoàn toàn theo `time_sec`).
- **Culling**: Effects chỉ render trong khoảng `[time, time + duration]`.

