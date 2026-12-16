"""V9.6 Action Phase System (Anticipation -> Action -> Contact -> Hold -> Recovery)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from v4.animation import apply_easing

ACTION_PHASES: tuple[str, ...] = (
    "anticipation",
    "action",
    "contact",
    "hold",
    "recovery",
)


@dataclass(frozen=True)
class ActionPhaseSpec:
    phase: str
    start_t: float
    end_t: float
    pose: str
    easing: str = "ease_in_out"
    hand_gesture: str | None = None
    focus_target: Any = None


@dataclass(frozen=True)
class ActionPhaseState:
    phase: str
    progress: float
    pose: str
    hand_gesture: str | None
    focus_target: Any


def evaluate_action_phase(
    phases: list[ActionPhaseSpec] | tuple[ActionPhaseSpec, ...],
    local_t: float,
) -> ActionPhaseState | None:
    """Đánh giá pha hành động hiện tại (không dùng dao động sin làm rung toàn thân)."""
    if not phases:
        return None
    t = float(local_t)
    ordered = sorted(phases, key=lambda p: p.start_t)
    if t <= ordered[0].start_t:
        p0 = ordered[0]
        return ActionPhaseState(p0.phase, 0.0, p0.pose, p0.hand_gesture, p0.focus_target)
    for sp in ordered:
        if sp.start_t <= t <= sp.end_t:
            span = max(1e-4, sp.end_t - sp.start_t)
            u = apply_easing((t - sp.start_t) / span, sp.easing)
            return ActionPhaseState(sp.phase, u, sp.pose, sp.hand_gesture, sp.focus_target)
    last = ordered[-1]
    return ActionPhaseState(last.phase, 1.0, last.pose, last.hand_gesture, last.focus_target)

