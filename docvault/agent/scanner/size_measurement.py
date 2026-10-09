from __future__ import annotations

from pathlib import Path

import cv2
import fitz
import numpy as np
from PIL import Image

from docvault.agent.core.config import get_thresholds

KNOWN_SIZES = {
    "ID-1": (85.60, 53.98),
    "A4": (210.0, 297.0),
    "A5": (148.0, 210.0),
}


def measure_document_size(image_path: Path, dpi: int | tuple[int, int] | None = None) -> dict:
    suffix = image_path.suffix.lower()
    if suffix == ".pdf":
        with fitz.open(image_path) as document:
            if not document.page_count:
                return {"size_class": "UNKNOWN", "width_mm": None, "height_mm": None, "confidence": 0.0}
            rect = document[0].rect
        dimensions = sorted((rect.width * 25.4 / 72, rect.height * 25.4 / 72))
        width_mm, height_mm = dimensions
        size_class, confidence = classify_size(width_mm, height_mm)
        return {
            "size_class": size_class,
            "width_mm": round(width_mm, 2),
            "height_mm": round(height_mm, 2),
            "confidence": confidence,
        }
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Unreadable image: {image_path}")
    actual_dpi = dpi or _read_dpi(image_path)
    if actual_dpi is None:
        return {"size_class": "UNKNOWN", "width_mm": None, "height_mm": None, "confidence": 0.0}
    dpi_x, dpi_y = (actual_dpi, actual_dpi) if isinstance(actual_dpi, int) else actual_dpi
    if dpi_x <= 0 or dpi_y <= 0:
        return {"size_class": "UNKNOWN", "width_mm": None, "height_mm": None, "confidence": 0.0}
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        h, w = image.shape[:2]
    else:
        rect = cv2.minAreaRect(max(contours, key=cv2.contourArea))
        w, h = rect[1]
        if w == 0 or h == 0:
            h, w = image.shape[:2]
    dimensions = sorted((w / dpi_x * 25.4, h / dpi_y * 25.4))
    width_mm, height_mm = dimensions
    size_class, confidence = classify_size(width_mm, height_mm)
    return {"size_class": size_class, "width_mm": round(width_mm, 2), "height_mm": round(height_mm, 2), "confidence": confidence}


def classify_size(width_mm: float, height_mm: float) -> tuple[str, float]:
    tolerance = float(get_thresholds().get("size_tolerance_mm", 3))
    best = ("UNKNOWN", 0.0)
    for name, (known_w, known_h) in KNOWN_SIZES.items():
        diff = abs(width_mm - min(known_w, known_h)) + abs(height_mm - max(known_w, known_h))
        if diff <= tolerance * 2:
            confidence = max(0.5, 1.0 - diff / (tolerance * 4))
            if confidence > best[1]:
                best = (name, round(confidence, 3))
    return best


def _read_dpi(path: Path) -> tuple[int, int] | None:
    with Image.open(path) as image:
        dpi = image.info.get("dpi")
        if not dpi:
            return None
        dpi_x = int(round(float(dpi[0])))
        dpi_y = int(round(float(dpi[1] if len(dpi) > 1 else dpi[0])))
        return (dpi_x, dpi_y) if dpi_x > 0 and dpi_y > 0 else None
