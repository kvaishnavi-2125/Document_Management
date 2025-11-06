from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from docvault.agent.core import database, protection


def test_dpapi_requires_windows(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(protection.sys, "platform", "linux")

    with pytest.raises(RuntimeError, match="only on Windows"):
        protection.protect_bytes(b"secret", "test")


def test_default_database_migrates_plaintext_to_authenticated_envelope(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    path = tmp_path / "docvault.db"
    plaintext = sqlite3.connect(path)
    plaintext.execute("CREATE TABLE sample(value TEXT)")
    plaintext.execute("INSERT INTO sample VALUES ('preserved')")
    plaintext.commit()
    plaintext.close()

    monkeypatch.setattr(
        database,
        "get_settings",
        lambda: SimpleNamespace(database_path=path),
    )
    monkeypatch.setattr(
        database,
        "protect_bytes",
        lambda content, description: b"TEST-ENCRYPTED" + content,
    )
    monkeypatch.setattr(
        database,
        "unprotect_bytes",
        lambda content, description: content.removeprefix(b"TEST-ENCRYPTED"),
    )
    monkeypatch.setattr(database, "_DEFAULT_CONNECTION", None)

    with database.get_connection() as conn:
        assert conn.execute("SELECT value FROM sample").fetchone()["value"] == "preserved"
        conn.execute("INSERT INTO sample VALUES ('new')")

    encrypted = path.read_bytes()
    assert encrypted.startswith(database.ENCRYPTED_DATABASE_HEADER)
    assert not encrypted.startswith(b"SQLite format 3\x00")

    monkeypatch.setattr(database, "_DEFAULT_CONNECTION", None)
    with database.get_connection() as conn:
        values = [row["value"] for row in conn.execute("SELECT value FROM sample")]
    assert values == ["preserved", "new"]


def test_managed_document_is_encrypted_and_materialized_only_temporarily(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    path = tmp_path / "document.txt"
    path.write_bytes(b"private contents")
    monkeypatch.setattr(
        protection,
        "protect_bytes",
        lambda content, description: b"protected:" + content,
    )
    monkeypatch.setattr(
        protection,
        "unprotect_bytes",
        lambda content, description: content.removeprefix(b"protected:"),
    )

    protection.encrypt_file_at_rest(path)

    assert path.read_bytes().startswith(protection.ENCRYPTED_FILE_HEADER)
    assert protection.read_file_bytes(path) == b"private contents"
    with protection.materialize_file(path) as temporary:
        assert temporary != path
        assert temporary.read_bytes() == b"private contents"
        assert path.read_bytes().startswith(protection.ENCRYPTED_FILE_HEADER)
    assert not temporary.exists()


def test_startup_migration_encrypts_existing_managed_documents(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "legacy.db"
    database.init_db(db_path)
    document_path = tmp_path / "legacy-document.pdf"
    document_path.write_bytes(b"legacy plaintext")
    with database.get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,status
            ) VALUES (?,?,?,?,?,?)
            """,
            (
                document_path.name,
                document_path.name,
                str(document_path),
                str(document_path),
                "legacy-file-hash",
                "needs_review",
            ),
        )
    monkeypatch.setattr(
        protection,
        "protect_bytes",
        lambda content, description: b"protected:" + content,
    )

    assert protection.migrate_managed_document_files(db_path) == 1
    assert document_path.read_bytes().startswith(protection.ENCRYPTED_FILE_HEADER)


def test_read_protected_file_upgrades_legacy_plaintext_secret(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    path = tmp_path / "settings.json"
    path.write_bytes(b'{"password":"secret"}')
    monkeypatch.setattr(
        protection,
        "protect_bytes",
        lambda content, description: b"protected:" + content,
    )
    monkeypatch.setattr(
        protection,
        "unprotect_bytes",
        lambda content, description: content.removeprefix(b"protected:"),
    )

    assert protection.read_protected_file(path, "settings") == b'{"password":"secret"}'
    assert path.read_bytes().startswith(protection.ENCRYPTED_FILE_HEADER)
