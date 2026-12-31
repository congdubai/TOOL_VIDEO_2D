# MASTER PROMPT — CINEMATIC STORY ENGINE V2 (2.5D)

Tài liệu đặc tả chính thức cho chế độ kể chuyện điện ảnh (`"style": "film"`) trong `TOOL_VIDEO_2D`.
**Mọi trường, giá trị và ví dụ dưới đây đều phản ánh chính xác những gì đã được triển khai, kiểm thử tự động và chạy thực tế trong mã nguồn.**

---

## 1. Nguyên tắc kiến trúc & Tương thích ngược
- Chọn chế độ bằng `"style": "film"` ở root JSON (và/hoặc từng scene).
- Giữ nguyên 100% chế độ `"story"` (mặc định nếu không ghi `style`) và `"challenge"`.
- Hỗ trợ kết hợp cảnh 2.5D (`"space": "2d"`, mặc định) và cảnh 3D (`"space": "3d"`, ví dụ góc máy `high_angle` nhìn từ trên xuống ở thành phố).
- Nhân vật giữ nguyên bản 2D vector (HERO `main_character` & NPC `npc_*`) với **Rig 2D V2** (khớp vai, khuỷu bo gọn 2 đoạn, cổ tay `l_wrist`/`r_wrist`, hông, đầu gối, cổ nối mọi góc nhìn) và **Hierarchical C2 Animation Blending** (thân đi trước, vai/đầu nối sau, khuỷu/cổ tay theo đà mượt không nhảy khung).

---

## 2. Bộ bối cảnh (`set_id` & `spots`)
Hỗ trợ 7 bối cảnh chuẩn: `cafe`, `bedroom`, `street`, `living_room`, `office`, `park`, `supermarket`.
Trong đó `cafe`, `bedroom`, `street` có hậu cảnh 2.5D giàu chi tiết (`v_film/backdrops_25d.py`: cửa sổ lớn, luồng ánh sáng/ánh trăng, vân gỗ, đèn Edison/đèn bàn, khung tranh, đường chân trời thành phố).

- `cafe` spots: `chair_left` (`x=0.36`, ngồi gần bàn), `chair_right` (`x=0.63`, ngồi đối diện), `counter`, `door`, `window`, `center`.
- `bedroom` spots: `desk`, `bed`, `bed_sleep`, `door`, `window`, `center`.
- `street` spots: `left`, `center`, `right`, `crosswalk`, `lamp` (hỗ trợ cả 2.5D và 3D phố buổi tối `ground_mode: "street"`, `time_of_day: "evening"`).

### Ánh sáng 2.5D (`cinematic_25d`)
```json
"cinematic_25d": {
  "time_of_day": "evening",
  "bg_blur": 6.5,
  "rim_color": "#FFD89B",
  "rim_strength": 0.68,
  "shadow_strength": 0.24,
  "light_dir": [-1.0, -0.3]
}
```
Khóa hợp lệ: `time_of_day` (`day`, `evening`, `night`), `bg_blur`, `rim_color`, `rim_strength`, `shadow_strength`, `light_dir`.

---

## 3. Góc quay điện ảnh (`shot`) & Nhịp dựng (`continuity`)
Hỗ trợ **9 loại cú máy** (`SUPPORTED_FILM_SHOTS`):
- `wide`: cảnh toàn thiết lập không gian (**khuyến nghị ≤ 2.5s**).
- `medium`: trung cảnh từ thắt lưng trở lên, nhân vật chiếm ≥ 60% chiều cao khung.
- `close_up`: cận mặt biểu cảm, tự giữ headroom & né vùng phụ đề.
- `two_shot`: khung đôi thu gọn sát 2 nhân vật, không dư khoảng trống thừa.
- `over_shoulder`: giữ nguyên tư thế ngồi/đứng tự nhiên của hai nhân vật, khung thiên 70% về phía `target` và 30% về phía nhân vật đối diện theo trục 180° (không đặt bóng lưng mờ che tiền cảnh).
- `pov`: **góc nhìn nhân vật** — ẩn nhân vật `from`, tự hướng `target` nhìn thẳng về camera (`look_at="camera"`) với dao động cầm tay nhẹ.
- `reaction`: cận trung bắt phản ứng của nhân vật đang lắng nghe (hoặc `target`).
- `insert` / `prop_closeup`: cận cảnh đạo cụ nền mờ sâu (`bg_blur >= 9.0`).

### Quy tắc nhịp dựng & liên tục (`v_film/continuity.py`)
- Không cú máy nào dài quá **5.0 giây** (`MAX_FILM_SHOT_DURATION = 5.0`).
- Không cảnh `wide` nào dài quá **2.5 giây** (`MAX_WIDE_SHOT_DURATION = 2.5`).
- Tự kiểm tra trục **180°** và không đảo `facing` giữa 2 cú cắt cùng `set_id` nếu không có `turn_around` hoặc `move_to`.

### Góc máy 3D nhìn từ trên xuống (`camera_3d`)
- Preset hỗ trợ: `wide`, `medium`, `close_up`, `high_angle`.
- Giới hạn góc: `yaw` trong `[-20°, +20°]`, `pitch` trong `[-42°, +42°]` (hỗ trợ góc `high_angle` nhìn từ trên xuống thành phố).

