"""Continuous Action Chain Engine (Cinematic V2 — Item 14).

Compiles high-level storytelling sequences (`action_chains[]`) such as:
  notice contract -> react (surprised) -> pick_up (<10px IK grasp) ->
  open_and_read (two-handed hold + open prop state) -> react (confident) -> try_power
into synchronized character `actions[]` and `interactions[]` with zero 1-frame pops.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

SUPPORTED_CHAIN_BEATS: tuple[str, ...] = (
    "notice",
    "react",
    "pick_up",
    "open_and_read",
    "place_down",
    "try_power",
)


def expand_film_action_chains(scene: dict[str, Any]) -> dict[str, Any]:
    """Expand scene['action_chains'] into character actions[] and scene interactions[].

    Non-destructive: returns a new dict if action_chains are present, otherwise returns `scene`.
    """
    chains = scene.get("action_chains")
    if not isinstance(chains, list) or not chains:
        return scene

    out = deepcopy(scene)
    chars = out.get("characters")
    if not isinstance(chars, list):
        chars = []
        out["characters"] = chars
    interactions = out.get("interactions")
    if not isinstance(interactions, list):
        interactions = []
        out["interactions"] = interactions

    char_by_id: dict[str, dict[str, Any]] = {}
    for ch in chars:
        if isinstance(ch, dict):
            k = str(ch.get("instance_id") or ch.get("id") or "").strip()
            if k:
                char_by_id[k] = ch

    for chain in chains:
        if not isinstance(chain, dict):
            continue
        cid = str(chain.get("character") or "main_character").strip()
        ch = char_by_id.get(cid)
        if ch is None:
            continue
        ch_actions = ch.setdefault("actions", [])
        oid = str(chain.get("object") or "").strip()
        tid = str(chain.get("table") or "set_desk").strip()
        open_kind = str(chain.get("open_prop_kind") or "vector_contract_open").strip()

        cur_t = float(chain.get("t", chain.get("start", 0.0)))
        steps = chain.get("steps")
        if not isinstance(steps, list):
            continue

        for step in steps:
            if not isinstance(step, dict):
                continue
            beat = str(step.get("beat") or step.get("type") or "").strip().lower()
            st = float(step.get("t", cur_t))
            dur = max(0.35, float(step.get("duration", 1.0)))
            expr = step.get("expression")
            step_oid = str(step.get("object") or oid).strip()
            step_tid = str(step.get("table") or tid).strip()

            if beat == "notice":
                ch_actions.append({
                    "t": st,
                    "duration": dur,
                    "gesture": "look_down",
                    "expression": str(expr or "curious"),
                })
            elif beat == "react":
                act_d: dict[str, Any] = {
                    "t": st,
                    "duration": dur,
                    "expression": str(expr or "surprised"),
                }
                if step.get("gesture"):
                    act_d["gesture"] = str(step["gesture"])
                else:
                    act_d["gesture"] = "lean_in" if str(expr or "") in ("surprised", "curious") else "sigh"
                ch_actions.append(act_d)
            elif beat == "pick_up":
                ch_actions.append({
                    "t": st,
                    "duration": dur,
                    "gesture": "lean_in",
                    "expression": str(expr or "curious"),
                })
                interactions.append({
                    "type": "pick_up_from_table",
                    "character": cid,
                    "object": step_oid,
                    "table": step_tid,
                    "t": st,
                    "duration": dur,
                    "both_hands": bool(step.get("both_hands", True)),
                })
            elif beat == "open_and_read":
                ch_actions.append({
                    "t": st,
                    "duration": dur,
                    "gesture": "look_down",
                    "expression": str(expr or "curious"),
                })
                interactions.append({
                    "type": "read_object",
                    "character": cid,
                    "object": step_oid,
                    "t": st,
                    "duration": dur,
                    "open_prop_kind": str(step.get("open_prop_kind") or open_kind),
                })
            elif beat == "place_down":
                interactions.append({
                    "type": "place_on_table",
                    "character": cid,
                    "object": step_oid,
                    "table": step_tid,
                    "t": st,
                    "duration": dur,
                })
                if expr:
                    ch_actions.append({"t": st, "duration": dur, "expression": str(expr)})
            elif beat == "try_power":
                ch_actions.append({
                    "t": st,
                    "duration": dur,
                    "expression": str(expr or "confident"),
                })
                interactions.append({
                    "type": "try_power",
                    "character": cid,
                    "t": st,
                    "duration": dur,
                })

            cur_t = st + dur

    return out
