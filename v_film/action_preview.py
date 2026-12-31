"""Action Preview & Frame-to-Frame Motion Continuity Inspector (Cinematic V2 — Item 17).

Allows previewing any individual character action, pose transition, gesture, or scene slice
into an MP4 + contact sheet PNG BEFORE rendering a full video, while measuring exact
frame-to-frame jump deltas of hands (px), head angle (deg), and props (px).
"""

from __future__ import annotations

import json
import math
import random
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

import character
import config
from v4.scene_graph import render_v4_scene_frame


@dataclass
class ContinuityMetrics:
    """Measured frame-to-frame deltas across a preview sequence."""

    frames: int = 0
    max_l_hand_px: float = 0.0
    max_r_hand_px: float = 0.0
    max_head_deg: float = 0.0
    max_prop_px: float = 0.0
    hand_limit_px: float = 28.0
    head_limit_deg: float = 4.5
    prop_limit_px: float = 32.0
    worst_frame_hand: int = -1
    worst_frame_head: int = -1
    worst_frame_prop: int = -1
    violations: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.violations) == 0

    def summary(self) -> str:
        status = "PASS" if self.ok else "FAIL"
        return (
            f"[{status}] frames={self.frames} | "
            f"max_l_hand={self.max_l_hand_px:.1f}px, max_r_hand={self.max_r_hand_px:.1f}px (lim {self.hand_limit_px:.0f}px) | "
            f"max_head={self.max_head_deg:.2f}deg (lim {self.head_limit_deg:.1f}deg) | "
            f"max_prop={self.max_prop_px:.1f}px (lim {self.prop_limit_px:.0f}px)"
        )


def measure_motion_continuity(
    samples: list[dict[str, Any]],
    *,
    hand_limit_px: float = 28.0,
    head_limit_deg: float = 4.5,
    prop_limit_px: float = 32.0,
) -> ContinuityMetrics:
    """Measure frame-to-frame jumps across consecutive samples:
    Each sample dict may contain:
      - 'l_hand': (x, y)
      - 'r_hand': (x, y)
      - 'head_deg': float
      - 'props': {prop_id: (x, y)}
    """
    m = ContinuityMetrics(
        frames=len(samples),
        hand_limit_px=hand_limit_px,
        head_limit_deg=head_limit_deg,
        prop_limit_px=prop_limit_px,
    )
    for i in range(1, len(samples)):
        prev, cur = samples[i - 1], samples[i]
        if prev.get("l_hand") and cur.get("l_hand"):
            d = math.hypot(cur["l_hand"][0] - prev["l_hand"][0], cur["l_hand"][1] - prev["l_hand"][1])
            if d > m.max_l_hand_px:
                m.max_l_hand_px = d
                m.worst_frame_hand = i
        if prev.get("r_hand") and cur.get("r_hand"):
            d = math.hypot(cur["r_hand"][0] - prev["r_hand"][0], cur["r_hand"][1] - prev["r_hand"][1])
            if d > m.max_r_hand_px:
                m.max_r_hand_px = d
                m.worst_frame_hand = i
        if prev.get("head_deg") is not None and cur.get("head_deg") is not None:
            dh = abs(float(cur["head_deg"]) - float(prev["head_deg"]))
            if dh > m.max_head_deg:
                m.max_head_deg = dh
                m.worst_frame_head = i
        p_prev = prev.get("props") or {}
        p_cur = cur.get("props") or {}
        for pid, pt1 in p_cur.items():
            pt0 = p_prev.get(pid)
            if pt0 is not None and pt1 is not None:
                dp = math.hypot(pt1[0] - pt0[0], pt1[1] - pt0[1])
                if dp > m.max_prop_px:
                    m.max_prop_px = dp
                    m.worst_frame_prop = i

    if max(m.max_l_hand_px, m.max_r_hand_px) > hand_limit_px:
        m.violations.append(
            f"Hand jump {max(m.max_l_hand_px, m.max_r_hand_px):.1f}px > {hand_limit_px:.1f}px at frame {m.worst_frame_hand}"
        )
    if m.max_head_deg > head_limit_deg:
        m.violations.append(
            f"Head angle jump {m.max_head_deg:.2f}deg > {head_limit_deg:.1f}deg at frame {m.worst_frame_head}"
        )
    if m.max_prop_px > prop_limit_px:
        m.violations.append(
            f"Prop jump {m.max_prop_px:.1f}px > {prop_limit_px:.1f}px at frame {m.worst_frame_prop}"
        )
    return m


