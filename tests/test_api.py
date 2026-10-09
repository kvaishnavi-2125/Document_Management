from io import BytesIO

import fitz
from PIL import Image
from fastapi.testclient import TestClient

from docvault.agent.api import routes_documents
from docvault.agent.api.main import app
from docvault.agent.core.database import get_connection
from docvault.agent.core.watched_folders import add_watched_folder, remove_watched_folder


def test_api_health_and_auth():
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"X-API-Token": "dev-local-token"}).status_code == 200


def test_api_search_and_review():
    client = TestClient(app)
    headers = {"X-API-Token": "dev-local-token"}
    assert client.get("/api/search?q=passport", headers=headers).status_code == 200
    assert client.get("/api/review", headers=headers).status_code == 200
    assert client.get("/api/reminders", headers=headers).status_code == 200
    assert client.get("/api/export/documents.csv", headers=headers).status_code == 200


def test_document_preview_renders_uploaded_image_and_pdf():
    client = TestClient(app)
    headers = {"X-API-Token": "dev-local-token"}

    image = BytesIO()
    Image.new("RGB", (120, 80), color="white").save(image, format="PNG")
    image_response = client.post(
        "/api/documents/preview",
        headers=headers,
        files={"file": ("sample.png", image.getvalue(), "image/png")},
    )
    assert image_response.status_code == 200
    assert image_response.headers["content-type"] == "image/png"
    assert Image.open(BytesIO(image_response.content)).size == (120, 80)

    pdf = fitz.open()
    pdf.new_page(width=120, height=80)
    pdf_response = client.post(
        "/api/documents/preview",
        headers=headers,
        files={"file": ("sample.pdf", pdf.tobytes(), "application/pdf")},
    )
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "image/png"
    assert Image.open(BytesIO(pdf_response.content)).width > 120


def test_document_preview_renders_text_formats():
    client = TestClient(app)
    headers = {"X-API-Token": "dev-local-token"}
    response = client.post(
        "/api/documents/preview",
        headers=headers,
        files={"file": ("notes.html", b"<h1>Travel</h1><p>Hotel booking</p>", "text/html")},
    )

    assert response.status_code == 200
    assert Image.open(BytesIO(response.content)).size == (1000, 1400)


