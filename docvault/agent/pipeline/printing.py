from __future__ import annotations

import math
from pathlib import Path

import fitz
from PIL import Image


PRINTABLE_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}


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
    try:
        if not source_document.page_count:
            raise ValueError("The document contains no pages")
        for source_page in source_document:
            bounds = source_page.rect
            footer_height = min(48.0, max(24.0, bounds.height * 0.14))
            page = output_document.new_page(
                width=bounds.width,
                height=bounds.height + footer_height,
            )
            page.show_pdf_page(
                fitz.Rect(0, 0, bounds.width, bounds.height),
                source_document,
                source_page.number,
            )
            _stamp_page(page, bounds.height, document_id, sha256)
        output_document.save(destination, garbage=4, deflate=True)
    finally:
        output_document.close()
        source_document.close()
    return destination


def _stamp_page(page: fitz.Page, original_height: float, document_id: int, sha256: str) -> None:
    bounds = page.rect
    footer = fitz.Rect(bounds.x0, original_height, bounds.x1, bounds.y1)
    page.draw_rect(
        footer,
        color=(0.55, 0.08, 0.08),
        fill=(1.0, 0.94, 0.94),
        width=0.7,
        overlay=True,
    )
    text_box = fitz.Rect(footer.x0 + 6, footer.y0 + 3, footer.x1 - 6, footer.y1 - 3)
    mark = f"DOCVAULT PRINT COPY | Document {document_id}\nSHA-256: {sha256}"
    for font_size in (7.0, 6.0, 5.0):
        remaining = page.insert_textbox(
            text_box,
            mark,
            fontsize=font_size,
            fontname="cour",
            color=(0.45, 0.0, 0.0),
            overlay=True,
        )
        if remaining >= 0:
            return
    raise ValueError("The page is too small to fit the authentication mark")