def _encode_frames_to_mp4(frames: list[Image.Image], out_mp4: Path, fps: int = 30) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    w, h = frames[0].size
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None
    for fr in frames:
        proc.stdin.write(fr.convert("RGB").tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {rc}")


def render_action_preview(
    spec: str,
    *,
    timeline_path: Path | None = None,
    char_id: str = "main_character",
    out_dir: Path | None = None,
    fps: int = 30,
    width: int = 1280,
    height: int = 720,
    debug_skeleton: bool = False,
) -> tuple[Path, Path, ContinuityMetrics]:
    """Render an isolated preview MP4 + contact sheet PNG + continuity metrics.

    Supported `spec` formats:
      1. Pose transition: `"standing->sitting_talk:2.0"` (blends smoothly over duration)
      2. Single gesture/pose: `"shrug:2.0"` or `"sad_walk:2.5"`
      3. Scene slice (when `timeline_path` is provided): `"s05_cafe_maya:0.0-3.5"`
    """
    eff_out = out_dir or (config.OUTPUT_DIR / "action_previews")
    eff_out.mkdir(parents=True, exist_ok=True)
    safe_tag = "".join(c if c.isalnum() or c in "-_" else "_" for c in spec).strip("_") or "preview"
    safe_cid = "".join(c if c.isalnum() or c in "-_" else "_" for c in char_id).strip("_") or "char"
    out_mp4 = eff_out / f"preview_{safe_cid}_{safe_tag}.mp4"
    out_sheet = eff_out / f"preview_{safe_cid}_{safe_tag}_sheet.png"

    frames: list[Image.Image] = []
    samples: list[dict[str, Any]] = []

    if timeline_path is not None and timeline_path.exists():
        doc = json.loads(timeline_path.read_text(encoding="utf-8"))
        doc["_base_dir"] = str(timeline_path.parent.resolve())
        if debug_skeleton:
            doc["debug_skeleton"] = True
        parts = spec.split(":")
        scene_id = parts[0].strip()
        sc = next((s for s in doc.get("scenes", []) if str(s.get("id")) == scene_id), None)
        if sc is None:
            raise ValueError(f"Không tìm thấy cảnh '{scene_id}' trong {timeline_path}")
        s_dur = max(0.2, float(sc.get("end", 3.0)) - float(sc.get("start", 0.0)))
        t0, t1 = 0.0, s_dur
        if len(parts) > 1 and "-" in parts[1]:
            a, b = parts[1].split("-", 1)
            t0, t1 = max(0.0, float(a)), min(s_dur, float(b))
        n_frames = max(2, int(round((t1 - t0) * fps)))
        for i in range(n_frames):
            lt = t0 + (i / float(fps))
            gt = float(sc.get("start", 0.0)) + lt
            u = lt / max(0.01, s_dur)
            fr = render_v4_scene_frame(
                v4_doc=doc, scene=sc, bg_res=None, out_w=width, out_h=height,
                local_t=lt, global_t=gt, u=u, rng=random.Random(42),
            )
            if isinstance(fr, tuple):
                fr = fr[0]
            im = fr if isinstance(fr, Image.Image) else Image.fromarray(fr)
            frames.append(im.convert("RGB"))
            samples.append({})
    else:
        # Isolated character stage preview (supports poseA->poseB:dur or gesture:dur)
        dur = 2.0
        core_spec = spec.strip()
        if ":" in core_spec:
            core_spec, dur_s = core_spec.rsplit(":", 1)
            dur = max(0.5, float(dur_s))
        if "->" in core_spec:
            pose_a, pose_b = [p.strip() for p in core_spec.split("->", 1)]
        else:
            pose_a, pose_b = core_spec.strip(), core_spec.strip()

        n_frames = max(4, int(round(dur * fps)))
        for i in range(n_frames):
            lt = i / float(fps)
            u = i / float(max(1, n_frames - 1))
            is_trans = (pose_a != pose_b)
            # Smoothly blend during middle 60% of clip so start & end holds are clearly visible
            blend = max(0.0, min(1.0, (u - 0.15) / 0.65)) if is_trans else 1.0
            dist_px = lt * 120.0 if ("walk" in pose_b or "run" in pose_b) else 0.0
            canvas = Image.new("RGB", (width, height), (36, 40, 50))
            dr = ImageDraw.Draw(canvas)
            gy = int(height * 0.84)
            dr.rectangle((0, gy, width, height), fill=(52, 56, 68))
            dr.line((0, gy, width, gy), fill=(110, 120, 140), width=3)

            rgba = character.draw_character(
                char_id=char_id,
                pose=pose_b,
                prev_pose=pose_a if is_trans else None,
                pose_blend=blend,
                t=lt,
                position=(width * 0.5, float(gy)),
                scale=1.35,
                facing="right",
                expression="neutral",
                distance_px=dist_px,
                scene_u=u,
                debug_skeleton=debug_skeleton,
            )
            anchors = character.get_character_world_anchors(rgba, (width * 0.5, float(gy)))
            ja = dict(rgba.info.get("joint_angles") or {})
            samples.append({
                "l_hand": anchors.get("l_hand"),
                "r_hand": anchors.get("r_hand"),
                "head_deg": float(ja.get("head", 0.0)) + float(ja.get("torso", 0.0)),
            })
            ax, ay = rgba.info.get("anchor", (rgba.width * 0.5, rgba.height * 0.88))
            px = int(round(width * 0.5 - ax))
            py = int(round(gy - ay))
            canvas.paste(rgba, (px, py), rgba)
            dr.rectangle((14, 14, 460, 52), fill=(14, 16, 22))
            dr.text((24, 24), f"{char_id} | {pose_a} -> {pose_b} | t={lt:.2f}s (blend={blend:.2f})", fill=(255, 226, 132))
            frames.append(canvas)

    metrics = measure_motion_continuity(samples)
    _encode_frames_to_mp4(frames, out_mp4, fps=fps)

    # Build 3x3 contact sheet
    pick = [int(round(k * (len(frames) - 1) / 8.0)) for k in range(9)]
    tw, th = 426, 240
    sheet = Image.new("RGB", (tw * 3, th * 3 + 44), (16, 18, 24))
    sdr = ImageDraw.Draw(sheet)
    sdr.text((16, 12), f"ACTION PREVIEW: {spec} | {metrics.summary()}", fill=(120, 240, 160) if metrics.ok else (255, 110, 110))
    for idx, fi in enumerate(pick):
        thumb = frames[fi].resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(thumb, ((idx % 3) * tw, 44 + (idx // 3) * th))
    sheet.save(out_sheet)
    return out_mp4, out_sheet, metrics
