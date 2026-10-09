from __future__ import annotations

import re
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from docvault.agent.api.routes_tools import (
    ChatMessagePayload,
    _generate_local_answer,
)
from docvault.agent.core.config import get_settings
from docvault.agent.core.database import get_connection
from docvault.agent.search.search_service import search_documents

from .auth import require_token

router = APIRouter(
    prefix="/api/assistant",
    tags=["assistant"],
    dependencies=[Depends(require_token)],
)


class ChatQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    history: list[ChatMessagePayload] = Field(default_factory=list, max_length=8)


def _document_label(row) -> str:
    return f"{row['current_filename']} ({row['document_type'] or 'unclassified'})"


def _expiry_answer(question: str) -> dict[str, object]:
    today = date.today()
    normalized = question.casefold()
    is_expired = "expired" in normalized or "already expire" in normalized
    days_match = re.search(r"\b(\d{1,3})\s*days?\b", normalized)
    window_days = min(int(days_match.group(1)), 365) if days_match else 90
    start = date.min.isoformat() if is_expired else today.isoformat()
    end = (today if is_expired else today + timedelta(days=window_days)).isoformat()

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT current_filename, document_type, expiry_date
            FROM documents
            WHERE EXISTS (
                SELECT 1 FROM drive_files df
                WHERE df.document_id=documents.id
            )
              AND expiry_date IS NOT NULL
              AND date(expiry_date) BETWEEN date(?) AND date(?)
            ORDER BY date(expiry_date), current_filename
            LIMIT 21
            """,
            (start, end),
        ).fetchall()
        indexed_expiry_count = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM documents
            WHERE expiry_date IS NOT NULL
              AND EXISTS (
                  SELECT 1 FROM drive_files df
                  WHERE df.document_id=documents.id
              )
            """
        ).fetchone()["count"]

    docs = rows[:20]
    if not docs and not indexed_expiry_count:
        answer = (
            "I couldn't find any indexed expiry dates. Documents without an expiry "
            "date detected during processing won't appear in expiry results."
        )
    elif not docs:
        answer = "No documents are expired." if is_expired else f"No documents expire within {window_days} days."
    else:
        heading = "Expired documents:" if is_expired else f"Documents expiring within {window_days} days:"
        answer = heading + "\n" + "\n".join(
            f"• {_document_label(row)} — {row['expiry_date']}"
            for row in docs
        )
        if len(rows) > 20:
            answer += "\nShowing the first 20 matches."
    return {"answer": answer, "documents": [dict(row) for row in docs], "intent": "expiry"}


def _inventory_answer(question: str) -> dict[str, object]:
    normalized = question.casefold()
    tokens = [
        token
        for token in re.findall(r"[a-z0-9]+", normalized)
        if token not in {
            "which", "what", "how", "many", "are", "is", "there", "my", "the", "all",
            "show", "list", "find", "document", "documents", "doc", "docs",
            "have", "has", "i", "me", "do", "in", "any", "vault", "drive", "library",
            "folder", "please", "available", "stored", "saved", "google", "on",
        }
    ]
    is_count = any(word in normalized for word in ("how many", "count", "number of"))
    clauses = [
        "(lower(current_filename) LIKE ? ESCAPE '\\' OR "
        "lower(replace(coalesce(document_type, ''), '_', ' ')) LIKE ? ESCAPE '\\')"
        for _ in tokens
    ]
    token_params: list[str] = []
    for token in tokens:
        escaped = token.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        token_params.extend((f"%{escaped}%", f"%{escaped}%"))
    where = (
        "WHERE EXISTS ("
        "SELECT 1 FROM drive_files df WHERE df.document_id=documents.id"
        ")"
    )
    if clauses:
        where += " AND " + " AND ".join(clauses)
    with get_connection() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) AS count FROM documents {where}",
            token_params,
        ).fetchone()["count"]
        rows = conn.execute(
            """
            SELECT current_filename, document_type, expiry_date
            FROM documents
            """
            + where
            + """
            ORDER BY current_filename COLLATE NOCASE
            LIMIT 21
            """,
            token_params,
        ).fetchall()

    if is_count:
        if tokens:
            answer = f"I found {total} document(s) matching your query."
        else:
            answer = f"DocVault has indexed {total} document(s)."
        return {
            "answer": answer,
            "documents": [dict(row) for row in rows[:20]],
            "intent": "inventory",
        }
    if not total:
        answer = "I couldn't find documents matching that description in the DocVault library."
    else:
        answer = (
            f"DocVault has {total} indexed document(s)."
            if not tokens
            else f"I found {total} matching document(s)."
        )
        answer += "\n" + "\n".join(f"• {_document_label(row)}" for row in rows[:20])
        if total > 20:
            answer += "\nShowing the first 20 matches."
    return {"answer": answer, "documents": [dict(row) for row in rows[:20]], "intent": "inventory"}


