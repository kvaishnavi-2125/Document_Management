from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any

from docvault.agent.core.config import get_doc_types, get_settings
from docvault.agent.core.database import get_connection, init_db


@dataclass
class ClassificationResult:
    document_type: str
    confidence: float
    evidence: list[str]
    alternatives: list[dict[str, Any]]


_LEARNING_SCHEMA_LOCK = Lock()
_LEARNING_SCHEMA_PATH: Path | None = None


def classify(
    text: str,
    extracted_fields: dict[str, Any] | None = None,
    size_info: dict[str, Any] | None = None,
    *,
    include_fields: bool = True,
    include_size: bool = True,
) -> ClassificationResult:
    doc_types = get_doc_types()
    lowered = text.lower()
    fields = extracted_fields or {}
    size_class = (size_info or {}).get("size_class")
    learned_keywords = _learned_keywords()
    custom_keywords = _custom_keywords()
    scored: list[tuple[str, float, list[str]]] = []
    for doc_type, rules in doc_types.items():
        if doc_type == "other":
            continue
        score = 0.0
        evidence: list[str] = []
        keywords = rules.get("keywords", [])
        if keywords:
            hits = [kw for kw in keywords if kw.lower() in lowered]
            weights = rules.get("keyword_weights", {}) or {}
            keyword_score = min(
                0.55,
                sum(float(weights.get(keyword, 0.08)) for keyword in hits),
            )
            score += keyword_score
            evidence.extend([f"keyword:{kw}" for kw in hits[:5]])
        learned_hits = [
            term for term in learned_keywords.get(doc_type, ())
            if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", lowered, re.UNICODE)
        ]
        if learned_hits:
            score += min(0.16, 0.04 * len(learned_hits))
            evidence.extend(f"learned_keyword:{term}" for term in learned_hits[:4])
        configured_terms = {
            str(keyword).casefold()
            for keyword in keywords
            if isinstance(keyword, str)
        }
        custom_hits = [
            term for term in custom_keywords.get(doc_type, ())
            if term.casefold() not in configured_terms
            and re.search(rf"(?<!\w){re.escape(term)}(?!\w)", lowered, re.UNICODE)
        ]
        if custom_hits:
            score += min(0.45, 0.18 * len(custom_hits))
            evidence.extend(f"user_keyword:{term}" for term in custom_hits[:4])
        regexes = rules.get("regex", {}) or {}
        for field, pattern in regexes.items():
            if re.search(pattern, text, re.I):
                score += 0.18
                evidence.append(f"regex:{field}")
        if include_fields:
            expected = rules.get("expected_fields", [])
            if expected:
                present = [name for name in expected if name in fields and getattr(fields[name], "value", fields[name])]
                score += min(0.25, (len(present) / max(len(expected), 1)) * 0.25)
                if present:
                    evidence.append(f"fields:{','.join(present[:6])}")
                valid = [name for name in present if bool(getattr(fields[name], "validated", False))]
                score += min(0.12, len(valid) * 0.03)
                if valid:
                    evidence.append(f"validated:{','.join(valid[:5])}")
        size_weights = rules.get("size_evidence", {}) or {}
        if include_size and size_class and size_class in size_weights:
            score += float(size_weights[size_class])
            evidence.append(f"size:{size_class}")
        scored.append((doc_type, min(score, 0.99), evidence))
    scored.sort(key=lambda item: item[1], reverse=True)
    if not scored or scored[0][1] < 0.15:
        return ClassificationResult("other", 0.20, ["fallback:low evidence"], [])
    best = scored[0]
    alternatives = [{"type": doc_type, "confidence": round(score, 3)} for doc_type, score, _ in scored[1:6] if score > 0]
    return ClassificationResult(best[0], round(best[1], 3), best[2], alternatives)


def _learned_keywords() -> dict[str, list[str]]:
    global _LEARNING_SCHEMA_PATH
    database_path = get_settings().database_path
    if _LEARNING_SCHEMA_PATH != database_path:
        with _LEARNING_SCHEMA_LOCK:
            if _LEARNING_SCHEMA_PATH != database_path:
                init_db()
                _LEARNING_SCHEMA_PATH = database_path
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT document_type,term
            FROM correction_keywords
            GROUP BY document_type,term
            HAVING COUNT(DISTINCT document_id)>=2
            """
        ).fetchall()
    result: dict[str, list[str]] = {}
    for row in rows:
        result.setdefault(row["document_type"], []).append(row["term"])
    return result


def _custom_keywords() -> dict[str, list[str]]:
    global _LEARNING_SCHEMA_PATH
    database_path = get_settings().database_path
    if _LEARNING_SCHEMA_PATH != database_path:
        with _LEARNING_SCHEMA_LOCK:
            if _LEARNING_SCHEMA_PATH != database_path:
                init_db()
                _LEARNING_SCHEMA_PATH = database_path
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT document_type,keywords_json FROM document_customizations"
        ).fetchall()
    result: dict[str, list[str]] = {}
    for row in rows:
        terms = json.loads(row["keywords_json"])
        if not isinstance(terms, list):
            raise ValueError("Stored custom document keywords are invalid")
        result[row["document_type"]] = [
            term.casefold() for term in terms if isinstance(term, str) and term
        ]
    return result
