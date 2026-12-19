# VISUAL CONTINUITY GUIDE — TOOL_VIDEO_2D

> Đảm bảo tính nhất quán hình ảnh, không gian, vật thể và dòng thời gian giữa các cảnh liên tiếp và giữa các segment trong **Segmented JSON Pipeline**.

---

## 1. Danh mục liên tục bắt buộc trong cùng bối cảnh / chuỗi hành động

Khi các cảnh nối tiếp nhau trong cùng một căn phòng hoặc một chuỗi hành động, phải giữ nguyên:
1. **Nội thất & Vị trí tương đối**: Tọa độ `(x, y)`, `scale`, `z_index` của `vector_bed`, `vector_bedside_table`, `vector_clock`, `vector_window`, `vector_desk`, `vector_chair`, `vector_sofa`.
2. **Màu sắc & Nhận diện**: Màu tường/sàn/thảm, trang phục nhân vật (`main_character` áo vàng `#F4B400`, NPC giữ nguyên `shirt_color` đã khai báo).
3. **Tỷ lệ nhân vật**: Không tự ý đổi `scale` của `main_character` giữa hai cảnh liền kề trong cùng không gian; muốn cận cảnh hãy dùng `camera_effects` (`medium_shot`, `close_up`, `dynamic_focus`).
4. **Đồ vật đang cầm & Tay cầm**: Nếu cảnh trước nhân vật cầm điện thoại bằng tay phải (`hold: {"right": "phone"}`), cảnh sau vẫn phải giữ ở tay phải (trừ khi có hành động đặt xuống hoặc chuyển tay rõ ràng).
5. **Thời gian & Ánh sáng (`Motivated Lighting`)**: Phòng ngủ ban đêm (`time_of_day: "night"` + `screen_light`) không được đột ngột chuyển sang ban ngày (`day` + `sunlight_rays`) nếu chưa có cảnh chuyển thời gian (`time_card`, `day_night_cycle`, `crossfade`).
6. **Hướng nhìn (`facing` & `gaze`)**: Nhân vật quay mặt về vật tương tác và giữ đúng hướng khi cắt góc máy (180-degree rule trong 2D).

---

## 2. Quy tắc liên tục cho Segmented JSON Pipeline (`pipeline/`)

Mỗi segment (`part_001`..`part_NNN`) cần tôn trọng các thông tin từ `AI Context Package` (`pipeline/context_package.py`):
- **Khóa nhận diện & tài nguyên**: Tuân thủ `character_registry` (`main_character` áo vàng `#F4B400`) và `shared_assets` (không định nghĩa lại khác thuộc tính gây `MergeError`).
- **Tiếp nối trạng thái (`previous_end_state` → `next_opening_state`)**:
  - Vị trí, pose, expression, facing, vật đang cầm và bối cảnh đầu segment sau phải nối khớp trạng thái cuối segment trước (`continuity_out`), trừ khi chuyển cảnh sang địa điểm/thời điểm mới (`reset_continuity: true` trong storyboard).
- **Quy ước Timeline & Namespace**:
  - Mặc định `time_mode: "global"`: `scenes[].start` và `scenes[].end` dùng giây tuyệt đối của Master Timeline; không tạo khoảng trống (`> 0.05s`) hoặc chồng lấn giữa các segment.
  - Tiền tố ID: `p{order:02d}_` cho `scene.id` và `object.id` cục bộ để tránh trùng lặp khi `merge_project_segments`.
  - Không thêm metadata không tương thích vào Master JSON render.

