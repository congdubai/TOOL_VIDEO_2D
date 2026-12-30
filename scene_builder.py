"""Engine dựng nền vector 6 lớp RGBA từ template + thư viện props/, có cache theo hash."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cairo
from PIL import Image, ImageDraw, ImageFont

import config
import props as props_lib
import style as style_lib
from props import LightSource, OccluderBox, SeatAnchor, StandAnchor
from style import RgbColor, StyleContext

LAYER_NAMES: tuple[str, ...] = (
    "backdrop",
    "floor",
    "windows_decor",
    "mid",
    "foreground",
    "lighting",
)

TEMPLATE_CATALOG: dict[str, str] = {
    "office": "Văn phòng làm việc (bàn làm việc, ghế xoay, laptop/màn hình, cửa sổ thành phố, biểu đồ, cây cảnh)",
    "living_room": "Phòng khách (sofa, bàn cà phê, kệ TV, thảm, đèn sàn, hộp pizza/cốc, cửa sổ)",
    "bedroom": "Phòng ngủ (giường bed_1, bàn học/laptop, đèn bàn, cửa sổ, tủ sách, thảm)",
    "kitchen": "Nhà bếp (tủ bếp, bàn ăn/bàn cafe, ghế chair_1/chair_2, cốc, cửa sổ)",
    "cafe": "Quán cà phê (bàn cafe_table_1, ghế chair_1/chair_2, cửa sổ lớn, cây cảnh, đèn)",
    "street": "Đường phố ngoài trời (trời theo giờ, nhà phố, xe hơi, cột đèn đường, cây xanh)",
    "park": "Công viên (trời theo giờ, thảm cỏ, lối đi, ghế đá bench_1/bench_2, cây xanh, cột đèn)",
    "classroom": "Lớp học (bảng trắng, đồng hồ, cửa sổ, bàn học sinh school_desk, ghế)",
    "rooftop": "Sân thượng thành phố (bầu trời, tòa nhà xa, lan can, ghế đá/cây cảnh)",
    "supermarket": "Siêu thị (kệ hàng nhiều tầng, biển lối đi, sàn gạch sáng, quầy thu ngân)",
    "empty_void": "Nền tối giản phẳng theo bảng màu (tập trung nhân vật, không đồ vật)",
}


@dataclass
class SceneBuildResult:
    """Kết quả dựng nền 6 lớp kèm thông số anchor để ghép nhân vật."""

    width: int
    height: int
    layers: dict[str, Image.Image]
    ground_y: float
    seat_anchors: list[SeatAnchor]
    stand_anchors: list[StandAnchor]
    door_anchor: tuple[float, float] | None
    occluders: list[OccluderBox]
    light_dir: tuple[float, float]
    light_color: RgbColor
    cache_key: str

    @property
    def ground_y_norm(self) -> float:
        return self.ground_y / max(1, self.height)


def _compute_scene_hash(
    template: str,
    bg_w: int,
    bg_h: int,
    palette_name: str,
    time_of_day: str,
    weather: str,
    mood: str,
    prop_list: list[str] | None,
    seed: int,
    style_hash: str,
    exclude_props: list[str] | None = None,
) -> str:
    payload = json.dumps(
        {
            "v": "3.2",
            "template": template,
            "size": [bg_w, bg_h],
            "palette": palette_name,
            "time_of_day": time_of_day,
            "weather": weather,
            "mood": mood,
            "props": prop_list if prop_list is not None else [],
            "exclude_props": sorted(set(exclude_props or [])),
            "seed": seed,
            "style": style_hash,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def _load_from_cache(cache_dir: Path, cache_key: str) -> SceneBuildResult | None:
    meta_path = cache_dir / "meta.json"
    if not meta_path.exists():
        return None
    for lname in LAYER_NAMES:
        if not (cache_dir / f"{lname}.png").exists():
            return None

    meta: dict[str, Any] = json.loads(meta_path.read_text(encoding="utf-8"))
    layers: dict[str, Image.Image] = {}
    for lname in LAYER_NAMES:
        with Image.open(cache_dir / f"{lname}.png") as im:
            layers[lname] = im.convert("RGBA")

    return SceneBuildResult(
        width=int(meta["width"]),
        height=int(meta["height"]),
        layers=layers,
        ground_y=float(meta["ground_y"]),
        seat_anchors=[SeatAnchor(**s) for s in meta.get("seat_anchors", [])],
        stand_anchors=[StandAnchor(**s) for s in meta.get("stand_anchors", [])],
        door_anchor=tuple(meta["door_anchor"]) if meta.get("door_anchor") else None,
        occluders=[OccluderBox(**o) for o in meta.get("occluders", [])],
        light_dir=(float(meta["light_dir"][0]), float(meta["light_dir"][1])),
        light_color=(
            int(meta["light_color"][0]),
            int(meta["light_color"][1]),
            int(meta["light_color"][2]),
        ),
        cache_key=cache_key,
    )


def _save_to_cache(cache_dir: Path, result: SceneBuildResult) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    for lname, img in result.layers.items():
        img.save(cache_dir / f"{lname}.png", format="PNG")
    meta = {
        "width": result.width,
        "height": result.height,
        "ground_y": result.ground_y,
        "seat_anchors": [s.__dict__ for s in result.seat_anchors],
        "stand_anchors": [s.__dict__ for s in result.stand_anchors],
        "door_anchor": list(result.door_anchor) if result.door_anchor else None,
        "occluders": [o.__dict__ for o in result.occluders],
        "light_dir": list(result.light_dir),
        "light_color": list(result.light_color),
    }
    (cache_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def _draw_room_backdrop_and_floor(
    backdrop_ctx: cairo.Context,
    floor_ctx: cairo.Context,
    w: int,
    h: int,
    horizon_y: float,
    st: StyleContext,
    palette: dict[str, RgbColor],
) -> None:
    # Tường
    style_lib.set_source_rgb(backdrop_ctx, palette["wall"])
    backdrop_ctx.rectangle(0, 0, w, horizon_y)
    backdrop_ctx.fill()

    # Len chân tường (baseboard)
    trim_h = max(14.0, h * 0.022)
    style_lib.draw_filled_outlined_rect(
        backdrop_ctx,
        -4,
        horizon_y - trim_h,
        w + 8,
        trim_h,
        palette["wall_trim"],
        st,
        radius=0.0,
        detail=True,
        shadow_strip=None,
    )

    # Sàn nhà + ván sàn
    floor_h = h - horizon_y
    style_lib.set_source_rgb(floor_ctx, palette["floor"])
    floor_ctx.rectangle(0, horizon_y, w, floor_h)
    floor_ctx.fill()

    style_lib.set_source_rgb(floor_ctx, palette["floor_accent"])
    floor_ctx.set_line_width(st.outline_detail)
    rows = 4
    for i in range(1, rows):
        ly = horizon_y + floor_h * (i / rows)
        floor_ctx.move_to(0, ly)
        floor_ctx.line_to(w, ly)
        floor_ctx.stroke()

    style_lib.draw_line(floor_ctx, 0, horizon_y, w, horizon_y, st, detail=False)


def _draw_lighting_layer(
    ctx: cairo.Context,
    w: int,
    h: int,
    st: StyleContext,
    time_of_day: str,
    mood: str,
    lights: list[LightSource],
) -> tuple[tuple[float, float], RgbColor]:
    tcfg = st.get_time_settings(time_of_day)
    ambient_rgb = tuple(tcfg["ambient_tint"])
    ambient_alpha = float(tcfg["ambient_alpha"])

    # Điều chỉnh nhẹ theo mood
    if mood == "dim":
        ambient_alpha = min(0.50, ambient_alpha + 0.12)
    elif mood == "cool" and time_of_day == "day":
        ambient_rgb = (210, 230, 255)
        ambient_alpha = 0.06
    elif mood == "warm" and time_of_day == "day":
        ambient_rgb = (255, 240, 210)
        ambient_alpha = 0.04

    if ambient_alpha > 0.0:
        style_lib.set_source_rgb(ctx, ambient_rgb, alpha=ambient_alpha)
        ctx.rectangle(0, 0, w, h)
        ctx.fill()

    # Nguồn sáng từ cửa sổ và đèn
    lamp_alpha = float(tcfg["lamp_glow_alpha"])
    for src in lights:
        alpha = lamp_alpha * src.intensity
        if alpha <= 0.02:
            continue
        pat = cairo.RadialGradient(src.x, src.y, src.radius * 0.05, src.x, src.y, src.radius)
        r, g, b = src.color
        pat.add_color_stop_rgba(0.0, r / 255.0, g / 255.0, b / 255.0, min(0.65, alpha))
        pat.add_color_stop_rgba(1.0, r / 255.0, g / 255.0, b / 255.0, 0.0)
        ctx.set_source(pat)
        ctx.arc(src.x, src.y, src.radius, 0, 6.283)
        ctx.fill()

    ldir = tcfg.get("light_dir", [0.6, -0.8])
    return (float(ldir[0]), float(ldir[1])), (int(ambient_rgb[0]), int(ambient_rgb[1]), int(ambient_rgb[2]))


def _build_office_scene(
    ctxs: dict[str, cairo.Context],
    w: int,
    h: int,
    st: StyleContext,
    palette: dict[str, RgbColor],
    time_of_day: str,
    prop_list: list[str] | None,
    seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    rng = random.Random(seed)
    horizon_y = h * 0.72
    ground_y = h * 0.85
    _draw_room_backdrop_and_floor(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, palette)

    seats: list[SeatAnchor] = []
    stands: list[StandAnchor] = []
    occluders: list[OccluderBox] = []
    lights: list[LightSource] = []

    active = set(prop_list) if prop_list is not None else {
        "window_city", "wall_chart", "desk", "office_chair",
        "laptop", "monitor", "coffee_mug", "potted_plant", "bookshelf", "rug",
    }
    if "desk" in active:
        active.add("office_chair")

    flip = (seed % 2 == 1)
    win_x = w * (0.14 if not flip else 0.56)
    chart_x = w * (0.58 if not flip else 0.16)

    if "rug" in active:
        props_lib.draw_prop("rug", ctxs["floor"], w * 0.24, ground_y - h * 0.03, w * 0.52, h * 0.14, st, palette)

    if "window_city" in active:
        res = props_lib.draw_prop("window_city", ctxs["windows_decor"], win_x, h * 0.14, w * 0.26, h * 0.34, st, palette, time_name=time_of_day)
        lights.extend(res.light_sources)

    if "wall_chart" in active:
        props_lib.draw_prop("wall_chart", ctxs["windows_decor"], chart_x, h * 0.18, w * 0.20, h * 0.22, st, palette)

    if "bookshelf" in active:
        bs_x = w * (0.80 if not flip else 0.06)
        props_lib.draw_prop("bookshelf", ctxs["mid"], bs_x, ground_y - h * 0.44, w * 0.14, h * 0.44, st, palette)

    if "potted_plant" in active:
        pl_x = w * (0.07 if not flip else 0.83) + rng.uniform(-10, 10)
        props_lib.draw_prop("potted_plant", ctxs["mid"], pl_x, ground_y - h * 0.28, w * 0.09, h * 0.28, st, palette)

    # Bàn làm việc + ghế văn phòng ở trung tâm
    desk_w, desk_h = w * 0.32, h * 0.165
    desk_x = w * 0.30
    desk_y = ground_y - desk_h

    if "office_chair" in active:
        chair_w, chair_h = w * 0.12, h * 0.27
        chair_x = desk_x + desk_w * 0.14
        chair_y = ground_y - chair_h
        res = props_lib.draw_prop(
            "office_chair",
            ctxs["mid"],
            chair_x,
            chair_y,
            chair_w,
            chair_h,
            st,
            palette,
            facing="right",
            anchor_id="office_chair_1",
            fg_ctx=ctxs["foreground"],
        )
        seats.extend(res.seat_anchors)
        occluders.extend(res.occluders)

    if "desk" in active:
        res = props_lib.draw_prop(
            "desk",
            ctxs["mid"],
            desk_x,
            desk_y,
            desk_w,
            desk_h,
            st,
            palette,
            anchor_id="desk_1",
            fg_ctx=ctxs["foreground"],
        )
        occluders.extend(res.occluders)

    if "laptop" in active:
        res = props_lib.draw_prop("laptop", ctxs["foreground"], desk_x + desk_w * 0.34, desk_y - h * 0.055, w * 0.065, h * 0.055, st, palette, facing="left")
        lights.extend(res.light_sources)

    if "monitor" in active:
        res = props_lib.draw_prop("monitor", ctxs["foreground"], desk_x + desk_w * 0.60, desk_y - h * 0.10, w * 0.09, h * 0.10, st, palette)
        lights.extend(res.light_sources)

    if "coffee_mug" in active:
        props_lib.draw_prop("coffee_mug", ctxs["foreground"], desk_x + desk_w * 0.10, desk_y - h * 0.04, w * 0.022, h * 0.04, st, palette)

    stands.extend([
        StandAnchor(id="desk_front", x=desk_x + desk_w * 1.12, y=ground_y, facing="left"),
        StandAnchor(id="center", x=w * 0.50, y=ground_y, facing="right"),
        StandAnchor(id="left", x=w * 0.22, y=ground_y, facing="right"),
        StandAnchor(id="right", x=w * 0.78, y=ground_y, facing="left"),
    ])
    return ground_y, seats, stands, occluders, lights


def _build_living_room_scene(
    ctxs: dict[str, cairo.Context],
    w: int,
    h: int,
    st: StyleContext,
    palette: dict[str, RgbColor],
    time_of_day: str,
    prop_list: list[str] | None,
    seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    rng = random.Random(seed)
    horizon_y = h * 0.72
    ground_y = h * 0.85
    _draw_room_backdrop_and_floor(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, palette)

    seats: list[SeatAnchor] = []
    stands: list[StandAnchor] = []
    occluders: list[OccluderBox] = []
    lights: list[LightSource] = []

    active = set(prop_list) if prop_list is not None else {
        "window_city", "wall_chart", "sofa", "coffee_table",
        "tv_stand", "floor_lamp", "potted_plant", "rug", "pizza_box", "coffee_mug",
    }

    if "rug" in active:
        props_lib.draw_prop("rug", ctxs["floor"], w * 0.22, ground_y - h * 0.03, w * 0.54, h * 0.14, st, palette)

    if "window_city" in active:
        res = props_lib.draw_prop("window_city", ctxs["windows_decor"], w * 0.18, h * 0.14, w * 0.25, h * 0.34, st, palette, time_name=time_of_day)
        lights.extend(res.light_sources)

    if "wall_chart" in active:
        props_lib.draw_prop("wall_chart", ctxs["windows_decor"], w * 0.50, h * 0.18, w * 0.16, h * 0.18, st, palette)

    if "floor_lamp" in active:
        res = props_lib.draw_prop("floor_lamp", ctxs["mid"], w * 0.08, ground_y - h * 0.48, w * 0.09, h * 0.48, st, palette)
        lights.extend(res.light_sources)

    if "sofa" in active:
        sofa_w, sofa_h = w * 0.38, h * 0.27
        sofa_x = w * 0.22 + rng.uniform(-12, 12)
        sofa_y = ground_y - sofa_h
        res = props_lib.draw_prop(
            "sofa",
            ctxs["mid"],
            sofa_x,
            sofa_y,
            sofa_w,
            sofa_h,
            st,
            palette,
            anchor_id="sofa",
            fg_ctx=ctxs["foreground"],
        )
        seats.extend(res.seat_anchors)
        occluders.extend(res.occluders)

    if "coffee_table" in active:
        ct_w, ct_h = w * 0.22, h * 0.12
        ct_x = w * 0.30
        ct_y = ground_y - ct_h + h * 0.02
        res = props_lib.draw_prop(
            "coffee_table",
            ctxs["mid"],
            ct_x,
            ct_y,
            ct_w,
            ct_h,
            st,
            palette,
            anchor_id="coffee_table_1",
            fg_ctx=ctxs["foreground"],
        )
        occluders.extend(res.occluders)
        if "pizza_box" in active:
            props_lib.draw_prop("pizza_box", ctxs["foreground"], ct_x + ct_w * 0.18, ct_y - h * 0.04, w * 0.07, h * 0.04, st, palette)
        if "coffee_mug" in active:
            props_lib.draw_prop("coffee_mug", ctxs["foreground"], ct_x + ct_w * 0.65, ct_y - h * 0.04, w * 0.024, h * 0.04, st, palette)

    if "tv_stand" in active:
        props_lib.draw_prop("tv_stand", ctxs["mid"], w * 0.68, ground_y - h * 0.32, w * 0.22, h * 0.32, st, palette)

    if "potted_plant" in active:
        props_lib.draw_prop("potted_plant", ctxs["mid"], w * 0.90, ground_y - h * 0.26, w * 0.08, h * 0.26, st, palette)

    stands.extend([
        StandAnchor(id="center", x=w * 0.56, y=ground_y, facing="left"),
        StandAnchor(id="left", x=w * 0.16, y=ground_y, facing="right"),
        StandAnchor(id="right", x=w * 0.72, y=ground_y, facing="left"),
    ])
    return ground_y, seats, stands, occluders, lights


def _draw_outdoor_sky_and_ground(
    backdrop_ctx: cairo.Context,
    floor_ctx: cairo.Context,
    w: int,
    h: int,
    horizon_y: float,
    st: StyleContext,
    time_of_day: str,
    ground_rgb: RgbColor,
    sidewalk_rgb: RgbColor | None = None,
) -> None:
    tcfg = st.get_time_settings(time_of_day)
    sky_top = tuple(tcfg["sky_top"])
    sky_bot = tuple(tcfg["sky_bottom"])
    pat = cairo.LinearGradient(0, 0, 0, horizon_y)
    pat.add_color_stop_rgb(0.0, sky_top[0] / 255.0, sky_top[1] / 255.0, sky_top[2] / 255.0)
    pat.add_color_stop_rgb(1.0, sky_bot[0] / 255.0, sky_bot[1] / 255.0, sky_bot[2] / 255.0)
    backdrop_ctx.set_source(pat)
    backdrop_ctx.rectangle(0, 0, w, horizon_y)
    backdrop_ctx.fill()

    style_lib.set_source_rgb(floor_ctx, ground_rgb)
    floor_ctx.rectangle(0, horizon_y, w, h - horizon_y)
    floor_ctx.fill()
    if sidewalk_rgb is not None:
        style_lib.set_source_rgb(floor_ctx, sidewalk_rgb)
        floor_ctx.rectangle(0, horizon_y, w, (h - horizon_y) * 0.42)
        floor_ctx.fill()
        style_lib.draw_line(floor_ctx, 0, horizon_y + (h - horizon_y) * 0.42, w, horizon_y + (h - horizon_y) * 0.42, st, detail=True)
    style_lib.draw_line(floor_ctx, 0, horizon_y, w, horizon_y, st, detail=False)


def _default_stands(w: int, ground_y: float) -> list[StandAnchor]:
    return [
        StandAnchor(id="left", x=w * 0.22, y=ground_y, facing="right"),
        StandAnchor(id="center", x=w * 0.50, y=ground_y, facing="right"),
        StandAnchor(id="right", x=w * 0.78, y=ground_y, facing="left"),
    ]


def _build_bedroom_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del seed
    horizon_y, ground_y = h * 0.72, h * 0.85
    _draw_room_backdrop_and_floor(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, palette)
    seats: list[SeatAnchor] = []
    occluders: list[OccluderBox] = []
    lights: list[LightSource] = []

    active = set(prop_list) if prop_list is not None else {
        "rug", "window_city", "wall_chart", "bed", "desk", "desk_lamp", "laptop",
    }
    if "rug" in active:
        props_lib.draw_prop("rug", ctxs["floor"], w * 0.28, ground_y - h * 0.03, w * 0.46, h * 0.13, st, palette)
    if "window_city" in active:
        lights.extend(props_lib.draw_prop("window_city", ctxs["windows_decor"], w * 0.54, h * 0.14, w * 0.24, h * 0.32, st, palette, time_name=time_of_day).light_sources)
    if "wall_chart" in active:
        props_lib.draw_prop("wall_chart", ctxs["windows_decor"], w * 0.18, h * 0.20, w * 0.16, h * 0.18, st, palette)
    if "bed" in active:
        bed_res = props_lib.draw_prop("bed", ctxs["mid"], w * 0.12, ground_y - h * 0.26, w * 0.34, h * 0.26, st, palette, anchor_id="bed_1")
        seats.extend(bed_res.seat_anchors)
    if "desk" in active:
        desk_res = props_lib.draw_prop("desk", ctxs["mid"], w * 0.58, ground_y - h * 0.165, w * 0.28, h * 0.165, st, palette, fg_ctx=ctxs["foreground"])
        occluders.extend(desk_res.occluders)
        if "desk_lamp" in active:
            lights.extend(props_lib.draw_prop("desk_lamp", ctxs["foreground"], w * 0.76, ground_y - h * 0.265, w * 0.06, h * 0.10, st, palette).light_sources)
        if "laptop" in active:
            props_lib.draw_prop("laptop", ctxs["foreground"], w * 0.64, ground_y - h * 0.22, w * 0.06, h * 0.055, st, palette)
    return ground_y, seats, _default_stands(w, ground_y), occluders, lights


def _build_kitchen_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del seed
    horizon_y, ground_y = h * 0.72, h * 0.85
    _draw_room_backdrop_and_floor(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, palette)
    seats: list[SeatAnchor] = []
    occluders: list[OccluderBox] = []
    lights: list[LightSource] = []

    active = set(prop_list) if prop_list is not None else {
        "window_city", "wall_clock", "kitchen_counter", "chair", "cafe_table", "coffee_mug", "soda_can",
    }
    if "window_city" in active:
        lights.extend(props_lib.draw_prop("window_city", ctxs["windows_decor"], w * 0.18, h * 0.15, w * 0.22, h * 0.28, st, palette, time_name=time_of_day).light_sources)
    if "wall_clock" in active:
        props_lib.draw_prop("wall_clock", ctxs["windows_decor"], w * 0.50, h * 0.16, w * 0.08, w * 0.08, st, palette)
    if "kitchen_counter" in active:
        kc = props_lib.draw_prop("kitchen_counter", ctxs["mid"], w * 0.08, ground_y - h * 0.24, w * 0.34, h * 0.24, st, palette, fg_ctx=ctxs["foreground"])
        occluders.extend(kc.occluders)
    if "chair" in active:
        seats.extend(props_lib.draw_prop("chair", ctxs["mid"], w * 0.52, ground_y - h * 0.22, w * 0.09, h * 0.22, st, palette, facing="right", anchor_id="chair_1").seat_anchors)
        seats.extend(props_lib.draw_prop("chair", ctxs["mid"], w * 0.76, ground_y - h * 0.22, w * 0.09, h * 0.22, st, palette, facing="left", anchor_id="chair_2").seat_anchors)
    if "cafe_table" in active:
        ct = props_lib.draw_prop("cafe_table", ctxs["mid"], w * 0.60, ground_y - h * 0.20, w * 0.17, h * 0.20, st, palette, fg_ctx=ctxs["foreground"])
        occluders.extend(ct.occluders)
        if "coffee_mug" in active:
            props_lib.draw_prop("coffee_mug", ctxs["foreground"], w * 0.64, ground_y - h * 0.24, w * 0.022, h * 0.04, st, palette)
        if "soda_can" in active:
            props_lib.draw_prop("soda_can", ctxs["foreground"], w * 0.71, ground_y - h * 0.245, w * 0.018, h * 0.045, st, palette)
    return ground_y, seats, _default_stands(w, ground_y), occluders, lights


def _build_cafe_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del seed
    horizon_y, ground_y = h * 0.72, h * 0.85
    _draw_room_backdrop_and_floor(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, palette)
    seats: list[SeatAnchor] = []
    occluders: list[OccluderBox] = []
    lights: list[LightSource] = []

    active = set(prop_list) if prop_list is not None else {
        "window_city", "wall_clock", "potted_plant", "floor_lamp", "chair", "cafe_table", "coffee_mug", "laptop",
    }
    if "window_city" in active:
        lights.extend(props_lib.draw_prop("window_city", ctxs["windows_decor"], w * 0.22, h * 0.12, w * 0.36, h * 0.38, st, palette, time_name=time_of_day).light_sources)
    if "wall_clock" in active:
        props_lib.draw_prop("wall_clock", ctxs["windows_decor"], w * 0.68, h * 0.16, w * 0.08, w * 0.08, st, palette)
    if "potted_plant" in active:
        props_lib.draw_prop("potted_plant", ctxs["mid"], w * 0.08, ground_y - h * 0.28, w * 0.09, h * 0.28, st, palette)
    if "floor_lamp" in active:
        lights.extend(props_lib.draw_prop("floor_lamp", ctxs["mid"], w * 0.82, ground_y - h * 0.46, w * 0.09, h * 0.46, st, palette).light_sources)
    if "chair" in active:
        seats.extend(props_lib.draw_prop("chair", ctxs["mid"], w * 0.30, ground_y - h * 0.22, w * 0.09, h * 0.22, st, palette, facing="right", anchor_id="cafe_chair_1").seat_anchors)
        seats.extend(props_lib.draw_prop("chair", ctxs["mid"], w * 0.56, ground_y - h * 0.22, w * 0.09, h * 0.22, st, palette, facing="left", anchor_id="cafe_chair_2").seat_anchors)
    if "cafe_table" in active:
        ct = props_lib.draw_prop("cafe_table", ctxs["mid"], w * 0.39, ground_y - h * 0.20, w * 0.17, h * 0.20, st, palette, fg_ctx=ctxs["foreground"])
        occluders.extend(ct.occluders)
        if "coffee_mug" in active:
            props_lib.draw_prop("coffee_mug", ctxs["foreground"], w * 0.43, ground_y - h * 0.24, w * 0.022, h * 0.04, st, palette)
        if "laptop" in active:
            props_lib.draw_prop("laptop", ctxs["foreground"], w * 0.48, ground_y - h * 0.255, w * 0.06, h * 0.055, st, palette, facing="left")
    return ground_y, seats, _default_stands(w, ground_y), occluders, lights


def _build_street_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del prop_list, seed
    horizon_y, ground_y = h * 0.68, h * 0.84
    _draw_outdoor_sky_and_ground(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, time_of_day, (108, 114, 126), (178, 174, 168))
    lights: list[LightSource] = []

    props_lib.draw_prop("house", ctxs["windows_decor"], w * 0.08, horizon_y - h * 0.36, w * 0.24, h * 0.36, st, palette, time_name=time_of_day)
    props_lib.draw_prop("house", ctxs["windows_decor"], w * 0.64, horizon_y - h * 0.38, w * 0.26, h * 0.38, st, palette, time_name=time_of_day)
    props_lib.draw_prop("tree", ctxs["mid"], w * 0.36, horizon_y - h * 0.34, w * 0.12, h * 0.36, st, palette)
    lights.extend(props_lib.draw_prop("street_lamp", ctxs["mid"], w * 0.54, horizon_y - h * 0.46, w * 0.09, h * 0.48, st, palette).light_sources)
    props_lib.draw_prop("car", ctxs["mid"], w * 0.72, ground_y - h * 0.16, w * 0.22, h * 0.16, st, palette)
    return ground_y, [], _default_stands(w, ground_y), [], lights


def _build_park_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del prop_list, seed
    horizon_y, ground_y = h * 0.66, h * 0.84
    _draw_outdoor_sky_and_ground(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, time_of_day, (112, 168, 96), (198, 184, 158))
    seats: list[SeatAnchor] = []
    lights: list[LightSource] = []

    props_lib.draw_prop("tree", ctxs["mid"], w * 0.08, horizon_y - h * 0.38, w * 0.16, h * 0.42, st, palette)
    props_lib.draw_prop("tree", ctxs["mid"], w * 0.76, horizon_y - h * 0.36, w * 0.15, h * 0.40, st, palette)
    lights.extend(props_lib.draw_prop("street_lamp", ctxs["mid"], w * 0.24, horizon_y - h * 0.44, w * 0.08, h * 0.46, st, palette).light_sources)
    bench = props_lib.draw_prop("park_bench", ctxs["mid"], w * 0.36, ground_y - h * 0.22, w * 0.28, h * 0.22, st, palette, anchor_id="bench")
    seats.extend(bench.seat_anchors)
    return ground_y, seats, _default_stands(w, ground_y), [], lights


def _build_classroom_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del seed
    horizon_y, ground_y = h * 0.72, h * 0.85
    _draw_room_backdrop_and_floor(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, palette)
    seats: list[SeatAnchor] = []
    occluders: list[OccluderBox] = []
    lights: list[LightSource] = []

    active = set(prop_list) if prop_list is not None else {
        "whiteboard", "wall_clock", "window_city", "chair", "school_desk", "book",
    }
    if "whiteboard" in active:
        props_lib.draw_prop("whiteboard", ctxs["windows_decor"], w * 0.28, h * 0.14, w * 0.38, h * 0.28, st, palette)
    if "wall_clock" in active:
        props_lib.draw_prop("wall_clock", ctxs["windows_decor"], w * 0.72, h * 0.16, w * 0.08, w * 0.08, st, palette)
    if "window_city" in active:
        lights.extend(props_lib.draw_prop("window_city", ctxs["windows_decor"], w * 0.08, h * 0.16, w * 0.16, h * 0.28, st, palette, time_name=time_of_day).light_sources)
    if "chair" in active:
        seats.extend(props_lib.draw_prop("chair", ctxs["mid"], w * 0.30, ground_y - h * 0.22, w * 0.09, h * 0.22, st, palette, facing="right", anchor_id="student_chair_1").seat_anchors)
    if "school_desk" in active:
        sd = props_lib.draw_prop("school_desk", ctxs["mid"], w * 0.38, ground_y - h * 0.18, w * 0.18, h * 0.18, st, palette, fg_ctx=ctxs["foreground"])
        occluders.extend(sd.occluders)
        if "book" in active:
            props_lib.draw_prop("book", ctxs["foreground"], w * 0.42, ground_y - h * 0.21, w * 0.04, h * 0.03, st, palette)
    return ground_y, seats, _default_stands(w, ground_y), occluders, lights


def _build_rooftop_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del prop_list, seed
    horizon_y, ground_y = h * 0.68, h * 0.85
    _draw_outdoor_sky_and_ground(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, time_of_day, (148, 154, 166))
    tcfg = st.get_time_settings(time_of_day)
    style_lib.set_source_rgb(ctxs["windows_decor"], tuple(tcfg["city_silhouette"]))
    for bx, bh, bw in [(0.05, 0.24, 0.12), (0.20, 0.32, 0.14), (0.38, 0.20, 0.12), (0.55, 0.30, 0.15), (0.75, 0.26, 0.14)]:
        ctxs["windows_decor"].rectangle(w * bx, horizon_y - h * bh, w * bw, h * bh)
        ctxs["windows_decor"].fill()
    # Lan can sân thượng
    style_lib.draw_filled_outlined_rect(ctxs["mid"], 0, horizon_y - h * 0.08, w, h * 0.08, palette["metal"], st, radius=0.0, detail=True, shadow_strip=None)
    bench = props_lib.draw_prop("park_bench", ctxs["mid"], w * 0.24, ground_y - h * 0.21, w * 0.26, h * 0.21, st, palette, anchor_id="bench")
    return ground_y, bench.seat_anchors, _default_stands(w, ground_y), [], []


def _build_empty_void_scene(
    ctxs: dict[str, cairo.Context], w: int, h: int, st: StyleContext,
    palette: dict[str, RgbColor], time_of_day: str, prop_list: list[str] | None, seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del time_of_day, prop_list, seed
    ground_y = h * 0.85
    style_lib.set_source_rgb(ctxs["backdrop"], palette["wall"])
    ctxs["backdrop"].rectangle(0, 0, w, h)
    ctxs["backdrop"].fill()
    style_lib.draw_line(ctxs["floor"], 0, ground_y, w, ground_y, st, detail=True)
    return ground_y, [], _default_stands(w, ground_y), [], []


def _build_supermarket_scene(
    ctxs: dict[str, cairo.Context],
    w: int,
    h: int,
    st: StyleContext,
    palette: dict[str, RgbColor],
    time_of_day: str,
    prop_list: list[str] | None,
    seed: int,
) -> tuple[float, list[SeatAnchor], list[StandAnchor], list[OccluderBox], list[LightSource]]:
    del time_of_day, prop_list, seed
    horizon_y = h * 0.72
    ground_y = h * 0.86
    _draw_room_backdrop_and_floor(ctxs["backdrop"], ctxs["floor"], w, h, horizon_y, st, palette)

    # Supermarket ceiling fluorescent panels + background shelves
    bctx = ctxs["windows_decor"]
    for lx in (0.18, 0.50, 0.82):
        bctx.rectangle(w * (lx - 0.09), h * 0.05, w * 0.18, h * 0.025)
        bctx.set_source_rgb(0.96, 0.98, 1.0)
        bctx.fill_preserve()
        bctx.set_source_rgb(0.15, 0.18, 0.24)
        bctx.set_line_width(2.5)
        bctx.stroke()

    prod_cols = [(0.84, 0.38, 0.34), (0.36, 0.66, 0.48), (0.90, 0.70, 0.32), (0.38, 0.56, 0.78)]
    for s_idx, sx in enumerate((0.06, 0.38)):
        sw, sh = w * 0.28, h * 0.46
        sy = ground_y - sh - h * 0.04
        bctx.rectangle(w * sx, sy, sw, sh)
        bctx.set_source_rgb(0.84, 0.87, 0.90)
        bctx.fill_preserve()
        bctx.set_source_rgb(0.12, 0.14, 0.18)
        bctx.set_line_width(3.0)
        bctx.stroke()
        for tier in range(4):
            ty = sy + sh * (0.20 + tier * 0.20)
            bctx.move_to(w * sx, ty)
            bctx.line_to(w * sx + sw, ty)
            bctx.set_source_rgb(0.12, 0.14, 0.18)
            bctx.set_line_width(2.5)
            bctx.stroke()
            for pi in range(5):
                px = w * sx + sw * (0.06 + pi * 0.18)
                pw = sw * 0.13
                ph = sh * (0.12 + (pi % 2) * 0.03)
                bctx.rectangle(px, ty - ph, pw, ph)
                bctx.set_source_rgb(*prod_cols[(s_idx + tier + pi) % len(prod_cols)])
                bctx.fill_preserve()
                bctx.set_source_rgb(0.12, 0.14, 0.18)
                bctx.set_line_width(2.0)
                bctx.stroke()

    cx0, cy0, cw, ch = w * 0.72, ground_y - h * 0.22, w * 0.22, h * 0.22
    bctx.rectangle(cx0, cy0, cw, ch)
    bctx.set_source_rgb(0.32, 0.46, 0.56)
    bctx.fill_preserve()
    bctx.set_source_rgb(0.12, 0.14, 0.18)
    bctx.set_line_width(3.0)
    bctx.stroke()
    bctx.rectangle(cx0 - 6, cy0, cw + 12, h * 0.03)
    bctx.set_source_rgb(0.76, 0.80, 0.84)
    bctx.fill_preserve()
    bctx.set_source_rgb(0.12, 0.14, 0.18)
    bctx.set_line_width(2.5)
    bctx.stroke()

    stands = [
        StandAnchor(id="aisle_left", x=w * 0.28, y=ground_y, facing="right"),
        StandAnchor(id="aisle_right", x=w * 0.70, y=ground_y, facing="left"),
        StandAnchor(id="center", x=w * 0.50, y=ground_y, facing="front"),
    ]
    return ground_y, [], stands, [], []


_TEMPLATE_BUILDERS = {
    "office": _build_office_scene,
    "living_room": _build_living_room_scene,
    "bedroom": _build_bedroom_scene,
    "kitchen": _build_kitchen_scene,
    "cafe": _build_cafe_scene,
    "street": _build_street_scene,
    "park": _build_park_scene,
    "classroom": _build_classroom_scene,
    "rooftop": _build_rooftop_scene,
    "supermarket": _build_supermarket_scene,
    "empty_void": _build_empty_void_scene,
}


_TEMPLATE_DEFAULT_PROPS: dict[str, list[str]] = {
    "office": ["window_city", "wall_chart", "desk", "office_chair", "laptop", "monitor", "coffee_mug", "potted_plant", "bookshelf", "rug"],
    "living_room": ["window_city", "wall_chart", "sofa", "coffee_table", "tv_stand", "floor_lamp", "potted_plant", "rug", "pizza_box", "coffee_mug"],
    "bedroom": ["rug", "window_city", "wall_chart", "bed", "desk", "desk_lamp", "laptop"],
    "kitchen": ["window_city", "wall_clock", "kitchen_counter", "chair", "cafe_table", "coffee_mug", "soda_can"],
    "cafe": ["window_city", "wall_clock", "potted_plant", "floor_lamp", "chair", "cafe_table", "coffee_mug", "laptop"],
    "classroom": ["whiteboard", "wall_clock", "window_city", "chair", "school_desk", "book"],
}


def build_scene(
    template: str,
    width: int,
    height: int,
    *,
    palette: str | None = None,
    time_of_day: str = "day",
    weather: str = "clear",
    mood: str = "warm",
    props: list[str] | None = None,
    exclude_props: list[str] | None = None,
    seed: int = 0,
    regen: bool = False,
) -> SceneBuildResult:
    """Dựng cảnh nền 6 lớp RGBA (kích thước overscan) từ template, có cache theo hash."""
    if template not in TEMPLATE_CATALOG:
        raise ValueError(
            f"Template '{template}' chưa được hỗ trợ. Hợp lệ: {', '.join(TEMPLATE_CATALOG)}."
        )

    eff_props = props
    if exclude_props:
        base_props = props if props is not None else _TEMPLATE_DEFAULT_PROPS.get(template)
        if base_props is not None:
            ex_set = set(exclude_props)
            eff_props = [p for p in base_props if p not in ex_set]

    st = style_lib.load_style()
    palette_name = palette or st.default_palette
    palette_dict = st.get_palette(palette_name)

    bg_w = int(round(width * config.BACKGROUND_OVERSCAN))
    bg_h = int(round(height * config.BACKGROUND_OVERSCAN))
    cache_key = _compute_scene_hash(
        template, bg_w, bg_h, palette_name, time_of_day, weather, mood, eff_props, seed, st.style_hash, exclude_props=exclude_props
    )
    cache_dir = config.CACHE_SCENES_DIR / cache_key

    if not regen:
        cached = _load_from_cache(cache_dir, cache_key)
        if cached is not None:
            return cached

    surfaces = {name: cairo.ImageSurface(cairo.FORMAT_ARGB32, bg_w, bg_h) for name in LAYER_NAMES}
    ctxs = {name: cairo.Context(surf) for name, surf in surfaces.items()}

    builder_fn = _TEMPLATE_BUILDERS[template]
    ground_y, seats, stands, occluders, lights = builder_fn(
        ctxs, bg_w, bg_h, st, palette_dict, time_of_day, eff_props, seed
    )

    light_dir, light_color = _draw_lighting_layer(
        ctxs["lighting"], bg_w, bg_h, st, time_of_day, mood, lights
    )

    layers = {name: style_lib.surface_to_pil(surf) for name, surf in surfaces.items()}
    result = SceneBuildResult(
        width=bg_w,
        height=bg_h,
        layers=layers,
        ground_y=ground_y,
        seat_anchors=seats,
        stand_anchors=stands,
        door_anchor=None,
        occluders=occluders,
        light_dir=light_dir,
        light_color=light_color,
        cache_key=cache_key,
    )
    _save_to_cache(cache_dir, result)
    return result


def compose_scene_preview(result: SceneBuildResult) -> Image.Image:
    """Ghép đủ 6 lớp RGBA thành một ảnh phẳng để xem thử hoặc làm gallery."""
    canvas = Image.new("RGBA", (result.width, result.height), (255, 255, 255, 255))
    for lname in LAYER_NAMES:
        canvas = Image.alpha_composite(canvas, result.layers[lname])
    return canvas.convert("RGB")


def render_scene_gallery(
    out_path: Path | None = None,
    sample_w: int = 960,
    sample_h: int = 540,
    regen: bool = False,
) -> Path:
    """Xuất ảnh mẫu từng template ở day / evening / night vào output/scene_gallery.png."""
    target = out_path or (config.OUTPUT_DIR / "scene_gallery.png")
    templates = list(TEMPLATE_CATALOG.keys())
    times = ["day", "evening", "night"]

    cols = len(times)
    rows = len(templates)
    cell_w, cell_h = 640, 360
    pad = 16
    sheet = Image.new(
        "RGB",
        (cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad),
        (24, 26, 32),
    )
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for r_idx, tmpl in enumerate(templates):
        for c_idx, tod in enumerate(times):
            res = build_scene(tmpl, sample_w, sample_h, time_of_day=tod, seed=1, regen=regen)
            preview = compose_scene_preview(res)
            sample_file = config.GALLERY_DIR / f"{tmpl}_{tod}.png"
            preview.save(sample_file, format="PNG")

            thumb = preview.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            x = pad + c_idx * (cell_w + pad)
            y = pad + r_idx * (cell_h + pad)
            sheet.paste(thumb, (x, y))
            draw.rectangle([(x + 8, y + 8), (x + 220, y + 34)], fill=(18, 20, 26))
            draw.text((x + 16, y + 14), f"{tmpl} | {tod}", fill=(255, 255, 255), font=font)

    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target, format="PNG")
    return target


def export_catalog(out_path: Path | None = None) -> Path:
    """Xuất catalog.md liệt kê toàn bộ template, prop, pose, biểu cảm, nhân vật, anchor, camera, transition."""
    import character as char_lib

    target = out_path or (config.BASE_DIR / "catalog.md")
    chars = char_lib.load_character_configs(force_reload=True)
    poses = sorted(
        {k for k in char_lib.load_poses() if k not in ("walk_a", "walk_b", "run_a", "run_b", "jump_air", "jump_land")}
        | {"walking", "running", "jumping"}
    )
    exprs = list(char_lib._EXPRESSION_PARAMS.keys())
    props_list = props_lib.list_props()

    lines = [
        "# TOOL_VIDEO_2D V3 — Catalog cho ChatGPT",
        "",
        "Chỉ sử dụng đúng các tên có sẵn dưới đây khi viết `timeline.json`.",
        "",
        "## 1. Templates (`background.template`)",
        *[f"- `{k}`: {v}" for k, v in TEMPLATE_CATALOG.items()],
        "",
        "## 2. Time of Day / Weather / Mood / Palette",
        "- `time_of_day`: `day`, `evening`, `night`",
        "- `weather`: `clear`, `rain`, `snow`",
        "- `mood`: `warm`, `cool`, `dim`",
        f"- `palette`: {', '.join(f'`{p}`' for p in style_lib.load_style().palettes.keys())}",
        "",
        "## 3. Nhân vật (`characters[].id`)",
        *[
            f"- `{cid}` (tier=`{cfg.get('tier', 'main')}`): {cfg.get('name', cid)}"
            for cid, cfg in chars.items()
        ],
        "",
        "## 4. Poses (`pose`)",
        ", ".join(f"`{p}`" for p in poses),
        "",
        "## 5. Biểu cảm (`expression`)",
        ", ".join(f"`{e}`" for e in exprs),
        "",
        "## 6. Held Props (`hold: {hand: 'l'|'r', prop: ...}`)",
        "`phone`, `coffee_mug`, `pizza_slice`, `book`, `mic`",
        "",
        "## 7. Anchors hợp lệ (`sit_at` / `stand_at`)",
        "- `office`: `sit_at`: `office_chair_1` | `stand_at`: `desk_front`, `center`, `left`, `right`",
        "- `living_room`: `sit_at`: `sofa_1`, `sofa_2` | `stand_at`: `center`, `left`, `right`",
        "- `bedroom`: `sit_at`: `bed_1` | `stand_at`: `left`, `center`, `right`",
        "- `kitchen`: `sit_at`: `chair_1`, `chair_2` | `stand_at`: `left`, `center`, `right`",
        "- `cafe`: `sit_at`: `cafe_chair_1`, `cafe_chair_2` | `stand_at`: `left`, `center`, `right`",
        "- `park` / `rooftop`: `sit_at`: `bench_1`, `bench_2` | `stand_at`: `left`, `center`, `right`",
        "- `classroom`: `sit_at`: `student_chair_1` | `stand_at`: `left`, `center`, `right`",
        "- `street` / `empty_void`: `stand_at`: `left`, `center`, `right`",
        "",
        "## 8. Props thư viện (`background.props`)",
        ", ".join(f"`{p}`" for p in props_list),
        "",
        "## 9. Camera & Transition",
        "- `camera`: `static`, `slow_zoom_in`, `slow_zoom_out`, `pan_left`, `pan_right`, `pan_up`, `pan_down`",
        "- `transition`: `cut`, `fade`, `crossfade`, `slide_left`, `slide_right`",
        "",
        "## 10. Quy tắc ghi timeline V3",
        "- Không ghi `tier` trong `timeline.json` (tự lấy từ `characters.json`).",
        "- `start` và `end` tính bằng giây, liên tục từ `0.0`.",
        "- Có thể dùng `actions: [{start, end, pose, expression, hold}]` tính theo giây từ đầu cảnh.",
    ]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target

