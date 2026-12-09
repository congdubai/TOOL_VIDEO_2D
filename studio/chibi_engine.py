"""ChibiEngine: Animation Engine 2D kể chuyện từ tài nguyên ảnh/video bên ngoài."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import config
import gpu_compositor
import renderer
import subtitles
from studio.asset_catalog import CHIBI_ACTIONS
from studio.asset_manager import AssetManager
from studio.character_engine import ChibiCharacterRenderer, load_character_manifest
from studio.engine_base import AnimationEngine, StudioValidationIssue, StudioValidationReport, register_engine


def _apply_chibi_easing(u: float, name: str = "ease_in_out", bezier_pts: list[float] | None = None) -> float:
    t = max(0.0, min(1.0, float(u)))
    e = str(name or "ease_in_out").lower()
    if e == "linear":
        return t
    if e == "step":
        return 1.0 if t >= 1.0 else 0.0
    if e in ("ease_in", "quad_in"):
        return t * t
    if e in ("ease_out", "quad_out"):
        return 1.0 - (1.0 - t) ** 2
    if e in ("quad", "ease_in_out"):
        return 2 * t * t if t < 0.5 else 1.0 - ((-2 * t + 2) ** 2) / 2.0
    if e == "cubic":
        return 4 * t * t * t if t < 0.5 else 1.0 - ((-2 * t + 2) ** 3) / 2.0
    if e == "back":
        c1 = 1.70158
        c3 = c1 + 1.0
        return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)
    if e == "bounce":
        n1, d1 = 7.5625, 2.75
        if t < 1.0 / d1:
            return n1 * t * t
        if t < 2.0 / d1:
            t -= 1.5 / d1
            return n1 * t * t + 0.75
        if t < 2.5 / d1:
            t -= 2.25 / d1
            return n1 * t * t + 0.9375
        t -= 2.625 / d1
        return n1 * t * t + 0.984375
    if e == "elastic":
        if t in (0.0, 1.0):
            return t
        return (2.0 ** (-10.0 * t)) * math.sin((t * 10.0 - 0.75) * (2.0 * math.pi / 3.0)) + 1.0
    if e == "bezier" and bezier_pts and len(bezier_pts) >= 4:
        # Cubic Bezier y(t) approximation
        _, y1, _, y2 = float(bezier_pts[0]), float(bezier_pts[1]), float(bezier_pts[2]), float(bezier_pts[3])
        return 3 * ((1 - t) ** 2) * t * y1 + 3 * (1 - t) * (t ** 2) * y2 + (t ** 3)
    return 0.5 * (1.0 - math.cos(math.pi * t))


def _lerp(v0: Any, v1: Any, a: float) -> Any:
    if isinstance(v0, bool) or isinstance(v1, bool):
        return v1 if a >= 0.5 else v0
    if isinstance(v0, (int, float)) and isinstance(v1, (int, float)):
        return float(v0) + (float(v1) - float(v0)) * a
    if isinstance(v0, (list, tuple)) and isinstance(v1, (list, tuple)) and len(v0) == len(v1):
        return [_lerp(x, y, a) for x, y in zip(v0, v1)]
    return v1 if a >= 0.5 else v0


def _eval_keyframes(kfs: list[dict[str, Any]], t_local: float, cfg: dict[str, Any] | None = None) -> Any | None:
    if not kfs:
        return None
    opts = cfg or {}
    delay = float(opts.get("delay", 0.0))
    t_eff = t_local - delay
    skfs = sorted(kfs, key=lambda k: float(k.get("time", k.get("t", 0.0))))
    t0 = float(skfs[0].get("time", skfs[0].get("t", 0.0)))
    t1 = float(skfs[-1].get("time", skfs[-1].get("t", 0.0)))
    span = t1 - t0
    if t_eff < t0:
        return skfs[0].get("value") if opts.get("hold", True) else None
    if span > 1e-6 and t_eff > t1:
        repeat = int(opts.get("repeat", 0))
        if opts.get("ping_pong"):
            cyc = (t_eff - t0) / span
            idx = int(cyc)
            frac = cyc - idx
            t_eff = t0 + (1.0 - frac if idx % 2 == 1 else frac) * span
        elif opts.get("loop") or repeat > 0:
            cyc = (t_eff - t0) / span
            if repeat > 0 and cyc >= repeat:
                t_eff = t1
            else:
                t_eff = t0 + ((t_eff - t0) % span)
        elif opts.get("reverse"):
            t_eff = max(t0, t1 - (t_eff - t1))
        else:
            return skfs[-1].get("value") if opts.get("hold", True) else None

    for i in range(len(skfs) - 1):
        ka, kb = skfs[i], skfs[i + 1]
        ta = float(ka.get("time", ka.get("t", 0.0)))
        tb = float(kb.get("time", kb.get("t", 0.0)))
        if ta <= t_eff <= tb:
            u = (t_eff - ta) / max(1e-6, tb - ta)
            ease = str(kb.get("easing", opts.get("easing", "ease_in_out")))
            alpha = _apply_chibi_easing(u, ease, kb.get("bezier"))
            return _lerp(ka.get("value"), kb.get("value"), alpha)
    return skfs[-1].get("value")


def _fit_image(img: Image.Image, target_w: int, target_h: int, mode: str = "cover") -> Image.Image:
    m = str(mode or "cover").lower()
    if m == "stretch":
        return img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    rw, rh = max(1, img.width), max(1, img.height)
    scale = max(target_w / rw, target_h / rh) if m == "cover" else min(target_w / rw, target_h / rh)
    nw, nh = max(1, int(round(rw * scale))), max(1, int(round(rh * scale)))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    if m == "cover":
        x0 = max(0, (nw - target_w) // 2)
        y0 = max(0, (nh - target_h) // 2)
        return resized.crop((x0, y0, x0 + target_w, y0 + target_h))
    canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 255))
    canvas.alpha_composite(resized, dest=((target_w - nw) // 2, (target_h - nh) // 2))
    return canvas


def _blend_patch(canvas: Image.Image, patch: Image.Image, dest: tuple[int, int], mode: str = "normal") -> None:
    m = str(mode or "normal").lower()
    if m == "normal":
        canvas.alpha_composite(patch, dest=dest)
        return
    x0, y0 = dest
    x1, y1 = x0 + patch.width, y0 + patch.height
    cx0, cy0 = max(0, x0), max(0, y0)
    cx1, cy1 = min(canvas.width, x1), min(canvas.height, y1)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    bg_crop = canvas.crop((cx0, cy0, cx1, cy1))
    fg_crop = patch.crop((cx0 - x0, cy0 - y0, cx1 - x0, cy1 - y0))
    if m in ("add", "lighter"):
        blended = ImageChops.add(bg_crop, fg_crop)
    elif m == "screen":
        blended = ImageChops.screen(bg_crop, fg_crop)
    elif m == "multiply":
        blended = ImageChops.multiply(bg_crop, fg_crop)
    else:
        blended = Image.alpha_composite(bg_crop, fg_crop)
    # Giữ alpha nền + nội dung blend theo alpha của patch
    canvas.paste(blended, (cx0, cy0), fg_crop.getchannel("A"))


class ChibiEngine(AnimationEngine):
    """Engine Chibi 2D chuyên dựng phim từ tài nguyên ảnh/sprite/layer bên ngoài."""

    engine_id = "chibi"
    display_name = "Chibi Animation"
    description = "Dựng phim hoạt hình kể chuyện 2D từ tài nguyên PNG/layered/video bên ngoài."
    supported_schema_versions = ("1.0",)

    def __init__(self, asset_manager: AssetManager | None = None) -> None:
        self.assets = asset_manager or AssetManager()
        self.char_renderer = ChibiCharacterRenderer(self.assets)
        self._project: dict[str, Any] = {}
        self._base_dir: Path | None = None
        self._scene_offsets: list[tuple[float, float]] = []
        self._font_warnings: set[str] = set()

    def initialize(self, **kwargs: Any) -> None:
        if "asset_manager" in kwargs and kwargs["asset_manager"] is not None:
            self.assets = kwargs["asset_manager"]
            self.char_renderer = ChibiCharacterRenderer(self.assets)

    def load_project(self, project_data: dict[str, Any], base_dir: Path | None = None) -> None:
        self._project = project_data
        self._base_dir = base_dir
        self._scene_offsets = []
        t_cur = 0.0
        for sc in project_data.get("scenes", []):
            dur = float(sc.get("duration", 5.0))
            self._scene_offsets.append((t_cur, t_cur + dur))
            t_cur += dur

    def load_assets(self, asset_manager: Any | None = None) -> None:
        if asset_manager is not None:
            self.assets = asset_manager
            self.char_renderer = ChibiCharacterRenderer(self.assets)
        # Pre-fetch toàn bộ tài nguyên R2 còn thiếu trước khi render offline
        if getattr(self.assets, "cloud_library", None) is not None and self._project:
            try:
                self.assets.cloud_library.prefetch_for_project(self._project)
            except Exception:  # noqa: BLE001
                pass
        # Preload cảnh đầu
        if self._project.get("scenes"):
            self.prepare_scene(0)

    def validate(self, project_data: dict[str, Any], asset_manager: Any | None = None) -> StudioValidationReport:
        am = asset_manager or self.assets
        sv = str(project_data.get("schema_version", "1.0"))
        rep = StudioValidationReport(engine="chibi", schema_version=sv)

        scenes = project_data.get("scenes")
        if not isinstance(scenes, list) or not scenes:
            rep.issues.append(StudioValidationIssue(
                level="error", field="scenes", json_path="$.scenes",
                reason="Thiếu danh sách `scenes` hoặc rỗng.",
                fix="Thêm ít nhất 1 scene vào `scenes[]`.",
            ))
            return rep

        for s_idx, sc in enumerate(scenes):
            sid = str(sc.get("id", f"scene_{s_idx + 1}"))
            dur = float(sc.get("duration", 0.0))
            if dur <= 0:
                rep.issues.append(StudioValidationIssue(
                    level="error", scene_id=sid, field="duration", json_path=f"$.scenes[{s_idx}].duration",
                    value=sc.get("duration"), reason="duration phải > 0.", fix="Đặt duration > 0 (ví dụ 5.0).",
                ))

            bg = sc.get("background")
            if isinstance(bg, dict) and bg.get("asset"):
                bg_aid = str(bg["asset"])
                if am.resolve_path(bg_aid) is None:
                    rep.issues.append(StudioValidationIssue(
                        level="error", scene_id=sid, asset_id=bg_aid, field="background.asset",
                        json_path=f"$.scenes[{s_idx}].background.asset", value=bg_aid,
                        reason=f"Không tìm thấy background asset '{bg_aid}'.",
                        fix="Import asset vào Asset Manager hoặc đổi đúng asset ID từ Asset Catalog.",
                    ))

            char_ids: set[str] = set()
            for c_idx, ch in enumerate(sc.get("characters", [])):
                cid = str(ch.get("id", ""))
                caid = str(ch.get("asset", cid))
                if not cid:
                    rep.issues.append(StudioValidationIssue(
                        level="error", scene_id=sid, field="id", json_path=f"$.scenes[{s_idx}].characters[{c_idx}].id",
                        reason="Nhân vật thiếu `id`.", fix="Đặt `id` duy nhất cho instance nhân vật.",
                    ))
                else:
                    char_ids.add(cid)
                if load_character_manifest(caid) is None and am.resolve_path(caid) is None:
                    rep.issues.append(StudioValidationIssue(
                        level="error", scene_id=sid, object_id=cid, asset_id=caid, field="asset",
                        json_path=f"$.scenes[{s_idx}].characters[{c_idx}].asset", value=caid,
                        reason=f"Không tìm thấy nhân vật hoặc sprite '{caid}'.",
                        fix="Tạo nhân vật trong Character Setup Editor hoặc import PNG vào Asset Manager.",
                    ))

            prop_ids: set[str] = set()
            for p_idx, pr in enumerate(sc.get("props", [])):
                pid = str(pr.get("id", ""))
                paid = str(pr.get("asset", ""))
                if pid:
                    prop_ids.add(pid)
                if paid and am.resolve_path(paid) is None:
                    rep.issues.append(StudioValidationIssue(
                        level="error", scene_id=sid, object_id=pid, asset_id=paid, field="asset",
                        json_path=f"$.scenes[{s_idx}].props[{p_idx}].asset", value=paid,
                        reason=f"Không tìm thấy prop asset '{paid}'.", fix="Import prop vào Asset Manager.",
                    ))

            for e_idx, ef in enumerate(sc.get("effects", [])):
                ef_aid = str(ef.get("asset", ""))
                if ef_aid and am.resolve_path(ef_aid) is None:
                    rep.issues.append(StudioValidationIssue(
                        level="error", scene_id=sid, object_id=str(ef.get("id", "")), asset_id=ef_aid, field="asset",
                        json_path=f"$.scenes[{s_idx}].effects[{e_idx}].asset", value=ef_aid,
                        reason=f"Không tìm thấy effect asset '{ef_aid}'.", fix="Import effect vào Asset Manager.",
                    ))

            valid_targets = char_ids | prop_ids | {"camera", "background"}
            for t_idx, ev in enumerate(sc.get("timeline", [])):
                tgt = str(ev.get("target", ""))
                act = str(ev.get("action", ""))
                if tgt and tgt not in valid_targets:
                    rep.issues.append(StudioValidationIssue(
                        level="warning", scene_id=sid, object_id=tgt, field="timeline.target",
                        json_path=f"$.scenes[{s_idx}].timeline[{t_idx}].target", value=tgt,
                        reason=f"Target '{tgt}' chưa khai báo trong characters/props của scene.",
                        fix="Kiểm tra lại ID nhân vật hoặc đạo cụ.",
                    ))
                if act and act not in CHIBI_ACTIONS and act != "keyframe":
                    rep.issues.append(StudioValidationIssue(
                        level="warning", scene_id=sid, object_id=tgt, field="timeline.action",
                        json_path=f"$.scenes[{s_idx}].timeline[{t_idx}].action", value=act,
                        reason=f"Action '{act}' không nằm trong danh sách chuẩn.",
                        fix="Dùng action trong Asset Catalog hoặc `keyframe`.",
                    ))

            for a_idx, au in enumerate(sc.get("audio", [])):
                au_aid = str(au.get("asset", ""))
                if au_aid and am.resolve_path(au_aid) is None and not Path(au_aid).exists():
                    rep.issues.append(StudioValidationIssue(
                        level="warning", scene_id=sid, asset_id=au_aid, field="audio.asset",
                        json_path=f"$.scenes[{s_idx}].audio[{a_idx}].asset", value=au_aid,
                        reason=f"Không tìm thấy file audio '{au_aid}'.", fix="Import audio vào Asset Manager.",
                    ))
        return rep

    def prepare_scene(self, scene_index: int) -> None:
        scenes = self._project.get("scenes", [])
        if not (0 <= scene_index < len(scenes)):
            return
        sc = scenes[scene_index]
        bg = sc.get("background")
        if isinstance(bg, dict) and bg.get("asset"):
            self.assets.load_image_rgba(str(bg["asset"]))
        for ch in sc.get("characters", []):
            aid = str(ch.get("asset", ch.get("id", "")))
            if not load_character_manifest(aid):
                self.assets.load_image_rgba(aid)
        for pr in sc.get("props", []):
            if pr.get("asset"):
                self.assets.load_image_rgba(str(pr["asset"]))

    def _resolution(self) -> tuple[int, int]:
        proj = self._project.get("project", {})
        w = int(proj.get("width", 1920))
        h = int(proj.get("height", 1080))
        return w, h

    def _fps(self) -> int:
        proj = self._project.get("project", {})
        return int(proj.get("fps", 30))

    def _total_duration(self) -> float:
        return self._scene_offsets[-1][1] if self._scene_offsets else 0.0

    def _evaluate_timeline_for_target(
        self,
        events: list[dict[str, Any]],
        target_id: str,
        local_t: float,
        base_state: dict[str, Any],
    ) -> dict[str, Any]:
        st = dict(base_state)
        st.setdefault("dx", 0.0)
        st.setdefault("dy", 0.0)
        st.setdefault("scale_x", 1.0)
        st.setdefault("scale_y", 1.0)
        st.setdefault("rotation", 0.0)
        st.setdefault("opacity", 1.0)
        st.setdefault("visible", True)
        st.setdefault("layer_overrides", {})
        st["is_talking"] = False
        st["is_blinking"] = False

        # Chớp mắt tự nhiên nền
        if (local_t % 3.6) >= 3.46:
            st["is_blinking"] = True

        sorted_ev = sorted(
            [e for e in events if str(e.get("target", "")) == target_id],
            key=lambda x: (int(x.get("priority", 0)), float(x.get("time", 0.0))),
        )
        for ev in sorted_ev:
            t0 = float(ev.get("time", 0.0))
            dur = float(ev.get("duration", 0.0))
            if local_t < t0:
                continue
            action = str(ev.get("action", "")).lower()
            u = 1.0 if dur <= 1e-4 else max(0.0, min(1.0, (local_t - t0) / dur))
            ease = str(ev.get("easing", "ease_in_out"))
            eu = _apply_chibi_easing(u, ease)
            active = dur <= 1e-4 or local_t <= (t0 + dur)

            if action == "set_emotion":
                st["emotion"] = str(ev.get("value", "normal"))
            elif action in ("move", "walk", "run", "enter", "exit") and "to" in ev:
                to_xy = ev["to"]
                if "from" in ev:
                    fx0, fy0 = float(ev["from"][0]), float(ev["from"][1])
                else:
                    fx0, fy0 = st["x"], st["y"]
                st["x"] = fx0 + (float(to_xy[0]) - fx0) * eu
                st["y"] = fy0 + (float(to_xy[1]) - fy0) * eu
                if float(to_xy[0]) != fx0:
                    st["facing"] = "right" if float(to_xy[0]) > fx0 else "left"
                if active and u < 1.0:
                    freq = 3.2 if action == "run" else 2.0
                    st["dy"] -= abs(math.sin(2.0 * math.pi * freq * (local_t - t0))) * 0.014
                    st["rotation"] += math.sin(2.0 * math.pi * freq * (local_t - t0)) * 2.5
            elif action in ("idle", "breathe") and active:
                st["scale_y"] *= 1.0 + 0.015 * math.sin(2.0 * math.pi * 0.55 * local_t)
            elif action in ("bounce", "jump") and active:
                amp = float(ev.get("height", 0.06 if action == "jump" else 0.025))
                st["dy"] -= abs(math.sin(math.pi * u)) * amp
            elif action in ("shake", "tremble", "panic") and active:
                amp = float(ev.get("intensity", 0.008))
                st["dx"] += math.sin(2.0 * math.pi * 14.0 * (local_t - t0)) * amp
            elif action == "tilt" and active:
                st["rotation"] += float(ev.get("angle", 10.0)) * math.sin(math.pi * u)
            elif action == "rotate":
                st["rotation"] += float(ev.get("angle", 360.0)) * eu
            elif action in ("fall", "faint"):
                st["rotation"] += float(ev.get("angle", 85.0)) * eu
                st["dy"] += 0.04 * eu
            elif action in ("recover", "wake_up"):
                st["rotation"] *= (1.0 - eu)
            elif action == "bow" and active:
                st["rotation"] += 16.0 * math.sin(math.pi * u)
            elif action in ("talk", "laugh", "cry") and active:
                if action == "talk":
                    st["is_talking"] = True
                else:
                    st["emotion"] = action
                    if action == "laugh":
                        st["dy"] -= abs(math.sin(2.0 * math.pi * 3.5 * (local_t - t0))) * 0.012
                    else:
                        st["dx"] += math.sin(2.0 * math.pi * 8.0 * (local_t - t0)) * 0.004
            elif action in ("angry", "shocked", "confused") and active:
                st["emotion"] = action
                if action == "angry":
                    st["dx"] += math.sin(2.0 * math.pi * 12.0 * (local_t - t0)) * 0.005
                elif action == "shocked":
                    st["dy"] -= math.sin(math.pi * min(1.0, u * 2.0)) * 0.028
                elif action == "confused":
                    st["layer_overrides"].setdefault("head", {})["rotation"] = 10.0 * math.sin(math.pi * u)
            elif action == "sleep" and active:
                st["emotion"] = "sleepy"
                st["scale_y"] *= 1.0 + 0.018 * math.sin(2.0 * math.pi * 0.4 * local_t)
            elif action == "blink" and active:
                st["is_blinking"] = True
            elif action in ("nod", "head_tilt") and active:
                ang = 8.0 * math.sin(2.0 * math.pi * 2.0 * (local_t - t0))
                st["layer_overrides"].setdefault("head", {})["rotation"] = ang
            elif action in ("hold_item", "give_item", "receive_item", "use_item", "hand_show") and active:
                raw_hand = str(ev.get("hand", "right")).lower()
                if ev.get("two_handed") or raw_hand in ("both", "two", "all"):
                    hlist = ["left_hand", "right_hand"]
                elif isinstance(ev.get("hands"), list):
                    hlist = ["left_hand" if str(h).lower().startswith("l") else "right_hand" for h in ev["hands"]]
                else:
                    hlist = ["left_hand" if raw_hand.startswith("l") else "right_hand"]
                for hand_name in hlist:
                    hov = st["layer_overrides"].setdefault(hand_name, {})
                    hov["visible"] = True
                    if action == "use_item":
                        hov["y"] = float(hov.get("y", 0.0)) - 18.0 * eu + 5.0 * math.sin(2.0 * math.pi * 2.5 * (local_t - t0))
                        hov["x"] = float(hov.get("x", 0.0)) + (10.0 if hand_name == "right_hand" else -10.0) * eu
                    elif action in ("give_item", "receive_item"):
                        hov["y"] = float(hov.get("y", 0.0)) - 16.0 * eu
                        hov["x"] = float(hov.get("x", 0.0)) + (12.0 if hand_name == "right_hand" else -12.0) * eu
            elif action in ("hand_hide", "drop_item") and active:
                raw_hand = str(ev.get("hand", "both")).lower()
                hlist = ["left_hand", "right_hand"] if raw_hand in ("both", "all") else [("left_hand" if raw_hand.startswith("l") else "right_hand")]
                for hand_name in hlist:
                    st["layer_overrides"].setdefault(hand_name, {})["visible"] = False
            elif action in ("hand_raise", "hand_wave", "hand_to_chin", "hand_to_mouth", "hand_to_head") and active:
                hand_name = "left_hand" if str(ev.get("hand", "right")).lower().startswith("l") else "right_hand"
                hov = st["layer_overrides"].setdefault(hand_name, {})
                if ev.get("show_hand", False):
                    hov["visible"] = True
                if action == "hand_raise":
                    hov["y"] = float(hov.get("y", 0.0)) - 38.0 * eu
                elif action == "hand_wave":
                    hov["y"] = float(hov.get("y", 0.0)) - 36.0
                    hov["x"] = float(hov.get("x", 0.0)) + 16.0 * math.sin(2.0 * math.pi * 3.0 * (local_t - t0))
                elif action in ("hand_to_chin", "hand_to_mouth", "hand_to_head"):
                    hov["y"] = float(hov.get("y", 0.0)) - 52.0 * eu
                    hov["x"] = float(hov.get("x", 0.0)) - 14.0 * eu
            elif action == "disappear":
                st["opacity"] *= (1.0 - eu)
            elif action == "appear":
                st["opacity"] *= eu
            elif action in ("float", "magic", "magic_cast") and active:
                st["dy"] += math.sin(2.0 * math.pi * 0.9 * (local_t - t0)) * 0.025
            elif action == "teleport":
                if u < 0.45:
                    st["opacity"] *= max(0.0, 1.0 - u / 0.45)
                else:
                    if "to" in ev:
                        st["x"], st["y"] = float(ev["to"][0]), float(ev["to"][1])
                    st["opacity"] *= min(1.0, (u - 0.45) / 0.45)
            elif action == "keyframe":
                prop = str(ev.get("property", ""))
                kfs = ev.get("keyframes", [])
                val = _eval_keyframes(kfs, local_t, ev)
                if prop and val is not None:
                    if "." in prop:
                        lname, lprop = prop.split(".", 1)
                        st["layer_overrides"].setdefault(lname, {})[lprop] = val
                    else:
                        st[prop] = val
        return st

    def _compute_camera(self, sc: dict[str, Any], local_t: float, dur: float, char_world: dict[str, tuple[float, float]], w: int, h: int) -> tuple[float, float, float, float]:
        cam = sc.get("camera", {})
        if not isinstance(cam, dict):
            return (0.5, 0.5, 1.0, 0.0)
        zoom = float(cam.get("zoom", 1.0))
        cx = float(cam.get("x", 0.5))
        cy = float(cam.get("y", 0.5))
        rot = float(cam.get("rotation", 0.0))

        shot = str(cam.get("shot", "")).lower()
        shot_z = {"wide": 1.0, "medium": 1.25, "close_up": 1.65, "extreme_close_up": 2.1}.get(shot, 1.0)
        zoom = max(zoom, shot_z)

        kfs = cam.get("keyframes", [])
        if kfs:
            z_kfs = [{"time": k.get("time", k.get("t", 0)), "value": k.get("zoom", 1.0), "easing": k.get("easing", "ease_in_out")} for k in kfs if "zoom" in k]
            x_kfs = [{"time": k.get("time", k.get("t", 0)), "value": k.get("x", 0.5), "easing": k.get("easing", "ease_in_out")} for k in kfs if "x" in k]
            y_kfs = [{"time": k.get("time", k.get("t", 0)), "value": k.get("y", 0.5), "easing": k.get("easing", "ease_in_out")} for k in kfs if "y" in k]
            if z_kfs:
                zoom = float(_eval_keyframes(z_kfs, local_t) or zoom)
            if x_kfs:
                cx = float(_eval_keyframes(x_kfs, local_t) or cx)
            if y_kfs:
                cy = float(_eval_keyframes(y_kfs, local_t) or cy)

        follow = cam.get("follow") or cam.get("focus")
        if follow and str(follow) in char_world:
            fx, fy = char_world[str(follow)]
            cx, cy = fx / max(1, w), fy / max(1, h)

        shake = float(cam.get("shake", 0.0))
        if shake > 0.0:
            cx += math.sin(local_t * 37.0) * shake
            cy += math.cos(local_t * 43.0) * shake
        return (cx, cy, max(1.0, zoom), rot)

    def render_frame(self, time_sec: float, width: int | None = None, height: int | None = None) -> np.ndarray:
        scenes = self._project.get("scenes", [])
        w = width or self._resolution()[0]
        h = height or self._resolution()[1]
        if not scenes:
            return np.zeros((h, w, 3), dtype=np.uint8)

        t_clamped = max(0.0, float(time_sec))
        s_idx = len(scenes) - 1
        s_start = 0.0
        for i, (t0, t1) in enumerate(self._scene_offsets):
            if t0 <= t_clamped <= t1:
                s_idx, s_start = i, t0
                break
        else:
            if self._scene_offsets:
                s_start = self._scene_offsets[-1][0]

        sc = scenes[s_idx]
        dur = max(1e-4, float(sc.get("duration", 5.0)))
        local_t = max(0.0, min(dur, t_clamped - s_start))
        fps = self._fps()
        events = sc.get("timeline", [])

        # 1. Background Engine
        canvas = Image.new("RGBA", (w, h), (22, 26, 36, 255))
        bg = sc.get("background", {})
        if isinstance(bg, dict):
            if bg.get("layers"):
                for lay in bg["layers"]:
                    im = self.assets.load_image_rgba(str(lay.get("asset", "")), frame_index=int(local_t * fps))
                    if im is not None:
                        fitted = _fit_image(im, w, h, str(lay.get("fit", "cover")))
                        canvas.alpha_composite(fitted)
            elif bg.get("asset"):
                im = self.assets.load_image_rgba(str(bg["asset"]), frame_index=int(local_t * fps))
                if im is not None:
                    fitted = _fit_image(im, w, h, str(bg.get("fit", "cover")))
                    canvas.alpha_composite(fitted)

        # 2. Characters + Props ordering
        char_world_anchors: dict[str, dict[str, tuple[float, float]]] = {}
        char_centers: dict[str, tuple[float, float]] = {}
        render_items: list[tuple[int, int, Image.Image, tuple[int, int], str]] = []

        # Tự động xác định bàn tay cần hiển thị từ các prop đang attach/transfer tại local_t
        auto_prop_hands: dict[str, set[str]] = {}
        for pr in sc.get("props", []):
            att = pr.get("attach")
            if isinstance(att, dict):
                ts, te = att.get("start_time"), att.get("end_time")
                if (ts is None or local_t >= float(ts)) and (te is None or local_t <= float(te)):
                    tid = str(att.get("target", ""))
                    anc = str(att.get("anchor", "right_hand"))
                    if anc == "both_hands":
                        auto_prop_hands.setdefault(tid, set()).update(("left_hand", "right_hand"))
                    elif anc in ("left_hand", "right_hand"):
                        auto_prop_hands.setdefault(tid, set()).add(anc)
            xfer = pr.get("transfer")
            if isinstance(xfer, dict):
                xt0 = float(xfer.get("time", 0.0))
                xdur = max(0.05, float(xfer.get("duration", 0.5)))
                if local_t < xt0:
                    auto_prop_hands.setdefault(str(xfer.get("from_target", "")), set()).add(str(xfer.get("from_anchor", "right_hand")))
                elif local_t <= xt0 + xdur:
                    auto_prop_hands.setdefault(str(xfer.get("from_target", "")), set()).add(str(xfer.get("from_anchor", "right_hand")))
                    auto_prop_hands.setdefault(str(xfer.get("to_target", "")), set()).add(str(xfer.get("to_anchor", "right_hand")))
                else:
                    auto_prop_hands.setdefault(str(xfer.get("to_target", "")), set()).add(str(xfer.get("to_anchor", "right_hand")))

        for idx_c, ch in enumerate(sc.get("characters", [])):
            cid = str(ch.get("id", f"char_{idx_c}"))
            pos = ch.get("position", [0.5, 0.88])
            base_st = {
                "x": float(pos[0]),
                "y": float(pos[1]),
                "facing": str(ch.get("facing", "right")),
                "emotion": str(ch.get("emotion", "normal")),
                "z_index": int(ch.get("z_index", 10)),
            }
            st = self._evaluate_timeline_for_target(events, cid, local_t, base_st)
            if isinstance(ch.get("layers"), dict):
                for ln, lov in ch["layers"].items():
                    if isinstance(lov, dict):
                        merged = dict(lov)
                        merged.update(st["layer_overrides"].get(ln, {}))
                        st["layer_overrides"][ln] = merged
            for hname in auto_prop_hands.get(cid, set()):
                if hname in ("left_hand", "right_hand"):
                    st["layer_overrides"].setdefault(hname, {}).setdefault("visible", True)
            if not st["visible"] or st["opacity"] <= 0.01:
                continue

            c_img, c_anc = self.char_renderer.render_character(
                ch,
                out_h=h,
                emotion=st["emotion"],
                facing=st["facing"],
                local_t=local_t,
                is_talking=st["is_talking"],
                is_blinking=st["is_blinking"],
                layer_overrides=st["layer_overrides"],
            )
            if abs(st["scale_x"] - 1.0) > 0.01 or abs(st["scale_y"] - 1.0) > 0.01:
                nw = max(4, int(round(c_img.width * abs(st["scale_x"]))))
                nh = max(4, int(round(c_img.height * abs(st["scale_y"]))))
                c_img = c_img.resize((nw, nh), Image.Resampling.LANCZOS)
            if abs(st["rotation"]) > 0.1:
                c_img = c_img.rotate(-st["rotation"], resample=Image.Resampling.BICUBIC, expand=True)
            if st["opacity"] < 0.999:
                a = c_img.getchannel("A").point(lambda p: int(p * st["opacity"]))
                c_img.putalpha(a)

            wx = (st["x"] + st["dx"]) * w
            wy = (st["y"] + st["dy"]) * h
            ax, ay = c_anc.get("foot", (c_img.width * 0.5, float(c_img.height)))
            dest_x = int(round(wx - ax))
            dest_y = int(round(wy - ay))
            char_world_anchors[cid] = {k: (dest_x + vx, dest_y + vy) for k, (vx, vy) in c_anc.items()}
            char_centers[cid] = char_world_anchors[cid].get("head", (wx, wy - c_img.height * 0.6))
            render_items.append((int(st["z_index"]), idx_c, c_img, (dest_x, dest_y), "normal"))

        # 3. Props (standalone, attached, transfer giữa 2 nhân vật)
        for idx_p, pr in enumerate(sc.get("props", [])):
            pid = str(pr.get("id", f"prop_{idx_p}"))
            paid = str(pr.get("asset", ""))
            p_raw = self.assets.load_image_rgba(paid)
            if p_raw is None:
                continue
            pos = pr.get("position", [0.5, 0.7])
            base_p = {"x": float(pos[0]), "y": float(pos[1]), "z_index": int(pr.get("z_index", 15)), "scale": float(pr.get("scale", 1.0))}
            pst = self._evaluate_timeline_for_target(events, pid, local_t, base_p)
            if not pst["visible"] or pst["opacity"] <= 0.01:
                continue

            px, py = pst["x"] * w, pst["y"] * h
            attach = pr.get("attach")
            if isinstance(attach, dict):
                t_start = attach.get("start_time")
                t_end = attach.get("end_time")
                is_att = (t_start is None or local_t >= float(t_start)) and (t_end is None or local_t <= float(t_end))
                if is_att:
                    tid = str(attach.get("target", ""))
                    anc = str(attach.get("anchor", "right_hand"))
                    if tid in char_world_anchors and anc in char_world_anchors[tid]:
                        px, py = char_world_anchors[tid][anc]
                        px += float(attach.get("offset_x", 0.0)) * w
                        py += float(attach.get("offset_y", 0.0)) * h

            # Hỗ trợ chuyển đạo cụ giữa 2 nhân vật
            xfer = pr.get("transfer")
            if isinstance(xfer, dict):
                xt0 = float(xfer.get("time", 0.0))
                xdur = max(0.05, float(xfer.get("duration", 0.5)))
                from_t, to_t = str(xfer.get("from_target", "")), str(xfer.get("to_target", ""))
                anc_f = str(xfer.get("from_anchor", "right_hand"))
                anc_t = str(xfer.get("to_anchor", "right_hand"))
                if from_t in char_world_anchors and to_t in char_world_anchors:
                    p0 = char_world_anchors[from_t].get(anc_f, (px, py))
                    p1 = char_world_anchors[to_t].get(anc_t, (px, py))
                    if local_t < xt0:
                        px, py = p0
                    elif local_t <= xt0 + xdur:
                        alpha = _apply_chibi_easing((local_t - xt0) / xdur, "ease_in_out")
                        px = p0[0] + (p1[0] - p0[0]) * alpha
                        py = p0[1] + (p1[1] - p0[1]) * alpha - math.sin(math.pi * alpha) * 0.04 * h
                    else:
                        px, py = p1

            pw = max(8, int(round(p_raw.width * pst["scale"] * pst["scale_x"] * (h / 1080.0))))
            ph = max(8, int(round(p_raw.height * pst["scale"] * pst["scale_y"] * (h / 1080.0))))
            p_img = p_raw.resize((pw, ph), Image.Resampling.LANCZOS)
            if abs(pst["rotation"]) > 0.1:
                p_img = p_img.rotate(-pst["rotation"], resample=Image.Resampling.BICUBIC, expand=True)
            render_items.append((int(pst["z_index"]), 100 + idx_p, p_img, (int(round(px - p_img.width * 0.5)), int(round(py - p_img.height * 0.5))), "normal"))

        # 4. Effects Engine (chỉ render khi active trong khung thời gian)
        for idx_e, ef in enumerate(sc.get("effects", [])):
            t0 = float(ef.get("time", 0.0))
            edur = float(ef.get("duration", dur))
            if local_t < t0 or (not ef.get("loop", False) and local_t > t0 + edur):
                continue
            eid = str(ef.get("asset", ""))
            speed = float(ef.get("playback_speed", 1.0))
            fidx = int((local_t - t0) * fps * speed)
            ef_raw = self.assets.load_image_rgba(eid, frame_index=fidx)
            if ef_raw is None:
                continue
            sc_e = float(ef.get("scale", 1.0)) * (h / 1080.0)
            ew = max(8, int(round(ef_raw.width * sc_e)))
            eh = max(8, int(round(ef_raw.height * sc_e)))
            ef_img = ef_raw.resize((ew, eh), Image.Resampling.LANCZOS)
            op = max(0.0, min(1.0, float(ef.get("opacity", 1.0)) * float(ef.get("intensity", 1.0))))
            if op < 0.999:
                ef_img.putalpha(ef_img.getchannel("A").point(lambda p: int(p * op)))
            epos = ef.get("position", [0.5, 0.5])
            ex, ey = float(epos[0]) * w, float(epos[1]) * h
            render_items.append((int(ef.get("z_index", 50)), 200 + idx_e, ef_img, (int(round(ex - ew * 0.5)), int(round(ey - eh * 0.5))), str(ef.get("blend_mode", "normal"))))

        render_items.sort(key=lambda item: (item[0], item[1]))
        for _, _, img_p, dest_p, bmode in render_items:
            _blend_patch(canvas, img_p, dest_p, bmode)

        # 5. Foreground layer
        fg = sc.get("foreground")
        if isinstance(fg, dict) and fg.get("asset"):
            fg_im = self.assets.load_image_rgba(str(fg["asset"]))
            if fg_im is not None:
                canvas.alpha_composite(_fit_image(fg_im, w, h, str(fg.get("fit", "cover"))))

        # 6. Camera Transform (GPU grid_sample khi khả dụng, fallback LANCZOS)
        cx, cy, zoom, cam_rot = self._compute_camera(sc, local_t, dur, char_centers, w, h)
        if zoom > 1.001 or abs(cx - 0.5) > 1e-3 or abs(cy - 0.5) > 1e-3:
            cw_box = w / zoom
            ch_box = h / zoom
            x0 = max(0.0, min(w - cw_box, cx * w - cw_box * 0.5))
            y0 = max(0.0, min(h - ch_box, cy * h - ch_box * 0.5))
            box = (x0, y0, x0 + cw_box, y0 + ch_box)
            if gpu_compositor.is_gpu_available():
                t_rgb = gpu_compositor.upload_rgb_to_gpu(canvas)
                t_rgb = gpu_compositor.crop_resize_rgb_gpu(t_rgb, box, w, h)
                arr_rgb = gpu_compositor.finalize_frame_gpu(t_rgb, 1.0, 1.0, False, None, 0.0, None)
                canvas = Image.fromarray(arr_rgb, mode="RGB").convert("RGBA")
            else:
                canvas = canvas.resize((w, h), resample=Image.Resampling.LANCZOS, box=box)
        if abs(cam_rot) > 0.1:
            canvas = canvas.rotate(-cam_rot, resample=Image.Resampling.BICUBIC, expand=False)

        # 7. Text Engine (nằm ngoài camera transform)
        draw = ImageDraw.Draw(canvas)
        for txt in sc.get("texts", []):
            t0 = float(txt.get("time", 0.0))
            tdur = float(txt.get("duration", dur))
            if local_t < t0 or local_t > t0 + tdur:
                continue
            content = str(txt.get("text", ""))
            if txt.get("word_by_word"):
                words = content.split()
                k_w = max(1, int(round(len(words) * min(1.0, (local_t - t0) / max(0.2, tdur * 0.8)))))
                content = " ".join(words[:k_w])
            fsize = max(14, int(round(float(txt.get("font_size", 42)) * (h / 1080.0))))
            font = self._load_font(txt.get("font"), fsize)
            tx_pos = txt.get("position", [0.5, 0.15])
            px, py = int(round(float(tx_pos[0]) * w)), int(round(float(tx_pos[1]) * h))
            bbox = draw.textbbox((0, 0), content, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            style_t = str(txt.get("style", "title")).lower()
            if style_t in ("speech_bubble", "thought_bubble", "callout"):
                pad = 16
                draw.rounded_rectangle([px - tw // 2 - pad, py - th // 2 - pad, px + tw // 2 + pad, py + th // 2 + pad], radius=18, fill=(255, 255, 255, 235), outline=(20, 22, 28, 255), width=3)
                draw.text((px - tw // 2, py - th // 2), content, font=font, fill=(20, 22, 28, 255))
            else:
                fill_c = (255, 255, 255, 255) if style_t == "subtitle" else (245, 248, 255, 255)
                draw.text((px - tw // 2, py - th // 2), content, font=font, fill=fill_c, stroke_width=2, stroke_fill=(15, 18, 24, 255))

        if sc.get("subtitle"):
            ov = subtitles.render_subtitle_overlay(str(sc["subtitle"]), w, h)
            canvas.alpha_composite(ov)

        return np.asarray(canvas.convert("RGB"), dtype=np.uint8)

    def _load_font(self, font_id: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        if font_id:
            fp = self.assets.resolve_path(str(font_id))
            if fp and fp.exists():
                return ImageFont.truetype(str(fp), size=size)
            if str(font_id) not in self._font_warnings:
                self._font_warnings.add(str(font_id))
                print(f"[CẢNH BÁO FONT] Không tìm thấy font '{font_id}', dùng font Unicode dự phòng.")
        for cand in (config.FONTS_DIR / "Roboto-Bold.ttf", Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/segoeui.ttf")):
            if cand.exists():
                return ImageFont.truetype(str(cand), size=size)
        return ImageFont.load_default()

    def seek(self, time_sec: float) -> np.ndarray:
        return self.render_frame(time_sec)

    def preview(self, scene_index: int = 0, time_sec: float | None = None, width: int = 1280, height: int = 720) -> Path:
        scenes = self._project.get("scenes", [])
        if time_sec is not None:
            fr = self.render_frame(time_sec, width=width, height=height)
            out = config.OUTPUT_DIR / "chibi_preview.png"
            Image.fromarray(fr, mode="RGB").save(out, format="PNG")
            return out
        # Storyboard contact sheet
        cols = 2 if len(scenes) > 1 else 1
        rows = max(1, (len(scenes) + cols - 1) // cols)
        cw, ch, pad = 640, 360, 16
        sheet = Image.new("RGB", (cols * cw + (cols + 1) * pad, rows * ch + (rows + 1) * pad), (22, 24, 30))
        for i, (t0, t1) in enumerate(self._scene_offsets):
            fr = self.render_frame((t0 + t1) * 0.5, width=cw, height=ch)
            r, c = i // cols, i % cols
            sheet.paste(Image.fromarray(fr, mode="RGB"), (pad + c * (cw + pad), pad + r * (ch + pad)))
        out = config.OUTPUT_DIR / "chibi_storyboard.png"
        sheet.save(out, format="PNG")
        return out

    def _mix_project_audio(self, total_dur: float) -> str | None:
        """Gộp nhiều track audio (narration, bgm, sfx) bằng FFmpeg nếu có."""
        clips: list[tuple[Path, float, float, float]] = []
        for i, sc in enumerate(self._project.get("scenes", [])):
            t0 = self._scene_offsets[i][0] if i < len(self._scene_offsets) else 0.0
            for au in sc.get("audio", []):
                aid = str(au.get("asset", ""))
                p = self.assets.resolve_path(aid) or (Path(aid) if Path(aid).exists() else None)
                if p and p.exists():
                    clips.append((p, t0 + float(au.get("offset", au.get("time", 0.0))), float(au.get("volume", 1.0)), float(au.get("fade_in", 0.0))))
        if not clips:
            return None
        if len(clips) == 1 and clips[0][1] <= 0.01 and abs(clips[0][2] - 1.0) < 0.01:
            return str(clips[0][0])

        out_wav = config.CACHE_DIR / "chibi_mixed_audio.wav"
        cmd = ["ffmpeg", "-y"]
        fc_parts: list[str] = []
        labels: list[str] = []
        for idx, (path, delay_s, vol, fade_in) in enumerate(clips):
            cmd.extend(["-i", str(path)])
            ms = max(0, int(round(delay_s * 1000)))
            filt = f"[{idx}:a]volume={vol:.2f}"
            if fade_in > 0.05:
                filt += f",afade=t=in:d={fade_in:.2f}"
            if ms > 0:
                filt += f",adelay={ms}|{ms}"
            lbl = f"a{idx}"
            filt += f"[{lbl}]"
            fc_parts.append(filt)
            labels.append(f"[{lbl}]")
        fc = ";".join(fc_parts) + f";{''.join(labels)}amix=inputs={len(labels)}:normalize=0[aout]"
        cmd.extend(["-filter_complex", fc, "-map", "[aout]", "-t", f"{total_dur:.3f}", str(out_wav)])
        proc = subprocess.run(cmd, capture_output=True, text=True)
        return str(out_wav) if proc.returncode == 0 and out_wav.exists() else str(clips[0][0])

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
        del out_path
        w, h = width or self._resolution()[0], height or self._resolution()[1]
        out_fps = fps or self._fps()
        total_dur = self._total_duration()
        if preview_seconds is not None:
            total_dur = min(total_dur, float(preview_seconds))
        total_frames = max(1, int(round(total_dur * out_fps)))
        proj_title = str(self._project.get("project", {}).get("title", "Chibi Story"))
        tl_proxy = SimpleNamespace(title=proj_title, width=w, height=h, fps=out_fps, scenes=self._project.get("scenes", []))
        audio_path = self._mix_project_audio(total_dur)

        def _frames():
            for fi in range(total_frames):
                t_sec = fi / out_fps
                s_idx = 0
                for idx, (t0, t1) in enumerate(self._scene_offsets):
                    if t0 <= t_sec <= t1:
                        s_idx = idx
                        break
                fr = self.render_frame(t_sec, width=w, height=h)
                if progress_cb:
                    progress_cb(fi + 1, total_frames)
                yield s_idx, fr

        return renderer.render_video(
            timeline=tl_proxy,
            frames=_frames(),
            total_frames=total_frames,
            audio_path=audio_path,
            quality=quality,
            bitrate=bitrate,
        )

    def dispose(self) -> None:
        self.assets._image_cache.clear()
        self.assets._seq_cache.clear()


register_engine(
    "chibi",
    ChibiEngine,
    display_name="Chibi Animation",
    description="Dựng phim hoạt hình kể chuyện 2D từ tài nguyên PNG/layered/video bên ngoài.",
    status="active",
)
for _fid, _fname, _fdesc in (
    ("illustrated_story", "Illustrated Story", "Truyện tranh minh họa đa lớp (dự kiến)."),
    ("motion_graphics", "Motion Graphics", "Đồ họa chuyển động & infographic nâng cao (dự kiến)."),
    ("comic_animation", "Comic Animation", "Hoạt hình phong cách truyện tranh khung panel (dự kiến)."),
    ("documentary", "Documentary", "Phim tài liệu kết hợp tư liệu ảnh/video (dự kiến)."),
    ("cinematic_storytelling", "Cinematic Storytelling", "Kể chuyện điện ảnh góc máy sâu (dự kiến)."),
):
    register_engine(_fid, ChibiEngine, display_name=_fname, description=_fdesc, status="planned")
