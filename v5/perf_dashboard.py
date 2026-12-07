"""Render Dashboard & Performance Modes cho TOOL_VIDEO_2D V5."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any

import psutil

from v5.perf_cache import get_global_cache_stats

PERFORMANCE_MODES: dict[str, dict[str, Any]] = {
    "preview": {"scale_factor": 0.5, "quality": "draft", "label": "Preview (Fast 50% res)"},
    "standard": {"scale_factor": 1.0, "quality": "standard", "label": "Standard (Full HD 30 FPS)"},
    "high": {"scale_factor": 1.0, "quality": "high", "label": "High Quality (Full HD High)"},
}


def _get_vram_mb() -> tuple[float, float]:
    try:
        import torch

        if torch.cuda.is_available():
            cur = torch.cuda.memory_allocated() / (1024.0 * 1024.0)
            peak = torch.cuda.max_memory_allocated() / (1024.0 * 1024.0)
            return cur, peak
    except Exception:
        pass
    return 0.0, 0.0


@dataclass
class RenderDashboard:
    total_frames: int
    encoder_status: str = "h264_nvenc"
    perf_mode: str = "standard"
    frames_done: int = 0
    start_time: float = field(default_factory=time.perf_counter)
    _win_time: float = field(default_factory=time.perf_counter)
    _win_frames: int = 0
    current_fps: float = 0.0
    avg_fps: float = 0.0
    peak_ram_mb: float = 0.0
    peak_vram_mb: float = 0.0
    current_bottleneck: str = "initializing"
    stage_totals_ms: dict[str, float] = field(default_factory=dict)
    _proc: Any = field(default_factory=lambda: psutil.Process(os.getpid()))

    def add_stage_time(self, name: str, ms: float) -> None:
        self.stage_totals_ms[name] = self.stage_totals_ms.get(name, 0.0) + ms

    def step(self, frames: int = 1) -> None:
        self.frames_done += frames
        self._win_frames += frames
        now = time.perf_counter()
        elapsed = max(1e-6, now - self.start_time)
        self.avg_fps = self.frames_done / elapsed
        win_dt = now - self._win_time
        if win_dt >= 0.5:
            self.current_fps = self._win_frames / win_dt
            self._win_time = now
            self._win_frames = 0
            ram_mb = self._proc.memory_info().rss / (1024.0 * 1024.0)
            if ram_mb > self.peak_ram_mb:
                self.peak_ram_mb = ram_mb
            _, vram_peak = _get_vram_mb()
            if vram_peak > self.peak_vram_mb:
                self.peak_vram_mb = vram_peak
            if self.stage_totals_ms:
                self.current_bottleneck = max(self.stage_totals_ms.items(), key=lambda kv: kv[1])[0]

    def snapshot(self) -> dict[str, Any]:
        now = time.perf_counter()
        elapsed = max(1e-6, now - self.start_time)
        avg_fps = self.frames_done / elapsed if self.frames_done > 0 else 0.0
        eta_s = ((self.total_frames - self.frames_done) / avg_fps) if avg_fps > 0.01 else 0.0
        ram_mb = self._proc.memory_info().rss / (1024.0 * 1024.0)
        self.peak_ram_mb = max(self.peak_ram_mb, ram_mb)
        vram_cur, vram_peak = _get_vram_mb()
        self.peak_vram_mb = max(self.peak_vram_mb, vram_peak)
        cstats = get_global_cache_stats()
        return {
            "perf_mode": self.perf_mode,
            "frames_done": self.frames_done,
            "total_frames": self.total_frames,
            "elapsed_s": round(elapsed, 2),
            "current_fps": round(self.current_fps or avg_fps, 2),
            "avg_fps": round(avg_fps, 2),
            "eta_s": round(eta_s, 1),
            "cpu_pct": round(psutil.cpu_percent(interval=None), 1),
            "ram_mb": round(ram_mb, 1),
            "peak_ram_mb": round(self.peak_ram_mb, 1),
            "vram_mb": round(vram_cur, 1),
            "peak_vram_mb": round(self.peak_vram_mb, 1),
            "encoder": self.encoder_status,
            "cache_hit_rate": round(cstats["hit_rate"] * 100.0, 1),
            "bottleneck": self.current_bottleneck,
        }

    def format_line(self) -> str:
        s = self.snapshot()
        return (
            f"[DASHBOARD] {s['frames_done']}/{s['total_frames']} frames | "
            f"FPS={s['current_fps']} (avg {s['avg_fps']}) | ETA={s['eta_s']}s | "
            f"CPU={s['cpu_pct']}% RAM={s['ram_mb']}MB VRAM={s['vram_mb']}MB | "
            f"Cache={s['cache_hit_rate']}% | Enc={s['encoder']} | Top={s['bottleneck']}"
        )

