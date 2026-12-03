from __future__ import annotations

import imaplib
import json
import logging
import mimetypes
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr
from pathlib import Path
from typing import Any

from docvault.agent.core.config import get_settings
from docvault.agent.core.database import get_connection
from docvault.agent.core.hashing import sha256_file
from docvault.agent.core.protection import read_protected_file, store_protected_file
from docvault.agent.pipeline.naming import unique_path
from docvault.agent.pipeline.preprocess import SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)
MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024
MAX_INTAKE_BYTES = 100 * 1024 * 1024
MAX_INTAKE_MESSAGES = 20


def email_settings_path() -> Path:
    return get_settings().data_dir / "email_settings.dpapi"


def load_email_settings() -> dict[str, Any] | None:
    path = email_settings_path()
    if not path.is_file():
        return None
    data = json.loads(read_protected_file(path, "DocVault mail settings"))
    if not isinstance(data, dict):
        raise ValueError("Stored email settings are invalid")
    return data


def configure_email(settings: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(settings)
    existing = load_email_settings() or {}
    for key in ("smtp_password", "imap_password"):
        if not normalized.get(key):
            normalized[key] = existing.get(key, "")
    for key in ("smtp_host", "sender"):
        if not str(normalized.get(key, "")).strip():
            raise ValueError(f"{key} is required")
    for port in ("smtp_port", "imap_port"):
        value = normalized.get(port)
        if value is not None and not 1 <= int(value) <= 65535:
            raise ValueError(f"{port} must be between 1 and 65535")
    validate_recipient(str(normalized["sender"]).strip(), "sender")
    if normalized.get("digest_recipient"):
        validate_recipient(normalized["digest_recipient"], "digest_recipient")
    if normalized.get("imap_host") and not (
        normalized.get("imap_username") and normalized.get("imap_password")
    ):
        raise ValueError("IMAP username and password are required when IMAP intake is enabled")
    if not normalized.get("imap_host"):
        normalized["imap_username"] = ""
        normalized["imap_password"] = ""
    normalized["smtp_host"] = str(normalized["smtp_host"]).strip()
    normalized["sender"] = str(normalized["sender"]).strip()
    store_protected_file(
        email_settings_path(),
        json.dumps(normalized, ensure_ascii=False).encode("utf-8"),
        "DocVault mail settings",
    )
    return public_email_settings(normalized)


def public_email_settings(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    settings = settings if settings is not None else load_email_settings()
    if settings is None:
        return {"configured": False, "imap_enabled": False}
    return {
        "configured": True,
        "smtp_host": settings["smtp_host"],
        "smtp_port": settings["smtp_port"],
        "sender": settings["sender"],
        "smtp_username": settings.get("smtp_username", ""),
        "smtp_password_set": bool(settings.get("smtp_password")),
        "imap_enabled": bool(settings.get("imap_host")),
        "imap_host": settings.get("imap_host", ""),
        "imap_port": settings.get("imap_port", 993),
        "imap_username": settings.get("imap_username", ""),
        "imap_password_set": bool(settings.get("imap_password")),
        "digest_recipient": settings.get("digest_recipient", ""),
        "starttls": bool(settings.get("starttls", True)),
    }


def test_smtp_connection() -> None:
    settings = load_email_settings()
    if settings is None:
        raise ValueError("Configure SMTP settings before testing email delivery")
    with _smtp_client(settings):
        pass


def send_message(
    recipient: str,
    subject: str,
    body: str,
    *,
    attachments: list[tuple[str, bytes]] | None = None,
) -> None:
    validate_recipient(recipient, "recipient")
    settings = load_email_settings()
    if settings is None:
        raise RuntimeError("Email is not configured. Configure SMTP settings first.")
    message = EmailMessage()
    message["From"] = settings["sender"]
    message["To"] = recipient
    message["Subject"] = subject[:200]
    message.set_content(body[:100_000])
    for filename, content in attachments or []:
        maintype, subtype = (mimetypes.guess_type(filename)[0] or "application/octet-stream").split("/", 1)
        message.add_attachment(content, maintype=maintype, subtype=subtype, filename=Path(filename).name)
    with _smtp_client(settings) as client:
        client.send_message(message)


def _smtp_client(settings: dict[str, Any]):
    if settings.get("smtp_username") and not settings.get("smtp_password"):
        raise ValueError(
            "SMTP App Password is missing. Open Email Settings and enter your 16-character App Password."
        )
    port = int(settings.get("smtp_port", 587))
    if port == 465:
        client = smtplib.SMTP_SSL(
            settings["smtp_host"],
            port,
            timeout=20,
            context=ssl.create_default_context(),
        )
    else:
        if not settings.get("starttls", True):
            raise ValueError("SMTP must use TLS (STARTTLS or port 465 implicit TLS)")
        client = smtplib.SMTP(settings["smtp_host"], port, timeout=20)
    try:
        if port != 465:
            client.ehlo()
            client.starttls(context=ssl.create_default_context())
            client.ehlo()
        if settings.get("smtp_username"):
            client.login(settings["smtp_username"], settings["smtp_password"])
    except Exception:
        client.close()
        raise
    return client


def poll_imap_intake() -> dict[str, int]:
    settings = load_email_settings()
    if settings is None or not settings.get("imap_host"):
        return {"messages": 0, "attachments": 0, "failed": 0}

    from docvault.agent.pipeline.processor import process_document

    imap = imaplib.IMAP4_SSL(settings["imap_host"], int(settings.get("imap_port", 993)), timeout=30)
    messages_seen = attachments_saved = failures = total_bytes = 0
    try:
        imap.login(settings["imap_username"], settings["imap_password"])
        imap.select("INBOX")
        status, data = imap.search(None, "UNSEEN")
        if status != "OK":
            raise RuntimeError("IMAP server could not list unread messages")
        message_ids = (data[0] or b"").split()[:MAX_INTAKE_MESSAGES]
        for message_id in message_ids:
            fetched_status, parts = imap.fetch(message_id, "(RFC822)")
            if fetched_status != "OK":
                failures += 1
                continue
            raw_message = next((part[1] for part in parts if isinstance(part, tuple)), None)
            if raw_message is None:
                failures += 1
                continue
            from email import message_from_bytes

            email_message = message_from_bytes(raw_message)
            current_saved: list[Path] = []
            try:
                for part in email_message.walk():
                    filename = part.get_filename()
                    if not filename or part.is_multipart():
                        continue
                    safe_name = Path(filename.replace("\\", "/")).name
                    if Path(safe_name).suffix.lower() not in SUPPORTED_EXTENSIONS:
                        continue
                    content = part.get_payload(decode=True)
                    if not content or len(content) > MAX_ATTACHMENT_BYTES:
                        raise ValueError(f"Email attachment exceeds supported size: {safe_name}")
                    total_bytes += len(content)
                    if total_bytes > MAX_INTAKE_BYTES:
                        raise ValueError("Email intake batch exceeded 100 MiB")
                    target = unique_path(get_settings().inbox_dir / safe_name)
                    from docvault.agent.core.protection import encrypt_file_at_rest
                    from docvault.agent.pipeline.executor import SELF_WRITTEN_PATHS

                    resolved_target = str(target.resolve())
                    SELF_WRITTEN_PATHS.add(resolved_target)
                    try:
                        target.write_bytes(content)
                        encrypt_file_at_rest(target)
                    except Exception:
                        SELF_WRITTEN_PATHS.discard(resolved_target)
                        target.unlink(missing_ok=True)
                        raise
                    SELF_WRITTEN_PATHS.add(resolved_target)
                    current_saved.append(target)
                for path in current_saved:
                    process_document(path, sha256_file(path))
                    attachments_saved += 1
                imap.store(message_id, "+FLAGS", "\\Seen")
                messages_seen += 1
            except Exception:
                failures += 1
                logger.exception("Email intake failed for a message; it will remain unread")
        return {
            "messages": messages_seen,
            "attachments": attachments_saved,
            "failed": failures,
        }
    finally:
        try:
            imap.logout()
        except imaplib.IMAP4.error:
            logger.warning("IMAP logout failed")


def process_email_outbox() -> dict[str, int]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT o.id,o.document_id,o.recipient,o.subject,o.body,d.current_path,d.current_filename
            FROM email_outbox o JOIN documents d ON d.id=o.document_id
            WHERE o.status='pending' AND o.attempts<5
            ORDER BY o.created_at,o.id LIMIT 20
            """
        ).fetchall()
    sent = failed = 0
    for row in rows:
        try:
            attachment = (row["current_filename"], read_file_bytes(Path(row["current_path"])))
            send_message(
                row["recipient"],
                row["subject"],
                row["body"],
                attachments=[attachment],
            )
        except Exception as exc:
            failed += 1
            logger.exception("Automatic document email %s failed", row["id"])
            with get_connection() as conn:
                conn.execute(
                    """
                    UPDATE email_outbox SET attempts=attempts+1,last_error=?,
                      status=CASE WHEN attempts+1>=5 THEN 'failed' ELSE 'pending' END
                    WHERE id=?
                    """,
                    (str(exc)[:500], row["id"]),
                )
        else:
            sent += 1
            with get_connection() as conn:
                conn.execute(
                    "UPDATE email_outbox SET status='sent',sent_at=CURRENT_TIMESTAMP,last_error=NULL WHERE id=?",
                    (row["id"],),
                )
    return {"sent": sent, "failed": failed}


def queue_automatic_email_actions(conn, document_id: int, document_type: str, filename: str) -> int:
    rules = conn.execute(
        """
        SELECT recipient,subject_template FROM email_rules
        WHERE document_type=? AND enabled=1
        """,
        (document_type,),
    ).fetchall()
    queued = 0
    for rule in rules:
        subject = (
            str(rule["subject_template"])
            .replace("{filename}", Path(filename).name)
            .replace("{document_type}", document_type)
        )
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO email_outbox(document_id,recipient,subject,body)
            VALUES (?,?,?,?)
            """,
            (
                document_id,
                rule["recipient"],
                subject[:200],
                "A document matching an enabled DocVault rule was automatically filed.",
            ),
        )
        queued += cursor.rowcount
    return queued


def validate_recipient(value: str, field: str = "recipient") -> None:
    address = parseaddr(str(value))[1]
    if not address or address != str(value).strip() or "@" not in address:
        raise ValueError(f"{field} must be a valid email address")
