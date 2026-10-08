from __future__ import annotations

from io import BytesIO
import logging
import os
from uuid import uuid4
from pathlib import Path
from typing import Literal

import fitz
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from PIL import Image, ImageOps

from docvault.agent.core.config import get_settings
from docvault.agent.core.database import get_connection, row_to_dict
from docvault.agent.core.hashing import sha256_file
from docvault.agent.pipeline.preprocess import SUPPORTED_EXTENSIONS
from docvault.agent.pipeline.executor import SELF_WRITTEN_PATHS, revert_document
from docvault.agent.pipeline.processor import process_document
from docvault.agent.pipeline.naming import unique_path

from .auth import require_token

router = APIRouter(prefix="/api/documents", tags=["documents"], dependencies=[Depends(require_token)])
logger = logging.getLogger(__name__)


def _render_preview(content: bytes, extension: str) -> bytes:
    if extension == ".pdf":
        with fitz.open(stream=content, filetype="pdf") as document:
            if not document.page_count:
                raise ValueError("The PDF contains no pages")
            page = document[0]
            rect = page.rect
            scale = min(150 / 72, 4096 / max(rect.width, rect.height, 1))
            return page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).tobytes("png")

    with Image.open(BytesIO(content)) as image:
        image.seek(0)
        if image.width * image.height > 40_000_000:
            raise ValueError("The image dimensions are too large for a preview")
        preview = ImageOps.exif_transpose(image).convert("RGB")
        output = BytesIO()
        preview.save(output, format="PNG")
        return output.getvalue()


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
        temporary.replace(final_path)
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
        preview = _render_preview(content, extension)
    except (fitz.FileDataError, OSError, ValueError) as exc:
        raise HTTPException(400, "Could not render a preview for this document") from exc
    finally:
        await file.close()
    return Response(content=preview, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("")
def documents():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY modified_at DESC LIMIT 200").fetchall()
        return {"documents": [row_to_dict(row) for row in rows]}


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    destination = await _store_upload(file, suppress_watcher=True)
    document_id = process_document(destination, sha256_file(destination))
    return {"document_id": document_id, "filename": destination.name, "status": "uploaded"}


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
def document_preview(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT current_path FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
    path = Path(row["current_path"])
    if not path.is_file():
        raise HTTPException(404, "Document file missing")
    if path.stat().st_size > get_settings().max_upload_bytes:
        raise HTTPException(413, "Document exceeds the configured preview size limit")
    try:
        preview = _render_preview(path.read_bytes(), path.suffix.lower())
    except (fitz.FileDataError, OSError, ValueError) as exc:
        raise HTTPException(400, "Could not render a preview for this document") from exc
    return Response(content=preview, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/{document_id}/download")
def download_document(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT current_path,current_filename FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    path = Path(row["current_path"])
    if not path.is_file():
        raise HTTPException(404, "Document file missing")
    return FileResponse(
        path,
        filename=Path(row["current_filename"]).name,
        headers={"Cache-Control": "no-store"},
    )


@router.post("/{document_id}/print")
def print_document(document_id: int):
    startfile = getattr(os, "startfile", None)
    if startfile is None:
        raise HTTPException(501, "Printing is available only on Windows")
    with get_connection() as conn:
        row = conn.execute("SELECT current_path FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    path = Path(row["current_path"])
    if not path.is_file():
        raise HTTPException(404, "Document file missing")
    try:
        startfile(str(path), "print")
    except OSError as exc:
        raise HTTPException(500, "The document could not be sent to the default printer") from exc
    return {"document_id": document_id, "status": "sent_to_printer"}


@router.get("/{document_id}")
def document(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
        payload = row_to_dict(row)
        payload["fields"] = [row_to_dict(r) for r in conn.execute("SELECT * FROM fields WHERE document_id=?", (document_id,))]
        ocr = conn.execute("SELECT text FROM ocr_text WHERE document_id=? ORDER BY page_number LIMIT 1", (document_id,)).fetchone()
        payload["ocr_preview"] = ocr["text"][:1000] if ocr else ""
        return payload


@router.post("/reprocess/{document_id}")
def reprocess(document_id: int):
    return _reprocess_document(document_id)


@router.post("/{document_id}/reprocess")
def reprocess_alias(document_id: int):
    return _reprocess_document(document_id)


def _reprocess_document(document_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT current_path FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Document not found")
    path = Path(row["current_path"])
    if not path.exists():
        raise HTTPException(404, "Document file missing")
    new_id = process_document(path, sha256_file(path), reprocess_document_id=document_id)
    return {"document_id": new_id, "status": "reprocessed"}


@router.post("/revert/{document_id}")
def revert(document_id: int):
    return _revert_document(document_id)


@router.post("/{document_id}/revert")
def revert_alias(document_id: int):
    return _revert_document(document_id)


def _revert_document(document_id: int):
    try:
        with get_connection() as conn:
            path = revert_document(conn, document_id)
        return {"document_id": document_id, "path": str(path), "status": "reverted"}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc
