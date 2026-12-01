from __future__ import annotations

import io
import json
import logging
import re
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator
from zipfile import BadZipFile, ZipFile

from docvault.agent.core.config import get_settings
from docvault.agent.core.categories import require_category
from docvault.agent.core.database import get_connection, init_db, row_to_dict
from docvault.agent.core.hashing import sha256_file
from docvault.agent.pipeline.naming import unique_path
from docvault.agent.pipeline.preprocess import SUPPORTED_EXTENSIONS
from docvault.agent.pipeline.processor import process_document
from docvault.agent.core.config import get_doc_types
from docvault.agent.core.audit import write_audit
from docvault.agent.core.protection import (
    encrypt_file_at_rest,
    materialize_file,
    read_protected_file,
    store_protected_file,
)

logger = logging.getLogger(__name__)
_DRIVE_SYNC_LOCK = threading.Lock()


SCOPES = ["https://www.googleapis.com/auth/drive"]
GOOGLE_DOC_EXPORTS = {
    "application/vnd.google-apps.document": (".pdf", "application/pdf"),
    "application/vnd.google-apps.spreadsheet": (".pdf", "application/pdf"),
    "application/vnd.google-apps.presentation": (".pdf", "application/pdf"),
    "application/vnd.google-apps.drawing": (".pdf", "application/pdf"),
}
DRIVE_MIME_EXTENSIONS = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/tiff": ".tif",
    "application/x-pdf": ".pdf",
    "text/html": ".html",
    "text/plain": ".txt",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}


def credentials_path() -> Path:
    return get_settings().config_dir / "google_credentials.json"


def token_path() -> Path:
    return get_settings().database_path.parent / "google_drive_token.json"


def drive_download_dir() -> Path:
    path = get_settings().data_dir / "drive_imports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def google_drive_available() -> bool:
    try:
        import google.auth.transport.requests  # noqa: F401
        import googleapiclient.discovery  # noqa: F401
        import googleapiclient.http  # noqa: F401
        from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: F401
    except Exception:
        return False
    return True


def is_configured() -> bool:
    return credentials_path().is_file()


def is_connected() -> bool:
    return token_path().is_file()


def connect_google_drive() -> dict[str, Any]:
    if not google_drive_available():
        raise RuntimeError("Install Google Drive dependencies with: pip install -r requirements.txt")
    if not is_configured():
        raise RuntimeError(f"Missing Google OAuth client file: {credentials_path()}")

    from google_auth_oauthlib.flow import InstalledAppFlow

    client_config_bytes = read_protected_file(
        credentials_path(),
        "Google Drive OAuth client credentials",
    )
    client_config = json.loads(client_config_bytes)
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    credentials = flow.run_local_server(port=0, open_browser=True, prompt="consent")
    store_protected_file(token_path(), credentials.to_json().encode("utf-8"), "Google Drive OAuth token")
    store_protected_file(
        credentials_path(),
        client_config_bytes,
        "Google Drive OAuth client credentials",
    )
    return {"connected": True}


def drive_status() -> dict[str, Any]:
    init_db()
    sources = list_drive_sources()
    return {
        "available": google_drive_available(),
        "configured": is_configured(),
        "connected": is_connected(),
        "credentials_path": str(credentials_path()),
        "token_path": str(token_path()),
        "sources": sources,
    }


