"""Smart Sprite Sheet Slicer — Cắt sprite sheet (Nano Banana / AI) thông minh, bảo toàn tóc/mũ/viền."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw


def detect_transparent_regions(
    img: Image.Image,
    *,
    alpha_threshold: int = 12,
    min_area: int = 120,
    padding_px: int = 6,
    merge_distance: int = 8,
) -> list[list[int]]:
    """Tự động phát hiện các vùng sprite tách biệt trên nền trong suốt (BFS 4/8 hướng, có padding bảo vệ viền)."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    alpha = np.asarray(rgba.getchannel("A"), dtype=np.uint8)
    mask = alpha > alpha_threshold

    # Giãn nhẹ mask để gộp các chi tiết rời gần nhau (tóc bay, hiệu ứng biểu cảm)
    if merge_distance > 0:
        dilated = mask.copy()
        step = max(1, merge_distance // 2)
        for dy in range(-step, step + 1, max(1, step)):
            for dx in range(-step, step + 1, max(1, step)):
                if dx == 0 and dy == 0:
                    continue
                shifted = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
                dilated |= shifted
        work = dilated
    else:
        work = mask

    visited = np.zeros((h, w), dtype=bool)
    boxes: list[list[int]] = []

    for y0 in range(h):
        xs = np.where(work[y0] & (~visited[y0]))[0]
        for x0 in xs:
            if visited[y0, x0]:
                continue
            q: deque[tuple[int, int]] = deque([(int(x0), int(y0))])
            visited[y0, x0] = True
            min_x, min_y, max_x, max_y = x0, y0, x0, y0
            area = 0
            while q:
                cx, cy = q.popleft()
                area += 1
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny, nx] and work[ny, nx]:
                        visited[ny, nx] = True
                        q.append((nx, ny))
            if area >= min_area:
                # Thu gọn theo alpha thực trước khi cộng padding an toàn
                sub_a = alpha[min_y : max_y + 1, min_x : max_x + 1] > alpha_threshold
                ys_sub, xs_sub = np.where(sub_a)
                if len(xs_sub) > 0 and len(ys_sub) > 0:
                    rx0 = max(0, int(min_x + xs_sub.min()) - padding_px)
                    ry0 = max(0, int(min_y + ys_sub.min()) - padding_px)
                    rx1 = min(w, int(min_x + xs_sub.max()) + 1 + padding_px)
                    ry1 = min(h, int(min_y + ys_sub.max()) + 1 + padding_px)
                    boxes.append([rx0, ry0, rx1, ry1])

    # Sắp xếp từ trên xuống dưới, trái sang phải
    boxes.sort(key=lambda b: (b[1] // 40, b[0]))
    return boxes


def grid_slice_boxes(
    width: int,
    height: int,
    rows: int,
    cols: int,
    margin: int = 0,
    spacing: int = 0,
) -> list[list[int]]:
    """Tạo danh sách bounding box theo lưới (rows x cols)."""
    r = max(1, int(rows))
    c = max(1, int(cols))
    usable_w = max(1, width - 2 * margin - (c - 1) * spacing)
    usable_h = max(1, height - 2 * margin - (r - 1) * spacing)
    cell_w = usable_w / c
    cell_h = usable_h / r
    boxes: list[list[int]] = []
    for ri in range(r):
        for ci in range(c):
            x0 = int(round(margin + ci * (cell_w + spacing)))
            y0 = int(round(margin + ri * (cell_h + spacing)))
            x1 = int(round(min(width, x0 + cell_w)))
            y1 = int(round(min(height, y0 + cell_h)))
            boxes.append([x0, y0, x1, y1])
    return boxes


def crop_and_normalize_sprite(
    img: Image.Image,
    box: list[int],
    *,
    alpha_trim: bool = True,
    padding_px: int = 6,
    target_max_dim: int | None = None,
) -> Image.Image:
    """Cắt vùng box, alpha-trim có padding bảo vệ tóc/mũ/viền và chuẩn hóa kích thước."""
    rgba = img.convert("RGBA")
    x0, y0, x1, y1 = (int(box[0]), int(box[1]), int(box[2]), int(box[3]))
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(rgba.width, max(x0 + 1, x1)), min(rgba.height, max(y0 + 1, y1))
    patch = rgba.crop((x0, y0, x1, y1))

    if alpha_trim:
        abbox = patch.getchannel("A").getbbox()
        if abbox:
            ax0 = max(0, abbox[0] - padding_px)
            ay0 = max(0, abbox[1] - padding_px)
            ax1 = min(patch.width, abbox[2] + padding_px)
            ay1 = min(patch.height, abbox[3] + padding_px)
            patch = patch.crop((ax0, ay0, ax1, ay1))

    if target_max_dim and target_max_dim > 16:
        scale = min(target_max_dim / max(1, patch.width), target_max_dim / max(1, patch.height))
        if abs(scale - 1.0) > 0.01:
            nw = max(4, int(round(patch.width * scale)))
            nh = max(4, int(round(patch.height * scale)))
            patch = patch.resize((nw, nh), Image.Resampling.LANCZOS)
    return patch


def render_slicer_preview(img: Image.Image, boxes: list[list[int]]) -> Image.Image:
    """Vẽ preview overlay các khung cắt + số thứ tự lên sprite sheet."""
    vis = img.convert("RGBA")
    draw = ImageDraw.Draw(vis)
    for idx, b in enumerate(boxes):
        x0, y0, x1, y1 = b
        draw.rectangle([x0, y0, x1, y1], outline=(59, 130, 246, 255), width=3)
        draw.rectangle([x0, y0, x0 + 34, y0 + 20], fill=(37, 99, 235, 220))
        draw.text((x0 + 6, y0 + 4), f"#{idx + 1}", fill=(255, 255, 255, 255))
    return vis

