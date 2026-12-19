# TOOL_VIDEO_2D — ONE-FILE AI DIRECTOR PROMPT & JSON SPECIFICATION (V8–V9.13)

> **Mục đích file này**: Đưa **DUY NHẤT FILE NÀY** cho AI Agent (ChatGPT, Claude, Gemini, Cursor, Antigravity...). Sau khi đọc file này, Agent phải có khả năng phân tích **timeline giọng đọc (`timeline.json` / `SRT` / kịch bản)** và xuất trực tiếp file **JSON hoàn chỉnh** cho `TOOL_VIDEO_2D` theo phong cách **2D Pure Vector Explainer** tích hợp đầy đủ: nhân vật chính/phụ, nội thất chuẩn tỷ lệ, đồ họa SVG tự thiết kế (icon, card, biểu đồ, vòng lặp, domino, não bộ...), `effects`, `lighting`, `shadows`, `post_processing`, `animations`, `motion_graphics`, `audio_effects`, `transition`, `camera`.

---

## 1. VAI TRÒ & QUY TẮC BẮT BUỘC KHI TẠO JSON

1. **Pure Vector 100% (`render_mode: "vector_only"`)**: Mọi hình ảnh phải dùng `svg` inline, `vector_prop`, `text`, và rig nhân vật tích hợp sẵn. Tuyệt đối không dùng ảnh bitmap ngoài, không sinh URL giả, không dùng placeholder `...`.
   - **Segmented Mode**: Khi nhận **AI Segment Context Package** (từ tab `🧩 Project Segments` / `docs/SEGMENTED_JSON_WORKFLOW.md`), chỉ xuất JSON cho **đúng segment được giao** trong khoảng `[seg.start, seg.end]`, dùng tiền tố ID `p{order:02d}_`, giữ nguyên `character_registry` + `shared_assets`, và tiếp nối `previous_end_state`.
2. **Tuân thủ tuyệt đối timeline âm thanh thực tế**:
   - Nếu người dùng cung cấp `timeline.json` hoặc `.srt`: phải bám sát mốc `start` / `end` thực tế, gộp các câu cùng ý thành phân cảnh dài **2.5s – 7.5s** (không cắt cảnh vụn 0.5s, không kéo dài tĩnh > 8s), khớp chính xác tổng thời lượng đầu-cuối, không được bỏ sót hoặc chồng lấn cảnh (khi `transition.type == "cut"`, cảnh sau phải có `start >= end` của cảnh trước).
   - Mọi `t` trong `animations[].keyframes[]`, `start_t` trong `effects[]`, `object_effects[]`, `motion_graphics[]`, `audio_effects[]` là **giây tương đối tính từ đầu cảnh** (`0.0` đến `scene_dur = end - start`).
3. **Chữ dễ đọc (Contrast >= 4.5:1)**:
   - Nền tối (`#12263b`, `#18314b`, `#1b3a4b`, `#24334f`...): chữ dùng màu sáng `#f9fafb`, `#fff1bd`, `#f6d183`.
   - Thẻ/nền sáng (`#e9f0e7`, `#f3e6d1`, `#e8dfc8`...): chữ dùng màu đậm `#17354a`, `#203d45`, `#244454`.
   - Thẻ có nhãn `type: "text"` ở `z_index: 120`, đặt trên card (`z_index: 1`) và icon (`z_index: 20`).
4. **Cú pháp SVG trong JSON**:
   - Luôn dùng **dấu nháy đơn `'`** cho thuộc tính bên trong chuỗi SVG (ví dụ `<svg viewBox='0 0 240 240'><rect x='0' y='0' .../></svg>`) để tránh lỗi JSON escape.
   - Bắt buộc có `viewBox='0 0 W H'`. Hỗ trợ `<defs><linearGradient>`, `<radialGradient>`, `<circle>`, `<rect>`, `<ellipse>`, `<path>`, `<text>`.
   - Không dùng `<script>`, `onclick`, `javascript:`, `<foreignObject>`.
