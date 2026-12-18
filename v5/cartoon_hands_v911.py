"""V9.11 Minimal Cartoon Hand System — 18 dáng bàn tay hoạt hình tối giản tự nhiên (không cuff găng tay, không hình tròn trơn)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cairo
from PIL import Image

HAND_LIBRARY_VERSION: str = "v9.11"
ALLOW_LEGACY_V98_FALLBACK: bool = False

_V911_HAND_ALIASES: dict[str, str] = {
    "relaxed": "relaxed_hand",
    "round": "relaxed_hand",
    "mitten": "relaxed_hand",
    "walk_fist": "relaxed_hand",
    "open_hand": "open_palm",
    "palm_up": "open_palm",
    "fist": "closed_fist",
    "grabbing": "loose_fist",
    "gripping": "loose_fist",
    "holding": "grip",
    "holding_cup": "cup_grip",
    "holding_cup_handle": "cup_grip",
    "holding_cup_body": "cup_grip",
    "holding_phone": "phone_grip",
    "holding_book": "book_grip",
    "holding_pen": "writing_grip",
    "holding_spoon": "grip",
    "spoon_grip": "grip",
    "pickup_grip": "grip",
    "pickup": "grip",
    "writing": "writing_grip",
    "pinch": "writing_grip",
    "typing": "keyboard_press",
    "resting_on_table": "supporting_hand",
    "hand_on_table": "supporting_hand",
    "palm_down": "keyboard_rest",
    "using_mouse": "mouse_grip",
    "hand_on_mouse": "mouse_grip",
    "resting_hand": "supporting_hand",
    "resting": "supporting_hand",
    "touching": "pointing",
    "peace": "pointing",
    "talking": "talking_gesture",
    "speaking": "talking_gesture",
    "chin_rest": "grip",
    "supporting_head": "grip",
    "hand_on_hip": "loose_fist",
    "thumbs_down": "thumbs_up",
}


def resolve_cartoon_hand_pose_v911(pose_name: str | None) -> str:
    if not pose_name:
        return "relaxed_hand"
    key = str(pose_name).strip().lower()
    if key in ("hidden_hand", "hand_in_pocket", "hidden", "pocket"):
        return key
    if key in CartoonHandLibraryV911.POSES:
        return key
    return _V911_HAND_ALIASES.get(key, "relaxed_hand")

V911_18_HAND_POSES: tuple[str, ...] = (
    "relaxed_hand",     # 01
    "open_palm",        # 02
    "loose_fist",       # 03
    "closed_fist",      # 04
    "pointing",         # 05
    "thumbs_up",        # 06
    "waving",           # 07
    "grip",             # 08
    "keyboard_rest",    # 09
    "keyboard_press",   # 10
    "mouse_grip",       # 11
    "writing_grip",     # 12
    "phone_grip",       # 13
    "phone_tap",        # 14
    "cup_grip",         # 15
    "book_grip",        # 16
    "supporting_hand",  # 17
    "talking_gesture",  # 18
)


@dataclass(frozen=True)
class CartoonHandSpecV911:
    name: str
    label: str
    wrist_pivot: tuple[float, float]
    palm_center: tuple[float, float]
    contact_anchor: tuple[float, float]
    svg_path: str
    creases: tuple[tuple[tuple[float, float], ...], ...] = ()


class CartoonHandLibraryV911:
    """Thư viện 18 dáng bàn tay cartoon tối giản V9.11: kích thước gọn, ngón bo tròn ngắn, ngón cái rõ, nối mượt cổ tay."""

    VERSION = HAND_LIBRARY_VERSION

    POSES: dict[str, CartoonHandSpecV911] = {
        # 01. relaxed_hand: Bàn tay thả lỏng mềm mại tự nhiên, ngón cái nhỏ bên hông + cụm ngón thuôn bo tròn mượt
        "relaxed_hand": CartoonHandSpecV911(
            name="relaxed_hand",
            label="01. relaxed_hand",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.0, 5.8),
            contact_anchor=(0.0, 12.2),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.0,2.2 -5.8,8.6 -3.8,11.2 "
                "C -2.6,12.2 -1.2,11.8 -0.8,10.8 "
                "C -0.2,12.4 1.8,12.4 2.4,10.8 "
                "C 3.2,11.8 4.8,11.2 5.0,9.0 "
                "C 5.4,6.6 5.2,5.6 5.0,5.0 "
                "C 7.8,4.8 8.2,2.0 5.4,0.6 "
                "C 4.4,-0.2 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((2.4, 5.0), (1.8, 7.6)),),
        ),
        # 02. open_palm: Đủ 5 ngón (4 ngón ngắn bo tròn + 1 ngón cái tách rõ nét)
        "open_palm": CartoonHandSpecV911(
            name="open_palm",
            label="02. open_palm",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.0, 6.4),
            contact_anchor=(0.0, 14.4),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.2,1.6 -7.0,4.8 -6.8,9.6 "
                "C -6.8,11.6 -4.6,11.6 -4.4,9.6 "
                "L -4.0,7.2 L -3.6,11.4 "
                "C -3.6,13.6 -1.2,13.6 -1.0,11.4 "
                "L -0.6,7.4 L -0.2,12.2 "
                "C 0.0,14.4 2.4,14.4 2.6,12.0 "
                "L 2.8,7.4 L 3.4,10.8 "
                "C 3.6,13.0 5.8,12.6 5.6,10.2 "
                "C 5.8,7.4 5.4,5.4 5.0,4.4 "
                "C 8.8,4.6 9.4,1.8 6.0,0.4 "
                "C 4.8,-0.4 4.0,-0.6 3.4,-0.8 Z"
            ),
            creases=(((-2.4, 5.2), (-0.4, 5.8), (1.6, 5.6), (3.2, 4.8)),),
        ),
        # 03. loose_fist: Nắm hờ chữ C tự nhiên, thấy rõ ngón cái & 4 ngón khum
        "loose_fist": CartoonHandSpecV911(
            name="loose_fist",
            label="03. loose_fist",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.2, 5.4),
            contact_anchor=(1.0, 11.2),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.6,1.8 -6.8,8.6 -4.2,10.6 "
                "C -2.6,11.4 -1.0,10.8 -0.6,9.8 "
                "C 0.0,11.4 2.0,11.4 2.6,9.8 "
                "C 3.4,11.2 5.4,10.6 5.8,8.4 "
                "C 7.4,5.4 6.6,1.8 3.4,-0.8 Z"
            ),
            creases=(
                ((4.4, 2.8), (2.0, 4.4), (-0.6, 4.6), (-2.6, 3.8)),
                ((-1.0, 6.4), (-0.6, 9.6)),
                ((2.4, 6.4), (2.6, 9.6)),
            ),
        ),
        # 04. closed_fist: Nắm đấm bo tròn chắc gọn, ngón cái vắt ngang phía trước rõ ràng
        "closed_fist": CartoonHandSpecV911(
            name="closed_fist",
            label="04. closed_fist",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.0, 5.0),
            contact_anchor=(0.0, 10.4),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.8,1.4 -7.0,7.8 -4.0,9.8 "
                "C -1.4,10.8 1.6,10.8 4.2,9.8 "
                "C 7.0,7.8 6.8,1.4 3.4,-0.8 Z"
            ),
            creases=(
                ((4.6, 2.8), (1.8, 4.6), (-1.2, 4.6), (-3.4, 3.4)),
                ((-3.0, 6.2), (0.0, 6.8), (2.4, 6.6), (3.8, 5.8)),
            ),
        ),
        # 05. pointing: Một ngón trỏ ngắn bo tròn chỉ thẳng + ngón cái nhỏ + ngón sau cuộn gọn
        "pointing": CartoonHandSpecV911(
            name="pointing",
            label="05. pointing",
            wrist_pivot=(0.0, 0.0),
            palm_center=(-0.4, 5.0),
            contact_anchor=(3.2, 16.2),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.2,1.6 -6.0,8.2 -1.6,9.2 "
                "C 0.0,9.4 1.0,8.6 1.4,7.6 "
                "L 1.6,14.2 "
                "C 1.6,16.6 4.8,16.6 4.8,14.2 "
                "L 5.0,4.0 "
                "C 8.2,3.4 8.4,0.6 5.4,-0.2 "
                "C 4.4,-0.6 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((-3.8, 5.4), (-1.2, 6.0)), ((-3.4, 7.2), (-1.2, 7.8))),
        ),
        # 06. thumbs_up: Ngón cái bo tròn dựng lên + nắm tay gọn
        "thumbs_up": CartoonHandSpecV911(
            name="thumbs_up",
            label="06. thumbs_up",
            wrist_pivot=(0.0, 0.0),
            palm_center=(-0.2, 4.8),
            contact_anchor=(4.4, -7.8),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.2,1.6 -6.2,9.2 -0.6,9.6 "
                "C 4.2,9.8 6.0,7.8 5.4,5.4 "
                "C 6.2,4.0 5.6,2.2 4.2,1.4 "
                "L 5.8,-4.8 "
                "C 6.4,-7.8 2.6,-8.4 1.8,-5.4 "
                "L 0.8,-0.6 Z"
            ),
            creases=(((0.2, 3.6), (4.2, 3.6)), ((0.2, 6.4), (4.2, 6.4))),
        ),
        # 07. waving: Đủ 5 ngón xòe quạt thân thiện
        "waving": CartoonHandSpecV911(
            name="waving",
            label="07. waving",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.2, 6.6),
            contact_anchor=(0.4, 14.8),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.6,1.6 -7.6,4.8 -7.4,9.8 "
                "C -7.4,11.8 -5.0,11.8 -4.8,9.6 "
                "L -4.2,7.0 L -3.8,11.8 "
                "C -3.6,14.0 -1.2,14.0 -1.0,11.6 "
                "L -0.4,7.2 L 0.2,12.6 "
                "C 0.4,14.8 2.8,14.6 3.0,12.2 "
                "L 3.2,7.2 L 4.0,11.0 "
                "C 4.4,13.2 6.6,12.6 6.2,10.0 "
                "C 6.4,7.2 5.8,5.2 5.2,4.4 "
                "C 9.4,4.8 10.2,1.6 6.6,0.2 "
                "C 5.0,-0.6 4.2,-0.6 3.4,-0.8 Z"
            ),
            creases=(((-2.4, 5.2), (-0.4, 5.8), (1.6, 5.6), (3.4, 4.8)),),
        ),
        # 08. grip: Lòng bàn tay tròn có ngón cái rõ ràng để cầm nắm chung
        "grip": CartoonHandSpecV911(
            name="grip",
            label="08. grip",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.6, 5.2),
            contact_anchor=(6.2, 4.4),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.2,2.0 -6.0,9.4 -0.4,10.2 "
                "C 4.4,10.6 6.4,8.0 5.6,5.0 "
                "C 8.8,4.6 9.2,1.4 5.8,0.2 "
                "C 4.6,-0.4 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((-2.4, 5.8), (1.8, 6.4)),),
        ),
        # 09. keyboard_rest: Bàn tay úp phẳng nhẹ nhàng trên bàn phím
        "keyboard_rest": CartoonHandSpecV911(
            name="keyboard_rest",
            label="09. keyboard_rest",
            wrist_pivot=(0.0, 0.0),
            palm_center=(3.2, 4.0),
            contact_anchor=(8.4, 6.0),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.0,1.2 -6.6,5.0 -4.0,7.0 "
                "C -0.4,8.2 5.0,8.0 8.0,5.8 "
                "C 9.2,4.4 8.2,1.8 5.4,1.2 "
                "C 4.6,-0.2 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((2.2, 4.6), (6.0, 4.8)),),
        ),
        # 10. keyboard_press: Nhìn nghiêng tự nhiên đang nhấn phím (mu bàn tay cong nhẹ, đầu ngón chạm phím)
        "keyboard_press": CartoonHandSpecV911(
            name="keyboard_press",
            label="10. keyboard_press",
            wrist_pivot=(0.0, 0.0),
            palm_center=(2.8, 4.4),
            contact_anchor=(8.2, 7.8),
            svg_path=(
                "M -3.4,-0.8 "
                "C -5.8,1.2 -6.2,5.0 -3.6,6.8 "
                "C -0.4,7.8 3.2,7.4 5.8,8.0 "
                "C 7.8,8.4 9.2,7.0 8.6,5.2 "
                "C 7.8,2.8 6.2,1.2 4.6,0.4 "
                "C 4.0,-0.2 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((1.8, 4.4), (5.8, 5.4)),),
        ),
        # 11. mouse_grip: Lòng bàn tay khum vòm ôm lưng chuột + tách nhẹ ngón bấm
        "mouse_grip": CartoonHandSpecV911(
            name="mouse_grip",
            label="11. mouse_grip",
            wrist_pivot=(0.0, 0.0),
            palm_center=(1.2, 4.8),
            contact_anchor=(5.4, 7.6),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.4,1.0 -7.2,6.4 -3.2,8.8 "
                "C 1.0,10.0 6.2,8.8 7.0,5.0 "
                "C 7.4,2.0 5.6,-0.2 3.4,-0.8 Z"
            ),
            creases=(((0.6, 3.2), (0.8, 5.8), (0.8, 7.4), (0.6, 8.6)),),
        ),
        # 12. writing_grip: Ngón cái và ngón trỏ chụm kẹp bút + ngón sau đỡ gọn
        "writing_grip": CartoonHandSpecV911(
            name="writing_grip",
            label="12. writing_grip",
            wrist_pivot=(0.0, 0.0),
            palm_center=(1.0, 5.0),
            contact_anchor=(7.2, 6.4),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.0,2.0 -5.8,8.6 -0.2,9.4 "
                "C 4.4,10.0 7.6,8.2 7.6,5.6 "
                "C 7.6,3.6 4.8,3.2 3.6,4.2 "
                "C 6.2,3.0 7.8,1.0 5.6,-0.4 "
                "C 4.4,-0.8 3.8,-0.8 3.4,-0.8 Z"
            ),
            creases=(((-2.0, 5.6), (1.4, 6.4)),),
        ),
        # 13. phone_grip: Ngón cái đỡ cạnh trước, cụm ngón ôm mặt sau điện thoại
        "phone_grip": CartoonHandSpecV911(
            name="phone_grip",
            label="13. phone_grip",
            wrist_pivot=(0.0, 0.0),
            palm_center=(1.0, 5.6),
            contact_anchor=(5.6, 6.0),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.2,1.8 -6.0,9.8 -0.4,11.2 "
                "C 4.0,11.8 6.4,9.6 5.8,6.6 "
                "C 8.8,5.2 9.0,1.4 6.0,0.0 "
                "C 4.8,-0.6 4.0,-0.8 3.4,-0.8 Z"
            ),
            creases=(((-2.4, 6.2), (1.8, 6.6)), ((-2.0, 8.6), (1.4, 8.8))),
        ),
        # 14. phone_tap: Ngón trỏ ngắn chạm màn hình, các ngón còn lại khum gọn
        "phone_tap": CartoonHandSpecV911(
            name="phone_tap",
            label="14. phone_tap",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.2, 5.0),
            contact_anchor=(3.6, 14.2),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.0,1.6 -5.8,7.8 -1.4,8.6 "
                "C 0.0,8.8 1.0,8.0 1.4,7.2 "
                "L 1.6,12.6 "
                "C 1.6,14.8 4.8,14.8 4.8,12.6 "
                "L 5.0,3.8 "
                "C 8.0,3.2 8.0,0.4 5.2,-0.2 "
                "C 4.2,-0.6 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((-3.4, 5.2), (-1.0, 5.8)),),
        ),
        # 15. cup_grip: Ngón cái tì trên, cụm ngón vòng ôm quai cốc
        "cup_grip": CartoonHandSpecV911(
            name="cup_grip",
            label="15. cup_grip",
            wrist_pivot=(0.0, 0.0),
            palm_center=(1.2, 5.0),
            contact_anchor=(6.4, 4.4),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.2,1.6 -6.0,8.4 -0.8,9.2 "
                "C 3.2,9.6 5.0,7.4 4.6,5.4 "
                "C 7.4,5.8 8.6,3.6 7.8,1.4 "
                "C 7.0,-0.6 4.8,-0.8 3.4,-0.8 Z"
            ),
            creases=(((3.6, 3.0), (2.0, 4.6)),),
        ),
        # 16. book_grip: Ngón cái kẹp mép trang trước, cụm ngón đỡ gáy sách
        "book_grip": CartoonHandSpecV911(
            name="book_grip",
            label="16. book_grip",
            wrist_pivot=(0.0, 0.0),
            palm_center=(1.2, 5.4),
            contact_anchor=(5.8, 6.8),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.4,1.8 -6.4,9.4 -0.8,10.8 "
                "C 4.2,11.6 7.4,9.8 7.4,7.2 "
                "C 7.4,5.2 3.8,4.8 3.0,5.8 "
                "C 2.4,4.4 3.0,2.6 4.6,1.8 "
                "C 7.8,1.2 7.8,-0.8 3.4,-0.8 Z"
            ),
        ),
        # 17. supporting_hand: Bàn tay mở úp phẳng chống lên mặt bàn/giấy
        "supporting_hand": CartoonHandSpecV911(
            name="supporting_hand",
            label="17. supporting_hand",
            wrist_pivot=(0.0, 0.0),
            palm_center=(2.4, 4.0),
            contact_anchor=(8.2, 5.6),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.6,1.2 -7.2,5.0 -4.4,7.0 "
                "C -0.4,8.2 5.4,8.0 8.6,5.8 "
                "C 9.6,4.2 8.0,1.6 5.4,1.0 "
                "C 4.6,-0.2 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((1.8, 4.6), (5.8, 4.8)),),
        ),
        # 18. talking_gesture: Đủ 5 ngón diễn cảm khi nói chuyện
        "talking_gesture": CartoonHandSpecV911(
            name="talking_gesture",
            label="18. talking_gesture",
            wrist_pivot=(0.0, 0.0),
            palm_center=(0.6, 5.8),
            contact_anchor=(5.6, 11.4),
            svg_path=(
                "M -3.4,-0.8 "
                "C -6.0,1.8 -6.6,5.2 -6.0,9.4 "
                "C -5.8,11.4 -3.8,11.4 -3.6,9.4 "
                "L -3.2,7.2 L -2.6,11.2 "
                "C -2.4,13.2 -0.2,13.2 0.0,11.0 "
                "L 0.4,7.2 L 1.0,11.6 "
                "C 1.2,13.8 3.4,13.6 3.6,11.2 "
                "L 3.8,7.2 L 4.4,10.2 "
                "C 4.8,12.0 6.8,11.4 6.4,9.0 "
                "C 6.4,6.4 5.8,4.6 5.2,3.8 "
                "C 8.8,3.6 9.2,0.4 5.8,-0.4 "
                "C 4.4,-0.6 3.8,-0.6 3.4,-0.8 Z"
            ),
            creases=(((-1.8, 5.0), (0.6, 5.6), (2.6, 5.2), (4.2, 4.4)),),
        ),
    }


_SVG_CMD_CACHE_V911: dict[tuple[str, str], list[tuple[str, tuple[float, ...]]]] = {}
_PATCH_CACHE_V911: dict[tuple[Any, ...], Image.Image] = {}


def clear_cartoon_hand_cache_v911() -> None:
    _SVG_CMD_CACHE_V911.clear()
    _PATCH_CACHE_V911.clear()


def _parse_svg_cached(pose_key: str, svg_d: str) -> list[tuple[str, tuple[float, ...]]]:
    ck = (HAND_LIBRARY_VERSION, pose_key)
    cached = _SVG_CMD_CACHE_V911.get(ck)
    if cached is not None:
        return cached
    tokens = svg_d.replace(",", " ").split()
    cmds: list[tuple[str, tuple[float, ...]]] = []
    i = 0
    while i < len(tokens):
        op = tokens[i]
        if op in ("M", "L"):
            cmds.append((op, (float(tokens[i + 1]), float(tokens[i + 2]))))
            i += 3
        elif op == "C":
            cmds.append((
                "C",
                (
                    float(tokens[i + 1]), float(tokens[i + 2]),
                    float(tokens[i + 3]), float(tokens[i + 4]),
                    float(tokens[i + 5]), float(tokens[i + 6]),
                ),
            ))
            i += 7
        elif op == "Z":
            cmds.append(("Z", ()))
            i += 1
        else:
            i += 1
    _SVG_CMD_CACHE_V911[ck] = cmds
    return cmds


def draw_cartoon_hand_v911(
    ctx: cairo.Context,
    wrist_x: float,
    wrist_y: float,
    scale: float,
    pose_name: str = "relaxed_hand",
    *,
    side_sign: float = 1.0,
    wrist_rotation_deg: float = 0.0,
    hand_scale: float = 1.0,
    outline_rgb: tuple[float, float, float] = (0.08, 0.09, 0.11),
    skin_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> None:
    """Vẽ bàn tay cartoon tối giản V9.11 nối mượt trực tiếp cổ tay (không cuff, không vòng tròn rỗng)."""
    key = resolve_cartoon_hand_pose_v911(pose_name)
    if key in ("hidden_hand", "hand_in_pocket"):
        return
    spec = CartoonHandLibraryV911.POSES.get(key, CartoonHandLibraryV911.POSES["relaxed_hand"])
    cmds = _parse_svg_cached(key, spec.svg_path)
    s = scale * hand_scale * 1.36
    ow = 1.75

    ctx.save()
    ctx.translate(wrist_x, wrist_y)
    ctx.rotate(math.radians(wrist_rotation_deg))
    ctx.scale(s * (1.0 if side_sign >= 0 else -1.0), s)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    # Nối mượt phần gốc cổ tay với cẳng tay (không vẽ cuff)
    ctx.arc(0.0, 0.0, 3.2, 0.0, math.tau)
    ctx.set_source_rgb(*skin_rgb)
    ctx.fill()

    for op, args in cmds:
        if op == "M":
            ctx.move_to(*args)
        elif op == "L":
            ctx.line_to(*args)
        elif op == "C":
            ctx.curve_to(*args)
        elif op == "Z":
            ctx.close_path()

    ctx.set_source_rgb(*skin_rgb)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline_rgb)
    ctx.set_line_width(ow)
    ctx.stroke()

    for pts in spec.creases:
        ctx.set_source_rgb(*outline_rgb)
        ctx.set_line_width(ow * 0.72)
        ctx.move_to(*pts[0])
        if len(pts) == 2:
            ctx.line_to(*pts[1])
        elif len(pts) >= 4:
            ctx.curve_to(*pts[1], *pts[2], *pts[3])
        ctx.stroke()

    ctx.restore()

