from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from docvault.agent.core.config import get_settings
from docvault.agent.core.database import get_connection, init_db
from docvault.agent.core.watched_folders import (
    add_watched_folder,
    effective_watch_folders,
    load_watched_folder_records,
    load_watched_folders,
    remove_watched_folder,
    set_watched_folder_status,
    watch_target_includes_internal_inbox,
)
from docvault.agent.runtime import reload_current_runtime_watchers

from .auth import require_token
from .routes_drive import (
    DriveDocumentSettingsPayload,
    document_settings as get_document_settings,
    update_document_settings,
)

router = APIRouter(prefix="/api", tags=["system"])


class WatchedFolderPayload(BaseModel):
    path: str
    recursive: bool = False


class WatchedFolderStatusPayload(BaseModel):
    path: str
    status: str | None = None
    recursive: bool | None = None


@router.get("/health")
def health():
    return {"ok": True, "service": "docvault"}


@router.get("/status", dependencies=[Depends(require_token)])
def status():
    init_db()
    settings = get_settings()
    with get_connection() as conn:
        documents = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
        review = conn.execute("SELECT COUNT(*) AS c FROM documents WHERE status IN ('needs_review','review_recommended')").fetchone()["c"]
        jobs = conn.execute("SELECT status, COUNT(*) AS c FROM jobs GROUP BY status").fetchall()
    return {
        "ok": True,
        "documents": documents,
        "review_items": review,
        "jobs": {row["status"]: row["c"] for row in jobs},
        "inbox": str(settings.inbox_dir),
        "watched_folders": [str(path) for path in effective_watch_folders()],
        "database": str(settings.database_path),
    }


@router.get("/watch/folders", dependencies=[Depends(require_token)])
def watched_folders():
    records = load_watched_folder_records()
    return {
        "folders": [str(path) for path in effective_watch_folders()],
        "items": records,
    }


@router.get("/document-settings", dependencies=[Depends(require_token)])
def local_document_settings():
    return get_document_settings()


@router.put(
    "/document-settings/{document_type}",
    dependencies=[Depends(require_token)],
)
def update_local_document_settings(
    document_type: str,
    payload: DriveDocumentSettingsPayload,
):
    return update_document_settings(document_type, payload)


@router.post("/watch/folders", dependencies=[Depends(require_token)])
def add_watch_folder(payload: WatchedFolderPayload):
    try:
        folders = add_watched_folder(Path(payload.path), recursive=payload.recursive)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    reloaded = reload_current_runtime_watchers()
    return {
        "folders": [str(path) for path in folders],
        "items": load_watched_folder_records(),
        "watchers_reloaded": reloaded,
    }


@router.patch("/watch/folders", dependencies=[Depends(require_token)])
def update_watch_folder(payload: WatchedFolderStatusPayload):
    try:
        if (
            payload.recursive is not None
            and watch_target_includes_internal_inbox(
                Path(payload.path),
                recursive=payload.recursive,
            )
        ):
            raise ValueError("The internal inbox is not monitored; choose another folder")
        folders = (
            set_watched_folder_status(Path(payload.path), payload.status)
            if payload.status
            else load_watched_folders()
        )
        if payload.status and payload.status not in {"enabled", "paused"}:
            raise ValueError("Folder status must be enabled or paused")
        if payload.recursive is not None:
            with get_connection() as conn:
                cursor = conn.execute(
                    "UPDATE watched_folders SET recursive=? WHERE path=? AND status!='removed'",
                    (int(payload.recursive), str(Path(payload.path).resolve())),
                )
                if cursor.rowcount == 0:
                    raise ValueError(f"Folder is not approved: {payload.path}")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    reloaded = reload_current_runtime_watchers()
    return {"folders": [str(path) for path in folders], "items": load_watched_folder_records(), "watchers_reloaded": reloaded}


@router.delete("/watch/folders", dependencies=[Depends(require_token)])
def remove_watch_folder(payload: WatchedFolderPayload):
    folders = remove_watched_folder(Path(payload.path))
    if not folders:
        folders = load_watched_folders()
    reloaded = reload_current_runtime_watchers()
    return {"folders": [str(path) for path in effective_watch_folders()], "items": load_watched_folder_records(), "watchers_reloaded": reloaded}
