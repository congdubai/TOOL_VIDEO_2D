"""Challenge Scene Frame Renderer ('style': 'challenge')."""

from __future__ import annotations

import math
from typing import Any

from PIL import Image

from v_challenge.backgrounds import render_challenge_background
from v_challenge.chibi_crowd import draw_chibi_crowd, render_chibi_sprite
from v_challenge.components import render_challenge_components
from v_challenge.environments_v4 import SUPPORTED_V4_ENVIRONMENTS, render_v4_environment_frame
from v_challenge.island_3d import render_island_3d_frame


def render_challenge_scene_frame(
    v4_doc: dict[str, Any],
    scene: dict[str, Any],
    out_w: int,
    out_h: int,
    local_t: float,
    global_t: float,
    u: float,
) -> Image.Image:
    """Render 1 RGBA frame for a Challenge-style scene (background + 100+ chibi crowd + hero chibis + components)."""
    del v4_doc, global_t, u
    scene_dur = max(0.01, float(scene.get("end", 1.0)) - float(scene.get("start", 0.0)))
    setting = str(scene.get("setting") or (scene.get("background") or {}).get("template") or "beach").strip().lower()
    bg_cfg = scene.get("background") if isinstance(scene.get("background"), dict) else {}

    if setting in SUPPORTED_V4_ENVIRONMENTS:
        canvas = render_v4_environment_frame(setting, scene, local_t, scene_dur, out_w, out_h)
        comps = list(scene.get("components") or [])
        if comps:
            comp_layer = render_challenge_components(comps, out_w, out_h, local_t, scene_dur)
            if comp_layer is not None:
                canvas.alpha_composite(comp_layer)
        return canvas

    use_3d = setting == "island_3d" or str(scene.get("space", "2d")).strip().lower() == "3d"

    if use_3d:
        canvas = render_island_3d_frame(scene, local_t, scene_dur, out_w, out_h)
        comps = list(scene.get("components") or [])
        if comps:
            comp_layer = render_challenge_components(comps, out_w, out_h, local_t, scene_dur)
            if comp_layer is not None:
                canvas.alpha_composite(comp_layer)
        return canvas

    canvas = render_challenge_background(setting, out_w, out_h, local_t, cfg=bg_cfg)

    # 1. Optional 100+ Chibi crowd
    crowd = scene.get("crowd")
    if isinstance(crowd, dict):
        draw_chibi_crowd(canvas, crowd, out_w, out_h, local_t)

    # 2. Individual foreground Chibi characters
    chibis = list(scene.get("chibis") or [])
    if not chibis and isinstance(scene.get("characters"), list):
        chibis = [c for c in scene["characters"] if isinstance(c, dict)]

    # Sort back-to-front by Y
    placed: list[tuple[float, dict[str, Any]]] = []
    for ch in chibis:
        pos = ch.get("position") or [ch.get("x", 0.5), ch.get("y", 0.80)]
        placed.append((float(pos[1]), ch))
    placed.sort(key=lambda it: it[0])

    for _y, ch in placed:
        pos = ch.get("position") or [ch.get("x", 0.5), ch.get("y", 0.80)]
        x0 = float(pos[0])
        y0 = float(pos[1])
        mt = ch.get("move_to")
        if isinstance(mt, (list, tuple)) and len(mt) >= 2:
            mdur = max(0.01, float(ch.get("move_duration", scene_dur)))
            mu = max(0.0, min(1.0, local_t / mdur))
            x0 = x0 + (float(mt[0]) - x0) * mu
            y0 = y0 + (float(mt[1]) - y0) * mu
        px = x0 * out_w
        py = y0 * out_h
        sc_c = float(ch.get("scale", 1.0))
        sp_sz = int(round(220.0 * sc_c * (out_h / 1080.0)))
        pose = str(ch.get("pose", "idle")).lower()
        bob = abs(math.sin(local_t * 6.0)) * 7.0 * (out_h / 1080.0) if pose in ("cheer", "run", "walk", "celebrate", "panic") else 0.0
        spr = render_chibi_sprite(
            hair_style=str(ch.get("hair_style", "spiky")),
            hair_color=str(ch.get("hair_color", "#262322")),
            skin_color=str(ch.get("skin_color", "#ffffff" if ch.get("id") == "main_character" else "#ffe0c4")),
            shirt_color=str(ch.get("shirt_color", "#f4b400" if ch.get("id") == "main_character" else "#38bdf8")),
            pants_color=str(ch.get("pants_color", "#1e293b")),
            expression=str(ch.get("expression", "happy")),
            glasses=ch.get("glasses", False),
            pose=pose,
            facing=str(ch.get("facing", "front")),
            outfit=str(ch.get("outfit", "tshirt")),
            accessory=str(ch.get("accessory", "none")),
            face_style=str(ch.get("face_style", "story_hero" if ch.get("id") == "main_character" else "chibi")),
            size_px=sp_sz,
        )
        canvas.alpha_composite(spr, dest=(int(round(px - spr.width * 0.5)), int(round(py - spr.height * 0.94 - bob))))

    # 3. Challenge components (day_counter, vs_screen, leaderboard, big_title, word_pop, question_card, stat_board)
    comps = list(scene.get("components") or [])
    if comps:
        comp_layer = render_challenge_components(comps, out_w, out_h, local_t, scene_dur)
        if comp_layer is not None:
            canvas.alpha_composite(comp_layer)

    return canvas

