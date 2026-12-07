# TOOL_VIDEO_2D V4 — Hướng dẫn dành cho AI tạo JSON

Tài liệu này mô tả chính xác các thành phần mà engine **TOOL_VIDEO_2D V4** hỗ trợ. Chỉ sử dụng đúng tên trường, `type`, `pose`, `expression`, `easing` có trong tài liệu này (hoặc trong `schema_v4.json`).

## 1. Cấu trúc gốc JSON V4
```json
{
  "schema_version": "4.0",
  "title": "Tên video",
  "resolution": "1920x1080",
  "fps": 30,
  "seed": 42,
  "render_settings": { "quality": "standard", "bitrate": "3500k" },
  "theme": {
    "palette": "modern_comic",
    "background_color": "#f4f6fa",
    "colors": { "accent_warm": "#f6ce4e" }
  },
  "assets": { },
  "animation_presets": { },
  "scenes": [ ]
}
```
- `resolution`: hỗ trợ `1920x1080` (16:9), `1080x1920` (9:16), `1080x1080` (1:1), `3840x2160` (4K), v.v. (chiều rộng & cao là số chẵn).
- Tọa độ `x, y, width, height`: dùng hệ chuẩn hóa `[0.0 .. 1.0]` theo khung hình (ví dụ `x: 0.5, y: 0.5` là tâm khung hình).

## 2. `assets` (Asset Registry tái sử dụng)
Định nghĩa một lần ở gốc, gọi lại trong `scenes[].objects` bằng `"asset_id": "tên_asset"`:
```json
"assets": {
  "brain_svg": {
    "type": "svg",
    "width": 0.28,
    "height": 0.28,
    "svg": "<svg viewBox='0 0 200 200'>...</svg>"
  }
}
```
> Bảo mật SVG: cấm `<script>`, `<!DOCTYPE>`, `<!ENTITY>`, `on*=`, `javascript:`, URL `http://`/`file://`. Hỗ trợ màu từ theme qua `fill="theme:accent_warm"`.

## 3. Các loại `objects[].type` được hỗ trợ
- **Hình học**: `rect`, `rounded_rect`, `circle`, `ellipse`, `line`, `polyline`, `polygon`, `triangle`, `arc`, `bezier`, `path`, `group`.
- **SVG & Văn bản**: `svg` (inline `svg` hoặc `svg_file` trong `assets/`), `text` (hỗ trợ tiếng Việt có dấu, tự ngắt dòng theo `width`), `counter` (`value`, `format`, `prefix`, `suffix`).
- **Motion Graphics & Biểu đồ**: `arrow` (`x1, y1, x2, y2, path_reveal`), `flow_particles` (`points`, `count`, `speed`, `particle_radius`), `highlight_circle`, `progress_bar` (`value` 0..1), `info_card`, `bar_chart` (`values`), `line_chart` (`values`, `path_reveal`), `pie_chart` (`values`), `donut_chart` (`values`).

### Thuộc tính chung của mọi object
`id`, `type`, `asset_id`, `parent`, `x`, `y`, `width`, `height`, `scale`, `scale_x`, `scale_y`, `rotation`, `opacity`, `visible`, `z_index` (`< 100` dưới foreground, `>= 100` trên foreground), `fill`, `stroke`, `stroke_width`, `corner_radius`, `gradient`, `attach`: `{"target_id": "hero", "anchor": "r_hand"|"l_hand"|"head"|"hip"|"foot", "offset_x": 0, "offset_y": 0}`.

## 4. `scenes[].characters` & Poses / Expressions
- **Nhân vật có sẵn (`characters.json`)**: `hero`, `boss`, `friend`, `assistant`.
- **Poses**: `idle`, `standing_talk`, `sitting`, `sitting_talk`, `phone_call`, `pointing`, `waving`, `shrug`, `facepalm`, `thinking`, `crossed_arms`, `walking`, `running`, `jumping`, `lying`, `sleeping`, `eating`, `drinking`, `reading`, `working`, `rub_eyes`.
- **Expressions**: `neutral`, `happy`, `sad`, `angry`, `surprised`, `smug`, `tired`, `worried`, `talking`, `laughing`.

