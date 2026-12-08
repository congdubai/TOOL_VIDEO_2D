# MIGRATION GUIDE (VECTOR -> MULTI-ENGINE STUDIO)

- **File JSON Vector cũ (V3/V4/V5)**: Không có trường `"engine"`. Hệ thống tự động nhận diện là `"vector"` và giữ nguyên 100% hành vi cũ.
- **File JSON Chibi mới**: Bổ sung `"engine": "chibi"`, `"schema_version": "1.0"`, và cấu trúc `project` + `scenes` theo `docs/CHIBI_JSON_SCHEMA.json`.
- **Quản lý tài nguyên**: Import ảnh/âm thanh vào `Asset Manager` (Tab Chibi Animation) thay vì dùng đường dẫn tuyệt đối để project có thể đóng gói `.zip` chuyển sang máy khác.