def add_drive_source(
    folder: str,
    name: str | None = None,
    recursive: bool = False,
    writeback_enabled: bool = False,
) -> dict[str, Any]:
    init_db()
    folder_id = parse_folder_id(folder)
    service = _service()
    metadata = service.files().get(fileId=folder_id, fields="id,name,mimeType").execute()
    if metadata.get("mimeType") != "application/vnd.google-apps.folder":
        raise ValueError("Google Drive source must be a folder")
    display_name = name or metadata.get("name") or folder_id
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO drive_sources(folder_id,name,status,recursive,writeback_enabled)
            VALUES (?,?,?,?,?)
            ON CONFLICT(folder_id) DO UPDATE SET
              name=excluded.name,
              status='enabled',
              recursive=excluded.recursive,
              writeback_enabled=excluded.writeback_enabled,
              last_error=NULL
            """,
            (folder_id, display_name, "enabled", int(recursive), int(writeback_enabled)),
        )
    return {"sources": list_drive_sources()}


def update_drive_source(
    folder_id: str,
    status: str | None = None,
    recursive: bool | None = None,
    writeback_enabled: bool | None = None,
) -> dict[str, Any]:
    if status is not None and status not in {"enabled", "paused"}:
        raise ValueError("Drive source status must be enabled or paused")
    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM drive_sources WHERE folder_id=?", (folder_id,)).fetchone()
        if not existing:
            raise ValueError("Drive source not found")
        if status is not None:
            conn.execute("UPDATE drive_sources SET status=?, last_error=NULL WHERE folder_id=?", (status, folder_id))
        if recursive is not None:
            conn.execute("UPDATE drive_sources SET recursive=? WHERE folder_id=?", (int(recursive), folder_id))
        if writeback_enabled is not None:
            conn.execute(
                "UPDATE drive_sources SET writeback_enabled=? WHERE folder_id=?",
                (int(writeback_enabled), folder_id),
            )
    return {"sources": list_drive_sources()}


def remove_drive_source(folder_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        conn.execute("UPDATE drive_sources SET status='removed' WHERE folder_id=?", (folder_id,))
    return {"sources": list_drive_sources()}


def list_drive_sources() -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM drive_sources WHERE status!='removed' ORDER BY added_at DESC"
        ).fetchall()
        sources = [row_to_dict(row) or {} for row in rows]
        for source in sources:
            files = conn.execute(
                """
                SELECT f.drive_file_id,f.name,f.status,f.last_error,f.document_id,
                       f.writeback_status,
                       d.current_filename AS matched_filename,
                       d.document_type AS matched_document_type
                FROM drive_files f
                LEFT JOIN documents d ON d.id=f.document_id
                WHERE f.source_id=?
                ORDER BY f.downloaded_at DESC,f.id DESC
                LIMIT 20
                """,
                (source["id"],),
            ).fetchall()
            source["recent_files"] = [row_to_dict(file) or {} for file in files]
    return sources


def sync_drive_sources() -> dict[str, Any]:
    if not _DRIVE_SYNC_LOCK.acquire(blocking=False):
        return {"status": "already_running", "sources": list_drive_sources()}
    try:
        return _sync_drive_sources_locked()
    finally:
        _DRIVE_SYNC_LOCK.release()


def queue_drive_sync() -> dict[str, Any]:
    init_db()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            UPDATE drive_sources
            SET sync_status='queued',sync_total=0,sync_processed=0,
                sync_current_file=NULL,last_error=NULL
            WHERE status='enabled' AND sync_status NOT IN ('queued','running')
            """
        )
        updated_count = cursor.rowcount
        sources = conn.execute(
            "SELECT * FROM drive_sources WHERE status!='removed' ORDER BY added_at DESC"
        ).fetchall()
    mapped_sources = [row_to_dict(row) or {} for row in sources]
    if not mapped_sources:
        sync_status = "no_sources"
    elif updated_count > 0:
        sync_status = "queued"
    elif any(source["sync_status"] in {"queued", "running"} for source in mapped_sources):
        sync_status = "already_running"
    else:
        sync_status = "queued"
    return {"status": sync_status, "sources": mapped_sources}