## 5. `scenes[].animations` (Keyframe Animation)
```json
{
  "target_id": "brain_1",
  "property": "scale",
  "easing": "ease_in_out",
  "loop": false,
  "ping_pong": false,
  "keyframes": [
    { "t": 0.0, "value": 0.6 },
    { "t": 1.5, "value": 1.15, "easing": "elastic" }
  ]
}
```
- **Properties**: `x`, `y`, `scale`, `scale_x`, `scale_y`, `rotation`, `opacity`, `visible`, `color`, `fill`, `stroke`, `stroke_width`, `path_reveal`, `value`, `camera_x`, `camera_y`, `camera_zoom`, `pose`, `expression`, `facing`.
- **Easings**: `linear`, `ease_in`, `ease_out`, `ease_in_out`, `smoothstep`, `cubic`, `bounce`, `elastic`.

## 6. `scenes[].camera`
- Chuỗi preset: `static`, `wide_shot`, `medium_shot`, `close_up`, `slow_zoom_in`, `slow_zoom_out`, `pan_left`, `pan_right`, `pan_up`, `pan_down`.
- Object động: `{"focus_target": "id_doi_tuong", "shot": "wide|medium|close_up", "zoom": 1.8}` hoặc kết hợp `animations` với `target_id: "camera"` (`camera_x`, `camera_y`, `camera_zoom`).
- Gợi ý kích thước nhân vật cho video Explainer 1080p: dùng `scale: 1.4` – `2.0` (hoặc `shot: "medium"` / `"close_up"`) để nhân vật rõ nét, không bị nhỏ lọt thỏm trong khung hình.

## 7. Dynamic Code-Defined Character System (Tự thiết kế nhân vật & trang phục bằng JSON/SVG)
AI có thể tự thiết kế nhân vật mới hoàn toàn trong JSON (không cần sửa mã Python) thông qua `character_definitions` ở root JSON hoặc trường `design` trực tiếp trong `scenes[].characters[]`:

```json
{
  "character_definitions": {
    "custom_scientist": {
      "height_scale": 1.02,
      "body": {
        "torso_length": 98,
        "anchors": {
          "neck": [0, 0],
          "l_shoulder": [-35, 18],
          "r_shoulder": [35, 18],
          "l_hip": [-18, 98],
          "r_hip": [18, 98]
        },
        "torso_path": "M -24 0 C -36 5 -38 20 -37 42 L -41 96 Q 0 103 41 96 L 37 42 C 38 20 36 5 24 0 Z",
        "fill": "#f8fafc",
        "stroke": "#111111",
        "stroke_width": 4.0,
        "clothing_layers": [
          {"type": "polygon", "points": [[-14, 0], [0, 36], [14, 0]], "fill": "#0ea5e9", "stroke": "#111111"},
          {"type": "rect", "x": 11, "y": 36, "width": 14, "height": 16, "rx": 2, "fill": "#e2e8f0", "stroke": "#111111"}
        ]
      },
      "head": {
        "offset": 58, "rx": 64, "ry": 61, "skin_color": "#ffffff",
        "hair_style": "spiky_crop", "hair_color": "#94a3b8",
        "eyes": {"style": "cartoon", "iris_color": "#0284c7", "glasses": true}
      },
      "limbs": {"style": "bezier", "hand_style": "cartoon", "shoe_color": "#1e293b"},
      "accessories": [
        {"attach": "head", "svg": "<svg viewBox='0 0 140 70'>...</svg>", "x": -70, "y": -90, "width": 140, "height": 68}
      ]
    }
  }
}
```

- **HERO cố định**: `main_character` (giữ nguyên đầu tròn trắng, tóc đen, má hồng, giày đen đế trắng; có thể đổi `clothing_style`: `tshirt`, `shirt_collar`, `vest`, `blazer`, `hoodie`...).
- **Body Base & Anchors**: Hệ thống xương FK tự động đọc 5 anchor (`neck`, `l_shoulder`, `r_shoulder`, `l_hip`, `r_hip`), hỗ trợ `torso_svg`, `torso_path` (SVG path `d`), hoặc preset `body_shape` + `clothing_style`.
- **Clothing & Accessories Layers**: Hỗ trợ `path`, `rect`, `circle`, `ellipse`, `polygon`, `polyline`, `line`, `bezier`, và `svg` inline; mọi layer trên thân tự động xoay theo `torso`.
- **Limbs**: `limbs.style = "bezier"` vẽ tay chân cong mềm mại theo khớp `shoulder -> elbow -> hand` và `hip -> knee -> ankle`, bảo toàn chiều dài xương và không dùng sleeve rig phức tạp.


