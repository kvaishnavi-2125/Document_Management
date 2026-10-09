from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from docvault.agent.core import database
from docvault.agent.cloud import google_drive


class _FilesApi:
    def __init__(self):
        self.updates = []

    def list(self, **kwargs):
        return _Request({"files": []})

    def create(self, **kwargs):
        return _Request({"id": "category-folder"})

    def get(self, **kwargs):
        return _Request({"id": "drive-file", "name": "Old name.pdf", "parents": ["source-folder"]})

    def update(self, **kwargs):
        self.updates.append(kwargs)
        return _Request({"id": "drive-file", "name": kwargs.get("body", {}).get("name")})


class _Request:
    def __init__(self, result):
        self.result = result

    def execute(self):
        return self.result


class _DriveService:
    def __init__(self):
        self.api = _FilesApi()

    def files(self):
        return self.api


def _drive_store(db_path: Path, enabled: int) -> None:
    database.init_db(db_path)
    with database.get_connection(db_path) as conn:
        source = conn.execute(
            """
            INSERT INTO drive_sources(folder_id,name,writeback_enabled)
            VALUES (?,?,?)
            """,
            ("source-folder", "Source", enabled),
        )
        document = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status
            ) VALUES (?,?,?,?,?,?,?)
            """,
            ("old.pdf", "new-private.pdf", "old.pdf", "new.pdf", "drive-hash", "private_document", "processed"),
        )
        conn.execute(
            """
            INSERT INTO drive_files(
                drive_file_id,source_id,document_id,parent_folder_id,name,mime_type
            ) VALUES (?,?,?,?,?,?)
            """,
            (
                "drive-file",
                source.lastrowid,
                document.lastrowid,
                "source-folder",
                "old.pdf",
                "application/pdf",
            ),
        )


def test_drive_writeback_requires_explicit_source_opt_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive.db"
    _drive_store(db_path, enabled=0)
    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )

    with pytest.raises(ValueError, match="Enable Drive write-back"):
        google_drive.writeback_drive_document(1)


def test_drive_writeback_moves_and_renames_opted_in_document(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive.db"
    _drive_store(db_path, enabled=1)
    service = _DriveService()
    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(google_drive, "_service", lambda: service)

    result = google_drive.writeback_drive_document(1)

    assert result["status"] == "written_back"
    assert service.api.updates[0]["addParents"] == "category-folder"
    assert service.api.updates[0]["removeParents"] == "source-folder"
    with database.get_connection(db_path) as conn:
        assert conn.execute(
            "SELECT writeback_status FROM drive_files WHERE drive_file_id='drive-file'"
        ).fetchone()["writeback_status"] == "complete"


def test_drive_sync_persists_per_source_progress(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "sync-progress.db"
    database.init_db(db_path)
    with database.get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO drive_sources(folder_id,name) VALUES (?,?)",
            ("source-folder", "Source"),
        )
    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(
        google_drive,
        "_list_files",
        lambda service, folder_id, recursive: [
            {"id": "file-1", "name": "first.pdf"},
            {"id": "file-2", "name": "second.pdf"},
        ],
    )
    monkeypatch.setattr(
        google_drive,
        "_download_and_process",
        lambda service, source_id, item: "downloaded",
    )

    result = google_drive._sync_source(
        object(),
        {"id": 1, "folder_id": "source-folder", "name": "Source"},
    )

    assert result["seen"] == 2
    assert result["downloaded"] == 2
    with database.get_connection(db_path) as conn:
        source = conn.execute("SELECT * FROM drive_sources").fetchone()
    assert source["sync_status"] == "completed"
    assert source["sync_total"] == source["sync_processed"] == 2
    assert source["sync_current_file"] is None


def test_drive_marks_same_content_with_different_name_as_duplicate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive-duplicates.db"
    database.init_db(db_path)
    payload = b"same document contents"
    file_hash = hashlib.sha256(payload).hexdigest()
    with database.get_connection(db_path) as conn:
        source_id = conn.execute(
            "INSERT INTO drive_sources(folder_id,name) VALUES (?,?)",
            ("source-folder", "Source"),
        ).lastrowid
        document_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status
            ) VALUES (?,?,?,?,?,?,?)
            """,
            (
                "original-name.pdf",
                "library-document.pdf",
                "original-name.pdf",
                "library-document.pdf",
                file_hash,
                "private_document",
                "processed",
            ),
        ).lastrowid

    downloaded_file = tmp_path / "renamed-copy.pdf"
    downloaded_file.write_bytes(payload)
    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(
        google_drive,
        "_download_file",
        lambda service, item: downloaded_file,
    )
    monkeypatch.setattr(
        google_drive,
        "process_document",
        lambda *_args, **_kwargs: pytest.fail("duplicate must not be imported"),
    )

    item = {
        "id": "different-drive-id",
        "name": "renamed-copy.pdf",
        "mimeType": "application/pdf",
        "modifiedTime": "2025-03-01T12:00:00Z",
    }
    result = google_drive._download_and_process(object(), source_id, item)

    assert result == "duplicates"
    sources = google_drive.list_drive_sources()
    recent_file = sources[0]["recent_files"][0]
    assert recent_file["name"] == "renamed-copy.pdf"
    assert recent_file["status"] == "duplicate"
    assert recent_file["document_id"] == document_id
    assert recent_file["matched_filename"] == "library-document.pdf"

    monkeypatch.setattr(
        google_drive,
        "_download_file",
        lambda *_args, **_kwargs: pytest.fail("unchanged duplicate should be cached"),
    )
    assert google_drive._download_and_process(object(), source_id, item) == "duplicates"
