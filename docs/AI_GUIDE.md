# TOOL_VIDEO_2D V4 — Hướng dẫn dành cho AI tạo JSON

Tài liệu này mô tả chính xác các thành phần mà engine **TOOL_VIDEO_2D V4** hỗ trợ. Chỉ sử dụng đúng tên trường, `type`, `pose`, `expression`, `easing` có trong tài liệu này (hoặc trong `schema_v4.json`).

## 1. Cấu trúc gốc JSON V4
```json
{
  "schema_version": "4.0",
  "title": "Tên video",
  "resolution": "1920x1080",
  "fps": 30,
  "seed": 42,
  "render_settings": { "quality": "standard", "bitrate": "3500k" },
  "theme": {
    "palette": "modern_comic",
    "background_color": "#f4f6fa",
    "colors": { "accent_warm": "#f6ce4e" }
  },
  "assets": { },
  "animation_presets": { },
  "scenes": [ ]
}
```
- `resolution`: hỗ trợ `1920x1080` (16:9), `1080x1920` (9:16), `1080x1080` (1:1), `3840x2160` (4K), v.v. (chiều rộng & cao là số chẵn).
- Tọa độ `x, y, width, height`: dùng hệ chuẩn hóa `[0.0 .. 1.0]` theo khung hình (ví dụ `x: 0.5, y: 0.5` là tâm khung hình).

## 2. `assets` (Asset Registry tái sử dụng)
Định nghĩa một lần ở gốc, gọi lại trong `scenes[].objects` bằng `"asset_id": "tên_asset"`:
```json
"assets": {
  "brain_svg": {
    "type": "svg",
    "width": 0.28,
    "height": 0.28,
    "svg": "<svg viewBox='0 0 200 200'>...</svg>"
  }
}
```
> Bảo mật SVG: cấm `<script>`, `<!DOCTYPE>`, `<!ENTITY>`, `on*=`, `javascript:`, URL `http://`/`file://`. Hỗ trợ màu từ theme qua `fill="theme:accent_warm"`.

## 3. Các loại `objects[].type` được hỗ trợ
- **Hình học**: `rect`, `rounded_rect`, `circle`, `ellipse`, `line`, `polyline`, `polygon`, `triangle`, `arc`, `bezier`, `path`, `group`.
- **SVG & Văn bản**: `svg` (inline `svg` hoặc `svg_file` trong `assets/`), `text` (hỗ trợ tiếng Việt có dấu, tự ngắt dòng theo `width`), `counter` (`value`, `format`, `prefix`, `suffix`).
- **Motion Graphics & Biểu đồ**: `arrow` (`x1, y1, x2, y2, path_reveal`), `flow_particles` (`points`, `count`, `speed`, `particle_radius`), `highlight_circle`, `progress_bar` (`value` 0..1), `info_card`, `bar_chart` (`values`), `line_chart` (`values`, `path_reveal`), `pie_chart` (`values`), `donut_chart` (`values`).

### Thuộc tính chung của mọi object
`id`, `type`, `asset_id`, `parent`, `x`, `y`, `width`, `height`, `scale`, `scale_x`, `scale_y`, `rotation`, `opacity`, `visible`, `z_index` (`< 100` dưới foreground, `>= 100` trên foreground), `fill`, `stroke`, `stroke_width`, `corner_radius`, `gradient`, `attach`: `{"target_id": "hero", "anchor": "r_hand"|"l_hand"|"head"|"hip"|"foot", "offset_x": 0, "offset_y": 0}`.

## 4. `scenes[].characters` & Poses / Expressions
- **Nhân vật có sẵn (`characters.json`)**: `hero`, `boss`, `friend`, `assistant`.
- **Poses**: `idle`, `standing_talk`, `sitting`, `sitting_talk`, `phone_call`, `pointing`, `waving`, `shrug`, `facepalm`, `thinking`, `crossed_arms`, `walking`, `running`, `jumping`, `lying`, `sleeping`, `eating`, `drinking`, `reading`, `working`, `rub_eyes`.
- **Expressions**: `neutral`, `happy`, `sad`, `angry`, `surprised`, `smug`, `tired`, `worried`, `talking`, `laughing`.

## 5. `scenes[].animations` (Keyframe Animation)
```json
{
  "target_id": "brain_1",
  "property": "scale",
  "easing": "ease_in_out",
  "loop": false,
  "ping_pong": false,
  "keyframes": [
    { "t": 0.0, "value": 0.6 },
    { "t": 1.5, "value": 1.15, "easing": "elastic" }
  ]
}
```
- **Properties**: `x`, `y`, `scale`, `scale_x`, `scale_y`, `rotation`, `opacity`, `visible`, `color`, `fill`, `stroke`, `stroke_width`, `path_reveal`, `value`, `camera_x`, `camera_y`, `camera_zoom`, `pose`, `expression`, `facing`.
- **Easings**: `linear`, `ease_in`, `ease_out`, `ease_in_out`, `smoothstep`, `cubic`, `bounce`, `elastic`.

