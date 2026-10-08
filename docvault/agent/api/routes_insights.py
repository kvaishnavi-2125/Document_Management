from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends

from docvault.agent.core.database import get_connection, row_to_dict

from .auth import require_token

router = APIRouter(prefix="/api", tags=["insights"], dependencies=[Depends(require_token)])


@router.get("/dashboard")
def dashboard():
    with get_connection() as conn:
        documents = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
        processed = conn.execute("SELECT COUNT(*) AS c FROM documents WHERE status IN ('processed','approved','corrected')").fetchone()["c"]
        review = conn.execute("SELECT COUNT(*) AS c FROM documents WHERE status IN ('needs_review','review_recommended')").fetchone()["c"]
        expiring = conn.execute(
            """
            SELECT COUNT(*) AS c FROM documents
            WHERE expiry_date IS NOT NULL
              AND date(expiry_date) >= date('now')
              AND date(expiry_date) <= date('now', '+90 day')
            """
        ).fetchone()["c"]
        recent_documents = [
            row_to_dict(row)
            for row in conn.execute(
                "SELECT * FROM documents ORDER BY COALESCE(processed_at, modified_at, created_at) DESC LIMIT 8"
            ).fetchall()
        ]
        recent_activity = [
            row_to_dict(row)
            for row in conn.execute("SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT 8").fetchall()
        ]
    return {
        "documents": documents,
        "processed": processed,
        "review": review,
        "expiring_soon": expiring,
        "recent_documents": recent_documents,
        "recent_activity": recent_activity,
    }


@router.get("/categories")
def categories():
    with get_connection() as conn:
        by_type = [
            {"name": row["document_type"] or "other", "count": row["c"]}
            for row in conn.execute(
                "SELECT COALESCE(document_type, 'other') AS document_type, COUNT(*) AS c FROM documents GROUP BY document_type ORDER BY c DESC"
            ).fetchall()
        ]
        by_tag = [
            {"name": row["name"], "count": row["c"]}
            for row in conn.execute(
                """
                SELECT t.name, COUNT(*) AS c
                FROM tags t
                JOIN document_tags dt ON dt.tag_id=t.id
                GROUP BY t.name
                ORDER BY c DESC
                """
            ).fetchall()
        ]
    return {"document_types": by_type, "tags": by_tag}


@router.get("/activity")
def activity(limit: int = 100):
    safe_limit = min(max(limit, 1), 500)
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT a.*, d.current_filename
            FROM audit_log a
            LEFT JOIN documents d ON d.id=a.document_id
            ORDER BY a.timestamp DESC
            LIMIT ?
            """,
            (safe_limit,),
        ).fetchall()
    return {"items": [row_to_dict(row) for row in rows]}


@router.get("/expiry")
def expiry():
    today = date.today()
    buckets = {
        "expired": 0,
        "critical_7_days": 0,
        "upcoming_30_days": 0,
        "upcoming_90_days": 0,
    }
    docs = []
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, current_filename, document_type, expiry_date, decision, status
            FROM documents
            WHERE expiry_date IS NOT NULL
            ORDER BY date(expiry_date) ASC
            """
        ).fetchall()
    for row in rows:
        item = row_to_dict(row) or {}
        expiry_value = item.get("expiry_date")
        try:
            expiry_date = datetime.strptime(str(expiry_value), "%Y-%m-%d").date()
        except ValueError:
            docs.append({**item, "bucket": "unknown"})
            continue
        days = (expiry_date - today).days
        if days < 0:
            bucket = "expired"
        elif days <= 7:
            bucket = "critical_7_days"
        elif days <= 30:
            bucket = "upcoming_30_days"
        elif days <= 90:
            bucket = "upcoming_90_days"
        else:
            bucket = "later"
        if bucket in buckets:
            buckets[bucket] += 1
        docs.append({**item, "days_remaining": days, "bucket": bucket})
    return {"buckets": buckets, "documents": docs}
