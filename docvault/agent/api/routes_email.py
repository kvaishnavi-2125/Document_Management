from __future__ import annotations

import smtplib

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from docvault.agent.cloud.google_drive import materialize_drive_document
from docvault.agent.core.config import get_doc_types
from docvault.agent.core.database import get_connection
from docvault.agent.core.protection import read_file_bytes
from docvault.agent.email_service import (
    configure_email,
    load_email_settings,
    poll_imap_intake,
    public_email_settings,
    send_message,
    test_smtp_connection,
    validate_recipient,
)

from .auth import require_token

router = APIRouter(prefix="/api/email", tags=["email"], dependencies=[Depends(require_token)])


class EmailSettingsPayload(BaseModel):
    smtp_host: str = Field(min_length=1, max_length=255)
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = Field(default="", max_length=320)
    smtp_password: str = Field(default="", max_length=2048)
    sender: str = Field(min_length=3, max_length=320)
    starttls: bool = True
    imap_host: str = Field(default="", max_length=255)
    imap_port: int = Field(default=993, ge=1, le=65535)
    imap_username: str = Field(default="", max_length=320)
    imap_password: str = Field(default="", max_length=2048)
    digest_recipient: str = Field(default="", max_length=320)


class EmailRulePayload(BaseModel):
    document_type: str = Field(min_length=1, max_length=100)
    recipient: str = Field(min_length=3, max_length=320)
    subject_template: str = Field(
        default="DocVault document: {filename}",
        min_length=1,
        max_length=200,
    )


class SendDocumentPayload(BaseModel):
    recipient: str = Field(min_length=3, max_length=320)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=100_000)


@router.get("/config")
def email_config():
    return public_email_settings()


@router.put("/config")
def update_email_config(payload: EmailSettingsPayload):
    try:
        return configure_email(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/test")
def test_email():
    if load_email_settings() is None:
        raise HTTPException(400, "Email is not configured yet. Please enter your SMTP settings first.")
    try:
        test_smtp_connection()
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except smtplib.SMTPAuthenticationError as exc:
        raise HTTPException(400, "Email login failed. Check your email address and App Password.") from exc
    except smtplib.SMTPServerDisconnected as exc:
        raise HTTPException(400, "Email server disconnected. Verify your Gmail App Password and SMTP port (587).") from exc
    except (OSError, RuntimeError, smtplib.SMTPException) as exc:
        raise HTTPException(502, f"Could not connect to email server: {exc}") from exc
    return {"status": "connected"}


@router.post("/intake/sync")
def sync_email_intake():
    try:
        return poll_imap_intake()
    except (ValueError, RuntimeError, OSError, smtplib.SMTPException) as exc:
        raise HTTPException(502, f"Email intake failed: {exc}") from exc


@router.post("/send/{document_id}")
def send_document(document_id: int, payload: SendDocumentPayload):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT current_path,current_filename FROM documents WHERE id=?",
            (document_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Document not found")
    try:
        with materialize_drive_document(document_id) as path:
            content = read_file_bytes(path)
        send_message(
            payload.recipient,
            payload.subject,
            payload.body,
            attachments=[(row["current_filename"], content)],
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, "Document file missing") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except smtplib.SMTPAuthenticationError as exc:
        raise HTTPException(400, "Email login failed. Check your email address and App Password.") from exc
    except smtplib.SMTPServerDisconnected as exc:
        raise HTTPException(400, "Email server disconnected. Verify your Gmail App Password and SMTP port (587).") from exc
    except RuntimeError as exc:
        msg = str(exc)
        if "not configured" in msg.lower():
            raise HTTPException(400, msg) from exc
        if "drive" in msg.lower() or "credentials" in msg.lower() or "oauth" in msg.lower():
            raise HTTPException(
                400,
                "This file is stored only in Google Drive. Connect Google Drive first, or send a locally saved/scanned document.",
            ) from exc
        raise HTTPException(502, msg) from exc
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(502, str(exc)) from exc
    return {"document_id": document_id, "status": "sent"}


@router.get("/rules")
def list_email_rules():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM email_rules ORDER BY document_type,recipient").fetchall()
    return {"rules": [dict(row) for row in rows]}


@router.get("/types")
def email_document_types():
    return {"document_types": sorted(get_doc_types())}


@router.post("/rules")
def create_email_rule(payload: EmailRulePayload):
    if payload.document_type not in get_doc_types():
        raise HTTPException(400, "Unknown document type")
    template_fields = {
        part.split("}", 1)[0]
        for part in payload.subject_template.split("{")[1:]
        if "}" in part
    }
    if not template_fields.issubset({"filename", "document_type"}):
        raise HTTPException(400, "Subject template may use only {filename} and {document_type}")
    try:
        validate_recipient(payload.recipient)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO email_rules(document_type,recipient,subject_template)
            VALUES (?,?,?)
            ON CONFLICT(document_type,recipient) DO UPDATE SET
              subject_template=excluded.subject_template,enabled=1
            """,
            (payload.document_type, payload.recipient.strip(), payload.subject_template),
        )
        rows = conn.execute(
            "SELECT * FROM email_rules WHERE document_type=? AND recipient=?",
            (payload.document_type, payload.recipient.strip()),
        ).fetchone()
    return dict(rows)


@router.delete("/rules/{rule_id}")
def delete_email_rule(rule_id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM email_rules WHERE id=?", (rule_id,))
    if not cursor.rowcount:
        raise HTTPException(404, "Email rule not found")
    return {"rule_id": rule_id, "status": "deleted"}
