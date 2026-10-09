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

    def enqueue_if_new(self, document_path: Path, sha256: str) -> bool:
        job = Job(str(uuid.uuid4()), document_path, sha256)
        inserted = False
        with get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing_document = conn.execute(
                "SELECT 1 FROM documents WHERE sha256=? LIMIT 1",
                (sha256,),
            ).fetchone()
            active_job = conn.execute(
                """
                SELECT 1 FROM jobs
                WHERE sha256=? AND status IN ('queued','processing')
                LIMIT 1
                """,
                (sha256,),
            ).fetchone()
            if not existing_document and not active_job:
                conn.execute(
                    """
                    INSERT INTO jobs(job_id,document_path,sha256,attempt,status)
                    VALUES (?,?,?,?,?)
                    """,
                    (job.job_id, str(document_path), sha256, 0, "queued"),
                )
                inserted = True
        if inserted:
            self._queue.put(job)
        return inserted

    def get(self, timeout: float = 1.0) -> Job:
        return self._queue.get(timeout=timeout)

    def task_done(self) -> None:
        self._queue.task_done()