## 6. `scenes[].camera`
- Chuỗi preset: `static`, `wide_shot`, `medium_shot`, `close_up`, `slow_zoom_in`, `slow_zoom_out`, `pan_left`, `pan_right`, `pan_up`, `pan_down`.
- Object động: `{"focus_target": "id_doi_tuong", "shot": "wide|medium|close_up", "zoom": 1.8}` hoặc kết hợp `animations` với `target_id: "camera"` (`camera_x`, `camera_y`, `camera_zoom`).
- Gợi ý kích thước nhân vật cho video Explainer 1080p: dùng `scale: 1.4` – `2.0` (hoặc `shot: "medium"` / `"close_up"`) để nhân vật rõ nét, không bị nhỏ lọt thỏm trong khung hình.

## 7. Dynamic Code-Defined Character System (Tự thiết kế nhân vật & trang phục bằng JSON/SVG)
AI có thể tự thiết kế nhân vật mới hoàn toàn trong JSON (không cần sửa mã Python) thông qua `character_definitions` ở root JSON hoặc trường `design` trực tiếp trong `scenes[].characters[]`:

```json
{
  "character_definitions": {
    "custom_scientist": {
      "height_scale": 1.02,
      "body": {
        "torso_length": 98,
        "anchors": {
          "neck": [0, 0],
          "l_shoulder": [-35, 18],
          "r_shoulder": [35, 18],
          "l_hip": [-18, 98],
          "r_hip": [18, 98]
        },
        "torso_path": "M -24 0 C -36 5 -38 20 -37 42 L -41 96 Q 0 103 41 96 L 37 42 C 38 20 36 5 24 0 Z",
        "fill": "#f8fafc",
        "stroke": "#111111",
        "stroke_width": 4.0,
        "clothing_layers": [
          {"type": "polygon", "points": [[-14, 0], [0, 36], [14, 0]], "fill": "#0ea5e9", "stroke": "#111111"},
          {"type": "rect", "x": 11, "y": 36, "width": 14, "height": 16, "rx": 2, "fill": "#e2e8f0", "stroke": "#111111"}
        ]
      },
      "head": {
        "offset": 58, "rx": 64, "ry": 61, "skin_color": "#ffffff",
        "hair_style": "spiky_crop", "hair_color": "#94a3b8",
        "eyes": {"style": "cartoon", "iris_color": "#0284c7", "glasses": true}
      },
      "limbs": {"style": "bezier", "hand_style": "cartoon", "shoe_color": "#1e293b"},
      "accessories": [
        {"attach": "head", "svg": "<svg viewBox='0 0 140 70'>...</svg>", "x": -70, "y": -90, "width": 140, "height": 68}
      ]
    }
  }
}
```

- **HERO cố định**: `main_character` (giữ nguyên đầu tròn trắng, tóc đen, má hồng, giày đen đế trắng; có thể đổi `clothing_style`: `tshirt`, `shirt_collar`, `vest`, `blazer`, `hoodie`...).
- **Body Base & Anchors**: Hệ thống xương FK tự động đọc 5 anchor (`neck`, `l_shoulder`, `r_shoulder`, `l_hip`, `r_hip`), hỗ trợ `torso_svg`, `torso_path` (SVG path `d`), hoặc preset `body_shape` + `clothing_style`.
- **Clothing & Accessories Layers**: Hỗ trợ `path`, `rect`, `circle`, `ellipse`, `polygon`, `polyline`, `line`, `bezier`, và `svg` inline; mọi layer trên thân tự động xoay theo `torso`.
- **Limbs**: `limbs.style = "bezier"` vẽ tay chân cong mềm mại theo khớp `shoulder -> elbow -> hand` và `hip -> knee -> ankle`, bảo toàn chiều dài xương và không dùng sleeve rig phức tạp.

---

## 7. V5 Dynamic Animation, Unified Art Style & Object Interaction API

### 7.1. Unified Character Art Style (Mặc định)
- Tất cả NPC (cả preset `npc_*` và `character_definitions`) dùng mặc định:
  - `skin_color`: `"#FFFFFF"` (da trắng, bàn tay đồng bộ màu da)
  - `cheeks`: `true`, `cheek_color`: `"#F5B1BC"` (má hồng tự định vị theo `rx`/`ry` đầu & hướng nhìn)
  - `iris_color`: `"#111111"` (mắt đen), `stroke`: `"#111111"`
