"""CLI điều phối toàn bộ pipeline render video 2D local."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image

import animator
import image_gen
import renderer
from timeline import TimelineConfig, load_timeline
from voice_provider import get_voice_provider


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tool render video 2D tự động chạy 100% local từ timeline.json."
    )
    parser.add_argument(
        "timeline",
        type=Path,
        help="Đường dẫn tới file timeline.json",
    )
    parser.add_argument(
        "--draft",
        action="store_true",
        help="Chế độ chạy nhanh bằng ảnh placeholder (không nạp model SDXL).",
    )
    parser.add_argument(
        "--only-scene",
        type=int,
        default=None,
        metavar="N",
        help="Chỉ sinh lại ảnh nền cho cảnh thứ N (tính từ 1).",
    )
    parser.add_argument(
        "--regen",
        action="store_true",
        help="Ép sinh lại toàn bộ ảnh nền, bỏ qua cache.",
    )
    parser.add_argument(
        "--preview",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Chỉ render thử SECONDS giây đầu tiên.",
    )
    return parser


def _prepare_draft_backgrounds(timeline: TimelineConfig) -> dict[int, Image.Image]:
    """Tạo ảnh nền placeholder cho toàn bộ các cảnh ở chế độ --draft."""
    backgrounds: dict[int, Image.Image] = {}
    for idx, scene in enumerate(timeline.scenes):
        backgrounds[idx] = animator.create_placeholder_background(
            idx, scene, timeline.width, timeline.height
        )
    return backgrounds


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        timeline = load_timeline(args.timeline)
    except (FileNotFoundError, ValueError) as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1

    if args.only_scene is not None and not (1 <= args.only_scene <= len(timeline.scenes)):
        print(
            f"[LỖI] --only-scene {args.only_scene} không hợp lệ "
            f"(timeline có {len(timeline.scenes)} cảnh, hợp lệ từ 1 đến {len(timeline.scenes)}).",
            file=sys.stderr,
        )
        return 1

    if args.preview is not None and args.preview <= 0:
        print("[LỖI] --preview phải lớn hơn 0 giây.", file=sys.stderr)
        return 1

    # Bước 1: Chuẩn bị ảnh nền (--draft dùng placeholder, ngược lại dùng SDXL local + cache)
    if args.draft:
        print("[DRAFT] Tạo ảnh nền placeholder...")
        backgrounds = _prepare_draft_backgrounds(timeline)
    else:
        try:
            backgrounds = image_gen.generate_backgrounds(
                timeline=timeline,
                regen=args.regen,
                only_scene=args.only_scene,
            )
        except (FileNotFoundError, RuntimeError) as exc:
            print(f"[LỖI SDXL] {exc}", file=sys.stderr)
            return 1

    # Bước 2: Lấy nguồn audio (nếu có)
    try:
        voice_provider = get_voice_provider(timeline, base_dir=args.timeline.resolve().parent)
        audio_path = voice_provider.get_audio(timeline)
    except FileNotFoundError as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1

    # Bước 3: Sinh frame & stream vào FFmpeg
    total_frames = animator.count_total_frames(timeline, preview_seconds=args.preview)
    frames_iter = animator.generate_frames(
        timeline, backgrounds, preview_seconds=args.preview
    )

    try:
        output_file = renderer.render_video(
            timeline=timeline,
            frames=frames_iter,
            total_frames=total_frames,
            audio_path=audio_path,
        )
    except RuntimeError as exc:
        print(f"[LỖI RENDER] {exc}", file=sys.stderr)
        return 1

    print(f"[HOÀN TẤT] Đã xuất video: {output_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

