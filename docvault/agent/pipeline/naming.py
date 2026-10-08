from __future__ import annotations

import re
from pathlib import Path
from string import Formatter

from docvault.agent.core.config import get_doc_types, get_naming_config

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
    template = rules.get("filename_template") or get_naming_config().get("default_template", "{document_type}_{sha8}")
    values = {"document_type": document_type, "sha8": sha256[:8], "date": "undated"}
    for key, value in fields.items():
        raw = getattr(value, "value", value)
        values[key] = sanitize_filename(str(raw))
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
