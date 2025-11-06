from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from docvault.agent.core.config import get_settings

from .adapter import ScanResult, ScannerAdapter


class SimulatedScanner(ScannerAdapter):
    def __init__(self, source: Path | None = None) -> None:
        self.source = source

    def scan(self, dpi: int = 300) -> ScanResult:
        settings = get_settings()
        if self.source and self.source.exists():
            image = Image.open(self.source)
        else:
            width_px = int(210 / 25.4 * dpi)
            height_px = int(297 / 25.4 * dpi)
            image = Image.new("RGB", (width_px, height_px), "white")
            draw = ImageDraw.Draw(image)
            draw.rectangle((80, 80, width_px - 80, height_px - 80), outline="black", width=6)
            draw.text((140, 160), "SYNTHETIC / SAMPLE / NOT VALID\nPassport Sample\nName: Riya Sharma\nPassport: Z1234567", fill="black")
        output = settings.samples_dir / "simulated_scan.png"
        image.save(output, dpi=(dpi, dpi))
        return ScanResult(output, dpi, image.width, image.height, dpi)
