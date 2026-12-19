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

---

## 9. V8 Cinematic Vector FX Engine

V8 nâng cấp tab Vector Animation thành hệ thống dựng phim tài liệu / explainer chuyên nghiệp, chạy **100% local**, tương thích ngược hoàn toàn với JSON V4/V5/V7, không ảnh hưởng Tab 1 (Voice) hay Tab 2 (Chibi).

### 9.1. Cấu trúc JSON gốc & Quality Presets
```json
{
  "schema_version": "8.0",
  "title": "Video Title",
  "resolution": "1920x1080",
  "fps": 30,
  "quality_settings": { "preset": "standard" },
  "scenes": [ ... ]
}
```
- `quality_settings.preset`: `"preview"` (giảm mật độ particle 0.45x, bloom 0.25x, tắt hậu kỳ nặng), `"standard"` (mặc định, tối ưu YouTube 1080p, particle 1.0x, bloom 0.33x), `"ultra"` (particle 1.35x, shadow mềm hơn, bloom 0.5x).

### 9.2. Thứ tự Compositing (Compositing Order)
1. Static Background & Under-objects (`z_index < 100`)
2. Dynamic Shadows (`scenes[].shadows[]`, vẽ 1 pass chống chồng bóng bẩn)
3. Environment FX hậu cảnh (`scenes[].effects[]` có `z_index < 40`, ví dụ mưa ngoài cửa sổ)
4. Dynamic Characters & Objects (sắp xếp theo V7 Depth Sorting + V8 `parallax_factor` & `object_effects`)
5. Static Over-objects (`z_index >= 100`)
6. Environment FX tiền cảnh (`scenes[].effects[]` có `z_index >= 40`)
7. Dynamic Lighting (`scenes[].lighting[]`, light falloff 1/4 res + screen/additive blend)
8. Camera 2.5D Crop/Zoom (`scenes[].camera_effects`)
9. Cinematic Post Processing (`scenes[].post_processing`, **áp dụng trước phụ đề**)
10. Motion Graphics & Narration Cues (`scenes[].motion_graphics[]`, `scenes[].animation_cues[]`)
11. Phụ đề (`subtitle_overlay`, luôn giữ sắc nét, không bị mờ/grain)

### 9.3. Environment FX (`scenes[].effects[]`)
- **22 loại hỗ trợ**: `rain`, `raindrops`, `snow`, `dust`, `fog`, `smoke`, `steam`, `clouds`, `stars`, `sparkle`, `lightning`, `wind`, `falling_leaves`, `bubbles`, `fireflies`, `water_ripple`, `water_splash`, `embers`, `confetti`, `speed_lines`, `shockwave`, `floating_particles`.
- **Tham số**: `type`, `intensity` (`0.0–2.0`, mặc định `1.0`), `density` (`0.1–2.5`, mặc định `1.0`), `speed` (`0.1–3.0`), `direction` (độ), `color` (hex), `opacity` (`0.0–1.0`), `size`, `spread`, `gravity`, `wind`, `seed` (int, deterministic), `start_t`, `end_t`, `fade_in`, `fade_out`, `z_index` (mặc định `60`; `< 40` vẽ sau nhân vật), `target_id`, `region`: `[x0, y0, x1, y1]` (chuẩn hóa `0..1` để giới hạn vùng, ví dụ mưa chỉ ngoài cửa sổ).

### 9.4. Dynamic Lighting & Shadows (`scenes[].lighting[]`, `scenes[].shadows[]`)
- **15 loại ánh sáng**: `ambient_light`, `point_light`, `spot_light`, `directional_light`, `area_light`, `rim_light`, `light_cone`, `god_rays`, `window_light`, `screen_light`, `neon_glow`, `flickering_light`, `pulsing_light`, `moving_light`, `day_night_light`.
  - Tham số: `type`, `x`, `y`, `color`, `intensity` (`0.0–2.0`), `radius` (`0.05–1.5`), `angle`, `softness`, `target_id` (bám theo nhân vật/đồ vật chuyển động), `start_t`, `end_t`.
