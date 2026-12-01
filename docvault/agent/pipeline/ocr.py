from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from docvault.agent.core.logging_config import get_logger

logger = get_logger(__name__)

try:
    import pytesseract

    TESSERACT_AVAILABLE = True
except ImportError:
    pytesseract = None
    TESSERACT_AVAILABLE = False


class OCREngine:
    def __init__(self, languages: list[str] | None = None) -> None:
        self.languages = languages or ["en"]
        self._engines: dict[str, Any] = {}

    def _get_engine(self, lang: str):
        if lang not in self._engines:
            from paddleocr import PaddleOCR  # imported lazily because installation is large

            self._engines[lang] = PaddleOCR(use_angle_cls=True, lang="en" if lang == "mr" else lang, show_log=False)
        return self._engines[lang]

    def ocr_image(self, path: Path, page: int = 1) -> dict:
        sidecar = path.with_suffix(path.suffix + ".txt")
        if sidecar.exists():
            text = sidecar.read_text(encoding="utf-8")
            return {"page": page, "text": text, "confidence": 0.99, "boxes": []}
        try:
            paddle_result = self._ocr_with_paddle(path, page)
            if paddle_result["text"].strip():
                return paddle_result
        except Exception as exc:  # noqa: BLE001
            logger.warning("PaddleOCR failed for %s: %s", path, exc, extra={"event": "paddle_ocr_failed", "document_id": "-"})
        tesseract_result = _ocr_with_tesseract(path, page)
        if tesseract_result["text"].strip():
            return tesseract_result
        logger.error("OCR failed for %s", path, extra={"event": "ocr_failed", "document_id": "-"})
        return _fallback_text(path, page)

    def _ocr_with_paddle(self, path: Path, page: int) -> dict:
        engine = self._get_engine(self.languages[0])
        result = engine.ocr(str(path), cls=True)
        lines: list[str] = []
        boxes: list[Any] = []
        confidences: list[float] = []
        for block in result or []:
            for item in block or []:
                box, payload = item
                text, confidence = payload
                lines.append(text)
                boxes.append(box)
                confidences.append(float(confidence))
        return {
            "page": page,
            "text": "\n".join(lines),
            "confidence": sum(confidences) / len(confidences) if confidences else 0.0,
            "boxes": boxes,
        }