def _is_inventory_question(question: str) -> bool:
    normalized = question.casefold()
    return (
        any(phrase in normalized for phrase in ("how many", "count", "number of"))
        or bool(
            re.search(
                r"\b(which|what)\b.*\b(documents?|docs|files?)\b",
                normalized,
            )
        )
        or bool(
            re.search(
                r"\b(list|show|find)\b.*\b(documents?|docs|files?)\b",
                normalized,
            )
        )
        or bool(
            re.search(
                r"\b(what do i have|what's in my|what is in my|do i have)\b",
                normalized,
            )
        )
    )


def _is_inventory_followup(
    question: str,
    history: list[ChatMessagePayload],
) -> bool:
    normalized = re.sub(r"[^\w\s]", "", question.casefold()).strip()
    is_name_request = bool(
        re.fullmatch(
            r"(?:name|list|show|tell me|what are)\s+(?:them|those|these|the documents|the docs|all)",
            normalized,
        )
    )
    if not is_name_request:
        return False
    previous_turns = [
        message
        for message in history
        if message.content.casefold().strip() != question.casefold().strip()
    ]
    return any(
        message.role == "user" and _is_inventory_question(message.content)
        or message.role == "assistant"
        and re.search(r"\bindexed \d+ document", message.content.casefold())
        for message in previous_turns
    )


def _natural_language_answer(
    question: str,
    history: list[ChatMessagePayload],
) -> dict[str, object]:
    settings = get_settings()
    previous_questions = [
        message.content
        for message in history
        if message.role == "user"
        and message.content.casefold().strip() != question.casefold().strip()
    ][-2:]
    history_text = " ".join(previous_questions)
    stop_words = {
        "a", "an", "and", "are", "can", "could", "do", "does", "for", "from",
        "have", "i", "in", "is", "it", "me", "my", "of", "on", "please", "tell",
        "that", "the", "this", "to", "what", "which", "with", "you", "your",
    }
    terms = list(
        dict.fromkeys(
            token
            for token in re.findall(
                r"\w+", f"{history_text} {question}", flags=re.UNICODE
            )
            if token.casefold() not in stop_words and len(token) > 1
        )
    )[:20]
    sources: list[dict[str, object]] = []
    if terms:
        query = " OR ".join(f'"{term}"' for term in terms)
        results = search_documents(query, drive_only=True)["results"][:5]
        sources = [
            {
                "document_id": item["id"],
                "filename": item["current_filename"],
                "document_type": item["document_type"],
                "excerpt": item["snippet"],
            }
            for item in results
        ]

    if settings.local_assistant_enabled and settings.local_generation_enabled:
        answer = _generate_local_answer(question, sources, history)
        mode = "local_ollama_drive_rag"
    elif sources:
        source_lines = []
        for source in sources:
            line = (
                f"• {source['filename']} "
                f"({source['document_type'] or 'unclassified'})"
            )
            if source["excerpt"]:
                line += f"\n  “{source['excerpt']}”"
            source_lines.append(line)
        summary = "document" if len(sources) == 1 else "documents"
        answer = (
            f"I found {len(sources)} relevant {summary} in your connected Drive. "
            "Here’s what I can tell from the files indexed on this computer:\n"
            + "\n".join(source_lines)
        )
        mode = "local_drive_retrieval"
    else:
        answer = (
            "I couldn't find a matching document or answer in the Drive files "
            "indexed on this computer. Try asking with a document name, type, or "
            "a few words that appear in its text."
        )
        mode = "local_drive_retrieval"
    return {
        "answer": answer,
        "documents": sources,
        "intent": "conversation",
        "mode": mode,
    }


@router.post("/chat")
def chat(payload: ChatQuestion):
    question = payload.question.strip()
    if not question:
        raise HTTPException(422, "Enter a question for DocVault.")
    normalized = question.casefold()
    if normalized in {"hi", "hello", "hey", "good morning", "good afternoon", "good evening"}:
        return {
            "answer": "Hi! I can help with questions about your Drive documents, their contents, and expiry dates. What would you like to know?",
            "documents": [],
            "intent": "greeting",
        }
    if any(word in normalized for word in ("expir", "valid until", "valid till", "expire")):
        return _expiry_answer(question)
    if _is_inventory_followup(question, payload.history):
        return _inventory_answer("list all documents")
    if _is_inventory_question(question):
        return _inventory_answer(question)
    return _natural_language_answer(question, payload.history)
