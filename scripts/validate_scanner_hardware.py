from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform

from docvault.agent.core.database import get_connection
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.protection import encrypt_file_at_rest
from docvault.agent.pipeline.processor import process_document
from docvault.agent.scanner.size_measurement import measure_document_size
from docvault.agent.scanner.windows_wia import WindowsWIAScanner


def run_hardware_acceptance(
    report_path: Path,
    *,
    device_model: str,
    expected_size: str,
    dpi: int = 300,
    location: str | None = None,
) -> dict:
    scan = WindowsWIAScanner().scan(dpi)
    measured_size = measure_document_size(scan.image_path, (scan.dpi, scan.dpi_y or scan.dpi))
    encrypt_file_at_rest(scan.image_path)
    document_id = process_document(
        scan.image_path,
        sha256_file(scan.image_path),
        location=location,
    )
    with get_connection() as conn:
        document = conn.execute(
            """
            SELECT document_type, classification_confidence, decision, status,
                   size_class, size_width_mm, size_height_mm, size_confidence, evidence_json,
                   (SELECT COALESCE(SUM(LENGTH(text)), 0) FROM ocr_text WHERE document_id=documents.id)
                       AS ocr_characters
            FROM documents WHERE id=?
            """,
            (document_id,),
        ).fetchone()
    if document is None:
        raise RuntimeError(f"Processed scan {document_id} has no persisted document record")

    size_matches_reference = document["size_class"] == expected_size
    has_ocr_text = document["ocr_characters"] > 0
    report = {
        "result": "pass" if size_matches_reference and has_ocr_text else "fail",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "host_platform": platform.platform(),
        "scanner_model": device_model,
        "document_id": document_id,
        "location": location,
        "expected_size_class": expected_size,
        "validation": {
            "measured_size_matches_reference": size_matches_reference,
            "ocr_text_present": has_ocr_text,
        },
        "scan": {
            "requested_dpi": dpi,
            "reported_dpi_x": scan.dpi,
            "reported_dpi_y": scan.dpi_y or scan.dpi,
            "width_px": scan.width_px,
            "height_px": scan.height_px,
        },
        "measured_size": measured_size,
        "classification": {
            "document_type": document["document_type"],
            "confidence": document["classification_confidence"],
            "decision": document["decision"],
            "processing_status": document["status"],
            "size_class": document["size_class"],
            "width_mm": document["size_width_mm"],
            "height_mm": document["size_height_mm"],
            "size_confidence": document["size_confidence"],
            "ocr_characters": document["ocr_characters"],
            "evidence": json.loads(document["evidence_json"] or "[]"),
        },
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scan a real WIA device, process the page, and save a hardware acceptance report."
    )
    parser.add_argument("--report", required=True, type=Path, help="Path for the JSON acceptance report")
    parser.add_argument("--device-model", required=True, help="Scanner or MFP make and model")
    parser.add_argument(
        "--expected-size",
        required=True,
        choices=("ID-1", "A4", "A5"),
        help="Physical size of the printed test page/card placed on the scanner",
    )
    parser.add_argument("--dpi", type=int, default=300, help="Requested scan resolution (75-1200 DPI)")
    parser.add_argument("--location", help="Optional site label to attach to this scan")
    args = parser.parse_args()
    report = run_hardware_acceptance(
        args.report,
        device_model=args.device_model,
        expected_size=args.expected_size,
        dpi=args.dpi,
        location=args.location,
    )
    print(json.dumps(report, indent=2))
    if report["result"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
