from __future__ import annotations

import datetime
import hmac
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import cv2
import fitz
import numpy as np
from PIL import Image

PRINTABLE_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}
HMAC_SECRET_KEY = b"docvault-air-gapped-local-verification-key"


def generate_document_hmac(document_id: int, sha256: str, timestamp: str) -> str:
    message = f"{document_id}:{sha256}:{timestamp}".encode("utf-8")
    return hmac.new(HMAC_SECRET_KEY, message, hashlib.sha256).hexdigest()[:16]


def create_qr_code_image(data_text: str, size: int = 140) -> Image.Image:
    encoder = cv2.QRCodeEncoder_create()
    qr_mat = encoder.encode(data_text)
    # Add quiet zone border (at least 4 modules of white border required for reliable detection)
    bordered = cv2.copyMakeBorder(qr_mat, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    resized = cv2.resize(bordered, (size, size), interpolation=cv2.INTER_NEAREST)
    # Convert binary to RGB PIL Image
    rgb = cv2.cvtColor(resized, cv2.COLOR_GRAY2RGB)
    return Image.fromarray(rgb)


def create_authenticated_print_copy(
    source: Path,
    destination: Path,
    document_id: int,
    sha256: str,
) -> Path:
    if source.suffix.lower() not in PRINTABLE_EXTENSIONS:
        raise ValueError("Authenticated printing currently supports PDF and image documents")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() == ".pdf":
        source_document = fitz.open(source)
    else:
        with Image.open(source) as image:
            image.load()
            dpi = image.info.get("dpi", (96, 96))
            try:
                dpi_x = float(dpi[0])
                dpi_y = float(dpi[1] if len(dpi) > 1 else dpi[0])
            except (IndexError, TypeError, ValueError) as exc:
                raise ValueError("The image contains invalid resolution metadata") from exc
            if not math.isfinite(dpi_x) or not math.isfinite(dpi_y) or dpi_x <= 0 or dpi_y <= 0:
                raise ValueError("The image contains invalid resolution metadata")
            width = image.width * 72 / dpi_x
            height = image.height * 72 / dpi_y
            source_document = fitz.open()
            page = source_document.new_page(width=width, height=height)
            page.insert_image(page.rect, filename=str(source))
    output_document = fitz.open()
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    signature = generate_document_hmac(document_id, sha256, timestamp)
    qr_payload = f"DOCVAULT|{document_id}|{sha256[:16]}|{timestamp}|{signature}"
    qr_img = create_qr_code_image(qr_payload, size=160)

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as qr_temp:
        qr_img.save(qr_temp, format="PNG")
        qr_temp.flush()
        qr_temp_name = qr_temp.name
    qr_temp_path = Path(qr_temp_name)

    try:
        if not source_document.page_count:
            raise ValueError("The document contains no pages")
        for source_page in source_document:
            bounds = source_page.rect
            footer_height = max(56.0, bounds.height * 0.12)
            page = output_document.new_page(
                width=bounds.width,
                height=bounds.height + footer_height,
            )
            page.show_pdf_page(
                fitz.Rect(0, 0, bounds.width, bounds.height),
                source_document,
                source_page.number,
            )
            _stamp_page_with_qr(page, bounds.height, footer_height, document_id, sha256, timestamp, qr_temp_path)
        output_document.save(destination, garbage=4, deflate=True)
    finally:
        output_document.close()
        source_document.close()
        if qr_temp_path.exists():
            qr_temp_path.unlink()
    return destination


def _stamp_page_with_qr(
    page: fitz.Page,
    original_height: float,
    footer_height: float,
    document_id: int,
    sha256: str,
    timestamp: str,
    qr_path: Path,
) -> None:
    bounds = page.rect
    footer = fitz.Rect(bounds.x0, original_height, bounds.x1, bounds.y1)
    page.draw_rect(
        footer,
        color=(0.17, 0.51, 0.47),  # DocVault teal border
        fill=(0.95, 0.98, 0.97),   # Light mint background
        width=1.0,
        overlay=True,
    )

    # Insert QR code on left of footer
    qr_size = min(footer_height - 8, 48.0)
    qr_rect = fitz.Rect(footer.x0 + 8, footer.y0 + 4, footer.x0 + 8 + qr_size, footer.y0 + 4 + qr_size)
    page.insert_image(qr_rect, filename=str(qr_path), overlay=True)

    # Insert authentication text
    text_box = fitz.Rect(qr_rect.x1 + 8, footer.y0 + 4, footer.x1 - 8, footer.y1 - 4)
    mark = (
        f"DOCVAULT PRINT COPY  |  Document {document_id}\n"
        f"SHA256: {sha256}\n"
        f"Printed: {timestamp}  |  Scan QR to verify"
    )
    for font_size in (5.5, 5.0, 4.5, 4.0, 3.5):
        remaining = page.insert_textbox(
            text_box,
            mark,
            fontsize=font_size,
            fontname="helv",
            color=(0.14, 0.35, 0.33),
            overlay=True,
        )
        if remaining >= 0:
            return
    raise ValueError("The page is too small to fit the authentication mark")


def verify_printed_copy(image_path: Path) -> dict[str, Any]:
    """
    Reads an uploaded scan or photo of a printed page,
    detects the DocVault authentication QR code, validates the HMAC signature,
    and returns verification status.
    """
    # Load image for OpenCV
    if image_path.suffix.lower() == ".pdf":
        with fitz.open(image_path) as doc:
            if not doc.page_count:
                return {"verified": False, "status": "invalid", "reason": "Empty document"}
            first_page = doc[0]
            pix = first_page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes("png")
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    else:
        img = cv2.imread(str(image_path))

    if img is None:
        return {"verified": False, "status": "invalid", "reason": "Could not read image"}

    detector = cv2.QRCodeDetector()
    decoded_text, points, _ = detector.detectAndDecode(img)

    if not decoded_text:
        # Try resizing/enhancing contrast in case of low-light photo
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        decoded_text, points, _ = detector.detectAndDecode(gray)

    if not decoded_text:
        return {
            "verified": False,
            "status": "unrecognized",
            "reason": "No DocVault authentication mark or QR code detected in the scanned image.",
        }

    try:
        if decoded_text.startswith("DOCVAULT|"):
            parts = decoded_text.split("|")
            doc_id = int(parts[1])
            short_hash = str(parts[2])
            ts = str(parts[3])
            received_sig = str(parts[4])
        else:
            data = json.loads(decoded_text)
            doc_id = int(data["id"])
            short_hash = str(data["hash"])
            ts = str(data["ts"])
            received_sig = str(data["sig"])
    except Exception:
        return {
            "verified": False,
            "status": "altered",
            "reason": "QR code contains corrupted or tampered data payload.",
        }

    # Verify signature
    from docvault.agent.core.database import get_connection, row_to_dict
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not row:
            return {
                "verified": False,
                "status": "unrecognized",
                "document_id": doc_id,
                "reason": f"Document #{doc_id} was not found in this vault.",
            }
        doc_dict = row_to_dict(row)
        full_sha256 = doc_dict["sha256"]

        expected_sig = generate_document_hmac(doc_id, full_sha256, ts)
        if not hmac.compare_digest(received_sig, expected_sig):
            return {
                "verified": False,
                "status": "altered",
                "document_id": doc_id,
                "document_type": doc_dict.get("document_type"),
                "filename": doc_dict.get("current_filename"),
                "reason": "Cryptographic signature does not match! The document copy may have been modified.",
            }

        if not full_sha256.startswith(short_hash):
            return {
                "verified": False,
                "status": "altered",
                "document_id": doc_id,
                "document_type": doc_dict.get("document_type"),
                "filename": doc_dict.get("current_filename"),
                "reason": "Document content fingerprint does not match the vault original.",
            }

        return {
            "verified": True,
            "status": "verified",
            "document_id": doc_id,
            "document_type": doc_dict.get("document_type"),
            "filename": doc_dict.get("current_filename"),
            "printed_at": ts,
            "size_class": doc_dict.get("size_class"),
            "reason": f"Authentic DocVault print copy of document #{doc_id} ({doc_dict.get('current_filename')}).",
        }
