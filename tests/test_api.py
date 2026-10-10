from datetime import date, timedelta
from contextlib import nullcontext
from io import BytesIO
from types import SimpleNamespace

import fitz
from PIL import Image
from fastapi.testclient import TestClient

from docvault.agent.api import routes_documents
from docvault.agent.api import routes_drive
from docvault.agent.api import routes_email
from docvault.agent.api import routes_assistant
from docvault.agent.api.main import app
from docvault.agent.core.database import get_connection
from docvault.agent.core.watched_folders import add_watched_folder, remove_watched_folder


def test_api_health_and_auth():
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"X-API-Token": "dev-local-token"}).status_code == 200


def test_chrome_extension_api_preflight_is_limited_to_extension_origins():
    client = TestClient(app)
    response = client.options(
        "/api/drive/status",
        headers={
            "Origin": "chrome-extension://abcdefghijklmnopabcdefghijklmnop",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-api-token",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == (
        "chrome-extension://abcdefghijklmnopabcdefghijklmnop"
    )

    rejected = client.options(
        "/api/drive/status",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-api-token",
        },
    )
    assert "access-control-allow-origin" not in rejected.headers


def test_chrome_extension_preflight_allows_authenticated_put():
    response = TestClient(app).options(
        "/api/documents/1/tags",
        headers={
            "Origin": "chrome-extension://abcdefghijklmnopabcdefghijklmnop",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "x-api-token,content-type",
        },
    )
    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]


def test_drive_progress_endpoint_returns_source_progress(monkeypatch):
    expected = [
        {
            "folder_id": "folder-123",
            "sync_status": "completed_with_errors",
            "last_error": "1 file(s) failed during sync",
            "recent_files": [
                {
                    "name": "scan.pdf",
                    "status": "failed",
                    "last_error": "Unsupported Drive file type: scan.pdf",
                }
            ],
        }
    ]
    monkeypatch.setattr(routes_drive, "list_drive_sources", lambda: expected)

    response = TestClient(app).get(
        "/api/drive/progress",
        headers={"X-API-Token": "dev-local-token"},
    )

    assert response.status_code == 200
    assert response.json() == {"sources": expected}


def test_drive_categories_endpoint_groups_document_types():
    response = TestClient(app).get(
        "/api/drive/categories",
        headers={"X-API-Token": "dev-local-token"},
    )

    assert response.status_code == 200
    categories = response.json()["categories"]
    education = next(category for category in categories if category["name"] == "Education")
    assert "degree_certificate" in education["document_types"]
    assert "ssc_marksheet" in education["document_types"]


def test_drive_custom_category_endpoint_persists_user_category(monkeypatch):
    monkeypatch.setattr(routes_drive, "add_custom_category", lambda name: name.strip())
    monkeypatch.setattr(
        routes_drive,
        "list_document_categories",
        lambda: [{"name": "Certificates", "document_types": []}],
    )

    response = TestClient(app).post(
        "/api/drive/categories",
        headers={"X-API-Token": "dev-local-token"},
        json={"name": "Certificates"},
    )

    assert response.status_code == 200
    assert response.json()["categories"][0]["name"] == "Certificates"


def test_drive_document_preferences_save_custom_keywords_and_template():
    client = TestClient(app)
    headers = {"X-API-Token": "dev-local-token"}
    with get_connection() as conn:
        previous = conn.execute(
            "SELECT filename_template,keywords_json FROM document_customizations WHERE document_type='insurance'"
        ).fetchone()
    response = client.put(
        "/api/drive/document-settings/insurance",
        headers=headers,
        json={
            "filename_template": "Insurance_{holder_name}_{expiry_date}",
            "keywords": ["  special coverage  ", "SPECIAL COVERAGE"],
        },
    )
    assert response.status_code == 200
    assert response.json()["custom_keywords"] == ["special coverage"]
    try:
        invalid = client.put(
            "/api/drive/document-settings/insurance",
            headers=headers,
            json={"filename_template": "../unsafe"},
        )
        assert invalid.status_code == 400
    finally:
        with get_connection() as conn:
            if previous:
                conn.execute(
                    """
                    UPDATE document_customizations
                    SET filename_template=?,keywords_json=?
                    WHERE document_type='insurance'
                    """,
                    (previous["filename_template"], previous["keywords_json"]),
                )
            else:
                conn.execute(
                    "DELETE FROM document_customizations WHERE document_type='insurance'"
                )


