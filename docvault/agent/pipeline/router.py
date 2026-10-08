from __future__ import annotations

from pathlib import Path

from docvault.agent.core.config import get_doc_types, get_settings


def route_folder(document_type: str, base_folder: Path | None = None) -> Path:
    settings = get_settings()
    folder = get_doc_types().get(document_type, {}).get("destination_folder", "Other")
    return (base_folder or settings.organized_dir) / folder


def tags_for(document_type: str) -> list[str]:
    return list(get_doc_types().get(document_type, {}).get("tags", ["other"]))
