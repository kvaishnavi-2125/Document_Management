from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
PASSPORT_RE = re.compile(r"^[A-Z][0-9]{7}$")
EMAIL_RE = re.compile(r"[\w.\-+]+@[\w.\-]+\.\w+")
PHONE_RE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}")

VERHOEFF_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
VERHOEFF_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def normalize_date(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip().replace(".", "/").replace("-", "/")
    formats = ["%d/%m/%Y", "%d/%m/%y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y", "%B %d %Y"]
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    year = re.search(r"\b(19|20)\d{2}\b", value)
    return year.group(0) if year else None


def normalize_amount(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9.]", "", value)
    try:
        return str(Decimal(cleaned).quantize(Decimal("0.01")))
    except (InvalidOperation, ValueError):
        return None


def validate_pan(value: str | None) -> bool:
    return bool(value and PAN_RE.match(value.strip().upper()))


def validate_passport(value: str | None) -> bool:
    return bool(value and PASSPORT_RE.match(value.strip().upper()))


def validate_aadhaar(value: str | None, checksum: bool = True) -> bool:
    if not value:
        return False
    digits = re.sub(r"\D", "", value)
    if len(digits) != 12 or digits.startswith("0") or digits.startswith("1"):
        return False
    if not checksum:
        return True
    c = 0
    for i, digit in enumerate(reversed(digits)):
        c = VERHOEFF_D[c][VERHOEFF_P[i % 8][int(digit)]]
    return c == 0


def validate_field(name: str, value: str | None) -> tuple[str | None, bool]:
    if value is None:
        return None, False
    raw = str(value).strip()
    lname = name.lower()
    if "date" in lname or lname in {"year", "bill_date", "due_date", "expiry_date"}:
        normalized = normalize_date(raw)
        return normalized or raw, bool(normalized)
    if lname in {"pan_number"}:
        upper = raw.upper()
        return upper, validate_pan(upper)
    if lname in {"passport_number"}:
        upper = raw.upper()
        return upper, validate_passport(upper)
    if lname in {"aadhaar_number"}:
        digits = re.sub(r"\D", "", raw)
        return digits, validate_aadhaar(digits, checksum=False)
    if lname in {"amount", "total_amount", "percentage"}:
        normalized = normalize_amount(raw) if lname != "percentage" else re.sub(r"[^0-9.]", "", raw)
        return normalized or raw, bool(normalized)
    return raw, bool(raw)
