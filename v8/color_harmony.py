"""V8.2 Color Harmony Presets & WCAG Contrast Helpers."""
from __future__ import annotations

from typing import Any

COLOR_HARMONY_PRESETS: dict[str, dict[str, str]] = {
    "warm_interior": {"bg": "#fdf6ec", "surface": "#f5e6d3", "primary": "#c2410c", "text": "#1f2937", "muted": "#6b7280", "accent": "#f59e0b"},
    "cool_interior": {"bg": "#eef4fa", "surface": "#dbe7f3", "primary": "#1d4ed8", "text": "#0f172a", "muted": "#475569", "accent": "#0284c7"},
    "bright_daylight": {"bg": "#f0f9ff", "surface": "#ffffff", "primary": "#0ea5e9", "text": "#0f172a", "muted": "#475569", "accent": "#f59e0b"},
    "soft_pastel": {"bg": "#faf5ff", "surface": "#ffffff", "primary": "#9333ea", "text": "#1e1b4b", "muted": "#6b7280", "accent": "#ec4899"},
    "clean_educational": {"bg": "#f8fafc", "surface": "#ffffff", "primary": "#2563eb", "text": "#0f172a", "muted": "#475569", "accent": "#10b981"},
    "dark_dramatic": {"bg": "#0f172a", "surface": "#1e293b", "primary": "#38bdf8", "text": "#f8fafc", "muted": "#94a3b8", "accent": "#f43f5e"},
    "natural_outdoor": {"bg": "#ecfdf5", "surface": "#ffffff", "primary": "#15803d", "text": "#14532d", "muted": "#4d7c0f", "accent": "#eab308"},
    "sunset": {"bg": "#fff7ed", "surface": "#ffedd5", "primary": "#ea580c", "text": "#431407", "muted": "#9a3412", "accent": "#db2777"},
    "night": {"bg": "#0b132b", "surface": "#1c2541", "primary": "#5bc0be", "text": "#f1f5f9", "muted": "#94a3b8", "accent": "#f59e0b"},
    "high_contrast_infographic": {"bg": "#111827", "surface": "#1f2937", "primary": "#fbbf24", "text": "#ffffff", "muted": "#d1d5db", "accent": "#34d399"},
    "retro": {"bg": "#fef3c7", "surface": "#fde68a", "primary": "#b45309", "text": "#292524", "muted": "#78716c", "accent": "#dc2626"},
    "minimal_editorial": {"bg": "#f5f5f4", "surface": "#ffffff", "primary": "#1c1917", "text": "#1c1917", "muted": "#78716c", "accent": "#2563eb"},
}


def parse_hex_rgb(val: Any, fallback: tuple[int, int, int] = (255, 255, 255)) -> tuple[int, int, int]:
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        return (int(val[0]) & 255, int(val[1]) & 255, int(val[2]) & 255)
    if isinstance(val, str):
        s = val.strip()
        if s.startswith("#") and len(s) in (7, 9):
            try:
                return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))
            except ValueError:
                pass
    return fallback


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def _lin(c: int) -> float:
        x = c / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(rgb1: tuple[int, int, int], rgb2: tuple[int, int, int]) -> float:
    l1 = relative_luminance(rgb1)
    l2 = relative_luminance(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def pick_readable_text_color(bg_rgb: tuple[int, int, int]) -> str:
    return "#0f172a" if relative_luminance(bg_rgb) > 0.35 else "#f8fafc"

