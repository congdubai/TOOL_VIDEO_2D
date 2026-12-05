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
) -> str:
    payload = json.dumps(
        {
            "v": "3.1",
            "template": template,
            "size": [bg_w, bg_h],
            "palette": palette_name,
            "time_of_day": time_of_day,
            "weather": weather,
            "mood": mood,
            "props": prop_list or [],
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

    active = set(prop_list) if prop_list else {
        "window_city", "wall_chart", "desk", "office_chair",
        "laptop", "monitor", "coffee_mug", "potted_plant", "bookshelf", "rug",
    }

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

    active = set(prop_list) if prop_list else {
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
    seed: int = 0,
    regen: bool = False,
) -> SceneBuildResult:
    """Dựng cảnh nền 6 lớp RGBA (kích thước overscan) từ template, có cache theo hash."""
    if template not in TEMPLATE_CATALOG:
        raise ValueError(
            f"Template '{template}' chưa được hỗ trợ. Hợp lệ: {', '.join(TEMPLATE_CATALOG)}."
        )

    st = style_lib.load_style()
    palette_name = palette or st.default_palette
    palette_dict = st.get_palette(palette_name)

    bg_w = int(round(width * config.BACKGROUND_OVERSCAN))
    bg_h = int(round(height * config.BACKGROUND_OVERSCAN))
    cache_key = _compute_scene_hash(
        template, bg_w, bg_h, palette_name, time_of_day, weather, mood, props, seed, st.style_hash
    )
    cache_dir = config.CACHE_SCENES_DIR / cache_key

    if not regen:
        cached = _load_from_cache(cache_dir, cache_key)
        if cached is not None:
            return cached

    surfaces = {name: cairo.ImageSurface(cairo.FORMAT_ARGB32, bg_w, bg_h) for name in LAYER_NAMES}
    ctxs = {name: cairo.Context(surf) for name, surf in surfaces.items()}

    if template == "office":
        ground_y, seats, stands, occluders, lights = _build_office_scene(
            ctxs, bg_w, bg_h, st, palette_dict, time_of_day, props, seed
        )
    else:
        ground_y, seats, stands, occluders, lights = _build_living_room_scene(
            ctxs, bg_w, bg_h, st, palette_dict, time_of_day, props, seed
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