def _sync_drive_sources_locked() -> dict[str, Any]:
    summary = {"seen": 0, "downloaded": 0, "duplicates": 0, "failed": 0, "sources": []}
    with get_connection() as conn:
        sources = conn.execute("SELECT * FROM drive_sources WHERE status='enabled'").fetchall()
    if not sources:
        summary["status"] = "completed"
        summary["items"] = list_drive_sources()
        return summary
    try:
        service = _service()
    except Exception as exc:
        logger.warning("Google Drive sync aborted: %s", exc)
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE drive_sources SET sync_status='failed',last_error=?,
                    sync_current_file=NULL
                WHERE status='enabled' AND sync_status IN ('queued','running')
                """,
                (str(exc)[:500],),
            )
        summary["status"] = "failed"
        summary["error"] = str(exc)
        summary["sources"] = list_drive_sources()
        return summary
    for source in sources:
        result = _sync_source(service, row_to_dict(source) or {})
        summary["seen"] += result["seen"]
        summary["downloaded"] += result["downloaded"]
        summary["duplicates"] += result["duplicates"]
        summary["failed"] += result["failed"]
        summary["sources"].append(result)
    summary["status"] = (
        "completed_with_errors" if summary["failed"] else "completed"
    )
    summary["items"] = list_drive_sources()
    return summary


def parse_folder_id(value: str) -> str:
    cleaned = value.strip()
    patterns = [
        r"/folders/([A-Za-z0-9_-]+)",
        r"[?&]id=([A-Za-z0-9_-]+)",
        r"^([A-Za-z0-9_-]{10,})$",
    ]
    for pattern in patterns:
        match = re.search(pattern, cleaned)
        if match:
            return match.group(1)
    raise ValueError("Paste a Google Drive folder URL or folder ID")


def _sync_source(service, source: dict[str, Any]) -> dict[str, Any]:
    source_id = int(source["id"])
    folder_id = str(source["folder_id"])
    recursive = bool(source.get("recursive", 0))
    result = {"folder_id": folder_id, "name": source.get("name"), "seen": 0, "downloaded": 0, "duplicates": 0, "failed": 0}
    try:
        _set_source_sync_state(source_id, "running", current_file=None, total=0, processed=0)
        files = _list_files(service, folder_id, recursive=recursive)
        result["seen"] = len(files)
        _set_source_sync_state(
            source_id,
            "running",
            current_file=None,
            total=len(files),
            processed=0,
        )
        for item in files:
            name = str(item.get("name") or item["id"])
            _set_source_sync_state(
                source_id,
                "running",
                current_file=name,
                total=len(files),
                processed=sum(
                    result[key] for key in ("downloaded", "duplicates", "failed")
                ),
            )
            outcome = _download_and_process(service, source_id, item)
            result[outcome] += 1
            _set_source_sync_state(
                source_id,
                "running",
                current_file=name,
                total=len(files),
                processed=sum(
                    result[key] for key in ("downloaded", "duplicates", "failed")
                ),
            )
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE drive_sources SET last_sync_at=CURRENT_TIMESTAMP,
                  files_seen=files_seen+?, files_downloaded=files_downloaded+?,
                  duplicate_skipped=duplicate_skipped+?, error_count=error_count+?,
                  last_error=?,sync_status=?,sync_total=?,sync_processed=?,
                  sync_current_file=NULL
                WHERE id=?
                """,
                (
                    result["seen"],
                    result["downloaded"],
                    result["duplicates"],
                    result["failed"],
                    f"{result['failed']} file(s) failed during sync"
                    if result["failed"]
                    else None,
                    "completed_with_errors" if result["failed"] else "completed",
                    result["seen"],
                    result["seen"],
                    source_id,
                ),
            )
    except Exception as exc:  # noqa: BLE001
        result["failed"] += 1
        logger.exception("Google Drive folder sync failed for %s", folder_id)
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE drive_sources SET error_count=error_count+1,last_error=?,
                    last_sync_at=CURRENT_TIMESTAMP,sync_status='failed',
                    sync_current_file=NULL
                WHERE id=?
                """,
                (str(exc)[:500], source_id),
            )
    return result


def _set_source_sync_state(
    source_id: int,
    status: str,
    *,
    current_file: str | None,
    total: int,
    processed: int,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE drive_sources SET sync_status=?,sync_current_file=?,
                sync_total=?,sync_processed=?
            WHERE id=?
            """,
            (status, current_file, total, processed, source_id),
        )