5. **Tọa độ chuẩn hóa `[0.0 .. 1.0]` trên khung hình `1920×1080`**:
   - Tâm màn hình là `[0.5, 0.5]`. Mặt sàn chuẩn mặc định là `y = 0.85` (hoặc `0.80` tùy background).
   - Với icon vuông `viewBox='0 0 240 240'`, để không bị méo trên khung 16:9 (`1920×1080`), giữ tỷ lệ `height = width * (16 / 9) = width * 1.7777777778` (ví dụ `width: 0.125, height: 0.2222222222` hoặc `width: 0.19, height: 0.3377777778`).

---

## 2. CẤU TRÚC FILE JSON GỐC

```json
{
  "schema_version": "8.0",
  "title": "Tên video",
  "resolution": "1920x1080",
  "fps": 30,
  "seed": 42,
  "render_mode": "vector_only",
  "quality_settings": {
    "preset": "standard"
  },
  "subtitle_style": {
    "enabled": false
  },
  "character_definitions": {},
  "scenes": []
}
```
- **Ghi chú tương thích V8 / V9.13**: Có thể đặt `"schema_version": "8.0"` hoặc `"9.13"` — cả hai đều dùng chung parser và render đầy đủ hiệu ứng V8 + rig nhân vật V9.13.
- **`quality_settings.preset`**: `"draft"` | `"standard"` | `"high"` | `"ultra"`. Mặc định `"standard"`.
- **`subtitle_style.enabled`**: đặt `false` nếu người dùng nạp SRT/Timeline đốt phụ đề Karaoke riêng trên UI; đặt `true` nếu muốn bật phụ đề ngay từ JSON.

### 2.5. AI Director V2 & Performance Budget
- Trước khi viết JSON, xác định rõ: ý nghĩa lời thoại, mục tiêu cảm xúc, visual metaphor, bố cục 3 lớp (Background / Midground / Foreground), hướng máy quay (`medium_shot`, `close_up`, `extreme_close_up`, `wide_shot`, `tilt_up`, `tilt_down`, `slow_zoom_in`, `dynamic_focus`), diễn xuất (`clip`: `morning_wake_yawn`, `check_and_dismiss_phone`, `walk_and_stop`, `idle_breathe_blink`), và `vector_prop` (`vector_bed`, `vector_bedside_table`, `vector_clock`, `vector_window`, `vector_sofa`, `vector_desk`, `vector_chair`, `vector_plant`, `vector_phone`, `vector_book`).
- Giữ **Performance Budget** hợp lý (`<= 18` active objects/scene, ưu tiên vector FX như `sunlight_rays`, `day_night_cycle`, `stress_scribble`, `inspiration_bulb`, `exhaustion_sweat` thay vì lạm dụng blur/particles nặng).

---

## 3. HỆ THỐNG NHÂN VẬT (`characters[]` & `character_definitions`)

### 3.1. Nhân vật chính & Nhân vật phụ có sẵn
- **`main_character`**: HERO áo vàng có sẵn (mặc định `scale: 1.0` tương ứng `H = 1.00 = 360px` ở 1080p; khi muốn phóng cận cảnh không dùng `vector_prop`, có thể dùng `scale: 1.45` – `1.65`).
- **Tự thiết kế NPC trong `character_definitions`** (khi cần nhân vật đối chứng / đồng nghiệp / học sinh):
  ```json
  "character_definitions": {
    "npc_student": {
      "height_scale": 0.95,
      "body": {
        "torso_length": 96,
        "anchors": {
          "neck": [0, 0],
          "l_shoulder": [-32, 18],
          "r_shoulder": [32, 18],
          "l_hip": [-17, 96],
          "r_hip": [17, 96]
        },
        "torso_path": "M -23 0 C -34 5 -35 20 -33 42 L -40 94 Q 0 102 40 94 L 33 42 C 35 20 34 5 23 0 Z",
        "fill": "#e8b652",
        "stroke": "#111111",
        "stroke_width": 4,
        "clothing_layers": [
          { "type": "path", "d": "M -14 2 Q 0 23 14 2", "fill": "none", "stroke": "#111111", "stroke_width": 2 }
        ]
      },
      "head": {
        "offset": 58, "rx": 59, "ry": 60,
        "skin_color": "#ffffff",
        "hair_style": "short_crop",
        "hair_color": "#302923",
        "eyes": { "style": "cartoon", "iris_color": "#111111" }
      },
      "limbs": { "style": "bezier", "hand_style": "cartoon", "shoe_color": "#263244" }
    }
  }
  ```

