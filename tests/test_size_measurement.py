from pathlib import Path

from PIL import Image, ImageDraw

from docvault.agent.scanner.size_measurement import measure_document_size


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
