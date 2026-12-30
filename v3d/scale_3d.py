"""Stylized Cartoon 3D Scale System anchored to Hero standing height H = 1.00 unit (1.72m)."""

from __future__ import annotations

from dataclasses import dataclass

HERO_HEIGHT_M: float = 1.72  # Canonical 1.00 H in 3D world meters


@dataclass(frozen=True)
class ScaleSpec3D:
    """Canonical dimensions in H units (H = Hero standing height)."""

    width_h: float
    height_h: float
    depth_h: float
    seat_height_h: float = 0.0
    note: str = ""

    def to_meters(self) -> tuple[float, float, float]:
        return (
            round(self.width_h * HERO_HEIGHT_M, 3),
            round(self.height_h * HERO_HEIGHT_M, 3),
            round(self.depth_h * HERO_HEIGHT_M, 3),
        )

    @property
    def seat_m(self) -> float:
        return round(self.seat_height_h * HERO_HEIGHT_M, 3)


# Stylized Cartoon proportions tuned for big-headed Hero (head ~0.34 H, torso ~0.32 H, legs ~0.34 H)
STYLIZED_SCALE_TABLE_3D: dict[str, ScaleSpec3D] = {
    "hero": ScaleSpec3D(0.36, 1.00, 0.24, note="Chiều cao chuẩn 1.00 H (1.72m), đầu to cách điệu"),
    "room_3d": ScaleSpec3D(4.60, 1.95, 3.45, note="Phòng rộng 4.60 H, sâu 3.45 H, trần 1.95 H"),
    "door_3d": ScaleSpec3D(0.65, 1.44, 0.12, note="Cửa cao 1.44 H lọt thoải mái đầu to của nhân vật"),
    "desk_3d": ScaleSpec3D(1.14, 0.48, 0.56, note="Mặt bàn 0.48 H ngang khuỷu tay khi ngồi"),
    "chair_3d": ScaleSpec3D(0.46, 0.60, 0.46, seat_height_h=0.25, note="Mặt ghế 0.25 H khớp độ dài chân 0.26 H"),
    "sofa_3d": ScaleSpec3D(1.39, 0.68, 0.62, seat_height_h=0.26, note="Sofa rộng 1.39 H, mặt đệm 0.26 H"),
    "bed_3d": ScaleSpec3D(1.89, 0.62, 0.95, seat_height_h=0.30, note="Giường dài 1.89 H, đệm 0.30 H đủ chỗ đầu to"),
    "laptop_3d": ScaleSpec3D(0.32, 0.22, 0.24, note="Laptop 0.32 H dễ đọc trong khung hình hoạt hình"),
    "phone_3d": ScaleSpec3D(0.06, 0.10, 0.015, note="Điện thoại 0.10 H vừa bàn tay hoạt hình"),
    "table_3d": ScaleSpec3D(0.84, 0.44, 0.48, note="Bàn trà/bàn ăn vừa tầm"),
    "bookshelf_3d": ScaleSpec3D(0.68, 1.15, 0.24, note="Kệ sách 1.15 H cao hơn nhân vật một chút"),
    "plant_3d": ScaleSpec3D(0.30, 0.62, 0.30, note="Chậu cây tán lá 0.62 H"),
    "lamp_3d": ScaleSpec3D(0.24, 1.04, 0.24, note="Đèn cây 1.04 H ngang tầm đầu"),
    "counter_3d": ScaleSpec3D(1.38, 0.60, 0.48, note="Quầy pha chế / thu ngân cao 0.60 H"),
    "shelf_3d": ScaleSpec3D(1.22, 1.18, 0.34, note="Kệ siêu thị nhiều tầng cao 1.18 H"),
    "tv_stand_3d": ScaleSpec3D(1.05, 0.85, 0.32, note="Kệ TV phòng khách kèm màn hình"),
    "bench_3d": ScaleSpec3D(1.18, 0.56, 0.44, seat_height_h=0.26, note="Ghế băng công viên / vỉa hè"),
    "tree_3d": ScaleSpec3D(0.95, 2.05, 0.95, note="Cây xanh ngoài trời tán tròn cách điệu"),
    "streetlamp_3d": ScaleSpec3D(0.26, 1.98, 0.26, note="Đèn đường ngoài trời"),
    "shopping_cart_3d": ScaleSpec3D(0.56, 0.58, 0.38, note="Xe đẩy siêu thị"),
}


def get_scale_spec_3d(kind: str) -> ScaleSpec3D:
    return STYLIZED_SCALE_TABLE_3D.get(kind, ScaleSpec3D(0.50, 0.50, 0.50))