- **7 loại bóng**: `contact_shadow`, `soft_shadow`, `drop_shadow`, `ambient_shadow`, `ground_shadow`, `long_shadow`, `dynamic_character_shadow`.
  - Tham số: `type`, `intensity` (`0.0–1.0`), `opacity`, `angle`, `length`, `target_id`.

### 9.5. Cinematic Post Processing (`scenes[].post_processing`)
- **12 Color Presets**: `cinematic_warm`, `cinematic_cool`, `documentary`, `warm_cozy`, `dark_moody`, `clean_explainer`, `retro`, `sunset`, `night`, `dramatic`, `pastel`, `noir`.
- **17 thông số điều chỉnh**: `bloom`, `glow`, `vignette`, `film_grain`, `color_grade`, `depth_of_field`, `background_blur`, `motion_blur`, `radial_blur`, `chromatic_aberration`, `exposure`, `contrast`, `saturation`, `temperature`, `highlights`, `shadows`, `fade`.

### 9.6. Scene Transitions (`scenes[].transition`)
- **24 chuyển cảnh (không làm lệch tổng thời lượng audio/timeline)**:
  `cut`, `crossfade`, `dip_to_black`, `dip_to_white`, `flash`, `slide_left`, `slide_right`, `slide_up`, `slide_down`, `wipe`, `circle_reveal`, `iris_reveal`, `mask_reveal`, `zoom_in`, `zoom_out`, `whip_pan`, `blur_transition`, `spin_transition`, `push_transition`, `match_cut`, `glitch_transition`, `pixel_dissolve`, `radial_wipe`, `diagonal_wipe`.
- Cấu hình: `{"type": "crossfade", "duration": 0.5, "easing": "ease_in_out", "sfx": "whoosh"}`.

### 9.7. Camera 2.5D & Parallax (`scenes[].camera_effects` & `objects[].parallax_factor`)
- **15 chế độ camera**: `slow_zoom_in`, `slow_zoom_out`, `pan`, `tilt`, `dolly_in`, `dolly_out`, `orbit`, `shake`, `handheld_drift`, `follow_target`, `focus_pull`, `rack_focus`, `push_in`, `pull_out`, `dramatic_snap`.
- Trên object: `parallax_factor` (`0.1` sky, `0.3–0.5` far bg, `1.0` main plane giữ nguyên tương tác, `1.3` foreground), `camera_ignore: true` nếu cố định theo màn hình.

### 9.8. Motion Graphics (`scenes[].motion_graphics[]`) & Object FX (`objects[].object_effects[]`)
- **38 Motion Graphics**: `pop_label`, `kinetic_typography`, `typewriter`, `word_reveal`, `character_reveal`, `text_bounce`, `text_slide`, `text_scale`, `text_rotation`, `text_highlight`, `underline_reveal`, `handwriting_reveal`, `stamp_effect`, `thought_bubble`, `speech_bubble`, `lower_third`, `chapter_title`, `location_card`, `time_card`, `animated_counter`, `animated_progress_bar`, `animated_checklist`, `animated_arrows`, `animated_highlight`, `animated_circle`, `animated_diagram`, `split_screen`, `comparison_card`, `before_after`, `timeline_graphic`, `gauge`, `animated_bar_chart`, `animated_line_chart`, `animated_pie_chart`, `animated_donut_chart`, `network_diagram`, `flow_diagram`, `icon_reveal`.
- **33 Object FX**: `pop_in`, `pop_out`, `bounce_in`, `bounce_out`, `elastic_in`, `elastic_out`, `fade_in`, `fade_out`, `slide_in`, `slide_out`, `rotate_in`, `rotate_out`, `scale_in`, `scale_out`, `squash_and_stretch`, `floating`, `breathing`, `pulsing`, `shaking`, `vibrating`, `wobble`, `swinging`, `spinning`, `orbiting`, `blinking`, `glowing`, `flickering`, `path_reveal`, `stroke_reveal`, `mask_reveal`, `dissolve`, `particle_dissolve`, `morph`.

