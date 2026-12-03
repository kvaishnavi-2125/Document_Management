from __future__ import annotations

import hashlib
import json
import logging
import mimetypes
import os
import tempfile
import textwrap
from io import BytesIO
from pathlib import Path
from typing import Literal
from uuid import uuid4

import fitz
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from docvault.agent.core.audit import write_audit
from docvault.agent.core.config import get_doc_types, get_settings
from docvault.agent.core.database import get_connection, row_to_dict
from docvault.agent.core.document_sources import local_only_document_predicate
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.protection import (
    create_plaintext_temporary,
    encrypt_file_at_rest,
    read_file_bytes,
    schedule_temporary_cleanup,
)
from docvault.agent.core.privacy import contains_aadhaar, mask_sensitive_document_payload
from docvault.agent.cloud.google_drive import (
    download_drive_document,
    materialize_drive_document,
    writeback_drive_document,
)
from docvault.agent.pipeline.dry_run import preview_organization
from docvault.agent.pipeline.executor import SELF_WRITTEN_PATHS, revert_document
from docvault.agent.pipeline.preprocess import SUPPORTED_EXTENSIONS, extract_source_text
from docvault.agent.pipeline.processor import process_document, validate_destination_path
from docvault.agent.pipeline.naming import unique_path
from docvault.agent.pipeline.printing import PRINTABLE_EXTENSIONS, create_authenticated_print_copy
from docvault.agent.search.search_service import refresh_fts

from .auth import require_token

router = APIRouter(prefix="/api/documents", tags=["documents"], dependencies=[Depends(require_token)])
logger = logging.getLogger(__name__)


class DocumentTagsPayload(BaseModel):
    tags: list[str] = Field(max_length=50)


def _render_preview(
    content: bytes,
    extension: str,
    page_index: int = 0,
    compact: bool = False,
) -> tuple[bytes, str]:
    if page_index < 0:
        raise ValueError("Invalid page index")
    if extension == ".pdf":
        with fitz.open(stream=content, filetype="pdf") as document:
            if not document.page_count:
                raise ValueError("The PDF contains no pages")
            if page_index >= document.page_count:
                raise ValueError("Page index out of range")
            page = document[page_index]
            rect = page.rect
            target_dpi = 96 if compact else 150
            max_dim = 1200 if compact else 4096
            scale = min(target_dpi / 72, max_dim / max(rect.width, rect.height, 1))
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            if compact:
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                out = BytesIO()
                img.save(out, format="JPEG", quality=82, optimize=True)
                return out.getvalue(), "image/jpeg"
            return pix.tobytes("png"), "image/png"

    if extension in {".docx", ".html", ".htm", ".txt"}:
        text = extract_source_text(content, extension)
        preview = Image.new("RGB", (1000, 1400), "white")
        draw = ImageDraw.Draw(preview)
        try:
            font = ImageFont.truetype("arial.ttf", 18)
        except OSError:
            font = ImageFont.load_default()
        display_text = text.encode("cp1252", errors="replace").decode("cp1252")
        lines = [
            line
            for paragraph in display_text.splitlines()
            for line in (textwrap.wrap(paragraph, width=94) or [""])
        ][:70]
        draw.multiline_text((40, 40), "\n".join(lines), fill=(25, 25, 25), font=font, spacing=8)
        output = BytesIO()
        if compact:
            preview.thumbnail((900, 1260))
            preview.save(output, format="JPEG", quality=82, optimize=True)
            return output.getvalue(), "image/jpeg"
        preview.save(output, format="PNG")
        return output.getvalue(), "image/png"

    with Image.open(BytesIO(content)) as image:
        image.seek(0)
        if image.width * image.height > 40_000_000:
            raise ValueError("The image dimensions are too large for a preview")
        preview = ImageOps.exif_transpose(image).convert("RGB")
        output = BytesIO()
        if compact:
            preview.thumbnail((1000, 1400))
            preview.save(output, format="JPEG", quality=82, optimize=True)
            return output.getvalue(), "image/jpeg"
        preview.save(output, format="PNG")
        return output.getvalue(), "image/png"


