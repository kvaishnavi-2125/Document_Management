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


def test_search_filters_by_file_extension_and_drive_source(tmp_path):
    init_db()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status
            ) VALUES (?,?,?,?,?,?,?)
            """,
            ("drive-passport.pdf", "drive-passport.pdf", "x", "x",
             f"test-search-drive-{tmp_path}", "passport", "processed"),
        )
        doc_id = cursor.lastrowid
        source_id = conn.execute(
            "INSERT INTO drive_sources(folder_id,name) VALUES (?,?)",
            (f"test-search-folder-{tmp_path}", "Search test"),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO drive_files(drive_file_id,source_id,document_id,name,status)
            VALUES (?,?,?,?,?)
            """,
            (f"test-search-file-{tmp_path}", source_id, doc_id, "drive-passport.pdf", "processed"),
        )
        refresh_fts(conn, doc_id)
    try:
        results = search_documents(file_type="pdf", drive_only=True)["results"]
        assert any(item["id"] == doc_id for item in results)
        assert doc_id not in [
            item["id"]
            for item in search_documents(file_type="pdf", local_only=True)["results"]
        ]
        assert doc_id not in [item["id"] for item in search_documents(file_type="jpg")["results"]]
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM documents_fts WHERE rowid=?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            conn.execute("DELETE FROM drive_sources WHERE id=?", (source_id,))
