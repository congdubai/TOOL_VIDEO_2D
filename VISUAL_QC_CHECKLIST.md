# VISUAL QC CHECKLIST & SCORING — TOOL_VIDEO_2D

> **Quy tắc vàng**: Không được đánh giá một cảnh ĐẠT chỉ vì JSON hợp lệ (`validate_v4_document` pass). Phải kiểm tra hình ảnh thực tế (đầu cảnh, giữa cảnh, cuối cảnh và thời điểm tương tác).

---

## 1. Phân loại mức độ lỗi

| Mức độ | Định nghĩa | Xử lý |
|---|---|---|
| **Critical** | Lỗi schema, timeline chồng/hở, crash, thiếu asset hoặc JSON không render được | **Chặn tuyệt đối** — phải sửa trước khi render/merge. |
| **Major** | Sai nội dung lời thoại, sai tương tác tay–vật, nhân vật xuyên đồ nội thất, đồ vật lơ lửng vô lý, mất continuity, chữ đè mặt/không đọc được | **Không đạt** — phải sửa bố cục/tương tác dù tổng điểm >= 85. |
| **Minor** | Lỗi thẩm mỹ nhỏ, khoảng cách chưa tối ưu, chuyển động hơi cứng hoặc thiếu nhịp nghỉ | Nên tinh chỉnh để đạt chuẩn sản xuất. |

---

## 2. Checklist 20 điểm bắt buộc cho mỗi cảnh

- [ ] **1. Nội dung**: Hình ảnh phản ánh đúng ý nghĩa lời thoại (không minh họa từ khóa máy móc).
- [ ] **2. Bối cảnh**: Loại cảnh (`Realistic` / `Conceptual` / `Hybrid`) và template phù hợp.
- [ ] **3. Lý do đồ vật**: Mọi đồ vật xuất hiện đều có mục đích kể chuyện.
- [ ] **4. Vị trí đồ vật**: Đồ vật đặt đúng bề mặt đỡ (sàn, mặt bàn, mặt tủ đầu giường).
- [ ] **5. Kích thước đồ vật**: Tỷ lệ hợp lý với `H = 1.0`, không phóng đại vật thật vô lý.
- [ ] **6. Tiếp xúc bề mặt**: Chân chạm sàn, mông chạm ghế/sofa, đầu trên gối, thân trên đệm.
- [ ] **7. Không xuyên vật thể**: Nhân vật không xuyên bàn, ghế, giường, tường hoặc chăn.
- [ ] **8. Tương tác tay–vật**: Điện thoại/cốc/sách/bàn phím khớp đúng tay & hướng nhìn.
- [ ] **9. Hướng nhìn**: `facing` và ánh mắt hướng về đối tượng tương tác.
- [ ] **10. Nguyên nhân – kết quả**: Chuyển động có lý do, có hành động → hệ quả rõ ràng.
- [ ] **11. Ánh sáng**: Nguồn sáng hợp lý (`window_light` / `sunlight_rays`, `screen_light`, đèn bàn).
- [ ] **12. Bóng đổ**: Có bóng tiếp xúc/đổ phù hợp, không ngược nguồn sáng.
- [ ] **13. Chữ không chồng lấn**: Không đè mặt nhân vật, cửa sổ, tranh hoặc vùng phụ đề đáy.
- [ ] **14. Độ tương phản chữ**: Chữ dễ đọc trên nền thực tế phía sau.
- [ ] **15. Không thừa đối tượng**: Không thêm vật/nhân vật chỉ để lấp chỗ trống.
- [ ] **16. Không lạm dụng FX**: Không dùng hiệu ứng liên tục chỉ để gây cảm giác "đang chạy".
- [ ] **17. Continuity**: Khớp vị trí nội thất, tay cầm đồ, trang phục, ánh sáng với cảnh trước.
- [ ] **18. Timeline**: Khớp sát lời thoại, không chồng/hở segment, không giả định timestamp từ nếu chỉ có cue câu.
- [ ] **19. API hợp lệ**: 100% pose, expression, camera, FX, props nằm trong `schema_v4.json` / engine thực tế.
- [ ] **20. Hiệu năng**: Đạt ngưỡng `Performance Budget` (`v9/performance_budget.py`, `standard`, `1920x1080`, `30 FPS`).

---

## 3. Thang điểm Visual Quality Scoring (100 điểm — Mục tiêu >= 85/100)

| Nhóm tiêu chí | Trọng số | Cách kiểm tra |
|---|---|---|
| Logic không gian & vật lý | **20** | Kết hợp `v9/validator_v9.py` + kiểm tra ảnh render |
| Logic nhân vật & tương tác | **15** | Kết hợp validator + kiểm tra ảnh thời điểm tương tác |
| Logic kể chuyện (Narrative) | **15** | Đánh giá thủ công / AI Director đối chiếu lời thoại |
| Tính liên tục (Continuity) | **10** | Kết hợp `pipeline/continuity.py` + so sánh frame nối cảnh |
| Bố cục (Composition & Text) | **10** | Kiểm tra ảnh render đầu/giữa/cuối cảnh |
| Chuyển động (Motion Quality) | **10** | Kiểm tra animation keyframes, easing, anticipation/follow-through |
| Đồng bộ lời thoại (Timeline) | **10** | Kiểm tra tự động `timeline` vs `scenes[].start/end` |
| Ánh sáng & Hậu kỳ | **5** | Kiểm tra `lighting` / `post_processing` trên ảnh render |
| Hiệu năng (Performance Budget) | **5** | Tự động qua `v9/performance_budget.py` (`fps_risk == False`) |

> **Lưu ý**: Không tự bịa điểm số khi chưa kiểm tra ảnh render thực tế; ghi rõ hạng mục nào đã kiểm tự động và hạng mục nào cần kiểm tra trực quan.

