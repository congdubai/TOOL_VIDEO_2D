# TOOL_VIDEO_2D V3 — Catalog cho ChatGPT

Chỉ sử dụng đúng các tên có sẵn dưới đây khi viết `timeline.json`.

## 1. Templates (`background.template`)
- `office`: Văn phòng làm việc (bàn làm việc, ghế xoay, laptop/màn hình, cửa sổ thành phố, biểu đồ, cây cảnh)
- `living_room`: Phòng khách (sofa, bàn cà phê, kệ TV, thảm, đèn sàn, hộp pizza/cốc, cửa sổ)
- `bedroom`: Phòng ngủ (giường bed_1, bàn học/laptop, đèn bàn, cửa sổ, tủ sách, thảm)
- `kitchen`: Nhà bếp (tủ bếp, bàn ăn/bàn cafe, ghế chair_1/chair_2, cốc, cửa sổ)
- `cafe`: Quán cà phê (bàn cafe_table_1, ghế chair_1/chair_2, cửa sổ lớn, cây cảnh, đèn)
- `street`: Đường phố ngoài trời (trời theo giờ, nhà phố, xe hơi, cột đèn đường, cây xanh)
- `park`: Công viên (trời theo giờ, thảm cỏ, lối đi, ghế đá bench_1/bench_2, cây xanh, cột đèn)
- `classroom`: Lớp học (bảng trắng, đồng hồ, cửa sổ, bàn học sinh school_desk, ghế)
- `rooftop`: Sân thượng thành phố (bầu trời, tòa nhà xa, lan can, ghế đá/cây cảnh)
- `empty_void`: Nền tối giản phẳng theo bảng màu (tập trung nhân vật, không đồ vật)

## 2. Time of Day / Weather / Mood / Palette
- `time_of_day`: `day`, `evening`, `night`
- `weather`: `clear`, `rain`, `snow`
- `mood`: `warm`, `cool`, `dim`
- `palette`: `modern_comic`, `warm_home`, `cool_office`, `pastel`

## 3. Nhân vật (`characters[].id`)
- `hero` (tier=`main`): Nhân vật chính (Áo vàng)
- `boss` (tier=`main`): Sếp (Vest xám cà vạt đỏ)
- `friend` (tier=`main`): Bạn thân (Mũ lưỡi trai + Hoodie xanh)
- `assistant` (tier=`extra`): Nhân vật phụ (Extra)

## 4. Poses (`pose`)
`crossed_arms`, `drinking`, `eating`, `facepalm`, `idle`, `jumping`, `lying`, `phone_call`, `pointing`, `reading`, `rub_eyes`, `running`, `shrug`, `sitting`, `sitting_talk`, `sleeping`, `standing_talk`, `talking`, `thinking`, `walking`, `waving`, `working`

## 5. Biểu cảm (`expression`)
`neutral`, `happy`, `sad`, `angry`, `surprised`, `smug`, `tired`, `worried`, `talking`, `laughing`

## 6. Held Props (`hold: {hand: 'l'|'r', prop: ...}`)
`phone`, `coffee_mug`, `pizza_slice`, `book`, `mic`

## 7. Anchors hợp lệ (`sit_at` / `stand_at`)
- `office`: `sit_at`: `office_chair_1` | `stand_at`: `desk_front`, `center`, `left`, `right`
- `living_room`: `sit_at`: `sofa_1`, `sofa_2` | `stand_at`: `center`, `left`, `right`
- `bedroom`: `sit_at`: `bed_1` | `stand_at`: `left`, `center`, `right`
- `kitchen`: `sit_at`: `chair_1`, `chair_2` | `stand_at`: `left`, `center`, `right`
- `cafe`: `sit_at`: `cafe_chair_1`, `cafe_chair_2` | `stand_at`: `left`, `center`, `right`
- `park` / `rooftop`: `sit_at`: `bench_1`, `bench_2` | `stand_at`: `left`, `center`, `right`
- `classroom`: `sit_at`: `student_chair_1` | `stand_at`: `left`, `center`, `right`
- `street` / `empty_void`: `stand_at`: `left`, `center`, `right`

## 8. Props thư viện (`background.props`)
`bed`, `book`, `bookshelf`, `cafe_table`, `car`, `chair`, `coffee_mug`, `coffee_table`, `desk`, `desk_lamp`, `door`, `floor_lamp`, `house`, `kitchen_counter`, `laptop`, `monitor`, `office_chair`, `park_bench`, `phone`, `pizza_box`, `potted_plant`, `rug`, `school_desk`, `soda_can`, `sofa`, `street_lamp`, `tree`, `tv`, `tv_stand`, `wall_chart`, `wall_clock`, `whiteboard`, `window_city`

## 9. Camera & Transition
- `camera`: `static`, `slow_zoom_in`, `slow_zoom_out`, `pan_left`, `pan_right`, `pan_up`, `pan_down`
- `transition`: `cut`, `fade`, `crossfade`, `slide_left`, `slide_right`

## 10. Quy tắc ghi timeline V3
- Không ghi `tier` trong `timeline.json` (tự lấy từ `characters.json`).
- `start` và `end` tính bằng giây, liên tục từ `0.0`.
- Có thể dùng `actions: [{start, end, pose, expression, hold}]` tính theo giây từ đầu cảnh.
