from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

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
RuntimeMode = Literal["both", "local", "drive"]


@dataclass
class AgentRuntime:
    start_api: bool = True
    mode: RuntimeMode = "both"
    job_queue: JobQueue = field(default_factory=JobQueue)
    stop_event: threading.Event = field(default_factory=threading.Event)
    worker: Worker | None = None
    observers: list[Observer] = field(default_factory=list)
    api_thread: threading.Thread | None = None
    drive_thread: threading.Thread | None = None
    notifications_thread: threading.Thread | None = None

    def start(self) -> None:
        global CURRENT_RUNTIME
        CURRENT_RUNTIME = self
        configure_logging()
        init_db()
        if self.mode != "drive":
            self.worker = Worker(self.job_queue, self.stop_event)
            self.worker.start()
            self.reload_watchers()
        if self.mode != "local":
            self.drive_thread = threading.Thread(target=self._run_drive_sync, daemon=True)
            self.drive_thread.start()
            self.notifications_thread = threading.Thread(target=self._run_notifications, daemon=True)
            self.notifications_thread.start()
        if self.start_api:
            self.api_thread = threading.Thread(target=self._run_api, daemon=True)
            self.api_thread.start()

    def reload_watchers(self) -> None:
        for observer in self.observers:
            observer.stop()
            observer.join(timeout=5)
        self.observers = []
        if self.mode == "drive":
            return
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

    def _run_drive_sync(self) -> None:
        while not self.stop_event.wait(120):
            try:
                from docvault.agent.cloud.google_drive import (
                    drive_status,
                    sync_drive_sources,
                )

                status = drive_status()
                if status.get("available") and status.get("configured") and status.get("connected") and status.get("sources"):
                    sync_drive_sources()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Google Drive sync skipped: %s", exc, extra={"event": "drive_sync_skipped", "document_id": "-"})

    def _run_notifications(self) -> None:
        from docvault.agent.api.routes_tools import create_expiry_reminders
        from docvault.agent.email_service import load_email_settings, poll_imap_intake, process_email_outbox
        from docvault.agent.notifications import deliver_due_reminders, deliver_weekly_digest

        seconds_since_imap = 300
        seconds_since_expiry = 300
        while not self.stop_event.wait(60):
            seconds_since_expiry += 60
            if seconds_since_expiry >= 300:
                seconds_since_expiry = 0
                try:
                    create_expiry_reminders(local_only=False)
                except Exception:
                    logger.exception("Expiry reminder generation failed", extra={"event": "expiry_check_failed", "document_id": "-"})
            try:
                deliver_due_reminders()
            except Exception:
                logger.exception("Reminder notification delivery failed", extra={"event": "reminder_notification_failed", "document_id": "-"})
            try:
                deliver_weekly_digest()
            except Exception:
                logger.exception("Weekly digest delivery failed", extra={"event": "weekly_digest_failed", "document_id": "-"})
            try:
                process_email_outbox()
            except Exception:
                logger.exception("Automatic email queue processing failed", extra={"event": "email_outbox_failed", "document_id": "-"})
            seconds_since_imap += 60
            if seconds_since_imap >= 300:
                seconds_since_imap = 0
                try:
                    if (load_email_settings() or {}).get("imap_host"):
                        poll_imap_intake()
                except Exception:
                    logger.exception("IMAP intake polling failed", extra={"event": "email_intake_failed", "document_id": "-"})


def run_agent_forever(mode: RuntimeMode = "both") -> None:
    runtime = AgentRuntime(start_api=True, mode=mode)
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
