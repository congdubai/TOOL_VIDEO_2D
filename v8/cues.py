"""V8 Narration-Synchronized Animation Cues: timestamp, ratio, sentence_id, or verified word cue."""
from __future__ import annotations

from typing import Any


def resolve_cue_time(
    cue: dict[str, Any],
    scene_start: float,
    scene_dur: float,
    timeline_data: dict[str, Any] | None = None,
) -> tuple[float | None, str | None]:
    """Trả về (local_t_in_scene, warning_or_none). Không đoán timestamp cấp từ nếu chưa có."""
    at = cue.get("at")
    if isinstance(at, (int, float)):
        return max(0.0, min(scene_dur, float(at))), None
    if not isinstance(at, dict):
        if "start_t" in cue:
            return max(0.0, min(scene_dur, float(cue["start_t"]))), None
        return 0.0, None

    if "seconds" in at or "t" in at:
        t_val = float(at.get("seconds", at.get("t", 0.0)))
        return max(0.0, min(scene_dur, t_val)), None

    if "scene_ratio" in at:
        r = max(0.0, min(1.0, float(at["scene_ratio"])))
        return r * scene_dur, None

    segs = (timeline_data or {}).get("segments", [])
    if "sentence_id" in at:
        sid = str(at["sentence_id"])
        for seg in segs:
            if str(seg.get("id", "")) == sid:
                g_t = float(seg.get("start", 0.0))
                return max(0.0, min(scene_dur, g_t - scene_start)), None
        return None, f"Không tìm thấy sentence_id '{sid}' trong timeline."

    if "word" in at:
        word = str(at["word"]).strip().lower()
        occ = max(1, int(at.get("occurrence", 1)))
        seen = 0
        for seg in segs:
            words = seg.get("words") or []
            for w in words:
                if str(w.get("word", "")).strip().lower().strip(".,!?;:") == word:
                    seen += 1
                    if seen == occ:
                        g_t = float(w.get("start", seg.get("start", 0.0)))
                        return max(0.0, min(scene_dur, g_t - scene_start)), None
        # Fallback trung thực: nếu có câu chứa từ nhưng chưa có word timestamps -> báo rõ
        for seg in segs:
            txt = str(seg.get("text", "")).lower()
            if word in txt:
                g_t = float(seg.get("start", 0.0))
                return max(0.0, min(scene_dur, g_t - scene_start)), (
                    f"Timeline chỉ có timestamp cấp câu cho từ '{word}'; đã neo về đầu câu '{seg.get('id')}'."
                )
        return None, f"Không tìm thấy word cue '{word}' (occurrence={occ}) trong timeline."

    return 0.0, None


def compile_scene_cues(
    scene: dict[str, Any],
    timeline_data: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Biên dịch animation_cues[] thành motion_graphics[] & audio_effects[] có start_t chính xác."""
    cues = scene.get("animation_cues") or []
    if not cues:
        return [], []
    s_start = float(scene.get("start", 0.0))
    s_dur = max(0.01, float(scene.get("end", 1.0)) - s_start)
    mg_out: list[dict[str, Any]] = []
    warnings: list[str] = []

    for cue in cues:
        if not isinstance(cue, dict):
            continue
        t_local, warn = resolve_cue_time(cue, s_start, s_dur, timeline_data)
        if warn:
            warnings.append(warn)
        if t_local is None:
            continue
        dur = float(cue.get("duration", 1.2))
        mg_out.append({
            **cue,
            "start_t": t_local,
            "end_t": min(s_dur, t_local + max(0.15, dur)),
        })
    return mg_out, warnings