async def _store_upload(
    file: UploadFile,
    *,
    max_bytes: int | None = None,
    suppress_watcher: bool = False,
) -> Path:
    if not file.filename:
        raise HTTPException(400, "No file selected")
    filename = Path(file.filename.replace("\\", "/")).name
    if not filename or "\x00" in filename:
        raise HTTPException(400, "Invalid filename")
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type: {extension}")

    settings = get_settings()
    byte_limit = min(max_bytes or settings.max_upload_bytes, settings.max_upload_bytes)
    settings.inbox_dir.mkdir(parents=True, exist_ok=True)
    temporary = settings.inbox_dir / f".{uuid4().hex}.upload"
    final_path: Path | None = None
    watcher_suppressed = False
    size = 0
    try:
        with temporary.open("xb") as destination:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > byte_limit:
                    raise HTTPException(413, "Uploaded document exceeds the configured size limit")
                destination.write(chunk)
        final_path = unique_path(settings.inbox_dir / filename)
        if suppress_watcher:
            from docvault.agent.runtime import CURRENT_RUNTIME
            from docvault.agent.core.watched_folders import load_watch_targets

            if CURRENT_RUNTIME is not None and any(
                final_path.parent == folder
                or (recursive and folder in final_path.parents)
                for folder, recursive in load_watch_targets()
            ):
                SELF_WRITTEN_PATHS.add(str(final_path.resolve()))
                watcher_suppressed = True
        temporary.replace(final_path)
        try:
            encrypt_file_at_rest(final_path)
        except Exception:
            final_path.unlink(missing_ok=True)
            SELF_WRITTEN_PATHS.discard(str(final_path.resolve()))
            raise
        if watcher_suppressed:
            SELF_WRITTEN_PATHS.add(str(final_path.resolve()))
        return final_path
    except OSError:
        if final_path is not None:
            SELF_WRITTEN_PATHS.discard(str(final_path.resolve()))
        raise
    finally:
        temporary.unlink(missing_ok=True)
        await file.close()


