from __future__ import annotations

import base64
import re
import subprocess
import sys
import uuid
from pathlib import Path

from PIL import Image

from docvault.agent.core.config import get_settings

from .adapter import ScanResult, ScannerAdapter


class WindowsWIAScanner(ScannerAdapter):
    def scan(self, dpi: int = 300) -> ScanResult:
        if sys.platform != "win32":
            raise RuntimeError("Physical scanning is available only on Windows.")
        if not 75 <= dpi <= 1200:
            raise ValueError("Scan resolution must be between 75 and 1200 DPI.")

        output_dir = get_settings().data_dir / "scans"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"scan_{uuid.uuid4().hex}.png"
        script = _wia_script(dpi, output_path)
        encoded_script = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        try:
            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-STA",
                    "-EncodedCommand",
                    encoded_script,
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except subprocess.CalledProcessError as exc:
            output_path.unlink(missing_ok=True)
            message = exc.stderr.strip() or exc.stdout.strip() or "WIA scanner operation failed."
            raise RuntimeError(message) from exc
        except subprocess.TimeoutExpired as exc:
            output_path.unlink(missing_ok=True)
            raise RuntimeError("WIA scan timed out after five minutes.") from exc
        except OSError as exc:
            output_path.unlink(missing_ok=True)
            raise RuntimeError("PowerShell is required to access Windows WIA scanners.") from exc

        match = re.search(r"(?m)^DOCVAULT_DPI:(\d+),(\d+)\s*$", result.stdout)
        if match is None:
            output_path.unlink(missing_ok=True)
            raise RuntimeError("WIA completed without reporting the scanner's actual DPI.")
        dpi_x, dpi_y = (int(value) for value in match.groups())
        if dpi_x <= 0 or dpi_y <= 0 or not output_path.is_file():
            output_path.unlink(missing_ok=True)
            raise RuntimeError("WIA did not produce a valid scan at a usable resolution.")

        dpi_path = output_path.with_name(f".{output_path.stem}.dpi.png")
        try:
            with Image.open(output_path) as image:
                image.load()
                width_px, height_px = image.size
                image.save(dpi_path, format="PNG", dpi=(dpi_x, dpi_y))
            dpi_path.replace(output_path)
        except OSError as exc:
            dpi_path.unlink(missing_ok=True)
            output_path.unlink(missing_ok=True)
            raise RuntimeError("WIA produced an image that DocVault could not read.") from exc
        return ScanResult(output_path, dpi_x, width_px, height_px, dpi_y)


def _wia_script(dpi: int, output_path: Path) -> str:
    safe_path = str(output_path).replace("'", "''")
    return f"""
$ErrorActionPreference = 'Stop'
$dialog = New-Object -ComObject WIA.CommonDialog
$device = $dialog.ShowSelectDevice(1, $false, $false)
if ($null -eq $device) {{ throw 'No scanner was selected.' }}
$item = $device.Items.Item(1)
$item.Properties.Item(6147).Value = {dpi}
$item.Properties.Item(6148).Value = {dpi}
$image = $dialog.ShowTransfer($item, '{{B96B3CAF-0728-11D3-9D7B-0000F81EF32E}}', $false)
if ($null -eq $image) {{ throw 'The scanner returned no image.' }}
$image.SaveFile('{safe_path}')
$dpiX = [int]$item.Properties.Item(6147).Value
$dpiY = [int]$item.Properties.Item(6148).Value
Write-Output "DOCVAULT_DPI:$dpiX,$dpiY"
"""
