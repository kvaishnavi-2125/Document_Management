from __future__ import annotations

import base64
import logging
import subprocess
import sys
from datetime import datetime

from docvault.agent.core.database import get_connection
from docvault.agent.email_service import load_email_settings, send_message

logger = logging.getLogger(__name__)


def send_windows_notification(title: str, message: str) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Windows notification delivery is available only on Windows.")
    safe_title = title.replace("'", "''")[:100]
    safe_message = message.replace("'", "''")[:500]
    script = f"""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$notification = New-Object System.Windows.Forms.NotifyIcon
$notification.Icon = [System.Drawing.SystemIcons]::Information
$notification.BalloonTipTitle = '{safe_title}'
$notification.BalloonTipText = '{safe_message}'
$notification.Visible = $true
$notification.ShowBalloonTip(8000)
Start-Sleep -Seconds 8
$notification.Dispose()
"""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-STA",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-EncodedCommand",
            encoded,
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )


def deliver_due_reminders() -> int:
    with get_connection() as conn:
        reminders = conn.execute(
            """
            SELECT id,message FROM reminders
            WHERE status='pending' AND date(reminder_date)<=date('now','localtime')
              AND notified_at IS NULL
            ORDER BY reminder_date,id LIMIT 20
            """
        ).fetchall()
    delivered = 0
    for reminder in reminders:
        send_windows_notification("DocVault reminder", reminder["message"])
        with get_connection() as conn:
            conn.execute(
                "UPDATE reminders SET notified_at=CURRENT_TIMESTAMP WHERE id=? AND notified_at IS NULL",
                (reminder["id"],),
            )
        delivered += 1
    return delivered


def deliver_weekly_digest(now: datetime | None = None) -> dict[str, str | int | bool]:
    current = now or datetime.now()
    if current.weekday() != 0 or current.hour < 9:
        return {"sent": False, "reason": "not_scheduled"}
    digest_date = current.date().isoformat()

    with get_connection() as conn:
        state = {
            row["key"]: row["value"]
            for row in conn.execute(
                "SELECT key,value FROM notification_state WHERE key LIKE 'weekly_%'"
            )
        }
        counts = conn.execute(
            "SELECT COUNT(*) AS total, SUM(CASE WHEN status IN ('needs_review','review_recommended') THEN 1 ELSE 0 END) AS review FROM documents"
        ).fetchone()
        categories = conn.execute(
            "SELECT document_type,COUNT(*) AS count FROM documents GROUP BY document_type ORDER BY count DESC LIMIT 10"
        ).fetchall()
        reminders = conn.execute(
            "SELECT COUNT(*) AS count FROM reminders WHERE status='pending' AND date(reminder_date)<=date('now','localtime')"
        ).fetchone()["count"]

    summary_lines = [
        f"DocVault weekly digest for {digest_date}",
        f"Documents indexed: {counts['total']}",
        f"Documents needing review: {counts['review'] or 0}",
        f"Due reminders: {reminders}",
        "Top categories:",
        *[f"- {row['document_type']}: {row['count']}" for row in categories],
    ]
    summary = "\n".join(summary_lines)
    toast_key = "weekly_toast_sent_on"
    toast_sent = state.get(toast_key) == digest_date
    if not toast_sent:
        send_windows_notification(
            "DocVault weekly digest",
            f"{counts['total']} documents, {counts['review'] or 0} needing review, {reminders} due reminders.",
        )
        _save_notification_state(toast_key, digest_date)
        toast_sent = True

    email_settings = load_email_settings()
    email_key = "weekly_email_sent_on"
    email_recipient = (email_settings or {}).get("digest_recipient")
    if email_recipient and state.get(email_key) != digest_date:
        send_message(email_recipient, "DocVault weekly digest", summary)
        _save_notification_state(email_key, digest_date)
        return {"sent": True, "email_sent": True, "date": digest_date}
    return {
        "sent": toast_sent,
        "email_sent": state.get(email_key) == digest_date,
        "email_configured": bool(email_recipient),
        "date": digest_date,
    }


def _save_notification_state(key: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO notification_state(key,value) VALUES (?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
            """,
            (key, value),
        )
