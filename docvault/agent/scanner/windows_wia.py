from __future__ import annotations

from .adapter import ScanResult, ScannerAdapter


class WindowsWIAScanner(ScannerAdapter):
    def scan(self, dpi: int = 300) -> ScanResult:
        raise RuntimeError(
            "Windows WIA scanning requires a physical scanner and a WIA/TWAIN bridge. "
            "Use docvault.agent.scanner.simulator.SimulatedScanner for Phase 2 testing."
        )