### 9.9. Audio SFX & Narration Cues (`scenes[].audio_effects[]`, `scenes[].animation_cues[]`)
- **26 SFX tổng hợp local (`sfx.wav` + ducking với `narration.wav`)**: `whoosh`, `swoosh`, `pop`, `click`, `tick`, `tap`, `ding`, `thud`, `impact`, `boom`, `riser`, `sparkle`, `notification`, `keyboard`, `footsteps`, `door_open`, `door_close`, `paper`, `scribble`, `shutter`, `heartbeat`, `wind`, `rain`, `thunder`, `water`, `transition`.
- **Narration-Synced Cues**: hỗ trợ `at: {"seconds": 1.5}`, `at: {"scene_ratio": 0.4}`, `at: {"sentence_id": "seg_1"}`, hoặc `at: {"word": "dopamine", "occurrence": 1}` (nếu timeline chỉ có timestamp cấp câu, engine sẽ neo về đầu câu và ghi cảnh báo trung thực, không đoán mù).

### 9.10. Smart Scene Pacing & Giới hạn thực tế
- Khuyến khích mỗi cảnh dài `3–8 giây`, luân phiên Wide Shot / Medium Shot / Close-up / Infographic / Split Screen / Data Visualization; không lạm dụng blur/grain hay chuyển cảnh dồn dập.
- **Giới hạn thực tế**:
  - `morph` chỉ nội suy scale/opacity/transform hoặc path tương thích, chưa hỗ trợ morphing giữa hai `<svg>` khác cấu trúc đỉnh.
  - `orbit` camera là giả lập 2.5D trên mặt phẳng 2D bằng parallax + pan/zoom, không phải 3D mesh thật.
  - Chưa có GPU shader riêng cho particle/lighting (xử lý bằng NumPy/Pillow vectorized trên CPU ở độ phân giải tối ưu + GPU fast-path giữ nguyên cho cảnh không dùng V8 FX).
- **Demo & Kiểm thử**: `demos/v8_science_explainer_60s.json`, `tests/test_v8_cinematic_fx.py`.

---

## 10. V8.2 Visual Quality & Character Animation Upgrade

### 10.1. Hand System V3 (Simple / Mitten / Expressive + LOD + 25 Gestures)
- 3 mức chi tiết (`hand_lod` trên `characters[]`): `"auto"` (mặc định), `"simple"` (hình hạt đậu cho cảnh xa), `"mitten"` (bàn tay cartoon bo tròn mặc định cho cảnh trung/thả lỏng), `"expressive"` (tối đa 4 ngón tròn mũm mĩm cho cảnh cận hoặc cử chỉ chỉ/cầm).
- 25 hand gestures (`hand_gesture`, `l_hand_gesture`, `r_hand_gesture`): `relaxed_hand`, `open_hand`, `fist`, `pointing`, `thumbs_up`, `thumbs_down`, `holding`, `gripping`, `waving`, `pinch`, `typing`, `writing`, `touching`, `palm_up`, `palm_down`, `peace`, `mitten`, `hidden_hand`, `resting_hand`, `holding_phone`, `holding_book`, `holding_cup`, `holding_pen`, `supporting_head`, `hand_in_pocket`.

### 10.2. Limb Visibility & Sleeping/Lying Poses
- Điều khiển ẩn từng bộ phận (`characters[].limb_visibility`):
  ```json
  "limb_visibility": { "left_arm": false, "left_leg": false, "right_leg": false }
  ```
  Hỗ trợ: `left_arm`, `right_arm`, `left_hand`, `right_hand`, `left_leg`, `right_leg`, `left_foot`, `right_foot`, `shoes`.
