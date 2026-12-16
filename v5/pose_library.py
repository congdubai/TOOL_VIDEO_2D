"""V9.3 Standard Character Pose & Motion Library (tách biệt khỏi logic dựng hình)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PoseDefinition:
    name: str
    category: str
    angles: dict[str, Any]
    l_hand: str = "relaxed_hand"
    r_hand: str = "relaxed_hand"
    l_wrist_deg: float = 0.0
    r_wrist_deg: float = 0.0
    contact_anchor: str = "ground"
    limb_order: str = "auto"
    gaze: str = "front"
    cog_offset: tuple[float, float] = (0.0, 0.0)
    bed_lying: bool = False


# 20 tư thế cốt lõi ưu tiên chất lượng cao (Đứng, Ngồi, Nằm, Di chuyển, Cầm nắm, Sinh hoạt/Làm việc)
CORE_20_POSE_LIBRARY: dict[str, PoseDefinition] = {
    # 1. Đứng & Biểu cảm
    "idle": PoseDefinition(
        name="idle", category="standing",
        angles={"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="front",
    ),
    "standing": PoseDefinition(
        name="standing", category="standing",
        angles={"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="front",
    ),
    "thinking": PoseDefinition(
        name="thinking", category="standing",
        angles={"torso": -2.0, "head": -5.0, "l_arm": -20.0, "l_elbow": 26.0, "r_arm": 48.0, "r_elbow": 118.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="supporting_head", contact_anchor="ground", gaze="up_right",
    ),
    "pointing": PoseDefinition(
        name="pointing", category="standing",
        angles={"torso": 4.0, "head": -2.0, "l_arm": -22.0, "l_elbow": 16.0, "r_arm": 86.0, "r_elbow": 6.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="pointing", contact_anchor="ground", gaze="target",
    ),
    "waving": PoseDefinition(
        name="waving", category="standing",
        angles={"torso": -2.0, "head": 3.0, "l_arm": -18.0, "l_elbow": 16.0, "r_arm": 132.0, "r_elbow": 24.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="waving", contact_anchor="ground", gaze="front",
    ),
    # 1b. Các góc nhìn & tư thế bổ sung V9.5
    "facing_front": PoseDefinition(
        name="facing_front", category="standing",
        angles={"torso": 0.0, "head": 0.0, "l_arm": -42.0, "l_elbow": 78.0, "r_arm": 42.0, "r_elbow": -78.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="front",
    ),
    "three_quarter_left": PoseDefinition(
        name="three_quarter_left", category="standing",
        angles={"torso": -2.0, "head": 2.0, "l_arm": -18.0, "l_elbow": 22.0, "r_arm": 20.0, "r_elbow": 26.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 7.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="target",
    ),
    "three_quarter_right": PoseDefinition(
        name="three_quarter_right", category="standing",
        angles={"torso": 2.0, "head": -2.0, "l_arm": -20.0, "l_elbow": 26.0, "r_arm": 18.0, "r_elbow": 22.0, "l_leg": -7.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="target",
    ),
    "side_left": PoseDefinition(
        name="side_left", category="standing",
        angles={"torso": 2.0, "head": -2.0, "l_arm": -10.0, "l_elbow": 16.0, "r_arm": 12.0, "r_elbow": 18.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="target",
    ),
    "side_right": PoseDefinition(
        name="side_right", category="standing",
        angles={"torso": 2.0, "head": -2.0, "l_arm": -10.0, "l_elbow": 16.0, "r_arm": 12.0, "r_elbow": 18.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="target",
    ),
    "facing_back": PoseDefinition(
        name="facing_back", category="standing",
        angles={"torso": 0.0, "head": 0.0, "l_arm": -22.0, "l_elbow": 16.0, "r_arm": 22.0, "r_elbow": -16.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", gaze="back",
    ),
    "leaning_forward": PoseDefinition(
        name="leaning_forward", category="acting",
        angles={"torso": 32.0, "head": -12.0, "l_arm": -14.0, "l_elbow": 22.0, "r_arm": 18.0, "r_elbow": 28.0, "l_leg": -12.0, "l_knee": -14.0, "r_leg": 8.0, "r_knee": -10.0},
        l_hand="relaxed_hand", r_hand="open_hand", contact_anchor="ground", gaze="target", cog_offset=(6.0, 0.0),
    ),
    "reaching": PoseDefinition(
        name="reaching", category="acting",
        angles={"torso": 12.0, "head": 4.0, "l_arm": -16.0, "l_elbow": 22.0, "r_arm": 74.0, "r_elbow": 14.0, "l_leg": -8.0, "l_knee": -4.0, "r_leg": 10.0, "r_knee": -6.0},
        l_hand="relaxed_hand", r_hand="open_hand", contact_anchor="ground", gaze="target", cog_offset=(4.0, 0.0),
    ),
    # 2. Ngồi
    "sitting": PoseDefinition(
        name="sitting", category="sitting",
        angles={"torso": -4.0, "head": 2.0, "l_arm": -18.0, "l_elbow": 38.0, "r_arm": 28.0, "r_elbow": 54.0, "l_leg": 82.0, "l_knee": -82.0, "r_leg": 76.0, "r_knee": -76.0, "sit": True},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="seat_anchor", gaze="front",
    ),
    "sitting_work": PoseDefinition(
        name="sitting_work", category="sitting",
        angles={"torso": 7.0, "head": 9.0, "l_arm": 44.0, "l_elbow": 56.0, "r_arm": 52.0, "r_elbow": 60.0, "l_leg": 80.0, "l_knee": -80.0, "r_leg": 74.0, "r_knee": -74.0, "sit": True},
        l_hand="resting_on_table", r_hand="resting_on_table", contact_anchor="seat_anchor", limb_order="far_arm_behind", gaze="screen", cog_offset=(4.0, 0.0),
    ),
    "sitting_relaxed": PoseDefinition(
        name="sitting_relaxed", category="sitting",
        angles={"torso": -11.0, "head": 6.0, "l_arm": 22.0, "l_elbow": 46.0, "r_arm": 8.0, "r_elbow": 36.0, "l_leg": 68.0, "l_knee": -62.0, "r_leg": 62.0, "r_knee": -56.0, "sit": True},
        l_hand="relaxed_hand", r_hand="resting_on_table", contact_anchor="seat_anchor", limb_order="far_arm_behind", gaze="target", cog_offset=(-4.0, 0.0),
    ),
    "sitting_talk": PoseDefinition(
        name="sitting_talk", category="sitting",
        angles={"torso": -3.0, "head": 2.0, "l_arm": -24.0, "l_elbow": 46.0, "r_arm": 64.0, "r_elbow": 72.0, "l_leg": 82.0, "l_knee": -82.0, "r_leg": 76.0, "r_knee": -76.0, "sit": True},
        l_hand="relaxed_hand", r_hand="open_hand", contact_anchor="seat_anchor", gaze="front",
    ),
    "typing": PoseDefinition(
        name="typing", category="sitting",
        angles={"torso": 8.0, "head": 10.0, "l_arm": 48.0, "l_elbow": 54.0, "r_arm": 56.0, "r_elbow": 58.0, "l_leg": 78.0, "l_knee": -78.0, "r_leg": 74.0, "r_knee": -74.0, "sit": True},
        l_hand="typing", r_hand="typing", contact_anchor="keyboard_anchor", limb_order="far_arm_behind", gaze="screen", cog_offset=(4.0, 0.0),
    ),
    "using_mouse": PoseDefinition(
        name="using_mouse", category="sitting",
        angles={"torso": 7.0, "head": 10.0, "l_arm": 24.0, "l_elbow": 46.0, "r_arm": 48.0, "r_elbow": 66.0, "l_leg": 78.0, "l_knee": -78.0, "r_leg": 74.0, "r_knee": -74.0, "sit": True},
        l_hand="resting_on_table", r_hand="using_mouse", contact_anchor="mouse_anchor", limb_order="far_arm_behind", gaze="screen", cog_offset=(4.0, 0.0),
    ),
    # 3. Nằm & Giường / Sofa
    "sleeping_on_back": PoseDefinition(
        name="sleeping_on_back", category="lying",
        angles={"torso": -84.0, "head": 9.0, "l_arm": 162.0, "l_elbow": 18.0, "r_arm": 140.0, "r_elbow": 32.0, "l_leg": 88.0, "l_knee": -4.0, "r_leg": 86.0, "r_knee": -6.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="mattress_surface", limb_order="under_blanket", gaze="closed", bed_lying=True,
    ),
    "sleeping_on_side": PoseDefinition(
        name="sleeping_on_side", category="lying",
        angles={"torso": -82.0, "head": 12.0, "l_arm": 134.0, "l_elbow": 46.0, "r_arm": 128.0, "r_elbow": 48.0, "l_leg": 72.0, "l_knee": -32.0, "r_leg": 66.0, "r_knee": -36.0},
        l_hand="resting_hand", r_hand="resting_hand", contact_anchor="mattress_surface", limb_order="under_blanket", gaze="closed", bed_lying=True,
    ),
    "lying_on_stomach": PoseDefinition(
        name="lying_on_stomach", category="lying",
        angles={"torso": -85.0, "head": 12.0, "l_arm": 108.0, "l_elbow": 68.0, "r_arm": 116.0, "r_elbow": 64.0, "l_leg": 90.0, "l_knee": -14.0, "r_leg": 86.0, "r_knee": -18.0},
        l_hand="resting_hand", r_hand="resting_hand", contact_anchor="mattress_surface", limb_order="under_blanket", gaze="pillow", bed_lying=True,
    ),
    "lying_with_phone": PoseDefinition(
        name="lying_with_phone", category="lying",
        angles={"torso": -76.0, "head": 16.0, "l_arm": 132.0, "l_elbow": 46.0, "r_arm": 108.0, "r_elbow": 136.0, "l_leg": 86.0, "l_knee": -8.0, "r_leg": 80.0, "r_knee": -16.0},
        l_hand="relaxed_hand", r_hand="holding_phone", contact_anchor="pillow_anchor", limb_order="under_blanket", gaze="phone", bed_lying=True,
    ),
    "lying_with_book": PoseDefinition(
        name="lying_with_book", category="lying",
        angles={"torso": -74.0, "head": 14.0, "l_arm": 112.0, "l_elbow": 122.0, "r_arm": 108.0, "r_elbow": 128.0, "l_leg": 86.0, "l_knee": -8.0, "r_leg": 80.0, "r_knee": -14.0},
        l_hand="holding_book", r_hand="holding_book", contact_anchor="pillow_anchor", limb_order="under_blanket", gaze="book", bed_lying=True,
    ),
    "reclining_on_bed": PoseDefinition(
        name="reclining_on_bed", category="lying",
        angles={"torso": -22.0, "head": 10.0, "l_arm": 18.0, "l_elbow": 34.0, "r_arm": 26.0, "r_elbow": 40.0, "l_leg": 86.0, "l_knee": -4.0, "r_leg": 82.0, "r_knee": -6.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="mattress_surface", limb_order="under_blanket", gaze="front", bed_lying=True,
    ),
    "lying_on_sofa": PoseDefinition(
        name="lying_on_sofa", category="lying",
        angles={"torso": -78.0, "head": 12.0, "l_arm": 140.0, "l_elbow": 28.0, "r_arm": 162.0, "r_elbow": 24.0, "l_leg": 86.0, "l_knee": -8.0, "r_leg": 82.0, "r_knee": -12.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="seat_anchor", gaze="front", bed_lying=True,
    ),
    # 4. Di chuyển
    "walking": PoseDefinition(
        name="walking", category="locomotion",
        angles={"torso": 5.0, "head": -4.0, "l_arm": 22.0, "l_elbow": 24.0, "r_arm": -18.0, "r_elbow": 12.0, "l_leg": -22.0, "l_knee": -14.0, "r_leg": 25.0, "r_knee": -4.0},
        l_hand="relaxed_hand", r_hand="relaxed_hand", contact_anchor="ground", limb_order="far_arm_behind", gaze="travel",
    ),
    "running": PoseDefinition(
        name="running", category="locomotion",
        angles={"torso": 16.0, "head": -13.0, "l_arm": 42.0, "l_elbow": 84.0, "r_arm": -36.0, "r_elbow": 74.0, "l_leg": -36.0, "l_knee": -48.0, "r_leg": 46.0, "r_knee": -26.0},
        l_hand="fist", r_hand="fist", contact_anchor="ground", limb_order="far_arm_behind", gaze="travel", cog_offset=(6.0, 0.0),
    ),
    # 5. Cầm nắm & Sinh hoạt
    "reading": PoseDefinition(
        name="reading", category="holding",
        angles={"torso": 6.0, "head": 12.0, "l_arm": 42.0, "l_elbow": 62.0, "r_arm": 52.0, "r_elbow": 66.0, "l_leg": -6.0, "l_knee": 0.0, "r_leg": 6.0, "r_knee": 0.0},
        l_hand="holding_book", r_hand="holding_book", contact_anchor="r_hand", gaze="book",
    ),
    "drinking": PoseDefinition(
        name="drinking", category="daily",
        angles={"torso": -4.0, "head": -8.0, "l_arm": -16.0, "l_elbow": 24.0, "r_arm": 78.0, "r_elbow": 122.0, "l_leg": -5.0, "l_knee": 0.0, "r_leg": 5.0, "r_knee": 0.0},
        l_hand="relaxed_hand", r_hand="holding_cup", contact_anchor="r_hand", gaze="cup",
    ),
}


def get_pose_definition(pose_name: str) -> PoseDefinition | None:
    return CORE_20_POSE_LIBRARY.get(str(pose_name).strip().lower())


def list_core_poses() -> list[str]:
    return list(CORE_20_POSE_LIBRARY.keys())

