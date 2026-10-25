from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
from typing import Any

from docvault.agent.core.audit import write_audit
from docvault.agent.core.categories import require_category
from docvault.agent.core.config import get_doc_types, get_settings
from docvault.agent.core.database import get_connection, json_dumps, row_to_dict
from docvault.agent.core.document_sources import local_only_document_predicate
from docvault.agent.core.privacy import mask_aadhaar, mask_sensitive_document_payload
from docvault.agent.email_service import queue_automatic_email_actions
from docvault.agent.pipeline.executor import move_document
from docvault.agent.pipeline.router import route_folder
from docvault.agent.search.search_service import refresh_fts

_LEARNING_STOP_WORDS = {
    "about", "after", "also", "been", "date", "from", "have", "here",
    "into", "name", "number", "please", "that", "this", "with", "xxxx",
    "your",
}


class DocumentNotAwaitingReviewError(ValueError):
    pass


def list_review_items(*, local_only: bool = False) -> list[dict[str, Any]]:
    source_filter = (
        f" AND {local_only_document_predicate()}"
        if local_only
        else ""
    )
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM documents WHERE status IN ('needs_review','review_recommended')"
            f"{source_filter} ORDER BY modified_at DESC"
        ).fetchall()
        return [_review_payload(conn, row["id"]) for row in rows]


