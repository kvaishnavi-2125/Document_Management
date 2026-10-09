from __future__ import annotations

import re
from pathlib import Path
from string import Formatter

from docvault.agent.core.config import get_doc_types, get_naming_config
from docvault.agent.core.database import get_connection

INVALID_WINDOWS = r'<>:"/\|?*'


def sanitize_filename(value: str, fallback: str = "Document") -> str:
    cleaned = "".join("_" if ch in INVALID_WINDOWS or ord(ch) < 32 else ch for ch in value)
    cleaned = re.sub(r"\s+", "_", cleaned.strip())
    cleaned = cleaned.strip(" .")
    return cleaned[:150] or fallback


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    counter = 2
    while True:
        candidate = path.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def generate_filename(document_type: str, fields: dict, original_path: Path, sha256: str) -> str:
    rules = get_doc_types().get(document_type, {})
    with get_connection() as conn:
        customization = conn.execute(
            "SELECT filename_template FROM document_customizations WHERE document_type=?",
            (document_type,),
        ).fetchone()
    template = (
        (customization["filename_template"] if customization else None)
        or rules.get("filename_template")
        or get_naming_config().get("default_template", "{document_type}_{sha8}")
    )
    values = {"document_type": document_type, "sha8": sha256[:8], "date": "undated"}
    for key, value in fields.items():
        raw = getattr(value, "value", value)
        values[key] = sanitize_filename(str(raw))
    if values.get("student_name"):
        values.setdefault("name", values["student_name"])
    elif values.get("name"):
        values.setdefault("student_name", values["name"])
    if values.get("pan_number"):
        values["number"] = values["pan_number"]
    if values.get("examination"):
        values["exam"] = values["examination"]
    if "aadhaar_number" in values:
        values["aadhaar_last4"] = str(values["aadhaar_number"])[-4:]
    try:
        needed = [field_name for _, field_name, _, _ in Formatter().parse(template) if field_name]
        if any(not values.get(name) for name in needed):
            template = get_naming_config().get("fallback_template", "{document_type}_{sha8}")
        stem = template.format_map(_SafeDict(values))
    except Exception:
        stem = f"{document_type}_{sha256[:8]}"
    return sanitize_filename(stem) + original_path.suffix.lower()


class _SafeDict(dict):
    def __missing__(self, key):
        return "unknown"
