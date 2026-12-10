# VOICE_AI_GUIDE.md — TOOL_VOICE_2D Advanced Emotion & Cinematic Narration

Tài liệu chuẩn dành cho AI viết kịch bản giọng đọc phim tài liệu, khoa học, tâm lý, công nghệ, lịch sử và giả tưởng (dài 8–15 phút), chạy hoàn toàn **local** (không API trả phí) và đồng bộ chính xác từng sample với `TOOL_VIDEO_2D`.

---

## 1. Danh sách 25 Emotion & Style Tags chuẩn

| Nhóm | Tag | Đặc trưng Prosody mặc định |
|---|---|---|
| **Cơ bản** | `[neutral]`, `[calm]`, `[warm]` | Trung tính / chậm dịu / ấm áp gần gũi |
| **Gợi mở & Khoa học** | `[curious]`, `[explaining]`, `[documentary]`, `[thoughtful]` | Nhấn thuật ngữ, nhịp tài liệu đĩnh đạc, suy ngẫm |
| **Kể chuyện & Điện ảnh** | `[storytelling]`, `[dramatic]`, `[epic]`, `[mysterious]`, `[ominous]` | Chậm vừa, trầm, khoảng nghỉ sâu, biên độ động rộng |
| **Cảm xúc mạnh** | `[serious]`, `[surprised]`, `[amazed]`, `[sad]`, `[happy]`, `[excited]`, `[emotional]` | Thay đổi speed, pitch (±1.2 st), energy và pause tương ứng |
| **Áp lực & Thì thầm** | `[whispering]`, `[tense]`, `[urgent]`, `[fearful]`, `[confident]`, `[hopeful]` | `[whispering]` bật lọc highpass/lowpass + giảm âm lượng (72%) |

> **Tương thích ngược**: Vẫn hỗ trợ `[whisper]` (alias của `[whispering]`), `[angry]`, `[worried]`, `[soft]`, `[strong]`, `[emphasis]`, `[narrator]`, `[educational]`, và thẻ phi ngôn ngữ `[laugh]`, `[chuckle]`, `[sigh]`, `[breath]`, `[cười]`, `[thở dài]`, `[hắng giọng]`.

---

## 2. Technical Control Tags & Giới hạn tham số

Hỗ trợ cả dấu `=` (khuyên dùng) và dấu `:` cũ:

| Tag | Ý nghĩa | Giới hạn an toàn |
|---|---|---|
| `[pause=0.5]`, `[pause=1.0]`, `[pause=2.0]` | Chèn khoảng lặng chính xác (giây) | `0.0` – `10.0` giây |
| `[slow]` / `[fast]` / `[normal]` | Tốc độ `0.88x` / `1.15x` / trả về `1.0x` | — |
| `[speed=1.05]` | Tùy chỉnh tốc độ đọc | `0.65` – `1.50` |
| `[pitch=-1]` | Dịch cao độ nhẹ (semitones) | `-3.0` – `+3.0` semitones |
| `[volume=0.9]` | Điều chỉnh âm lượng | `0.25` – `1.60` |
| `[emphasis]` | Nhấn mạnh câu hiện tại (chậm nhẹ `0.94x`, tăng lực) | Chỉ có hiệu lực hết câu |
| `[soft]` / `[strong]` | Giảm nhẹ âm lượng (`0.85`) / tăng lực (`1.09`) | — |
| `[reset]` | Đặt lại toàn bộ cảm xúc, style, speed, pitch, volume về mặc định | — |

---

## 3. Phạm vi hiệu lực (Tag Scope)

1. **Hiệu lực đến khi gặp tag mới hoặc `[reset]`**: Tất cả 25 Emotion/Style tags, `[slow]`, `[fast]`, `[normal]`, `[speed=...]`, `[pitch=...]`, `[volume=...]`, `[soft]`, `[strong]`.
2. **Hiệu lực hết câu hiện tại (Single-sentence)**: `[emphasis]` tự động tắt sau khi kết thúc câu đó.
3. **Hiệu lực tại điểm (One-shot)**: `[pause=X]` (nếu đặt trên dòng riêng sẽ gắn vào `pause_after` của câu trước mà không cộng dồn với smart pause mặc định), và thẻ phi ngôn ngữ (`[laugh]`, `[sigh]`, ...).
4. **An toàn văn bản**: Mọi tag `[...]` được bóc tách trước khi gửi vào TTS và **không bao giờ** bị đọc thành tiếng hay xuất hiện trong file `.srt`, `.vtt`, `.txt`.