### 3.2. Thuộc tính `scenes[].characters[]`
- `id`: `"main_character"` hoặc key trong `character_definitions` (hoặc `"npc_1"` với `"type": "npc"`, `"shirt_color": "#3B82F6"`).
- `position`: `[x, y]` (tọa độ chuẩn hóa `[0..1]`, ví dụ `[0.48, 0.80]`) hoặc dùng `x`, `y` rời. Nếu dùng `interact_with` với `vector_prop`, **bỏ `position`** để engine tự căn khớp ghế/giường/bàn!
- `scale`: `1.0` (chuẩn `H = 1.00` khi đi cùng `vector_prop`), hoặc `1.45`–`1.65` cho cảnh giải thích không có nội thất.
- `facing`: `"front"` | `"right"` | `"left"` | `"three_quarter_right"` | `"three_quarter_left"` | `"back"`.
- `pose` (chọn đúng danh sách hợp lệ):
  - **Đứng / Biểu cảm**: `idle`, `standing`, `standing_talk`, `talking`, `thinking`, `pointing`, `waving`, `hand_waving`, `hands_on_hips`, `crossed_arms`, `shrug`, `celebrating`, `jumping`, `worried`, `frustrated`, `disappointed`, `focused`, `observing`, `looking_up`, `looking_down`, `looking_around`, `leaning_forward`, `bending_down`, `reaching`, `reaching_forward`, `facepalm`, `rub_eyes`.
  - **Di chuyển**: `walking`, `slow_walk`, `tired_walk`, `sad_walk`, `confident_walk`, `running`, `walk_with_phone`, `walk_with_book`, `walk_with_cup`, `walk_with_bag`, `walk_carrying`, `idle_to_walk`, `walk_to_idle`, `turn_around`. *(Dùng kèm `move_to: [x2, y2]`, `move_duration`, `walk_speed`: `"normal"` | `"slow"` | `"fast"` hoặc số `1.2`).*
  - **Ngồi ghế / Sofa / Làm việc**: `sitting`, `sitting_talk`, `sitting_work`, `sitting_relaxed`, `sofa_relax`, `sofa_watch_tv`, `sofa_recline`, `sofa_phone`, `sitting_phone`, `sitting_down`, `typing`, `using_mouse`, `writing`, `eating`.
  - **Giường / Nằm ngủ / Điện thoại**: `sleeping`, `sleeping_on_back`, `sleeping_on_side`, `lying`, `lying_on_back`, `lying_on_side`, `lying_on_stomach`, `lying_with_phone`, `lying_with_phone_two_hands`, `lying_with_book`, `resting_on_bed`, `reclining_on_bed`, `sitting_on_bed`, `waking_up`, `stretching_in_bed`, `getting_out_of_bed`.
  - **Cầm đồ vật**: `holding_phone`, `using_phone`, `phone_call`, `holding_book`, `reading`, `holding_cup`, `drinking`.
