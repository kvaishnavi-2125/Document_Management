from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import fitz
from PIL import Image, ImageEnhance, ImageFilter


SUPPORTED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff"}


@dataclass
class PreprocessResult:
    direct_text: list[dict]
    image_paths: list[Path]


def preprocess_document(path: Path) -> PreprocessResult:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _preprocess_pdf(path)
    if suffix in SUPPORTED_EXTENSIONS:
        return PreprocessResult([], [_preprocess_image(path)])
    raise ValueError(f"Unsupported document extension: {suffix}")


def _preprocess_pdf(path: Path) -> PreprocessResult:
    direct_text: list[dict] = []
    images: list[Path] = []
    document = fitz.open(path)
    for index, page in enumerate(document, start=1):
        text = page.get_text("text").strip()
        if len(text) >= 30:
            direct_text.append({"page": index, "text": text, "confidence": 0.98, "boxes": []})
            continue
        pix = page.get_pixmap(dpi=220)
        output = Path(tempfile.gettempdir()) / f"docvault_pdf_{path.stem}_{index}.png"
        pix.save(output)
        images.append(_preprocess_image(output))
    return PreprocessResult(direct_text, images)


def _preprocess_image(path: Path) -> Path:
    image = Image.open(path)
    image = image.convert("L")
    if max(image.size) < 1400:
        scale = 1400 / max(image.size)
        image = image.resize((int(image.width * scale), int(image.height * scale)))
    image = image.filter(ImageFilter.MedianFilter(size=3))
    image = ImageEnhance.Contrast(image).enhance(1.35)
    output = Path(tempfile.gettempdir()) / f"docvault_pre_{path.stem}.png"
    image.save(output)
    sidecar = path.with_suffix(path.suffix + ".txt")
    if sidecar.exists():
        output.with_suffix(output.suffix + ".txt").write_text(sidecar.read_text(encoding="utf-8"), encoding="utf-8")
    return output