def test_document_tags_are_editable_and_searchable_many_to_many(tmp_path):
    path = tmp_path / "tagged.pdf"
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,status
            ) VALUES (?,?,?,?,?,?)
            """,
            (path.name, path.name, str(path), str(path), f"tagged-{tmp_path}", "processed"),
        )
        document_id = cursor.lastrowid
    headers = {"X-API-Token": "dev-local-token"}
    try:
        client = TestClient(app)
        response = client.put(
            f"/api/documents/{document_id}/tags",
            headers=headers,
            json={"tags": ["Education", " certificate ", "education"]},
        )
        assert response.status_code == 200
        assert response.json()["tags"] == ["Education", "certificate"]
        details = client.get(
            f"/api/documents/{document_id}",
            headers=headers,
        )
        assert details.status_code == 200
        assert details.json()["tags"] == ["certificate", "Education"]
        search = client.get("/api/search", headers=headers, params={"tag": "Education"})
        assert any(item["id"] == document_id for item in search.json()["results"])
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM documents WHERE id=?", (document_id,))


def test_api_search_and_review():
    client = TestClient(app)
    headers = {"X-API-Token": "dev-local-token"}
    assert client.get("/api/search?q=passport", headers=headers).status_code == 200
    assert client.get("/api/review", headers=headers).status_code == 200
    assert client.get("/api/reminders", headers=headers).status_code == 200
    assert client.get("/api/export/documents.csv", headers=headers).status_code == 200


def test_email_send_materializes_and_attaches_drive_document(monkeypatch, tmp_path):
    path = tmp_path / "drive-document.txt"
    path.write_text("Drive document contents", encoding="utf-8")
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,status
            ) VALUES (?,?,?,?,?,'processed')
            """,
            (path.name, path.name, str(path), str(path), f"email-send-{tmp_path}"),
        )
        document_id = cursor.lastrowid
    sent = {}
    monkeypatch.setattr(
        routes_email,
        "materialize_drive_document",
        lambda _document_id: nullcontext(path),
    )
    monkeypatch.setattr(
        routes_email,
        "send_message",
        lambda recipient, subject, body, *, attachments: sent.update(
            recipient=recipient,
            subject=subject,
            body=body,
            attachments=attachments,
        ),
    )
    try:
        response = TestClient(app).post(
            f"/api/email/send/{document_id}",
            headers={"X-API-Token": "dev-local-token"},
            json={
                "recipient": "person@example.test",
                "subject": "Requested file",
                "body": "Here it is",
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "sent"
        assert sent == {
            "recipient": "person@example.test",
            "subject": "Requested file",
            "body": "Here it is",
            "attachments": [(path.name, b"Drive document contents")],
        }
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM documents WHERE id=?", (document_id,))


def test_email_settings_endpoint_validates_required_fields_and_saves(monkeypatch):
    configured = {}
    monkeypatch.setattr(
        routes_email,
        "configure_email",
        lambda settings: configured.update(settings) or {"configured": True},
    )
    previous_override = app.dependency_overrides.get(routes_email.require_token)
    app.dependency_overrides[routes_email.require_token] = lambda: None
    client = TestClient(app)
    try:
        invalid = client.put(
            "/api/email/config",
            json={"smtp_host": "", "sender": ""},
        )
        assert invalid.status_code == 422
        assert configured == {}

        response = client.put(
            "/api/email/config",
            json={
                "smtp_host": "smtp.example.test",
                "smtp_port": 587,
                "smtp_username": "sender@example.test",
                "smtp_password": "test-password",
                "sender": "sender@example.test",
                "starttls": True,
                "imap_host": "",
                "imap_port": 993,
                "imap_username": "",
                "imap_password": "",
                "digest_recipient": "",
            },
        )
        assert response.status_code == 200
        assert response.json() == {"configured": True}
        assert configured["smtp_host"] == "smtp.example.test"
        assert configured["sender"] == "sender@example.test"
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(routes_email.require_token, None)
        else:
            app.dependency_overrides[routes_email.require_token] = previous_override


def test_assistant_lists_and_counts_indexed_documents(tmp_path):
    headers = {"X-API-Token": "dev-local-token"}
    paths = [
        tmp_path / "income_certificate_scan.pdf",
        tmp_path / "passport_scan.pdf",
    ]
    ids = []
    with get_connection() as conn:
        expected_drive_count = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM documents
            WHERE EXISTS (
                SELECT 1 FROM drive_files df
                WHERE df.document_id=documents.id
            )
            """
        ).fetchone()["count"] + 1
        for index, path in enumerate(paths):
            cursor = conn.execute(
                """
                INSERT INTO documents(
                    original_filename,current_filename,original_path,current_path,sha256,
                    document_type,status
                ) VALUES (?,?,?,?,?,?,?)
                """,
                (
                    path.name,
                    path.name,
                    str(path),
                    str(path),
                    f"assistant-{tmp_path}-{index}",
                    "income_certificate" if index == 0 else "passport",
                    "processed",
                ),
            )
            ids.append(cursor.lastrowid)
        conn.execute(
            """
            INSERT INTO drive_files(drive_file_id,document_id,name,status)
            VALUES (?,?,?,'processed')
            """,
            (f"assistant-drive-{tmp_path}", ids[0], paths[0].name),
        )
    try:
        client = TestClient(app)
        matching = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"question": "Which income certificate docs are there?"},
        )
        count = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"question": "How many documents do I have?"},
        )
        followup = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={
                "question": "name them",
                "history": [
                    {"role": "user", "content": "How many documents do I have?"},
                    {
                        "role": "assistant",
                        "content": count.json()["answer"],
                    },
                ],
            },
        )
        local_only = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"question": f"Do I have a {paths[1].stem} document?"},
        )
        assert matching.status_code == count.status_code == followup.status_code == 200
        assert paths[0].name in {
            item["current_filename"] for item in matching.json()["documents"]
        }
        assert count.json()["answer"] == f"DocVault has indexed {expected_drive_count} document(s)."
        followup_names = {
            item["current_filename"] for item in followup.json()["documents"]
        }
        assert paths[0].name in followup_names
        assert paths[1].name not in followup_names
        assert paths[0].name in followup.json()["answer"]
        assert all(
            item["current_filename"] != paths[1].name
            for item in local_only.json()["documents"]
        )
    finally:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM drive_files WHERE drive_file_id=?",
                (f"assistant-drive-{tmp_path}",),
            )
            conn.executemany("DELETE FROM documents WHERE id=?", [(document_id,) for document_id in ids])


def test_assistant_answers_natural_language_from_drive_context(monkeypatch):
    observed = {}
    monkeypatch.setattr(
        routes_assistant,
        "get_settings",
        lambda: SimpleNamespace(
            local_assistant_enabled=True,
            local_generation_enabled=True,
        ),
    )
    monkeypatch.setattr(
        routes_assistant,
        "search_documents",
        lambda query, *, drive_only: observed.update(
            query=query,
            drive_only=drive_only,
        )
        or {
            "results": [
                {
                    "id": 12,
                    "current_filename": "income-certificate.pdf",
                    "document_type": "income_certificate",
                    "snippet": "Issued to the applicant",
                }
            ]
        },
    )
    monkeypatch.setattr(
        routes_assistant,
        "_generate_local_answer",
        lambda question, sources, history: observed.update(
            question=question,
            sources=sources,
            history=history,
        )
        or "Your income certificate is issued to the applicant [12].",
    )

    response = TestClient(app).post(
        "/api/assistant/chat",
        headers={"X-API-Token": "dev-local-token"},
        json={
            "question": "Can you explain what this certificate is for?",
            "history": [{"role": "user", "content": "Tell me about my income certificate"}],
        },
    )

    assert response.status_code == 200
    assert response.json()["intent"] == "conversation"
    assert response.json()["mode"] == "local_ollama_drive_rag"
    assert "income certificate" in response.json()["answer"]
    assert observed["drive_only"] is True
    assert "income" in observed["query"]
    assert observed["history"][0].content == "Tell me about my income certificate"


def test_assistant_uses_local_drive_excerpts_without_model(monkeypatch):
    monkeypatch.setattr(
        routes_assistant,
        "get_settings",
        lambda: SimpleNamespace(
            local_assistant_enabled=False,
            local_generation_enabled=False,
        ),
    )
    monkeypatch.setattr(
        routes_assistant,
        "search_documents",
        lambda query, *, drive_only: {
            "results": [
                {
                    "id": 12,
                    "current_filename": "income-certificate.pdf",
                    "document_type": "income_certificate",
                    "snippet": "Issued to the applicant for income verification",
                }
            ]
        },
    )

    response = TestClient(app).post(
        "/api/assistant/chat",
        headers={"X-API-Token": "dev-local-token"},
        json={"question": "What does my income certificate say?"},
    )

    assert response.status_code == 200
    assert response.json()["mode"] == "local_drive_retrieval"
    assert "income-certificate.pdf" in response.json()["answer"]
    assert "income verification" in response.json()["answer"]
    assert "Ollama" not in response.json()["answer"]


def test_assistant_reports_documents_expiring_in_requested_window(tmp_path):
    expiry_date = (date.today() + timedelta(days=5)).isoformat()
    path = tmp_path / "policy.pdf"
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,expiry_date,status
            ) VALUES (?,?,?,?,?,?,?,?)
            """,
            (
                path.name,
                path.name,
                str(path),
                str(path),
                f"assistant-expiry-{tmp_path}",
                "insurance",
                expiry_date,
                "processed",
            ),
        )
        document_id = cursor.lastrowid
        conn.execute(
            """
            INSERT INTO drive_files(drive_file_id,document_id,name,status)
            VALUES (?,?,?,'processed')
            """,
            (f"assistant-expiry-drive-{tmp_path}", document_id, path.name),
        )
        local_path = tmp_path / "local-only-policy.pdf"
        local_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,expiry_date,status
            ) VALUES (?,?,?,?,?,?,?,'processed')
            """,
            (
                local_path.name,
                local_path.name,
                str(local_path),
                str(local_path),
                f"assistant-expiry-local-{tmp_path}",
                "insurance",
                expiry_date,
            ),
        ).lastrowid
    try:
        response = TestClient(app).post(
            "/api/assistant/chat",
            headers={"X-API-Token": "dev-local-token"},
            json={"question": "Which documents expire in 7 days?"},
        )
        assert response.status_code == 200
        assert response.json()["intent"] == "expiry"
        assert response.json()["documents"][0]["current_filename"] == path.name
        assert all(
            item["current_filename"] != local_path.name
            for item in response.json()["documents"]
        )
        assert expiry_date in response.json()["answer"]
    finally:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM drive_files WHERE drive_file_id=?",
                (f"assistant-expiry-drive-{tmp_path}",),
            )
            conn.executemany(
                "DELETE FROM documents WHERE id=?",
                [(document_id,), (local_id,)],
            )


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
        download = TestClient(app).get(
            "/api/tools/merge-pdf",
            headers={"X-API-Token": "dev-local-token"},
            params=[("ids", str(document_id)) for document_id in ids],
        )
        assert download.status_code == 200, download.text
        with fitz.open(stream=download.content, filetype="pdf") as merged:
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
