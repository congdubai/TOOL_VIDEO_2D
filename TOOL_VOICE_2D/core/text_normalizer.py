"""Chuẩn hóa văn bản tiếng Việt phục vụ phát âm (giữ nguyên original_text)."""
from __future__ import annotations

import re
from typing import Optional

from core.pronunciation import PronunciationDictionary

_DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]

_UNIT_MAP = {
    "mg": "miligam",
    "g": "gam",
    "kg": "kilôgam",
    "ml": "mililít",
    "l": "lít",
    "km": "kilômét",
    "m": "mét",
    "cm": "xentimét",
    "mm": "milimét",
    "h": "giờ",
    "gb": "gi-ga-bai",
    "mb": "mê-ga-bai",
    "hz": "héc",
    "khz": "ki-lô-héc",
    "fps": "khung hình trên giây",
}


def _read_two_digits(n: int, full: bool = False) -> str:
    tens, ones = divmod(n, 10)
    if tens == 0:
        if ones == 0:
            return ""
        return f"linh {_DIGITS[ones]}" if full else _DIGITS[ones]
    if tens == 1:
        if ones == 0:
            return "mười"
        if ones == 5:
            return "mười lăm"
        return f"mười {_DIGITS[ones]}"
    base = f"{_DIGITS[tens]} mươi"
    if ones == 0:
        return base
    if ones == 1:
        return f"{base} mốt"
    if ones == 4:
        return f"{base} tư"
    if ones == 5:
        return f"{base} lăm"
    return f"{base} {_DIGITS[ones]}"


def _read_three_digits(n: int, full: bool = False) -> str:
    hundreds, rem = divmod(n, 100)
    if hundreds == 0 and not full:
        return _read_two_digits(rem, full=False)
    parts = [f"{_DIGITS[hundreds]} trăm"]
    if rem > 0:
        parts.append(_read_two_digits(rem, full=True))
    return " ".join(parts)


def int_to_vietnamese(n: int) -> str:
    """Đọc số nguyên thành chữ tiếng Việt."""
    if n == 0:
        return "không"
    if n < 0:
        return f"âm {int_to_vietnamese(-n)}"

    scales = ["", "nghìn", "triệu", "tỷ"]
    groups = []
    temp = n
    while temp > 0:
        groups.append(temp % 1000)
        temp //= 1000

    parts = []
    for idx in range(len(groups) - 1, -1, -1):
        val = groups[idx]
        if val == 0:
            continue
        full = idx < len(groups) - 1
        chunk_str = _read_three_digits(val, full=full)
        scale = scales[idx] if idx < len(scales) else ""
        parts.append(f"{chunk_str} {scale}".strip())
    return " ".join(parts).strip()


def number_str_to_vietnamese(num_str: str) -> str:
    """Đọc số nguyên hoặc số thập phân (dấu . hoặc ,)."""
    cleaned = num_str.strip()
    if "," in cleaned and "." not in cleaned:
        int_part, dec_part = cleaned.split(",", 1)
        return f"{int_to_vietnamese(int(int_part))} phẩy {int_to_vietnamese(int(dec_part))}"
    if "." in cleaned and "," not in cleaned:
        parts = cleaned.split(".")
        if len(parts) == 2 and len(parts[1]) != 3:
            return f"{int_to_vietnamese(int(parts[0]))} phẩy {int_to_vietnamese(int(parts[1]))}"
        digits_only = "".join(parts)
        return int_to_vietnamese(int(digits_only))
    digits_only = re.sub(r"[.,]", "", cleaned)
    return int_to_vietnamese(int(digits_only))


def normalize_for_speech(
    original_text: str,
    pronunciation_dict: Optional[PronunciationDictionary] = None,
) -> str:
    """Chuyển đổi original_text thành spoken_text để model phát âm chuẩn, không sửa original_text."""
    text = (original_text or "").strip()
    if not text:
        return ""

    # 1. Ngày tháng: dd/mm/yyyy hoặc dd-mm-yyyy
    def _repl_date(m: re.Match[str]) -> str:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"ngày {int_to_vietnamese(d)} tháng {int_to_vietnamese(mo)} năm {int_to_vietnamese(y)}"

    text = re.sub(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", _repl_date, text)

    # 2. Giờ: 14:30 -> mười bốn giờ ba mươi phút
    def _repl_time(m: re.Match[str]) -> str:
        h, mi = int(m.group(1)), int(m.group(2))
        if mi == 0:
            return f"{int_to_vietnamese(h)} giờ"
        return f"{int_to_vietnamese(h)} giờ {int_to_vietnamese(mi)} phút"

    text = re.sub(r"\b(\d{1,2}):(\d{2})\b", _repl_time, text)

    # 3. Tiền tệ: $50, 100.000đ, 50000 VND
    text = re.sub(
        r"\$(\d+(?:[.,]\d+)?)",
        lambda m: f"{number_str_to_vietnamese(m.group(1))} đô la",
        text,
    )
    text = re.sub(
        r"\b(\d+(?:[.,]\d+)*)\s*(?:đ|vnđ|vnd)\b",
        lambda m: f"{number_str_to_vietnamese(m.group(1))} đồng",
        text,
        flags=re.IGNORECASE,
    )

    # 4. Phần trăm: 30%, 3,5%
    text = re.sub(
        r"\b(\d+(?:[.,]\d+)?)\s*%",
        lambda m: f"{number_str_to_vietnamese(m.group(1))} phần trăm",
        text,
    )

    # 5. Số + đơn vị đo: 500mg, 24h, 3,5kg
    unit_regex = "|".join(sorted(_UNIT_MAP.keys(), key=len, reverse=True))
    text = re.sub(
        rf"\b(\d+(?:[.,]\d+)?)\s*({unit_regex})\b",
        lambda m: f"{number_str_to_vietnamese(m.group(1))} {_UNIT_MAP[m.group(2).lower()]}",
        text,
        flags=re.IGNORECASE,
    )

    # 6. Khoảng số: 5–30 -> năm đến ba mươi
    text = re.sub(
        r"\b(\d+)\s*[–-]\s*(\d+)\b",
        lambda m: f"{int_to_vietnamese(int(m.group(1)))} đến {int_to_vietnamese(int(m.group(2)))}",
        text,
    )

    # 7. Số đơn lẻ còn lại
    text = re.sub(
        r"\b(\d+(?:[.,]\d+)*)\b",
        lambda m: number_str_to_vietnamese(m.group(1)),
        text,
    )

    # 8. Từ điển phát âm thuật ngữ
    if pronunciation_dict is not None:
        text = pronunciation_dict.apply(text)

    return re.sub(r"\s{2,}", " ", text).strip()

