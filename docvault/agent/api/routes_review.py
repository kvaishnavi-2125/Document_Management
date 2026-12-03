from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from docvault.agent.review.review_service import (
    DocumentNotAwaitingReviewError,
    approve_document,
    correct_document,
    get_review_item,
    list_review_items,
)

from .auth import require_token

router = APIRouter(prefix="/api/review", tags=["review"], dependencies=[Depends(require_token)])


class CorrectionPayload(BaseModel):
    document_type: str | None = None
    fields: dict[str, Any] = {}
    filename: str | None = None
    folder: str | None = None
    destination_category: str | None = None
    tags: list[str] = []


@router.get("")
def review_items(local_only: bool = False):
    return {"items": list_review_items(local_only=local_only)}


@router.get("/{document_id}")
def review_item(document_id: int):
    try:
        return get_review_item(document_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/{document_id}/approve")
def approve(document_id: int):
    try:
        return approve_document(document_id)
    except DocumentNotAwaitingReviewError as exc:
        raise HTTPException(409, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/{document_id}/correct")
def correct(document_id: int, payload: CorrectionPayload):
    try:
        return correct_document(document_id, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
