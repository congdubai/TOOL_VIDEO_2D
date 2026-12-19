# AI SEGMENT PROMPT — How Laziness Affects Your Life (part_002)

## 1. THÔNG SỐ KỸ THUẬT & TIMELINE
- Engine: `V9.13` | Schema: `8.0` | `1920x1080` @ `30 FPS`
- Segment: `part_002` (Thứ tự 2)
- Khoảng thời gian tuyệt đối: **120.0s → 240.0s** (Thời lượng: **120.0s**, Frame `3600..7200`)
- Tiền tố ID bắt buộc cho scene/object: `p02_` (ví dụ: `p02_s01_<slug>`)

## 2. ĐỊNH HƯỚNG NGHỆ THUẬT & STORYBOARD TỔNG THỂ
```json
{
  "theme": "How Laziness Affects Your Life",
  "visual_narrative": "Từ thói quen trì hoãn trên giường đến nhận thức khoa học và hành động nhỏ mỗi ngày.",
  "art_direction": "Clean 2D Cartoon Vector Explainer, soft depth lighting, V8 Cinematic FX",
  "color_palette": {
    "bg_day": "#ECEFF4",
    "bg_night": "#182436",
    "hero_shirt": "#F4B400",
    "accent_cool": "#3B82F6",
    "accent_warm": "#EA7B4E"
  },
  "camera_language": "Medium shots for acting, dynamic_focus on props, subtle slow_zoom_in",
  "animation_style": "Natural cartoon acting with breathing, blink, and ease_in_out",
  "visual_metaphors": [],
  "key_environments": [
    "bedroom",
    "living_room",
    "home_office"
  ],
  "transition_plan": "Cut within same scene, crossfade 0.25s on time/location shift"
}
```

## 3. LỜI THUYẾT MINH & MỐC THỜI GIAN CỦA SEGMENT NÀY
```json
[
  {
    "index": 8,
    "start": 120.0,
    "end": 135.0,
    "text": "Hãy nhìn vào cơ chế sinh học bên trong bộ não khi đối mặt nhiệm vụ khó."
  },
  {
    "index": 9,
    "start": 135.0,
    "end": 150.0,
    "text": "Vùng hạch hạnh nhân phản ứng với sự khó chịu bằng tín hiệu né tránh."
  },
  {
    "index": 10,
    "start": 150.0,
    "end": 165.0,
    "text": "Trong khi đó vỏ não trước trán cần năng lượng để duy trì sự tập trung."
  },
  {
    "index": 11,
    "start": 165.0,
    "end": 180.0,
    "text": "Nếu thiếu kỷ luật nhẹ, phần não cảm xúc sẽ thắng thế hoàn toàn."
  },
  {
    "index": 12,
    "start": 180.0,
    "end": 195.0,
    "text": "Khoảng cách giữa người hành động và người trì hoãn ban đầu rất nhỏ."
  },
  {
    "index": 13,
    "start": 195.0,
    "end": 210.0,
    "text": "Sau một tháng, sự khác biệt mới chỉ là vài trang sách hay vài giờ luyện tập."
  },
  {
    "index": 14,
    "start": 210.0,
    "end": 225.0,
    "text": "Nhưng sau một năm, đường cong tích lũy tạo ra khoảng cách khổng lồ."
  },
  {
    "index": 15,
    "start": 225.0,
    "end": 240.0,
    "text": "Mỗi phần trăm tiến bộ mỗi ngày nhân lên thành kết quả vượt bậc."
  }
]
```

## 4. TRẠNG THÁI LIÊN TỤC TỪ SEGMENT TRƯỚC
```json
{
  "previous_segment_id": "part_001",
  "previous_end_state": {
    "character_poses": {
      "main_character": "sofa_relax"
    },
    "character_positions": {},
    "character_expressions": {
      "main_character": "neutral"
    },
    "character_facings": {
      "main_character": "right"
    },
    "active_objects": [
      "p01_sofa_1"
    ],
    "camera_state": {},
    "background": {
      "template": "living_room",
      "time_of_day": "day",
      "props": [
        "window_city",
        "rug"
      ]
    },
    "lighting": [],
    "effects": [],
    "reset_continuity": true,
    "last_scene_id": "p01_s02_living"
  },
  "next_segment_id": "part_003",
  "next_segment_summary": "Ngược lại, sự buông lỏng lặp lại khiến tự tin sụt giảm từng ngày. Ta bắt đầu nghi ngờ năng lực của bản thân dù chưa thực sự cố gắng. Vòng lặp lười nhác gồm bốn bước: chán nản, né tránh, lướt mạng và hối hận. Càng hối..."
}
```

