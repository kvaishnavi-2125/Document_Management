from __future__ import annotations

import time
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from docvault.agent.core.config import get_thresholds
from docvault.agent.core.database import get_connection, init_db
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.logging_config import get_logger
from docvault.agent.core.watched_folders import record_folder_duplicate, record_folder_error, record_folder_queued, record_folder_scan
from docvault.agent.pipeline.executor import SELF_WRITTEN_PATHS
from docvault.agent.pipeline.preprocess import SUPPORTED_EXTENSIONS
from docvault.agent.queue.job_queue import JobQueue

logger = get_logger(__name__)


class FolderEventHandler(FileSystemEventHandler):
    def __init__(self, job_queue: JobQueue) -> None:
        self.job_queue = job_queue

    def on_created(self, event) -> None:
        if not event.is_directory:
            self._consider(Path(event.src_path))

    def on_moved(self, event) -> None:
        if not event.is_directory:
            self._consider(Path(event.dest_path))

    def _consider(self, path: Path, skip_stability_check: bool = False) -> None:
        try:
            resolved = str(path.resolve())
            if resolved in SELF_WRITTEN_PATHS:
                SELF_WRITTEN_PATHS.discard(resolved)
                return
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                return
            if not skip_stability_check and not wait_until_stable(path):
                return
            file_hash = sha256_file(path)
            init_db()
            with get_connection() as conn:
                duplicate = conn.execute("SELECT id FROM documents WHERE sha256=?", (file_hash,)).fetchone()
                if duplicate:
                    record_folder_duplicate(path)
                    logger.info("Duplicate skipped: %s", path, extra={"event": "duplicate_skipped", "document_id": duplicate["id"]})
                    return
            self.job_queue.enqueue(path, file_hash)
            record_folder_queued(path)
            logger.info("Document detected: %s", path, extra={"event": "document_detected", "document_id": "-"})
        except Exception as exc:  # noqa: BLE001
            record_folder_error(path, str(exc))
            logger.exception("Watcher failed: %s", exc, extra={"event": "watcher_failed", "document_id": "-"})


def wait_until_stable(path: Path) -> bool:
    thresholds = get_thresholds()
    wait_seconds = float(thresholds.get("stable_wait_seconds", 1.0))
    checks = int(thresholds.get("stable_checks", 2))
    last_size = -1
    stable = 0
    for _ in range(checks + 3):
        if not path.exists():
            return False
        size = path.stat().st_size
        if size == last_size:
            stable += 1
            if stable >= checks:
                return True
        else:
            stable = 0
            last_size = size
        time.sleep(wait_seconds)
    return False


def start_watcher(path: Path, job_queue: JobQueue, *, recursive: bool = False) -> Observer:
    observer = Observer()
    observer.schedule(FolderEventHandler(job_queue), str(path), recursive=recursive)
    observer.start()
    return observer


def scan_existing_files(path: Path, job_queue: JobQueue, *, recursive: bool = False) -> int:
    handler = FolderEventHandler(job_queue)
    count = 0
    candidates = path.rglob("*") if recursive else path.iterdir()
    for candidate in sorted(candidates):
        if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_EXTENSIONS:
            handler._consider(candidate, skip_stability_check=True)
            count += 1
    record_folder_scan(path, count)
    return count
