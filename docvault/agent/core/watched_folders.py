from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .config import get_settings
from .database import get_connection, row_to_dict


ENABLED = "enabled"
PAUSED = "paused"


def watched_folders_path() -> Path:
    return get_settings().database_path.parent / "watched_folders.json"


def load_watched_folder_records(include_removed: bool = False) -> list[dict[str, Any]]:
    _import_legacy_json_if_needed()
    where = "" if include_removed else "WHERE status != 'removed'"
    with get_connection() as conn:
        rows = conn.execute(f"SELECT * FROM watched_folders {where} ORDER BY added_at DESC, path ASC").fetchall()
    return [row_to_dict(row) or {} for row in rows]


def load_watched_folders(enabled_only: bool = True) -> list[Path]:
    records = load_watched_folder_records()
    folders: list[Path] = []
    for record in records:
        if enabled_only and record.get("status") != ENABLED:
            continue
        folder = Path(str(record.get("path", "")))
        if folder.exists() and folder.is_dir():
            folders.append(folder)
    return folders


def load_watch_targets() -> list[tuple[Path, bool]]:
    records = load_watched_folder_records()
    targets = []
    for record in records:
        if record.get("status") != ENABLED:
            continue
        folder = Path(str(record.get("path", "")))
        if folder.exists() and folder.is_dir():
            targets.append((folder, bool(record.get("recursive", 0))))
    if targets:
        return targets
    if any(record.get("status") in {ENABLED, PAUSED} for record in records):
        return []
    return [(get_settings().inbox_dir, False)]


def save_watched_folders(folders: list[Path]) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE watched_folders SET status='removed'")
        for folder in _unique_existing_folders(folders):
            conn.execute(
                """
                INSERT INTO watched_folders(path,status)
                VALUES (?,?)
                ON CONFLICT(path) DO UPDATE SET status='enabled', last_error=NULL
                """,
                (str(folder), ENABLED),
            )
    _write_legacy_json(folders)


def add_watched_folder(folder: Path) -> list[Path]:
    resolved = _validate_folder(folder)
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT path FROM watched_folders WHERE status!='removed' AND path!=?",
            (str(resolved),),
        ).fetchall()
        for row in existing:
            other = Path(row["path"])
            if resolved in other.parents or other in resolved.parents:
                raise ValueError("Approved folders must not overlap or contain one another")
        conn.execute(
            """
            INSERT INTO watched_folders(path,status)
            VALUES (?,?)
            ON CONFLICT(path) DO UPDATE SET status='enabled', last_error=NULL
            """,
            (str(resolved), ENABLED),
        )
    _write_legacy_json(load_watched_folders())
    return load_watched_folders()


def remove_watched_folder(folder: Path) -> list[Path]:
    target = str(folder.resolve())
    with get_connection() as conn:
        conn.execute("UPDATE watched_folders SET status='removed' WHERE path=?", (target,))
    _write_legacy_json(load_watched_folders())
    return load_watched_folders()


def set_watched_folder_status(folder: Path, status: str) -> list[Path]:
    if status not in {ENABLED, PAUSED}:
        raise ValueError("Folder status must be enabled or paused")
    target = str(folder.resolve())
    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM watched_folders WHERE path=? AND status!='removed'", (target,)).fetchone()
        if not existing:
            raise ValueError(f"Folder is not approved: {folder}")
        conn.execute("UPDATE watched_folders SET status=?, last_error=NULL WHERE path=?", (status, target))
    _write_legacy_json(load_watched_folders())
    return load_watched_folders()


def record_folder_scan(folder: Path, files_seen: int) -> None:
    _update_folder_stats(folder, "last_scan_at=CURRENT_TIMESTAMP, files_seen=files_seen+?", (files_seen,))


def record_folder_queued(document_path: Path) -> None:
    _update_folder_stats(document_path.parent, "last_event_at=CURRENT_TIMESTAMP, files_queued=files_queued+1", ())


def record_folder_duplicate(document_path: Path) -> None:
    _update_folder_stats(document_path.parent, "last_event_at=CURRENT_TIMESTAMP, duplicate_skipped=duplicate_skipped+1", ())


def record_folder_error(document_path: Path, error: str) -> None:
    _update_folder_stats(
        document_path.parent,
        "last_event_at=CURRENT_TIMESTAMP, error_count=error_count+1, last_error=?",
        (error[:500],),
    )


def effective_watch_folders() -> list[Path]:
    records = load_watched_folder_records()
    folders = []
    for record in records:
        if record.get("status") != ENABLED:
            continue
        folder = Path(str(record.get("path", "")))
        if folder.exists() and folder.is_dir():
            folders.append(folder)
    if folders:
        return folders
    if any(record.get("status") in {ENABLED, PAUSED} for record in records):
        return []
    return [get_settings().inbox_dir]


def _validate_folder(folder: Path) -> Path:
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"Folder does not exist: {folder}")
    return folder.resolve()


def _unique_existing_folders(folders: list[Path]) -> list[Path]:
    unique: list[Path] = []
    seen = set()
    for folder in folders:
        try:
            resolved = _validate_folder(folder)
        except ValueError:
            continue
        key = str(resolved)
        if key not in seen:
            seen.add(key)
            unique.append(resolved)
    return unique


def _import_legacy_json_if_needed() -> None:
    path = watched_folders_path()
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return
    folders = _unique_existing_folders([Path(value) for value in data.get("folders", [])])
    if not folders:
        return
    try:
        with get_connection() as conn:
            current = conn.execute("SELECT COUNT(*) AS c FROM watched_folders WHERE status!='removed'").fetchone()["c"]
            if current:
                return
            for folder in folders:
                conn.execute(
                    "INSERT OR IGNORE INTO watched_folders(path,status) VALUES (?,?)",
                    (str(folder), ENABLED),
                )
    except sqlite3.OperationalError:
        return


def _write_legacy_json(folders: list[Path]) -> None:
    watched_folders_path().write_text(
        json.dumps({"folders": [str(folder.resolve()) for folder in folders]}, indent=2),
        encoding="utf-8",
    )


def _update_folder_stats(folder: Path, assignment_sql: str, params: tuple[Any, ...]) -> None:
    resolved_target = folder.resolve()
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id,path,recursive FROM watched_folders WHERE status!='removed'"
            ).fetchall()
            matches = []
            for row in rows:
                root = Path(row["path"])
                if resolved_target == root or (row["recursive"] and root in resolved_target.parents):
                    matches.append(row)
            if not matches:
                return
            selected = max(matches, key=lambda row: len(Path(row["path"]).parts))
            conn.execute(
                f"UPDATE watched_folders SET {assignment_sql} WHERE id=?",
                (*params, selected["id"]),
            )
    except sqlite3.OperationalError:
        return
