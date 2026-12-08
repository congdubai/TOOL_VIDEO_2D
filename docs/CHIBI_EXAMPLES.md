# CHIBI ENGINE EXAMPLES (18 SCENARIOS)

1. **Một nhân vật đứng nói**: `action: "talk"` kèm `texts[].style = "speech_bubble"`.
2. **Hai nhân vật đối thoại**: `char_a` (`facing: "right"`) & `char_b` (`facing: "left"`), luân phiên `talk` & `idle`.
3. **Nhân vật đi vào cảnh**: `action: "move"`, `from: [-0.1, 0.88]`, `to: [0.3, 0.88]`.
4. **Nhân vật rời khỏi cảnh**: `action: "exit"`, `to: [1.15, 0.88]`.
5. **Đổi biểu cảm**: `action: "set_emotion"`, `value: "shocked"`.
6. **Giơ bàn tay tròn**: `action: "hand_raise"`, `hand: "right"`.
7. **Cầm đồ vật**: `props: [{ "id": "book_1", "asset": "ancient_book", "attach": { "target": "monk_a", "anchor": "right_hand" } }]`.
8. **Chuyển đồ vật giữa 2 nhân vật**: `props[].transfer: { "time": 2.0, "duration": 1.0, "from_target": "monk_a", "to_target": "villager_a" }`.
9. **Nhân vật ngã**: `action: "fall"`, `duration: 0.6`.
10. **Nhân vật ngủ**: `emotion: "sleepy"` + `action: "sleep"` (`rotation: -85`).
11. **Cảnh đám đông**: khai báo nhiều instance dùng chung `"asset": "chibi_villager"` với `id` khác nhau.
12. **Camera zoom**: `"camera": { "keyframes": [{ "time": 0, "zoom": 1.0 }, { "time": 6, "zoom": 1.4 }] }`.
13. **Camera follow**: `"camera": { "follow": "monk_a", "zoom": 1.25 }`.
14. **Hiệu ứng cháy**: `effects: [{ "id": "fx_fire", "asset": "fire_fx", "position": [0.5, 0.7], "blend_mode": "add", "loop": true }]`.
15. **Hiệu ứng mưa**: `effects: [{ "id": "fx_rain", "asset": "rain_fx", "position": [0.5, 0.5], "scale": 2.0, "loop": true }]`.
16. **Hiệu ứng phép thuật**: `effects: [{ "id": "fx_magic", "asset": "magic_aura_fx", "blend_mode": "screen", "loop": true }]`.
17. **Chuyển cảnh**: `"transition_out": { "type": "fade", "duration": 0.5 }`.
18. **Đồng bộ âm thanh**: `audio: [{ "asset": "chibi_bgm", "offset": 0.0, "volume": 0.4, "fade_in": 1.0 }]`.

