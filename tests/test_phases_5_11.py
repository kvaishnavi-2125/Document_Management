from __future__ import annotations

import asyncio
import json
import zipfile
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.datastructures import UploadFile

from docvault.agent.api import routes_documents, routes_tools
from docvault.agent.cloud import google_drive
from docvault.agent.core import config, database, watched_folders
from docvault.agent.core.protection import read_file_bytes
from docvault.agent.pipeline.evaluation import run_synthetic_evaluation
from docvault.agent import runtime


@pytest.fixture
def isolated_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "isolated.db"
    database.init_db(db_path)
    monkeypatch.setattr(watched_folders, "get_connection", lambda: database.get_connection(db_path))
    monkeypatch.setattr(routes_tools, "get_connection", lambda: database.get_connection(db_path))
    monkeypatch.setattr(google_drive, "get_connection", lambda: database.get_connection(db_path))
    return db_path


def test_watched_folder_overlap_is_rejected_and_recursion_is_stored(
    tmp_path: Path,
    isolated_database: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        watched_folders,
        "get_settings",
        lambda: SimpleNamespace(database_path=isolated_database, inbox_dir=tmp_path / "inbox"),
    )
    root = tmp_path / "approved"
    child = root / "child"
    child.mkdir(parents=True)

    watched_folders.add_watched_folder(root)
    with pytest.raises(ValueError, match="must not overlap"):
        watched_folders.add_watched_folder(child)
    with database.get_connection(isolated_database) as conn:
        conn.execute("UPDATE watched_folders SET recursive=1 WHERE path=?", (str(root),))
    assert watched_folders.load_watch_targets() == [(root, True)]
    watched_folders.record_folder_duplicate(child / "synthetic.pdf")
    with database.get_connection(isolated_database) as conn:
        assert conn.execute(
            "SELECT duplicate_skipped FROM watched_folders WHERE path=?",
            (str(root),),
        ).fetchone()[0] == 1
    watched_folders.set_watched_folder_status(root, "paused")
    assert watched_folders.load_watch_targets() == []
    assert watched_folders.effective_watch_folders() == []