- Các pose nằm/ngủ đã chuẩn hóa góc tay theo `torso` (`l_arm`/`r_arm` hướng dọc thân/chăn, `l_leg`/`r_leg` duỗi ngang `80°–89°` trên đệm, không chống chân xuống sàn): `sleeping`, `lying`, `sleeping_on_side`, `sleeping_on_back`, `lying_on_back`, `lying_on_side`, `lying_with_phone`, `lying_with_phone_two_hands`, `resting_on_bed`, `sitting_on_bed`, `waking_up`, `stretching_in_bed`, `getting_out_of_bed`. Các pose ngủ tự động nhắm mắt và bỏ giày (`barefoot`); `lying_with_phone` / `lying_with_phone_two_hands` hướng ánh mắt về phía màn hình điện thoại.
- **Bed Anchor System & Foreground Blanket (`vector_bed` + `interaction: "lie_on_bed"` / `"sleep_on_bed"`)**: hỗ trợ `mattress_surface`, `pillow_anchor`, `head_rest_anchor`, `torso_rest_anchor`, `hip_rest_anchor`, `blanket_start`, `bed_edge`, `foot_contact`. Để nhân vật nằm **dưới chăn**, tách lớp chăn (`blanket`) thành object riêng với `z_index: 105, depth_sorting: "manual"` (che thân/chân nhân vật `z_index: 50`, nằm dưới điện thoại `z_index: 115`). Với `speech_bubble` / `thought_bubble`, truyền `target_id: "main_character"` cùng `offset_x`, `offset_y` để neo bong bóng sát đầu nhân vật. Demo chuẩn: `demos/v82_1_lying_with_phone_demo.json` và `demos/Luoi_Nhac_V8_Cinematic_Test_111s_v83_fixed.json`.

### 10.3. Depth Sorting cho Card/Icon & Visual Validator
- Các object SVG/panel nền có `z_index < 10` (hoặc không có metadata 2.5D) được xếp đúng theo `z_index` để icon (`z_index: 20`) luôn hiển thị phía trên thẻ thông tin (`z_index: 1`).
- `validate_v4_document` bổ sung kiểm tra heuristic V8.2: độ tương phản chữ/nền (`text.contrast`), thẻ trống (`card.empty`), lặp bố cục liên tiếp (`composition.diversity`), quá tải hiệu ứng (`effects.count`).
- **Storyboard Thumbnails API**: `POST /api/v8/storyboard/thumbnails` xuất thumbnail từng cảnh + cảnh báo validator mà không cần render full MP4.

### 10.4. Quy tắc dành cho AI Director
1. Không dùng một màu nền xanh đậm cho toàn bộ video; luân phiên 12 bảng màu trong `v8/color_harmony.py` (`warm_interior`, `cool_interior`, `bright_daylight`, `clean_educational`, `dark_dramatic`, `night`, `sunset`, ...).
2. Luôn đảm bảo độ tương phản chữ/nền rõ ràng (tránh chữ tối như `#203d45` trên nền `#172c43`).
3. Với cảnh ngủ/nằm dưới chăn, dùng `pose: "sleeping"` hoặc `"lying_with_phone"` kết hợp `limb_visibility` để ẩn chân/tay bị chăn che.
4. Không lặp lại cùng bố cục 2 nhân vật đứng yên qua nhiều cảnh liên tiếp; ưu tiên hành động đời thường (ngồi làm việc, đọc sách, tập thể dục, cầm điện thoại).
5. Không để thẻ thông tin trống; luôn đặt icon/nội dung có `z_index > card.z_index`.

### 10.5. Trạng thái hỗ trợ V8.2
- **Đã hỗ trợ**: Hand System V3 (25 gestures + 3 LODs), `limb_visibility`, 9 pose ngủ/nằm, sửa depth sorting card/icon, 12 Color Harmony presets, Smart Visual Validator heuristics, Storyboard Thumbnails API, bản JSON sửa `demos/Luoi_Nhac_V8_Cinematic_Test_111s_v82_fixed.json`.
- **Hỗ trợ một phần**: Kiểm tra va chạm/thẩm mỹ trong Visual Validator là heuristic; `dynamic_character.py` nhận tham số `limb_visibility`/`hand_lod` nhưng ưu tiên dùng rig chuẩn `main_character` & `npc_*` cho biểu cảm tay chi tiết.

---

## 11. V8.3 Production Ready Specification

### 11.1. SVG Gradients (`<linearGradient>` / `<radialGradient>`)
- `v4/svg_renderer.py` hỗ trợ `<defs>` chứa `<linearGradient>` và `<radialGradient>` (`url(#id)`, `gradientUnits="objectBoundingBox" | "userSpaceOnUse"`, `<stop offset="..." stop-color="..." stop-opacity="..."/>`).