def _download_and_process(service, source_id: int, item: dict[str, Any]) -> str:
    file_id = item["id"]
    name = item.get("name") or file_id
    mime_type = item.get("mimeType")
    md5_checksum = item.get("md5Checksum")
    modified_time = item.get("modifiedTime")
    with get_connection() as conn:
        existing_drive = conn.execute(
            """
            SELECT f.document_id,f.status,f.writeback_status,f.modified_time,
                   f.md5_checksum,s.writeback_enabled
            FROM drive_files f
            JOIN drive_sources s ON s.id=f.source_id
            WHERE f.drive_file_id=?
            """,
            (file_id,),
        ).fetchone()
        content_unchanged = bool(
            existing_drive
            and md5_checksum
            and existing_drive["md5_checksum"] == md5_checksum
        )
        timestamp_unchanged = bool(
            existing_drive and existing_drive["modified_time"] == modified_time
        )
        if (
            existing_drive
            and existing_drive["status"] in {"processed", "duplicate"}
            and (content_unchanged or timestamp_unchanged)
        ):
            with get_connection() as conn:
                conn.execute(
                    """
                    UPDATE drive_files
                    SET name=?,mime_type=?,md5_checksum=COALESCE(?,md5_checksum),
                        modified_time=COALESCE(?,modified_time),
                        parent_folder_id=COALESCE(?,parent_folder_id)
                    WHERE drive_file_id=?
                    """,
                    (
                        name,
                        mime_type,
                        md5_checksum,
                        modified_time,
                        (item.get("parents") or [None])[0],
                        file_id,
                    ),
                )
            if (
                existing_drive["status"] == "processed"
                and existing_drive["writeback_enabled"]
                and existing_drive["writeback_status"] != "complete"
                and existing_drive["document_id"] is not None
            ):
                try:
                    writeback_drive_document(int(existing_drive["document_id"]))
                except Exception as exc:  # noqa: BLE001
                    with get_connection() as conn:
                        conn.execute(
                            """
                            UPDATE drive_files SET writeback_status='failed',last_error=?
                            WHERE drive_file_id=?
                            """,
                            (str(exc)[:500], file_id),
                        )
                    logger.exception("Google Drive write-back retry failed for %s", file_id)
                    return "failed"
            return "duplicates"

    try:
        with get_connection() as conn:
            _upsert_drive_file(conn, source_id, item, None, "processing", None)
        local_path = _download_file(service, item)
        file_hash = sha256_file(local_path)
        with get_connection() as conn:
            duplicate = conn.execute("SELECT id FROM documents WHERE sha256=?", (file_hash,)).fetchone()
            if duplicate:
                _upsert_drive_file(conn, source_id, item, None, "duplicate", int(duplicate["id"]))
                local_path.unlink(missing_ok=True)
                return "duplicates"
        document_id = process_document(local_path, file_hash)
        with get_connection() as conn:
            _upsert_drive_file(conn, source_id, item, str(local_path), "processed", document_id)
            source = conn.execute(
                "SELECT writeback_enabled FROM drive_sources WHERE id=?",
                (source_id,),
            ).fetchone()
            document = conn.execute(
                "SELECT status FROM documents WHERE id=?",
                (document_id,),
            ).fetchone()
        if source and source["writeback_enabled"] and document and document["status"] == "processed":
            try:
                writeback_drive_document(document_id)
            except Exception as exc:
                with get_connection() as conn:
                    conn.execute(
                        """
                        UPDATE drive_files SET writeback_status='failed',last_error=?
                        WHERE drive_file_id=?
                        """,
                        (str(exc)[:500], file_id),
                    )
                return "failed"
        return "downloaded"
    except Exception as exc:  # noqa: BLE001
        with get_connection() as conn:
            _upsert_drive_file(conn, source_id, item, None, "failed", None, str(exc))
        return "failed"


