from __future__ import annotations

import re

from docvault.agent.core.config import get_doc_types
from docvault.agent.core.database import get_connection, init_db


def configured_categories() -> set[str]:
    return {
        str(rule.get("destination_folder", "Other"))
        for rule in get_doc_types().values()
        if isinstance(rule, dict)
    }


def list_document_categories() -> list[dict[str, object]]:
    init_db()
    grouped: dict[str, list[str]] = {}
    for document_type, rule in get_doc_types().items():
        if isinstance(rule, dict):
            name = str(rule.get("destination_folder", "Other"))
            grouped.setdefault(name, []).append(document_type)
    with get_connection() as conn:
        custom_names = [
            row["name"]
            for row in conn.execute(
                "SELECT name FROM custom_drive_categories ORDER BY name COLLATE NOCASE"
            ).fetchall()
        ]
    for name in custom_names:
        grouped.setdefault(name, [])
    return [
        {"name": name, "document_types": sorted(types)}
        for name, types in sorted(grouped.items(), key=lambda item: item[0].casefold())
    ]


def validate_category_name(value: str) -> str:
    name = value.strip()
    if not name or len(name) > 80:
        raise ValueError("Category name must be between 1 and 80 characters")
    if name in {".", ".."} or name[-1] in {" ", "."}:
        raise ValueError("Category name cannot be a path marker or end with a space or period")
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise ValueError("Category name cannot contain control characters")
    if re.search(r'[<>:"/\\|?*]', name):
        raise ValueError("Category name cannot contain path separators or reserved filename characters")
    return name


def add_custom_category(value: str) -> str:
    name = validate_category_name(value)
    if name.casefold() in {category.casefold() for category in configured_categories()}:
        return next(category for category in configured_categories() if category.casefold() == name.casefold())
    init_db()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT name FROM custom_drive_categories WHERE name=? COLLATE NOCASE",
            (name,),
        ).fetchone()
        if existing:
            return str(existing["name"])
        conn.execute(
            "INSERT INTO custom_drive_categories(name) VALUES (?)",
            (name,),
        )
    return name


def require_category(value: str) -> str:
    name = validate_category_name(value)
    if name.casefold() in {category.casefold() for category in configured_categories()}:
        return next(category for category in configured_categories() if category.casefold() == name.casefold())
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name FROM custom_drive_categories WHERE name=? COLLATE NOCASE",
            (name,),
        ).fetchone()
    if row is None:
        raise ValueError("Choose an existing category or add a new one")
    return str(row["name"])
