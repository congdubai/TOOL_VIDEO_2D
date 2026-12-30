"""Reusable Film Set Library ('set_id' & 'spots') for both 2D and 3D scenes.

Defines 7 canonical sets:
- bedroom
- living_room
- cafe
- office
- street
- park
- supermarket

Each set declares:
- 2D background template + interactive vector props + named spots
- 3D room/outdoor shell + 3D props + matching named spots
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

SUPPORTED_FILM_SETS: tuple[str, ...] = (
    "bedroom",
    "living_room",
    "cafe",
    "office",
    "street",
    "park",
    "supermarket",
)

FILM_SET_CATALOG: dict[str, dict[str, Any]] = {
    "cafe": {
        "label": "Quán cà phê",
        "background_2d": {
            "template": "cafe",
            "time_of_day": "day",
            "mood": "warm",
            "exclude_props": ["cafe_table", "chair", "coffee_mug"],
        },
        "objects_2d": [
            {
                "id": "set_chair_left",
                "type": "vector_prop",
                "prop_kind": "vector_chair",
                "x": 0.30,
                "y": 0.85,
                "scale": 1.05,
                "z_index": 2,
            },
            {
                "id": "set_chair_right",
                "type": "vector_prop",
                "prop_kind": "vector_chair",
                "x": 0.68,
                "y": 0.85,
                "scale": 1.05,
                "flip_x": True,
                "z_index": 2,
            },
            {
                "id": "set_table",
                "type": "vector_prop",
                "prop_kind": "vector_table",
                "x": 0.49,
                "y": 0.85,
                "scale": 1.15,
                "z_index": 4,
            },
            {
                "id": "set_plant",
                "type": "vector_prop",
                "prop_kind": "vector_plant",
                "x": 0.12,
                "y": 0.84,
                "scale": 0.95,
                "z_index": 1,
            },
        ],
        "spots_2d": {
            "chair_left": {
                "x": 0.30,
                "y": 0.85,
                "facing": "right",
                "pose": "sitting_talk",
                "scale": 1.05,
                "interact_with": "set_chair_left",
                "interaction": "sit_on_chair",
            },
            "chair_right": {
                "x": 0.68,
                "y": 0.85,
                "facing": "left",
                "pose": "sitting_talk",
                "scale": 1.05,
                "interact_with": "set_chair_right",
                "interaction": "sit_on_chair",
            },
            "counter": {"x": 0.84, "y": 0.85, "facing": "left", "pose": "standing", "scale": 1.02},
            "door": {"x": 0.15, "y": 0.85, "facing": "right", "pose": "standing", "scale": 1.02},
            "window": {"x": 0.22, "y": 0.85, "facing": "right", "pose": "standing", "scale": 1.02},
            "center": {"x": 0.50, "y": 0.85, "facing": "front", "pose": "standing", "scale": 1.05},
        },
        "room_3d": {
            "width": 7.8,
            "depth": 5.8,
            "height": 3.3,
            "wall_color": "#D4C4B0",
            "floor_color": "#9B7B5C",
            "rug": False,
            "window": True,
            "curtains": True,
            "curtain_color": "#7D5A44",
            "clock": True,
            "painting": True,
        },
        "objects_3d": [
            {"id": "set_counter", "type": "counter_3d", "position": [2.25, 0.0, -1.55], "color": "#7A5438"},
            {"id": "set_table", "type": "table_3d", "position": [0.0, 0.0, 0.25], "size": [1.35, 0.74, 0.80], "color": "#9C6B43"},
            {"id": "set_chair_left", "type": "chair_3d", "position": [-0.95, 0.0, 0.25], "facing": "right", "color": "#4F6D7A"},
            {"id": "set_chair_right", "type": "chair_3d", "position": [0.95, 0.0, 0.25], "facing": "left", "color": "#8C4A3E"},
            {"id": "set_door", "type": "door_3d", "position": [-3.05, 0.0, -2.75]},
            {"id": "set_plant", "type": "plant_3d", "position": [-2.15, 0.0, -2.10]},
            {"id": "set_lamp", "type": "lamp_3d", "position": [2.95, 0.0, 0.90]},
        ],
        "spots_3d": {
            "chair_left": {
                "position_3d": [-0.95, 0.0, 0.25],
                "facing": "right",
                "pose": "sitting_talk",
                "interact_with": "set_chair_left",
                "interaction": "sit_on_chair",
            },
            "chair_right": {
                "position_3d": [0.95, 0.0, 0.25],
                "facing": "left",
                "pose": "sitting_talk",
                "interact_with": "set_chair_right",
                "interaction": "sit_on_chair",
            },
            "counter": {"position_3d": [1.65, 0.0, -0.75], "facing": "left", "pose": "standing"},
            "door": {"position_3d": [-2.75, 0.0, -2.05], "facing": "right", "pose": "standing"},
            "window": {"position_3d": [-1.45, 0.0, -1.65], "facing": "right", "pose": "standing"},
            "center": {"position_3d": [0.0, 0.0, 1.15], "facing": "front", "pose": "standing"},
        },
    },
    "bedroom": {
        "label": "Phòng ngủ",
        "background_2d": {
            "template": "bedroom",
            "time_of_day": "day",
            "mood": "warm",
            "exclude_props": ["bed", "desk", "chair"],
        },
        "objects_2d": [
            {
                "id": "set_bed",
                "type": "vector_prop",
                "prop_kind": "vector_bed",
                "x": 0.30,
                "y": 0.85,
                "scale": 0.95,
                "z_index": 2,
            },
            {
                "id": "set_desk",
                "type": "vector_prop",
                "prop_kind": "vector_desk",
                "x": 0.74,
                "y": 0.85,
                "scale": 1.0,
                "z_index": 3,
            },
            {
                "id": "set_chair",
                "type": "vector_prop",
                "prop_kind": "vector_chair",
                "x": 0.62,
                "y": 0.85,
                "scale": 1.0,
                "z_index": 2,
            },
        ],
        "spots_2d": {
            "bed": {
                "x": 0.30,
                "y": 0.85,
                "facing": "right",
                "pose": "sitting",
                "scale": 1.0,
                "interact_with": "set_bed",
                "interaction": "sit_on_bed",
            },
            "bed_sleep": {
                "x": 0.30,
                "y": 0.85,
                "facing": "right",
                "pose": "sleeping",
                "scale": 1.0,
                "interact_with": "set_bed",
                "interaction": "lie_on_bed",
            },
            "desk": {
                "x": 0.62,
                "y": 0.85,
                "facing": "right",
                "pose": "sitting_work",
                "scale": 1.0,
                "interact_with": "set_desk",
                "interaction": "sit_at_desk",
            },
            "door": {"x": 0.90, "y": 0.85, "facing": "left", "pose": "standing", "scale": 1.05},
            "window": {"x": 0.48, "y": 0.85, "facing": "left", "pose": "standing", "scale": 1.05},
            "center": {"x": 0.50, "y": 0.85, "facing": "front", "pose": "standing", "scale": 1.05},
        },
        "room_3d": {
            "width": 7.4,
            "depth": 5.6,
            "height": 3.2,
            "wall_color": "#CFC6B8",
            "floor_color": "#A88B6D",
            "rug": True,
            "rug_color": "#6E8387",
            "window": True,
            "curtains": True,
            "clock": True,
            "painting": True,
        },
        "objects_3d": [
            {"id": "set_bed", "type": "bed_3d", "position": [-1.75, 0.0, -0.85]},
            {"id": "set_desk", "type": "desk_3d", "position": [1.85, 0.0, -0.80]},
            {"id": "set_chair", "type": "chair_3d", "position": [0.95, 0.0, -0.80], "facing": "right"},
            {"id": "set_bookshelf", "type": "bookshelf_3d", "position": [2.85, 0.0, -2.35]},
            {"id": "set_lamp", "type": "lamp_3d", "position": [-3.05, 0.0, -1.95]},
            {"id": "set_door", "type": "door_3d", "position": [2.95, 0.0, 1.35]},
        ],
        "spots_3d": {
            "bed": {"position_3d": [-1.30, 0.0, 0.35], "facing": "right", "pose": "standing"},
            "bed_sleep": {"position_3d": [-1.75, 0.0, -0.45], "facing": "right", "pose": "sitting_relaxed"},
            "desk": {
                "position_3d": [0.95, 0.0, -0.80],
                "facing": "right",
                "pose": "sitting_work",
                "interact_with": "set_desk",
                "interaction": "sit_at_desk",
            },
            "door": {"position_3d": [2.35, 0.0, 1.25], "facing": "left", "pose": "standing"},
            "window": {"position_3d": [-1.15, 0.0, -1.65], "facing": "front", "pose": "standing"},
            "center": {"position_3d": [0.0, 0.0, 0.60], "facing": "front", "pose": "standing"},
        },
    },
    "living_room": {
        "label": "Phòng khách",
        "background_2d": {
            "template": "living_room",
            "time_of_day": "day",
            "mood": "warm",
            "exclude_props": ["sofa", "coffee_table", "tv_stand"],
        },
        "objects_2d": [
            {
                "id": "set_sofa",
                "type": "vector_prop",
                "prop_kind": "vector_sofa",
                "x": 0.34,
                "y": 0.85,
                "scale": 1.0,
                "z_index": 2,
            },
            {
                "id": "set_tv",
                "type": "vector_prop",
                "prop_kind": "vector_tv",
                "x": 0.78,
                "y": 0.85,
                "scale": 1.0,
                "z_index": 2,
            },
            {
                "id": "set_plant",
                "type": "vector_prop",
                "prop_kind": "vector_plant",
                "x": 0.90,
                "y": 0.84,
                "scale": 0.95,
                "z_index": 1,
            },
        ],
        "spots_2d": {
            "sofa": {
                "x": 0.34,
                "y": 0.85,
                "facing": "right",
                "pose": "sofa_relax",
                "scale": 1.05,
                "interact_with": "set_sofa",
                "interaction": "sit_on_sofa",
            },
            "sofa_left": {
                "x": 0.28,
                "y": 0.85,
                "facing": "right",
                "pose": "sofa_relax",
                "scale": 1.05,
                "interact_with": "set_sofa",
                "interaction": "sit_on_sofa",
            },
            "sofa_right": {
                "x": 0.42,
                "y": 0.85,
                "facing": "left",
                "pose": "sofa_relax",
                "scale": 1.05,
                "interact_with": "set_sofa",
                "interaction": "sit_on_sofa",
            },
            "tv": {"x": 0.68, "y": 0.85, "facing": "left", "pose": "standing", "scale": 1.05},
            "door": {"x": 0.12, "y": 0.85, "facing": "right", "pose": "standing", "scale": 1.05},
            "center": {"x": 0.54, "y": 0.85, "facing": "front", "pose": "standing", "scale": 1.05},
        },
        "room_3d": {
            "width": 8.0,
            "depth": 5.8,
            "height": 3.3,
            "wall_color": "#D6CEC2",
            "floor_color": "#A38669",
            "rug": True,
            "rug_color": "#5C7680",
            "window": True,
            "curtains": True,
            "clock": True,
            "painting": True,
        },
        "objects_3d": [
            {"id": "set_sofa", "type": "sofa_3d", "position": [-1.25, 0.0, -0.75]},
            {"id": "set_table", "type": "table_3d", "position": [-1.25, 0.0, 0.70], "size": [1.30, 0.50, 0.68]},
            {"id": "set_tv_stand", "type": "tv_stand_3d", "position": [2.20, 0.0, -1.60]},
            {"id": "set_plant", "type": "plant_3d", "position": [3.15, 0.0, -2.10]},
            {"id": "set_lamp", "type": "lamp_3d", "position": [-3.05, 0.0, -1.55]},
            {"id": "set_door", "type": "door_3d", "position": [3.10, 0.0, 0.85]},
        ],
        "spots_3d": {
            "sofa": {
                "position_3d": [-1.25, 0.0, -0.75],
                "facing": "right",
                "pose": "sofa_relax",
                "interact_with": "set_sofa",
                "interaction": "sit_on_sofa",
            },
            "sofa_left": {
                "position_3d": [-1.65, 0.0, -0.75],
                "facing": "right",
                "pose": "sofa_relax",
                "interact_with": "set_sofa",
                "interaction": "sit_on_sofa",
            },
            "sofa_right": {
                "position_3d": [-0.85, 0.0, -0.75],
                "facing": "left",
                "pose": "sofa_relax",
                "interact_with": "set_sofa",
                "interaction": "sit_on_sofa",
            },
            "tv": {"position_3d": [1.35, 0.0, -0.45], "facing": "left", "pose": "standing"},
            "door": {"position_3d": [2.45, 0.0, 0.85], "facing": "left", "pose": "standing"},
            "center": {"position_3d": [0.35, 0.0, 0.75], "facing": "front", "pose": "standing"},
        },
    },
    "office": {
        "label": "Văn phòng",
        "background_2d": {
            "template": "office",
            "time_of_day": "day",
            "mood": "cool",
            "exclude_props": ["desk", "office_chair", "laptop"],
        },
        "objects_2d": [
            {
                "id": "set_desk",
                "type": "vector_prop",
                "prop_kind": "vector_desk",
                "x": 0.56,
                "y": 0.85,
                "scale": 1.12,
                "z_index": 3,
            },
            {
                "id": "set_chair",
                "type": "vector_prop",
                "prop_kind": "vector_chair",
                "x": 0.42,
                "y": 0.85,
                "scale": 1.12,
                "z_index": 2,
            },
            {
                "id": "set_plant",
                "type": "vector_prop",
                "prop_kind": "vector_plant",
                "x": 0.88,
                "y": 0.84,
                "scale": 0.98,
                "z_index": 1,
            },
        ],
        "spots_2d": {
            "desk": {
                "x": 0.42,
                "y": 0.85,
                "facing": "right",
                "pose": "typing",
                "scale": 1.10,
                "interact_with": "set_desk",
                "interaction": "sit_at_desk",
            },
            "visitor": {"x": 0.76, "y": 0.85, "facing": "left", "pose": "standing", "scale": 1.08},
            "door": {"x": 0.14, "y": 0.85, "facing": "right", "pose": "standing", "scale": 1.08},
            "window": {"x": 0.25, "y": 0.85, "facing": "right", "pose": "standing", "scale": 1.08},
            "center": {"x": 0.50, "y": 0.85, "facing": "front", "pose": "standing", "scale": 1.08},
        },
        "room_3d": {
            "width": 7.8,
            "depth": 5.6,
            "height": 3.3,
            "wall_color": "#C8CFD4",
            "floor_color": "#8E857A",
            "rug": True,
            "rug_color": "#4F6272",
            "window": True,
            "curtains": False,
            "clock": True,
            "painting": True,
        },
        "objects_3d": [
            {"id": "set_desk", "type": "desk_3d", "position": [0.45, 0.0, -0.30]},
            {"id": "set_chair", "type": "chair_3d", "position": [-0.55, 0.0, -0.30], "facing": "right"},
            {"id": "set_bookshelf", "type": "bookshelf_3d", "position": [2.75, 0.0, -2.30]},
            {"id": "set_plant", "type": "plant_3d", "position": [-2.75, 0.0, -2.10]},
            {"id": "set_door", "type": "door_3d", "position": [-3.05, 0.0, 0.90]},
        ],
        "spots_3d": {
            "desk": {
                "position_3d": [-0.55, 0.0, -0.30],
                "facing": "right",
                "pose": "typing",
                "interact_with": "set_desk",
                "interaction": "sit_at_desk",
            },
            "visitor": {"position_3d": [1.85, 0.0, 0.25], "facing": "left", "pose": "standing"},
            "door": {"position_3d": [-2.45, 0.0, 0.90], "facing": "right", "pose": "standing"},
            "window": {"position_3d": [-1.20, 0.0, -1.70], "facing": "right", "pose": "standing"},
            "center": {"position_3d": [0.20, 0.0, 1.10], "facing": "front", "pose": "standing"},
        },
    },
    "street": {
        "label": "Đường phố",
        "background_2d": {
            "template": "street",
            "time_of_day": "day",
            "mood": "warm",
        },
        "objects_2d": [],
        "spots_2d": {
            "left": {"x": 0.24, "y": 0.86, "facing": "right", "pose": "standing", "scale": 1.02},
            "center": {"x": 0.50, "y": 0.86, "facing": "front", "pose": "standing", "scale": 1.02},
            "right": {"x": 0.76, "y": 0.86, "facing": "left", "pose": "standing", "scale": 1.02},
            "crosswalk": {"x": 0.42, "y": 0.86, "facing": "right", "pose": "walking", "scale": 1.02},
            "lamp": {"x": 0.18, "y": 0.86, "facing": "right", "pose": "standing", "scale": 1.02},
        },
        "room_3d": {
            "outdoor": True,
            "ground_mode": "street",
            "width": 11.0,
            "depth": 8.0,
            "height": 4.2,
            "sky_color": "#9EC5DE",
            "floor_color": "#5C636E",
        },
        "objects_3d": [
            {"id": "set_streetlamp_1", "type": "streetlamp_3d", "position": [-2.80, 0.0, -2.40]},
            {"id": "set_streetlamp_2", "type": "streetlamp_3d", "position": [2.80, 0.0, -2.40]},
            {"id": "set_bench", "type": "bench_3d", "position": [-1.25, 0.0, -2.05]},
            {"id": "set_tree_1", "type": "tree_3d", "position": [3.55, 0.0, -2.90]},
            {"id": "set_tree_2", "type": "tree_3d", "position": [-3.65, 0.0, -2.90]},
        ],
        "spots_3d": {
            "left": {"position_3d": [-1.55, 0.0, 0.20], "facing": "right", "pose": "standing"},
            "center": {"position_3d": [0.0, 0.0, 0.30], "facing": "front", "pose": "standing"},
            "right": {"position_3d": [1.55, 0.0, 0.20], "facing": "left", "pose": "standing"},
            "crosswalk": {"position_3d": [-0.60, 0.0, 1.15], "facing": "right", "pose": "walking"},
            "lamp": {"position_3d": [-2.35, 0.0, -1.65], "facing": "right", "pose": "standing"},
        },
    },
    "park": {
        "label": "Công viên",
        "background_2d": {
            "template": "park",
            "time_of_day": "day",
            "mood": "warm",
        },
        "objects_2d": [],
        "spots_2d": {
            "bench_left": {"x": 0.34, "y": 0.85, "facing": "right", "pose": "sitting_relaxed", "scale": 1.02},
            "bench_right": {"x": 0.66, "y": 0.85, "facing": "left", "pose": "sitting_relaxed", "scale": 1.02},
            "path_left": {"x": 0.24, "y": 0.87, "facing": "right", "pose": "standing", "scale": 1.02},
            "path_right": {"x": 0.76, "y": 0.87, "facing": "left", "pose": "standing", "scale": 1.02},
            "center": {"x": 0.50, "y": 0.87, "facing": "front", "pose": "standing", "scale": 1.02},
        },
        "room_3d": {
            "outdoor": True,
            "ground_mode": "park",
            "width": 11.5,
            "depth": 8.2,
            "height": 4.2,
            "sky_color": "#9BCBE3",
            "floor_color": "#6EA362",
        },
        "objects_3d": [
            {"id": "set_bench", "type": "bench_3d", "position": [0.0, 0.0, -1.15]},
            {"id": "set_tree_1", "type": "tree_3d", "position": [-3.05, 0.0, -2.55]},
            {"id": "set_tree_2", "type": "tree_3d", "position": [3.05, 0.0, -2.40]},
            {"id": "set_streetlamp", "type": "streetlamp_3d", "position": [1.85, 0.0, -1.85]},
        ],
        "spots_3d": {
            "bench_left": {"position_3d": [-0.45, 0.0, -0.85], "facing": "right", "pose": "sitting_relaxed"},
            "bench_right": {"position_3d": [0.45, 0.0, -0.85], "facing": "left", "pose": "sitting_relaxed"},
            "path_left": {"position_3d": [-1.55, 0.0, 0.65], "facing": "right", "pose": "standing"},
            "path_right": {"position_3d": [1.55, 0.0, 0.65], "facing": "left", "pose": "standing"},
            "center": {"position_3d": [0.0, 0.0, 0.70], "facing": "front", "pose": "standing"},
        },
    },
    "supermarket": {
        "label": "Siêu thị",
        "background_2d": {
            "template": "supermarket",
            "time_of_day": "day",
            "mood": "cool",
        },
        "objects_2d": [],
        "spots_2d": {
            "aisle_left": {"x": 0.28, "y": 0.86, "facing": "right", "pose": "standing", "scale": 1.05},
            "aisle_right": {"x": 0.70, "y": 0.86, "facing": "left", "pose": "standing", "scale": 1.05},
            "checkout": {"x": 0.80, "y": 0.86, "facing": "left", "pose": "standing", "scale": 1.05},
            "door": {"x": 0.14, "y": 0.86, "facing": "right", "pose": "standing", "scale": 1.05},
            "center": {"x": 0.50, "y": 0.86, "facing": "front", "pose": "standing", "scale": 1.05},
        },
        "room_3d": {
            "width": 8.8,
            "depth": 6.4,
            "height": 3.5,
            "wall_color": "#DCE2E6",
            "floor_color": "#C4C9CE",
            "rug": False,
            "window": False,
            "curtains": False,
            "clock": True,
            "painting": False,
        },
        "objects_3d": [
            {"id": "set_shelf_1", "type": "shelf_3d", "position": [-2.35, 0.0, -1.75]},
            {"id": "set_shelf_2", "type": "shelf_3d", "position": [0.0, 0.0, -2.05]},
            {"id": "set_checkout", "type": "counter_3d", "variant": "checkout", "position": [2.55, 0.0, -0.65], "color": "#4E6E81"},
            {"id": "set_cart", "type": "shopping_cart_3d", "position": [-0.85, 0.0, 0.45]},
            {"id": "set_door", "type": "door_3d", "position": [-3.40, 0.0, 1.35]},
        ],
        "spots_3d": {
            "aisle_left": {"position_3d": [-1.45, 0.0, 0.35], "facing": "right", "pose": "standing"},
            "aisle_right": {"position_3d": [0.95, 0.0, 0.35], "facing": "left", "pose": "standing"},
            "checkout": {"position_3d": [1.85, 0.0, 0.15], "facing": "right", "pose": "standing"},
            "door": {"position_3d": [-2.75, 0.0, 1.25], "facing": "right", "pose": "standing"},
            "center": {"position_3d": [0.0, 0.0, 0.85], "facing": "front", "pose": "standing"},
        },
    },
}


def get_set_spots(set_id: str, space: str = "2d") -> dict[str, dict[str, Any]]:
    """Return the spots dictionary for a given set_id and space ('2d' or '3d')."""
    spec = FILM_SET_CATALOG.get(str(set_id or "").strip().lower())
    if not spec:
        return {}
    key = "spots_3d" if str(space or "2d").strip().lower() == "3d" else "spots_2d"
    return spec.get(key, {})


def expand_film_set(scene: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow-expanded copy of `scene` with set background, props, and character spots resolved.

    Does NOT mutate `scene`. Returns `scene` unchanged if `set_id` is absent or unknown.
    """
    raw_sid = scene.get("set_id")
    if not raw_sid:
        return scene
    sid = str(raw_sid).strip().lower()
    spec = FILM_SET_CATALOG.get(sid)
    if spec is None:
        return scene

    out = dict(scene)
    space = str(scene.get("space", "2d")).strip().lower()

    if space == "3d":
        base_room = deepcopy(spec.get("room_3d", {}))
        if isinstance(scene.get("room_3d"), dict):
            base_room.update(scene["room_3d"])
        out["room_3d"] = base_room

        existing_3d = list(scene.get("objects_3d") or [])
        existing_ids = {str(o.get("id")) for o in existing_3d if isinstance(o, dict) and o.get("id")}
        merged_3d = [
            deepcopy(o) for o in spec.get("objects_3d", [])
            if str(o.get("id", "")) not in existing_ids
        ] + [deepcopy(o) for o in existing_3d]
        out["objects_3d"] = merged_3d
    else:
        if not scene.get("background") and not scene.get("background_color") and not scene.get("setting"):
            out["background"] = deepcopy(spec.get("background_2d", {}))
        existing_2d = list(scene.get("objects") or [])
        existing_ids = {str(o.get("id")) for o in existing_2d if isinstance(o, dict) and o.get("id")}
        merged_2d = [
            deepcopy(o) for o in spec.get("objects_2d", [])
            if str(o.get("id", "")) not in existing_ids
        ] + [deepcopy(o) for o in existing_2d]
        out["objects"] = merged_2d

    spots = get_set_spots(sid, space=space)
    raw_chars = scene.get("characters")
    if isinstance(raw_chars, list) and spots:
        new_chars: list[Any] = []
        for ch in raw_chars:
            if not isinstance(ch, dict):
                new_chars.append(ch)
                continue
            sp_name = ch.get("spot")
            if not sp_name:
                new_chars.append(ch)
                continue
            sp_cfg = spots.get(str(sp_name).strip().lower())
            if not sp_cfg:
                new_chars.append(ch)
                continue
            merged_ch = deepcopy(ch)
            if space == "3d":
                if "position_3d" not in merged_ch and "position" not in merged_ch and "position_3d" in sp_cfg:
                    merged_ch["position_3d"] = list(sp_cfg["position_3d"])
            else:
                if "x" not in merged_ch and "position" not in merged_ch and "x" in sp_cfg:
                    merged_ch["x"] = sp_cfg["x"]
                if "y" not in merged_ch and "position" not in merged_ch and "y" in sp_cfg:
                    merged_ch["y"] = sp_cfg["y"]
                if "scale" not in merged_ch and "scale" in sp_cfg:
                    merged_ch["scale"] = sp_cfg["scale"]
            if "facing" not in merged_ch and "facing" in sp_cfg:
                merged_ch["facing"] = sp_cfg["facing"]
            if "pose" not in merged_ch and "pose" in sp_cfg:
                merged_ch["pose"] = sp_cfg["pose"]
            if "interact_with" not in merged_ch and "interact_with" in sp_cfg:
                merged_ch["interact_with"] = sp_cfg["interact_with"]
            if "interaction" not in merged_ch and "interaction" in sp_cfg:
                merged_ch["interaction"] = sp_cfg["interaction"]
            new_chars.append(merged_ch)
        out["characters"] = new_chars

    return out