def _download_file(service, item: dict[str, Any]) -> Path:
    file_id = item["id"]
    name = Path(item.get("name") or file_id).name
    mime_type = item.get("mimeType")
    needs_content_detection = False
    try:
        name, export_mime = _drive_download_name(name, mime_type)
    except ValueError:
        if Path(name).suffix.lower() in SUPPORTED_EXTENSIONS:
            raise
        name = f"{name}.download"
        export_mime = None
        needs_content_detection = True
    if export_mime:
        request = service.files().export_media(fileId=file_id, mimeType=export_mime)
    else:
        request = service.files().get_media(fileId=file_id)

    from googleapiclient.http import MediaIoBaseDownload

    target = unique_path(drive_download_dir() / name)
    with target.open("wb") as output_file:
        downloader = MediaIoBaseDownload(output_file, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
    if needs_content_detection:
        detected_extension = _detect_download_extension(target)
        if detected_extension is None:
            target.unlink(missing_ok=True)
            raise ValueError(
                f"Unsupported Drive file type: {item.get('name') or file_id} "
                f"(MIME type: {mime_type or 'unknown'}; file content is not a supported document)"
            )
        downloaded_path = target
        target = unique_path(downloaded_path.with_suffix(detected_extension))
        downloaded_path.replace(target)
    encrypt_file_at_rest(target)
    return target


def _detect_download_extension(path: Path) -> str | None:
    with path.open("rb") as source:
        header = source.read(8192)
    if header.startswith(b"%PDF-"):
        return ".pdf"
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return ".tif"
    try:
        with ZipFile(path) as archive:
            if "word/document.xml" in archive.namelist():
                return ".docx"
    except (BadZipFile, OSError):
        pass
    try:
        text = header.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    if not text or "\x00" in text:
        return None
    if any(ord(character) < 32 and character not in "\r\n\t\f" for character in text):
        return None
    if re.match(r"\s*(?:<!doctype\s+html|<html\b)", text, flags=re.IGNORECASE):
        return ".html"
    return ".txt"


def _drive_download_name(name: str, mime_type: str | None) -> tuple[str, str | None]:
    extension = Path(name).suffix.lower()
    if mime_type in GOOGLE_DOC_EXPORTS:
        export_extension, export_mime = GOOGLE_DOC_EXPORTS[mime_type]
        if not name.lower().endswith(export_extension):
            name = f"{name}{export_extension}"
        return name, export_mime
    if extension in SUPPORTED_EXTENSIONS:
        return name, None

    inferred_extension = DRIVE_MIME_EXTENSIONS.get(str(mime_type or "").lower())
    if inferred_extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported Drive file type: {name} (MIME type: {mime_type or 'unknown'})"
        )
    stem = Path(name).stem if extension else name
    return f"{stem}{inferred_extension}", None


@contextmanager
def materialize_drive_document(document_id: int) -> Iterator[Path]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT d.current_path,f.drive_file_id
            FROM documents d
            LEFT JOIN drive_files f ON f.document_id=d.id
            WHERE d.id=?
            """,
            (document_id,),
        ).fetchone()
    if row is None:
        raise FileNotFoundError(f"Document not found: {document_id}")

    local_path = Path(row["current_path"])
    if local_path.is_file():
        with materialize_file(local_path) as readable_path:
            yield readable_path
        return
    if not row["drive_file_id"]:
        raise FileNotFoundError(f"Document file missing: {local_path}")

    downloaded_path = download_drive_document(document_id)
    try:
        with materialize_file(downloaded_path) as readable_path:
            yield readable_path
    finally:
        downloaded_path.unlink(missing_ok=True)


def download_drive_document(
    document_id: int,
    *,
    refresh_tracking: bool = False,
) -> Path:
    item = get_drive_document_info(document_id)
    service = _service()
    local_path = _download_file(service, item)
    if refresh_tracking:
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE drive_files
                SET name=?,mime_type=?,md5_checksum=COALESCE(?,md5_checksum),
                    modified_time=COALESCE(?,modified_time),local_path=?
                WHERE drive_file_id=?
                """,
                (
                    item.get("name") or item["id"],
                    item.get("mimeType"),
                    item.get("md5Checksum"),
                    item.get("modifiedTime"),
                    str(local_path),
                    item["id"],
                ),
            )
    return local_path