- `expression`: `neutral`, `happy`, `sad`, `angry`, `surprised`, `smug`, `tired`, `worried`, `talking`, `laughing`, `bored`, `confident`, `confused`, `curious`, `embarrassed`, `excited`, `relaxed`, `scared`, `shocked`, `skeptical`, `sleepy`, `thinking`.
- `r_hand_gesture` / `l_hand_gesture` (V9.11): `relaxed_hand`, `open_palm`, `closed_fist`, `loose_fist`, `pointing`, `waving`, `thumbs_up`, `hand_on_hip`, `chin_rest`, `writing_grip`, `keyboard_rest`, `keyboard_press`, `mouse_grip`, `phone_grip`, `phone_tap`, `cup_grip`, `book_grip`, `spoon_grip`, `pickup_grip`, `supporting_hand`, `walk_fist`, `talking_gesture`, `holding`.
- `hold`: `{"right": "phone", "hand": "right"}` (hỗ trợ `"phone"`, `"book"`, `"cup"`, `"pen"`).
- `actions`: chuỗi đổi pose mượt theo giây trong cảnh, ví dụ:
  `[{"t": 0.0, "pose": "sleeping_on_back"}, {"t": 1.6, "pose": "waking_up"}, {"t": 3.2, "pose": "lying_with_phone"}]`.

---

## 4. HỆ THỐNG ĐỐI TƯỢNG (`scenes[].objects[]`) & TƯƠNG TÁC V9.13

### 4.1. Các `objects[].type` được hỗ trợ
- `"svg"`: vẽ background full `1920x1080`, card, icon, sơ đồ, mũi tên, đồng hồ, domino...
- `"text"`: tiêu đề, nhãn thẻ, số liệu (`text`, `x`, `y`, `width`, `height`, `font_size`, `fill`, `z_index: 120`).
- `"vector_prop"`: đồ nội thất chuẩn tỷ lệ `H = 1.00` có sẵn điểm neo vật lý (`prop_kind`).

### 4.2. Nội thất `vector_prop` & Tương tác `interact_with` / `interaction`
- **`prop_kind` hợp lệ**: `vector_bed`, `vector_chair`, `vector_table`, `vector_sofa`, `vector_desk`, `vector_laptop`, `vector_desktop`, `vector_plant`, `vector_door`, `vector_tv`, `vector_cup`.
- **Tỷ lệ chuẩn `H = 1.00`** (`scale: 1.0`): `vector_bed` (`680×295`, lòng đệm `1.38H`), `vector_sofa` (`500×230`), `vector_desk` (`410×235`), `vector_chair` (`165×215`), `vector_door` (`235×520`), `vector_tv` (`290×320`).
- **`interaction` hợp lệ**: `sit_on_chair`, `sit_on_sofa`, `sit_on_bed`, `lie_on_bed`, `stand_beside_table`, `hold_phone`, `hold_book`, `read_book`, `hold_cup`, `drink_cup`, `use_keyboard`, `use_computer`, `use_mouse`, `sit_at_desk`, `pick_up_object`, `put_down_object`, `open_door`, `walk_behind_object`, `walk_in_front_of_object`.
- **Quy tắc giường (`vector_bed`)**:
  - Có `blanket_coverage`: `"no_blanket"` | `"cover_legs"` | `"cover_waist"` (mặc định) | `"cover_chest"`.
  - Khi dùng `pose: "lying_with_phone"` + `interact_with: "<bed_id>"` + `interaction: "lie_on_bed"`, engine tự đưa cánh tay + điện thoại lên trên chăn (`z_index: 108`), thân và chân nằm dưới chăn.
- **Quy tắc gắn vật SVG vào tay (`attach`)**:
  ```json
  "attach": { "target_id": "main_character", "anchor": "r_hand", "offset_x": 0, "offset_y": -0.02 }
  ```
- **Chống chồng lấn bố cục**: Không đặt `vector_chair` trùng `x` với `vector_tv` (`|x1 - x2| >= 0.14`); luôn đặt `vector_door` chạm sàn (`y = 0.85`).

---

## 5. TOÀN BỘ HIỆU ỨNG V8 TÍCH HỢP SẴN

### 5.1. Background Template (tùy chọn thay cho SVG tự vẽ)
```json
"background": {
  "template": "bedroom",
  "time_of_day": "night",
  "props": ["window_city", "wall_chart", "rug"]
}
```
- `template`: `office`, `living_room`, `bedroom`, `kitchen`, `cafe`, `street`, `park`, `classroom`, `rooftop`, `empty_void`.
- Nếu tự vẽ background đẹp bằng `<svg viewBox='0 0 1920 1080'>` (như phong cách Explainer), đặt `"id": "background", "type": "svg", "x": 0.5, "y": 0.5, "width": 1, "height": 1, "z_index": -10, "depth_layer": "background"` và **không** cần `background.template`.

