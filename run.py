from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
import argparse
from pathlib import Path


ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
PY312_VENV_DIR = ROOT / ".venv-py312"
BACKEND_URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{BACKEND_URL}/api/health"
PYTHON_VERSION = (3, 12)
PYTHON_VERSION_CHECK = "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
PYTHON_EXECUTABLE = "import sys; print(sys.executable)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start DocVault in the mode you need.")
    parser.add_argument(
        "--mode",
        choices=("both", "local", "drive"),
        default="both",
        help="both opens Flutter and enables Drive; local skips Drive sync; drive runs only the backend for the Chrome extension.",
    )
    args = parser.parse_args(argv)
    mode = args.mode
    print(f"Starting DocVault in {mode} mode...")
    python = ensure_python_environment()
    backend_process = None
    try:
        if is_port_open("127.0.0.1", 8000):
            if not backend_is_healthy():
                print("Port 8000 is already in use, but it does not look like DocVault.")
                print("Close the process using port 8000 or change DOCVAULT_PORT.")
                return 1
            if mode != "both":
                print(
                    f"A DocVault backend is already running. Stop it before starting "
                    f"in {mode} mode so the selected mode can take effect."
                )
                return 1
            print("DocVault backend is already running.")
        else:
            backend_process = start_backend(python, mode)
            wait_for_backend(backend_process)

        if mode == "drive":
            print("Drive dashboard is ready. Use the DocVault Chrome extension; press Ctrl+C to stop.")
            while backend_process is None or backend_process.poll() is None:
                time.sleep(1)
            return int(backend_process.returncode or 0)

        flutter = find_flutter()
        if not flutter:
            print("Flutter was not found on PATH. Install Flutter or add flutter\\bin to PATH.")
            return 1

        frontend_dir = ROOT / "frontend_flutter"
        if not (frontend_dir / ".dart_tool").exists():
            run_checked([flutter, "pub", "get"], cwd=frontend_dir)

        print("Opening DocVault Flutter desktop app...")
        flutter_process = subprocess.Popen([flutter, "run", "-d", "windows"], cwd=frontend_dir)
        return flutter_process.wait()
    except KeyboardInterrupt:
        print("\nStopping DocVault...")
        return 0
    finally:
        if backend_process and backend_process.poll() is None:
            backend_process.terminate()
            try:
                backend_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                backend_process.kill()


def ensure_python_environment() -> Path:
    python = find_python312()
    if not dependency_available(python, "fastapi"):
        if sys.prefix == sys.base_prefix and not is_project_venv(python):
            python = create_python312_venv()
        if python_version(python) != PYTHON_VERSION:
            raise RuntimeError("DocVault requires Python 3.12.")
        print("Installing Python dependencies...")
        run_checked([str(python), "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")], cwd=ROOT)
    return python


def find_python312() -> Path:
    candidates = [Path(sys.executable), VENV_DIR / "Scripts" / "python.exe", PY312_VENV_DIR / "Scripts" / "python.exe"]
    for candidate in candidates:
        if candidate.exists() and python_version(candidate) == PYTHON_VERSION:
            return candidate

    launcher = shutil.which("py")
    if launcher:
        result = subprocess.run(
            [launcher, "-3.12", "-c", PYTHON_EXECUTABLE],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return Path(result.stdout.strip())

    raise RuntimeError("DocVault requires Python 3.12. Install it or create a Python 3.12 .venv.")


def python_version(python: Path) -> tuple[int, int] | None:
    result = subprocess.run(
        [str(python), "-c", PYTHON_VERSION_CHECK],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    major, minor = result.stdout.strip().split(".")
    return int(major), int(minor)


def is_project_venv(python: Path) -> bool:
    return python.parent.parent in (VENV_DIR, PY312_VENV_DIR)


def create_python312_venv() -> Path:
    launcher = shutil.which("py")
    if not launcher:
        raise RuntimeError("Python 3.12 dependencies are missing and the Python launcher was not found.")
    python = PY312_VENV_DIR / "Scripts" / "python.exe"
    if not python.exists():
        print("Creating Python 3.12 virtual environment...")
        run_checked([launcher, "-3.12", "-m", "venv", str(PY312_VENV_DIR)], cwd=ROOT)
    if python_version(python) != PYTHON_VERSION:
        raise RuntimeError(f"The virtual environment at {PY312_VENV_DIR} is not using Python 3.12.")
    return python


def find_flutter() -> str | None:
    configured = os.environ.get("DOCVAULT_FLUTTER")
    flutter_root = os.environ.get("FLUTTER_ROOT")
    candidates = [Path(configured)] if configured else []
    if flutter_root:
        candidates.append(Path(flutter_root) / "bin" / "flutter.bat")
    candidates.append(Path(r"C:\src\flutter\bin\flutter.bat"))
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which("flutter")


def dependency_available(python: Path, module: str) -> bool:
    result = subprocess.run([str(python), "-c", f"import {module}"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return result.returncode == 0


def start_backend(python: Path, mode: str = "both") -> subprocess.Popen:
    print("Starting DocVault backend...")
    return subprocess.Popen(
        [str(python), str(ROOT / "main.py"), "--mode", mode],
        cwd=ROOT,
    )


def wait_for_backend(
    backend_process: subprocess.Popen | None = None,
    timeout_seconds: int = 120,
) -> None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if backend_is_healthy():
            print("Backend connected.")
            return
        if backend_process is not None:
            return_code = backend_process.poll()
            if return_code is not None:
                raise RuntimeError(
                    f"Backend stopped during startup with exit code {return_code}."
                )
        time.sleep(1)
    raise RuntimeError(
        f"Backend did not become ready in {timeout_seconds} seconds. "
        "Check the backend output above for the startup error."
    )


def backend_is_healthy() -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=2) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex((host, port)) == 0


def run_checked(command: list[str], cwd: Path) -> None:
    result = subprocess.run(command, cwd=cwd)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(command)}")


if __name__ == "__main__":
    raise SystemExit(main())
