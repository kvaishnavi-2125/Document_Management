from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from docvault.agent.search.search_service import search_documents

from .auth import require_token

router = APIRouter(prefix="/api", tags=["search"], dependencies=[Depends(require_token)])


@router.get("/search")
def search(
    q: str = "",
    type: str | None = Query(default=None),  # noqa: A002 - API filter name
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    size: str | None = None,
    decision: str | None = None,
    status: str | None = None,
):
    return search_documents(q, document_type=type, tag=tag, date_from=date_from, date_to=date_to, size=size, decision=decision, status=status)