### 11.2. Subtitle Engine & SRT / Timeline Synchronization
- Cấu hình ở root JSON (`subtitle_style` hoặc `subtitle_settings`):
  ```json
  "subtitle_settings": {
    "enabled": true,
    "burn_in": true,
    "font_size": 44,
    "font_color": "#ffffff",
    "outline_color": "#111111",
    "outline_width": 3,
    "bg_opacity": 0.65,
    "position": "bottom",
    "align": "center",
    "max_lines": 2,
    "shadow": true
  }
  ```
- Nguồn phụ đề theo thứ tự ưu tiên trên global timeline (`global_t`): `subtitles[]` inline -> `subtitle_file` (`.srt` / `.vtt`) -> `audio_timeline` / `timeline_data` từ `TOOL_VOICE_2D` -> `scenes[].subtitle`.
- API & UI trong tab Vector Animation: `POST /api/v8/subtitles/parse-srt`, `POST /api/v8/subtitles/export-srt`, cùng bảng điều khiển bật/tắt phụ đề, cỡ chữ, màu chữ, vị trí, nền mờ ngay trong UI.
- Phụ đề luôn được composite ở bước cuối cùng **sau** camera, lighting, bloom và color grading để giữ sắc nét.

### 11.3. Clean Export & Bản sửa chuẩn sản xuất
- Mặc định `debug_depth_overlay` và `debug_perf_overlay` đều tắt (`false`) khi xuất MP4 chính thức.
- Bản sửa đầy đủ của video 111 giây: `demos/Luoi_Nhac_V8_Cinematic_Test_111s_v83_fixed.json`.
- Bộ kiểm thử Production Ready (TEST 01–23): `tests/test_v83_production_ready.py`.

### 11.4. Karaoke Word-by-Word Subtitle (Kiểu CapCut)
- Hỗ trợ 5 presets: `green_karaoke` (mặc định khi bật karaoke: chữ `#FFFFFF`, từ đang đọc `#A8F536`, cỡ `52px` ở 1080p, viền `#111111` `4px`, nền trong suốt `bg_opacity: 0.0`, `bottom_margin: 75`, tối đa `7` từ/cụm), `yellow_karaoke`, `cyan_karaoke`, `classic_white`, `custom`.
- Chế độ highlight (`highlight_mode`): `"active_word_only"` (chỉ từ đang đọc đổi màu, mặc định) hoặc `"cumulative"` (các từ đã đọc giữ màu).
- Định dạng word-level trong `subtitles[]` / `timeline_data.segments[]`:
  ```json
  {
    "text": "Sự lười nhác",
    "start": 0.0,
    "end": 1.0,
    "words": [
      {"text": "Sự", "start": 0.0, "end": 0.25},
      {"text": "lười", "start": 0.25, "end": 0.60},
      {"text": "nhác", "start": 0.60, "end": 1.0}
    ]
  }
  ```
- API: `GET /api/v8/subtitles/presets`, `POST /api/v8/subtitles/word-timestamps` (dùng word timestamps sẵn có hoặc `faster-whisper-base` cached local; nếu chỉ có timestamp cấp câu sẽ báo cảnh báo rõ ràng), `POST /api/v8/subtitles/export-ass` (xuất `.ass` chứa `\k` karaoke). Demo: `demos/v83_karaoke_subtitle_demo.json`.
- Khi `subtitle_settings.enabled = true` nhưng không có `subtitles`, `srt_path`, `timeline_data` hoặc `scene.subtitle`, `validate_v4_document` phát cảnh báo `subtitle.empty_data` để tránh âm thầm xuất video không phụ đề.

