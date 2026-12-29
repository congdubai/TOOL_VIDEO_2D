# MASTER PROMPT — STYLE `challenge` (TOOL_VIDEO_2D)

> File này dùng **riêng cho style `"challenge"`** (video thử thách, sinh tồn, 1 vs 100, so sánh, giả lập).  
> Style kể chuyện mặc định (`"story"`) giữ nguyên [MASTER_PROMPT.md](file:///D:/TOOL_VIDEO_2D/MASTER_PROMPT.md) và hoàn toàn độc lập.

---

## 1. Kiến trúc & Quy tắc chọn Style

- Khai báo `"style": "challenge"` ở root JSON (hoặc trên từng scene). Nếu bỏ trống, engine mặc định dùng `"story"`.
- **Kết hợp 3D + 2D (Bắt buộc cho các cảnh thử thách ngoài trời):**
  - Dùng **`"setting": "island_3d"`** (3D cách điệu màu phẳng, viền đen, dùng `v3d/camera3d.py`) cho: bay toàn đảo, màn VS 1 đấu 100 (`"overlay": true`), đám đông 100 người, dựng lều, lửa trại, tìm tài nguyên.
  - Dùng **2D (`"setting": "sunburst"`, `"beach"`, `"forest"`, `"cave"`, `"tent"`, `"campfire"`)** cho: bảng điểm (`leaderboard`), bảng thông số (`stat_board`), thẻ câu hỏi (`question_card`), chữ to (`big_title`, `word_pop`).
- **Camera 3D:** `yaw_start`/`yaw_end` và `pitch_start`/`pitch_end` bị giới hạn tuyệt đối trong `±20°`. Nhân vật Chibi 2D luôn quay về phía camera và được depth-sort chung với đồ vật 3D.

---

## 2. Nhân vật Chibi & Đám đông 100+ người (`v_challenge/chibi_crowd.py`)

### 2.1. Nhân vật chính (`id: "main_character"`)
- Mặc định dùng **`face_style: "story_hero"`**: đầu tròn trắng + **mái tóc gốc `_draw_main_hair`** của nhân vật chính bên `story` + áo vàng `#F4B400`, gắn trên thân Chibi và hỗ trợ đầy đủ biểu cảm Chibi sinh động.

### 2.2. Biến thể nhân vật phụ & Đám đông (`crowd`)
- `hair_style`: `spiky`, `bob`, `ponytail`, `curly`, `parted`, `mohawk`, `wavy`, `bun`, `bald`, `cap`.
- `expression`: `happy`, `neutral`, `shocked`, `scared`, `angry`, `tired`, `smug`, `confident`, `determined`, `sad`, `sweating`, `worried`, `confused`, `thinking`.
- `outfit`: `tshirt`, `hoodie`, `vest`, `striped`.
- `accessory`: `none`, `bandana`, `backpack`, `scarf`.
- `glasses`: `false`, `"round"`, `"square"`.
- `pose`: `idle`, `walk`, `run`, `cheer`, `wave`, `panic`, `point`, `think`.
- `facing`: `front`, `left`, `back`.
- **Đám đông `crowd` (1–300 người):** Cache sprite + Cairo surface giúp render 100 người trên đảo 3D ở 1920×1080 chỉ ~32 ms/frame (~30 FPS).

---

## 3. Bối cảnh & Đồ vật hỗ trợ thực tế

### Bối cảnh V4 tràn khung hình (Ưu tiên dùng cho mọi cảnh sinh hoạt & kể chuyện!)
- `beach_wide` — Bãi biển rộng ngang tầm mắt (núi mờ hậu cảnh, sóng biển bọt trắng, cát có kết cấu, dừa Bézier xẻ lông chim, đám đông giãn thoáng tỷ lệ 1:1).
- `jungle` — Rừng nhiệt đới nhiều lớp (tia nắng xuyên tán, dây leo, dương xỉ, hoa dâm bụt, củi & dừa).
- `cave_interior` — Lòng hang động nhìn ra biển (nhũ đá trần hang, vệt nắng chiếu xuống nền, hồ nước ngầm gợn sóng).
- `campsite` — Khu cắm trại hoàng hôn (lều chữ A có dây buộc/cọc/nếp vải/đệm ngủ, lửa trại 3 lớp tỏa quầng sáng ấm ra bãi cát).
- `beach_storm` — Bãi biển trong cơn bão (mây bão tối, tia sét chói, cây dừa nghiêng gió, mưa xiên + vòng nước bắn + luồng gió).

### Bối cảnh bản đồ & 2D hỗ trợ khác
- **Bản đồ địa lý (chỉ dùng khi giới thiệu toàn đảo):** `island_3d` (`time_of_day`: `day | sunset | storm`, `camera_3d` xoay ≤ ±20°).
- **2D đồ họa:** `sunburst`, `beach`, `forest`, `cave`, `tent`, `campfire`.

### Thành phần Comic UI bổ sung (`components`)
- `comic_tag`: Nhãn dán nghiêng `±2.5°` viền đen bóng cứng (`text`, `bg_color`, `text_color`, `tilt_deg`).
- `item_cards`: Lưới thẻ vật phẩm kem dải vàng bật lần lượt (`items`: `firewood | coconut | fish | knife`, `stagger`).
- `wooden_board`: Bảng xếp hạng khung gỗ cắm trên bãi cát (`title`, `rows` với `highlight: true`).
- Nhân vật hỗ trợ góc nhìn `facing`: `front | three_quarter | three_quarter_left | side | side_left | back`, tư thế `bend`, và cầm đồ `hold_item`: `firewood | coconut | hammer | fish | torch`.

### Đồ vật 3D trên đảo (`island_props` khi `setting == "island_3d"`)
- `palm_3d` (`position`, `height`, `lean_x`)
- `tent_3d` (`position`, `scale`)
- `campfire_3d` (`position`)
- `rock_3d` (`position`, `radius`)
- `firewood_3d` (`position`)
- `coconut_3d` (`position`)
- `fish_3d` (`position`)

---

## 4. Thành phần đồ họa Challenge (`components`)

| `type` | Tham số chính | Mục đích |
| :--- | :--- | :--- |
| `day_counter` | `day`, `label` (`"DAY"`/`"NGÀY"`), `corner` (`"top_left"`/`"top_right"`) | Lịch đếm ngày ở góc |
| `vs_screen` | `overlay` (`true` cho 3D / `false` cho 2D), `left`, `right`, `start_t` | Màn hình đối đầu 1 vs 100 |
| `leaderboard` | `title`, `rows` (`rank`, `name`, `score`, `color`), `x`, `y`, `width`, `start_t` | Bảng xếp hạng / Bảng điểm |
| `stat_board` | `title`, `rows` (`label`, `value`, `color`), `x`, `y`, `width`, `start_t` | Thẻ số liệu tài nguyên |
| `question_card` | `text`, `subtitle`, `x`, `y`, `width`, `start_t` | Thẻ câu hỏi thử thách |
| `big_title` | `text`, `x`, `y`, `color`, `font_size`, `start_t` | Chữ tiêu đề lớn có viền đen |
| `word_pop` | `text`, `x`, `y`, `color`, `font_size`, `start_t` | Chữ bật nhấn mạnh theo mốc lời đọc |

---

## 5. Nhịp dựng & Đồng bộ Timestamp

- Trung bình **2–5 giây/cảnh**, có ít nhất 1 `word_pop` hoặc `stat_board` bật theo đúng mốc `start_t` của từ khóa trong lời đọc.
- Không đặt `big_title` / `word_pop` đè lên vùng phụ đề (`y > 0.84`) hoặc đè lên lịch `day_counter` (`x < 0.22, y < 0.22`).
- Chuyển cảnh ngắn gọn (`0.2–0.3s`): `zoom`, `slide_left`, `wipe_right`, `fade`.

---

## 6. Ví dụ JSON chuẩn & Quy trình kiểm tra

File mẫu đầy đủ 30 giây (1920×1080, 30 FPS, 7 phân cảnh kết hợp 3D + 2D):  
[examples/challenge_1_vs_100_island_30s.json](file:///D:/TOOL_VIDEO_2D/examples/challenge_1_vs_100_island_30s.json)

### Kiểm tra trước khi xuất video
```bash
python -c "import json; from pathlib import Path; from studio.vector_engine import VectorEngine; e = VectorEngine(); r = e.validate(json.loads(Path('examples/challenge_1_vs_100_island_30s.json').read_text(encoding='utf-8'))); print('OK:', r.ok, 'ISSUES:', r.issues)"
```
- Bắt buộc `r.ok == True` và `0` lỗi trước khi gọi `e.export()`.
