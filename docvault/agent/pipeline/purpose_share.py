from __future__ import annotations

import datetime
import math
import re
import tempfile
from pathlib import Path
from typing import Any

import fitz
from PIL import Image

PRINTABLE_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def create_purpose_masked_copy(
    source: Path,
    destination: Path,
    purpose: str,
    aadhaar_number: str | None = None,
    document_id: int | None = None,
    sha256: str | None = None,
) -> Path:
    """
    Creates an export copy of an identity document with:
    1. Aadhaar number masked except the last 4 digits (XXXX-XXXX-1234).
    2. A prominent purpose watermark: "FOR <PURPOSE> ONLY — <DATE>".
    3. A compliance banner at the top.
    4. An authenticated QR verification mark linked to source SHA-256 and HMAC.
    """
    if source.suffix.lower() not in PRINTABLE_EXTENSIONS:
        raise ValueError("Purpose share supports PDF and image documents")

    destination.parent.mkdir(parents=True, exist_ok=True)
    today_str = datetime.date.today().strftime("%d %b %Y").upper()
    watermark_text = f"FOR {purpose.strip().upper()} ONLY — {today_str}"

    if source.suffix.lower() == ".pdf":
        doc = fitz.open(source)
    else:
        with Image.open(source) as image:
            image.load()
            dpi = image.info.get("dpi", (96, 96))
            try:
                dpi_x = float(dpi[0])
                dpi_y = float(dpi[1] if len(dpi) > 1 else dpi[0])
            except (IndexError, TypeError, ValueError):
                dpi_x, dpi_y = 96.0, 96.0
            width = image.width * 72 / (dpi_x if dpi_x > 0 else 96.0)
            height = image.height * 72 / (dpi_y if dpi_y > 0 else 96.0)
            doc = fitz.open()
            page = doc.new_page(width=width, height=height)
            page.insert_image(page.rect, filename=str(source))

    try:
        for page in doc:
            rect = page.rect

            # 1. Mask Aadhaar numbers if present
            if aadhaar_number and len(aadhaar_number.replace(" ", "")) == 12:
                clean_num = aadhaar_number.replace(" ", "")
                # Search variations: 123456781234, 1234 5678 1234, 1234-5678-1234
                patterns = [
                    clean_num,
                    f"{clean_num[:4]} {clean_num[4:8]} {clean_num[8:]}",
                    f"{clean_num[:4]}-{clean_num[4:8]}-{clean_num[8:]}",
                ]
                for pat in patterns:
                    matches = page.search_for(pat)
                    for m in matches:
                        # Redact first 8 digits (approx first 65% of width)
                        mask_rect = fitz.Rect(m.x0, m.y0, m.x0 + m.width * 0.65, m.y1)
                        page.draw_rect(mask_rect, color=(0, 0, 0), fill=(0, 0, 0))

            # 2. Add Top Purpose Compliance Banner
            banner_height = 24.0
            banner_rect = fitz.Rect(0, 0, rect.width, banner_height)
            page.draw_rect(banner_rect, color=(0.14, 0.35, 0.33), fill=(0.91, 0.96, 0.95))
            page.insert_textbox(
                fitz.Rect(10, 4, rect.width - 10, banner_height - 2),
                f"PURPOSE-LIMITED SHARE  |  AUTHORIZED SOLELY FOR: {purpose.strip().upper()}  |  {today_str}",
                fontsize=8.0,
                fontname="helv",
                color=(0.14, 0.35, 0.33),
            )

            # 3. Add Large Diagonal Watermark Across the Page Center
            center_x, center_y = rect.width / 2, rect.height / 2
            watermark_point = fitz.Point(center_x - 160, center_y)
            # Insert diagonal watermark text using fitz insert_text with morph matrix
            page.insert_text(
                watermark_point,
                watermark_text,
                fontsize=18.0,
                fontname="helv",
                color=(0.75, 0.25, 0.25),  # Soft red watermark
                morph=(watermark_point, fitz.Matrix(35)),
                stroke_opacity=0.45,
                fill_opacity=0.45,
            )

            # 4. Add Authenticated Verification Stamp & QR Code (if document_id & sha256 provided)
            if document_id is not None and sha256:
                try:
                    from docvault.agent.pipeline.printing import (
                        create_qr_code_image,
                        generate_document_hmac,
                    )
                    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    signature = generate_document_hmac(document_id, sha256, timestamp)
                    qr_payload = f"DOCVAULT|PURPOSE|{document_id}|{sha256[:16]}|{purpose[:20]}|{signature}"
                    qr_img = create_qr_code_image(qr_payload, size=120)
                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as qr_temp:
                        qr_img.save(qr_temp, format="PNG")
                        qr_temp.flush()
                        qr_temp_name = qr_temp.name
                    qr_path = Path(qr_temp_name)
                    try:
                        qr_size = 38.0
                        qr_rect = fitz.Rect(rect.width - qr_size - 10, rect.height - qr_size - 8, rect.width - 10, rect.height - 8)
                        page.insert_image(qr_rect, filename=str(qr_path), overlay=True)
                        page.insert_textbox(
                            fitz.Rect(10, rect.height - 18, rect.width - qr_size - 14, rect.height - 4),
                            f"DocVault Authenticated Purpose-Share • Doc #{document_id} • SHA-256: {sha256[:16]}… • Scan QR to verify",
                            fontsize=6.5,
                            fontname="helv",
                            color=(0.35, 0.35, 0.35),
                        )
                    finally:
                        qr_path.unlink(missing_ok=True)
                except Exception:
                    pass

        doc.save(destination, garbage=4, deflate=True)
    finally:
        doc.close()

    return destination
