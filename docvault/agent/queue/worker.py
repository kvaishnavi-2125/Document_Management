from __future__ import annotations

import queue
import shutil
import threading
import time
from pathlib import Path

from docvault.agent.core.config import get_settings, get_thresholds
from docvault.agent.core.database import get_connection
from docvault.agent.core.logging_config import get_logger
from docvault.agent.pipeline.processor import process_document

from .job_queue import Job, JobQueue

logger = get_logger(__name__)


class Worker(threading.Thread):
    def __init__(self, job_queue: JobQueue, stop_event: threading.Event | None = None) -> None:
        super().__init__(daemon=True)
        self.job_queue = job_queue
        self.stop_event = stop_event or threading.Event()
        self.max_retries = int(get_thresholds().get("max_retries", 3))

    def run(self) -> None:
        while not self.stop_event.is_set():
            try:
                job = self.job_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            self._handle(job)
            self.job_queue.task_done()

    def _handle(self, job: Job) -> None:
        try:
            with get_connection() as conn:
                conn.execute("UPDATE jobs SET status='processing', attempt=? WHERE job_id=?", (job.attempt, job.job_id))
            process_document(job.document_path, job.sha256)
            with get_connection() as conn:
                conn.execute("UPDATE jobs SET status='done' WHERE job_id=?", (job.job_id,))
        except Exception as exc:  # noqa: BLE001
            logger.exception("Job failed: %s", exc, extra={"event": "job_failed", "document_id": "-"})
            if job.attempt + 1 < self.max_retries:
                job.attempt += 1
                time.sleep(0.5 * (2 ** job.attempt))
                self.job_queue._queue.put(job)
            else:
                self._permanent_failure(job, exc)

    def _permanent_failure(self, job: Job, exc: Exception) -> None:
        settings = get_settings()
        source = Path(job.document_path)
        if source.exists():
            settings.failed_dir.mkdir(parents=True, exist_ok=True)
            destination = settings.failed_dir / source.name
            if destination.exists():
                destination = settings.failed_dir / f"{source.stem}_{int(time.time())}{source.suffix}"
            shutil.move(str(source), str(destination))
        with get_connection() as conn:
            conn.execute("UPDATE jobs SET status='failed', last_error=? WHERE job_id=?", (str(exc), job.job_id))
