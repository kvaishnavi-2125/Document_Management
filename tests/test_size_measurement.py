from pathlib import Path

import fitz
from PIL import Image, ImageDraw

from docvault.agent.scanner.size_measurement import measure_document_size


def test_pdf_page_size_is_measured_in_millimetres(tmp_path: Path):
    path = tmp_path / "a4.pdf"
    document = fitz.open()
    document.new_page(width=210 * 72 / 25.4, height=297 * 72 / 25.4)
    document.save(path)
    document.close()

    result = measure_document_size(path)

    assert result["size_class"] == "A4"
    assert abs(result["width_mm"] - 210) < 0.1
    assert abs(result["height_mm"] - 297) < 0.1


def test_known_a4_size(tmp_path: Path):
    dpi = 100
    width = int(210 / 25.4 * dpi)
    height = int(297 / 25.4 * dpi)
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((2, 2, width - 3, height - 3), outline="black", width=3)
    path = tmp_path / "a4.png"
    image.save(path, dpi=(dpi, dpi))
    result = measure_document_size(path)
    assert result["size_class"] == "A4"