---

## 4. Diễn xuất cơ thể, hướng nhìn & Nhân vật phụ (NPC Parity)
Khai báo ngoại hình NPC cố định ở cấp root `"characters": { "npc_girlfriend": { ... } }` để giữ nhất quán mọi cảnh. Cả HERO và NPC đều hỗ trợ đầy đủ `gaze_vector` (con ngươi dịch chuyển), khẩu hình `mouth_open_override`, chớp mắt, và toàn bộ **18 cử chỉ** (`SUPPORTED_FILM_GESTURES`):

`nod`, `head_shake`, `look_down`, `look_up`, `look_away`, `bow_head`, `shrug`, `point`, `wave`, `sigh`, `lean_in`, `lean_back`, `clasp_hands`, `chin_rest`, `hesitate`, `startle`, `react_listen`, `turn_around`.

- **Hướng nhìn (`look_at`)**: nhận `"camera"`, `"down"`, `"up"`, `"away"`, ID nhân vật khác (`"npc_girlfriend"`), hoặc **ID đạo cụ** (`"contract_doc"`, `"letter_note"`). Khi nhân vật tương tác với đạo cụ, ánh mắt tự động dõi theo đạo cụ đó.
- **Biểu cảm hợp lệ (`expression`)**: `angry`, `bored`, `confident`, `confused`, `curious`, `embarrassed`, `excited`, `happy`, `laughing`, `neutral`, `relaxed`, `sad`, `scared`, `shocked`, `skeptical`, `sleepy`, `smug`, `surprised`, `talking`, `thinking`, `tired`, `worried`.
- Biểu cảm tự động cộng hưởng tư thế thân/đầu nhẹ (`_EXPRESSION_POSTURE_BIAS`); người nghe giữ kỷ luật tiết chế (chớp mắt + dõi mắt + gật nhẹ + sắc mặt đồng cảm, không vung tay thừa).

---

## 5. Tương tác đạo cụ IK (`< 10 px`) & Chuỗi hành động liên tục (`action_chains`)
### Tương tác (`interactions[]`)
Loại hợp lệ (`SUPPORTED_FILM_INTERACTIONS`):
`hand_over`, `place_on_table`, `pick_up_from_table`, `read_object`, `try_power`, `open_door`, `hold_hands`, `hug`.

- `place_on_table` và `pick_up_from_table` tính tầm với vật lý của cánh tay; nếu ngồi quá xa sẽ tự căn lại vị trí ngồi/điểm đặt trên bàn, và **chỉ giải phóng / nhặt đạo cụ khi khoảng cách từ bàn tay tới đích `< 10 px`**.
- Đạo cụ đang cầm hoặc đặt trên bàn tự động nâng lên `depth_layer: "foreground"` để không bị chìm sau bàn hoặc áo.
- Đạo cụ khế ước chi tiết: `vector_contract` (gấp, niêm phong sáp đỏ) và `vector_contract_open` (mở ra đọc rõ nội dung).

### Chuỗi hành động liên tục (`action_chains[]`)
Beat hợp lệ (`SUPPORTED_CHAIN_BEATS`): `notice`, `react`, `pick_up`, `open_and_read`, `place_down`, `try_power`.

```json
"action_chains": [
  {
    "character": "main_character",
    "object": "contract_doc",
    "table": "set_desk",
    "open_prop_kind": "vector_contract_open",
    "t": 0.15,
    "steps": [
      {"beat": "notice", "duration": 0.8, "expression": "curious"},
      {"beat": "react", "duration": 0.6, "expression": "surprised"},
      {"beat": "pick_up", "duration": 1.3, "both_hands": true},
      {"beat": "open_and_read", "duration": 1.6, "expression": "surprised"}
    ]
  }
]
```

---

## 6. Đồ họa trong cảnh (`film_graphics[]`) & Âm thanh 3 lớp
- `film_graphics[]` hỗ trợ 3 loại: `probability_card`, `phone_notification`, `days_lost_counter`.
- Âm thanh 3 lớp:
  - Nhạc nền (`audio`, `audio_volume`, `bgm_auto_duck: true`, `bgm_duck_level: 0.22`).
  - Tiếng môi trường theo từng cảnh (`ambience: {"audio": "...", "volume": 0.14}`).
  - Thoại từng nhân vật (`dialogue[]`: `speaker`, `t`, `text`, `audio`, `emotion`). **Hạn chế lời dẫn mô tả lại hành động mà hình ảnh đã thể hiện trực tiếp.**

---

## 7. Kiểm tra trước khi render (Preview & Validator)
1. Validate kịch bản + nhịp dựng + liên tục:
   ```powershell
   python main.py examples/cinematic_story_demo_75s_v2.json --validate-only
   ```
2. Preview nhanh 1 hành động hoặc 1 đoạn cảnh kèm đo độ nhảy khung (`max_hand_px`, `max_head_deg`, `max_prop_px`):
   ```powershell
   python main.py --preview-action "standing->sitting_talk:2.5" --debug-skeleton
   python main.py examples/cinematic_story_demo_75s_v2.json --preview-action "s05_cafe_ots_maya:0.0-3.2"
   ```
3. Render Full HD:
   ```powershell
   python main.py examples/cinematic_story_demo_75s_v2.json
   ```