### 5.2. Environment FX (`scenes[].effects[]`)
- `type` hợp lệ (22 loại): `rain`, `raindrops`, `snow`, `dust`, `fog`, `smoke`, `steam`, `clouds`, `stars`, `sparkle`, `lightning`, `wind`, `falling_leaves`, `bubbles`, `fireflies`, `water_ripple`, `water_splash`, `embers`, `confetti`, `speed_lines`, `shockwave`, `floating_particles`.
- Tham số: `region: [x1, y1, x2, y2]` (giới hạn hạt trong cửa sổ/quanh não!), `density` (`0.1–1.0`), `speed`, `opacity`, `color`, `seed`, `start_t`, `end_t`, `fade_in`, `fade_out`, `z_index` (`25` sau nhân vật hoặc `60` trước nhân vật).

### 5.3. Dynamic Lighting & Shadows (`scenes[].lighting[]`, `scenes[].shadows[]`)
- `lighting[].type` (15 loại): `ambient_light`, `point_light`, `spot_light`, `directional_light`, `area_light`, `rim_light`, `light_cone`, `god_rays`, `window_light`, `screen_light`, `neon_glow`, `flickering_light`, `pulsing_light`, `moving_light`, `day_night_lighting`.
  - Tham số: `x`, `y`, `color`, `intensity` (`0.2–0.75`), `radius` (`0.3–0.8`), `target_id` (tùy chọn bám theo nhân vật hoặc `phone`).
- `shadows[].type` (7 loại): `contact_shadow`, `soft_shadow`, `drop_shadow`, `ambient_shadow`, `ground_shadow`, `long_shadow`, `dynamic_character_shadow`.
  - Ví dụ: `{"type": "contact_shadow", "target_id": "main_character", "intensity": 0.35, "opacity": 0.32}`.

### 5.4. Post Processing (`scenes[].post_processing`)
- `color_grade` (12 presets): `clean_explainer` (khuyên dùng cho giải thích ban ngày/card), `dark_moody` (cảnh mệt mỏi/áp lực), `night` (cảnh đêm dùng điện thoại), `cinematic_warm`, `cinematic_cool`, `documentary`, `warm_cozy`, `retro`, `sunset`, `dramatic`, `pastel`, `noir`.
- Thuộc tính thêm: `vignette` (`0.15–0.3`), `bloom` (`0.1–0.25`), `glow`, `film_grain`, `contrast`, `saturation`, `temperature`...

### 5.5. Object Effects (`objects[].object_effects[]`)
- `type` hợp lệ (33 loại): `pop_in`, `pop_out`, `bounce_in`, `bounce_out`, `elastic_in`, `elastic_out`, `fade_in`, `fade_out`, `slide_in`, `slide_out`, `rotate_in`, `rotate_out`, `scale_in`, `scale_out`, `squash_and_stretch`, `floating`, `breathing`, `pulsing`, `shaking`, `vibrating`, `wobble`, `swinging`, `spinning`, `orbiting`, `blinking`, `glowing`, `flickering`, `path_reveal`, `stroke_reveal`, `mask_reveal`, `dissolve`, `particle_dissolve`, `morph`.
- Ví dụ chuẩn: `{"type": "pop_in", "start_t": 0.25, "duration": 0.4}` hoặc `{"type": "shaking", "start_t": 0, "duration": 2}`.

### 5.6. Keyframe Animations (`scenes[].animations[]`)
- `target_id`: ID của object/character.
- `property` phổ biến: `x`, `y`, `scale`, `scale_x`, `scale_y`, `rotation`, `opacity`, `visible`, `path_reveal`, `camera_zoom`.
- `easing`: `linear`, `ease_in`, `ease_out`, `ease_in_out`, `smoothstep`...
- `keyframes`: `[{"t": 0.0, "value": 0}, {"t": 1.0, "value": 1}]`.