### 11.5. V8.3.1 Blanket Coverage, Smart VRAM, AI Review Pack & Quy tắc đạo diễn
- **Mức độ phủ chăn (`vector_bed.blanket_coverage`)**: hỗ trợ `"cover_legs"`, `"cover_waist"` (mặc định), `"cover_chest"`, `"no_blanket"`. Hỗ trợ nằm quay đầu hai hướng (`facing: "left"` | `"right"`). Khi cảnh có nhân vật nằm/ngủ (`lie_on_bed` / `sleep_on_bed`), `vector_bed__front` tự động đặt `depth_sorting: "manual"`, `z_index: 105`.
- **Smart VRAM Management**: `COMPILED_SCENE_CACHE` giới hạn `max_items=6` và tự giải phóng `static_under_gpu`/`static_over_gpu` khi evict; `gpu_compositor.trim_vram_caches(min_free_mb=1024)` tự kiểm tra khi chuyển cảnh để giữ ổn định trên RTX 3050 8GB và RTX 4050 6GB.
- **AI Review Pack**: `export_ai_review_pack()` / `POST /api/v8/review-pack` xuất file ZIP gồm `contact_sheet.jpg`, `frames/` (đầu/giữa/cuối mỗi cảnh), `project.json`, `timeline.json`, `subtitles.srt`, `words.json`, `render_report.json`, `render_log.txt`.
- **Character Action First & Đa dạng bố cục (tránh lặp đoạn 00:46–01:15)**: ưu tiên cho HERO thực hiện hành động (đọc sách, tập thể dục, làm việc tại bàn, cầm điện thoại, mệt mỏi/trì hoãn) thay vì chỉ hiển thị icon tĩnh; luân phiên bối cảnh (phòng ngủ, phòng làm việc, phòng khách, đường phố, công viên), góc máy (toàn/trung/cận), visual metaphor, infographic và comparison.

---

## 12. V9 Natural Character Animation & Spatial Intelligence

### 12.1. World Space, Ground Plane & Surface Attachment (`v9/spatial.py`)
- **`scene.ground_plane.y`** (hoặc `scene.ground_y`, mặc định `0.85`): mặt sàn chuẩn hóa của cảnh.
- **`objects[].snap_to_ground: true`**: tự động neo đáy object xuống `ground_plane.y`.
- **`objects[].on_surface: "<parent_id>"`** (kèm `surface_offset_x`, `surface_offset_y`, `inherit_parent_scale`): neo tự động đồ vật (laptop, cốc nước, đồng hồ...) lên `surface_anchor` của bàn/tủ/kệ mục tiêu và tự đặt `z_index = parent.z_index + 5`.
- **Bảng tỷ lệ thống nhất (`PROPORTION_TABLE`, `HERO = 1.0`)**: tham chiếu chuẩn cho `door`, `desk`, `table`, `coffee_table`, `nightstand`, `chair`, `sofa`, `bed`, `bookshelf`, `bench`, `laptop`, `monitor`, `keyboard`, `mouse`, `smartphone`, `book`, `cup`, `backpack`, `dumbbell`, `bicycle`, `car`, `tree`, `plant`, `alarm_clock`.

### 12.2. Character Animation V9 (`v5/skeleton.py`)
- **Biến thể đi bộ (`_WALK_8_PHASES`)**: `walking`, `slow_walk`, `tired_walk`, `sad_walk`, `confident_walk`.
- **Khởi động / Dừng / Quay đầu**: `idle_to_walk` (`start_walk`), `walk_to_idle` (`stop_walk`), `turn_around`.
- **Đi bộ cầm đồ vật (tay cầm giữ ổn định)**: `walk_with_phone`, `walk_with_book`, `walk_with_cup`, `walk_with_bag`, `walk_carrying`.
- **Tương tác & Diễn xuất mới**: `using_mouse`, `drinking`, `reading`, `worried`, `frustrated`, `disappointed`, `focused`.

### 12.3. Orientation & Physical Interaction (`v6/interaction.py`, `v6/vector_props.py`)
- `vector_desk` bổ sung `front_direction`, `keyboard_anchor`, `mouse_anchor`, `screen_focus_anchor`, `seat_anchor`.
- `INTERACTION_TO_POSE` hỗ trợ thêm: `use_mouse`, `read_book`, `drink_cup`, `sit_at_desk` (tự căn `facing` hướng về màn hình/bàn phím khi dùng `use_computer` / `use_keyboard` / `use_mouse`).

