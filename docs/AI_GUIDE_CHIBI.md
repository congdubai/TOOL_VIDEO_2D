# AI GUIDE – CHIBI ANIMATION ENGINE

## 1. Quy tắc bắt buộc cho AI
1. Đặt `"engine": "chibi"` và `"schema_version": "1.0"`.
2. **Không tự bịa asset ID**: Chỉ sử dụng `id` có trong `asset_catalog.json` (xuất từ nút **Export Asset Catalog**). Nếu thiếu tài nguyên, trả về danh sách `missing_assets` để người dùng import ảnh ngoài vào Asset Manager.
3. **Hệ tọa độ**: Normalized `[0.0..1.0]` với `[0, 0]` là góc trên-trái, `y = 0.88` là mặt đất chuẩn.
4. **Đơn vị**: Thời gian tính bằng **giây** (`time`, `duration`), góc xoay tính bằng **độ** (`rotation`).

## 2. Phân biệt Asset ID và Instance ID
- `characters[].asset`: ID tài nguyên/manifest nhân vật trong thư viện (có thể dùng lại cho nhiều nhân vật).
- `characters[].id`: Instance ID duy nhất trong scene (ví dụ `monk_a`, `monk_b` cùng dùng `"asset": "chibi_monk"`).

## 3. Các tình huống mẫu nhanh
- **Đứng nói**: `{ "time": 1, "target": "monk_a", "action": "talk", "duration": 3 }`
- **Đi vào/rời cảnh**: `{ "time": 0, "target": "monk_a", "action": "move", "from": [-0.1, 0.88], "to": [0.3, 0.88], "duration": 2.5 }`
- **Đổi biểu cảm**: `{ "time": 3, "target": "monk_a", "action": "set_emotion", "value": "shocked" }`
- **Quy tắc hiển thị bàn tay**:
  - Mặc định nhân vật Chibi chỉ hiện **đầu và thân** (`left_hand` và `right_hand` mặc định `visible: false`). Không hiển thị tay trong `idle`, `walk`, `run`, `talk`, `blink`, `laugh`, `cry`.
  - Bàn tay chỉ tự động hiện khi có tương tác đạo cụ: `hold_item`, `give_item`, `receive_item`, `use_item` hoặc `props[].attach` / `transfer` đang hoạt động, và tự ẩn khi kết thúc hành động.
  - Hỗ trợ 1 tay (`"hand": "left" | "right"`) hoặc 2 tay (`"hand": "both"` / `"two_handed": true`), hoặc ghi đè trực tiếp qua `characters[].layers.left_hand.visible = true` / keyframe `left_hand.visible`.
- **Cầm & chuyển đồ vật**: dùng `props[].attach` hoặc `props[].transfer` (`from_target`, `to_target`, `time`, `duration`).
- **Camera zoom & follow**: `"camera": { "follow": "monk_a", "keyframes": [{"time": 0, "zoom": 1.0}, {"time": 5, "zoom": 1.35}] }`.
- **Hiệu ứng & âm thanh**: khai báo trong `effects[]` và `audio[]` của từng scene.
- Xem thêm 18 ví dụ đầy đủ tại `docs/CHIBI_EXAMPLES.md` và `demos/chibi_story_60s_demo.json`.

