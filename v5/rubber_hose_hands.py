"""V9.8 RubberHoseHandLibrary — Hệ thống bàn tay Rubber Hose Cartoon dựng mới hoàn toàn từ đầu (6 tư thế chuẩn).

Không kế thừa, không sao chép SVG Path từ HandPoseLibrary cũ (v5/hands.py).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cairo
from PIL import Image

import style as style_lib

ALLOW_LEGACY_HAND_FALLBACK: bool = False
ACTIVE_HAND_LIBRARY_NAME: str = "RubberHoseHandLibrary"


@dataclass(frozen=True)
class RubberHosePoseSpec:
    name: str
    vi_label: str
    wrist_pivot: tuple[float, float]
    palm_center: tuple[float, float]
    contact_anchor: tuple[float, float]
    svg_path: str
    inner_strokes: tuple[tuple[tuple[float, float], ...], ...]


# 6 tư thế duy nhất của RubberHoseHandLibrary (dựng mới từ đầu theo ảnh tham chiếu: 3 ngón thường + 1 ngón cái + cuff nhỏ đặc ruột)
RUBBER_HOSE_6_POSES: tuple[str, ...] = (
    "open_palm",       # 1. Mở bàn tay
    "closed_fist",     # 2. Nắm đấm
    "pointing",        # 3. Chỉ tay
    "keyboard_press",  # 4. Gõ bàn phím
    "writing_grip",    # 5. Cầm bút
    "phone_grip",      # 6. Cầm điện thoại
)

_POSE_TO_6_MAP: dict[str, str] = {
    "open_palm": "open_palm",
    "open_hand": "open_palm",
    "waving": "open_palm",
    "relaxed": "open_palm",
    "relaxed_hand": "open_palm",
    "palm_up": "open_palm",
    "talking": "open_palm",
    "talking_gesture": "open_palm",
    "speaking": "open_palm",
    "book_grip": "open_palm",
    "holding_book": "open_palm",
    "closed_fist": "closed_fist",
    "fist": "closed_fist",
    "loose_fist": "closed_fist",
    "walk_fist": "closed_fist",
    "grabbing": "closed_fist",
    "gripping": "closed_fist",
    "holding": "closed_fist",
    "cup_grip": "closed_fist",
    "holding_cup": "closed_fist",
    "holding_cup_handle": "closed_fist",
    "holding_cup_body": "closed_fist",
    "thumbs_up": "closed_fist",
    "thumbs_down": "closed_fist",
    "hand_on_hip": "closed_fist",
    "pointing": "pointing",
    "phone_tap": "pointing",
    "touching": "pointing",
    "peace": "pointing",
    "keyboard_press": "keyboard_press",
    "typing": "keyboard_press",
    "keyboard_rest": "keyboard_press",
    "resting_on_table": "keyboard_press",
    "hand_on_table": "keyboard_press",
    "palm_down": "keyboard_press",
    "supporting_hand": "keyboard_press",
    "mouse_grip": "keyboard_press",
    "using_mouse": "keyboard_press",
    "hand_on_mouse": "keyboard_press",
    "writing_grip": "writing_grip",
    "writing": "writing_grip",
    "holding_pen": "writing_grip",
    "pinch": "writing_grip",
    "spoon_grip": "writing_grip",
    "holding_spoon": "writing_grip",
    "pickup_grip": "writing_grip",
    "pickup": "writing_grip",
    "phone_grip": "phone_grip",
    "holding_phone": "phone_grip",
    "chin_rest": "phone_grip",
    "supporting_head": "phone_grip",
}


class RubberHoseHandLibrary:
    """Thư viện bàn tay Rubber Hose Cartoon dựng mới độc lập (6 tư thế, có cache SVG Path & patch)."""

    LIBRARY_NAME = "RubberHoseHandLibrary"

    POSES: dict[str, RubberHosePoseSpec] = {
        # 1. Mở bàn tay: Lòng bàn tay đầy, ngón cái tách rõ sang bên, 3 ngón tròn mập xòe quạt tự nhiên
        "open_palm": RubberHosePoseSpec(
            name="open_palm",
            vi_label="Mở bàn tay",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.0, 9.5),
            contact_anchor=(0.0, 23.0),
            svg_path=(
                "M -5.4,1.2 "
                "C -9.6,3.8 -11.4,9.2 -10.8,16.8 "
                "C -10.6,20.8 -5.8,20.8 -5.4,16.6 "
                "L -4.4,12.0 L -3.4,19.4 "
                "C -3.2,23.6 2.0,23.6 2.2,19.2 "
                "L 3.2,12.2 L 4.4,17.6 "
                "C 4.8,21.4 9.6,20.8 9.2,16.6 "
                "C 9.4,12.2 8.8,9.2 8.4,7.8 "
                "C 14.8,8.6 16.4,3.2 10.6,1.2 "
                "C 8.2,0.4 6.6,0.8 5.4,1.2 Z"
            ),
            inner_strokes=(
                ((-3.2, 8.6), (0.0, 9.8), (3.0, 9.2), (5.2, 7.6)),
            ),
        ),
        # 2. Nắm đấm: Găng tay tròn đầy với 3 đốt ngón cuộn rõ + ngón cái vắt ngang phía trước
        "closed_fist": RubberHosePoseSpec(
            name="closed_fist",
            vi_label="Nắm đấm",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.0, 8.2),
            contact_anchor=(0.0, 15.8),
            svg_path=(
                "M -5.4,1.2 "
                "C -10.4,3.4 -11.4,10.6 -8.8,14.8 "
                "C -6.2,17.0 -3.2,16.6 -2.6,14.6 "
                "C -1.8,17.2 2.2,17.2 3.0,14.6 "
                "C 3.8,16.8 7.6,16.4 9.0,13.6 "
                "C 11.4,9.4 10.2,3.2 5.4,1.2 Z"
            ),
            inner_strokes=(
                ((7.6, 6.2), (3.6, 8.2), (-1.2, 8.2), (-4.6, 6.8)),
                ((-2.8, 10.0), (-2.6, 14.4)),
                ((3.0, 10.0), (3.0, 14.4)),
            ),
        ),
        # 3. Chỉ tay: Ngón trỏ mập tròn chỉ thẳng, ngón cái và 2 ngón sau cuộn gọn
        "pointing": RubberHosePoseSpec(
            name="pointing",
            vi_label="Chỉ tay",
            wrist_pivot=(0.0, 0.0),
            palm_center=(-0.6, 8.0),
            contact_anchor=(4.8, 25.4),
            svg_path=(
                "M -5.4,1.2 "
                "C -10.2,3.6 -10.6,12.8 -4.8,14.8 "
                "C -1.2,15.6 1.0,14.2 1.6,12.4 "
                "L 1.8,22.8 "
                "C 1.8,26.8 7.6,26.8 7.6,22.8 "
                "L 7.8,7.4 "
                "C 13.4,6.8 14.2,1.8 9.2,0.8 "
                "C 7.4,0.4 6.2,0.8 5.4,1.2 Z"
            ),
            inner_strokes=(
                ((-7.2, 7.8), (-3.6, 9.2), (-1.0, 9.2), (0.8, 8.2)),
                ((-6.0, 11.6), (-1.8, 12.6)),
            ),
        ),
        # 4. Gõ bàn phím: Lòng bàn tay úp xuống mặt phím, các ngón cong nhẹ nhấn phím
        "keyboard_press": RubberHosePoseSpec(
            name="keyboard_press",
            vi_label="Gõ bàn phím",
            wrist_pivot=(0.0, 0.0),
            palm_center=(3.2, 7.2),
            contact_anchor=(11.6, 13.6),
            svg_path=(
                "M -5.4,1.2 "
                "C -9.8,3.6 -10.6,10.2 -6.2,13.4 "
                "C -1.6,14.8 3.2,13.6 6.2,12.4 "
                "C 8.8,16.8 14.2,16.6 14.2,12.0 "
                "C 14.6,6.8 11.2,2.8 7.8,1.6 "
                "C 6.6,1.0 6.0,1.0 5.4,1.2 Z"
            ),
            inner_strokes=(
                ((3.0, 7.8), (8.2, 10.2)),
                ((-2.4, 9.6), (1.8, 10.6)),
            ),
        ),
        # 5. Cầm bút: Ngón cái và ngón trỏ chụm kẹp thân bút, 2 ngón sau khum đỡ gọn
        "writing_grip": RubberHosePoseSpec(
            name="writing_grip",
            vi_label="Cầm bút",
            wrist_pivot=(0.0, 0.0),
            palm_center=(1.6, 8.2),
            contact_anchor=(10.8, 10.8),
            svg_path=(
                "M -5.4,1.2 "
                "C -10.0,4.2 -9.8,14.2 -0.6,15.8 "
                "C 7.4,16.8 12.6,13.6 12.6,9.2 "
                "C 12.6,5.8 7.6,5.4 6.0,7.0 "
                "C 10.6,5.2 13.2,1.6 9.4,-0.4 "
                "C 7.4,-0.8 6.2,0.4 5.4,1.2 Z"
            ),
            inner_strokes=(
                ((-4.4, 9.4), (-1.0, 11.4), (2.2, 11.6), (4.6, 10.4)),
            ),
        ),
        # 6. Cầm điện thoại: Ngón cái tì cạnh trước, 3 ngón tròn ôm mặt sau máy
        "phone_grip": RubberHosePoseSpec(
            name="phone_grip",
            vi_label="Cầm điện thoại",
            wrist_pivot=(0.0, 0.0),
            palm_center=(1.8, 8.8),
            contact_anchor=(8.4, 9.2),
            svg_path=(
                "M -5.4,1.2 "
                "C -10.4,3.8 -10.2,16.0 -0.8,18.2 "
                "C 6.6,19.2 10.6,15.8 9.6,10.8 "
                "C 15.0,8.4 15.4,2.0 10.2,0.6 "
                "C 7.8,-0.2 6.4,0.6 5.4,1.2 Z"
            ),
            inner_strokes=(
                ((-4.4, 10.4), (2.6, 11.0)),
                ((-4.0, 14.0), (2.0, 14.4)),
            ),
        ),
    }


_SVG_COMMAND_CACHE: dict[str, list[tuple[str, tuple[float, ...]]]] = {}
_PATCH_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def clear_rubber_hose_hand_cache() -> None:
    """Xóa toàn bộ cache SVG path và bitmap patch của RubberHoseHandLibrary."""
    _SVG_COMMAND_CACHE.clear()
    _PATCH_CACHE.clear()


def resolve_rubber_hose_pose(pose_name: str | None) -> str:
    """Ánh xạ về đúng 1 trong 6 tư thế của RubberHoseHandLibrary (tắt fallback về thư viện cũ)."""
    if not pose_name:
        return "open_palm"
    key = str(pose_name).strip().lower()
    if key in ("hidden_hand", "hand_in_pocket", "hidden", "pocket"):
        return key
    if key in RubberHoseHandLibrary.POSES:
        return key
    mapped = _POSE_TO_6_MAP.get(key)
    if mapped in RubberHoseHandLibrary.POSES:
        return mapped
    return "open_palm"


def get_rubber_hose_pose_spec(pose_name: str | None) -> RubberHosePoseSpec:
    hp = resolve_rubber_hose_pose(pose_name)
    return RubberHoseHandLibrary.POSES.get(hp, RubberHoseHandLibrary.POSES["open_palm"])


def _parse_svg_path_cached(svg_d: str) -> list[tuple[str, tuple[float, ...]]]:
    cached = _SVG_COMMAND_CACHE.get(svg_d)
    if cached is not None:
        return cached
    tokens = svg_d.replace(",", " ").split()
    cmds: list[tuple[str, tuple[float, ...]]] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("M", "L"):
            cmds.append((tok, (float(tokens[i + 1]), float(tokens[i + 2]))))
            i += 3
        elif tok == "C":
            cmds.append((
                "C",
                (
                    float(tokens[i + 1]), float(tokens[i + 2]),
                    float(tokens[i + 3]), float(tokens[i + 4]),
                    float(tokens[i + 5]), float(tokens[i + 6]),
                ),
            ))
            i += 7
        elif tok == "Z":
            cmds.append(("Z", ()))
            i += 1
        else:
            i += 1
    _SVG_COMMAND_CACHE[svg_d] = cmds
    return cmds


def _trace_svg_commands(ctx: cairo.Context, cmds: list[tuple[str, tuple[float, ...]]]) -> None:
    for op, args in cmds:
        if op == "M":
            ctx.move_to(*args)
        elif op == "L":
            ctx.line_to(*args)
        elif op == "C":
            ctx.curve_to(*args)
        elif op == "Z":
            ctx.close_path()


def _draw_small_solid_cuff(
    ctx: cairo.Context,
    skin_rgb: tuple[float, float, float],
    outline_rgb: tuple[float, float, float],
    ow: float,
) -> None:
    """Viền bo cổ tay nhỏ, đặc ruột như ảnh tham chiếu (không vẽ thành vòng tròn rỗng)."""
    ctx.move_to(-5.2, -1.5)
    ctx.curve_to(-6.2, -1.5, -6.2, 1.4, -4.8, 1.8)
    ctx.curve_to(-1.8, 2.3, 1.8, 2.3, 4.8, 1.8)
    ctx.curve_to(6.2, 1.4, 6.2, -1.5, 5.2, -1.5)
    ctx.curve_to(2.0, -2.1, -2.0, -2.1, -5.2, -1.5)
    ctx.close_path()
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(ow * 0.9)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()


def draw_rubber_hose_hand(
    ctx: cairo.Context,
    wrist_x: float,
    wrist_y: float,
    scale: float,
    pose_name: str | None = "open_palm",
    *,
    side_sign: float = 1.0,
    view: str = "side",
    wrist_rotation_deg: float = 0.0,
    hand_scale: float = 1.0,
    hand_lod: str = "auto",
    outline_rgb: tuple[float, float, float] = (0.08, 0.09, 0.11),
    skin_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> None:
    """Vẽ bàn tay RubberHoseHandLibrary nối khít khớp cổ tay (wrist_x, wrist_y)."""
    hp = resolve_rubber_hose_pose(pose_name)
    if hp in ("hidden_hand", "hand_in_pocket"):
        return

    spec = RubberHoseHandLibrary.POSES[hp]
    cmds = _parse_svg_path_cached(spec.svg_path)
    s = scale * hand_scale * 1.45
    ow = 1.65

    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(wrist_rotation_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)

    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    _trace_svg_commands(ctx, cmds)
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(ow)
    ctx.stroke()

    for stroke_pts in spec.inner_strokes:
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow * 0.78)
        ctx.move_to(*stroke_pts[0])
        if len(stroke_pts) == 2:
            ctx.line_to(*stroke_pts[1])
        elif len(stroke_pts) >= 4:
            ctx.curve_to(*stroke_pts[1], *stroke_pts[2], *stroke_pts[3])
        ctx.stroke()

    _draw_small_solid_cuff(ctx, skin_rgb, outline_rgb, ow)
    ctx.restore()
