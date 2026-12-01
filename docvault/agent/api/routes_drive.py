from __future__ import annotations

import json
from string import Formatter

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from docvault.agent.core.categories import add_custom_category, list_document_categories
from docvault.agent.core.config import get_doc_types
from docvault.agent.core.database import get_connection
from docvault.agent.cloud.google_drive import (
    add_drive_source,
    connect_google_drive,
    drive_status,
    get_drive_file_info,
    get_drive_document_info,
    list_drive_sources,
    list_drive_user_folders,
    queue_drive_sync,
    remove_drive_source,
    retry_drive_file,
    sync_drive_sources,
    update_drive_source,
    writeback_drive_document,
)

from .auth import require_token

router = APIRouter(prefix="/api/drive", tags=["google-drive"], dependencies=[Depends(require_token)])


class DriveSourcePayload(BaseModel):
    folder: str
    name: str | None = None
    recursive: bool = False
    writeback_enabled: bool = False


class DriveSourceUpdatePayload(BaseModel):
    folder_id: str
    status: str | None = None
    recursive: bool | None = None
    writeback_enabled: bool | None = None


class DriveSourceRemovePayload(BaseModel):
    folder_id: str


class DriveCategoryPayload(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class DriveDocumentSettingsPayload(BaseModel):
    filename_template: str | None = Field(default=None, max_length=200)
    keywords: list[str] | None = Field(default=None, max_length=60)


@router.get("/status")
def status():
    return drive_status()


@router.get("/progress")
def progress():
    return {"sources": list_drive_sources()}


@router.get("/documents/{document_id}")
def document_info(document_id: int):
    try:
        return get_drive_document_info(document_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, "Could not refresh the Google Drive document name") from exc


@router.get("/files/{drive_file_id}")
def drive_file_info(drive_file_id: str):
    try:
        return get_drive_file_info(drive_file_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, "Could not refresh the Google Drive document name") from exc


@router.post("/files/{drive_file_id}/reprocess")
def reprocess_drive_file(drive_file_id: str):
    try:
        return retry_drive_file(drive_file_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, "Could not reprocess this Google Drive document") from exc


@router.get("/categories")
def categories():
    return {"categories": list_document_categories()}


@router.post("/categories")
def create_category(payload: DriveCategoryPayload):
    try:
        add_custom_category(payload.name)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"categories": list_document_categories()}


@router.get("/document-settings")
def document_settings():
    types = get_doc_types()
    with get_connection() as conn:
        saved = {
            row["document_type"]: row
            for row in conn.execute(
                "SELECT document_type,filename_template,keywords_json FROM document_customizations"
            )
        }
    settings = []
    for name, rules in sorted(types.items()):
        row = saved.get(name)
        settings.append(
            {
                "document_type": name,
                "filename_template": (
                    row["filename_template"]
                    if row and row["filename_template"]
                    else rules.get("filename_template", "")
                ),
                "custom_keywords": json.loads(row["keywords_json"]) if row else [],
            }
        )
    return {"document_types": settings}


@router.put("/document-settings/{document_type}")
def update_document_settings(
    document_type: str,
    payload: DriveDocumentSettingsPayload,
):
    rules = get_doc_types().get(document_type)
    if not isinstance(rules, dict):
        raise HTTPException(404, "Document type not found")
    changes = payload.model_fields_set
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT filename_template,keywords_json FROM document_customizations WHERE document_type=?",
            (document_type,),
        ).fetchone()
        template = existing["filename_template"] if existing else None
        keywords = json.loads(existing["keywords_json"]) if existing else []

        if "filename_template" in changes:
            template = payload.filename_template.strip() if payload.filename_template is not None else None
            if template is not None:
                _validate_filename_template(template, rules)
        if "keywords" in changes:
            keywords = _validate_custom_keywords(payload.keywords or [])

        conn.execute(
            """
            INSERT INTO document_customizations(document_type,filename_template,keywords_json)
            VALUES (?,?,?)
            ON CONFLICT(document_type) DO UPDATE SET
              filename_template=excluded.filename_template,
              keywords_json=excluded.keywords_json,
              updated_at=CURRENT_TIMESTAMP
            """,
            (document_type, template, json.dumps(keywords, ensure_ascii=False)),
        )
    return {
        "document_type": document_type,
        "filename_template": template or rules.get("filename_template", ""),
        "custom_keywords": keywords,
    }


def _validate_custom_keywords(keywords: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for value in keywords:
        term = " ".join(value.split())
        if (
            len(term) < 2
            or len(term) > 80
            or any(ord(char) < 32 or ord(char) == 127 for char in term)
        ):
            raise HTTPException(400, "Each keyword must be 2-80 characters without control characters")
        folded = term.casefold()
        if folded not in seen:
            normalized.append(term)
            seen.add(folded)
    return normalized


def _validate_filename_template(template: str, rules: dict) -> None:
    if (
        not template
        or len(template) > 200
        or any(char in template for char in '<>:"/\\|?*')
        or any(ord(char) < 32 or ord(char) == 127 for char in template)
    ):
        raise HTTPException(400, "Filename template must be a safe filename without an extension")
    allowed_fields = set(rules.get("expected_fields", [])) | {
        "document_type", "sha8", "date", "name", "aadhaar_last4",
    }
    if "pan_number" in allowed_fields:
        allowed_fields.add("number")
    if "examination" in allowed_fields:
        allowed_fields.add("exam")
    try:
        parts = list(Formatter().parse(template))
    except ValueError as exc:
        raise HTTPException(400, "Filename template has unmatched braces") from exc
    for _, field_name, format_spec, conversion in parts:
        if field_name is not None and (
            field_name not in allowed_fields or format_spec or conversion
        ):
            raise HTTPException(400, f"Unsupported filename template field: {field_name}")


@router.post("/connect")
def connect():
    try:
        return connect_google_drive()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc


@router.get("/folders")
def drive_folders():
    try:
        return {"folders": list_drive_user_folders()}
    except Exception as exc:  # noqa: BLE001
        return {"folders": [], "error": str(exc)}



@router.post("/sources")
def add_source(payload: DriveSourcePayload):
    try:
        return add_drive_source(
            payload.folder,
            payload.name,
            payload.recursive,
            payload.writeback_enabled,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc


@router.patch("/sources")
def update_source(payload: DriveSourceUpdatePayload):
    try:
        return update_drive_source(
            payload.folder_id,
            payload.status,
            payload.recursive,
            payload.writeback_enabled,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc


@router.delete("/sources")
def remove_source(payload: DriveSourceRemovePayload):
    try:
        return remove_drive_source(payload.folder_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc


@router.post("/sync")
def sync(background_tasks: BackgroundTasks):
    try:
        result = queue_drive_sync()
        if result["status"] in {"queued", "already_running"}:
            background_tasks.add_task(sync_drive_sources)
        return result
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc


@router.post("/writeback/{document_id}")
def writeback(document_id: int):
    try:
        return writeback_drive_document(document_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, "Google Drive write-back failed") from exc
