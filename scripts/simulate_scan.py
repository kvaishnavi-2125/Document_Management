from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docvault.agent.scanner.simulator import SimulatedScanner
from docvault.agent.scanner.size_measurement import measure_document_size


if __name__ == "__main__":
    result = SimulatedScanner().scan(dpi=300)
    print({"image": str(result.image_path), "dpi": result.dpi, "width_px": result.width_px, "height_px": result.height_px})
    print(measure_document_size(result.image_path, dpi=result.dpi))