def get_review_item(document_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        return _review_payload(conn, document_id)


def approve_document(document_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if row is None:
            raise ValueError(f"Document not found: {document_id}")
        if row["status"] not in {"needs_review", "review_recommended"}:
            raise DocumentNotAwaitingReviewError(
                f"Document is not awaiting review: {document_id}"
            )
        source_folder = Path(row["original_path"]).parent
        settings = get_settings()
        destination_dir = route_folder(row["document_type"], source_folder)
        if row["proposed_folder"]:
            destination_dir = Path(row["proposed_folder"])
            inbox = settings.inbox_dir.resolve(strict=False)
            try:
                inbox_relative_folder = destination_dir.resolve(
                    strict=False
                ).relative_to(inbox)
            except ValueError:
                pass
            else:
                destination_dir = settings.organized_dir / inbox_relative_folder
        path = Path(row["current_path"])
        move_document(
            conn,
            document_id,
            path,
            destination_dir,
            row["proposed_filename"] or row["current_filename"],
            row["sha256"],
        )
        conn.execute("UPDATE documents SET status='approved', modified_at=CURRENT_TIMESTAMP WHERE id=?", (document_id,))
        queue_automatic_email_actions(
            conn,
            document_id,
            row["document_type"],
            row["proposed_filename"] or row["current_filename"],
        )
        write_audit(conn, document_id=document_id, action="review_approved")
        refresh_fts(conn, document_id)
        payload = _review_payload(conn, document_id)
    return _write_back_if_enabled(document_id, payload)


def correct_document(document_id: int, correction: dict[str, Any]) -> dict[str, Any]:
    with get_connection() as conn:
        doc_type = correction.get("document_type")
        filename = correction.get("filename")
        folder = correction.get("folder")
        destination_category = correction.get("destination_category")
        fields = correction.get("fields") or {}
        tags = correction.get("tags") or []
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if row is None:
            raise ValueError(f"Document not found: {document_id}")
        corrected_type = doc_type or row["document_type"]
        if destination_category:
            destination_category = require_category(destination_category)
        if doc_type or filename or folder or destination_category:
            source_folder = Path(row["original_path"]).parent
            destination_dir = _local_category_folder(
                destination_category or folder,
                corrected_type,
                source_folder,
            )
            target_filename = filename or row["proposed_filename"] or row["current_filename"]
            if Path(target_filename).name != target_filename:
                raise ValueError("Filename must not contain a folder path")
            current_path = Path(row["current_path"])
            move_document(
                conn,
                document_id,
                current_path,
                destination_dir,
                target_filename,
                row["sha256"],
            )
            conn.execute(
                "UPDATE documents SET proposed_folder=?, proposed_filename=? WHERE id=?",
                (str(destination_dir), target_filename, document_id),
            )
        if doc_type:
            conn.execute("UPDATE documents SET document_type=? WHERE id=?", (doc_type, document_id))
        for name, value in fields.items():
            conn.execute("DELETE FROM fields WHERE document_id=? AND field_name=?", (document_id, name))
            conn.execute(
                "INSERT INTO fields(document_id,field_name,field_value,confidence,validated) VALUES (?,?,?,?,?)",
                (document_id, name, str(value), 1.0, 1),
            )
        if tags:
            conn.execute("DELETE FROM document_tags WHERE document_id=?", (document_id,))
            for tag in tags:
                conn.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (tag,))
                tag_id = conn.execute("SELECT id FROM tags WHERE name=?", (tag,)).fetchone()["id"]
                conn.execute("INSERT OR IGNORE INTO document_tags(document_id,tag_id) VALUES (?,?)", (document_id, tag_id))
        conn.execute(
            """
            INSERT INTO corrections(document_id,corrected_type,corrected_fields_json,corrected_filename,corrected_folder,corrected_tags_json)
            VALUES (?,?,?,?,?,?)
            """,
            (
                document_id,
                doc_type,
                json_dumps(fields),
                filename,
                destination_category or folder,
                json_dumps(tags),
            ),
        )
        conn.execute("UPDATE documents SET status='corrected', modified_at=CURRENT_TIMESTAMP WHERE id=?", (document_id,))
        current = conn.execute(
            "SELECT document_type,current_filename FROM documents WHERE id=?",
            (document_id,),
        ).fetchone()
        _learn_correction_keywords(conn, document_id, current["document_type"])
        queue_automatic_email_actions(conn, document_id, current["document_type"], current["current_filename"])
        write_audit(conn, document_id=document_id, action="corrected", metadata=correction)
        refresh_fts(conn, document_id)
        payload = _review_payload(conn, document_id)
    return _write_back_if_enabled(document_id, payload)


def _write_back_if_enabled(document_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT s.writeback_enabled
            FROM drive_files f JOIN drive_sources s ON s.id=f.source_id
            WHERE f.document_id=?
            """,
            (document_id,),
        ).fetchone()
    if row and row["writeback_enabled"]:
        try:
            from docvault.agent.cloud.google_drive import writeback_drive_document

            payload["drive_writeback"] = writeback_drive_document(document_id)
        except Exception as exc:
            payload["drive_writeback"] = {"status": "failed", "error": str(exc)}
    return payload


def _local_category_folder(folder: str | None, document_type: str, source_folder: Path) -> Path:
    source_folder = source_folder.resolve()
    destination = Path(folder) if folder else route_folder(document_type, source_folder)
    if not destination.is_absolute():
        destination = source_folder / destination
    destination = destination.resolve()
    if destination == source_folder:
        raise ValueError("A category folder is required inside the document's original folder")
    try:
        destination.relative_to(source_folder)
    except ValueError as exc:
        raise ValueError("Corrected folder must be inside the document's original folder") from exc
    return destination


def _review_payload(conn, document_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise ValueError(f"Document not found: {document_id}")
    payload = row_to_dict(row) or {}
    payload["fields"] = [row_to_dict(r) for r in conn.execute("SELECT * FROM fields WHERE document_id=?", (document_id,))]
    payload["tags"] = [r["name"] for r in conn.execute(
        "SELECT t.name FROM tags t JOIN document_tags dt ON dt.tag_id=t.id WHERE dt.document_id=?", (document_id,)
    )]
    drive_file = conn.execute(
        "SELECT drive_file_id FROM drive_files WHERE document_id=?",
        (document_id,),
    ).fetchone()
    payload["drive_file_id"] = drive_file["drive_file_id"] if drive_file else None
    text = conn.execute("SELECT text FROM ocr_text WHERE document_id=? ORDER BY page_number LIMIT 1", (document_id,)).fetchone()
    payload["ocr_preview"] = text["text"][:500] if text else ""
    return mask_sensitive_document_payload(payload)


def _learn_correction_keywords(conn, document_id: int, document_type: str) -> None:
    text = "\n".join(
        row["text"]
        for row in conn.execute(
            "SELECT text FROM ocr_text WHERE document_id=? ORDER BY page_number",
            (document_id,),
        )
    )
    tokens = [
        token.casefold()
        for token in re.findall(r"[^\W_]{4,}", mask_aadhaar(text), flags=re.UNICODE)
        if any(character.isalpha() for character in token)
        and token.casefold() not in _LEARNING_STOP_WORDS
    ]
    terms = [term for term, _ in Counter(tokens).most_common(12)]
    conn.execute("DELETE FROM correction_keywords WHERE document_id=?", (document_id,))
    conn.executemany(
        """
        INSERT INTO correction_keywords(document_id,document_type,term)
        VALUES (?,?,?)
        """,
        [(document_id, document_type, term) for term in terms],
    )
