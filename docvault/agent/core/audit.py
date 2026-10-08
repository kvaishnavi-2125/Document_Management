from __future__ import annotations

from typing import Any

from .database import json_dumps


def write_audit(
    conn,
    *,
    document_id: int | None,
    action: str,
    old_path: str | None = None,
    new_path: str | None = None,
    old_filename: str | None = None,
    new_filename: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_log(document_id, action, old_path, new_path, old_filename, new_filename, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (document_id, action, old_path, new_path, old_filename, new_filename, json_dumps(metadata or {})),
    )