- Vẫn giữ nguyên ngoại hình riêng (tóc, hình dáng đầu `rx`/`ry`, chiều cao `height_scale`, `torso_path`, trang phục, kính mắt) và cho phép ghi đè `skin_color`, `cheek_color`, `cheeks: false`, `iris_color` trong JSON.

### 7.2. Walking & Running Speed Control
- Trên `scene.characters[]` hoặc keyframe `animations[]`:
  - `walk_speed` (hoặc `speed`): `"slow"` (`0.72`), `"normal"` (`1.45`, mặc định +45%), `"fast"` (`1.90`), `"hurry"` (`2.35`), `"run"` (`3.00`), hoặc số thực tùy chỉnh trong `[0.2, 5.0]`.
  - `move_to: [nx, ny]`, `move_duration` (giây), hoặc `movement_path: [{"t": 0.0, "x": 0.15, "y": 0.84, "easing": "linear"}, ...]`.
  - `facing: "auto" | "left" | "right" | "front" | "three_quarter" | "back"`.
  - Chu kỳ bước chân tự động đồng bộ theo quãng đường di chuyển `distance_px` để không trượt chân.

### 7.3. Smooth Pose Transitions & Dynamic Keyframes
- Chuỗi hành động mượt trực tiếp trên `character.actions` (hoặc `pose_sequence`) hoặc qua `animations[]` (`property: "pose"`):
  ```json
  "actions": [
    { "t": 0.0, "pose": "sleeping", "expression": "sleepy" },
    { "t": 1.0, "pose": "sitting", "transition": 0.45, "easing": "ease_in_out" },
    { "t": 2.0, "pose": "standing", "transition": 0.35 },
    { "t": 2.4, "pose": "walking", "transition": 0.25 },
    { "t": 4.0, "pose": "holding_phone", "transition": 0.35 }
  ]
  ```
- Các thuộc tính keyframe mới cho nhân vật trong `animations[]`:
  - Khớp xoay (đơn vị độ): `head_rotation` (`-35..35`), `torso_rotation` (`-90..90`), `l_arm`, `r_arm` (`-165..165`), `l_elbow`, `r_elbow` (`-145..145`), `l_leg`, `r_leg` (`-95..105`), `l_knee`, `r_knee` (`-135..18`).
  - IK mục tiêu (tọa độ chuẩn hóa `[nx, ny]` `0.0..1.0`): `l_hand_target`, `r_hand_target`, `l_foot_target`, `r_foot_target` (hoặc khai báo tĩnh qua `hand_targets` / `foot_targets`).

### 7.4. Hand Gesture System & Object Interaction
- `hand_gesture`, `l_hand_gesture`, `r_hand_gesture` (cả tĩnh và keyframe): `"relaxed"`, `"open_palm"`, `"fist"`, `"pointing"`, `"holding"`, `"grabbing"`, `"thumbs_up"`, `"waving"`, hoặc custom SVG qua `limbs.hand_svg`.
- Gắn vật thể theo thời điểm tương tác trên `objects[]`:
  ```json
  "attach": { "target_id": "main_character", "anchor": "r_hand", "start_t": 2.5, "end_t": 5.0, "offset_x": 0.0, "offset_y": -0.02 }
  ```
- Xem ví dụ hoàn chỉnh tại `demos/v5_dynamic_animation_suite.json`.





---

## 8. V7 Pure Vector Engine (JSON / SVG / Semi-Flat Editorial)

### 8.1. Nguyên tắc Pure Vector
- Tab Vector Animation hoạt động **100% bằng code JSON/SVG**, không dùng model sinh ảnh AI và không dùng API trả phí.
- Hỗ trợ `render_mode`: `"vector_only"` (mặc định) hoặc `"hybrid_vector"` (kết hợp thêm PNG/SVG nhập ngoài).

### 8.2. Graphics API (Khả năng vẽ tự do bằng JSON/SVG)
- Hình khối vector cơ bản & nâng cao trong `objects[]`: `rect`, `rounded_rect`, `circle`, `ellipse`, `line`, `polyline`, `polygon`, `triangle`, `arc`, `bezier` (cubic), `quadratic_bezier`, `path`, `svg`, `group` (nested transforms + `parent`), `text`, `arrow`, `flow_particles`, `highlight_circle`, `progress_bar`, `counter`, `info_card`, `bar_chart`, `line_chart`, `pie_chart`, `donut_chart`.
- **Gradient đa điểm dừng**: hỗ trợ `gradient: { "type": "linear" | "radial", "stops": [[0.0, "#fde68a"], [1.0, "#f59e0b"]] }` hoặc `"colors": [...]`.
- **SVG chuẩn**: hỗ trợ `<linearGradient>`, `<radialGradient>`, `<clipPath>`, `<mask>`, `<g>` qua `type: "svg"` hoặc `svg_file`.
- **Phân lớp chiều sâu (10 lớp)**: `z_index < 100` (hậu cảnh & prop phía sau nhân vật), `z_index >= 100` (tiền cảnh, đồ vật che chân, đồ họa, hiệu ứng, phụ đề).