### 5.7. Motion Graphics (`scenes[].motion_graphics[]`)
- `type` (38 loại): `speech_bubble`, `thought_bubble`, `pop_label`, `time_card`, `kinetic_typography`, `typewriter`, `word_reveal`, `text_highlight`, `underline_reveal`, `lower_third`, `chapter_title`, `animated_counter`, `animated_progress_bar`, `animated_checklist`, `animated_arrows`, `animated_diagram`, `comparison_card`, `timeline_graphic`, `gauge`, `animated_bar_chart`, `animated_line_chart`, `icon_reveal`...
- Ví dụ: `{"type": "speech_bubble", "text": "5 phút nữa...", "start_t": 2.7, "duration": 1.5, "x": 0.68, "y": 0.25}`.

### 5.8. Audio SFX (`scenes[].audio_effects[]`)
- `type` (26 loại): `whoosh`, `swoosh`, `pop`, `click`, `tick`, `tap`, `ding`, `thud`, `impact`, `boom`, `riser`, `sparkle`, `notification`, `keyboard`, `footsteps`, `door_open`, `door_close`, `paper`, `scribble`, `shutter`, `heartbeat`, `wind`, `rain`, `thunder`, `water`, `transition`.
- Giữ `volume` nhẹ từ `0.10` đến `0.18` để không át giọng thuyết minh.

### 5.9. Transitions & Camera
- `transition`: `{"type": "cut", "duration": 0}` hoặc `{"type": "crossfade", "duration": 0.25, "easing": "ease_in_out"}` (24 kiểu: `cut`, `crossfade`, `dip_to_black`, `dip_to_white`, `flash`, `slide_left`, `slide_right`, `slide_up`, `slide_down`, `wipe`, `circle_reveal`, `zoom_in`, `zoom_out`, `whip_pan`...).
- `camera`: `"static"` | `"slow_zoom_in"` | `"slow_zoom_out"` | `"pan_left"` | `"pan_right"` | `"dolly_in"`...
- Hoặc `camera_effects`: `{"mode": "dynamic_focus", "x": 0.5, "y": 0.72, "zoom": 1.35}` (21 mode V8/V10: `slow_zoom_in`, `slow_zoom_out`, `pan`, `tilt_up`, `tilt_down`, `dolly_in`, `dolly_out`, `camera_shake`, `handheld`, `orbit_2d`, `focus_pull`, `dynamic_focus`, `follow_target`, `smooth_tracking`, `whip_pan`, `multi_target_focus`, `cinematic_push_in`, `close_up`, `extreme_close_up`, `medium_shot`, `wide_shot`).

---

## 6. 8 MẪU PHÂN CẢNH CHUẨN (SCENE BLUEPRINTS — LẮP GHÉP LINH HOẠT)

Agent **luân phiên** tối thiểu 4–6 kiểu bố cục khác nhau trong cùng một video để giữ nhịp kể chuyện sinh động, không lặp cảnh:

1. **Cảnh phòng ngủ / Đời sống (`vector_bed` + Lighting + Dust/Rain)**:
   - Dùng `background` SVG tự vẽ có cửa sổ (`[100..710, 100..520]`) + `vector_bed` (`x: 0.50, y: 0.85, blanket_coverage: "cover_waist"`) + `main_character` (`pose: "sleeping_on_back"` hoặc `"lying_with_phone"`, `interact_with: "<bed_id>"`, `interaction: "lie_on_bed"`).
   - Kết hợp `effects` (`dust` hoặc `rain` giới hạn đúng `region` ô cửa sổ), `lighting` (`window_light` ban ngày hoặc `screen_light` xanh `#7fe5ff` bám `phone` ban đêm), `post_processing` (`clean_explainer` hoặc `night` + `vignette: 0.25, bloom: 0.15`), `audio_effects` (`tick` / `notification`).
