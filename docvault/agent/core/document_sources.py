from __future__ import annotations

import re

from docvault.agent.core.config import get_settings


def local_only_document_predicate(alias: str = "documents") -> str:
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", alias):
        raise ValueError("Invalid document table alias")

    drive_import_prefix = (
        (get_settings().data_dir / "drive_imports")
        .resolve(strict=False)
        .as_posix()
        .casefold()
        .rstrip("/")
        + "/"
    )
    escaped_prefix = drive_import_prefix.replace("'", "''")
    normalized_path = (
        f"lower(replace(COALESCE({alias}.original_path, ''), char(92), '/'))"
    )
    return (
        f"NOT EXISTS (SELECT 1 FROM drive_files df "
        f"WHERE df.document_id={alias}.id) "
        f"AND substr({normalized_path}, 1, length('{escaped_prefix}')) "
        f"<> '{escaped_prefix}'"
    )
