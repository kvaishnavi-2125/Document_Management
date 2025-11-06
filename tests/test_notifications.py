from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from docvault.agent.core import database
from docvault.agent import notifications


def test_weekly_digest_notification_is_sent_only_once_per_week(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "notifications.db"
    database.init_db(db_path)
    monkeypatch.setattr(
        notifications,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    delivered = []
    monkeypatch.setattr(
        notifications,
        "send_windows_notification",
        lambda title, message: delivered.append((title, message)),
    )
    monkeypatch.setattr(notifications, "load_email_settings", lambda: None)
    monday = datetime(2026, 7, 6, 10, 0)

    first = notifications.deliver_weekly_digest(monday)
    second = notifications.deliver_weekly_digest(monday)

    assert first["sent"] is True
    assert second["sent"] is True
    assert len(delivered) == 1
    assert delivered[0][0] == "DocVault weekly digest"
