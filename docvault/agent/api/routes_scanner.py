from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from docvault.agent.core.database import get_connection
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.protection import encrypt_file_at_rest
from docvault.agent.pipeline.processor import process_document
from docvault.agent.scanner.windows_wia import WindowsWIAScanner

from .auth import require_token

router = APIRouter(prefix="/api/scanner", tags=["scanner"], dependencies=[Depends(require_token)])


class ScanPayload(BaseModel):
    dpi: int = Field(default=300, ge=75, le=1200)
    location: str | None = Field(default=None, max_length=100)


@router.post("/scan")
def scan_document(payload: ScanPayload):
    location = payload.location.strip() if payload.location else None
    if location is not None and (not location or any(ord(char) < 32 or ord(char) == 127 for char in location)):
        raise HTTPException(400, "Location must not be empty or contain control characters")
    try:
        scan = WindowsWIAScanner().scan(payload.dpi)
        encrypt_file_at_rest(scan.image_path)
    except (RuntimeError, ValueError, OSError) as exc:
        raise HTTPException(503, str(exc)) from exc

    document_id = process_document(scan.image_path, sha256_file(scan.image_path), location=location)
    with get_connection() as conn:
        document = conn.execute(
            """
            SELECT document_type, classification_confidence, decision, status,
                   size_class, size_width_mm, size_height_mm, size_confidence, evidence_json
            FROM documents WHERE id=?
            """,
            (document_id,),
        ).fetchone()
    if document is None:
        raise HTTPException(500, "The scan was processed but its classification record could not be loaded")

    return {
        "document_id": document_id,
        "status": "scanned_and_processed",
        "filename": scan.image_path.name,
        "dpi": scan.dpi,
        "dpi_y": scan.dpi_y or scan.dpi,
        "width_px": scan.width_px,
        "height_px": scan.height_px,
        "location": location,
        "document_type": document["document_type"],
        "classification_confidence": document["classification_confidence"],
        "decision": document["decision"],
        "processing_status": document["status"],
        "measured_size": {
            "class": document["size_class"],
            "width_mm": document["size_width_mm"],
            "height_mm": document["size_height_mm"],
            "confidence": document["size_confidence"],
        },
        "classification_evidence": json.loads(document["evidence_json"] or "[]"),
    }
