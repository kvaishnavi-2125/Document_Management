from __future__ import annotations

import re
from typing import Any


AADHAAR_RE = re.compile(r"(?<!\d)[2-9]\d{3}\s?\d{4}\s?\d{4}(?!\d)")


def mask_aadhaar(value: str) -> str:
    return AADHAAR_RE.sub(
        _masked_number,
        value,
    )


def contains_aadhaar(value: str) -> bool:
    return AADHAAR_RE.search(value) is not None


def _masked_number(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    return f"XXXX XXXX {digits[-4:]}"


def mask_sensitive_document_payload(payload: dict[str, Any]) -> dict[str, Any]:
    masked = dict(payload)
    for key in ("ocr_preview", "snippet", "excerpt"):
        value = masked.get(key)
        if isinstance(value, str):
            masked[key] = mask_aadhaar(value)
    fields = masked.get("fields")
    if isinstance(fields, list):
        masked["fields"] = [
            {
                **field,
                "field_value": mask_aadhaar(str(field.get("field_value") or ""))
                if field.get("field_name") == "aadhaar_number"
                else field.get("field_value"),
            }
            for field in fields
            if isinstance(field, dict)
        ]
    return masked