def _configure_tesseract() -> None:
    if not TESSERACT_AVAILABLE:
        return
    cmd = os.environ.get("TESSERACT_CMD")
    if cmd and Path(cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = cmd
    else:
        for candidate in (
            Path(r"D:\tesseract\tesseract.exe"),
            Path(r"D:\Tesseract\tesseract.exe"),
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ):
            if candidate.exists():
                pytesseract.pytesseract.tesseract_cmd = str(candidate)
                break
    tessdata = os.environ.get("TESSDATA_PREFIX")
    if not tessdata:
        tesseract_cmd = Path(pytesseract.pytesseract.tesseract_cmd)
        default_tessdata = tesseract_cmd.parent / "tessdata"
        if default_tessdata.is_dir():
            os.environ["TESSDATA_PREFIX"] = str(default_tessdata)


def _prepared_tesseract_images(path: Path) -> list[Image.Image]:
    image = Image.open(path)
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    images = [image]
    grayscale = ImageOps.grayscale(image)
    max_side = max(grayscale.size)
    if max_side and max_side < 1800:
        scale = min(3, max(2, round(1800 / max_side)))
        grayscale = grayscale.resize(
            (grayscale.width * scale, grayscale.height * scale),
            Image.Resampling.LANCZOS,
        )
    grayscale = ImageOps.autocontrast(grayscale)
    grayscale = ImageEnhance.Contrast(grayscale).enhance(1.8)
    sharpened = grayscale.filter(ImageFilter.SHARPEN)
    thresholded = sharpened.point(lambda pixel: 255 if pixel > 165 else 0)
    images.extend([sharpened, thresholded])
    return images


def _tesseract_text_and_confidence(image: Image.Image, config: str) -> tuple[str, float]:
    data = pytesseract.image_to_data(image, config=config, output_type=pytesseract.Output.DICT)
    confidences = []
    words = []
    for word, val in zip(data.get("text", []), data.get("conf", [])):
        if word and word.strip():
            words.append(word.strip())
        try:
            confidence = float(val)
        except (TypeError, ValueError):
            continue
        if confidence >= 0:
            confidences.append(confidence)
    text = " ".join(words)
    avg = sum(confidences) / len(confidences) if confidences else 0.0
    return text, avg / 100 if avg > 1 else avg


def _tesseract_language_groups(available_languages: set[str]) -> list[str]:
    preferred_groups = (
        ("mar", "hin", "eng"),
        ("mar", "eng"),
        ("hin", "eng"),
        ("eng",),
        ("mar",),
        ("hin",),
    )
    groups: list[tuple[str, ...]] = []
    for preferred in preferred_groups:
        group = tuple(language for language in preferred if language in available_languages)
        if group and group not in groups:
            groups.append(group)
    return ["+".join(group) for group in groups]


def _ocr_with_tesseract(path: Path, page: int) -> dict:
    if not TESSERACT_AVAILABLE:
        return {"page": page, "text": "", "confidence": 0.0, "boxes": []}
    try:
        _configure_tesseract()
        avail_langs = set(pytesseract.get_languages(config=""))
        language_groups = _tesseract_language_groups(avail_langs)
        candidates: list[tuple[str, float]] = []
        
        # Primary pass: fast PSM 3 and 6 on best language group
        best_lang = language_groups[0] if language_groups else "eng"
        fast_configs = [f"--oem 3 --psm 3 -l {best_lang}", f"--oem 3 --psm 6 -l {best_lang}"]
        prepared_images = _prepared_tesseract_images(path)
        
        for image in prepared_images:
            for config in fast_configs:
                try:
                    text, confidence = _tesseract_text_and_confidence(image, config)
                except Exception:
                    continue
                if text:
                    candidates.append((text, confidence))
                    if len(text.strip()) > 60 and confidence > 0.55:
                        return {"page": page, "text": text, "confidence": round(confidence, 3), "boxes": []}

        if not candidates:
            # Fallback to secondary configs only if primary failed completely
            fallback_configs = [f"--oem 3 --psm {psm} -l {lang}" for lang in language_groups[1:3] for psm in (3, 6)]
            for image in prepared_images[:1]:
                for config in fallback_configs:
                    try:
                        text, confidence = _tesseract_text_and_confidence(image, config)
                    except Exception:
                        continue
                    if text:
                        candidates.append((text, confidence))
                        break
                if candidates:
                    break

        if not candidates:
            return {"page": page, "text": "", "confidence": 0.0, "boxes": []}

        def score(candidate: tuple[str, float]) -> float:
            text, confidence = candidate
            chars = len(re.findall(r"[A-Za-z0-9\u0900-\u097F]", text))
            return (confidence * max(1, min(chars, 600))) + (chars * 0.03)

        text, confidence = max(candidates, key=score)
        return {"page": page, "text": text, "confidence": round(confidence, 3), "boxes": []}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Tesseract OCR failed for %s: %s", path, exc, extra={"event": "tesseract_ocr_failed", "document_id": "-"})
        return {"page": page, "text": "", "confidence": 0.0, "boxes": []}


def _fallback_text(path: Path, page: int) -> dict:
    try:
        Image.open(path).verify()
    except Exception:
        pass
    txt_path = path.with_suffix(".txt")
    if txt_path.exists():
        text = txt_path.read_text(encoding="utf-8")
        return {"page": page, "text": text, "confidence": 0.75, "boxes": []}
    return {"page": page, "text": "", "confidence": 0.0, "boxes": []}
