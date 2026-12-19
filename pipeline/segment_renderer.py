"""Segment Rendering (Tùy chọn) – Render từng segment độc lập thành MP4 không âm thanh & ghép hoàn chỉnh."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from pipeline.models import SegmentStatus, SegmentedProject
from v4.runner import run_v4_pipeline


def render_single_segment(
    project: SegmentedProject,
    segment_id: str,
    *,
    quality: str | None = None,
    force: bool = False,
) -> Path:
    """Render một segment JSON thành MP4 im lặng (không âm thanh) với đúng khung hình segment."""
    seg = project.get_segment(segment_id)
    if not seg.json_path:
        raise FileNotFoundError(f"Segment '{segment_id}' chưa có file JSON.")
    seg_json_path = project.project_dir / seg.json_path
    if not seg_json_path.exists():
        raise FileNotFoundError(f"Không tìm thấy '{seg_json_path}'.")

    renders_dir = project.project_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    target_mp4 = renders_dir / f"{segment_id}.mp4"
    if target_mp4.exists() and not force and seg.status == SegmentStatus.RENDERED.value:
        return target_mp4

    seg_doc = json.loads(seg_json_path.read_text(encoding="utf-8"))
    # Tạo bản JSON cục bộ [0, seg.duration] để v4.runner render đúng thời lượng segment, không chứa audio
    is_local = str(seg_doc.get("time_mode", "global")).strip().lower() == "segment_local"
    local_scenes: list[dict[str, Any]] = []
    for sc in (seg_doc.get("scenes") or []):
        if not isinstance(sc, dict):
            continue
        sc_c = dict(sc)
        if not is_local:
            sc_c["start"] = round(float(sc["start"]) - seg.start, 6)
            sc_c["end"] = round(float(sc["end"]) - seg.start, 6)
        local_scenes.append(sc_c)

    render_doc = {
        "schema_version": seg_doc.get("schema_version", project.schema_version),
        "title": f"{project.project_id}_{segment_id}",
        "resolution": seg_doc.get("resolution", project.resolution),
        "fps": int(seg_doc.get("fps", project.fps)),
        "assets": {**project.shared_assets, **(seg_doc.get("assets") or {})},
        "scenes": local_scenes,
    }
    tmp_json = renders_dir / f"{segment_id}_render_tmp.json"
    tmp_json.write_text(json.dumps(render_doc, indent=2, ensure_ascii=False), encoding="utf-8")

    rc, rep = run_v4_pipeline(tmp_json, quality=quality)
    if rc != 0 or not rep.ok:
        raise RuntimeError(f"Render segment '{segment_id}' thất bại: {rep.summary_text()}")

    import config
    produced = config.OUTPUT_DIR / f"{render_doc['title']}.mp4"
    if produced.exists():
        produced.replace(target_mp4)

    seg.render_path = f"renders/{segment_id}.mp4"
    seg.status = SegmentStatus.RENDERED.value
    project.save()
    return target_mp4


def assemble_rendered_segments(
    project: SegmentedProject,
    *,
    out_mp4: Path | None = None,
    audio_path: str | None = None,
) -> Path:
    """Ghép các segment MP4 im lặng bằng FFmpeg concat (-c copy) và mux audio gốc 1 lần duy nhất."""
    ordered = sorted(project.segments, key=lambda s: s.order)
    part_paths: list[Path] = []
    for seg in ordered:
        p = project.project_dir / seg.render_path if seg.render_path else (project.project_dir / "renders" / f"{seg.segment_id}.mp4")
        if not p.exists():
            raise FileNotFoundError(f"Thiếu file render cho '{seg.segment_id}': {p}")
        part_paths.append(p)

    renders_dir = project.project_dir / "renders"
    concat_txt = renders_dir / "concat_list.txt"
    concat_txt.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in part_paths) + "\n",
        encoding="utf-8",
    )
    import config
    target = out_mp4 or (config.OUTPUT_DIR / f"{project.project_id}_assembled.mp4")
    target.parent.mkdir(parents=True, exist_ok=True)

    silent_mp4 = renders_dir / "_assembled_silent.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(silent_mp4)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    eff_audio = audio_path or project.audio_path
    if eff_audio and Path(eff_audio).exists():
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(silent_mp4), "-i", str(eff_audio), "-c:v", "copy", "-c:a", "aac", "-shortest", str(target)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        silent_mp4.replace(target)
    return target

