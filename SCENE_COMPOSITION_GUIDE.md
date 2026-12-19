# SCENE COMPOSITION GUIDE — TOOL_VIDEO_2D

> Mục tiêu: Bố cục sạch, rõ điểm nhấn, dễ đọc phụ đề & motion graphics trên `1920x1080`, không lặp bố cục máy móc.

---

## 1. Nguyên tắc bố cục cốt lõi

1. **Một điểm tập trung thị giác chính (Single Focal Point)**: Mỗi cảnh chỉ có 1 chủ thể hoặc 1 cụm thông điệp trung tâm.
2. **Rule of Thirds & Framing**: Đặt nhân vật/vật thể chính gần các đường 1/3 (`x ≈ 0.33` hoặc `0.67`) hoặc trung tâm có chủ đích; chừa **Negative Space** cho chữ/infographic.
3. **Phân lớp chiều sâu (`z_index` & `depth_layer`)**:
   - **Background (`z_index: -10..10`)**: Nền phòng/tường/sàn, cửa sổ (`vector_window`), tranh treo tường.
   - **Midground (`z_index: 15..60`)**: Nội thất (`vector_bed`, `vector_desk`, `vector_sofa`), nhân vật (`z_index: 50`), chăn/tay cầm đồ (`z_index: 105..108`).
   - **Foreground / FX / Overlay (`z_index: 75..120`)**: `sunlight_rays`, `dust`, `lighting`, `motion_graphics`.
4. **Đa dạng góc máy theo mục đích kể chuyện** (dùng `camera_effects.mode` hợp lệ):
   - `wide_shot` / `slow_zoom_out`: Thiết lập bối cảnh phòng/không gian.
   - `medium_shot`: Hành động sinh hoạt, ngồi làm việc, nói chuyện.
   - `close_up` / `extreme_close_up` / `dynamic_focus`: Nhấn mạnh biểu cảm, màn hình điện thoại, kim đồng hồ.
   - `pan` / `tilt_up` / `tilt_down` / `follow_target`: Theo dõi chuyển động hoặc mở rộng không gian.
5. **Chống nhàm chán & chống rác thị giác**:
   - Không lặp lại cùng 1 góc máy và cùng 1 bố cục *"nhân vật bên trái – icon bên phải"* cho mọi cảnh.
   - Không dùng dấu góc HUD, khung viewfinder hoặc đường trang trí vô nghĩa nếu không phải cảnh giao diện kỹ thuật.
   - Không để nhân vật quá nhỏ trong khung hình khi nhân vật là chủ thể chính.

---

## 2. Quy tắc Text Layout & Độ tương phản

1. **Vùng an toàn (Safe Zones ở `1920x1080`)**:
   - **Phụ đề YouTube**: Vùng đáy màn hình (`y ≈ 0.85–0.94`) luôn giữ thoáng, không đặt text quan trọng đè lên vùng này.
   - **Thẻ thời gian / Tiêu đề (`time_card`, `chapter_title`, `lower_third`)**: Đặt ở vùng tường trống (`x: 0.06–0.32, y: 0.06–0.16`), **tránh** đè lên `vector_window`, tranh treo tường hoặc đầu nhân vật.
   - **Bong bóng thoại / suy nghĩ (`thought_bubble`, `speech_bubble`)**: Đặt lệch phía trên vai/đầu nhân vật (`x ± 0.08`, `y` phía trên đầu ~`0.18–0.32` tùy tư thế), không che mặt nhân vật.
2. **Không bao giờ**:
   - Đè chữ lên mặt nhân vật, vật thể đang tương tác, hoặc tranh/cửa sổ phía sau.
   - Để hai thẻ `motion_graphics` chồng lên nhau hoặc tràn mép khung hình (`x < 0.04` hoặc `x > 0.94`).
   - Nhồi toàn bộ lời thoại dài lên màn hình; chỉ hiển thị **từ khóa / ý chính 2–6 từ**.
3. **Tương phản**:
   - Kiểm tra độ tương phản dựa trên màu nền thực tế phía sau chữ (cả nền SVG và nền thẻ).
   - Không dùng `bloom` hoặc `vignette` quá mạnh làm mờ chữ.

