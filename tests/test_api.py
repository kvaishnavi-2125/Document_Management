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
from docvault.agent.core.config import get_settings
from docvault.agent.core.database import get_connection
from docvault.agent.core.watched_folders import add_watched_folder, remove_watched_folder


def test_api_health_and_auth():
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"X-API-Token": "dev-local-token"}).status_code == 200


def test_local_document_clients_can_request_local_only_results(tmp_path):
    headers = {"X-API-Token": "dev-local-token"}
    local_hash = f"local-only-local-{tmp_path}"
    drive_hash = f"local-only-drive-{tmp_path}"
    with get_connection() as conn:
        local_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status
            ) VALUES (?,?,?,?,?,?,?)
            """,
            ("local.txt", "local.txt", str(tmp_path / "local.txt"),
             str(tmp_path / "local.txt"), local_hash, "passport", "needs_review"),
        ).lastrowid
        drive_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status
            ) VALUES (?,?,?,?,?,?,?)
            """,
            ("drive.txt", "drive.txt", str(tmp_path / "drive.txt"),
             str(tmp_path / "drive.txt"), drive_hash, "passport", "needs_review"),
        ).lastrowid
        drive_import_path = get_settings().data_dir / "drive_imports" / "7.jpg"
        in_flight_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status
            ) VALUES (?,?,?,?,?,?,?)
            """,
            ("7.jpg", "7.jpg", str(drive_import_path), str(drive_import_path),
             f"local-only-inflight-{tmp_path}", "passport", "processing"),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO drive_files(drive_file_id,document_id,name,status)
            VALUES (?,?,?,'processed')
            """,
            (f"local-only-drive-{tmp_path}", drive_id, "drive.txt"),
        )
        conn.execute(
            """
            INSERT INTO drive_files(drive_file_id,name,status)
            VALUES (?,'7.jpg','processing')
            """,
            (f"local-only-inflight-{tmp_path}",),
        )

    try:
        client = TestClient(app)
        documents = client.get(
            "/api/documents?local_only=true", headers=headers
        )
        reviews = client.get("/api/review?local_only=true", headers=headers)
        search = client.get("/api/search?local_only=true", headers=headers)
        categories = client.get("/api/categories?local_only=true", headers=headers)
        activity = client.get("/api/activity?local_only=true", headers=headers)
        expiry = client.get("/api/expiry?local_only=true", headers=headers)
        reminders = client.get(
            "/api/reminders?local_only=true", headers=headers
        )
        metadata = client.get(
            "/api/export/documents.csv?local_only=true", headers=headers
        )
        processing_approval = client.post(
            f"/api/review/{in_flight_id}/approve", headers=headers, json={}
        )
        assert all(
            response.status_code == 200
            for response in (
                documents,
                reviews,
                search,
                categories,
                activity,
                expiry,
                reminders,
                metadata,
            )
        )
        assert processing_approval.status_code == 409
        assert local_id in {item["id"] for item in documents.json()["documents"]}
        assert drive_id not in {item["id"] for item in documents.json()["documents"]}
        assert in_flight_id not in {
            item["id"] for item in documents.json()["documents"]
        }
        assert documents.json()["total"] >= 1
        assert local_id in {item["id"] for item in reviews.json()["items"]}
        assert drive_id not in {item["id"] for item in reviews.json()["items"]}
        assert in_flight_id not in {item["id"] for item in reviews.json()["items"]}
        assert local_id in {item["id"] for item in search.json()["results"]}
        assert drive_id not in {item["id"] for item in search.json()["results"]}
        assert in_flight_id not in {item["id"] for item in search.json()["results"]}
    finally:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM drive_files WHERE drive_file_id=?",
                (f"local-only-drive-{tmp_path}",),
            )
            conn.execute(
                "DELETE FROM drive_files WHERE drive_file_id=?",
                (f"local-only-inflight-{tmp_path}",),
            )
            conn.executemany(
                "DELETE FROM documents WHERE id=?",
                [(local_id,), (drive_id,), (in_flight_id,)],
            )


def test_document_settings_have_a_shared_local_client_route():
    response = TestClient(app).get(
        "/api/document-settings",
        headers={"X-API-Token": "dev-local-token"},
    )
    assert response.status_code == 200
    assert isinstance(response.json()["document_types"], list)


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
            "document_type": "travel_document",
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
        "folder_override": None,
        "document_type_override": "travel_document",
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


