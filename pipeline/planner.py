"""Segment Planner – Phân tích Master Timeline và chia thành các phân đoạn thông minh/thủ công."""
from __future__ import annotations

from typing import Any

from pipeline.models import SegmentMetadata, SegmentStatus, TimelineCue, time_to_frame_range


def parse_master_timeline(raw: Any) -> tuple[list[TimelineCue], float]:
    """Chuẩn hóa dữ liệu Master Timeline (timeline.json / cues / segments / SRT-dict) thành danh sách TimelineCue."""
    items: list[dict[str, Any]] = []
    total_dur = 0.0

    if isinstance(raw, list):
        items = [x for x in raw if isinstance(x, dict)]
    elif isinstance(raw, dict):
        if isinstance(raw.get("duration"), (int, float)):
            total_dur = float(raw["duration"])
        elif isinstance(raw.get("total_duration"), (int, float)):
            total_dur = float(raw["total_duration"])
        for key in ("cues", "sentences", "segments", "items", "scenes", "subtitles"):
            val = raw.get(key)
            if isinstance(val, list) and val:
                items = [x for x in val if isinstance(x, dict)]
                break

    cues: list[TimelineCue] = []
    for idx, it in enumerate(items):
        s = float(it.get("start", it.get("start_t", 0.0)))
        e = float(it.get("end", it.get("end_t", s + float(it.get("duration", 1.0)))))
        txt = str(it.get("text") or it.get("narration") or it.get("subtitle") or "").strip()
        words = list(it.get("words") or [])
        if e > s:
            cues.append(TimelineCue(index=idx, start=round(s, 6), end=round(e, 6), text=txt, words=words))

    cues.sort(key=lambda c: (c.start, c.end))
    for i, c in enumerate(cues):
        c.index = i
    if cues:
        total_dur = max(total_dur, cues[-1].end)
    return cues, round(total_dur, 6)


def _build_segment_metadata(
    *,
    order: int,
    start: float,
    end: float,
    fps: int,
    cues: list[TimelineCue],
) -> SegmentMetadata:
    sf, ef = time_to_frame_range(start, end, fps=fps)
    texts = [c.text for c in cues if c.text]
    summary = " ".join(texts)
    if len(summary) > 220:
        summary = summary[:217].rstrip() + "..."
    return SegmentMetadata(
        segment_id=f"part_{order:03d}",
        order=order,
        start=round(float(start), 6),
        end=round(float(end), 6),
        start_frame=sf,
        end_frame=ef,
        cues=cues,
        narration_summary=summary,
        status=SegmentStatus.PENDING.value,
    )


def plan_segments(
    cues: list[TimelineCue],
    *,
    total_duration: float | None = None,
    mode: str = "smart",
    target_duration: float = 120.0,
    min_duration: float = 15.0,
    max_duration: float = 240.0,
    cut_points: list[float] | None = None,
    fps: int = 30,
) -> list[SegmentMetadata]:
    """Chia Master Timeline thành danh sách SegmentMetadata không chồng lấn, giữ nguyên câu thuyết minh."""
    t_end = float(total_duration if total_duration is not None else (cues[-1].end if cues else 0.0))
    if t_end <= 0.0:
        return []

    eff_mode = str(mode or "smart").strip().lower()

    # 1. Chia thủ công theo danh sách mốc cắt cut_points
    if eff_mode == "manual" and cut_points:
        cuts = sorted({round(float(p), 6) for p in cut_points if 0.0 < float(p) < t_end - 1e-6})
        bounds = [0.0] + cuts + [t_end]
        out: list[SegmentMetadata] = []
        for idx in range(len(bounds) - 1):
            s_t, e_t = bounds[idx], bounds[idx + 1]
            seg_cues = [c for c in cues if c.end > s_t + 1e-6 and c.start < e_t - 1e-6]
            out.append(_build_segment_metadata(order=idx + 1, start=s_t, end=e_t, fps=fps, cues=seg_cues))
        return out

    # 2. Nếu không có cues (chỉ có tổng thời lượng), chia đều theo target_duration
    target = max(10.0, float(target_duration))
    if not cues:
        bounds = [0.0]
        cur = target
        while cur < t_end - 1e-3:
            bounds.append(round(cur, 6))
            cur += target
        bounds.append(t_end)
        return [
            _build_segment_metadata(order=i + 1, start=bounds[i], end=bounds[i + 1], fps=fps, cues=[])
            for i in range(len(bounds) - 1)
        ]

    # 3. Chia cố định theo khoảng target nhưng vẫn gán đúng cues (fixed_duration) hoặc chia thông minh (smart)
    if eff_mode == "fixed":
        bounds = [0.0]
        cur = target
        while cur < t_end - 1e-3:
            bounds.append(round(cur, 6))
            cur += target
        bounds.append(t_end)
        out = []
        for i in range(len(bounds) - 1):
            s_t, e_t = bounds[i], bounds[i + 1]
            seg_cues = [c for c in cues if (0.5 * (c.start + c.end)) >= s_t and (0.5 * (c.start + c.end)) < e_t]
            out.append(_build_segment_metadata(order=i + 1, start=s_t, end=e_t, fps=fps, cues=seg_cues))
        return out

    # 4. Smart Segmentation: luôn cắt tại ranh giới kết thúc câu / khoảng nghỉ tự nhiên, không cắt ngang câu
    segments: list[SegmentMetadata] = []
    seg_start = 0.0
    bucket: list[TimelineCue] = []
    lo_dur = max(5.0, float(min_duration))
    hi_dur = max(target, float(max_duration))

    for i, cue in enumerate(cues):
        bucket.append(cue)
        is_last = (i == len(cues) - 1)
        if is_last:
            segments.append(_build_segment_metadata(
                order=len(segments) + 1,
                start=seg_start,
                end=t_end,
                fps=fps,
                cues=bucket,
            ))
            break

        next_cue = cues[i + 1]
        cur_dur = cue.end - seg_start
        next_dur = next_cue.end - seg_start
        gap = max(0.0, next_cue.start - cue.end)
        ends_sentence = cue.text.endswith((".", "!", "?", "…")) if cue.text else True

        should_cut = False
        if cur_dur >= hi_dur:
            should_cut = True
        elif cur_dur >= lo_dur:
            # Ưu tiên cắt khi đã đạt gần target và kết thúc câu hoặc có khoảng nghỉ tự nhiên
            if next_dur > target and (ends_sentence or gap >= 0.30):
                should_cut = True
            elif abs(cur_dur - target) <= abs(next_dur - target) and cur_dur >= target * 0.72 and ends_sentence:
                should_cut = True
            elif gap >= 0.85 and cur_dur >= target * 0.60:
                should_cut = True

        if should_cut:
            # Điểm cắt nằm chính xác giữa khoảng nghỉ (hoặc ngay tại cue.end nếu sát nhau) để không tạo khoảng trống/chồng lấn
            cut_t = round(cue.end + gap * 0.5, 6) if gap > 1e-4 else round(cue.end, 6)
            segments.append(_build_segment_metadata(
                order=len(segments) + 1,
                start=seg_start,
                end=cut_t,
                fps=fps,
                cues=bucket,
            ))
            seg_start = cut_t
            bucket = []

    return segments

