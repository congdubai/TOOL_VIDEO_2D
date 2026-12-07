"""Chuẩn hóa văn bản phục vụ phát âm cho cả Tiếng Việt (vi) và Tiếng Anh (en)."""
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

_EN_UNIT_MAP = {
    "mg": "milligrams",
    "g": "grams",
    "kg": "kilograms",
    "ml": "milliliters",
    "l": "liters",
    "km": "kilometers",
    "m": "meters",
    "cm": "centimeters",
    "mm": "millimeters",
    "h": "hours",
    "hr": "hours",
    "hrs": "hours",
    "gb": "gigabytes",
    "mb": "megabytes",
    "hz": "hertz",
    "khz": "kilohertz",
    "fps": "frames per second",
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


def _normalize_english(
    original_text: str,
    pronunciation_dict: Optional[PronunciationDictionary] = None,
) -> str:
    text = original_text.strip()
    if not text:
        return ""

    # 1. Currency: $50 -> 50 dollars
    text = re.sub(r"\$(\d+(?:[.,]\d+)?)", r"\1 dollars", text)
    # 2. Percent: 30% -> 30 percent
    text = re.sub(r"\b(\d+(?:[.,]\d+)?)\s*%", r"\1 percent", text)
    # 3. Units: 500mg -> 500 milligrams
    unit_regex = "|".join(sorted(_EN_UNIT_MAP.keys(), key=len, reverse=True))
    text = re.sub(
        rf"\b(\d+(?:[.,]\d+)?)\s*({unit_regex})\b",
        lambda m: f"{m.group(1)} {_EN_UNIT_MAP[m.group(2).lower()]}",
        text,
        flags=re.IGNORECASE,
    )
    # 4. Ranges: 5-30 -> 5 to 30
    text = re.sub(r"\b(\d+)\s*[–-]\s*(\d+)\b", r"\1 to \2", text)

    if pronunciation_dict is not None:
        text = pronunciation_dict.apply(text)

    return re.sub(r"\s{2,}", " ", text).strip()


def normalize_for_speech(
    original_text: str,
    pronunciation_dict: Optional[PronunciationDictionary] = None,
    language: str = "vi",
) -> str:
    """Chuyển đổi original_text thành spoken_text theo ngôn ngữ, không sửa original_text."""
    if str(language).lower().startswith("en"):
        return _normalize_english(original_text, pronunciation_dict=pronunciation_dict)

    text = (original_text or "").strip()
    if not text:
        return ""

    def _repl_date(m: re.Match[str]) -> str:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"ngày {int_to_vietnamese(d)} tháng {int_to_vietnamese(mo)} năm {int_to_vietnamese(y)}"

    text = re.sub(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", _repl_date, text)

    def _repl_time(m: re.Match[str]) -> str:
        h, mi = int(m.group(1)), int(m.group(2))
        if mi == 0:
            return f"{int_to_vietnamese(h)} giờ"
        return f"{int_to_vietnamese(h)} giờ {int_to_vietnamese(mi)} phút"

    text = re.sub(r"\b(\d{1,2}):(\d{2})\b", _repl_time, text)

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

    text = re.sub(
        r"\b(\d+(?:[.,]\d+)?)\s*%",
        lambda m: f"{number_str_to_vietnamese(m.group(1))} phần trăm",
        text,
    )

    unit_regex = "|".join(sorted(_UNIT_MAP.keys(), key=len, reverse=True))
    text = re.sub(
        rf"\b(\d+(?:[.,]\d+)?)\s*({unit_regex})\b",
        lambda m: f"{number_str_to_vietnamese(m.group(1))} {_UNIT_MAP[m.group(2).lower()]}",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"\b(\d+)\s*[–-]\s*(\d+)\b",
        lambda m: f"{int_to_vietnamese(int(m.group(1)))} đến {int_to_vietnamese(int(m.group(2)))}",
        text,
    )

    text = re.sub(
        r"\b(\d+(?:[.,]\d+)*)\b",
        lambda m: number_str_to_vietnamese(m.group(1)),
        text,
    )

    if pronunciation_dict is not None:
        text = pronunciation_dict.apply(text)

    return re.sub(r"\s{2,}", " ", text).strip()
