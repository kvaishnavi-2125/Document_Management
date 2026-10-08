from __future__ import annotations

from pathlib import Path
from typing import Any

from docvault.agent.core.audit import write_audit
from docvault.agent.core.database import get_connection, json_dumps, row_to_dict
from docvault.agent.pipeline.executor import move_document
from docvault.agent.pipeline.router import route_folder
from docvault.agent.search.search_service import refresh_fts


def list_review_items() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM documents WHERE status IN ('needs_review','review_recommended') ORDER BY modified_at DESC"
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
        source_folder = Path(row["original_path"]).parent
        destination_dir = route_folder(row["document_type"], source_folder)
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
        write_audit(conn, document_id=document_id, action="review_approved")
        refresh_fts(conn, document_id)
        return _review_payload(conn, document_id)


def correct_document(document_id: int, correction: dict[str, Any]) -> dict[str, Any]:
    with get_connection() as conn:
        doc_type = correction.get("document_type")
        filename = correction.get("filename")
        folder = correction.get("folder")
        fields = correction.get("fields") or {}
        tags = correction.get("tags") or []
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if row is None:
            raise ValueError(f"Document not found: {document_id}")
        corrected_type = doc_type or row["document_type"]
        if doc_type or filename or folder:
            source_folder = Path(row["original_path"]).parent
            destination_dir = _local_category_folder(folder, corrected_type, source_folder)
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
            (document_id, doc_type, json_dumps(fields), filename, folder, json_dumps(tags)),
        )
        conn.execute("UPDATE documents SET status='corrected', modified_at=CURRENT_TIMESTAMP WHERE id=?", (document_id,))
        write_audit(conn, document_id=document_id, action="corrected", metadata=correction)
        refresh_fts(conn, document_id)
        return _review_payload(conn, document_id)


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
    text = conn.execute("SELECT text FROM ocr_text WHERE document_id=? ORDER BY page_number LIMIT 1", (document_id,)).fetchone()
    payload["ocr_preview"] = text["text"][:500] if text else ""
    return payload
