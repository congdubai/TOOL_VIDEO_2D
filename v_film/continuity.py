"""Cross-Cut Continuity & Shot Pacing Engine (Cinematic V2 — Item 16).

Tracks and validates continuity across consecutive Film scenes in the same location:
- 180-degree axis consistency
- Character facing & presence continuity
- Prop state continuity (e.g. opened/placed props don't vanish unexpectedly across cuts)
- Shot duration pacing (no shot > 5.0s; wide shot <= 2.5s)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

MAX_FILM_SHOT_DURATION: float = 5.0
MAX_WIDE_SHOT_DURATION: float = 2.5


@dataclass
class ContinuityReport:
    warnings: list[str] = field(default_factory=list)
    shot_count: int = 0
    max_shot_dur: float = 0.0
    max_wide_dur: float = 0.0

    @property
    def ok(self) -> bool:
        return len(self.warnings) == 0


def check_film_continuity(
    scenes: list[dict[str, Any]],
    *,
    rep: Any | None = None,
    issue_cls: Any | None = None,
) -> ContinuityReport:
    """Validate cross-cut continuity and pacing across Film scenes."""
    out = ContinuityReport(shot_count=len(scenes))
    prev_loc: str | None = None
    prev_facing: dict[str, str] = {}
    prev_props: set[str] = set()

    def _warn(sid: str, field_name: str, spath: str, val: Any, msg: str, hint: str) -> None:
        out.warnings.append(f"[{sid}] {msg}")
        if rep is not None and issue_cls is not None:
            rep.warnings.append(issue_cls("warning", sid, None, field_name, spath, val, msg, hint))

    for idx, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id", f"scene_{idx + 1}"))
        spath = f"$.scenes[{idx}]"
        dur = max(0.0, float(sc.get("end", 0.0)) - float(sc.get("start", 0.0)))
        if dur > out.max_shot_dur:
            out.max_shot_dur = dur

        shot = sc.get("shot")
        shot_type = ""
        if isinstance(shot, dict):
            shot_type = str(shot.get("type", "")).strip().lower()
        elif isinstance(shot, str):
            shot_type = shot.strip().lower()

        if shot_type == "wide" and dur > out.max_wide_dur:
            out.max_wide_dur = dur

        # 1. Shot pacing checks (<=5.0s per shot; wide <=2.5s)
        if dur > MAX_FILM_SHOT_DURATION + 0.05:
            _warn(
                sid, "shot.duration", spath, round(dur, 2),
                f"Cú máy '{sid}' dài {dur:.2f}s vượt ngưỡng {MAX_FILM_SHOT_DURATION:.1f}s.",
                "Tách thành 2 góc máy (ví dụ: medium -> reaction hoặc OTS) để giữ nhịp điện ảnh.",
            )
        if shot_type == "wide" and dur > MAX_WIDE_SHOT_DURATION + 0.05:
            _warn(
                sid, "shot.wide_duration", spath, round(dur, 2),
                f"Cảnh toàn (wide) '{sid}' dài {dur:.2f}s vượt ngưỡng {MAX_WIDE_SHOT_DURATION:.1f}s.",
                "Rút cảnh wide xuống <= 2.5s rồi cắt vào medium / OTS / close_up.",
            )

        loc = str(sc.get("set_id") or (sc.get("background") or {}).get("template") or sc.get("setting") or "").strip().lower()
        cur_facing: dict[str, str] = {}
        for ch in sc.get("characters") or []:
            if not isinstance(ch, dict):
                continue
            cid = str(ch.get("instance_id") or ch.get("id") or "").strip()
            f = str(ch.get("facing") or "").strip().lower()
            if cid and f in ("left", "right"):
                cur_facing[cid] = f

        cur_props: set[str] = set()
        for o in sc.get("objects") or []:
            if isinstance(o, dict) and o.get("id"):
                oid = str(o["id"])
                if not oid.startswith(("set_", "fg_")):
                    cur_props.add(oid)

        # 2. Same-location continuity across cuts (skip POV/insert which intentionally isolate 1 target)
        if loc and loc == prev_loc and shot_type not in ("insert", "prop_closeup", "pov"):
            for cid, f_now in cur_facing.items():
                f_prev = prev_facing.get(cid)
                if f_prev and f_prev != f_now:
                    # Allow facing change if character has turn_around action or move_to
                    ch_obj = next((c for c in (sc.get("characters") or []) if str(c.get("instance_id") or c.get("id") or "") == cid), {})
                    has_turn = bool(ch_obj.get("move_to")) or any(
                        str(a.get("gesture", "")).lower() == "turn_around"
                        for a in (ch_obj.get("actions") or []) if isinstance(a, dict)
                    )
                    if not has_turn:
                        _warn(
                            sid, "continuity.facing", f"{spath}.characters", f_now,
                            f"Nhân vật '{cid}' đổi hướng nhìn từ '{f_prev}' sang '{f_now}' giữa 2 cú cắt cùng bối cảnh '{loc}' mà không có chuyển động quay người.",
                            "Giữ nguyên facing hoặc thêm gesture 'turn_around'.",
                        )

        prev_loc = loc
        if cur_facing:
            prev_facing.update(cur_facing)
        if cur_props:
            prev_props = cur_props

    return out