def test_internal_inbox_is_never_automatically_watched(
    tmp_path: Path,
    isolated_database: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    monkeypatch.setattr(
        watched_folders,
        "get_settings",
        lambda: SimpleNamespace(database_path=isolated_database, inbox_dir=inbox),
    )

    assert watched_folders.load_watch_targets() == []
    assert watched_folders.effective_watch_folders() == []
    with pytest.raises(ValueError, match="internal inbox is not monitored"):
        watched_folders.add_watched_folder(inbox)
    with pytest.raises(ValueError, match="internal inbox is not monitored"):
        watched_folders.add_watched_folder(tmp_path, recursive=True)

    with database.get_connection(isolated_database) as conn:
        conn.execute(
            "INSERT INTO watched_folders(path,status) VALUES (?, 'enabled')",
            (str(inbox),),
        )
    assert watched_folders.load_watch_targets() == []
    with database.get_connection(isolated_database) as conn:
        status = conn.execute(
            "SELECT status FROM watched_folders WHERE path=?",
            (str(inbox),),
        ).fetchone()["status"]
    assert status == "removed"


def test_agent_runtime_watcher_start_stop_uses_only_temporary_folder(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(runtime, "configure_logging", lambda: None)
    monkeypatch.setattr(runtime, "init_db", lambda: None)
    monkeypatch.setattr(runtime, "load_watch_targets", lambda: [(tmp_path, True)])
    monkeypatch.setattr(runtime, "scan_existing_files", lambda path, job_queue, recursive=False: 0)
    original_start_watcher = runtime.start_watcher
    observed = {}

    def start_temp_watcher(path, job_queue, *, recursive=False):
        observed["path"] = path
        observed["recursive"] = recursive
        return original_start_watcher(path, job_queue, recursive=recursive)

    monkeypatch.setattr(runtime, "start_watcher", start_temp_watcher)
    agent = runtime.AgentRuntime(start_api=False)

    agent.start()
    try:
        assert observed == {"path": tmp_path, "recursive": True}
        assert len(agent.observers) == 1
        assert agent.observers[0].is_alive()
    finally:
        agent.stop()
    assert not agent.observers[0].is_alive()


def test_agent_runtime_local_mode_skips_drive_and_notification_threads(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(runtime, "configure_logging", lambda: None)
    monkeypatch.setattr(runtime, "init_db", lambda: None)
    monkeypatch.setattr(runtime, "load_watch_targets", lambda: [])

    class FakeWorker:
        def __init__(self, *_args):
            self.started = False

        def start(self):
            self.started = True

        def join(self, timeout=None):
            del timeout

    monkeypatch.setattr(runtime, "Worker", FakeWorker)
    agent = runtime.AgentRuntime(start_api=False, mode="local")

    agent.start()
    try:
        assert agent.worker is not None and agent.worker.started
        assert agent.drive_thread is None
        assert agent.notifications_thread is None
    finally:
        agent.stop()


def test_agent_runtime_drive_mode_skips_local_watchers_and_worker(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(runtime, "configure_logging", lambda: None)
    monkeypatch.setattr(runtime, "init_db", lambda: None)
    monkeypatch.setattr(
        runtime,
        "load_watch_targets",
        lambda: pytest.fail("Drive mode must not load local watched folders"),
    )

    class FakeThread:
        def __init__(self, *_args, **_kwargs):
            self.started = False

        def start(self):
            self.started = True

    monkeypatch.setattr(runtime.threading, "Thread", FakeThread)
    agent = runtime.AgentRuntime(start_api=False, mode="drive")

    agent.start()
    try:
        assert agent.worker is None
        assert agent.observers == []
        assert agent.drive_thread is not None and agent.drive_thread.started
        assert agent.notifications_thread is not None and agent.notifications_thread.started
    finally:
        agent.stop()


def test_multi_import_reports_per_file_results_and_enforces_size_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    inbox = tmp_path / "inbox"
    monkeypatch.setattr(
        routes_documents,
        "get_settings",
        lambda: SimpleNamespace(inbox_dir=inbox, max_upload_bytes=5),
    )

    async def import_batch():
        files = [
            UploadFile(filename="../../small.pdf", file=BytesIO(b"1234")),
            UploadFile(filename="too-large.pdf", file=BytesIO(b"123456")),
            UploadFile(filename="bad.exe", file=BytesIO(b"x")),
        ]
        return await routes_documents.import_documents(files=files, mode="inbox")

    response = asyncio.run(import_batch())
    assert response.status_code == 207
    assert response.body
    assert read_file_bytes(inbox / "small.pdf") == b"1234"
    assert not list(inbox.glob("*.upload"))
    assert not list(inbox.glob(".*.upload"))


def test_saved_inbox_documents_can_be_processed_explicitly(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "synthetic.pdf").write_bytes(b"synthetic")
    monkeypatch.setattr(
        routes_documents,
        "get_settings",
        lambda: SimpleNamespace(inbox_dir=inbox),
    )
    monkeypatch.setattr(routes_documents, "sha256_file", lambda path: "synthetic-hash")
    monkeypatch.setattr(routes_documents, "process_document", lambda path, digest: 17)

    response = routes_documents.process_inbox()

    assert response.status_code == 200
    assert json.loads(response.body)["results"][0]["document_id"] == 17


def test_expiry_reminder_generation_is_idempotent(
    isolated_database: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    expiry_date = (date.today() + timedelta(days=5)).isoformat()
    with database.get_connection(isolated_database) as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(original_filename,current_filename,original_path,current_path,sha256,expiry_date)
            VALUES ('synthetic.pdf','synthetic.pdf','/synthetic.pdf','/synthetic.pdf','synthetic-hash',?)
            """,
            (expiry_date,),
        )
        document_id = cursor.lastrowid
    monkeypatch.setattr(routes_tools, "get_settings", lambda: SimpleNamespace(local_assistant_enabled=False))

    first = routes_tools.create_expiry_reminders()
    second = routes_tools.create_expiry_reminders()

    assert first["created"] == 1
    assert second["created"] == 0
    with database.get_connection(isolated_database) as conn:
        row = conn.execute("SELECT * FROM reminders WHERE document_id=?", (document_id,)).fetchone()
    assert row["status"] == "pending"
    assert expiry_date in row["message"]


def test_metadata_export_escapes_spreadsheet_formulas(isolated_database: Path):
    with database.get_connection(isolated_database) as conn:
        conn.execute(
            """
            INSERT INTO documents(original_filename,current_filename,original_path,current_path,sha256)
            VALUES ('=1+1.pdf','=1+1.pdf','/synthetic.pdf','/synthetic.pdf','formula-hash')
            """
        )
    response = routes_tools.export_metadata_csv()
    assert b"'=1+1.pdf" in response.body


def test_archive_export_contains_only_selected_document_and_manifest(
    tmp_path: Path,
    isolated_database: Path,
):
    document_path = tmp_path / "synthetic.pdf"
    document_path.write_bytes(b"SYNTHETIC DOCUMENT")
    with database.get_connection(isolated_database) as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(original_filename,current_filename,original_path,current_path,sha256)
            VALUES ('synthetic.pdf','synthetic.pdf',?,?,?)
            """,
            (str(document_path), str(document_path), "synthetic-archive-hash"),
        )
        document_id = cursor.lastrowid

    response = routes_tools.export_document_archive(ids=[document_id])

    async def read_archive():
        return b"".join([chunk async for chunk in response.body_iterator])

    archive_bytes = asyncio.run(read_archive())
    with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
        assert archive.read(f"documents/{document_id}_synthetic.pdf") == b"SYNTHETIC DOCUMENT"
        manifest = json.loads(archive.read("manifest.json"))
    assert manifest[0]["document_id"] == document_id


def test_local_retrieval_works_without_local_model(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        routes_tools,
        "get_settings",
        lambda: SimpleNamespace(
            local_assistant_enabled=False,
            local_generation_enabled=False,
        ),
    )
    monkeypatch.setattr(
        routes_tools,
        "search_documents",
        lambda query, *, local_only=False: {"results": []},
    )
    response = routes_tools.ask_local_documents(
        routes_tools.QuestionPayload(question="find passport")
    )
    assert response["mode"] == "local_extractive_retrieval"
    assert "local library" in response["answer"]


def test_local_retrieval_returns_cited_excerpts(monkeypatch: pytest.MonkeyPatch):
    observed = {}
    monkeypatch.setattr(
        routes_tools,
        "get_settings",
        lambda: SimpleNamespace(
            local_assistant_enabled=True,
            local_generation_enabled=False,
        ),
    )
    monkeypatch.setattr(
        routes_tools,
        "search_documents",
        lambda query, *, local_only=False: observed.update(
            {"query": query, "local_only": local_only}
        )
        or {
            "results": [
                {
                    "id": 9,
                    "current_filename": "synthetic-passport.pdf",
                    "document_type": "passport",
                    "snippet": "Nationality: Synthetic",
                }
            ]
        },
    )
    response = routes_tools.ask_local_documents(
        routes_tools.QuestionPayload(
            question="When does it expire?",
            history=[
                routes_tools.ChatMessagePayload(
                    role="user",
                    content="Tell me about my passport",
                ),
                routes_tools.ChatMessagePayload(
                    role="assistant",
                    content="I found your passport.",
                ),
            ],
        )
    )
    assert response["mode"] == "local_extractive_retrieval"
    assert response["sources"][0]["document_id"] == 9
    assert "Nationality: Synthetic" in response["sources"][0]["excerpt"]
    assert "passport" in observed["query"]
    assert "expire" in observed["query"]


def test_local_generation_uses_only_the_configured_loopback_model(
    monkeypatch: pytest.MonkeyPatch,
):
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def read(self, limit: int):
            assert limit > 0
            return b'{"response":"Nationality is Synthetic [9]."}'

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(
        routes_tools,
        "get_settings",
        lambda: SimpleNamespace(
            local_model_url="http://127.0.0.1:11434/api/generate",
            local_model_name="test-model",
        ),
    )
    monkeypatch.setattr(routes_tools.urllib.request, "urlopen", fake_urlopen)
    answer = routes_tools._generate_local_answer(
        "Which nationality?",
        [{"document_id": 9, "filename": "synthetic.pdf", "excerpt": "Synthetic"}],
        [routes_tools.ChatMessagePayload(role="user", content="Tell me about my passport")],
    )

    assert answer == "Nationality is Synthetic [9]."
    assert captured["url"].startswith("http://127.0.0.1:")
    assert captured["payload"]["model"] == "test-model"
    assert "Synthetic" in captured["payload"]["prompt"]
    assert "Tell me about my passport" in captured["payload"]["prompt"]


def test_synthetic_evaluation_reports_expected_predictions():
    result = run_synthetic_evaluation()
    assert result["sample_count"] == 4
    assert result["accuracy"] == 1.0
    assert result["per_class"]["aadhaar"]["precision"] == 1.0
    assert result["confusion_matrix"]["passport"]["passport"] == 1
    assert all(item["passed"] for item in result["predictions"])


def test_non_loopback_binding_rejects_a_weak_api_token(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DOCVAULT_HOST", "0.0.0.0")
    monkeypatch.setenv("DOCVAULT_API_TOKEN", "dev-local-token")
    config.get_settings.cache_clear()
    try:
        with pytest.raises(ValueError, match="at least 32 characters"):
            config.get_settings()
    finally:
        config.get_settings.cache_clear()


def test_local_model_must_use_loopback(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DOCVAULT_HOST", "127.0.0.1")
    monkeypatch.setenv("DOCVAULT_API_TOKEN", "dev-local-token")
    monkeypatch.setenv("DOCVAULT_LOCAL_ASSISTANT_ENABLED", "true")
    monkeypatch.setenv("DOCVAULT_LOCAL_GENERATION_ENABLED", "true")
    monkeypatch.setenv("DOCVAULT_LOCAL_MODEL_URL", "https://example.com/api/generate")
    config.get_settings.cache_clear()
    try:
        with pytest.raises(ValueError, match="loopback-only"):
            config.get_settings()
    finally:
        config.get_settings.cache_clear()
