from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ScanResult:
    image_path: Path
    dpi: int
    width_px: int
    height_px: int
    dpi_y: int | None = None


class ScannerAdapter(ABC):
    @abstractmethod
    def scan(self, dpi: int = 300) -> ScanResult:
        raise NotImplementedError
