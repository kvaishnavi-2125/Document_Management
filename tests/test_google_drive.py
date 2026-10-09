from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from docvault.agent.core import database
from docvault.agent.cloud import google_drive
from docvault.agent.api import routes_documents


class _FilesApi:
    def __init__(self):
        self.updates = []
        self.creates = []
        self.remote_parents = ["source-folder"]

    def list(self, **kwargs):
        return _Request({"files": []})

    def create(self, **kwargs):
        self.creates.append(kwargs)
        return _Request({"id": "category-folder"})

    def get(self, **kwargs):
        return _Request({"id": "drive-file", "name": "Old name.pdf", "parents": self.remote_parents})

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


class _FolderFilesApi:
    def get(self, **kwargs):
        return _Request(
            {
                "id": kwargs["fileId"],
                "name": "Source",
                "mimeType": "application/vnd.google-apps.folder",
            }
        )


class _FolderDriveService:
    def files(self):
        return _FolderFilesApi()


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
            (
                "old.pdf",
                "new-private.pdf",
                str(db_path.parent / "old.pdf"),
                str(db_path.parent / "new.pdf"),
                "drive-hash",
                "private_document",
                "processed",
            ),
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
    monkeypatch.setattr(
        google_drive,
        "get_settings",
        lambda: SimpleNamespace(data_dir=db_path.parent),
    )

    result = google_drive.writeback_drive_document(1)

    assert result["status"] == "written_back"
    assert service.api.updates[0]["addParents"] == "category-folder"
    assert service.api.updates[0]["removeParents"] == "source-folder"
    with database.get_connection(db_path) as conn:
        assert conn.execute(
            "SELECT writeback_status FROM drive_files WHERE drive_file_id='drive-file'"
        ).fetchone()["writeback_status"] == "complete"


def test_drive_writeback_creates_category_in_approved_source_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive-category.db"
    _drive_store(db_path, enabled=1)
    with database.get_connection(db_path) as conn:
        conn.execute(
            "UPDATE documents SET proposed_folder=? WHERE id=1",
            (str(db_path.parent / "local-working-copy" / "Education"),),
        )
        conn.execute(
            "UPDATE drive_files SET parent_folder_id='nested-source-folder' WHERE drive_file_id='drive-file'"
        )
    service = _DriveService()
    service.api.remote_parents = ["nested-source-folder"]
    monkeypatch.setattr(google_drive, "get_connection", lambda: database.get_connection(db_path))
    monkeypatch.setattr(google_drive, "_service", lambda: service)
    monkeypatch.setattr(
        google_drive,
        "get_settings",
        lambda: SimpleNamespace(data_dir=db_path.parent),
    )

    result = google_drive.writeback_drive_document(1)

    assert result["folder"] == "Education"
    assert service.api.creates[0]["body"]["name"] == "Education"
    assert service.api.creates[0]["body"]["parents"] == ["source-folder"]
    assert service.api.updates[0]["addParents"] == "category-folder"
    assert service.api.updates[0]["removeParents"] == "nested-source-folder"


@pytest.mark.parametrize(
    ("name", "mime_type", "expected"),
    [
        ("1", "application/pdf", ("1.pdf", None)),
        ("2", "image/jpeg", ("2.jpg", None)),
        ("3", "image/png", ("3.png", None)),
        ("notes.txt", "application/octet-stream", ("notes.txt", None)),
        (
            "Document",
            "application/vnd.google-apps.document",
            ("Document.pdf", "application/pdf"),
        ),
    ],
)
def test_drive_download_infers_supported_extension_from_mime_type(
    name: str,
    mime_type: str,
    expected: tuple[str, str | None],
):
    assert google_drive._drive_download_name(name, mime_type) == expected


def test_drive_download_error_includes_unsupported_mime_type():
    with pytest.raises(ValueError, match="MIME type: application/octet-stream"):
        google_drive._drive_download_name("1", "application/octet-stream")


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b"%PDF-1.7 document", ".pdf"),
        (b"\xff\xd8\xff\xdbimage", ".jpg"),
        (b"\x89PNG\r\n\x1a\nimage", ".png"),
        (b"plain text document", ".txt"),
        (b"\x00\x01\x02\x03", None),
    ],
)
def test_drive_download_detects_extensionless_file_content(
    tmp_path: Path,
    content: bytes,
    expected: str | None,
):
    downloaded = tmp_path / "drive-file.download"
    downloaded.write_bytes(content)

    assert google_drive._detect_download_extension(downloaded) == expected


def test_drive_download_uses_content_signature_when_name_and_mime_are_unknown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    import googleapiclient.http

    class _DownloadFilesApi:
        def get_media(self, **_kwargs):
            return object()

    class _DownloadService:
        def files(self):
            return _DownloadFilesApi()

    class _Downloader:
        def __init__(self, destination, _request):
            self.destination = destination

        def next_chunk(self):
            self.destination.write(b"%PDF-1.7 downloaded content")
            return None, True

    download_dir = tmp_path / "drive_imports"
    download_dir.mkdir()
    monkeypatch.setattr(google_drive, "drive_download_dir", lambda: download_dir)
    monkeypatch.setattr(google_drive, "encrypt_file_at_rest", lambda _path: None)
    monkeypatch.setattr(googleapiclient.http, "MediaIoBaseDownload", _Downloader)

    result = google_drive._download_file(
        _DownloadService(),
        {"id": "drive-id", "name": "1", "mimeType": "application/octet-stream"},
    )

    assert result.name == "1.pdf"
    assert result.read_bytes() == b"%PDF-1.7 downloaded content"


