# CHARACTER API — TOOL_VIDEO_2D V5

## 1. Nhân vật chính (`main_character`)
- **ID cố định**: `"main_character"` (Khóa nhận diện: đầu tròn trắng, tóc đen hơi rối vuốt lệch, mắt elip đen, má hồng, áo phông xanh dương `#355989`, tay chân stickman đen, giày đen đế trắng).
- **21 Biểu cảm (`expression`)**:
  `neutral`, `happy`, `curious`, `thinking`, `confused`, `surprised`, `shocked`, `sad`, `worried`, `angry`, `scared`, `excited`, `confident`, `tired`, `sleepy`, `bored`, `skeptical`, `embarrassed`, `relaxed`, `laughing`, `talking`.
- **28+ Tư thế (`pose`)**:
  `standing`, `static`, `idle`, `sitting`, `walking`, `running`, `jumping`, `sleeping`, `thinking`, `reading`, `writing`, `typing`, `holding_phone`, `using_phone`, `holding_book`, `drinking`, `eating`, `pointing`, `shrugging`, `facepalm`, `looking_around`, `looking_up`, `looking_down`, `exercising`, `observing`, `celebrating`, `hand_waving`, `hands_on_hips`.
- **5 Góc nhìn (`facing`)**: `front`, `three_quarter`, `right`, `left`, `back`.
- **Anti-Jitter (`idle_config`)**:
  - `"pose": "static"` → Đứng yên tuyệt đối 100% (0 chớp mắt, 0 nhép miệng, 0 dịch chuyển pixel).
  - `"idle_config": {"idle_enabled": true, "blink_enabled": true, "blink_interval": 3.6}` → Chỉ chớp mắt nhẹ, bàn chân khóa cố định.
- **Khớp gắn đồ (`attach.anchor`)**: `r_hand`, `l_hand`, `head`, `hip`, `torso`, `foot`.

## 2. Nhân vật phụ (`npc_*`)
- **Tách biệt hoàn toàn với HERO**: NPC không dùng mái tóc đặc trưng, má hồng hay giày đế trắng của `main_character`.
- **Preset NPC có sẵn**:
  - `npc_adult_male_01` (tóc ngắn, áo xanh ngọc)
  - `npc_adult_female_01` (tóc bob, áo đỏ hồng)
  - `npc_child_01` (trẻ em thấp hơn, áo vàng)
  - `npc_elderly_01` (tóc bạc hai bên, đeo kính, áo xanh ô-liu)
  - `npc_commuter`, `npc_student`, `npc_friend`, `npc_doctor`
- **Tùy chỉnh NPC (`npc_config` hoặc đặt trực tiếp trên character)**:
  - `hair_style`: `"none"` | `"short_crop"` | `"parted"` | `"bob"` | `"bun"` | `"bald_ring"`
  - `hair_color`, `shirt_color`, `glasses` (`true`/`false`), `cheeks` (mặc định `false`), `height_scale`, `age_group`.

## 3. Phụ đề (`subtitle_settings` & `audio_timeline`)
- **Thứ tự ưu tiên nguồn phụ đề**: `scene.subtitle` → `subtitles` (mảng `{start, end, text}`) → `subtitle_file` (`.srt`/`.vtt`) → `audio_timeline` (`timeline.json` / `timeline_simple.json` từ `TOOL_VOICE_2D`).
- **Mặc định**: `burn_in: true`, `export_srt: true`, chữ trắng viền đen, căn giữa dưới, tối đa 2 dòng, cỡ chữ `44px` ở `1920x1080`. Có thể tắt bằng `"subtitle_settings": {"burn_in": false}`.

