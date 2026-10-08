from __future__ import annotations

import queue
import uuid
from dataclasses import dataclass
from pathlib import Path

from docvault.agent.core.database import get_connection, init_db


@dataclass
class Job:
    job_id: str
    document_path: Path
    sha256: str
    attempt: int = 0
    status: str = "queued"


class JobQueue:
    def __init__(self) -> None:
        init_db()
        self._queue: queue.Queue[Job] = queue.Queue()

    def enqueue(self, document_path: Path, sha256: str) -> Job:
        job = Job(str(uuid.uuid4()), document_path, sha256)
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO jobs(job_id,document_path,sha256,attempt,status) VALUES (?,?,?,?,?)",
                (job.job_id, str(document_path), sha256, 0, "queued"),
            )
        self._queue.put(job)
        return job

    def get(self, timeout: float = 1.0) -> Job:
        return self._queue.get(timeout=timeout)

    def task_done(self) -> None:
        self._queue.task_done()