def test_drive_writeback_removes_local_document_copies(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive-only.db"
    _drive_store(db_path, enabled=1)
    data_dir = tmp_path / "data"
    local_document = data_dir / "managed" / "document.pdf"
    local_download = data_dir / "drive_imports" / "download.pdf"
    local_document.parent.mkdir(parents=True)
    local_download.parent.mkdir(parents=True)
    local_document.write_bytes(b"managed copy")
    local_download.write_bytes(b"downloaded copy")
    with database.get_connection(db_path) as conn:
        conn.execute(
            "UPDATE documents SET current_path=? WHERE id=1",
            (str(local_document),),
        )
        conn.execute(
            "UPDATE drive_files SET local_path=? WHERE drive_file_id='drive-file'",
            (str(local_download),),
        )

    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(google_drive, "_service", lambda: _DriveService())
    monkeypatch.setattr(
        google_drive,
        "get_settings",
        lambda: SimpleNamespace(data_dir=data_dir),
    )

    result = google_drive.writeback_drive_document(1)

    assert result["local_copy_removed"] is True
    assert not local_document.exists()
    assert not local_download.exists()
    with database.get_connection(db_path) as conn:
        assert conn.execute(
            "SELECT local_path FROM drive_files WHERE drive_file_id='drive-file'"
        ).fetchone()["local_path"] is None


def test_drive_writeback_failure_preserves_local_document(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive-retry.db"
    _drive_store(db_path, enabled=1)
    local_document = db_path.parent / "new.pdf"
    local_document.write_bytes(b"retryable document")
    service = _DriveService()

    def fail_update(**_kwargs):
        raise OSError("Drive update failed")

    monkeypatch.setattr(
        service.api,
        "update",
        fail_update,
    )
    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(google_drive, "_service", lambda: service)
    monkeypatch.setattr(
        google_drive,
        "get_settings",
        lambda: SimpleNamespace(data_dir=db_path.parent),
    )

    with pytest.raises(OSError, match="Drive update failed"):
        google_drive.writeback_drive_document(1)

    assert local_document.is_file()


def test_reprocessing_drive_document_resets_completed_writeback_for_new_classification(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive-reprocess.db"
    _drive_store(db_path, enabled=1)
    local_document = tmp_path / "old.pdf"
    local_document.write_bytes(b"document content")
    with database.get_connection(db_path) as conn:
        conn.execute(
            "UPDATE documents SET current_path=?,status='processed' WHERE id=1",
            (str(local_document),),
        )
        conn.execute(
            """
            UPDATE drive_files SET writeback_status='complete'
            WHERE drive_file_id='drive-file'
            """
        )
    monkeypatch.setattr(
        routes_documents,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(routes_documents, "sha256_file", lambda _path: "new-content-hash")
    monkeypatch.setattr(routes_documents, "process_document", lambda *_args, **_kwargs: 1)
    observed = {}

    def writeback(document_id):
        with database.get_connection(db_path) as conn:
            observed["writeback_status"] = conn.execute(
                "SELECT writeback_status FROM drive_files WHERE document_id=?",
                (document_id,),
            ).fetchone()["writeback_status"]
        return {"status": "written_back"}

    monkeypatch.setattr(routes_documents, "writeback_drive_document", writeback)

    result = routes_documents._reprocess_document(1)

    assert result["status"] == "reprocessed"
    assert observed["writeback_status"] == "pending"


def test_approved_auto_organize_source_enables_drive_writeback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "source-approval.db"
    database.init_db(db_path)
    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(google_drive, "_service", lambda: _FolderDriveService())

    result = google_drive.add_drive_source(
        "source-folder-id",
        writeback_enabled=True,
    )

    assert result["sources"][0]["writeback_enabled"] == 1


def test_drive_document_can_be_fetched_again_after_local_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "drive-fetch.db"
    database.init_db(db_path)
    with database.get_connection(db_path) as conn:
        source_id = conn.execute(
            "INSERT INTO drive_sources(folder_id,name) VALUES (?,?)",
            ("source-folder", "Source"),
        ).lastrowid
        document_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256
            ) VALUES (?,?,?,?,?)
            """,
            (
                "cloud.pdf",
                "cloud.pdf",
                str(tmp_path / "deleted.pdf"),
                str(tmp_path / "deleted.pdf"),
                "cloud-hash",
            ),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO drive_files(drive_file_id,source_id,document_id,name,mime_type)
            VALUES (?,?,?,?,?)
            """,
            ("cloud-drive-id", source_id, document_id, "cloud.pdf", "application/pdf"),
        )
    downloaded_path = tmp_path / "temporary-download.pdf"
    downloaded_path.write_bytes(b"document content from Drive")
    monkeypatch.setattr(
        google_drive,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(google_drive, "_service", lambda: _DriveService())
    monkeypatch.setattr(
        google_drive,
        "_download_file",
        lambda *_args, **_kwargs: downloaded_path,
    )

    with google_drive.materialize_drive_document(document_id) as path:
        assert path.read_bytes() == b"document content from Drive"

    assert not downloaded_path.exists()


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
