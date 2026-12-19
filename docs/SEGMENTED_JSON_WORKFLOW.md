# SEGMENTED JSON WORKFLOW — HƯỚNG DẪN SẢN XUẤT VIDEO DÀI (TOOL_VIDEO_2D V9.13+)

Hệ thống **Segmented JSON Generation & Project Pipeline** cho phép sản xuất video dài 8–60 phút bằng cách chia nhỏ Master Timeline thành nhiều phân đoạn (segment) 30–240 giây (mặc định 90–120 giây), giao AI thiết kế từng segment độc lập ở chất lượng cao nhất, rồi hợp nhất tự động bằng code thành Master JSON chuẩn V8/V9.13.

## 1. Quy trình 12 giai đoạn
1. **Research & Script Writing** — Viết kịch bản hoàn chỉnh.
2. **Full Audio Generation** — Tạo audio thuyết minh gốc toàn video (Tab 1: Tạo Voice).
3. **Master Timeline Import** — Import `timeline.json` / `cues` vào Segmented Project (`Master Timeline` là nguồn thời gian duy nhất).
4. **Global Storyboard Planning** — Xác định chủ đề, bảng màu, art direction, bối cảnh chính.
5. **Shared Asset & Character Planning** — Khóa `main_character` (HERO áo vàng `#F4B400`) và khai báo `shared_assets`.
6. **Segment Planning** — Chia video theo `smart` (cắt tại ranh giới câu/khoảng nghỉ), `fixed` (30s/60s/120s/180s/240s), hoặc `manual` (`cut_points`).
7. **Segmented JSON Generation** — Xuất **AI Context Package** cho từng segment (`part_001`..`part_NNN`), gửi cho AI Agent tạo đúng 1 segment JSON mỗi lần.
8. **Segment Validation & Preview** — Import JSON vào segment, chạy `validate_segment_json` (Structural, Timeline, Asset, Animation, Continuity), xem trước frame và bấm `Approve`.
9. **JSON Merging** — Chạy `merge_project_segments` (deterministic bằng code) để hợp nhất thành `master_merged.json`.
10. **Master Project Validation** — Kiểm tra lại toàn bộ `master_merged.json` qua `validate_v4_document`.
11. **Video Rendering** — Render toàn bộ `master_merged.json` (hoặc render từng segment qua `pipeline/segment_renderer.py` và ghép FFmpeg `-c copy`).
12. **Final Audio Synchronization & Export** — Ghép audio gốc một lần duy nhất để đảm bảo đồng bộ tuyệt đối.

## 2. Quy ước Timeline & Không bị Double Offset
- **Khuyến nghị mặc định (`time_mode: "global"`)**: `scenes[].start` và `scenes[].end` dùng **giây tuyệt đối của video gốc** nằm trong `[seg.start, seg.end]`.
- **Tùy chọn `time_mode: "segment_local"`**: `scenes[].start/end` nằm trong `[0, seg.duration]`; khi merge, `pipeline/merger.py` cộng thêm `seg.start` đúng **1 lần**.
- **Bên trong scene**: `animations[].keyframes[].t`, `motion_graphics[].start_t`, `audio_effects[].t` luôn dùng **thời gian tương đối của scene** `[0, scene.end - scene.start]`.
- **Frame**: `time_to_frame_range(start, end, fps)` dùng khoảng nửa mở `[start_frame, end_frame)` không chồng lấn.

## 3. Sử dụng trên giao diện & API
- Trong Tab **🎬 Vector Animation**, chọn pill **🧩 Project Segments**.
- Tạo project → **Import Master Timeline** → chọn **Smart Split** / **Fixed** / **Manual** → **Generate Segment Plan**.
- Bấm **Context** ở từng dòng segment → **Copy Segment Prompt** gửi AI Agent → dán kết quả vào **Import / Replace JSON** → **Validate** → **Preview** → **Approve**.
- Sau khi tất cả segment hợp lệ, bấm **Merge All Segments & Load** (nạp thẳng vào trình render) hoặc **Export Master JSON**.
- Endpoints backend: `/api/segmented/projects`, `/timeline`, `/plan`, `/storyboard`, `/segments/{sid}/context`, `/import`, `/validate`, `/preview`, `/approve`, `/render`, `/merge`, `/assemble`.

## 4. AI Quality Gate trước khi xuất Segment JSON
- Hình ảnh bám sát lời thuyết minh, đa dạng bố cục (nhân vật, ẩn dụ, infographic, so sánh).
- Không có placeholder, không dùng thuộc tính ngoài `engine_capabilities`.
- Tôn trọng `character_registry` (`main_character` áo vàng) và `shared_assets`.
- Tiếp nối đúng `previous_end_state` (trừ khi cảnh mới đặt `reset_continuity: true`).
- Đặt tiền tố `p{order:02d}_` cho `scene.id` và `object.id` cục bộ.