### 12.4. Smart Validator V9 (`v9/validator_v9.py`)
- Cảnh báo tự động: `spatial.floating_character`, `spatial.missing_surface_target`, `orientation.wrong_side`, `proportion.character_scale`, `proportion.object_scale`, `subtitle.overlap_risk`, `storytelling.scene_repetition` (tự bỏ qua nếu cảnh có `continuity_group`).
- Bộ 12 demo kiểm thử V9: `demos/v9_quality_test_suite_60s.json` và 11 file độc lập `demos/v9_*_test.json`.


---

## 13. Standard Character Pose & Motion Library (V9.3)

### 13.1. Pose Library (`v5/pose_library.py`)
- Tách biệt metadata 20 tư thế cốt lõi (`CORE_20_POSE_LIBRARY`) gồm: góc khớp, gesture bàn tay (`l_hand`, `r_hand`), điểm tiếp xúc (`contact_anchor`), thứ tự lớp (`limb_order`), hướng nhìn (`gaze`) và trọng tâm (`cog_offset`).
- **Đứng & Biểu cảm**: `idle`, `standing`, `thinking`, `pointing`, `waving`.
- **Ngồi**: `sitting`, `sitting_talk`, `typing`, `using_mouse`.
- **Nằm & Giường / Sofa**: `sleeping_on_back`, `sleeping_on_side`, `lying_on_stomach`, `lying_with_phone`, `lying_with_book`, `reclining_on_bed`, `lying_on_sofa`.
- **Di chuyển & Cầm nắm**: `walking`, `running`, `walk_with_phone`, `reading`, `drinking`, `holding_cup`.

### 13.2. Cartoon Hand System (`v5/hands.py`)
- Thiết kế đường Bezier liền khối (`Simple Cartoon Glove`) với 3 cấp LOD (`simple`, `mitten`, `expressive`) và 14 gesture chuẩn (`relaxed_hand`, `open_palm`, `closed_fist`, `pointing`, `thumbs_up`, `waving`, `gripping`, `holding_phone`, `holding_book`, `holding_cup`, `holding_pen`, `typing`, `touching`, `supporting_head`).

---

## 14. V9.11 – V9.13 World Scale, Cartoon Hands & Furniture Pose Refinement

### 14.1. Minimal Cartoon Hand Library (`v5/cartoon_hands_v911.py`)
- 18 tư thế bàn tay chuẩn (`relaxed_hand`, `open_palm`, `loose_fist`, `closed_fist`, `pointing`, `thumbs_up`, `waving`, `grip`, `keyboard_rest`, `keyboard_press`, `mouse_grip`, `writing_grip`, `phone_grip`, `phone_tap`, `cup_grip`, `book_grip`, `supporting_hand`, `talking_gesture`), đường nét trắng viền đen kích thước cố định đã duyệt.

### 14.2. Unified World Scale (`v9/world_scale.py`, `v6/vector_props.py`, `v4/scene_graph.py`)
- Chiều cao đứng chuẩn hóa `H = 1.00` (`scale = 1.0` mặc định, `360 px`), đồng bộ kích thước nội thất `vector_prop`:
  - `vector_bed`: `680 × 295 px` (`1.89 × 0.82H`, lòng đệm `1.38H`)
  - `vector_sofa`: `500 × 230 px` (`1.39 × 0.64H`)
  - `vector_desk`: `410 × 235 px` (`1.14 × 0.65H`)
  - `vector_chair`: `165 × 215 px` (`0.46 × 0.60H`)
  - `vector_door`: `235 × 520 px` (`0.65 × 1.44H`)
  - `vector_tv`: `290 × 320 px` (`0.81 × 0.89H`)
  - `vector_table`: `320 × 210 px` (`0.89 × 0.58H`)
  - `vector_laptop`: `115 × 80 px` (`0.32 × 0.22H`), `vector_desktop`: `165 × 115 px` (`0.46 × 0.32H`)

