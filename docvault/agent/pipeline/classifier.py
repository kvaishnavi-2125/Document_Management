from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from docvault.agent.core.config import get_doc_types


@dataclass
class ClassificationResult:
    document_type: str
    confidence: float
    evidence: list[str]
    alternatives: list[dict[str, Any]]


def classify(text: str, extracted_fields: dict[str, Any] | None = None, size_info: dict[str, Any] | None = None) -> ClassificationResult:
    doc_types = get_doc_types()
    lowered = text.lower()
    fields = extracted_fields or {}
    size_class = (size_info or {}).get("size_class")
    scored: list[tuple[str, float, list[str]]] = []
    for doc_type, rules in doc_types.items():
        if doc_type == "other":
            continue
        score = 0.0
        evidence: list[str] = []
        keywords = rules.get("keywords", [])
        if keywords:
            hits = [kw for kw in keywords if kw.lower() in lowered]
            keyword_score = min(0.35, 0.08 * len(hits))
            score += keyword_score
            evidence.extend([f"keyword:{kw}" for kw in hits[:5]])
        regexes = rules.get("regex", {}) or {}
        for field, pattern in regexes.items():
            if re.search(pattern, text, re.I):
                score += 0.18
                evidence.append(f"regex:{field}")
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
        if size_class and size_class in size_weights:
            score += float(size_weights[size_class])
            evidence.append(f"size:{size_class}")
        scored.append((doc_type, min(score, 0.99), evidence))
    scored.sort(key=lambda item: item[1], reverse=True)
    if not scored or scored[0][1] < 0.15:
        return ClassificationResult("other", 0.20, ["fallback:low evidence"], [])
    best = scored[0]
    alternatives = [{"type": doc_type, "confidence": round(score, 3)} for doc_type, score, _ in scored[1:6] if score > 0]
    return ClassificationResult(best[0], round(best[1], 3), best[2], alternatives)