@router.post("/preview")
async def preview_upload(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "No file selected")
    extension = Path(file.filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type: {extension}")
    try:
        content = await file.read(get_settings().max_upload_bytes + 1)
        if len(content) > get_settings().max_upload_bytes:
            raise HTTPException(413, "Uploaded document exceeds the configured size limit")
        preview, media_type = _render_preview(content, extension)
    except (fitz.FileDataError, OSError, ValueError) as exc:
        raise HTTPException(400, "Could not render a preview for this document") from exc
    finally:
        await file.close()
    return Response(content=preview, media_type=media_type, headers={"Cache-Control": "no-store"})


@router.post("/classify")
async def classify_upload(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "No file selected")
    filename = Path(file.filename.replace("\\", "/")).name
    extension = Path(filename).suffix.lower()
    if not filename or "\x00" in filename:
        raise HTTPException(400, "Invalid filename")
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type: {extension}")

    try:
        content = await file.read(get_settings().max_upload_bytes + 1)
        if not content:
            raise HTTPException(400, "The selected document is empty")
        if len(content) > get_settings().max_upload_bytes:
            raise HTTPException(413, "Uploaded document exceeds the configured size limit")

        file_hash = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory(prefix="docvault_upload_preview_") as temp_dir:
            staged_path = Path(temp_dir) / f"upload{extension}"
            staged_path.write_bytes(content)
            classification = preview_organization(staged_path)

        with get_connection() as conn:
            duplicate_row = conn.execute(
                """
                SELECT id, current_filename, current_path, document_type
                FROM documents WHERE sha256=?
                """,
                (file_hash,),
            ).fetchone()

        destination_folders = sorted(
            {
                str(rule.get("destination_folder", "Other"))
                for rule in get_doc_types().values()
                if isinstance(rule, dict)
            }
        )
        available_document_types = sorted(get_doc_types())
        duplicate = None
        if duplicate_row:
            duplicate = {
                "document_id": int(duplicate_row["id"]),
                "filename": duplicate_row["current_filename"],
                "document_type": duplicate_row["document_type"],
            }
        return {
            "filename": filename,
            "document_type": classification["document_type"],
            "confidence": classification["confidence"],
            "decision": classification["decision"],
            "proposed_filename": classification["proposed_filename"],
            "proposed_folder": Path(str(classification["proposed_folder"])).name,
            "size": classification["size"],
            "evidence": classification["evidence"],
            "available_folders": destination_folders,
            "available_document_types": available_document_types,
            "duplicate": duplicate,
        }
    except HTTPException:
        raise
    except (fitz.FileDataError, OSError, ValueError, RuntimeError) as exc:
        logger.exception("Upload classification failed for %s", filename)
        raise HTTPException(422, "Could not analyze this document") from exc
    finally:
        await file.close()


@router.get("")
def documents(local_only: bool = False, source: Literal["all", "local", "drive"] = "all"):
    local_expr = local_only_document_predicate("documents")
    if local_only or source == "local":
        source_filter = f"WHERE {local_expr}"
    elif source == "drive":
        source_filter = f"WHERE NOT ({local_expr})"
    else:
        source_filter = ""
    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT documents.*, CASE WHEN ({local_expr}) THEN 'local' ELSE 'drive' END AS source "
            f"FROM documents {source_filter} "
            "ORDER BY modified_at DESC LIMIT 200"
        ).fetchall()
        total = conn.execute(
            f"SELECT COUNT(*) AS count FROM documents {source_filter}"
        ).fetchone()["count"]
        return {"documents": [row_to_dict(row) for row in rows], "total": total}


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    filename: str | None = Form(None),
    folder: str | None = Form(None),
    document_type: str | None = Form(None),
    human_confirmed: bool = Form(False),
    destination_path: str | None = Form(None),
):
    if filename is not None:
        requested_name = filename.strip()
        extension = Path(file.filename or "").suffix.lower()
        supplied_extension = Path(requested_name).suffix.lower()
        if (
            not requested_name
            or "/" in requested_name
            or "\\" in requested_name
            or any(ord(character) < 32 or ord(character) == 127 for character in requested_name)
        ):
            raise HTTPException(400, "Filename must be a single name without control characters")
        if supplied_extension and supplied_extension != extension:
            raise HTTPException(400, "Filename extension must match the uploaded document")
    if folder is not None:
        available_folders = {
            str(rule.get("destination_folder", "Other"))
            for rule in get_doc_types().values()
            if isinstance(rule, dict)
        }
        if folder not in available_folders:
            raise HTTPException(400, "Choose one of the available document folders")
    if document_type is not None and document_type not in get_doc_types():
        raise HTTPException(400, "Choose one of the available document types")

    selected_destination = None
    if destination_path is not None:
        try:
            selected_destination = validate_destination_path(destination_path)
        except (OSError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
    if human_confirmed and selected_destination is None:
        raise HTTPException(400, "Choose where to save the confirmed upload")

    destination = await _store_upload(file, suppress_watcher=True)
    document_id = process_document(
        destination,
        sha256_file(destination),
        filename_override=filename,
        folder_override=folder,
        document_type_override=document_type,
        human_confirmed=human_confirmed,
        destination_path_override=selected_destination,
    )
    return {
        "document_id": document_id,
        "filename": destination.name,
        "status": "uploaded",
        "human_confirmed": human_confirmed,
    }


@router.post("/import")
async def import_documents(
    files: list[UploadFile] = File(...),
    mode: Literal["process", "inbox"] = "process",
):
    if not files:
        raise HTTPException(400, "Select at least one document")
    if len(files) > 25:
        raise HTTPException(413, "A single import can contain at most 25 documents")
    results = []
    total_bytes = 0
    for file in files:
        filename = file.filename or ""
        try:
            batch_remaining = 100 * 1024 * 1024 - total_bytes
            if batch_remaining <= 0:
                raise HTTPException(413, "A batch import cannot exceed 100 MiB")
            stored_path = await _store_upload(
                file,
                max_bytes=batch_remaining,
                suppress_watcher=True,
            )
            stored_size = stored_path.stat().st_size
            total_bytes += stored_size
            if mode == "process":
                document_id = process_document(stored_path, sha256_file(stored_path))
                results.append({"filename": stored_path.name, "status": "processed", "document_id": document_id})
            else:
                results.append({"filename": stored_path.name, "status": "inbox"})
        except HTTPException as exc:
            results.append({"filename": filename, "status": "failed", "error": exc.detail})
        except Exception as exc:
            logger.exception("Document import failed for %s", filename)
            results.append({"filename": filename, "status": "failed", "error": str(exc)})
    failures = sum(result["status"] == "failed" for result in results)
    status_code = 207 if failures else 200
    return JSONResponse(
        status_code=status_code,
        content={"mode": mode, "imported": len(results) - failures, "failed": failures, "results": results},
    )


@router.post("/process-inbox")
def process_inbox():
    inbox = get_settings().inbox_dir
    paths = sorted(
        path for path in inbox.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if len(paths) > 25:
        raise HTTPException(413, "The inbox contains more than 25 documents; process a smaller batch")
    total_bytes = sum(path.stat().st_size for path in paths)
    if total_bytes > 100 * 1024 * 1024:
        raise HTTPException(413, "The inbox batch exceeds 100 MiB; process a smaller batch")
    results = []
    for path in paths:
        try:
            document_id = process_document(path, sha256_file(path))
            results.append({"filename": path.name, "status": "processed", "document_id": document_id})
        except Exception as exc:
            logger.exception("Inbox processing failed for %s", path.name)
            results.append({"filename": path.name, "status": "failed", "error": str(exc)})
    failures = sum(result["status"] == "failed" for result in results)
    return JSONResponse(
        status_code=207 if failures else 200,
        content={"processed": len(results) - failures, "failed": failures, "results": results},
    )


@router.get("/{document_id}/preview")
def document_preview(document_id: int, reveal: bool = False, page: int = 0, compact: bool = False):
    with get_connection() as conn:
        row = conn.execute("SELECT current_path FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        has_aadhaar = conn.execute(
            "SELECT 1 FROM fields WHERE document_id=? AND field_name='aadhaar_number' LIMIT 1",
            (document_id,),
        ).fetchone() is not None
        if not has_aadhaar:
            has_aadhaar = any(
                contains_aadhaar(text_row["text"])
                for text_row in conn.execute(
                    "SELECT text FROM ocr_text WHERE document_id=?",
                    (document_id,),
                )
            )
        if has_aadhaar and reveal:
            write_audit(
                conn,
                document_id=document_id,
                action="sensitive_document_preview_revealed",
                metadata={"field": "aadhaar_number"},
            )
    try:
        with materialize_drive_document(document_id) as path:
            if path.stat().st_size > get_settings().max_upload_bytes:
                raise HTTPException(413, "Document exceeds the configured preview size limit")
            if has_aadhaar and not reveal:
                preview, media_type = _redacted_sensitive_preview(), "image/png"
            else:
                preview, media_type = _render_preview(
                    read_file_bytes(path),
                    path.suffix.lower(),
                    page_index=page,
                    compact=compact,
                )
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document file missing") from exc
    except (fitz.FileDataError, OSError, ValueError) as exc:
        raise HTTPException(400, "Could not render a preview for this document") from exc
    except RuntimeError as exc:
        raise HTTPException(503, f"Document file unavailable: {exc}") from exc
    resp_headers = {"Cache-Control": "no-store"}
    if has_aadhaar:
        resp_headers["X-DocVault-Has-Aadhaar"] = "1"
        if not reveal:
            resp_headers["X-DocVault-Masked"] = "1"
    return Response(content=preview, media_type=media_type, headers=resp_headers)


@router.get("/{document_id}/pages")
def document_pages(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT current_filename FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    try:
        with materialize_drive_document(document_id) as path:
            ext = path.suffix.lower()
            page_count = 1
            if ext == ".pdf":
                with fitz.open(stream=read_file_bytes(path), filetype="pdf") as pdf:
                    page_count = max(1, pdf.page_count)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document file missing") from exc
    except (fitz.FileDataError, OSError, ValueError) as exc:
        raise HTTPException(400, f"Could not inspect document pages: {exc}") from exc
    except RuntimeError as exc:
        raise HTTPException(503, f"Document file unavailable: {exc}") from exc
    return {"page_count": page_count, "filename": Path(row["current_filename"]).name}


@router.get("/{document_id}/view")
def view_document(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT current_path,current_filename FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    try:
        with materialize_drive_document(document_id) as path:
            if path.stat().st_size > get_settings().max_upload_bytes:
                raise HTTPException(413, "Document exceeds the configured download size limit")
            plaintext_path = create_plaintext_temporary(path)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document file missing") from exc
    filename = Path(row["current_filename"]).name
    media_type, _ = mimetypes.guess_type(filename)
    return FileResponse(
        plaintext_path,
        filename=filename,
        media_type=media_type or "application/octet-stream",
        content_disposition_type="inline",
        headers={"Cache-Control": "no-store"},
        background=BackgroundTask(plaintext_path.unlink, missing_ok=True),
    )


def _redacted_sensitive_preview() -> bytes:
    preview = Image.new("RGB", (720, 440), (241, 245, 249))
    draw = ImageDraw.Draw(preview)
    draw.rounded_rectangle([(24, 24), (696, 416)], radius=18, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    try:
        title_font = ImageFont.load_default(size=26)
        sub_font = ImageFont.load_default(size=18)
    except TypeError:
        title_font = ImageFont.load_default()
        sub_font = title_font
    draw.text((360, 175), "Aadhaar Preview Hidden", fill=(15, 23, 42), font=title_font, anchor="mm")
    draw.text((360, 235), "Tap 'Unmask Aadhaar Preview' below to view.", fill=(71, 85, 105), font=sub_font, anchor="mm")
    output = BytesIO()
    preview.save(output, format="PNG")
    return output.getvalue()


@router.get("/{document_id}/download")
def download_document(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT current_path,current_filename FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    try:
        with materialize_drive_document(document_id) as path:
            if path.stat().st_size > get_settings().max_upload_bytes:
                raise HTTPException(413, "Document exceeds the configured download size limit")
            plaintext_path = create_plaintext_temporary(path)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document file missing") from exc
    return FileResponse(
        plaintext_path,
        filename=Path(row["current_filename"]).name,
        headers={"Cache-Control": "no-store"},
        background=BackgroundTask(plaintext_path.unlink, missing_ok=True),
    )


@router.post("/{document_id}/print")
def print_document(document_id: int, download: bool = False):
    startfile = getattr(os, "startfile", None)
    if not download and startfile is None:
        raise HTTPException(501, "Printing is available only on Windows")
    with get_connection() as conn:
        row = conn.execute("SELECT current_path,sha256 FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    settings = get_settings()
    print_copy = settings.data_dir / "print_jobs" / f"document_{document_id}_{uuid4().hex}.pdf"
    try:
        with materialize_drive_document(document_id) as path:
            if path.suffix.lower() not in PRINTABLE_EXTENSIONS:
                raise HTTPException(415, "Authenticated printing currently supports PDF and image documents")
            if sha256_file(path) != row["sha256"]:
                raise HTTPException(409, "The document changed since it was indexed; reprocess it before printing")
            plaintext_source = create_plaintext_temporary(path)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document file missing") from exc
    plaintext_print_copy: Path | None = None
    try:
        create_authenticated_print_copy(plaintext_source, print_copy, document_id, row["sha256"])
        encrypt_file_at_rest(print_copy)
        plaintext_print_copy = create_plaintext_temporary(print_copy)
        if download:
            with get_connection() as conn:
                write_audit(
                    conn,
                    document_id=document_id,
                    action="authenticated_print_download",
                    metadata={"sha256": row["sha256"], "print_copy": str(print_copy)},
                )
            return FileResponse(
                plaintext_print_copy,
                media_type="application/pdf",
                filename=f"document_{document_id}_authenticated.pdf",
                background=BackgroundTask(plaintext_print_copy.unlink, missing_ok=True),
            )
        if os.environ.get("DOCVAULT_SIMULATION_MODE") != "true" and startfile is not None:
            startfile(str(plaintext_print_copy), "print")
    except (fitz.FileDataError, ValueError) as exc:
        raise HTTPException(422, "An authenticated print copy could not be created for this document") from exc
    except OSError as exc:
        raise HTTPException(500, "The document could not be sent to the default printer") from exc
    finally:
        plaintext_source.unlink(missing_ok=True)
        if not download and plaintext_print_copy is not None:
            schedule_temporary_cleanup(plaintext_print_copy)
    with get_connection() as conn:
        write_audit(
            conn,
            document_id=document_id,
            action="authenticated_print",
            metadata={"sha256": row["sha256"], "print_copy": str(print_copy)},
        )
    return {"document_id": document_id, "status": "sent_to_printer", "authentication_mark": True}


@router.put("/{document_id}/tags")
def update_document_tags(document_id: int, payload: DocumentTagsPayload):
    normalized_tags: list[str] = []
    seen: set[str] = set()
    for raw_tag in payload.tags:
        tag = " ".join(raw_tag.split())
        if not tag or len(tag) > 80 or any(ord(char) < 32 or ord(char) == 127 for char in tag):
            raise HTTPException(400, "Each tag must be 1-80 characters without control characters")
        folded = tag.casefold()
        if folded not in seen:
            normalized_tags.append(tag)
            seen.add(folded)

    with get_connection() as conn:
        if not conn.execute("SELECT 1 FROM documents WHERE id=?", (document_id,)).fetchone():
            raise HTTPException(404, "Document not found")
        conn.execute("DELETE FROM document_tags WHERE document_id=?", (document_id,))
        for tag in normalized_tags:
            existing = conn.execute(
                "SELECT id FROM tags WHERE lower(name)=lower(?)",
                (tag,),
            ).fetchone()
            if existing:
                tag_id = existing["id"]
            else:
                tag_id = conn.execute(
                    "INSERT INTO tags(name) VALUES (?)",
                    (tag,),
                ).lastrowid
            conn.execute(
                "INSERT INTO document_tags(document_id,tag_id) VALUES (?,?)",
                (document_id, tag_id),
            )
        refresh_fts(conn, document_id)
    return {"document_id": document_id, "tags": normalized_tags}


@router.get("/{document_id}")
def document(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        payload = row_to_dict(row)
        payload["fields"] = [row_to_dict(r) for r in conn.execute("SELECT * FROM fields WHERE document_id=?", (document_id,))]
        ocr_rows = conn.execute(
            "SELECT text FROM ocr_text WHERE document_id=? ORDER BY page_number",
            (document_id,),
        ).fetchall()
        payload["ocr_preview"] = ocr_rows[0]["text"][:1000] if ocr_rows else ""
        payload["tags"] = [
            tag["name"]
            for tag in conn.execute(
                """
                SELECT t.name FROM tags t
                JOIN document_tags dt ON dt.tag_id=t.id
                WHERE dt.document_id=? ORDER BY t.name COLLATE NOCASE
                """,
                (document_id,),
            )
        ]
        payload["contains_aadhaar"] = bool(
            any(
                field["field_name"] == "aadhaar_number"
                for field in payload["fields"]
            )
            or any(contains_aadhaar(text_row["text"]) for text_row in ocr_rows)
        )
        return mask_sensitive_document_payload(payload)


@router.post("/{document_id}/reveal-sensitive")
def reveal_sensitive_fields(document_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT field_value FROM fields WHERE document_id=? AND field_name='aadhaar_number' ORDER BY id DESC LIMIT 1",
            (document_id,),
        ).fetchone()
        if row is None:
            document = conn.execute(
                "SELECT 1 FROM documents WHERE id=?",
                (document_id,),
            ).fetchone()
            if not document:
                raise HTTPException(404, "Document not found")
            ocr_text = "\n".join(
                text_row["text"]
                for text_row in conn.execute(
                    "SELECT text FROM ocr_text WHERE document_id=?",
                    (document_id,),
                )
            )
            if not contains_aadhaar(ocr_text):
                return {"document_id": document_id, "fields": {}}
            write_audit(
                conn,
                document_id=document_id,
                action="sensitive_field_revealed",
                metadata={"field": "aadhaar_number", "detected_in_ocr": True},
            )
            return {"document_id": document_id, "fields": {}}
        write_audit(
            conn,
            document_id=document_id,
            action="sensitive_field_revealed",
            metadata={"field": "aadhaar_number"},
        )
        return {
            "document_id": document_id,
            "fields": {"aadhaar_number": row["field_value"]},
        }


@router.post("/reprocess/{document_id}")
def reprocess(document_id: int):
    return _reprocess_document(document_id)


@router.post("/{document_id}/reprocess")
def reprocess_alias(document_id: int):
    return _reprocess_document(document_id)


def _reprocess_document(document_id: int):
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
        if not row:
            raise HTTPException(404, "Document not found")
    downloaded_path: Path | None = None
    if row["drive_file_id"] is not None:
        try:
            downloaded_path = download_drive_document(
                document_id,
                refresh_tracking=True,
            )
        except FileNotFoundError as exc:
            raise HTTPException(404, "Drive document could not be downloaded") from exc
        path = downloaded_path
    else:
        path = Path(row["current_path"])
        if not path.is_file():
            raise HTTPException(404, "Document file missing")
    new_id = process_document(
        path,
        sha256_file(path),
        reprocess_document_id=document_id,
    )
    with get_connection() as conn:
        drive_source = conn.execute(
            """
            SELECT s.writeback_enabled,d.status,f.drive_file_id
            FROM drive_files f
            JOIN drive_sources s ON s.id=f.source_id
            JOIN documents d ON d.id=f.document_id
            WHERE d.id=?
            """,
            (new_id,),
        ).fetchone()
        if drive_source:
            conn.execute(
                """
                UPDATE drive_files SET writeback_status='pending',last_error=NULL
                WHERE drive_file_id=?
                """,
                (drive_source["drive_file_id"],),
            )
    if drive_source and drive_source["writeback_enabled"] and drive_source["status"] in {
        "processed",
        "approved",
        "corrected",
    }:
        writeback_drive_document(new_id)
    return {"document_id": new_id, "status": "reprocessed"}


@router.post("/revert/{document_id}")
def revert(document_id: int):
    return _revert_document(document_id)


@router.post("/{document_id}/revert")
def revert_alias(document_id: int):
    return _revert_document(document_id)


@router.post("/{document_id}/open-folder")
def open_document_folder(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT current_path FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        path = Path(row["current_path"]) if row["current_path"] else None
        if not path or not path.exists():
            drive_row = conn.execute(
                "SELECT drive_file_id, drive_parent_id, web_view_link FROM drive_files WHERE document_id=?",
                (document_id,),
            ).fetchone()
            if drive_row:
                folder_id = drive_row["drive_parent_id"]
                drive_url = (
                    f"https://drive.google.com/drive/folders/{folder_id}"
                    if folder_id
                    else (drive_row["web_view_link"] or f"https://drive.google.com/file/d/{drive_row['drive_file_id']}/view")
                )
                import webbrowser
                try:
                    webbrowser.open(drive_url)
                except Exception:
                    pass
                return {
                    "document_id": document_id,
                    "drive_url": drive_url,
                    "status": "opened_drive",
                    "message": "Opened Drive location in browser",
                }
            raise HTTPException(404, "Document file does not exist on disk")
        import subprocess
        try:
            if os.name == "nt":
                subprocess.Popen(["explorer", f"/select,{str(path.resolve())}"])
            else:
                subprocess.Popen(["xdg-open", str(path.parent.resolve())])
        except Exception as exc:
            raise HTTPException(500, f"Could not open folder: {exc}") from exc
        return {"document_id": document_id, "folder": str(path.parent), "status": "opened"}


@router.get("/{document_id}/provenance")
def document_provenance(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        doc_dict = row_to_dict(row) or {}
        fields = [row_to_dict(r) for r in conn.execute(
            "SELECT field_name, field_value, confidence, validated FROM fields WHERE document_id=?", (document_id,)
        )]
        audits = [row_to_dict(r) for r in conn.execute(
            "SELECT action, timestamp, old_filename, new_filename FROM audit_log WHERE document_id=? ORDER BY id ASC", (document_id,)
        )]
        tags = [r["name"] for r in conn.execute(
            "SELECT t.name FROM tags t JOIN document_tags dt ON dt.tag_id=t.id WHERE dt.document_id=?", (document_id,)
        )]
        evidence = []
        if doc_dict.get("evidence_json"):
            try:
                evidence = json.loads(doc_dict["evidence_json"])
            except Exception:
                evidence = [str(doc_dict["evidence_json"])]
        conf = float(doc_dict.get("classification_confidence") or 0.0)
        conf_level = "High" if conf >= 0.85 else ("Medium" if conf >= 0.65 else "Low")

        return {
            "document_id": document_id,
            "filename": doc_dict.get("current_filename"),
            "document_type": doc_dict.get("document_type"),
            "decision": doc_dict.get("decision"),
            "confidence_score": conf,
            "confidence_level": conf_level,
            "confidence_percentage": f"{int(round(conf * 100))}%",
            "physical_size": {
                "width_mm": doc_dict.get("size_width_mm"),
                "height_mm": doc_dict.get("size_height_mm"),
                "size_class": doc_dict.get("size_class"),
                "size_confidence": doc_dict.get("size_confidence"),
            },
            "evidence": evidence,
            "fields": fields,
            "tags": tags,
            "history": audits,
        }


class PurposeSharePayload(BaseModel):
    purpose: str = Field(min_length=2, max_length=120)


@router.post("/verify-printed-copy")
async def verify_printed_copy_endpoint(file: UploadFile = File(...)):
    from docvault.agent.pipeline.printing import verify_printed_copy
    suffix = Path(file.filename or "scan.png").suffix or ".png"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp.flush()
        tmp_name = tmp.name
    tmp_path = Path(tmp_name)
    try:
        result = verify_printed_copy(tmp_path)
        return result
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass


@router.post("/{document_id}/purpose-share")
def purpose_share_document(document_id: int, payload: PurposeSharePayload):
    import re
    from docvault.agent.pipeline.purpose_share import create_purpose_masked_copy
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        doc_dict = row_to_dict(row)
        aadhaar_row = conn.execute(
            "SELECT field_value FROM fields WHERE document_id=? AND field_name='aadhaar_number' LIMIT 1",
            (document_id,),
        ).fetchone()
        aadhaar_num = aadhaar_row["field_value"] if aadhaar_row else None

    src_path = Path(doc_dict["current_path"])
    if not src_path.exists():
        raise HTTPException(404, "Original document file does not exist on disk")

    settings = get_settings()
    out_dir = settings.data_dir / "purpose_shares"
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_purpose = re.sub(r"[^a-zA-Z0-9_-]", "_", payload.purpose)[:30]
    out_name = f"{src_path.stem}_{clean_purpose}_shared.pdf"
    dest_path = out_dir / out_name

    plain_tmp = create_plaintext_temporary(src_path)
    try:
        create_purpose_masked_copy(
            plain_tmp,
            dest_path,
            payload.purpose,
            aadhaar_number=aadhaar_num,
            document_id=document_id,
            sha256=doc_dict.get("sha256"),
        )
    finally:
        schedule_temporary_cleanup(plain_tmp)

    with get_connection() as conn:
        write_audit(
            conn,
            document_id=document_id,
            action="purpose_share_created",
            metadata={"purpose": payload.purpose, "output_filename": out_name},
        )

    return FileResponse(
        path=dest_path,
        media_type="application/pdf",
        filename=out_name,
    )


def _revert_document(document_id: int):
    try:
        with get_connection() as conn:
            path = revert_document(conn, document_id)
        return {"document_id": document_id, "path": str(path), "status": "reverted"}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc


@router.delete("/{document_id}")
def delete_document(document_id: int):
    settings = get_settings()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT current_path, current_filename FROM documents WHERE id=?",
            (document_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Document not found")
        current_path = Path(row["current_path"]) if row["current_path"] else None
        for table in ("document_tags", "fields", "reminders", "corrections", "drive_files", "audit_log"):
            conn.execute(f"DELETE FROM {table} WHERE document_id=?", (document_id,))
        conn.execute("DELETE FROM documents_fts WHERE rowid=?", (document_id,))
        conn.execute("DELETE FROM documents WHERE id=?", (document_id,))

    if current_path and current_path.is_file():
        try:
            managed_root = settings.data_dir.resolve()
            resolved_file = current_path.resolve()
            if managed_root in resolved_file.parents:
                resolved_file.unlink(missing_ok=True)
        except OSError:
            pass
    return {"document_id": document_id, "status": "deleted"}
