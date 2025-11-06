from docvault.agent.core.database import get_connection, init_db
from docvault.agent.search.search_service import refresh_fts, search_documents


def test_search_finds_inserted_document():
    init_db()
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO documents(original_filename,current_filename,original_path,current_path,sha256,document_type,status) VALUES (?,?,?,?,?,?,?)",
            ("passport.txt", "passport.txt", "x", "x", "test_search_hash", "passport", "needs_review"),
        )
        doc_id = conn.execute(
            "SELECT id FROM documents WHERE sha256='test_search_hash'"
        ).fetchone()["id"]
        conn.execute("DELETE FROM ocr_text WHERE document_id=?", (doc_id,))
        conn.execute("INSERT INTO ocr_text(document_id,page_number,text,confidence) VALUES (?,?,?,?)", (doc_id, 1, "Riya Sharma passport sample", 0.9))
        refresh_fts(conn, doc_id)
    try:
        result = search_documents("passport")
        assert any(item["id"] == doc_id for item in result["results"])
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM documents_fts WHERE rowid=?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
