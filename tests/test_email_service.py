from __future__ import annotations

from email.message import EmailMessage
from pathlib import Path
from types import SimpleNamespace

import pytest

from docvault.agent import email_service
from docvault.agent.core import protection


def test_email_settings_preserve_secrets_and_never_return_them(
    monkeypatch: pytest.MonkeyPatch,
):
    stored = {}
    monkeypatch.setattr(
        email_service,
        "load_email_settings",
        lambda: {"smtp_password": "saved-smtp", "imap_password": "saved-imap"},
    )
    monkeypatch.setattr(
        email_service,
        "store_protected_file",
        lambda path, content, description: stored.update(email_service.json.loads(content)),
    )

    result = email_service.configure_email(
        {
            "smtp_host": "smtp.example.test",
            "smtp_port": 587,
            "smtp_username": "sender",
            "smtp_password": "",
            "sender": "sender@example.test",
            "starttls": True,
            "imap_host": "imap.example.test",
            "imap_port": 993,
            "imap_username": "inbox",
            "imap_password": "",
            "digest_recipient": "",
        }
    )

    assert stored["smtp_password"] == "saved-smtp"
    assert stored["imap_password"] == "saved-imap"
    assert result["smtp_password_set"] is True
    assert result["imap_password_set"] is True
    assert "smtp_password" not in result
    assert "imap_password" not in result


def test_smtp_refuses_cleartext_configuration(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        email_service,
        "load_email_settings",
        lambda: {"smtp_host": "mail.example.test", "smtp_port": 587, "starttls": False},
    )

    with pytest.raises(ValueError, match="must use TLS"):
        email_service.test_smtp_connection()


def test_imap_intake_encrypts_and_processes_supported_attachments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    message = EmailMessage()
    message["From"] = "sender@example.test"
    message["To"] = "inbox@example.test"
    message["Subject"] = "Travel document"
    message.set_content("Attached")
    message.add_attachment(
        b"Travel itinerary and hotel booking",
        maintype="text",
        subtype="plain",
        filename="travel.txt",
    )
    seen = []
    processed = []

    class FakeImap:
        def login(self, username, password):
            return "OK", []

        def select(self, mailbox):
            return "OK", []

        def search(self, charset, criteria):
            return "OK", [b"1"]

        def fetch(self, message_id, query):
            return "OK", [(b"message", message.as_bytes())]

        def store(self, message_id, action, flag):
            seen.append((message_id, action, flag))
            return "OK", []

        def logout(self):
            return "BYE", []

    monkeypatch.setattr(
        email_service,
        "load_email_settings",
        lambda: {
            "imap_host": "imap.example.test",
            "imap_port": 993,
            "imap_username": "inbox",
            "imap_password": "secret",
        },
    )
    monkeypatch.setattr(email_service, "get_settings", lambda: SimpleNamespace(inbox_dir=tmp_path))
    monkeypatch.setattr(email_service.imaplib, "IMAP4_SSL", lambda *args, **kwargs: FakeImap())
    monkeypatch.setattr(protection, "encrypt_file_at_rest", lambda path: None)
    monkeypatch.setattr(
        "docvault.agent.pipeline.processor.process_document",
        lambda path, file_hash: processed.append((path, file_hash)) or 7,
    )

    result = email_service.poll_imap_intake()

    assert result == {"messages": 1, "attachments": 1, "failed": 0}
    assert len(processed) == 1
    assert processed[0][0].read_bytes() == b"Travel itinerary and hotel booking"
    assert seen == [(b"1", "+FLAGS", "\\Seen")]