def test_assistant_local_scope_answers_inventory_and_fields(tmp_path):
    headers = {"X-API-Token": "dev-local-token"}
    with get_connection() as conn:
        doc_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status
            ) VALUES (?,?,?,?,?,?,?)
            """,
            ("pan_card.jpg", "PAN_Vaishnavi_ABCDE1234F.jpg", str(tmp_path / "pan.jpg"),
             str(tmp_path / "pan.jpg"), f"local-assistant-{tmp_path}", "pan_card", "needs_review"),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO fields(document_id, field_name, field_value, confidence, validated)
            VALUES (?, ?, ?, 0.95, 1)
            """,
            (doc_id, "pan_number", "ABCDE1234F"),
        )

    try:
        client = TestClient(app)
        # Inventory across local vault
        inv_res = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"question": "How many documents do I have?", "include_local": True},
        )
        assert inv_res.status_code == 200
        assert "DocVault has indexed" in inv_res.json()["answer"]

        # Field lookup across local vault
        field_res = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"question": "What is my PAN number?", "include_local": True},
        )
        assert field_res.status_code == 200
        assert "ABCDE1234F" in field_res.json()["answer"]

        # Review queue query
        rev_res = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"question": "Do I have documents needing review?", "include_local": True},
        )
        assert rev_res.status_code == 200
        assert "waiting for your review" in rev_res.json()["answer"]
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM fields WHERE document_id=?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))


def test_phase3_differentiating_features(tmp_path, monkeypatch):
    import hashlib
    headers = {"X-API-Token": "dev-local-token"}

    # 1. Create synthetic test document
    doc_file = tmp_path / "aadhaar_test.pdf"
    import fitz
    pdf = fitz.open()
    page = pdf.new_page(width=400, height=300)
    page.insert_text(fitz.Point(50, 50), "GOVERNMENT OF INDIA\nName: Vaishnavi Kadam\nDOB: 15/08/2001\nAadhaar: 1234 5678 9012")
    pdf.save(doc_file)
    pdf.close()

    sha256_hash = hashlib.sha256(doc_file.read_bytes()).hexdigest()

    with get_connection() as conn:
        doc_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status,classification_confidence,decision,size_class
            ) VALUES (?,?,?,?,?,?,?,?,?,?)
            """,
            ("aadhaar_test.pdf", "aadhaar_test.pdf", str(doc_file), str(doc_file),
             sha256_hash, "aadhaar_card", "processed", 0.96, "GREEN", "ID-1"),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO fields(document_id, field_name, field_value, confidence, validated)
            VALUES (?, 'name', 'Vaishnavi Kadam', 0.95, 1),
                   (?, 'dob', '15/08/2001', 0.95, 1),
                   (?, 'aadhaar_number', '1234 5678 9012', 0.98, 1)
            """,
            (doc_id, doc_id, doc_id),
        )

        # Insert second document with minor spelling variation for consistency audit
        pan_file = tmp_path / "pan_test.pdf"
        pan_pdf = fitz.open()
        p_page = pan_pdf.new_page(width=400, height=250)
        p_page.insert_text(fitz.Point(40, 40), "INCOME TAX DEPARTMENT\nName: Vaishnavi R Kadam\nDOB: 15/08/2001\nPAN: ABCDE1234F")
        pan_pdf.save(pan_file)
        pan_pdf.close()
        pan_hash = hashlib.sha256(pan_file.read_bytes()).hexdigest()

        pan_doc_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status,classification_confidence,decision,size_class
            ) VALUES (?,?,?,?,?,?,?,?,?,?)
            """,
            ("pan_test.pdf", "pan_test.pdf", str(pan_file), str(pan_file),
             pan_hash, "pan_card", "processed", 0.98, "GREEN", "ID-1"),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO fields(document_id, field_name, field_value, confidence, validated)
            VALUES (?, 'name', 'Vaishnavi R Kadam', 0.95, 1),
                   (?, 'dob', '15/08/2001', 0.95, 1),
                   (?, 'pan_number', 'ABCDE1234F', 0.98, 1)
            """,
            (pan_doc_id, pan_doc_id, pan_doc_id),
        )

    try:
        client = TestClient(app)

        # Feature 1: Print with QR code & Verify Printed Copy
        print_res = client.post(f"/api/documents/{doc_id}/print?download=true", headers=headers)
        assert print_res.status_code == 200
        printed_pdf_bytes = print_res.content
        assert len(printed_pdf_bytes) > 0

        # Save print copy and verify it
        printed_path = tmp_path / "printed_copy.pdf"
        printed_path.write_bytes(printed_pdf_bytes)
        with open(printed_path, "rb") as f:
            verify_res = client.post(
                "/api/documents/verify-printed-copy",
                headers=headers,
                files={"file": ("printed_copy.pdf", f, "application/pdf")},
            )
        assert verify_res.status_code == 200
        verify_data = verify_res.json()
        assert verify_data["verified"] is True
        assert verify_data["document_id"] == doc_id
        assert verify_data["status"] == "verified"

        # Feature 2: Purpose-stamped masked share
        share_res = client.post(
            f"/api/documents/{doc_id}/purpose-share",
            headers=headers,
            json={"purpose": "HDFC Home Loan KYC"},
        )
        assert share_res.status_code == 200
        assert share_res.headers["content-type"] == "application/pdf"
        assert len(share_res.content) > 0

        # Feature 3: Cross-document consistency check
        audit_res = client.get("/api/insights/consistency", headers=headers)
        assert audit_res.status_code == 200
        audit_data = audit_res.json()
        assert audit_data["audited_documents"] >= 2
        # Should flag the minor spelling variation between Vaishnavi Kadam and Vaishnavi R Kadam
        assert any(
            "Name spelling variation" in d.get("field", "")
            for d in audit_data["discrepancies"]
        )

        # Feature 4: Application checklists and bundle generator
        checklists_res = client.get("/api/bundles/checklists", headers=headers)
        assert checklists_res.status_code == 200
        assert len(checklists_res.json()["checklists"]) >= 3

        check_res = client.get("/api/bundles/home_loan/check", headers=headers)
        assert check_res.status_code == 200
        bundle_info = check_res.json()
        assert bundle_info["readiness_percentage"] > 0

        export_res = client.post("/api/bundles/home_loan/export", headers=headers)
        assert export_res.status_code == 200
        assert export_res.headers["content-type"] == "application/pdf"
        assert len(export_res.content) > 0

        # Feature 5: Patent spec ¶71 unindexed folder reminder
        unindexed_res = client.get("/api/reminders/unindexed", headers=headers)
        assert unindexed_res.status_code == 200
        assert "patent_reference" in unindexed_res.json()
        assert "Patent Spec ¶71" in unindexed_res.json()["patent_reference"]

    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM fields WHERE document_id IN (?,?)", (doc_id, pan_doc_id))
            conn.execute("DELETE FROM documents WHERE id IN (?,?)", (doc_id, pan_doc_id))





