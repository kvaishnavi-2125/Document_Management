from __future__ import annotations

from typing import Any

from docvault.agent.core.database import get_connection, row_to_dict
from docvault.agent.core.privacy import mask_sensitive_document_payload


def refresh_fts(conn, document_id: int) -> None:
    document = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
    if not document:
        return
    tags = ", ".join(row["name"] for row in conn.execute(
        "SELECT t.name FROM tags t JOIN document_tags dt ON dt.tag_id=t.id WHERE dt.document_id=?", (document_id,)
    ))
    ocr = "\n".join(row["text"] for row in conn.execute("SELECT text FROM ocr_text WHERE document_id=?", (document_id,)))
    fields = "\n".join(f"{row['field_name']}: {row['field_value']}" for row in conn.execute("SELECT field_name,field_value FROM fields WHERE document_id=?", (document_id,)))
    conn.execute("DELETE FROM documents_fts WHERE rowid=?", (document_id,))
    conn.execute(
        "INSERT INTO documents_fts(rowid,current_filename,document_type,tags,ocr_text,fields) VALUES (?,?,?,?,?,?)",
        (document_id, document["current_filename"], document["document_type"], tags, ocr, fields),
    )


def search_documents(
    query: str = "",
    *,
    document_type: str | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    size: str | None = None,
    decision: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if query:
        clauses.append("d.id IN (SELECT rowid FROM documents_fts WHERE documents_fts MATCH ?)")
        params.append(query)
    if document_type:
        clauses.append("d.document_type=?")
        params.append(document_type)
    if decision:
        clauses.append("d.decision=?")
        params.append(decision.upper())
    if status:
        clauses.append("d.status=?")
        params.append(status)
    if size:
        clauses.append("d.size_class=?")
        params.append(size)
    if date_from:
        clauses.append("date(d.created_at)>=date(?)")
        params.append(date_from)
    if date_to:
        clauses.append("date(d.created_at)<=date(?)")
        params.append(date_to)
    if tag:
        clauses.append("EXISTS (SELECT 1 FROM document_tags dt JOIN tags t ON t.id=dt.tag_id WHERE dt.document_id=d.id AND t.name=?)")
        params.append(tag)
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    sql = f"SELECT d.* FROM documents d {where} ORDER BY d.modified_at DESC LIMIT 100"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        results = []
        for row in rows:
            item = row_to_dict(row) or {}
            item["tags"] = [r["name"] for r in conn.execute(
                "SELECT t.name FROM tags t JOIN document_tags dt ON dt.tag_id=t.id WHERE dt.document_id=?", (row["id"],)
            )]
            snippet = conn.execute("SELECT text FROM ocr_text WHERE document_id=? LIMIT 1", (row["id"],)).fetchone()
            item["snippet"] = (snippet["text"][:240] if snippet else "")
            results.append(mask_sensitive_document_payload(item))
    return {"results": results, "total": len(results), "query": query}
