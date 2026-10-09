from __future__ import annotations

from pathlib import Path

import pytest

from docvault.agent.core import database
from docvault.agent.queue import job_queue as job_queue_module
from docvault.agent.watcher import folder_watcher


def test_local_scan_queues_only_one_copy_of_identical_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "local-duplicates.db"
    database.init_db(db_path)
    monkeypatch.setattr(job_queue_module, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        job_queue_module,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(folder_watcher, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        folder_watcher,
        "record_folder_queued",
        lambda _path: None,
    )
    duplicate_files: list[Path] = []
    monkeypatch.setattr(
        folder_watcher,
        "record_folder_duplicate",
        duplicate_files.append,
    )

    first = tmp_path / "first-name.pdf"
    second = tmp_path / "different-name.pdf"
    first.write_bytes(b"same local file content")
    second.write_bytes(first.read_bytes())
    queue = job_queue_module.JobQueue()
    handler = folder_watcher.FolderEventHandler(queue)

    handler._consider(first, skip_stability_check=True)
    handler._consider(second, skip_stability_check=True)

    assert queue._queue.qsize() == 1
    assert duplicate_files == [second]
    with database.get_connection(db_path) as conn:
        jobs = conn.execute("SELECT document_path,status FROM jobs").fetchall()
    assert len(jobs) == 1
    assert jobs[0]["document_path"] == str(first)
    assert jobs[0]["status"] == "queued"