def get_drive_file_info(drive_file_id: str) -> dict[str, Any]:
    item = _service().files().get(
        fileId=drive_file_id,
        fields="id,name,mimeType,md5Checksum,modifiedTime,parents",
    ).execute()
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE drive_files
            SET name=?,mime_type=?,md5_checksum=COALESCE(?,md5_checksum),
                modified_time=COALESCE(?,modified_time),
                parent_folder_id=COALESCE(?,parent_folder_id)
            WHERE drive_file_id=?
            """,
            (
                item.get("name") or drive_file_id,
                item.get("mimeType"),
                item.get("md5Checksum"),
                item.get("modifiedTime"),
                (item.get("parents") or [None])[0],
                drive_file_id,
            ),
        )
    return item


def get_drive_document_info(document_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT drive_file_id FROM drive_files WHERE document_id=?",
            (document_id,),
        ).fetchone()
    if row is None:
        raise FileNotFoundError(
            f"Document {document_id} is not linked to Google Drive"
        )

    return get_drive_file_info(row["drive_file_id"])


def retry_drive_file(drive_file_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT source_id,status FROM drive_files WHERE drive_file_id=?",
            (drive_file_id,),
        ).fetchone()
    if row is None:
        raise FileNotFoundError(f"Drive file is not tracked: {drive_file_id}")
    if row["status"] != "failed":
        raise ValueError("Only failed Drive documents can be retried here")

    service = _service()
    item = service.files().get(
        fileId=drive_file_id,
        fields="id,name,mimeType,md5Checksum,modifiedTime,parents",
    ).execute()
    result = _download_and_process(service, int(row["source_id"]), item)
    with get_connection() as conn:
        refreshed = conn.execute(
            "SELECT last_error FROM drive_files WHERE drive_file_id=?",
            (drive_file_id,),
        ).fetchone()
    return {
        "status": result,
        "error": refreshed["last_error"] if result == "failed" and refreshed else None,
    }


def _list_files(service, folder_id: str, *, recursive: bool) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    folders = [folder_id]
    seen_folders = set()
    while folders:
        current = folders.pop(0)
        if current in seen_folders:
            continue
        seen_folders.add(current)
        page_token = None
        while True:
            response = service.files().list(
                q=f"'{current}' in parents and trashed=false",
                spaces="drive",
                fields="nextPageToken, files(id,name,mimeType,md5Checksum,modifiedTime,size,parents,appProperties)",
                pageToken=page_token,
                pageSize=100,
            ).execute()
            for item in response.get("files", []):
                if item.get("mimeType") == "application/vnd.google-apps.folder":
                    if item.get("appProperties", {}).get("docvault_managed") == "category":
                        continue
                    if recursive:
                        folders.append(item["id"])
                else:
                    files.append(item)
            page_token = response.get("nextPageToken")
            if not page_token:
                break
    return files


def _upsert_drive_file(conn, source_id: int, item: dict[str, Any], local_path: str | None, status: str, document_id: int | None, error: str | None = None) -> None:
    conn.execute(
        """
        INSERT INTO drive_files(drive_file_id,source_id,document_id,parent_folder_id,name,mime_type,md5_checksum,modified_time,local_path,status,last_error,downloaded_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
        ON CONFLICT(drive_file_id) DO UPDATE SET
          source_id=excluded.source_id,
          document_id=excluded.document_id,
          parent_folder_id=excluded.parent_folder_id,
          name=excluded.name,
          mime_type=excluded.mime_type,
          md5_checksum=excluded.md5_checksum,
          modified_time=excluded.modified_time,
          local_path=excluded.local_path,
          status=excluded.status,
          last_error=excluded.last_error,
          downloaded_at=CURRENT_TIMESTAMP
        """,
        (
            item["id"],
            source_id,
            document_id,
            (item.get("parents") or [None])[0],
            item.get("name") or item["id"],
            item.get("mimeType"),
            item.get("md5Checksum"),
            item.get("modifiedTime"),
            local_path,
            status,
            (error or "")[:500] if error else None,
        ),
    )


def writeback_drive_document(document_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT f.drive_file_id,f.writeback_status,f.mime_type,
                   s.folder_id,s.writeback_enabled,d.current_filename,d.document_type,
                   d.proposed_folder,d.status
            FROM drive_files f
            JOIN drive_sources s ON s.id=f.source_id
            JOIN documents d ON d.id=f.document_id
            WHERE d.id=?
            """,
            (document_id,),
        ).fetchone()
    if row is None:
        raise ValueError("Document is not linked to an original Drive file")
    if not row["writeback_enabled"]:
        raise ValueError("Enable Drive write-back for this source before changing the Drive item")
    if row["status"] not in {"processed", "approved", "corrected"}:
        raise ValueError("Only reviewed or automatically filed documents can be written back")
    if row["writeback_status"] == "complete":
        _remove_local_drive_copies(document_id, row["drive_file_id"])
        return {"document_id": document_id, "status": "already_written_back"}

    service = _service()
    parent_id = row["folder_id"]
    proposed_category = Path(row["proposed_folder"]).name if row["proposed_folder"] else None
    category = (
        require_category(proposed_category)
        if proposed_category
        else get_doc_types().get(row["document_type"], {}).get("destination_folder", "Other")
    )
    escaped_category = category.replace("\\", "\\\\").replace("'", "\\'")
    folders = service.files().list(
        q=(
            f"'{parent_id}' in parents and name='{escaped_category}' "
            "and mimeType='application/vnd.google-apps.folder' and trashed=false"
        ),
        spaces="drive",
        fields="files(id,name)",
        pageSize=10,
    ).execute().get("files", [])
    if folders:
        category_id = folders[0]["id"]
    else:
        created = service.files().create(
            body={
                "name": category,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [parent_id],
                "appProperties": {"docvault_managed": "category"},
            },
            fields="id",
        ).execute()
        category_id = created["id"]

    remote = service.files().get(
        fileId=row["drive_file_id"],
        fields="id,name,parents",
    ).execute()
    existing_parents = remote.get("parents", [])
    target_name = Path(row["current_filename"]).name
    if str(row["mime_type"] or "").startswith("application/vnd.google-apps.") and target_name.lower().endswith(".pdf"):
        target_name = target_name[:-4]
    if category_id not in existing_parents:
        service.files().update(
            fileId=row["drive_file_id"],
            body={"name": target_name},
            addParents=category_id,
            removeParents=",".join(parent for parent in existing_parents if parent != category_id),
            fields="id,name,parents,modifiedTime,md5Checksum",
        ).execute()
    elif remote.get("name") != target_name:
        service.files().update(
            fileId=row["drive_file_id"],
            body={"name": target_name},
            fields="id,name,parents,modifiedTime,md5Checksum",
        ).execute()

    updated_remote = service.files().get(
        fileId=row["drive_file_id"],
        fields="id,modifiedTime,md5Checksum",
    ).execute()
    try:
        _remove_local_drive_copies(document_id, row["drive_file_id"])
    except OSError as exc:
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE drive_files SET writeback_status='failed',last_error=?
                WHERE drive_file_id=?
                """,
                (str(exc)[:500], row["drive_file_id"]),
            )
        raise RuntimeError(
            "The Drive file was organized, but its local document copy could not be removed"
        ) from exc

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE drive_files
            SET writeback_status='complete',last_error=NULL,
                modified_time=COALESCE(?,modified_time),
                md5_checksum=COALESCE(?,md5_checksum)
            WHERE drive_file_id=?
            """,
            (
                updated_remote.get("modifiedTime"),
                updated_remote.get("md5Checksum"),
                row["drive_file_id"],
            ),
        )
        write_audit(
            conn,
            document_id=document_id,
            action="drive_writeback",
            metadata={"drive_file_id": row["drive_file_id"], "name": target_name, "folder": category},
        )
    return {
        "document_id": document_id,
        "drive_file_id": row["drive_file_id"],
        "name": target_name,
        "folder": category,
        "status": "written_back",
        "local_copy_removed": True,
    }


