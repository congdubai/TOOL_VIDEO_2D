"""CLI điều phối toàn bộ pipeline render video 2D local."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

import animator
import character
import config
import renderer
import scene_builder
from timeline import TimelineConfig, load_timeline
from voice_provider import get_voice_provider


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tool render video 2D tự động chạy 100% local từ timeline.json."
    )
    parser.add_argument(
        "timeline",
        type=Path,
        nargs="?",
        default=None,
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
    parser.add_argument(
        "--sprites-only",
        action="store_true",
        help="Chỉ sinh sprite đầu/thân/full_body của nhân vật vào cache/sprites/ để duyệt trước.",
    )
    parser.add_argument(
        "--scene-gallery",
        action="store_true",
        help="Xuất ảnh mẫu các template nền ở day/evening/night vào output/scene_gallery.png.",
    )
    parser.add_argument(
        "--storyboard",
        action="store_true",
        help="Xuất contact sheet storyboard.png gồm nền + nhân vật + phụ đề cho các cảnh.",
    )
    parser.add_argument(
        "--character-sheet",
        type=str,
        default=None,
        metavar="ID",
        help="Xuất bảng biểu cảm + pose chính của nhân vật ID vào output/character_sheet_<ID>.png.",
    )
    parser.add_argument(
        "--pose-sheet",
        type=str,
        default=None,
        metavar="ID",
        help="Xuất bảng toàn bộ 14+ hành động cố định của nhân vật ID vào output/pose_sheet_<ID>.png.",
    )
    parser.add_argument(
        "--preview-action",
        type=str,
        default=None,
        metavar="SPEC",
        help="Preview 1 hành động/chuyển pose/đoạn cảnh trước khi render (VD: 'standing->sitting_talk:2.0' hoặc 's01_street_wide:0.0-3.0').",
    )
    parser.add_argument(
        "--preview-char",
        type=str,
        default="main_character",
        help="ID nhân vật dùng cho --preview-action (mặc định: main_character).",
    )
    parser.add_argument(
        "--debug-skeleton",
        action="store_true",
        help="Hiển thị khung xương & các khớp khi chạy --preview-action.",
    )
    parser.add_argument(
        "--export-catalog",
        action="store_true",
        help="Xuất file catalog.md và schema_v4.json cho AI bên ngoài.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Chỉ kiểm tra hợp lệ file timeline JSON mà không render.",
    )
    parser.add_argument(
        "--quality",
        type=str,
        choices=["draft", "standard", "high"],
        default=None,
        help="Chất lượng nén MP4 (draft, standard, high).",
    )
    parser.add_argument(
        "--bitrate",
        type=str,
        default=None,
        help="Bitrate video mục tiêu (ví dụ: 3500k, 5M) để giảm dung lượng MP4.",
    )
    return parser


def _prepare_v3_scenes(
    timeline: TimelineConfig,
    regen: bool = False,
    only_scene: int | None = None,
) -> dict[int, scene_builder.SceneBuildResult]:
    """Dựng các lớp nền vector + anchor từ scene_builder cho toàn bộ cảnh."""
    results: dict[int, scene_builder.SceneBuildResult] = {}
    for idx, scene in enumerate(timeline.scenes):
        bg_cfg = scene.background
        assert bg_cfg is not None
        force_regen = regen or (only_scene is not None and only_scene == idx + 1)
        results[idx] = scene_builder.build_scene(
            template=bg_cfg.template,
            width=timeline.width,
            height=timeline.height,
            palette=bg_cfg.palette,
            time_of_day=bg_cfg.time_of_day,
            weather=bg_cfg.weather,
            mood=bg_cfg.mood,
            props=bg_cfg.props,
            seed=bg_cfg.seed,
            regen=force_regen,
        )
    return results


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

    if args.scene_gallery:
        gallery_path = scene_builder.render_scene_gallery(regen=args.regen)
        print(f"[HOÀN TẤT] Đã xuất gallery mẫu nền tại: {gallery_path}")
        return 0

    if args.character_sheet:
        try:
            sheet_path = character.render_character_sheet(args.character_sheet)
        except ValueError as exc:
            print(f"[LỖI NHÂN VẬT] {exc}", file=sys.stderr)
            return 1
        print(f"[HOÀN TẤT] Đã xuất character sheet tại: {sheet_path}")
        return 0

    if args.pose_sheet:
        try:
            ps_path = character.render_pose_sheet(args.pose_sheet)
        except ValueError as exc:
            print(f"[LỖI NHÂN VẬT] {exc}", file=sys.stderr)
            return 1
        print(f"[HOÀN TẤT] Đã xuất pose sheet tại: {ps_path}")
        return 0

    if args.preview_action:
        from v_film.action_preview import render_action_preview

        mp4_p, sheet_p, metrics = render_action_preview(
            args.preview_action,
            timeline_path=args.timeline,
            char_id=args.preview_char,
            debug_skeleton=bool(args.debug_skeleton),
        )
        print(f"[PREVIEW] Video: {mp4_p}")
        print(f"[PREVIEW] Contact Sheet: {sheet_p}")
        print(f"[PREVIEW] Continuity: {metrics.summary()}")
        return 0 if metrics.ok else 2

    if args.export_catalog:
        from v4.schema_v4 import export_v4_json_schema

        cat_path = scene_builder.export_catalog()
        sch_path = export_v4_json_schema()
        print(f"[HOÀN TẤT] Đã xuất catalog tại: {cat_path} và schema tại: {sch_path}")
        return 0

    if args.timeline is None:
        print("[LỖI] Vui lòng truyền đường dẫn file timeline.json (hoặc dùng --scene-gallery).", file=sys.stderr)
        return 1

    # Tự nhận diện JSON V4 vs V3/V2
    if args.timeline.exists():
        try:
            raw_json = json.loads(args.timeline.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"[LỖI] File JSON không hợp lệ tại dòng {exc.lineno}: {exc.msg}", file=sys.stderr)
            return 1
        from studio.engine_base import detect_engine_from_json, get_engine
        import studio.chibi_engine  # noqa: F401
        import studio.vector_engine  # noqa: F401

        if isinstance(raw_json, dict) and detect_engine_from_json(raw_json) == "chibi":
            eng = get_engine("chibi")
            eng.initialize()
            rep = eng.validate(raw_json)
            if not rep.ok:
                print(rep.summary_text(), file=sys.stderr)
                return 1
            if args.validate_only:
                print(f"[HỢP LỆ] File Chibi JSON '{args.timeline.name}' hợp lệ ({len(raw_json.get('scenes', []))} cảnh).")
                return 0
            eng.load_project(raw_json, base_dir=args.timeline.resolve().parent)
            eng.load_assets()
            if args.storyboard:
                sb_path = eng.preview()
                print(f"[HOÀN TẤT] Đã xuất storyboard Chibi tại: {sb_path}")
                return 0
            out_mp4 = eng.export(
                preview_seconds=args.preview,
                quality=args.quality or "standard",
                bitrate=args.bitrate,
            )
            print(f"[HOÀN TẤT] Đã xuất video Chibi: {out_mp4}")
            return 0

        from v4.schema_v4 import is_v4_document

        if isinstance(raw_json, dict) and is_v4_document(raw_json):
            from v4.runner import run_v4_pipeline

            rc, _ = run_v4_pipeline(
                args.timeline,
                validate_only=args.validate_only,
                storyboard=args.storyboard,
                preview_seconds=args.preview,
                only_scene=args.only_scene,
                regen=args.regen,
                quality=args.quality,
                bitrate=args.bitrate,
            )
            return rc

    try:
        timeline = load_timeline(args.timeline)
    except (FileNotFoundError, ValueError) as exc:
        print(f"[LỖI] {exc}", file=sys.stderr)
        return 1

    if args.validate_only:
        print(f"[HỢP LỆ] File timeline V3 '{args.timeline.name}' hợp lệ ({len(timeline.scenes)} cảnh).")
        return 0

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

    # Bước 1: Dựng nền vector + anchor (--draft dùng placeholder, mặc định dùng scene_builder V3)
    if args.draft:
        print("[DRAFT] Tạo ảnh nền placeholder...")
        backgrounds: dict[int, scene_builder.SceneBuildResult | Image.Image] = _prepare_draft_backgrounds(timeline)
    else:
        try:
            backgrounds = _prepare_v3_scenes(
                timeline, regen=args.regen, only_scene=args.only_scene
            )
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            print(f"[LỖI NỀN] {exc}", file=sys.stderr)
            return 1

    # Chế độ --storyboard: xuất contact sheet ảnh tĩnh để duyệt nhanh
    if args.storyboard:
        try:
            sb_path = animator.render_storyboard(timeline, backgrounds)
        except ValueError as exc:
            print(f"[LỖI STORYBOARD] {exc}", file=sys.stderr)
            return 1
        print(f"[HOÀN TẤT] Đã xuất storyboard tại: {sb_path}")
        return 0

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
        timeline, backgrounds, preview_seconds=args.preview, draft=args.draft, audio_path=audio_path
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

