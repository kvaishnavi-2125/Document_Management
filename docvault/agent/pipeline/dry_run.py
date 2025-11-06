from __future__ import annotations

import logging
from pathlib import Path

import cv2
from docvault.agent.core.config import get_doc_types
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.protection import materialize_file
from docvault.agent.pipeline.classifier import classify
from docvault.agent.pipeline.decision_engine import decide
from docvault.agent.pipeline.extractor import extract_fields
from docvault.agent.pipeline.naming import generate_filename
from docvault.agent.pipeline.ocr import OCREngine
from docvault.agent.pipeline.preprocess import preprocess_document
from docvault.agent.pipeline.router import route_folder
from docvault.agent.scanner.size_measurement import measure_document_size

logger = logging.getLogger(__name__)


def preview_organization(path: Path) -> dict[str, object]:
    file_hash = sha256_file(path)
    with materialize_file(path) as analysis_source:
        preprocessed = preprocess_document(analysis_source)
        try:
            ocr_pages = list(preprocessed.direct_text)
            if preprocessed.image_paths:
                engine = OCREngine()
                for index, image_path in enumerate(
                    preprocessed.image_paths,
                    start=len(ocr_pages) + 1,
                ):
                    ocr_pages.append(engine.ocr_image(image_path, page=index))
        finally:
            for image_path in preprocessed.image_paths:
                image_path.unlink(missing_ok=True)
                image_path.with_suffix(image_path.suffix + ".txt").unlink(missing_ok=True)
        size_info = _try_size(analysis_source)

    full_text = "\n\n".join(page.get("text", "") for page in ocr_pages)
    fields = extract_fields("other", full_text)
    classification = classify(full_text, fields, size_info)
    rules = get_doc_types().get(classification.document_type, {})
    fields = extract_fields(
        classification.document_type,
        full_text,
        rules.get("expected_fields", []),
    )
    classification = classify(full_text, fields, size_info)
    decision = decide(classification.confidence)
    return {
        "filename": path.name,
        "sha256": file_hash,
        "document_type": classification.document_type,
        "confidence": classification.confidence,
        "decision": decision["decision"],
        "proposed_filename": generate_filename(
            classification.document_type,
            fields,
            path,
            file_hash,
        ),
        "proposed_folder": str(route_folder(classification.document_type, path.parent)),
        "size": size_info,
        "evidence": classification.evidence,
    }


def _try_size(path: Path) -> dict[str, float | str | None]:
    try:
        return measure_document_size(path)
    except (OSError, ValueError, cv2.error) as exc:
        logger.warning("Document size measurement skipped for dry run %s: %s", path, exc)
        return {
            "size_class": "UNKNOWN",
            "width_mm": None,
            "height_mm": None,
            "confidence": 0.0,
        }