### 14.3. Sofa Arm Rigging & Bed Blanket/Phone Layering (V9.13)
- **Sofa poses**: `sitting_relaxed`, `sofa_relax`, `sofa_watch_tv`, `sofa_recline`, `sofa_phone`, `sitting_phone` giữ hai vai gắn đúng 2 mép trái/phải của thân áo và chân chạm sàn.
- **Lying with phone**: khi nhân vật dùng `lying_with_phone`, `lying_with_phone_two_hands` hoặc `lying_with_book` trên `vector_bed` có chăn (`blanket_coverage` khác `no_blanket`), engine tự tách cánh tay giơ lên + bàn tay + vật cầm sang lớp trên chăn (`z_index = 108`) trong khi thân và chân nằm gọn dưới chăn (`z_index = 50 < 105`).
- **Furniture validation**: `v4/schema_v4.py` tự cảnh báo nếu `vector_chair` chồng lấn `vector_tv` hoặc `vector_door` đặt lơ lửng cao hơn sàn.

---

## 15. Segmented JSON Generation & Project Pipeline (Video dài 8–60 phút)

- Tài liệu quy trình đầy đủ: [SEGMENTED_JSON_WORKFLOW.md](file:///D:/TOOL_VIDEO_2D/docs/SEGMENTED_JSON_WORKFLOW.md) và `MASTER_PROMPT.md` (Mục 17).
- Package backend `pipeline/`: `models.py` (`SegmentedProject`, `SegmentMetadata`, `GlobalStoryboard`, `ContinuityState`), `planner.py` (`parse_master_timeline`, `plan_segments`), `continuity.py`, `context_package.py`, `validator.py`, `merger.py`, `segment_renderer.py`.
- UI: Tab **🎬 Vector Animation** → **🧩 Project Segments** (`web/src/SegmentedPipelinePanel.jsx`).
- Quy tắc cốt lõi: `Master Timeline` là nguồn thời gian duy nhất; mặc định mỗi segment dùng thời gian tuyệt đối `[seg.start, seg.end]` (hoặc `time_mode: "segment_local"` được cộng offset đúng 1 lần khi merge), tiền tố ID `p{order:02d}_`, hợp nhất deterministic qua `merge_project_segments`.

---

## 16. V10 Cinematic 2D Vector Storytelling Engine (Master Upgrade V2)

- **Reusable Vector Props (`v6/vector_props.py`)**: Bổ sung `vector_clock`, `vector_window`, `vector_bedside_table`, `vector_phone`, `vector_book` (đồng bộ World Scale & surface anchor).
- **Expressive Poses & Reusable Clips (`v5/skeleton.py`, `v4/scene_graph.py`)**:
  - Poses mới: `yawning`, `stretching`, `checking_phone`, `dismiss_alarm`, `nodding`, `head_shake`, `leaning_back`.
  - `REUSABLE_ANIMATION_CLIPS` (gắn qua `character.clip`): `morning_wake_yawn`, `check_and_dismiss_phone`, `idle_breathe_blink`, `walk_and_stop`, `head_nod_agree`, `thinking_ponder`.
- **Cinematic Camera Shots (`v8/camera_parallax.py`)**: `tilt_up`, `tilt_down`, `close_up`, `extreme_close_up`, `medium_shot`, `wide_shot`.
- **Procedural Vector VFX (`v8/environment_fx.py`)**: `sunlight_rays`, `day_night_cycle`, `stress_scribble`, `inspiration_bulb`, `exhaustion_sweat`, `confusion_marks`.
- **Render Optimization (`v6/blanket_renderer.py`, `v4/scene_graph.py`)**: Quantized LRU cache `_BLANKET_PATCH_CACHE` (24 bước/chu kỳ thở) và early visibility/off-screen culling trong `_flush_gpu_objs`.
- **Performance Budget & Visual Quality Validator (`v9/performance_budget.py`, `v9/validator_v9.py`, `pipeline/context_package.py`)**: `estimate_scene_budget`, `estimate_document_budget` và heuristic warnings (`performance.budget_risk`, `visual.excessive_objects`, `visual.prolonged_static_scene`, `camera.excessive_shake`, `visual.out_of_frame`).
- **Demo chuẩn**: [v10_morning_alarm_cinematic.json](file:///D:/TOOL_VIDEO_2D/demos/v10_morning_alarm_cinematic.json) (18s, 4 cảnh).