### 8.3. Interactive Vector Props & Character Interaction
- Props dựng sẵn (`type: "vector_prop"`): `vector_sofa`, `vector_desk`, `vector_bed`, `vector_chair`, `vector_table` (tự tách lớp `rear` và `front` cho bàn/giường để che chân nhân vật tự nhiên).
- Trên `characters[]`: dùng `interaction` (`"sit_on_chair"`, `"sit_on_sofa"`, `"sit_on_bed"`, `"lie_on_bed"`, `"stand_beside_table"`, `"hold_phone"`, `"hold_book"`, `"pick_up_object"`, `"put_down_object"`, `"open_door"`, `"walk_behind_object"`, `"walk_in_front_of_object"`) + `interact_with` để căn khớp vị trí, tỷ lệ và pose theo anchor.

### 8.4. Dynamic Depth Sorting & Multi-Layer Occlusion
- Mặc định `depth_sorting: "auto"` sắp xếp thứ tự vẽ từng frame theo **tọa độ Y điểm tiếp xúc mặt đất (`ground_contact` / `foot_y`)** có ngưỡng trễ chống nhấp nháy (`4px`).
- Các trường điều khiển bằng JSON trên `scene`, `objects[]`, `interactive_props[]`, `characters[]`:
  - `depth_sorting`: `"auto"` | `"manual"`.
  - `depth_anchor` / `ground_contact`: tọa độ điểm chạm sàn `[nx, ny]` hoặc số thực Y để sắp xếp chiều sâu (áp dụng cho cả `vector_prop`, `svg`, `prop`, `group`).
  - `depth_layer`: `"background"` | `"midground"` | `"foreground"` (ép lớp cố định khi cần).
  - `depth_override`: giá trị Y/độ sâu tùy chỉnh (hỗ trợ cả keyframe động trong `animations[]`).
  - `debug_depth_overlay`: `true` | `false` (mặc định `false` — chỉ bật để kiểm tra anchor và thứ tự render).
- Đồ vật nhiều lớp (`vector_sofa`, `vector_desk`, `vector_bed`, `vector_table`) tự tách lớp `rear` và `front`: khi nhân vật đi phía trước (`foot_y > sofa_y`) toàn bộ sofa nằm sau nhân vật; khi đi sau nằm sau sofa; khi `sit_on_sofa` nhân vật nằm giữa lớp lưng và tay vịn trước.

### 8.5. Vector Hand System V2 (16 Hand Poses)
- Hỗ trợ 16 tư thế bàn tay cartoon 4 ngón nối khít cổ tay (`l_hand_gesture`, `r_hand_gesture`, `hand_gesture`):
  `relaxed_hand`, `open_hand`, `fist`, `pointing`, `thumbs_up`, `thumbs_down`, `holding`, `gripping`, `waving`, `pinch`, `typing`, `writing`, `touching`, `palm_up`, `palm_down`, `peace`.
- Đi bộ đa dạng: `walking`, `walk_with_phone`, `walk_carrying`, `start_walk`, `stop_walk`, `turn_around`, `running`.

### 8.6. Motion Path, Collision & Smart Validator (3 cấp độ)
- `motion_path` trên `objects[]` và `characters[]`: hỗ trợ `"type": "straight" | "polyline" | "quadratic_bezier" | "cubic_bezier" | "svg_path"`, `duration`, `start_t`, `loop`, `reverse`, `easing`, `auto_rotate` (tốc độ đều theo độ dài cung).
- Collision & Walkable: khai báo `walkable_area: {x_min, x_max, y_min, y_max}` và `obstacle_zones: [{id, x, y, width, height}]` trên scene để Validator kiểm tra nguy cơ xuyên vật thể.
- `validate_v4_document` trả về 3 cấp độ: `errors` (chặn render), `warnings` (ngồi không ghế, xuyên vật cản, đứng yên khi walking...), `suggestions` (gợi ý thẩm mỹ). Không tự động sửa JSON gốc.

### 8.7. Demo V7 chuẩn Schema
- Demo 3 cảnh Vector chuẩn: `demos/v7_pure_vector_demo.json`
- Demo 9 trường hợp Depth Sorting: `demos/v7_depth_sorting_demo.json`
- Demo tổng hợp Nâng cấp V7 (TEST 1–7): `demos/v7_smart_animation_upgrade_demo.json`
- Schema JSON: `schema_v4.json`.
