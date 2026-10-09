from __future__ import annotations

import mimetypes
from pathlib import Path
import re

from docvault.agent.core.audit import write_audit
from docvault.agent.core.config import get_doc_types, get_settings, get_thresholds
from docvault.agent.core.database import get_connection, init_db, json_dumps
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.logging_config import get_logger
from docvault.agent.email_service import queue_automatic_email_actions
from docvault.agent.core.protection import materialize_file, read_file_bytes
from docvault.agent.pipeline.classifier import classify
from docvault.agent.pipeline.decision_engine import decide
from docvault.agent.pipeline.executor import move_document
from docvault.agent.pipeline.extractor import extract_fields
from docvault.agent.pipeline.naming import generate_filename, sanitize_filename
from docvault.agent.pipeline.ocr import OCREngine
from docvault.agent.pipeline.preprocess import preprocess_document
from docvault.agent.pipeline.router import route_folder, tags_for
from docvault.agent.scanner.size_measurement import measure_document_size
from docvault.agent.search.search_service import refresh_fts

logger = get_logger(__name__)


def process_document(
    path: Path,
    sha256: str | None = None,
    reprocess_document_id: int | None = None,
    location: str | None = None,
    filename_override: str | None = None,
    folder_override: str | None = None,
    document_type_override: str | None = None,
    human_confirmed: bool = False,
    destination_path_override: str | Path | None = None,
) -> int:
    init_db()
    settings = get_settings()
    source = Path(path)
    requested_filename = None
    if filename_override is not None:
        raw_filename = filename_override.strip()
        if (
            not raw_filename
            or "/" in raw_filename
            or "\\" in raw_filename
            or any(ord(character) < 32 or ord(character) == 127 for character in raw_filename)
        ):
            raise ValueError("Filename must be a single name without control characters")
        supplied_suffix = Path(raw_filename).suffix.lower()
        if supplied_suffix and supplied_suffix != source.suffix.lower():
            raise ValueError("Filename extension must match the uploaded document")
        stem = Path(raw_filename).stem if supplied_suffix else raw_filename
        requested_filename = sanitize_filename(stem) + source.suffix.lower()

    if folder_override is not None:
        allowed_folders = {
            str(rule.get("destination_folder", "Other"))
            for rule in get_doc_types().values()
            if isinstance(rule, dict)
        }
        if folder_override not in allowed_folders:
            raise ValueError("Choose one of the available document folders")

    if document_type_override is not None and document_type_override not in get_doc_types():
        raise ValueError("Choose one of the available document types")

    destination_path = (
        validate_destination_path(destination_path_override)
        if destination_path_override is not None
        else None
    )
    if human_confirmed and destination_path is None:
        raise ValueError("Choose where to save the confirmed upload")

    file_hash = sha256 or sha256_file(source)
    source_folder = source.parent
    destination_base = source_folder
    if source_folder.resolve(strict=False) == settings.inbox_dir.resolve(strict=False):
        destination_base = settings.organized_dir
    with get_connection() as conn:
        if reprocess_document_id is None:
            existing = conn.execute("SELECT id FROM documents WHERE sha256=?", (file_hash,)).fetchone()
        else:
            existing = None
        if existing:
            write_audit(conn, document_id=existing["id"], action="duplicate_skipped", old_path=str(source), metadata={"sha256": file_hash})
            return int(existing["id"])
        if reprocess_document_id is not None:
            document_id = reprocess_document_id
            existing_document = conn.execute(
                "SELECT original_path FROM documents WHERE id=?",
                (document_id,),
            ).fetchone()
            if existing_document is None:
                raise ValueError(f"Document not found: {document_id}")
            source_folder = Path(existing_document["original_path"]).parent
            conn.execute("DELETE FROM fields WHERE document_id=?", (document_id,))
            conn.execute("DELETE FROM ocr_text WHERE document_id=?", (document_id,))
            conn.execute("DELETE FROM document_tags WHERE document_id=?", (document_id,))
            conn.execute("DELETE FROM documents_fts WHERE rowid=?", (document_id,))
            conn.execute(
                """
                UPDATE documents SET current_filename=?, current_path=?, sha256=?, file_size=?, mime_type=?,
                status='processing', modified_at=CURRENT_TIMESTAMP
                WHERE id=?
                """,
                (source.name, str(source), file_hash, len(read_file_bytes(source)), mimetypes.guess_type(source.name)[0], document_id),
            )
            write_audit(conn, document_id=document_id, action="reprocess_started", old_path=str(source), metadata={"sha256": file_hash})
        else:
            source_folder = source.parent
            file_size = len(read_file_bytes(source))
            cursor = conn.execute(
                """
                INSERT INTO documents(original_filename,current_filename,original_path,current_path,sha256,file_size,mime_type,status)
                VALUES (?,?,?,?,?,?,?,?)
                """,
                (source.name, source.name, str(source), str(source), file_hash, file_size, mimetypes.guess_type(source.name)[0], "processing"),
            )
            document_id = int(cursor.lastrowid)
            write_audit(conn, document_id=document_id, action="document_detected", old_path=str(source), metadata={"sha256": file_hash})
    try:
        with materialize_file(source) as analysis_source:
            preprocessed = preprocess_document(analysis_source)
            try:
                ocr_pages = list(preprocessed.direct_text)
                if preprocessed.image_paths:
                    engine = OCREngine()
                    for index, image_path in enumerate(preprocessed.image_paths, start=len(ocr_pages) + 1):
                        ocr_pages.append(engine.ocr_image(image_path, page=index))
            finally:
                for image_path in preprocessed.image_paths:
                    image_path.unlink(missing_ok=True)
                    image_path.with_suffix(image_path.suffix + ".txt").unlink(missing_ok=True)
            size_info = _try_size(analysis_source)
        full_text = "\n\n".join(page.get("text", "") for page in ocr_pages)
        initial_fields = extract_fields("other", full_text)
        classification = classify(full_text, initial_fields, size_info)
        detected_type = classification.document_type
        detected_rules = get_doc_types().get(detected_type, {})
        detected_fields = extract_fields(
            detected_type,
            full_text,
            detected_rules.get("expected_fields", []),
        )
        classification = classify(full_text, detected_fields, size_info)
        decision = decide(classification.confidence)
        effective_type = document_type_override or classification.document_type
        effective_rules = get_doc_types().get(effective_type, {})
        fields = extract_fields(
            effective_type,
            full_text,
            effective_rules.get("expected_fields", []),
        )
        evidence = list(classification.evidence)
        if human_confirmed:
            evidence.append(f"human_confirmed_type:{effective_type}")
        proposed_filename = requested_filename or generate_filename(
            effective_type,
            fields,
            source,
            file_hash,
        )
        proposed_folder = destination_path or (
            destination_base / folder_override
            if folder_override is not None
            else route_folder(effective_type, destination_base)
        )
        expiry_field = fields.get("expiry_date") or fields.get("date_of_expiry")
        expiry_date = (
            expiry_field.value
            if expiry_field and getattr(expiry_field, "validated", False)
            else None
        )
        tags = tags_for(effective_type)
        if location is not None:
            normalized_location = " ".join(location.split())
            if not normalized_location or len(normalized_location) > 100 or re.search(r"[\x00-\x1f\x7f]", location):
                raise ValueError("Location must be 1-100 characters without control characters")
            tags.append(f"location:{normalized_location}")
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE documents SET document_type=?, language=?, classification_confidence=?, decision=?, status=?,
                processed_at=CURRENT_TIMESTAMP, modified_at=CURRENT_TIMESTAMP, proposed_filename=?, proposed_folder=?,
                expiry_date=?, evidence_json=?, size_class=?, size_width_mm=?, size_height_mm=?, size_confidence=?
                WHERE id=?
                """,
                (
                    effective_type,
                    "mixed",
                    classification.confidence,
                    decision["decision"],
                    _status_for_decision(str(decision["decision"])),
                    proposed_filename,
                    str(proposed_folder),
                    expiry_date,
                    json_dumps(evidence),
                    size_info.get("size_class"),
                    size_info.get("width_mm"),
                    size_info.get("height_mm"),
                    size_info.get("confidence"),
                    document_id,
                ),
            )
            for page in ocr_pages:
                conn.execute(
                    "INSERT INTO ocr_text(document_id,page_number,text,confidence,boxes_json) VALUES (?,?,?,?,?)",
                    (document_id, page["page"], page.get("text", ""), page.get("confidence", 0), json_dumps(page.get("boxes", []))),
                )
            for field in fields.values():
                conn.execute(
                    "INSERT INTO fields(document_id,field_name,field_value,confidence,validated) VALUES (?,?,?,?,?)",
                    (document_id, field.name, field.value, field.confidence, int(field.validated)),
                )
            for tag in tags:
                tag_id = _ensure_tag(conn, tag)
                conn.execute("INSERT OR IGNORE INTO document_tags(document_id,tag_id) VALUES (?,?)", (document_id, tag_id))
            write_audit(
                conn,
                document_id=document_id,
                action="classified",
                metadata={
                    "decision": decision,
                    "initial_detected_type": detected_type,
                    "classifier_type": classification.document_type,
                    "selected_type": effective_type,
                    "human_confirmed": human_confirmed,
                    "evidence": evidence,
                },
            )
            if human_confirmed:
                move_document(conn, document_id, source, proposed_folder, proposed_filename, file_hash)
                conn.execute("UPDATE documents SET status='approved' WHERE id=?", (document_id,))
                write_audit(
                    conn,
                    document_id=document_id,
                    action="human_confirmed_upload",
                    metadata={
                        "document_type": effective_type,
                        "destination": str(proposed_folder),
                        "classifier_decision": decision["decision"],
                        "classifier_confidence": classification.confidence,
                    },
                )
            elif decision["decision"] == "GREEN":
                move_document(conn, document_id, source, proposed_folder, proposed_filename, file_hash)
                conn.execute("UPDATE documents SET status='processed' WHERE id=?", (document_id,))
                queue_automatic_email_actions(conn, document_id, effective_type, proposed_filename)
            elif decision["decision"] == "YELLOW" and not bool(get_thresholds().get("review_yellow", True)):
                move_document(conn, document_id, source, proposed_folder, proposed_filename, file_hash)
                conn.execute("UPDATE documents SET status='processed' WHERE id=?", (document_id,))
                queue_automatic_email_actions(conn, document_id, effective_type, proposed_filename)
            else:
                review_dir = settings.review_dir / effective_type
                move_document(conn, document_id, source, review_dir, proposed_filename, file_hash)
                conn.execute("UPDATE documents SET status=? WHERE id=?", (_status_for_decision(str(decision["decision"])), document_id))
            refresh_fts(conn, document_id)
        return document_id
    except Exception as exc:
        logger.exception("Processing failed: %s", exc, extra={"event": "processing_failed", "document_id": str(document_id)})
        with get_connection() as conn:
            conn.execute("UPDATE documents SET status='failed', modified_at=CURRENT_TIMESTAMP WHERE id=?", (document_id,))
            write_audit(conn, document_id=document_id, action="processing_failed", old_path=str(source), metadata={"error": str(exc)})
        raise


def _status_for_decision(decision: str) -> str:
    return {"GREEN": "processed", "YELLOW": "review_recommended", "RED": "needs_review"}.get(decision, "needs_review")


def validate_destination_path(destination_path: str | Path) -> Path:
    selected = Path(destination_path)
    if not selected.is_absolute():
        raise ValueError("Choose an absolute save location")
    if not selected.is_dir():
        raise ValueError("The selected save location must be an existing folder")
    resolved = selected.resolve(strict=True)
    organized = get_settings().organized_dir.resolve(strict=False)
    if resolved == organized or organized in resolved.parents:
        raise ValueError("Choose a save location outside DocVault's organized folder")
    return resolved


def _ensure_tag(conn, name: str) -> int:
    conn.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (name,))
    return int(conn.execute("SELECT id FROM tags WHERE name=?", (name,)).fetchone()["id"])


def _try_size(path: Path) -> dict:
    try:
        return measure_document_size(path)
    except Exception:
        return {"size_class": "UNKNOWN", "width_mm": None, "height_mm": None, "confidence": 0.0}