def _remove_local_drive_copies(document_id: int, drive_file_id: str) -> None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT d.current_path,f.local_path
            FROM documents d
            JOIN drive_files f ON f.document_id=d.id
            WHERE d.id=? AND f.drive_file_id=?
            """,
            (document_id, drive_file_id),
        ).fetchone()
    if row is None:
        raise ValueError("Drive document link disappeared before local cleanup")

    data_root = get_settings().data_dir.resolve()
    paths = {Path(value).resolve() for value in (row["current_path"], row["local_path"]) if value}
    for path in paths:
        if not path.is_relative_to(data_root):
            raise OSError(f"Refusing to remove a Drive document outside DocVault data storage: {path}")
        path.unlink(missing_ok=True)
    with get_connection() as conn:
        conn.execute(
            "UPDATE drive_files SET local_path=NULL WHERE drive_file_id=?",
            (drive_file_id,),
        )


def _service():
    if not google_drive_available():
        raise RuntimeError("Install Google Drive dependencies with: pip install -r requirements.txt")
    if not is_configured():
        raise RuntimeError(f"Missing Google OAuth client file: {credentials_path()}")
    if not is_connected():
        raise RuntimeError("Google Drive is not connected yet")

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    credentials = Credentials.from_authorized_user_info(
        json.loads(read_protected_file(token_path(), "Google Drive OAuth token")),
        scopes=SCOPES,
    )
    if not credentials.has_scopes(SCOPES):
        raise RuntimeError("Google Drive permissions changed; reconnect Drive to grant write-back access.")
    if credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(Request())
            store_protected_file(
                token_path(),
                credentials.to_json().encode("utf-8"),
                "Google Drive OAuth token",
            )
        except Exception as exc:
            logger.warning("Google Drive token refresh failed: %s", exc)
            token_p = token_path()
            if token_p.exists():
                try:
                    token_p.unlink()
                except OSError:
                    pass
            raise RuntimeError(
                f"Google Drive authorization expired or revoked ({exc}). Please reconnect Google Drive in the app."
            ) from exc
    if not credentials.valid:
        token_p = token_path()
        if token_p.exists():
            try:
                token_p.unlink()
            except OSError:
                pass
        raise RuntimeError("Google Drive token is invalid. Please reconnect Google Drive in the app.")
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def list_drive_user_folders() -> list[dict[str, str]]:
    init_db()
    if not is_connected():
        return []
    try:
        service = _service()
        res = (
            service.files()
            .list(
                q="mimeType='application/vnd.google-apps.folder' and trashed=false",
                fields="files(id, name, modifiedTime)",
                pageSize=50,
                orderBy="modifiedTime desc",
            )
            .execute()
        )
        return [{"id": f["id"], "name": f["name"]} for f in res.get("files", [])]
    except Exception:
        sources = list_drive_sources()
        return [{"id": s.get("folder_id", ""), "name": s.get("name", "")} for s in sources if s.get("folder_id")]

