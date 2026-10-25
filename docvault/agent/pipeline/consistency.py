from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from rapidfuzz import fuzz

from docvault.agent.core.database import get_connection, row_to_dict

NAME_FIELDS = {"name", "applicant_name", "full_name", "candidate_name", "holder_name"}
DOB_FIELDS = {"dob", "date_of_birth", "birth_date"}

SALUTATIONS = re.compile(r"\b(mr|mrs|ms|shri|smt|dr|kumari)\b\.?\s*", re.IGNORECASE)


def normalize_name(raw_name: str) -> str:
    cleaned = SALUTATIONS.sub("", raw_name.strip())
    cleaned = re.sub(r"[^a-zA-Z\s]", "", cleaned)
    return " ".join(cleaned.split()).casefold()


def parse_dob(raw_dob: str) -> str | None:
    text = raw_dob.strip().replace(".", "-").replace("/", "-")
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%m-%y", "%d-%b-%Y", "%d-%B-%Y", "%Y%m%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def run_consistency_audit() -> dict[str, Any]:
    with get_connection() as conn:
        doc_rows = conn.execute(
            """
            SELECT id, current_filename, document_type, status, classification_confidence
            FROM documents
            WHERE status != 'removed'
            ORDER BY id ASC
            """
        ).fetchall()

        field_rows = conn.execute(
            """
            SELECT document_id, field_name, field_value, confidence, validated
            FROM fields
            """
        ).fetchall()

    docs = {r["id"]: row_to_dict(r) for r in doc_rows}

    # Extract names and DOBs per document
    doc_identities = {}
    for f in field_rows:
        doc_id = f["document_id"]
        fname = f["field_name"].lower()
        fval = f["field_value"]
        if not fval or doc_id not in docs:
            continue

        if doc_id not in doc_identities:
            doc_identities[doc_id] = {
                "document_id": doc_id,
                "filename": docs[doc_id]["current_filename"],
                "document_type": docs[doc_id]["document_type"],
                "names": [],
                "dobs": [],
            }

        if fname in NAME_FIELDS:
            doc_identities[doc_id]["names"].append(str(fval).strip())
        elif fname in DOB_FIELDS:
            parsed = parse_dob(str(fval))
            doc_identities[doc_id]["dobs"].append({
                "raw": str(fval).strip(),
                "normalized": parsed,
            })

    documents_with_identity = [d for d in doc_identities.values() if d["names"] or d["dobs"]]

    discrepancies: list[dict[str, Any]] = []
    comparisons: list[dict[str, Any]] = []

    # Pairwise comparison
    doc_list = list(documents_with_identity)
    for i in range(len(doc_list)):
        for j in range(i + 1, len(doc_list)):
            d1 = doc_list[i]
            d2 = doc_list[j]

            # Compare names
            for n1 in d1["names"]:
                for n2 in d2["names"]:
                    norm1 = normalize_name(n1)
                    norm2 = normalize_name(n2)
                    similarity = fuzz.token_sort_ratio(norm1, norm2)
                    comp = {
                        "type": "name",
                        "doc1": {"id": d1["document_id"], "filename": d1["filename"], "value": n1},
                        "doc2": {"id": d2["document_id"], "filename": d2["filename"], "value": n2},
                        "similarity": round(similarity, 1),
                        "status": "exact" if similarity >= 98 else ("minor_variation" if similarity >= 75 else "mismatch"),
                    }
                    comparisons.append(comp)
                    if comp["status"] == "minor_variation":
                        discrepancies.append({
                            "severity": "warning",
                            "field": "Name spelling variation",
                            "details": f"'{n1}' on {d1['filename']} vs '{n2}' on {d2['filename']}",
                            "suggestion": "Check for middle names, initials, or minor spelling differences.",
                            "doc_ids": [d1["document_id"], d2["document_id"]],
                        })
                    elif comp["status"] == "mismatch":
                        discrepancies.append({
                            "severity": "error",
                            "field": "Name mismatch",
                            "details": f"'{n1}' on {d1['filename']} does not match '{n2}' on {d2['filename']}",
                            "suggestion": "Verify whether these documents belong to the same individual.",
                            "doc_ids": [d1["document_id"], d2["document_id"]],
                        })

            # Compare DOBs
            for b1 in d1["dobs"]:
                for b2 in d2["dobs"]:
                    norm_dob1 = b1["normalized"]
                    norm_dob2 = b2["normalized"]
                    if norm_dob1 and norm_dob2:
                        match = (norm_dob1 == norm_dob2)
                        comparisons.append({
                            "type": "dob",
                            "doc1": {"id": d1["document_id"], "filename": d1["filename"], "value": b1["raw"]},
                            "doc2": {"id": d2["document_id"], "filename": d2["filename"], "value": b2["raw"]},
                            "status": "exact" if match else "mismatch",
                        })
                        if not match:
                            discrepancies.append({
                                "severity": "error",
                                "field": "Date of Birth mismatch",
                                "details": f"DOB '{b1['raw']}' on {d1['filename']} vs '{b2['raw']}' on {d2['filename']}",
                                "suggestion": "Official applications may be rejected due to date of birth discrepancy. Request correction.",
                                "doc_ids": [d1["document_id"], d2["document_id"]],
                            })

    return {
        "audited_documents": len(documents_with_identity),
        "total_comparisons": len(comparisons),
        "discrepancy_count": len(discrepancies),
        "discrepancies": discrepancies,
        "comparisons": comparisons,
        "is_consistent": len(discrepancies) == 0,
    }
