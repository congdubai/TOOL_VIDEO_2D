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
- Đặt `"id": "npc_friend"`, `"npc_doctor"`, `"npc_student"`, ...
- Hỗ trợ tùy chỉnh `"shirt_color": "#10b981"` (mặc định `#64748b`), cùng toàn bộ `pose`, `expression`, `facing`, `scale`, `attach`.

