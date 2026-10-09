from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .config import get_settings
from .protection import migrate_managed_document_files, protect_bytes, unprotect_bytes


ENCRYPTED_DATABASE_HEADER = b"DOCVAULT-DPAPI-DB\x01"
_DEFAULT_CONNECTION: sqlite3.Connection | None = None
_DEFAULT_CONNECTION_LOCK = threading.RLock()
_DEFAULT_DB_NEEDS_ENCRYPTION = False

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  original_filename TEXT NOT NULL,
  current_filename TEXT NOT NULL,
  original_path TEXT NOT NULL,
  current_path TEXT NOT NULL,
  sha256 TEXT NOT NULL UNIQUE,
  document_type TEXT DEFAULT 'other',
  language TEXT,
  classification_confidence REAL DEFAULT 0,
  decision TEXT DEFAULT 'RED',
  status TEXT DEFAULT 'new',
  file_size INTEGER DEFAULT 0,
  mime_type TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  processed_at TEXT,
  modified_at TEXT DEFAULT CURRENT_TIMESTAMP,
  expiry_date TEXT,
  proposed_filename TEXT,
  proposed_folder TEXT,
  evidence_json TEXT DEFAULT '[]',
  size_class TEXT,
  size_width_mm REAL,
  size_height_mm REAL,
  size_confidence REAL
);
CREATE TABLE IF NOT EXISTS fields (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  field_name TEXT NOT NULL,
  field_value TEXT,
  confidence REAL DEFAULT 0,
  validated INTEGER DEFAULT 0,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tags (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS document_tags (
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (document_id, tag_id)
);
CREATE TABLE IF NOT EXISTS ocr_text (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  page_number INTEGER NOT NULL,
  text TEXT NOT NULL,
  confidence REAL DEFAULT 0,
  boxes_json TEXT DEFAULT '[]',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS embeddings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  provider TEXT,
  model TEXT,
  vector BLOB,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reminders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
  reminder_date TEXT,
  message TEXT,
  status TEXT DEFAULT 'pending',
  notified_at TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER,
  action TEXT NOT NULL,
  old_path TEXT,
  new_path TEXT,
  old_filename TEXT,
  new_filename TEXT,
  timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
  metadata_json TEXT DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY,
  document_path TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  attempt INTEGER DEFAULT 0,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  status TEXT DEFAULT 'queued',
  last_error TEXT
);
CREATE TABLE IF NOT EXISTS corrections (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  corrected_type TEXT,
  corrected_fields_json TEXT DEFAULT '{}',
  corrected_filename TEXT,
  corrected_folder TEXT,
  corrected_tags_json TEXT DEFAULT '[]',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS correction_keywords (
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  document_type TEXT NOT NULL,
  term TEXT NOT NULL,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(document_id, term)
);
CREATE TABLE IF NOT EXISTS watched_folders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  path TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'enabled',
  recursive INTEGER NOT NULL DEFAULT 0,
  added_at TEXT DEFAULT CURRENT_TIMESTAMP,
  last_scan_at TEXT,
  last_event_at TEXT,
  files_seen INTEGER NOT NULL DEFAULT 0,
  files_queued INTEGER NOT NULL DEFAULT 0,
  duplicate_skipped INTEGER NOT NULL DEFAULT 0,
  error_count INTEGER NOT NULL DEFAULT 0,
  last_error TEXT
);
CREATE TABLE IF NOT EXISTS drive_sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  folder_id TEXT NOT NULL UNIQUE,
  name TEXT,
  status TEXT NOT NULL DEFAULT 'enabled',
  recursive INTEGER NOT NULL DEFAULT 0,
  writeback_enabled INTEGER NOT NULL DEFAULT 0,
  added_at TEXT DEFAULT CURRENT_TIMESTAMP,
  last_sync_at TEXT,
  files_seen INTEGER NOT NULL DEFAULT 0,
  files_downloaded INTEGER NOT NULL DEFAULT 0,
  duplicate_skipped INTEGER NOT NULL DEFAULT 0,
  error_count INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  sync_status TEXT NOT NULL DEFAULT 'idle',
  sync_total INTEGER NOT NULL DEFAULT 0,
  sync_processed INTEGER NOT NULL DEFAULT 0,
  sync_current_file TEXT
);
CREATE TABLE IF NOT EXISTS custom_drive_categories (
  name TEXT PRIMARY KEY,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS document_customizations (
  document_type TEXT PRIMARY KEY,
  filename_template TEXT,
  keywords_json TEXT NOT NULL DEFAULT '[]',
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS drive_files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  drive_file_id TEXT NOT NULL UNIQUE,
  source_id INTEGER REFERENCES drive_sources(id) ON DELETE SET NULL,
  document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
  parent_folder_id TEXT,
  name TEXT NOT NULL,
  mime_type TEXT,
  md5_checksum TEXT,
  modified_time TEXT,
  local_path TEXT,
  status TEXT NOT NULL DEFAULT 'seen',
  last_error TEXT,
  writeback_status TEXT NOT NULL DEFAULT 'pending',
  first_seen_at TEXT DEFAULT CURRENT_TIMESTAMP,
  downloaded_at TEXT
);
CREATE TABLE IF NOT EXISTS email_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_type TEXT NOT NULL,
  recipient TEXT NOT NULL,
  subject_template TEXT NOT NULL DEFAULT 'DocVault document: {filename}',
  enabled INTEGER NOT NULL DEFAULT 1,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(document_type, recipient)
);
CREATE TABLE IF NOT EXISTS email_outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  recipient TEXT NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending',
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  sent_at TEXT,
  UNIQUE(document_id, recipient)
);
CREATE TABLE IF NOT EXISTS notification_state (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS email_messages (
  message_id TEXT PRIMARY KEY,
  processed_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
  current_filename,
  document_type,
  tags,
  ocr_text,
  fields
);
"""


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    if db_path is None:
        return _default_connection()
    path = db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    if db_path is None:
        with _DEFAULT_CONNECTION_LOCK:
            conn = connect()
            previous_changes = conn.total_changes
            previous_schema_version = conn.execute("PRAGMA schema_version").fetchone()[0]
            try:
                yield conn
                conn.commit()
                schema_version = conn.execute("PRAGMA schema_version").fetchone()[0]
                if (
                    _DEFAULT_DB_NEEDS_ENCRYPTION
                    or conn.total_changes != previous_changes
                    or schema_version != previous_schema_version
                ):
                    current = conn.serialize()
                    _persist_default_database(conn, current)
                    _mark_default_database_encrypted()
            except Exception:
                conn.rollback()
                if (
                    conn.total_changes != previous_changes
                    or conn.execute("PRAGMA schema_version").fetchone()[0]
                    != previous_schema_version
                ):
                    _restore_default_connection(conn)
                raise
        return

    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA)
        _ensure_column(conn, "reminders", "notified_at", "TEXT")
        _ensure_column(conn, "drive_sources", "writeback_enabled", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "drive_sources", "sync_status", "TEXT NOT NULL DEFAULT 'idle'")
        _ensure_column(conn, "drive_sources", "sync_total", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "drive_sources", "sync_processed", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(conn, "drive_sources", "sync_current_file", "TEXT")
        _ensure_column(conn, "drive_files", "parent_folder_id", "TEXT")
        _ensure_column(conn, "drive_files", "writeback_status", "TEXT NOT NULL DEFAULT 'pending'")
    if db_path is None:
        migrate_managed_document_files()


def _ensure_column(
    conn: sqlite3.Connection,
    table: str,
    column: str,
    declaration: str,
) -> None:
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")


def _default_connection() -> sqlite3.Connection:
    global _DEFAULT_CONNECTION, _DEFAULT_DB_NEEDS_ENCRYPTION
    if _DEFAULT_CONNECTION is not None:
        return _DEFAULT_CONNECTION

    path = get_settings().database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if path.is_file():
        stored = path.read_bytes()
        if stored.startswith(ENCRYPTED_DATABASE_HEADER):
            plaintext = unprotect_bytes(
                stored[len(ENCRYPTED_DATABASE_HEADER):],
                "DocVault SQLite database",
            )
        elif stored.startswith(b"SQLite format 3\x00"):
            plaintext = stored
            _DEFAULT_DB_NEEDS_ENCRYPTION = True
        else:
            conn.close()
            raise ValueError(
                f"Database format is not recognized; refusing to overwrite it: {path}"
            )
        conn.deserialize(plaintext)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
    _DEFAULT_CONNECTION = conn
    return conn


def _mark_default_database_encrypted() -> None:
    global _DEFAULT_DB_NEEDS_ENCRYPTION
    _DEFAULT_DB_NEEDS_ENCRYPTION = False


def _persist_default_database(conn: sqlite3.Connection, plaintext: bytes) -> None:
    path = get_settings().database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    encrypted = ENCRYPTED_DATABASE_HEADER + protect_bytes(
        plaintext,
        "DocVault SQLite database",
    )
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(encrypted)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _restore_default_connection(conn: sqlite3.Connection) -> None:
    path = get_settings().database_path
    if path.is_file():
        stored = path.read_bytes()
        if stored.startswith(ENCRYPTED_DATABASE_HEADER):
            plaintext = unprotect_bytes(
                stored[len(ENCRYPTED_DATABASE_HEADER):],
                "DocVault SQLite database",
            )
        elif stored.startswith(b"SQLite format 3\x00"):
            plaintext = stored
        else:
            raise ValueError(f"Database format is not recognized: {path}")
        conn.deserialize(plaintext)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)
