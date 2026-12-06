# Danh sách Thẻ Cảm Xúc & Mức độ Hỗ trợ (TOOL_VOICE_2D V1)

Xem chi tiết cấu hình máy đọc tại [SUPPORTED_TAGS.json](SUPPORTED_TAGS.json).

| Nhóm | Thẻ | Cơ chế trên `vieneu_v3turbo` | Ghi chú |
|---|---|---|---|
| Phi ngôn ngữ Native | `[laugh]`, `[chuckle]`, `[cười]`, `[sigh]`, `[thở dài]`, `[clear_throat]`, `[hắng giọng]` | **Native** (`<|emotion_k|>`) | Model sinh trực tiếp |
| Cảm xúc | `[curious]`, `[serious]`, `[surprised]`, `[dramatic]`, `[calm]`, `[excited]`, `[happy]`, `[sad]`, `[worried]`, `[confident]`, `[warm]`, `[whisper]`, ... | **Reference Audio** (nếu có file `<emotion>.wav`) hoặc **Simulated Prosody** | Không giả lập vượt quá khả năng model |
| Kỹ thuật | `[slow]`, `[fast]`, `[speed:X]`, `[pause:X]`, `[volume:X]`, `[reset]` | **Audio Processing / Samples** | Pause tính bằng số samples thật |
| Chưa hỗ trợ | `[breath]`, `[gasp]`, `[cough]`, thẻ lạ | **Bị lọc bỏ** + cảnh báo | Không bao giờ đọc thành tiếng tên thẻ |

