from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path

import uvicorn
from watchdog.observers import Observer

from docvault.agent.core.config import get_settings
from docvault.agent.core.database import init_db
from docvault.agent.core.logging_config import configure_logging, get_logger
from docvault.agent.core.watched_folders import load_watch_targets
from docvault.agent.queue.job_queue import JobQueue
from docvault.agent.queue.worker import Worker
from docvault.agent.watcher.folder_watcher import scan_existing_files, start_watcher

logger = get_logger(__name__)
CURRENT_RUNTIME: AgentRuntime | None = None


@dataclass
class AgentRuntime:
    start_api: bool = True
    job_queue: JobQueue = field(default_factory=JobQueue)
    stop_event: threading.Event = field(default_factory=threading.Event)
    worker: Worker | None = None
    observers: list[Observer] = field(default_factory=list)
    api_thread: threading.Thread | None = None

    def start(self) -> None:
        global CURRENT_RUNTIME
        CURRENT_RUNTIME = self
        configure_logging()
        init_db()
        self.worker = Worker(self.job_queue, self.stop_event)
        self.worker.start()
        self.reload_watchers()
        if self.start_api:
            self.api_thread = threading.Thread(target=self._run_api, daemon=True)
            self.api_thread.start()

    def reload_watchers(self) -> None:
        for observer in self.observers:
            observer.stop()
            observer.join(timeout=5)
        self.observers = []
        total = 0
        for folder, recursive in load_watch_targets():
            observer = start_watcher(folder, self.job_queue, recursive=recursive)
            self.observers.append(observer)
            total += scan_existing_files(folder, self.job_queue, recursive=recursive)
            logger.info("Watching folder: %s", folder, extra={"event": "folder_watch_started", "document_id": "-"})
        logger.info("Startup folder scan queued files: %s", total, extra={"event": "startup_scan", "document_id": "-"})

    def stop(self) -> None:
        global CURRENT_RUNTIME
        self.stop_event.set()
        for observer in self.observers:
            observer.stop()
            observer.join(timeout=5)
        if self.worker:
            self.worker.join(timeout=5)
        if CURRENT_RUNTIME is self:
            CURRENT_RUNTIME = None

    def _run_api(self) -> None:
        settings = get_settings()
        uvicorn.run("docvault.agent.api.main:app", host=settings.host, port=settings.port, reload=False)


def run_agent_forever() -> None:
    runtime = AgentRuntime(start_api=True)
    runtime.start()
    try:
        while True:
            threading.Event().wait(3600)
    except KeyboardInterrupt:
        runtime.stop()


def reload_current_runtime_watchers() -> bool:
    if CURRENT_RUNTIME is None:
        return False
    CURRENT_RUNTIME.reload_watchers()
    return True