## 5. CHARACTER REGISTRY & SHARED ASSETS
```json
{
  "characters": {
    "main_character": {
      "character_id": "main_character",
      "role": "hero",
      "shirt_color": "#F4B400",
      "skin_color": "#FFFFFF",
      "hair_style": "hero_messy",
      "clothing_style": "tshirt",
      "scale": 1.0,
      "notes": "HERO mặc định áo vàng #F4B400, tóc đen, má hồng, tay tối giản V9.11/V9.13. Không tự ý đổi nhận diện."
    },
    "hero": {
      "character_id": "hero",
      "role": "npc",
      "scale": 1.0,
      "notes": "Nhân vật chính (Áo vàng)"
    },
    "boss": {
      "character_id": "boss",
      "role": "npc",
      "scale": 1.0,
      "notes": "Sếp (Vest xám cà vạt đỏ)"
    },
    "friend": {
      "character_id": "friend",
      "role": "npc",
      "scale": 1.0,
      "notes": "Bạn thân (Mũ lưỡi trai + Hoodie xanh)"
    },
    "assistant": {
      "character_id": "assistant",
      "role": "npc",
      "scale": 1.0,
      "notes": "Nhân vật phụ (Extra)"
    }
  },
  "shared_assets": {
    "shared_clock_badge": {
      "type": "svg",
      "svg": "<svg viewBox='0 0 80 80'><circle cx='40' cy='40' r='34' fill='#FFF8E7' stroke='#1E293B' stroke-width='4'/><line x1='40' y1='40' x2='40' y2='18' stroke='#1E293B' stroke-width='4'/><line x1='40' y1='40' x2='56' y2='44' stroke='#E11D48' stroke-width='3'/></svg>"
    }
  }
}
```

## 6. RÀNG BUỘC KỸ THUẬT & AI QUALITY GATE
- Mọi scene.start và scene.end phải nằm trong khoảng tuyệt đối [120.0, 240.0] (tổng thời lượng 120.0s).
- Keyframe animations[].keyframes[].t, motion_graphics[].start_t và audio_effects[].t dùng thời gian TƯƠNG ĐỐI trong scene [0, scene.end - scene.start].
- Không tự sửa lời thuyết minh hoặc mốc thời gian Master Timeline.
- Không dùng placeholder; mỗi phân đoạn phải có thiết kế hoàn chỉnh (bối cảnh, nhân vật/ẩn dụ, chuyển động, camera, lighting/fx, SFX).
- Giữ nguyên nhận diện main_character (áo vàng #F4B400); tái sử dụng asset_id từ shared_assets nếu đã có.
- Đặt tiền tố ID 'p02_' cho scene.id và object.id cục bộ để tránh trùng ID khi merge.
- Không dùng comment JSON hoặc thuộc tính không có trong engine_capabilities.

### Tự kiểm tra trước khi xuất JSON:
- [ ] Hình ảnh có bám sát lời thuyết minh và có mục đích kể chuyện rõ ràng không?
- [ ] Có đa dạng bố cục (nhân vật, ẩn dụ, infographic, so sánh) thay vì lặp cảnh tĩnh không?
- [ ] Tương tác nhân vật - đồ vật, tỷ lệ, hướng nhìn và logic vật lý có hợp lý không?
- [ ] Timeline có phủ kín [start, end] không có khoảng trống hoặc chồng lấn ngoài chủ đích?
- [ ] Có dùng tính năng engine chưa hỗ trợ hoặc placeholder nào không?

Chỉ xuất ra 1 JSON object hợp lệ chuẩn TOOL_VIDEO_2D cho riêng segment này.