from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from docvault.agent.search.search_service import search_documents

from .auth import require_token

router = APIRouter(prefix="/api", tags=["search"], dependencies=[Depends(require_token)])
SUPPORTED_SEARCH_EXTENSIONS = {
    "pdf", "jpg", "jpeg", "png", "tif", "tiff", "docx", "html", "htm", "txt",
}


@router.get("/search")
def search(
    q: str = "",
    type: str | None = Query(default=None),  # noqa: A002 - API filter name
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    size: str | None = None,
    file_type: str | None = None,
    decision: str | None = None,
    status: str | None = None,
    drive_only: bool = False,
    local_only: bool = False,
):
    if file_type is not None:
        file_type = file_type.strip().lower().lstrip(".")
        if file_type not in SUPPORTED_SEARCH_EXTENSIONS:
            raise HTTPException(400, "Unsupported file type filter")
    return search_documents(
        q,
        document_type=type,
        tag=tag,
        date_from=date_from,
        date_to=date_to,
        size=size,
        file_type=file_type,
        decision=decision,
        status=status,
        drive_only=drive_only,
        local_only=local_only,
    )
