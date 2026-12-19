# VISUAL LOGIC GUIDE — TOOL_VIDEO_2D

> **Nguyên tắc tối thượng**: **Logic first. Storytelling second. Cinematic effects third.**
> Một cảnh đơn giản nhưng hợp lý luôn tốt hơn một cảnh nhiều hiệu ứng nhưng phi logic.

---

## 1. Thứ tự ưu tiên tuyệt đối khi thiết kế phân cảnh

1. Chính xác về nội dung và ý nghĩa lời thoại.
2. Logic thực tế của bối cảnh.
3. Logic không gian và vị trí đồ vật.
4. Logic giải phẫu và hành động nhân vật.
5. Logic nguyên nhân – kết quả.
6. Tính liên tục giữa các phân cảnh.
7. Đồng bộ chuyển động với timeline lời thoại.
8. Bố cục và khả năng đọc hình ảnh.
9. Chất lượng chuyển động.
10. Hiệu ứng cinematic.
11. Hiệu năng render (`1920x1080`, `30 FPS`, `vector_only`, `quality_preset: "standard"`).

Không được thêm đồ vật, nhân vật hoặc hiệu ứng chỉ để lấp đầy khoảng trống; không đánh đổi logic để lấy hiệu ứng đẹp mắt.

---

## 2. Phân loại cảnh (chỉ dùng trong lập storyboard & QC, không thêm field lạ vào JSON)

| Loại cảnh | Đặc điểm | Quy tắc bắt buộc |
|---|---|---|
| **Realistic Scene** | Mô phỏng không gian thực (phòng ngủ, bàn học, phòng khách, ngoài đường) | Tuân thủ tuyệt đối trọng lực, tỷ lệ World Scale (`H = 1.0`), tiếp xúc bề mặt, tương tác tay–vật, phối cảnh và nguồn sáng có nguồn phát. |
| **Conceptual Scene** | Minh họa khái niệm, ẩn dụ, infographic (não bộ phóng đại, domino, thang tiến trình, biểu đồ) | Cho phép biểu tượng lơ lửng, xuất hiện tuần tự (`pop_in`, `scale_in`, `animated_diagram`), nhưng người xem phải nhận biết rõ đây là ẩn dụ/infographic, không phải phòng thực. |
| **Hybrid Scene** | Kết hợp nhân vật + lớp đồ họa giải thích | Tách bạch lớp không gian thực (nhân vật đứng/ngồi đúng sàn/ghế) và lớp overlay giải thích (`thought_bubble`, `animated_progress_bar`, `time_card`). Không đặt biểu tượng khổng lồ như đồ nội thất thật trên sàn phòng ngủ. |

---

## 3. Spatial Logic — Logic không gian & Tỷ lệ chuẩn (`H = 1.0`)

Trước khi đặt đối tượng, phải xác định: loại không gian, góc nhìn, mặt sàn (`floor_y ≈ 0.85`), mặt tường, vị trí nhân vật, nội thất, nguồn sáng và phân lớp `background` / `midground` / `foreground`.

### Quy tắc bắt buộc
- Đồ vật có trọng lượng phải có bề mặt đỡ phù hợp (sàn, mặt bàn, mặt tủ đầu giường).
- Chân nhân vật chạm sàn khi đứng (`y ≈ 0.85`); khi ngồi phải dùng `interact_with` + `interaction` (`sit_on_chair`, `sit_on_sofa`, `sit_at_desk`); khi nằm phải dùng `lie_on_bed` với `vector_bed`.
- Không để nhân vật xuyên bàn, ghế, giường, tường hoặc lơ lửng ngoài ý muốn.
- Không phóng đại đồ vật nhỏ (đồng hồ, điện thoại, cốc) trong Realistic Scene chỉ để làm nổi bật — hãy dùng `camera_effects.mode`: `"close_up"` hoặc `"extreme_close_up"` (hoặc `insert shot`).

### Kích thước tham chiếu (`vector_prop` chuẩn trong `v6/vector_props.py`, `H = 360px` ở `scale = 1.0`)
- `vector_bed`: `680×295 px` | `vector_sofa`: `500×230 px` | `vector_desk`: `410×235 px`
- `vector_chair`: `165×215 px` | `vector_table`: `320×210 px` | `vector_bedside_table`: `135×115 px`
- `vector_laptop`: `115×80 px` | `vector_desktop`: `165×115 px` | `vector_tv`: `290×320 px`
- `vector_door`: `235×520 px` | `vector_window`: `250×180 px` | `vector_clock`: `88×88 px`

