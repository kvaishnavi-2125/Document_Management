from __future__ import annotations

import base64
import re
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from docvault.agent.api import routes_scanner
from docvault.agent.core.database import get_connection
from docvault.agent.scanner import windows_wia
from docvault.agent.scanner.size_measurement import measure_document_size


def test_wia_scanner_saves_image_with_reported_resolution(
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setattr(windows_wia.sys, "platform", "win32")
    monkeypatch.setattr(windows_wia, "get_settings", lambda: SimpleNamespace(data_dir=tmp_path))
    captured = {}

    def fake_run(arguments, **kwargs):
        script = base64.b64decode(arguments[-1]).decode("utf-16-le")
        captured["script"] = script
        output_path = re.search(r"\$image\.SaveFile\('((?:[^']|'')*)'\)", script).group(1)
        output_path = Path(output_path.replace("''", "'"))
        Image.new("RGB", (827, 1169), "white").save(output_path, format="PNG")
        return SimpleNamespace(stdout="DOCVAULT_DPI:100,100\n")

    monkeypatch.setattr(windows_wia.subprocess, "run", fake_run)

    result = windows_wia.WindowsWIAScanner().scan(300)

    assert result.dpi == 100
    assert result.dpi_y == 100
    assert (result.width_px, result.height_px) == (827, 1169)
    assert measure_document_size(result.image_path)["size_class"] == "A4"
    assert "$dialog.ShowSelectDevice(1, $true, $false)" in captured["script"]
    assert "$dialog.ShowTransfer" in captured["script"]
    assert "Properties.Item(6147).Value = 300" in captured["script"]


def test_scan_route_processes_scan_and_stores_optional_location(
    tmp_path: Path,
    monkeypatch,
):
    scan_path = tmp_path / "scan.png"
    Image.new("RGB", (30, 40), "white").save(scan_path)
    observed = {}

    class FakeScanner:
        def scan(self, dpi):
            observed["dpi"] = dpi
            return windows_wia.ScanResult(scan_path, dpi, 30, 40, dpi)

    monkeypatch.setattr(routes_scanner, "WindowsWIAScanner", FakeScanner)

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, _query, _params):
            return self

        def fetchone(self):
            return {
                "document_type": "ssc_marksheet",
                "classification_confidence": 0.8,
                "decision": "GREEN",
                "status": "processed",
                "size_class": "A4",
                "size_width_mm": 210.0,
                "size_height_mm": 297.0,
                "size_confidence": 0.95,
                "evidence_json": '["size:A4"]',
            }

    monkeypatch.setattr(routes_scanner, "get_connection", FakeConnection)
    monkeypatch.setattr(
        routes_scanner,
        "process_document",
        lambda path, digest, location=None: observed.update(
            {"path": path, "digest": digest, "location": location}
        )
        or 23,
    )

    result = routes_scanner.scan_document(
        routes_scanner.ScanPayload(dpi=400, location="  Main office  ")
    )

    assert result["document_id"] == 23
    assert result["dpi"] == 400
    assert observed["location"] == "Main office"
    assert observed["path"] == scan_path
    assert result["status"] == "scanned_and_processed"
    assert result["measured_size"] == {
        "class": "A4",
        "width_mm": 210.0,
        "height_mm": 297.0,
        "confidence": 0.95,
    }
    assert result["classification_evidence"] == ["size:A4"]


def test_wia_script_escapes_output_path():
    script = windows_wia._wia_script(300, Path("C:\\scan's folder\\scan.png"))

    assert "$image.SaveFile('C:\\scan''s folder\\scan.png')" in script
