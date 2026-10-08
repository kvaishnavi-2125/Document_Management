from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel

from docvault.agent.cloud.google_drive import (
    add_drive_source,
    connect_google_drive,
    drive_status,
    queue_drive_sync,
    remove_drive_source,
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


class DriveSourceUpdatePayload(BaseModel):
    folder_id: str
    status: str | None = None
    recursive: bool | None = None
    writeback_enabled: bool | None = None


class DriveSourceRemovePayload(BaseModel):
    folder_id: str


@router.get("/status")
def status():
    return drive_status()


@router.post("/connect")
def connect():
    try:
        return connect_google_drive()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, str(exc)) from exc


@router.post("/sources")
def add_source(payload: DriveSourcePayload):
    try:
        return add_drive_source(payload.folder, payload.name, payload.recursive)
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
        if result["status"] == "queued":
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