def test_document_provenance_and_open_folder(tmp_path, monkeypatch):
    headers = {"X-API-Token": "dev-local-token"}
    dummy_file = tmp_path / "sample.pdf"
    dummy_file.write_bytes(b"%PDF-1.4 test")

    with get_connection() as conn:
        doc_id = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,status,classification_confidence,decision,evidence_json,
                size_class,size_width_mm,size_height_mm
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            ("sample.pdf", "sample.pdf", str(dummy_file), str(dummy_file),
             f"prov-test-{tmp_path}", "pan_card", "processed", 0.95, "GREEN",
             '["keyword: income tax", "size: 85.6x54.0mm"]', "ID-1", 85.6, 54.0),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO fields(document_id, field_name, field_value, confidence, validated)
            VALUES (?, ?, ?, 0.98, 1)
            """,
            (doc_id, "pan_number", "ABCDE1234F"),
        )

    try:
        client = TestClient(app)
        # Test provenance endpoint
        prov_res = client.get(f"/api/documents/{doc_id}/provenance", headers=headers)
        assert prov_res.status_code == 200
        data = prov_res.json()
        assert data["document_id"] == doc_id
        assert data["confidence_level"] == "High"
        assert data["confidence_percentage"] == "95%"
        assert data["physical_size"]["size_class"] == "ID-1"
        assert len(data["evidence"]) == 2
        assert data["fields"][0]["field_name"] == "pan_number"

        # Test open-folder endpoint with mocked subprocess
        import subprocess
        monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: None)
        folder_res = client.post(f"/api/documents/{doc_id}/open-folder", headers=headers)
        assert folder_res.status_code == 200
        assert folder_res.json()["status"] == "opened"
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM fields WHERE document_id=?", (doc_id,))
            conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
