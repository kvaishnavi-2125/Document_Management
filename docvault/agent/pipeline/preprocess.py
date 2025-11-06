from __future__ import annotations

from html.parser import HTMLParser
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import xml.etree.ElementTree as ET

import fitz
from PIL import Image, ImageEnhance, ImageFilter


SUPPORTED_EXTENSIONS = {
    ".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".docx", ".html", ".htm", ".txt",
}


@dataclass
class PreprocessResult:
    direct_text: list[dict]
    image_paths: list[Path]


def preprocess_document(path: Path) -> PreprocessResult:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _preprocess_pdf(path)
    if suffix in {".docx", ".html", ".htm", ".txt"}:
        text = extract_source_text(path.read_bytes(), suffix)
        return PreprocessResult([{"page": 1, "text": text, "confidence": 0.98, "boxes": []}], [])
    if suffix in SUPPORTED_EXTENSIONS:
        return PreprocessResult([], [_preprocess_image(path)])
    raise ValueError(f"Unsupported document extension: {suffix}")


def extract_source_text(content: bytes, extension: str) -> str:
    if extension == ".txt":
        return content.decode("utf-8-sig").strip()
    if extension in {".html", ".htm"}:
        parser = _VisibleHtmlText()
        parser.feed(content.decode("utf-8-sig"))
        parser.close()
        return "\n".join(line.strip() for line in parser.lines if line.strip())
    if extension == ".docx":
        try:
            with ZipFile(BytesIO(content)) as document:
                xml = document.read("word/document.xml")
        except (BadZipFile, KeyError) as exc:
            raise ValueError("The DOCX file is invalid or has no document body") from exc
        root = ET.fromstring(xml)
        namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paragraphs = []
        for paragraph in root.iter(f"{namespace}p"):
            text = "".join(node.text or "" for node in paragraph.iter(f"{namespace}t"))
            if text:
                paragraphs.append(text)
        return "\n".join(paragraphs).strip()
    raise ValueError(f"Unsupported text document extension: {extension}")


class _VisibleHtmlText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._hidden_depth += 1
        elif tag in {"br", "p", "div", "li", "tr", "h1", "h2", "h3"}:
            self.lines.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._hidden_depth:
            self._hidden_depth -= 1
        elif tag in {"p", "div", "li", "tr", "h1", "h2", "h3"}:
            self.lines.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth:
            self.lines.append(data)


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