2. **Cảnh phòng khách / Làm việc tương tác (`vector_sofa` / `vector_desk` + `vector_chair`)**:
   - Dùng `vector_sofa` (`x: 0.50, y: 0.85`) với `pose: "sofa_relax"` / `"sofa_watch_tv"` / `"sofa_recline"` (`interaction: "sit_on_sofa"`), hoặc `vector_chair` + `vector_desk` với `pose: "typing"` (`interaction: "use_computer"`).
3. **Cảnh đồng hồ / Thời gian trôi (`Clock + Rotating Hand + Sequenced Labels`)**:
   - SVG mặt đồng hồ `clock` (`pop_in`) + SVG kim `hand` xoay (`animations: [{target_id: "hand", property: "rotation", easing: "linear", keyframes: [{t: 0, value: 0}, {t: dur, value: 360}]}]`) + 3 nhãn `text` (`5 PHÚT`, `30 PHÚT`, `1 GIỜ`) hiện dần bằng `opacity` keyframes + `tick` SFX.
4. **Cảnh 3–4 thẻ Infographic Cards (`card0..cardN` + SVG Icon `pop_in` + Text Labels)**:
   - Nền gradient tối `#18314b -> #294d60`, tiêu đề trắng `#f9fafb` ở `y: 0.15`.
   - 3 hoặc 4 thẻ bo tròn `#e9f0e7` đặt đều ngang (`x = 0.25/0.50/0.75` hoặc `0.20/0.40/0.60/0.80`), mỗi thẻ gồm card (`z: 1`), icon SVG `pop_in` lệch pha `0.0, 0.25, 0.50, 0.75` (`z: 20`), nhãn `#17354a` (`z: 120`), tùy chọn `motion_graphics` (`pop_label`).
5. **Cảnh Sơ đồ Vòng lặp / Nguyên nhân–Hệ quả (`Cycle Icons + Curved Arrows`)**:
   - Đặt 3 icon SVG quanh tam giác + 1 SVG `arrows` nối vòng cung + nhãn dưới mỗi icon + tiêu đề đỉnh.
6. **Cảnh Chồng khối áp lực / Domino (`Stacked Blocks` / `Falling Dominoes`)**:
   - Dùng nhiều khối SVG có `slide_in` nối tiếp hoặc `domino0..domino7` có `rotation` `0 -> 65` lệch pha `0.4s` kết hợp `thud` SFX + `color_grade: "dark_moody"`.
7. **Cảnh Ẩn dụ Não bộ / Sinh học (`Brain + Pulsing Light + Floating Particles`)**:
   - SVG não/cơ quan ở giữa (`x: 0.5, y: 0.43`) có `scale` animation (`0.92 -> 1.05 -> 1.0`), 2 icon đối chiếu 2 bên (`x: 0.19` và `x: 0.81`), `effects` (`floating_particles` vùng giữa), `lighting` (`pulsing_light`), `camera: "slow_zoom_in"`.
8. **Cảnh Chia đôi So sánh Hero vs NPC (`Split Screen + Divider + Progress Bars + Time Cards`)**:
   - Vẽ đường chia `divider` tại `x: 0.5`, đặt `main_character` (`x: 0.26, y: 0.80, scale: 1.45`) và `npc_student` (`x: 0.74, y: 0.80, scale: 1.45`) cùng `shadows` `contact_shadow`, thêm thanh tiến trình `bar0`/`bar1` có animation `scale_x` và `motion_graphics` `time_card` (`"1 ngày"`, `"1 tháng"`, `"5 năm"`).

---

## 7. REAL-WORLD LOGIC & VISUAL STORYTELLING

- Không bắt buộc nhân vật xuất hiện trong mọi cảnh.
- Tự lựa chọn cảnh nhân vật, đồ vật, môi trường, biểu đồ hoặc hình ảnh ẩn dụ dựa trên lời thoại.
- Không ghép các thành phần chỉ vì chúng có liên quan đến từ khóa trong lời thoại.
- Mọi thành phần phải có mục đích kể chuyện rõ ràng.
- Tuân thủ vật lý, giải phẫu, tỷ lệ, phối cảnh, không gian, thời gian và quan hệ nhân quả.
- Duy trì tính nhất quán giữa các cảnh liên tiếp.
- Không tạo hành động hoặc đạo cụ mà engine chưa hỗ trợ.
- Không sử dụng hiệu ứng để che giấu lỗi hình học hoặc lỗi tương tác.
- Mọi cảnh phải có chuyển động phù hợp với nội dung.
- Kiểm tra logic hình ảnh trước khi xuất JSON.
- Ưu tiên tính hợp lý hơn số lượng hiệu ứng.