---

## 4. Object Placement Logic — Blueprint theo bối cảnh

- **Phòng ngủ (`bedroom`)**:
  - `vector_bed` đặt trên sàn (`y: 0.85`), gối phía đầu giường, chăn (`blanket_coverage`: `cover_waist` / `cover_chest`) phủ đúng thân dưới.
  - `vector_bedside_table` đặt cạnh đầu giường trên sàn (`y: 0.85`); `vector_clock` đặt đúng trên mặt tủ (`y: 0.720`, `scale: 0.65`) hoặc dùng `surface_anchor`.
  - `vector_window` gắn trên tường (`y: 0.28–0.32`); `sunlight_rays` / `window_light` chiếu từ phía cửa sổ.
- **Phòng làm việc / Bàn học (`office` / `study`)**:
  - `vector_chair` đặt đúng phía ngồi của `vector_desk`; nhân vật dùng `interaction: "sit_at_desk"` hoặc `pose: "typing"` / `"reading"` / `"writing"`.
  - `vector_laptop` / `vector_desktop` và `vector_book` đặt trên mặt bàn (`y ≈ 0.66–0.70`), màn hình hướng về phía nhân vật.
- **Phòng khách (`living_room`)**:
  - `vector_sofa` đặt trên sàn (`y: 0.85`), nhân vật dùng `interaction: "sit_on_sofa"` (`pose`: `sofa_relax`, `sofa_watch_tv`, `sofa_phone`).
  - `vector_tv` hướng về phía người xem/sofa; `vector_table` đặt trước sofa với khoảng cách hợp lý.
- **Ngoài đường (`street` / `park`)**:
  - Nhân vật đi trên mặt đường/vỉa hè (`walking`, `running`, `walk_with_phone`), cây mọc từ mặt đất, công trình nhất quán tỷ lệ.

---

## 5. Character Interaction & Physical Logic

- **Tương tác đồng bộ**: Phải khớp đồng thời `pose`, `expression`, `facing`, `hand_gesture` (hoặc `hold`), `interact_with` và `interaction`.
- **Các lỗi cấm tuyệt đối**:
  - Cầm điện thoại/sách/cốc nhưng vật nằm ngoài tay (`hold` + `lying_with_phone` / `reading` / `drinking` tự gắn đúng anchor).
  - Đánh máy nhưng tay không trên bàn phím; ngồi lơ lửng; ngủ lệch khỏi giường; nhìn một hướng nhưng tương tác hướng khác.
  - Nhân vật tự đổi `scale` bất thường giữa hai cảnh liên tiếp (chỉ dùng `camera_effects` để zoom cận).
- **Physical vs. Motion Graphics**:
  - Vật thể thực: kim đồng hồ xoay quanh tâm (`rotation` với `origin`), cửa xoay bản lề, bóng đổ ngược phía nguồn sáng.
  - `pop_in`, `bounce_in`, `floating`, `scale_in`: chỉ dùng cho infographic/overlay hoặc `motion_graphics`, **không** áp dụng tùy tiện lên bàn, ghế, giường.

---

## 6. Narrative Logic — Kể chuyện nguyên nhân – kết quả

Mỗi cảnh phải trả lời: *Lời thoại nói gì? Người xem cần hiểu gì? Vì sao nhân vật làm hành động này? Kết quả là gì?*

Ví dụ đúng cho *"Trì hoãn việc học nhiều ngày"*:
1. Nhân vật ngồi tại bàn học, mở sách (`sit_at_desk`, `reading` / `thinking`).
2. Điện thoại báo thông báo (`notification` SFX + `pop_label`).
3. Nhân vật chuyển sang cầm điện thoại (`checking_phone` / `using_phone`).
4. Thời gian trôi qua (`close_up` đồng hồ + `time_card`).
5. Chồng việc/bài tập tăng dần (`animated_progress_bar` / `animated_checklist` / `stress_scribble`).
6. Hậu quả rõ ràng thay vì chỉ đặt nhân vật đứng cạnh biểu tượng quyển sách.

