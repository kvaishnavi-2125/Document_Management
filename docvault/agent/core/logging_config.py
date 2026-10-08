from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .config import get_settings


class _DocVaultFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "document_id"):
            record.document_id = "-"
        if not hasattr(record, "event"):
            record.event = "-"
        return True


def configure_logging() -> None:
    settings = get_settings()
    log_file = settings.logs_dir / "docvault.log"
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s component=%(name)s document_id=%(document_id)s "
        "event=%(event)s message=%(message)s"
    )
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if root.handlers:
        return
    log_filter = _DocVaultFilter()
    file_handler = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(log_filter)
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(log_filter)
    root.addHandler(file_handler)
    root.addHandler(console)


def get_logger(name: str) -> logging.LoggerAdapter:
    configure_logging()
    return logging.LoggerAdapter(logging.getLogger(name), {"document_id": "-", "event": "-"})