def test_upload_classification_is_a_dry_run(monkeypatch):
    observed = {}

    def preview(path):
        observed["path"] = path
        assert path.is_file()
        assert path.read_text(encoding="utf-8") == "Travel booking"
        return {
            "document_type": "travel",
            "confidence": 0.91,
            "decision": "GREEN",
            "proposed_filename": "Travel_booking.txt",
            "proposed_folder": str(path.parent / "Travel"),
            "size": {"size_class": "UNKNOWN"},
            "evidence": [{"source": "keywords"}],
        }

    monkeypatch.setattr(routes_documents, "preview_organization", preview)
    with get_connection() as conn:
        before = conn.execute("SELECT COUNT(*) AS count FROM documents").fetchone()["count"]

    response = TestClient(app).post(
        "/api/documents/classify",
        headers={"X-API-Token": "dev-local-token"},
        files={"file": ("travel.txt", b"Travel booking", "text/plain")},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["document_type"] == "travel"
    assert result["proposed_filename"] == "Travel_booking.txt"
    assert result["proposed_folder"] == "Travel"
    assert "Travel" in result["available_folders"]
    assert result["duplicate"] is None
    assert not observed["path"].exists()
    with get_connection() as conn:
        after = conn.execute("SELECT COUNT(*) AS count FROM documents").fetchone()["count"]
    assert after == before


def test_upload_passes_confirmed_filename_and_destination(monkeypatch, tmp_path):
    source = tmp_path / "incoming.txt"
    source.write_text("Travel booking", encoding="utf-8")
    observed = {}

    async def store_upload(file, *, max_bytes=None, suppress_watcher=False):
        await file.close()
        return source

    def process_document(path, file_hash, **overrides):
        observed["path"] = path
        observed["overrides"] = overrides
        return 47

    monkeypatch.setattr(routes_documents, "_store_upload", store_upload)
    monkeypatch.setattr(routes_documents, "process_document", process_document)

    response = TestClient(app).post(
        "/api/documents/upload",
        headers={"X-API-Token": "dev-local-token"},
        data={
            "filename": "My_Travel.txt",
            "document_type": "travel",
            "human_confirmed": "true",
            "destination_path": str(tmp_path),
        },
        files={"file": ("incoming.txt", b"Travel booking", "text/plain")},
    )

    assert response.status_code == 200
    assert response.json()["document_id"] == 47
    assert observed["path"] == source
    assert observed["overrides"] == {
        "filename_override": "My_Travel.txt",
        "document_type_override": "travel",
        "human_confirmed": True,
        "destination_path_override": tmp_path,
    }


def test_organization_dry_run_does_not_change_source_or_database(tmp_path):
    folder = tmp_path / "approved"
    folder.mkdir()
    source = folder / "travel.txt"
    source.write_text("Travel itinerary and hotel booking confirmation", encoding="utf-8")
    add_watched_folder(folder)
    try:
        with get_connection() as conn:
            before = conn.execute("SELECT COUNT(*) AS count FROM documents").fetchone()["count"]
        response = TestClient(app).post(
            "/api/organize/dry-run",
            headers={"X-API-Token": "dev-local-token"},
            json={"folder": str(folder)},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["dry_run"] is True
        assert result["count"] == 1
        assert result["plans"][0]["proposed_filename"].endswith(".txt")
        assert source.read_text(encoding="utf-8") == "Travel itinerary and hotel booking confirmation"
        with get_connection() as conn:
            after = conn.execute("SELECT COUNT(*) AS count FROM documents").fetchone()["count"]
        assert after == before
    finally:
        remove_watched_folder(folder)


def test_merge_pdf_combines_pdf_and_image_documents(tmp_path):
    pdf_path = tmp_path / "source.pdf"
    pdf = fitz.open()
    pdf.new_page(width=120, height=80)
    pdf.save(pdf_path)
    pdf.close()

    image_path = tmp_path / "source.png"
    Image.new("RGB", (80, 120), color="white").save(image_path)
    with get_connection() as conn:
        ids = []
        for path in (pdf_path, image_path):
            cursor = conn.execute(
                """
                INSERT INTO documents(
                    original_filename,current_filename,original_path,current_path,sha256,status
                ) VALUES (?,?,?,?,?,?)
                """,
                (path.name, path.name, str(path), str(path), path.name, "processed"),
            )
            ids.append(cursor.lastrowid)
    try:
        response = TestClient(app).post(
            "/api/documents/merge-pdf",
            headers={"X-API-Token": "dev-local-token"},
            json={"ids": ids},
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        with fitz.open(stream=response.content, filetype="pdf") as merged:
            assert merged.page_count == 2
    finally:
        with get_connection() as conn:
            conn.executemany("DELETE FROM documents WHERE id=?", [(document_id,) for document_id in ids])


def test_aadhaar_source_preview_is_masked_until_audited_reveal(tmp_path):
    path = tmp_path / "identity.txt"
    path.write_text("Aadhaar number 2345 6789 0123", encoding="utf-8")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,status
            ) VALUES (?,?,?,?,?,?)
            """,
            (path.name, path.name, str(path), str(path), f"privacy-{tmp_path}", "processed"),
        )
        document_id = cursor.lastrowid
        conn.execute(
            """
            INSERT INTO fields(document_id,field_name,field_value,confidence,validated)
            VALUES (?,?,?,?,?)
            """,
            (document_id, "aadhaar_number", "234567890123", 1.0, 1),
        )
    try:
        client = TestClient(app)
        headers = {"X-API-Token": "dev-local-token"}
        detail = client.get(f"/api/documents/{document_id}", headers=headers)
        masked = client.get(f"/api/documents/{document_id}/preview", headers=headers)
        revealed = client.get(
            f"/api/documents/{document_id}/preview?reveal=true",
            headers=headers,
        )
        assert detail.json()["fields"][0]["field_value"] == "XXXX XXXX 0123"
        assert masked.status_code == revealed.status_code == 200
        assert masked.content != revealed.content
        with get_connection() as conn:
            actions = conn.execute(
                """
                SELECT COUNT(*) AS count FROM audit_log
                WHERE document_id=? AND action='sensitive_document_preview_revealed'
                """,
                (document_id,),
            ).fetchone()["count"]
        assert actions == 1
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM documents WHERE id=?", (document_id,))
