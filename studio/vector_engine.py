"""VectorEngine: Adapter bọc nguyên vẹn pipeline Vector V3 & V4/V5 vào Multi-Engine Interface."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np
from PIL import Image

import animator
import config
import renderer
import scene_builder
from timeline import TimelineConfig
from v4.runner import _build_v4_backgrounds, generate_v4_frames, render_v4_storyboard
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import is_v4_document, validate_v4_document
from voice_provider import get_voice_provider

from studio.engine_base import AnimationEngine, StudioValidationIssue, StudioValidationReport, register_engine


class VectorEngine(AnimationEngine):
    """Bảo toàn 100% hành vi Vector Animation V3/V4/V5 hiện có."""

    engine_id = "vector"
    display_name = "Vector Animation"
    description = "Video giải thích kiến thức, giáo dục, khoa học, lịch sử bằng vector code & SVG."
    supported_schema_versions = ("3.0", "4.0", "5.0")

    def __init__(self) -> None:
        self._project: dict[str, Any] = {}
        self._base_dir: Path | None = None
        self._is_v4: bool = False
        self._v3_tl: TimelineConfig | None = None
        self._bg_map: dict[int, Any] = {}
        self._rng = np.random.default_rng(config.DEFAULT_SEED)
        self._current_time: float = 0.0

    def initialize(self, **kwargs: Any) -> None:
        del kwargs

    def load_project(self, project_data: dict[str, Any], base_dir: Path | None = None) -> None:
        self._project = project_data
        self._base_dir = base_dir
        self._is_v4 = is_v4_document(project_data)
        self._bg_map = {}
        self._rng = np.random.default_rng(int(project_data.get("seed", config.DEFAULT_SEED)))
        if not self._is_v4:
            self._v3_tl = TimelineConfig.model_validate(project_data)
        else:
            self._v3_tl = None

    def load_assets(self, asset_manager: Any | None = None) -> None:
        del asset_manager
        if not self._project:
            return
        w, h = self._resolution()
        if self._is_v4:
            self._bg_map = _build_v4_backgrounds(self._project, w, h)
        elif self._v3_tl is not None:
            for idx, sc in enumerate(self._v3_tl.scenes):
                bg = sc.background
                assert bg is not None
                self._bg_map[idx] = scene_builder.build_scene(
                    template=bg.template,
                    width=w,
                    height=h,
                    palette=bg.palette,
                    time_of_day=bg.time_of_day,
                    weather=bg.weather,
                    mood=bg.mood,
                    props=bg.props,
                    seed=bg.seed,
                )

    def validate(self, project_data: dict[str, Any], asset_manager: Any | None = None) -> StudioValidationReport:
        del asset_manager
        sv = str(project_data.get("schema_version", "4.0" if is_v4_document(project_data) else "3.0"))
        rep = StudioValidationReport(engine="vector", schema_version=sv)
        if is_v4_document(project_data):
            v4_rep = validate_v4_document(project_data)
            for iss in (*v4_rep.errors, *v4_rep.warnings):
                rep.issues.append(
                    StudioValidationIssue(
                        level=iss.level,
                        scene_id=iss.scene_id,
                        object_id=iss.object_id,
                        field=iss.field,
                        json_path=iss.json_path,
                        value=iss.value,
                        reason=iss.reason,
                        fix=iss.fix,
                    )
                )
        else:
            try:
                TimelineConfig.model_validate(project_data)
            except Exception as exc:  # noqa: BLE001
                rep.issues.append(
                    StudioValidationIssue(
                        level="error",
                        field="timeline",
                        json_path="$",
                        reason=str(exc),
                        fix="Kiểm tra lại cấu trúc JSON Vector V3.",
                    )
                )
        return rep

    def _resolution(self) -> tuple[int, int]:
        res_str = str(self._project.get("resolution", config.DEFAULT_RESOLUTION))
        parts = res_str.lower().split("x")
        return int(parts[0]), int(parts[1])

    def prepare_scene(self, scene_index: int) -> None:
        if not self._bg_map:
            self.load_assets()
        del scene_index

    def render_frame(self, time_sec: float, width: int | None = None, height: int | None = None) -> np.ndarray:
        self._current_time = max(0.0, float(time_sec))
        if not self._bg_map:
            self.load_assets()
        w, h = width or self._resolution()[0], height or self._resolution()[1]

        if self._is_v4:
            scenes = self._project.get("scenes", [])
            if not scenes:
                return np.zeros((h, w, 3), dtype=np.uint8)
            idx = len(scenes) - 1
            for i, sc in enumerate(scenes):
                if float(sc.get("start", 0.0)) <= self._current_time <= float(sc.get("end", 0.0)):
                    idx = i
                    break
            sc = scenes[idx]
            s_start = float(sc.get("start", 0.0))
            s_end = float(sc.get("end", s_start + 1.0))
            dur = max(1e-4, s_end - s_start)
            local_t = max(0.0, min(dur, self._current_time - s_start))
            u = local_t / dur
            return render_v4_scene_frame(self._project, sc, self._bg_map.get(idx), w, h, local_t, self._current_time, u, self._rng)

        assert self._v3_tl is not None
        scenes = self._v3_tl.scenes
        idx = len(scenes) - 1
        for i, sc in enumerate(scenes):
            if sc.start <= self._current_time <= sc.end:
                idx = i
                break
        sc = scenes[idx]
        dur = max(1e-4, sc.end - sc.start)
        local_t = max(0.0, min(dur, self._current_time - sc.start))
        u = local_t / dur
        res = self._bg_map[idx]
        mid_base = animator._compose_mid_base(res)
        small = np.asarray(mid_base.resize((64, 36)), dtype=np.float32)
        avg_rgb = (float(small[:, :, 0].mean()), float(small[:, :, 1].mean()), float(small[:, :, 2].mean()))
        return animator._render_scene_frame(res, mid_base, avg_rgb, sc, idx, local_t, u, w, h, self._rng)

    def seek(self, time_sec: float) -> np.ndarray:
        return self.render_frame(time_sec)

    def preview(self, scene_index: int = 0, time_sec: float | None = None, width: int = 1280, height: int = 720) -> Path:
        if self._is_v4:
            if time_sec is None:
                return render_v4_storyboard(self._project)
            frame = self.render_frame(time_sec, width=width, height=height)
            out_path = config.OUTPUT_DIR / "ui_scene_preview.png"
            Image.fromarray(frame, mode="RGB").save(out_path, format="PNG")
            return out_path

        if time_sec is None and self._v3_tl is not None:
            if not self._bg_map:
                self.load_assets()
            return animator.render_storyboard(self._v3_tl, self._bg_map)
        frame = self.render_frame(time_sec or 0.0, width=width, height=height)
        out_path = config.OUTPUT_DIR / "ui_scene_preview.png"
        Image.fromarray(frame, mode="RGB").save(out_path, format="PNG")
        return out_path

    def export(
        self,
        out_path: Path | None = None,
        *,
        fps: int | None = None,
        width: int | None = None,
        height: int | None = None,
        preview_seconds: float | None = None,
        quality: str = "standard",
        bitrate: str | None = None,
        progress_cb: Callable[[int, int], None] | None = None,
    ) -> Path:
        del out_path, width, height
        if self._is_v4:
            doc = dict(self._project)
            if fps:
                doc["fps"] = int(fps)
            tl_proxy, frames_iter, total_frames = generate_v4_frames(doc, preview_seconds=preview_seconds)

            def _tracked():
                c = 0
                for s_idx, fr in frames_iter:
                    c += 1
                    if progress_cb:
                        progress_cb(c, total_frames)
                    yield s_idx, fr

            raw_audio = doc.get("audio")
            v4_audio = None
            if raw_audio:
                ap = Path(str(raw_audio))
                v4_audio = str(ap if ap.is_absolute() else ((self._base_dir or config.BASE_DIR) / ap).resolve())
            sfx_events: list[dict[str, Any]] = []
            for sc in doc.get("scenes", []):
                s_start = float(sc.get("start", 0.0))
                for ae in sc.get("audio_effects", []) or []:
                    if isinstance(ae, dict):
                        sfx_events.append({**ae, "start_t": s_start + float(ae.get("start_t", ae.get("t", 0.0)))})
                tr = sc.get("transition")
                if isinstance(tr, dict) and tr.get("sfx"):
                    sfx_events.append({"sfx": tr["sfx"], "start_t": s_start, "volume": float(tr.get("sfx_volume", 0.5))})
                if sc.get("animation_cues"):
                    from v8.cues import compile_scene_cues
                    compiled_cues, _ = compile_scene_cues(sc, doc.get("timeline_data") or doc.get("_timeline_data"))
                    for cc in compiled_cues:
                        if cc.get("sfx"):
                            sfx_events.append({"sfx": cc["sfx"], "start_t": s_start + float(cc["start_t"]), "volume": float(cc.get("sfx_volume", 0.55))})
            if sfx_events:
                from v8.sfx_engine import render_scene_sfx_track
                tot_dur = float(doc["scenes"][-1].get("end", 1.0)) if doc.get("scenes") else 1.0
                sfx_wav = config.OUTPUT_DIR / "sfx.wav"
                mixed_wav = config.OUTPUT_DIR / "mixed_narration_sfx.wav"
                render_scene_sfx_track(
                    sfx_events, tot_dur, sfx_wav,
                    narration_wav=Path(v4_audio) if v4_audio else None,
                    mixed_out_wav=mixed_wav if v4_audio else None,
                )
                v4_audio = str(mixed_wav if v4_audio else sfx_wav)
            return renderer.render_video(
                timeline=tl_proxy,
                frames=_tracked(),
                total_frames=total_frames,
                audio_path=v4_audio,
                quality=quality,
                bitrate=bitrate,
            )

        assert self._v3_tl is not None
        if not self._bg_map:
            self.load_assets()
        vp = get_voice_provider(self._v3_tl, base_dir=self._base_dir or config.BASE_DIR)
        audio_path = vp.get_audio(self._v3_tl)
        total_frames = animator.count_total_frames(self._v3_tl, preview_seconds=preview_seconds)
        frames_iter = animator.generate_frames(self._v3_tl, self._bg_map, preview_seconds=preview_seconds, audio_path=audio_path)

        def _tracked_v3():
            c = 0
            for s_idx, fr in frames_iter:
                c += 1
                if progress_cb:
                    progress_cb(c, total_frames)
                yield s_idx, fr

        return renderer.render_video(
            timeline=self._v3_tl,
            frames=_tracked_v3(),
            total_frames=total_frames,
            audio_path=audio_path,
            quality=quality,
            bitrate=bitrate,
        )

    def dispose(self) -> None:
        self._bg_map.clear()


register_engine(
    "vector",
    VectorEngine,
    display_name="Vector Animation",
    description="Video giải thích kiến thức, giáo dục, khoa học bằng Vector & SVG.",
    status="active",
)

