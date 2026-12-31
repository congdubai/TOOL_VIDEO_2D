"""Hệ thống Skeleton, Pose Solver và Forward Kinematics (FK) dùng chung cho HERO và NPC.

Tách biệt hoàn toàn lớp chuyển động (Skeleton/Joints/Animation) khỏi lớp ngoại hình (Appearance/Vector Geometry).
Quy ước góc khớp đồng nhất với character.py (V4) & poses.json:
  - 0° = hướng thẳng xuống (0, +1)
  - +90° = hướng về phía trước / bên phải (+1, 0)
  - -90° = hướng về phía sau / bên trái (-1, 0)
  - Đầu gối (knee): giá trị âm gập ra sau (tự nhiên), không cho phép gập ngược quá +15°.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cairo

import character as v4_char
import config

# Bảng pose chuẩn hóa theo quy ước _bone_down (đồng bộ V4 + bổ sung các pose V5)
_CANONICAL_POSES: dict[str, dict[str, Any]] = {
    "static": {"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "standing": {"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "idle": {"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "facing_front": {"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "three_quarter_left": {"torso": -2.0, "head": 2.0, "l_arm": -5.0, "l_elbow": 14.0, "r_arm": 8.0, "r_elbow": 16.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "three_quarter_right": {"torso": 2.0, "head": -2.0, "l_arm": -5.0, "l_elbow": 14.0, "r_arm": 8.0, "r_elbow": 16.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "side_left": {"torso": 2.0, "head": -2.0, "l_arm": -4.0, "l_elbow": 12.0, "r_arm": 6.0, "r_elbow": 14.0, "l_leg": -4.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "side_right": {"torso": 2.0, "head": -2.0, "l_arm": -4.0, "l_elbow": 12.0, "r_arm": 6.0, "r_elbow": 14.0, "l_leg": -4.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "facing_back": {"torso": 0.0, "head": 0.0, "l_arm": -22.0, "l_elbow": 16.0, "r_arm": 22.0, "r_elbow": -16.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "leaning_forward": {"torso": 32.0, "head": -12.0, "l_arm": -14.0, "l_elbow": 22.0, "r_arm": 18.0, "r_elbow": 28.0, "l_leg": -12.0, "l_knee": -14.0, "r_leg": 8.0, "r_knee": -10.0},
    "bending_down": {"torso": 36.0, "head": -16.0, "l_arm": -10.0, "l_elbow": 18.0, "r_arm": 22.0, "r_elbow": 24.0, "l_leg": -14.0, "l_knee": -18.0, "r_leg": 10.0, "r_knee": -14.0},
    "reaching": {"torso": 12.0, "head": 4.0, "l_arm": -16.0, "l_elbow": 22.0, "r_arm": 74.0, "r_elbow": 14.0, "l_leg": -8.0, "l_knee": -4.0, "r_leg": 10.0, "r_knee": -6.0},
    "reaching_forward": {"torso": 12.0, "head": 4.0, "l_arm": -16.0, "l_elbow": 22.0, "r_arm": 74.0, "r_elbow": 14.0, "l_leg": -8.0, "l_knee": -4.0, "r_leg": 10.0, "r_knee": -6.0},
    "hands_on_hips": {"torso": 0.0, "head": 0.0, "l_arm": -44.0, "l_elbow": 82.0, "r_arm": 44.0, "r_elbow": -82.0, "l_leg": -8.0, "l_knee": 0.0, "r_leg": 8.0, "r_knee": 0.0},
    "sitting": {"torso": -3.0, "head": 2.0, "l_arm": 4.0, "l_elbow": 48.0, "r_arm": 22.0, "r_elbow": 28.0, "l_leg": 76.0, "l_knee": -74.0, "r_leg": 72.0, "r_knee": -70.0, "sit": True},
    "sitting_work": {"torso": 6.0, "head": 8.0, "l_arm": 36.0, "l_elbow": 68.0, "r_arm": 32.0, "r_elbow": 72.0, "l_leg": 76.0, "l_knee": -74.0, "r_leg": 72.0, "r_knee": -70.0, "sit": True},
    "sitting_relaxed": {"torso": -6.0, "head": 4.0, "l_arm": -8.0, "l_elbow": 32.0, "r_arm": 22.0, "r_elbow": 28.0, "l_leg": 78.0, "l_knee": -76.0, "r_leg": 74.0, "r_knee": -72.0, "sit": True},
    "sofa_relax": {"torso": -6.0, "head": 4.0, "l_arm": -8.0, "l_elbow": 32.0, "r_arm": 22.0, "r_elbow": 28.0, "l_leg": 78.0, "l_knee": -76.0, "r_leg": 74.0, "r_knee": -72.0, "sit": True},
    "sofa_watch_tv": {"torso": -8.0, "head": 5.0, "l_arm": 6.0, "l_elbow": 48.0, "r_arm": 24.0, "r_elbow": 28.0, "l_leg": 78.0, "l_knee": -76.0, "r_leg": 74.0, "r_knee": -72.0, "sit": True},
    "sofa_recline": {"torso": -12.0, "head": 6.0, "l_arm": -28.0, "l_elbow": 62.0, "r_arm": 18.0, "r_elbow": 52.0, "l_leg": 78.0, "l_knee": -76.0, "r_leg": 74.0, "r_knee": -72.0, "sit": True},
    "sofa_phone": {"torso": -4.0, "head": 10.0, "l_arm": 22.0, "l_elbow": 84.0, "r_arm": 36.0, "r_elbow": 96.0, "l_leg": 78.0, "l_knee": -76.0, "r_leg": 74.0, "r_knee": -72.0, "sit": True},
    "sitting_phone": {"torso": -4.0, "head": 10.0, "l_arm": 22.0, "l_elbow": 84.0, "r_arm": 36.0, "r_elbow": 96.0, "l_leg": 78.0, "l_knee": -76.0, "r_leg": 74.0, "r_knee": -72.0, "sit": True},
    "sitting_down": {"torso": 12.0, "head": 4.0, "l_arm": 10.0, "l_elbow": 30.0, "r_arm": 16.0, "r_elbow": 34.0, "l_leg": 56.0, "l_knee": -56.0, "r_leg": 52.0, "r_knee": -52.0, "sit": True},
    "cycling": {"torso": 18.0, "head": -12.0, "l_arm": 48.0, "l_elbow": 18.0, "r_arm": 52.0, "r_elbow": 16.0, "l_leg": 42.0, "l_knee": -62.0, "r_leg": 18.0, "r_knee": -36.0, "sit": True},
    "sitting_talk": {"torso": -3.0, "head": 2.0, "l_arm": -24.0, "l_elbow": 46.0, "r_arm": 64.0, "r_elbow": 72.0, "l_leg": 82.0, "l_knee": -82.0, "r_leg": 76.0, "r_knee": -76.0, "sit": True},
    "standing_talk": {"torso": 3.0, "head": -2.0, "l_arm": -22.0, "l_elbow": 35.0, "r_arm": 48.0, "r_elbow": 65.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "talking": {"torso": 3.0, "head": -2.0, "l_arm": -22.0, "l_elbow": 35.0, "r_arm": 48.0, "r_elbow": 65.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "pointing": {"torso": 4.0, "head": -2.0, "l_arm": -22.0, "l_elbow": 16.0, "r_arm": 86.0, "r_elbow": 6.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "holding_phone": {"torso": -2.0, "head": 6.0, "l_arm": -18.0, "l_elbow": 24.0, "r_arm": 52.0, "r_elbow": 96.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "using_phone": {"torso": 5.0, "head": 10.0, "l_arm": 32.0, "l_elbow": 68.0, "r_arm": 44.0, "r_elbow": 72.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "phone_call": {"torso": -3.0, "head": 4.0, "l_arm": -18.0, "l_elbow": 22.0, "r_arm": 84.0, "r_elbow": 112.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "reading": {"torso": 6.0, "head": 12.0, "l_arm": 42.0, "l_elbow": 62.0, "r_arm": 52.0, "r_elbow": 66.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "holding_book": {"torso": 4.0, "head": 8.0, "l_arm": 38.0, "l_elbow": 64.0, "r_arm": 48.0, "r_elbow": 68.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "typing": {"torso": 6.0, "head": 9.0, "l_arm": 28.0, "l_elbow": 72.0, "r_arm": 34.0, "r_elbow": 74.0, "l_leg": 76.0, "l_knee": -74.0, "r_leg": 72.0, "r_knee": -70.0, "sit": True},
    "using_mouse": {"torso": 6.0, "head": 9.0, "l_arm": 24.0, "l_elbow": 52.0, "r_arm": 36.0, "r_elbow": 70.0, "l_leg": 76.0, "l_knee": -74.0, "r_leg": 72.0, "r_knee": -70.0, "sit": True},
    "writing": {"torso": 8.0, "head": 12.0, "l_arm": 42.0, "l_elbow": 52.0, "r_arm": 58.0, "r_elbow": 64.0, "l_leg": 78.0, "l_knee": -78.0, "r_leg": 74.0, "r_knee": -74.0, "sit": True},
    "worried": {"torso": 4.0, "head": 6.0, "l_arm": -22.0, "l_elbow": 84.0, "r_arm": 38.0, "r_elbow": 98.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "frustrated": {"torso": -4.0, "head": -6.0, "l_arm": -56.0, "l_elbow": -84.0, "r_arm": 56.0, "r_elbow": 84.0, "l_leg": -8.0, "l_knee": 0.0, "r_leg": 8.0, "r_knee": 0.0},
    "disappointed": {"torso": 8.0, "head": 14.0, "l_arm": -14.0, "l_elbow": 18.0, "r_arm": 14.0, "r_elbow": 18.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "focused": {"torso": 6.0, "head": 8.0, "l_arm": 34.0, "l_elbow": 72.0, "r_arm": 42.0, "r_elbow": 78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "thinking": {"torso": -2.0, "head": -5.0, "l_arm": -20.0, "l_elbow": 26.0, "r_arm": 48.0, "r_elbow": 118.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "hand_waving": {"torso": -2.0, "head": 3.0, "l_arm": -18.0, "l_elbow": 16.0, "r_arm": 132.0, "r_elbow": 24.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "waving": {"torso": -2.0, "head": 3.0, "l_arm": -18.0, "l_elbow": 16.0, "r_arm": 132.0, "r_elbow": 24.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "shrug": {"torso": -2.0, "head": 4.0, "l_arm": -52.0, "l_elbow": -58.0, "r_arm": 52.0, "r_elbow": 58.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "shrugging": {"torso": -2.0, "head": 4.0, "l_arm": -52.0, "l_elbow": -58.0, "r_arm": 52.0, "r_elbow": 58.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "crossed_arms": {"torso": 0.0, "head": -2.0, "l_arm": 28.0, "l_elbow": 88.0, "r_arm": -28.0, "r_elbow": -88.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "facepalm": {"torso": 6.0, "head": 10.0, "l_arm": -16.0, "l_elbow": 14.0, "r_arm": 122.0, "r_elbow": 118.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "drinking": {"torso": -4.0, "head": -8.0, "l_arm": -16.0, "l_elbow": 24.0, "r_arm": 78.0, "r_elbow": 122.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
    "eating": {"torso": -2.0, "head": 6.0, "l_arm": -18.0, "l_elbow": 25.0, "r_arm": 65.0, "r_elbow": 115.0, "l_leg": 80.0, "l_knee": -80.0, "r_leg": 76.0, "r_knee": -76.0, "sit": True},
    "celebrating": {"torso": -3.0, "head": -4.0, "l_arm": -135.0, "l_elbow": -18.0, "r_arm": 135.0, "r_elbow": 18.0, "l_leg": -10.0, "l_knee": 0.0, "r_leg": 10.0, "r_knee": 0.0},
    "exercising": {"torso": 0.0, "head": 0.0, "l_arm": -130.0, "l_elbow": -22.0, "r_arm": 130.0, "r_elbow": 22.0, "l_leg": -14.0, "l_knee": 0.0, "r_leg": 14.0, "r_knee": 0.0},
    "observing": {"torso": 4.0, "head": 0.0, "l_arm": -18.0, "l_elbow": 22.0, "r_arm": 68.0, "r_elbow": 92.0, "l_leg": -8.0, "l_knee": 0.0, "r_leg": 8.0, "r_knee": 0.0},
    "looking_around": {"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "looking_up": {"torso": -3.0, "head": -14.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "looking_down": {"torso": 6.0, "head": 16.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "sleeping": {"torso": -84.0, "head": 9.0, "l_arm": 162.0, "l_elbow": 18.0, "r_arm": 132.0, "r_elbow": 38.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 86.0, "r_knee": -6.0},
    "lying": {"torso": -83.0, "head": 9.0, "l_arm": 160.0, "l_elbow": 18.0, "r_arm": 132.0, "r_elbow": 36.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 84.0, "r_knee": -8.0},
    "sleeping_on_back": {"torso": -84.0, "head": 8.0, "l_arm": 96.0, "l_elbow": 18.0, "r_arm": 118.0, "r_elbow": 22.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "sleeping_on_side": {"torso": -82.0, "head": 12.0, "l_arm": 88.0, "l_elbow": 42.0, "r_arm": 112.0, "r_elbow": 56.0, "l_leg": 70.0, "l_knee": -36.0, "r_leg": 62.0, "r_knee": -42.0},
    "lying_on_back": {"torso": -83.0, "head": 8.0, "l_arm": 96.0, "l_elbow": 18.0, "r_arm": 118.0, "r_elbow": 22.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "lying_on_side": {"torso": -82.0, "head": 12.0, "l_arm": 88.0, "l_elbow": 42.0, "r_arm": 112.0, "r_elbow": 56.0, "l_leg": 70.0, "l_knee": -36.0, "r_leg": 62.0, "r_knee": -42.0},
    "lying_with_phone": {"torso": -84.0, "head": 8.0, "l_arm": 96.0, "l_elbow": 18.0, "r_arm": 158.0, "r_elbow": 118.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "lying_with_phone_two_hands": {"torso": -40.0, "head": 14.0, "l_arm": 100.0, "l_elbow": 65.0, "r_arm": 84.0, "r_elbow": 134.0, "l_leg": 86.0, "l_knee": -8.0, "r_leg": 82.0, "r_knee": -12.0},
    "resting_on_bed": {"torso": -84.0, "head": 8.0, "l_arm": 96.0, "l_elbow": 18.0, "r_arm": 118.0, "r_elbow": 22.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "sitting_on_bed": {"torso": -6.0, "head": 4.0, "l_arm": -14.0, "l_elbow": 22.0, "r_arm": 14.0, "r_elbow": 22.0, "l_leg": 72.0, "l_knee": -72.0, "r_leg": 68.0, "r_knee": -68.0, "sit": True},
    "waking_up": {"torso": -84.0, "head": 10.0, "l_arm": 96.0, "l_elbow": 18.0, "r_arm": 128.0, "r_elbow": 48.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "stretching_in_bed": {"torso": -58.0, "head": -8.0, "l_arm": 122.0, "l_elbow": 16.0, "r_arm": 128.0, "r_elbow": 16.0, "l_leg": 86.0, "l_knee": -4.0, "r_leg": 82.0, "r_knee": -6.0},
    "getting_out_of_bed": {"torso": -12.0, "head": 6.0, "l_arm": -18.0, "l_elbow": 24.0, "r_arm": 22.0, "r_elbow": 28.0, "l_leg": 38.0, "l_knee": -42.0, "r_leg": 18.0, "r_knee": -18.0},
    "lying_on_stomach": {"torso": -85.0, "head": 12.0, "l_arm": 108.0, "l_elbow": 68.0, "r_arm": 116.0, "r_elbow": 64.0, "l_leg": 90.0, "l_knee": -14.0, "r_leg": 86.0, "r_knee": -18.0},
    "lying_with_book": {"torso": -74.0, "head": 14.0, "l_arm": 112.0, "l_elbow": 122.0, "r_arm": 108.0, "r_elbow": 128.0, "l_leg": 86.0, "l_knee": -8.0, "r_leg": 80.0, "r_knee": -14.0},
    "reclining_on_bed": {"torso": -22.0, "head": 10.0, "l_arm": 18.0, "l_elbow": 34.0, "r_arm": 26.0, "r_elbow": 40.0, "l_leg": 86.0, "l_knee": -4.0, "r_leg": 82.0, "r_knee": -6.0},
    "lying_on_sofa": {"torso": -78.0, "head": 12.0, "l_arm": 140.0, "l_elbow": 28.0, "r_arm": 162.0, "r_elbow": 24.0, "l_leg": 86.0, "l_knee": -8.0, "r_leg": 82.0, "r_knee": -12.0},
    "walk_with_phone": {"torso": 5.0, "head": 6.0, "l_arm": 22.0, "l_elbow": 24.0, "r_arm": 44.0, "r_elbow": 92.0, "l_leg": -22.0, "l_knee": -14.0, "r_leg": 25.0, "r_knee": -4.0},
    "holding_cup": {"torso": -2.0, "head": 2.0, "l_arm": -18.0, "l_elbow": 24.0, "r_arm": 56.0, "r_elbow": 92.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "yawning": {"torso": -82.0, "head": 14.0, "l_arm": 102.0, "l_elbow": 26.0, "r_arm": 142.0, "r_elbow": 128.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "stretching": {"torso": -4.0, "head": -8.0, "l_arm": -142.0, "l_elbow": -16.0, "r_arm": 142.0, "r_elbow": 16.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "checking_phone": {"torso": -84.0, "head": 8.0, "l_arm": 96.0, "l_elbow": 18.0, "r_arm": 158.0, "r_elbow": 118.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "dismiss_alarm": {"torso": -84.0, "head": 9.0, "l_arm": 96.0, "l_elbow": 18.0, "r_arm": 160.0, "r_elbow": 106.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 85.0, "r_knee": -6.0},
    "nodding": {"torso": 2.0, "head": 6.0, "l_arm": -14.0, "l_elbow": 20.0, "r_arm": 14.0, "r_elbow": 20.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "head_shake": {"torso": 0.0, "head": -6.0, "l_arm": -16.0, "l_elbow": 22.0, "r_arm": 16.0, "r_elbow": 22.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
    "leaning_back": {"torso": -12.0, "head": 6.0, "l_arm": -18.0, "l_elbow": 24.0, "r_arm": 18.0, "r_elbow": 24.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
}
POSE_PRESETS = _CANONICAL_POSES
REUSABLE_ANIMATION_CLIPS: dict[str, list[dict[str, Any]]] = {
    "morning_wake_yawn": [
        {"u": 0.0, "pose": "sleeping_on_back", "expression": "sleepy"},
        {"u": 0.35, "pose": "waking_up", "expression": "tired"},
        {"u": 0.70, "pose": "yawning", "expression": "surprised"},
        {"u": 1.0, "pose": "lying_with_phone", "expression": "neutral"},
    ],
    "check_and_dismiss_phone": [
        {"u": 0.0, "pose": "checking_phone", "expression": "tired"},
        {"u": 0.55, "pose": "dismiss_alarm", "expression": "neutral"},
        {"u": 1.0, "pose": "sleeping_on_back", "expression": "sleepy"},
    ],
    "idle_breathe_blink": [{"u": 0.0, "pose": "idle", "expression": "neutral"}],
    "walk_and_stop": [
        {"u": 0.0, "pose": "start_walk"},
        {"u": 0.25, "pose": "walking"},
        {"u": 0.85, "pose": "stop_walk"},
        {"u": 1.0, "pose": "idle"},
    ],
    "head_nod_agree": [{"u": 0.0, "pose": "nodding", "expression": "happy"}],
    "thinking_ponder": [{"u": 0.0, "pose": "thinking", "expression": "neutral"}],
}
_BED_LYING_POSES: frozenset[str] = frozenset({
    "sleeping", "lying", "sleeping_on_back", "sleeping_on_side",
    "lying_on_back", "lying_on_side", "lying_on_stomach", "lying_with_phone",
    "lying_with_phone_two_hands", "lying_with_book", "resting_on_bed",
    "reclining_on_bed", "lying_on_sofa", "waking_up", "stretching_in_bed",
    "yawning", "checking_phone", "dismiss_alarm",
})

_JOINT_LIMITS: dict[str, tuple[float, float]] = {
    "torso": (-90.0, 90.0),
    "head": (-35.0, 35.0),
    "l_arm": (-165.0, 165.0),
    "r_arm": (-165.0, 165.0),
    "l_elbow": (-145.0, 145.0),
    "r_elbow": (-145.0, 145.0),
    "l_wrist": (-55.0, 55.0),
    "r_wrist": (-55.0, 55.0),
    "l_leg": (-95.0, 105.0),
    "r_leg": (-95.0, 105.0),
    "l_knee": (-135.0, 18.0),
    "r_knee": (-135.0, 18.0),
}


@dataclass(frozen=True)
class SkeletonDimensions:
    torso_len: float
    shoulder_dx: float
    shoulder_up: float
    hip_dx: float
    upper_arm_len: float
    forearm_len: float
    thigh_len: float
    shin_len: float
    shoe_sole_offset: float
    head_offset: float


@dataclass(frozen=True)
class SkeletonPose:
    angles: dict[str, float]
    hip_origin: tuple[float, float]
    neck: tuple[float, float]
    head_center: tuple[float, float]
    l_shoulder: tuple[float, float]
    r_shoulder: tuple[float, float]
    l_elbow: tuple[float, float]
    r_elbow: tuple[float, float]
    l_hand: tuple[float, float]
    r_hand: tuple[float, float]
    l_hip: tuple[float, float]
    r_hip: tuple[float, float]
    l_knee: tuple[float, float]
    r_knee: tuple[float, float]
    l_foot: tuple[float, float]
    r_foot: tuple[float, float]
    foot_anchor: tuple[float, float]
    ground_y: float
    vert_off: float
    jump_norm: float
    is_sitting: bool
    l_wrist_deg: float = 0.0
    r_wrist_deg: float = 0.0


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def clamp_angles(angles: dict[str, float]) -> dict[str, float]:
    """Giới hạn góc xoay từng khớp trong biên độ giải phẫu tự nhiên."""
    out = dict(angles)
    for k, (lo, hi) in _JOINT_LIMITS.items():
        if k in out:
            out[k] = _clamp(float(out[k]), lo, hi)
    return out


def _bone_down(origin: tuple[float, float], length: float, angle_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_deg)
    return (origin[0] + length * math.sin(rad), origin[1] + length * math.cos(rad))


def _quintic_ease(u: float) -> float:
    """C2-continuous quintic smoothstep (zero velocity & zero acceleration at endpoints -> zero pop)."""
    x = max(0.0, min(1.0, float(u)))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def blend_poses_hierarchical(
    prev_ang: dict[str, float],
    cur_ang: dict[str, float],
    pose_blend: float,
) -> dict[str, float]:
    """Hierarchical lead/follow-through pose blending:
    - Core (torso, legs, knees) leads smoothly with C2 quintic easing.
    - Mid-chain (shoulders, head) follows with a gentle 10% phase lag.
    - Extremities (elbows, wrists) trail with 18% lag + subtle <=2.5% damped settle.
    Exact prev_ang at blend<=0 and exact cur_ang at blend>=1.
    """
    b = max(0.0, min(1.0, float(pose_blend)))
    if b <= 0.0:
        return dict(prev_ang)
    if b >= 1.0:
        return dict(cur_ang)

    u_core = _quintic_ease(min(1.0, b / 0.88))
    u_mid = _quintic_ease(max(0.0, min(1.0, (b - 0.06) / 0.88)))
    u_ext_raw = _quintic_ease(max(0.0, min(1.0, (b - 0.12) / 0.88)))
    # Tiny damped follow-through on wrists/elbows near settle (vanishes smoothly at b=0 and b=1)
    settle = 0.025 * math.sin(b * math.pi) * (b * b)
    u_ext = max(0.0, min(1.03, u_ext_raw + settle))

    core_keys = {"torso", "l_leg", "r_leg", "l_knee", "r_knee"}
    ext_keys = {"l_elbow", "r_elbow", "l_wrist", "r_wrist"}
    keys = set(v4_char._DEFAULT_ANGLES) | set(prev_ang) | set(cur_ang) | {"l_wrist", "r_wrist"}
    out: dict[str, float] = {}
    for k in keys:
        v0 = float(prev_ang.get(k, v4_char._DEFAULT_ANGLES.get(k, 0.0)))
        v1 = float(cur_ang.get(k, v4_char._DEFAULT_ANGLES.get(k, 0.0)))
        w = u_core if k in core_keys else (u_ext if k in ext_keys else u_mid)
        out[k] = v0 + (v1 - v0) * w
    return out


def _lerp_pose(pose_a: dict[str, float], pose_b: dict[str, float], alpha: float) -> dict[str, float]:
    """Nội suy tuyến tính (dùng cho blend đã có dạng sóng sin để tránh double-easing)."""
    a = max(0.0, min(1.0, alpha))
    keys = set(v4_char._DEFAULT_ANGLES) | set(pose_a) | set(pose_b)
    return {
        k: pose_a.get(k, v4_char._DEFAULT_ANGLES.get(k, 0.0))
        + (pose_b.get(k, v4_char._DEFAULT_ANGLES.get(k, 0.0)) - pose_a.get(k, v4_char._DEFAULT_ANGLES.get(k, 0.0))) * a
        for k in keys
    }


_WALK_SPEED_PRESETS: dict[str, float] = {
    "slow": 0.72,
    "normal": 1.45,
    "fast": 1.90,
    "hurry": 2.35,
    "run": 3.00,
}


def resolve_speed_multiplier(speed: Any, default: float = 1.45) -> float:
    """Chuyển tên mức tốc độ hoặc số thực từ JSON sang hệ số tốc độ chuẩn hóa."""
    if speed is None:
        return default
    if isinstance(speed, str):
        key = speed.strip().lower()
        if key in _WALK_SPEED_PRESETS:
            return _WALK_SPEED_PRESETS[key]
        try:
            return max(0.2, min(5.0, float(key)))
        except ValueError:
            return default
    try:
        return max(0.2, min(5.0, float(speed)))
    except (TypeError, ValueError):
        return default


def _solve_2bone_ik(
    origin: tuple[float, float],
    target: tuple[float, float],
    len1: float,
    len2: float,
    bend_sign: float = 1.0,
) -> tuple[float, float]:
    """Giải IK 2 xương theo quy ước _bone_down (0°=xuống, +90°=phải), bảo toàn tuyệt đối chiều dài xương."""
    dx = target[0] - origin[0]
    dy = target[1] - origin[1]
    dist = math.hypot(dx, dy)
    min_d = max(4.0, abs(len1 - len2) + 2.0)
    max_d = max(min_d + 1.0, (len1 + len2) * 0.995)
    d = max(min_d, min(max_d, dist))

    # Góc hướng tới target theo quy ước _bone_down (sin, cos)
    base_ang = math.degrees(math.atan2(dx, dy))
    cos_a = max(-1.0, min(1.0, (len1 * len1 + d * d - len2 * len2) / (2.0 * len1 * d)))
    alpha = math.degrees(math.acos(cos_a))
    cos_b = max(-1.0, min(1.0, (len1 * len1 + len2 * len2 - d * d) / (2.0 * len1 * len2)))
    beta = math.degrees(math.acos(cos_b))

    ang1 = base_ang - bend_sign * alpha
    ang2_rel = bend_sign * (180.0 - beta)
    return ang1, ang2_rel


_WALK_8_PHASES: tuple[dict[str, float], ...] = (
    # 0: Contact (R leg forward heel-strike, L leg back push; L arm forward, R arm back — giảm vung & nhún quá mức)
    {"torso": 4.0, "head": -3.0, "l_arm": 15.0, "l_elbow": 24.0, "r_arm": -12.0, "r_elbow": 12.0, "l_leg": -19.0, "l_knee": -12.0, "r_leg": 21.0, "r_knee": -4.0, "bob": 0.0},
    # 1: Down (weight absorbs on R stance foot, L knee bends behind)
    {"torso": 5.0, "head": -4.0, "l_arm": 11.0, "l_elbow": 24.0, "r_arm": -9.0, "r_elbow": 14.0, "l_leg": -12.0, "l_knee": -32.0, "r_leg": 12.0, "r_knee": -12.0, "bob": 0.0},
    # 2: Passing (R stance straight locked on ground, L knee drives forward)
    {"torso": 4.0, "head": -3.0, "l_arm": 2.0, "l_elbow": 18.0, "r_arm": -2.0, "r_elbow": 16.0, "l_leg": 6.0, "l_knee": -38.0, "r_leg": 0.0, "r_knee": -4.0, "bob": -1.5},
    # 3: Up (push-off from R, L extends to heel strike)
    {"torso": 3.5, "head": -2.5, "l_arm": -10.0, "l_elbow": 12.0, "r_arm": 12.0, "r_elbow": 22.0, "l_leg": 19.0, "l_knee": -12.0, "r_leg": -14.0, "r_knee": -10.0, "bob": -2.5},
    # 4: Opposite Contact (L leg forward heel-strike, R leg back; R arm forward, L arm back)
    {"torso": 4.0, "head": -3.0, "l_arm": -12.0, "l_elbow": 12.0, "r_arm": 15.0, "r_elbow": 24.0, "l_leg": 21.0, "l_knee": -4.0, "r_leg": -19.0, "r_knee": -12.0, "bob": 0.0},
    # 5: Opposite Down
    {"torso": 5.0, "head": -4.0, "l_arm": -9.0, "l_elbow": 14.0, "r_arm": 11.0, "r_elbow": 24.0, "l_leg": 12.0, "l_knee": -12.0, "r_leg": -12.0, "r_knee": -32.0, "bob": 0.0},
    # 6: Opposite Passing
    {"torso": 4.0, "head": -3.0, "l_arm": -2.0, "l_elbow": 16.0, "r_arm": 2.0, "r_elbow": 18.0, "l_leg": 0.0, "l_knee": -4.0, "r_leg": 6.0, "r_knee": -38.0, "bob": -1.5},
    # 7: Opposite Up
    {"torso": 3.5, "head": -2.5, "l_arm": 12.0, "l_elbow": 22.0, "r_arm": -10.0, "r_elbow": 12.0, "l_leg": -14.0, "l_knee": -10.0, "r_leg": 19.0, "r_knee": -12.0, "bob": -2.5},
)

_RUN_8_PHASES: tuple[dict[str, float], ...] = (
    # 0: Contact/Strike (forward athletic lean, bent pumping elbows)
    {"torso": 16.0, "head": -13.0, "l_arm": 42.0, "l_elbow": 84.0, "r_arm": -36.0, "r_elbow": 74.0, "l_leg": -36.0, "l_knee": -48.0, "r_leg": 46.0, "r_knee": -26.0, "bob": -2.0},
    # 1: Down/Load
    {"torso": 18.0, "head": -15.0, "l_arm": 24.0, "l_elbow": 88.0, "r_arm": -22.0, "r_elbow": 76.0, "l_leg": -16.0, "l_knee": -74.0, "r_leg": 22.0, "r_knee": -36.0, "bob": 0.0},
    # 2: Passing/Drive
    {"torso": 17.0, "head": -14.0, "l_arm": 0.0, "l_elbow": 80.0, "r_arm": 0.0, "r_elbow": 80.0, "l_leg": 22.0, "l_knee": -80.0, "r_leg": -10.0, "r_knee": -24.0, "bob": -7.5},
    # 3: Flight/Up
    {"torso": 15.0, "head": -12.0, "l_arm": -30.0, "l_elbow": 72.0, "r_arm": 34.0, "r_elbow": 88.0, "l_leg": 44.0, "l_knee": -36.0, "r_leg": -34.0, "r_knee": -30.0, "bob": -14.0},
    # 4: Opposite Contact
    {"torso": 16.0, "head": -13.0, "l_arm": -36.0, "l_elbow": 74.0, "r_arm": 42.0, "r_elbow": 84.0, "l_leg": 46.0, "l_knee": -26.0, "r_leg": -36.0, "r_knee": -48.0, "bob": -2.0},
    # 5: Opposite Down
    {"torso": 18.0, "head": -15.0, "l_arm": -22.0, "l_elbow": 76.0, "r_arm": 24.0, "r_elbow": 88.0, "l_leg": 22.0, "l_knee": -36.0, "r_leg": -16.0, "r_knee": -74.0, "bob": 0.0},
    # 6: Opposite Passing
    {"torso": 17.0, "head": -14.0, "l_arm": 0.0, "l_elbow": 80.0, "r_arm": 0.0, "r_elbow": 80.0, "l_leg": -10.0, "l_knee": -24.0, "r_leg": 22.0, "r_knee": -80.0, "bob": -7.5},
    # 7: Opposite Flight
    {"torso": 15.0, "head": -12.0, "l_arm": 34.0, "l_elbow": 88.0, "r_arm": -30.0, "r_elbow": 72.0, "l_leg": -34.0, "l_knee": -30.0, "r_leg": 44.0, "r_knee": -36.0, "bob": -14.0},
)


def _sample_8phase_cycle(phases: tuple[dict[str, float], ...], u_cycle: float) -> tuple[dict[str, float], float]:
    """Nội suy mượt (cosine smooth) giữa 8 pha của chu kỳ bước chân [0.0..1.0)."""
    n = len(phases)
    pos = (u_cycle % 1.0) * n
    i0 = int(pos) % n
    i1 = (i0 + 1) % n
    frac = pos - int(pos)
    alpha = 0.5 * (1.0 - math.cos(math.pi * frac))
    p0, p1 = phases[i0], phases[i1]
    ang = {k: p0[k] + (p1[k] - p0[k]) * alpha for k in p0 if k != "bob"}
    bob = p0["bob"] + (p1["bob"] - p0["bob"]) * alpha
    return ang, bob


def _resolve_single_pose_angles(
    pose: str,
    t: float,
    scale: float,
    distance_px: float,
    scene_u: float,
    is_static: bool,
    walk_speed: float = 1.45,
) -> tuple[dict[str, float], float, float, bool]:
    """Tính (angles, vert_off, jump_norm, is_sitting) dùng chung Animation Engine V4/V5."""
    poses_v4 = v4_char.load_poses()

    _walk_moods: dict[str, tuple[float, float, float, float]] = {
        "slow_walk": (0.78, 0.85, 0.0, 0.0),
        "tired_walk": (0.80, 0.82, 8.0, 10.0),
        "sad_walk": (0.78, 0.85, 10.0, 14.0),
        "confident_walk": (1.15, 1.18, -3.0, -4.0),
    }
    _walk_poses = (
        "walking", "walk_with_phone", "walk_with_book", "walk_with_cup", "walk_with_bag",
        "walk_carrying", "start_walk", "stop_walk", "idle_to_walk", "walk_to_idle",
        "slow_walk", "tired_walk", "sad_walk", "confident_walk",
    )
    if pose in _walk_poses:
        spd_m, sw_m, t_off, h_off = _walk_moods.get(pose, (1.0, 1.0, 0.0, 0.0))
        if distance_px > 1.0:
            full_cycle_px = max(84.0, 148.0 * scale)
            u_cycle = (distance_px / full_cycle_px) % 1.0
        else:
            walk_hz = 1.48 * (max(0.2, walk_speed * spd_m) / 1.45)
            u_cycle = (t * walk_hz) % 1.0
        ang, bob = _sample_8phase_cycle(_WALK_8_PHASES, u_cycle)
        if sw_m != 1.0:
            for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
                ang[k] *= sw_m
        ang["torso"] += t_off
        ang["head"] += h_off
        if pose in ("start_walk", "idle_to_walk"):
            ramp = min(1.0, max(0.15, scene_u * 2.5))
            for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
                ang[k] *= ramp
        elif pose in ("stop_walk", "walk_to_idle"):
            ramp = max(0.0, min(1.0, (1.0 - scene_u) * 2.5))
            for k in ("l_arm", "r_arm", "l_leg", "r_leg"):
                ang[k] *= ramp
        elif pose == "walk_with_phone":
            ang["r_arm"], ang["r_elbow"], ang["head"] = 44.0, 92.0, 6.0
        elif pose == "walk_with_book":
            ang["l_arm"], ang["l_elbow"], ang["r_arm"], ang["r_elbow"], ang["head"] = 36.0, 72.0, 40.0, 74.0, 6.0
        elif pose == "walk_with_cup":
            ang["r_arm"], ang["r_elbow"] = 42.0, 96.0
        elif pose == "walk_with_bag":
            ang["r_arm"], ang["r_elbow"] = 14.0, 12.0
        elif pose == "walk_carrying":
            ang["l_arm"], ang["l_elbow"] = 36.0, 66.0
            ang["r_arm"], ang["r_elbow"] = 40.0, 68.0
        return ang, bob * scale, 0.0, False

    if pose == "turn_around":
        return {"torso": 2.0, "head": -4.0, "l_arm": -12.0, "l_elbow": 18.0, "r_arm": 14.0, "r_elbow": 18.0, "l_leg": -10.0, "l_knee": -8.0, "r_leg": 10.0, "r_knee": -4.0}, 0.0, 0.0, False

    if pose == "running":
        if distance_px > 1.0:
            full_cycle_px = max(108.0, 240.0 * scale)
            u_cycle = (distance_px / full_cycle_px) % 1.0
        else:
            run_hz = 1.65 * (max(0.2, walk_speed) / 1.45)
            u_cycle = (t * run_hz) % 1.0
        ang, bob = _sample_8phase_cycle(_RUN_8_PHASES, u_cycle)
        return ang, bob * scale, 0.0, False

    if pose == "jumping":
        u = scene_u if 0.0 < scene_u < 1.0 else 0.5
        parabola = max(0.0, 4.0 * u * (1.0 - u))
        jump_y = -parabola * config.CHARACTER_JUMP_HEIGHT * scale
        ang = v4_char.interpolate_pose(poses_v4["jump_land"], poses_v4["jump_air"], parabola)
        return ang, jump_y, parabola, False

    if pose == "standing_up":
        u = scene_u if 0.0 < scene_u < 1.0 else 0.5
        ang = v4_char.interpolate_pose(_CANONICAL_POSES["sitting"], _CANONICAL_POSES["standing"], u)
        return ang, 0.0, 0.0, (u < 0.35)

    src = _CANONICAL_POSES.get(pose) or poses_v4.get(pose) or _CANONICAL_POSES["idle"]
    ang = {k: float(v) for k, v in src.items() if k != "sit"}
    for k, v in v4_char._DEFAULT_ANGLES.items():
        ang.setdefault(k, v)
    is_sit = bool(src.get("sit", False)) or pose in ("sitting", "sitting_work", "sitting_relaxed", "sofa_relax", "sitting_talk", "sitting_down", "typing", "using_mouse", "writing", "eating")

    if not is_static:
        if pose in ("waving", "hand_waving"):
            wave = math.sin(2.0 * math.pi * 2.2 * t)
            ang["r_arm"] += wave * 8.0
            ang["r_elbow"] += wave * 20.0
        elif pose in ("talking", "standing_talk", "sitting_talk"):
            ang["r_elbow"] += math.sin(2.0 * math.pi * 1.9 * t) * 12.0
            ang["l_elbow"] += math.cos(2.0 * math.pi * 1.4 * t) * 8.0
        elif pose in ("typing", "writing"):
            # Giữ vai, thân và khuỷu tay ổn định khi gõ phím; chuyển động gõ nằm gọn ở cổ tay & bàn tay gần phím
            pass
        elif pose == "using_mouse":
            ang["r_arm"] += math.sin(2.0 * math.pi * 1.4 * t) * 3.0
            ang["r_elbow"] += math.sin(2.0 * math.pi * 2.2 * t) * 4.5
        elif pose in ("sitting_relaxed", "sofa_relax"):
            breath = math.sin(2.0 * math.pi * 0.30 * t)
            ang["torso"] += breath * 1.1
            ang["head"] += math.sin(2.0 * math.pi * 0.22 * t) * 1.8
            ang["l_elbow"] += breath * 1.8
        elif pose in ("sleeping", "sleeping_on_back", "sleeping_on_side", "lying", "lying_on_back", "lying_on_side"):
            breath = math.sin(2.0 * math.pi * 0.32 * t)
            ang["torso"] += breath * 1.2
            ang["r_arm"] += breath * 1.6
            ang["r_elbow"] += breath * 2.0
        elif pose == "drinking":
            sip = 0.5 * (1.0 - math.cos(2.0 * math.pi * 0.55 * t))
            ang["r_arm"] += sip * 10.0
            ang["r_elbow"] += sip * 16.0
            ang["head"] -= sip * 6.0
        elif pose in ("reading", "holding_book"):
            ang["r_elbow"] += math.sin(2.0 * math.pi * 0.9 * t) * 3.5
        elif pose in ("lying_with_phone", "lying_with_phone_two_hands"):
            breath = math.sin(2.0 * math.pi * 0.32 * t)
            ang["torso"] += breath * 0.9
            ang["r_arm"] += math.sin(2.0 * math.pi * 0.45 * t) * 1.4
            ang["r_elbow"] += math.sin(2.0 * math.pi * 0.90 * t) * 2.0
        elif pose == "looking_around":
            ang["head"] += math.sin(2.0 * math.pi * 0.45 * t) * 10.0

    return ang, 0.0, 0.0, is_sit


def solve_skeleton(
    *,
    pose: str,
    t: float,
    scale: float,
    cx: float,
    ground_y: float,
    dims: SkeletonDimensions,
    distance_px: float = 0.0,
    scene_u: float = 0.0,
    prev_pose: str | None = None,
    pose_blend: float = 1.0,
    is_static: bool = False,
    is_sitting_override: bool = False,
    joint_overrides: dict[str, float] | None = None,
    walk_speed: float = 1.45,
    ik_targets: dict[str, tuple[float, float]] | None = None,
    hold: dict[str, Any] | None = None,
) -> SkeletonPose:
    """Giải hệ xương FK/IK phân cấp (hip -> torso -> shoulders/neck/hips -> elbows/knees -> hands/feet)."""
    ang, vert_off, jump_norm, is_sit = _resolve_single_pose_angles(
        pose=pose, t=t, scale=scale, distance_px=distance_px, scene_u=scene_u, is_static=is_static, walk_speed=walk_speed
    )

    if prev_pose and prev_pose != pose and 0.0 <= pose_blend < 1.0:
        prev_ang, prev_v, prev_j, prev_sit = _resolve_single_pose_angles(
            pose=prev_pose, t=t, scale=scale, distance_px=distance_px, scene_u=scene_u, is_static=is_static, walk_speed=walk_speed
        )
        alpha = _quintic_ease(pose_blend)
        ang = blend_poses_hierarchical(prev_ang, ang, pose_blend)
        vert_off = prev_v + (vert_off - prev_v) * alpha
        jump_norm = prev_j + (jump_norm - prev_j) * alpha
        is_sit = is_sit if alpha >= 0.5 else prev_sit

    if is_sitting_override and not is_sit:
        sit_src = _CANONICAL_POSES["sitting"]
        for lk in ("l_leg", "l_knee", "r_leg", "r_knee"):
            ang[lk] = float(sit_src[lk])
        is_sit = True

    # Chuyển động tay bất đối xứng khi đang cầm đồ vật lúc đi/chạy
    if hold and pose in ("walking", "running"):
        h_hand = str(hold.get("hand") or ("both" if hold.get("both") else ("left" if "left" in hold else "right"))).lower()
        if h_hand in ("right", "r"):
            ang["r_arm"] = 44.0
            ang["r_elbow"] = 88.0
        elif h_hand in ("left", "l"):
            ang["l_arm"] = 44.0
            ang["l_elbow"] = 88.0
        elif h_hand == "both":
            ang["l_arm"], ang["l_elbow"] = 36.0, 68.0
            ang["r_arm"], ang["r_elbow"] = 40.0, 68.0

    if joint_overrides:
        for k, v in joint_overrides.items():
            ang[k] = float(v)

    ang = clamp_angles(ang)

    torso_rad = math.radians(ang["torso"])
    cos_t, sin_t = math.cos(torso_rad), math.sin(torso_rad)

    def _rot_torso(dx: float, dy: float) -> tuple[float, float]:
        return (dx * cos_t - dy * sin_t, dx * sin_t + dy * cos_t)

    # Tính offset tương đối từ hip_origin tới các bàn chân để khóa bàn chân chạm mặt đất chính xác
    l_hip_off = _rot_torso(-dims.hip_dx, 0.0)
    r_hip_off = _rot_torso(dims.hip_dx, 0.0)
    l_knee_off = _bone_down(l_hip_off, dims.thigh_len, ang["l_leg"])
    l_foot_off = _bone_down(l_knee_off, dims.shin_len, ang["l_leg"] + ang["l_knee"])
    r_knee_off = _bone_down(r_hip_off, dims.thigh_len, ang["r_leg"])
    r_foot_off = _bone_down(r_knee_off, dims.shin_len, ang["r_leg"] + ang["r_knee"])

    max_leg_drop = max(l_foot_off[1], r_foot_off[1]) + dims.shoe_sole_offset
    if pose in _BED_LYING_POSES:
        # Đặt hông nằm trực tiếp trên mặt đệm (ground_y), không dùng max_leg_drop của tư thế đứng
        hip_y = ground_y - 14.0 * scale + vert_off * 0.35
    elif pose == "cycling" and ik_targets and "__hip_y" in ik_targets:
        # Khóa thẳng hông lên mặt yên xe TRƯỚC bước IK để khi bàn đạp quay hông không bị nhấp nhô
        hip_y = float(ik_targets["__hip_y"][1])
    else:
        hip_y = ground_y - max_leg_drop + vert_off
    hip_origin = (cx, hip_y)

    def _to_world(dx: float, dy: float) -> tuple[float, float]:
        rx, ry = _rot_torso(dx, dy)
        return (hip_origin[0] + rx, hip_origin[1] + ry)

    neck = _to_world(0.0, -dims.torso_len)
    l_shoulder = _to_world(-dims.shoulder_dx, -dims.shoulder_up)
    r_shoulder = _to_world(dims.shoulder_dx, -dims.shoulder_up)
    l_hip = (hip_origin[0] + l_hip_off[0], hip_origin[1] + l_hip_off[1])
    r_hip = (hip_origin[0] + r_hip_off[0], hip_origin[1] + r_hip_off[1])

    # Áp dụng 2-bone IK cho tay/chân nếu có ik_targets (kèm chuyển động gõ phím/chuột luân phiên thực tế)
    if ik_targets:
        eff_ik = dict(ik_targets)
        if not is_static and pose == "typing":
            # V9.7: Gõ xen kẽ có khoảng nghỉ ngắn giữa các cụm gõ, giữ cánh tay trên & khuỷu ổn định
            burst = 1.0 if ((t % 3.4) < 2.55) else 0.0
            ph_l = t * 7.2
            ph_r = t * 8.1 + 1.9
            if "l_hand" in eff_ik:
                lx, ly = eff_ik["l_hand"]
                lift_l = 2.6 * scale * max(0.0, math.sin(ph_l)) * burst
                press_l = 1.2 * scale * max(0.0, -math.sin(ph_l)) * burst
                dx_l = max(-3.5 * scale, min(3.5 * scale, 3.2 * scale * math.sin(t * 2.1) * burst))
                ny_l = max(ly - 3.2 * scale, min(ly + 1.5 * scale, ly - lift_l + press_l))
                eff_ik["l_hand"] = (lx + dx_l, ny_l)
            if "r_hand" in eff_ik:
                rx, ry = eff_ik["r_hand"]
                lift_r = 2.6 * scale * max(0.0, math.sin(ph_r)) * burst
                press_r = 1.2 * scale * max(0.0, -math.sin(ph_r)) * burst
                dx_r = max(-3.5 * scale, min(3.5 * scale, 3.2 * scale * math.cos(t * 2.7) * burst))
                ny_r = max(ry - 3.2 * scale, min(ry + 1.5 * scale, ry - lift_r + press_r))
                eff_ik["r_hand"] = (rx + dx_r, ny_r)
        elif not is_static and pose == "using_mouse" and "r_hand" in eff_ik:
            rx, ry = eff_ik["r_hand"]
            eff_ik["r_hand"] = (rx + 7.5 * scale * math.sin(t * 1.9), ry - 2.5 * scale * (0.5 + 0.5 * math.cos(t * 3.1)))
        elif not is_static and pose == "writing" and "r_hand" in eff_ik:
            rx, ry = eff_ik["r_hand"]
            eff_ik["r_hand"] = (rx + 3.6 * scale * math.sin(t * 5.2), ry + 1.6 * scale * math.sin(t * 8.4))

        if "l_hand" in eff_ik:
            l_bend = 1.0 if (pose == "cycling" or eff_ik["l_hand"][0] >= (l_shoulder[0] - 2.0 * scale)) else -1.0
            a1, a2 = _solve_2bone_ik(l_shoulder, eff_ik["l_hand"], dims.upper_arm_len, dims.forearm_len, bend_sign=l_bend)
            ang["l_arm"] = a1 - ang["torso"]
            ang["l_elbow"] = a2
        if "r_hand" in eff_ik:
            r_bend = 1.0 if (pose == "cycling" or eff_ik["r_hand"][0] >= (r_shoulder[0] - 2.0 * scale)) else -1.0
            a1, a2 = _solve_2bone_ik(r_shoulder, eff_ik["r_hand"], dims.upper_arm_len, dims.forearm_len, bend_sign=r_bend)
            ang["r_arm"] = a1 - ang["torso"]
            ang["r_elbow"] = a2
        if "l_foot" in eff_ik:
            a1, a2 = _solve_2bone_ik(l_hip, eff_ik["l_foot"], dims.thigh_len, dims.shin_len, bend_sign=-1.0)
            ang["l_leg"], ang["l_knee"] = a1, a2
        if "r_foot" in eff_ik:
            a1, a2 = _solve_2bone_ik(r_hip, eff_ik["r_foot"], dims.thigh_len, dims.shin_len, bend_sign=-1.0)
            ang["r_leg"], ang["r_knee"] = a1, a2
        ang = clamp_angles(ang)
        l_knee_off = _bone_down(l_hip_off, dims.thigh_len, ang["l_leg"])
        l_foot_off = _bone_down(l_knee_off, dims.shin_len, ang["l_leg"] + ang["l_knee"])
        r_knee_off = _bone_down(r_hip_off, dims.thigh_len, ang["r_leg"])
        r_foot_off = _bone_down(r_knee_off, dims.shin_len, ang["r_leg"] + ang["r_knee"])

    head_rad = math.radians(ang["torso"] + ang["head"])
    head_center = (
        neck[0] + dims.head_offset * math.sin(head_rad),
        neck[1] - dims.head_offset * math.cos(head_rad),
    )

    r_arm_ang = ang["torso"] + ang["r_arm"]
    r_elbow = _bone_down(r_shoulder, dims.upper_arm_len, r_arm_ang)
    r_hand = _bone_down(r_elbow, dims.forearm_len, r_arm_ang + ang["r_elbow"])

    if pose == "lying_with_phone_two_hands" and not (ik_targets and "l_hand" in ik_targets):
        swipe_dy = (math.sin(2.0 * math.pi * 1.6 * t) * 8.0 * scale) if not is_static else 0.0
        swipe_tgt = (r_hand[0] - 4.0 * scale, r_hand[1] + 5.0 * scale + swipe_dy)
        la1, la2 = _solve_2bone_ik(l_shoulder, swipe_tgt, dims.upper_arm_len, dims.forearm_len, bend_sign=1.0)
        ang["l_arm"] = la1 - ang["torso"]
        ang["l_elbow"] = la2
        ang = clamp_angles(ang)

    l_arm_ang = ang["torso"] + ang["l_arm"]
    l_elbow = _bone_down(l_shoulder, dims.upper_arm_len, l_arm_ang)
    l_hand = _bone_down(l_elbow, dims.forearm_len, l_arm_ang + ang["l_elbow"])

    l_knee = (hip_origin[0] + l_knee_off[0], hip_origin[1] + l_knee_off[1])
    l_foot = (hip_origin[0] + l_foot_off[0], hip_origin[1] + l_foot_off[1])
    r_knee = (hip_origin[0] + r_knee_off[0], hip_origin[1] + r_knee_off[1])
    r_foot = (hip_origin[0] + r_foot_off[0], hip_origin[1] + r_foot_off[1])

    # Wrist articulation: explicit l_wrist/r_wrist angle + subtle follow-through during motion
    l_wrist_deg = float(ang.get("l_wrist", 0.0))
    r_wrist_deg = float(ang.get("r_wrist", 0.0))
    if not is_static and pose in ("waving", "hand_waving"):
        r_wrist_deg += math.sin(2.0 * math.pi * 2.2 * t - 0.55) * 14.0
    elif not is_static and pose in ("walking", "sad_walk", "slow_walk", "tired_walk", "confident_walk"):
        r_wrist_deg += math.sin(t * 4.2 - 0.4) * 5.0
        l_wrist_deg -= math.sin(t * 4.2 - 0.4) * 5.0

    return SkeletonPose(
        angles=ang,
        hip_origin=hip_origin,
        neck=neck,
        head_center=head_center,
        l_shoulder=l_shoulder,
        r_shoulder=r_shoulder,
        l_elbow=l_elbow,
        r_elbow=r_elbow,
        l_hand=l_hand,
        r_hand=r_hand,
        l_hip=l_hip,
        r_hip=r_hip,
        l_knee=l_knee,
        r_knee=r_knee,
        l_foot=l_foot,
        r_foot=r_foot,
        foot_anchor=(cx, ground_y),
        ground_y=ground_y,
        vert_off=vert_off,
        jump_norm=jump_norm,
        is_sitting=is_sit,
        l_wrist_deg=l_wrist_deg,
        r_wrist_deg=r_wrist_deg,
    )


def draw_skeleton_debug_overlay(ctx: cairo.Context, skel: SkeletonPose, scale: float) -> None:
    """Vẽ khung xương (bones + joint pivots + ground line) phục vụ debug/kiểm thử hồi quy."""
    ctx.save()
    # Đường mặt đất
    ctx.set_source_rgba(0.1, 0.85, 0.3, 0.85)
    ctx.set_line_width(max(1.5, 2.0 * scale))
    ctx.move_to(skel.foot_anchor[0] - 80 * scale, skel.ground_y)
    ctx.line_to(skel.foot_anchor[0] + 80 * scale, skel.ground_y)
    ctx.stroke()

    bones = [
        (skel.hip_origin, skel.neck, (0.0, 0.8, 1.0, 0.9)),
        (skel.neck, skel.head_center, (0.0, 0.8, 1.0, 0.9)),
        (skel.neck, skel.l_shoulder, (0.2, 0.6, 1.0, 0.9)),
        (skel.l_shoulder, skel.l_elbow, (0.2, 0.6, 1.0, 0.9)),
        (skel.l_elbow, skel.l_hand, (0.2, 0.9, 1.0, 0.9)),
        (skel.neck, skel.r_shoulder, (1.0, 0.45, 0.1, 0.9)),
        (skel.r_shoulder, skel.r_elbow, (1.0, 0.45, 0.1, 0.9)),
        (skel.r_elbow, skel.r_hand, (1.0, 0.75, 0.1, 0.9)),
        (skel.hip_origin, skel.l_hip, (0.4, 0.9, 0.4, 0.9)),
        (skel.l_hip, skel.l_knee, (0.4, 0.9, 0.4, 0.9)),
        (skel.l_knee, skel.l_foot, (0.6, 1.0, 0.4, 0.9)),
        (skel.hip_origin, skel.r_hip, (0.95, 0.3, 0.6, 0.9)),
        (skel.r_hip, skel.r_knee, (0.95, 0.3, 0.6, 0.9)),
        (skel.r_knee, skel.r_foot, (1.0, 0.5, 0.75, 0.9)),
    ]
    ctx.set_line_width(max(2.0, 3.0 * scale))
    for p0, p1, col in bones:
        ctx.set_source_rgba(*col)
        ctx.move_to(*p0)
        ctx.line_to(*p1)
        ctx.stroke()

    joints = [
        skel.hip_origin,
        skel.neck,
        skel.head_center,
        skel.l_shoulder,
        skel.r_shoulder,
        skel.l_elbow,
        skel.r_elbow,
        skel.l_hand,
        skel.r_hand,
        skel.l_hip,
        skel.r_hip,
        skel.l_knee,
        skel.r_knee,
        skel.l_foot,
        skel.r_foot,
    ]
    r_dot = max(3.0, 4.5 * scale)
    for jx, jy in joints:
        ctx.arc(jx, jy, r_dot, 0, 6.2832)
        ctx.set_source_rgba(1.0, 0.15, 0.15, 0.95)
        ctx.fill()
    ctx.restore()