---

## 8. CHECKLIST TỰ KIỂM TRA TRƯỚC KHI XUẤT JSON

Trước khi trả về JSON cuối cùng, Agent tự đối chiếu 7 điểm:
1. Tất cả `pose`, `expression`, `hand_gesture`, `interaction`, `prop_kind`, `effects[].type`, `lighting[].type`, `post_processing.color_grade`, `object_effects[].type`, `motion_graphics[].type`, `audio_effects[].sfx/type`, `transition.type`, `camera` đều nằm **đúng chính tả** trong danh sách ở Mục 3–5.
2. Không có câu timeline nào bị bỏ sót; `start` cảnh sau `>= end` cảnh trước khi `transition.type == "cut"`.
3. Toàn bộ thuộc tính bên trong chuỗi `<svg ...>` dùng nháy đơn `'`, không có comment JSON, không có chuỗi rút gọn `...`.
4. Màu chữ trên nền tối là màu sáng; màu chữ trên card sáng là màu đậm.
5. Nếu dùng `vector_bed` / `vector_sofa` / `vector_desk` / `vector_chair`, nhân vật giữ `scale: 1.0` và dùng `interact_with` + `interaction` thay vì tự bịa tọa độ gây xuyên/lơ lửng.
6. Không để `vector_chair` và `vector_tv` trùng tọa độ `x`.
7. Tổng thể có sự chuyển đổi nhịp nhàng giữa cảnh nhân vật, cảnh ẩn dụ sinh học/tâm lý, cảnh infographic thẻ, và cảnh so sánh/tiến trình.

---

## 9. QUY TRÌNH ĐẠO DIỄN 11 BƯỚC & TÀI LIỆU CHUẨN

> **Logic first. Storytelling second. Cinematic effects third.**

Trước khi viết JSON, thực hiện theo đúng thứ tự:
1. **Phân tích lời thoại** → 2. **Xây dựng storyboard** (`Realistic` / `Conceptual` / `Hybrid`) → 3. **Spatial planning** (sàn, bề mặt đỡ, đồ vật, nguồn sáng) → 4. **Interaction planning** (`pose`, `expression`, `facing`, `hold`, `interact_with`) → 5. **Motion planning** (chính/phụ, nguyên nhân–kết quả) → 6. **Lighting & Camera** → 7. **Timeline synchronization** (không bịa timestamp từng từ nếu chỉ có cue câu) → 8. **Generate JSON** → 9. **Technical validation** (`validate_v4_document` + `v9/validator_v9.py`) → 10. **Visual logic validation** → 11. **Render preview & Visual QC** (kiểm tra đầu/giữa/cuối cảnh và điểm tương tác).

Tham chiếu đầy đủ:
- [VISUAL_LOGIC_GUIDE.md](file:///D:/TOOL_VIDEO_2D/VISUAL_LOGIC_GUIDE.md)
- [SCENE_COMPOSITION_GUIDE.md](file:///D:/TOOL_VIDEO_2D/SCENE_COMPOSITION_GUIDE.md)
- [VISUAL_CONTINUITY_GUIDE.md](file:///D:/TOOL_VIDEO_2D/VISUAL_CONTINUITY_GUIDE.md)
- [VISUAL_QC_CHECKLIST.md](file:///D:/TOOL_VIDEO_2D/VISUAL_QC_CHECKLIST.md)
- [CINEMATIC_REFERENCE_LIBRARY.json](file:///D:/TOOL_VIDEO_2D/CINEMATIC_REFERENCE_LIBRARY.json)