---

## 4. Kết hợp nhiều Tag & Chuyển tiếp mượt

```text
[mysterious] [slow] Imagine a world without humans.
[pause=1.0]
[dramatic] Every single person has disappeared.
[whispering] Only the wind remains in the empty streets.
[reset]
[documentary] Within forty-eight hours, power grids begin to fail.
```

- Engine tự động giới hạn bước nhảy âm lượng (`±0.16`) và cao độ (`±1.4 st`) giữa các câu liên tiếp (trừ khi chuyển sang/khỏi `[whispering]` hoặc chỉ định `[pitch=...]`) để giữ nguyên nhận diện giọng đọc xuyên suốt video 8–15 phút.

---

## 5. Ví dụ Tiếng Anh & Tiếng Việt

### Tiếng Anh (Documentary)
```text
[mysterious] What if every human suddenly disappeared from Earth?
[pause=1.0]
[tense] Within hours, lights across every continent flicker and fade.
[thoughtful] Nature does not wait long to reclaim what we built.
```

### Tiếng Việt (Khoa học / Kể chuyện)
```text
[documentary] Điều gì sẽ xảy ra nếu toàn bộ con người đột ngột biến mất?
[pause=0.8]
[serious] Chỉ sau 48 giờ, phần lớn lưới điện toàn cầu sẽ ngừng hoạt động.
[hopeful] Nhưng trái đất vẫn tiếp tục hồi sinh theo quy luật tự nhiên của nó.
```

---

## 6. Model Compatibility Matrix (Trung thực năng lực thực tế)

| Model | Ngôn ngữ | Native Emotion | Speed | Pitch / Whispering | Ghi chú |
|---|---|---|---|---|---|
| **Kokoro-82M** (`kokoro_en`) | `en-US`, `en-GB` | Không (Preset voices) | Native (`speed`) | Mô phỏng qua FFmpeg (`asetrate`/`atempo`/EQ) | 25 cảm xúc được mô phỏng qua prosody & audio post-processing |
| **VieNeu-TTS v3 Turbo** | `vi`, `en` | 3 thẻ (`[cười]`, `[thở dài]`, `[hắng giọng]`) + Reference Audio | FFmpeg `atempo` | Mô phỏng qua FFmpeg / Reference Audio | Hỗ trợ zero-shot voice cloning + emotion reference clips |
| **VieNeu-TTS v3 Nano** | `vi` | Không (CPU ONNX) | FFmpeg `atempo` | Mô phỏng qua FFmpeg / Reference Audio | Nhẹ, chạy hoàn toàn CPU |

> **Lưu ý trung thực**: Khi model không hỗ trợ native emotion conditioning cho tag yêu cầu, hệ thống luôn ghi `emotion_method: "prosody_simulated"` kèm cảnh báo minh bạch trong timeline và UI, không quảng cáo là cảm xúc gốc của model.

---

## 7. Timeline JSON Schema (`timeline.json`)

Timeline được tính bằng **số audio samples thực tế** sau toàn bộ quá trình xử lý tốc độ, cao độ và chèn khoảng nghỉ (không ước lượng theo số từ):

```json
{
  "schema_version": "1.0",
  "project_id": "demo",
  "voice_id": "am_adam",
  "engine": "kokoro_en",
  "sample_rate": 48000,
  "duration": 64.25,
  "segments": [
    {
      "id": "sentence_001",
      "index": 1,
      "type": "speech",
      "text": "Imagine a world without humans.",
      "voice_id": "am_adam",
      "emotion": "mysterious",
      "requested_emotion": "mysterious",
      "applied_emotion": "mysterious_prosody_sim",
      "emotion_method": "prosody_simulated",
      "applied_speed": 0.89,
      "pause_duration": 1.0,
      "start": 0.0,
      "end": 2.45,
      "duration": 2.45
    },
    {
      "id": "pause_001",
      "type": "silence",
      "start": 2.45,
      "end": 3.45,
      "duration": 1.0
    }
  ]
}
```

