from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest
from PIL import Image

from docvault.agent.core import database
from docvault.agent.pipeline import processor
from docvault.agent.pipeline import preprocess as preprocess_module
from docvault.agent.pipeline import executor
from docvault.agent.review import review_service


@pytest.fixture
def isolated_processor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "docvault.db"
    database.init_db(db_path)
    monkeypatch.setattr(processor, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(processor, "get_connection", lambda: database.get_connection(db_path))
    monkeypatch.setattr(
        processor,
        "get_settings",
        lambda: SimpleNamespace(review_dir=tmp_path / "review"),
    )
    monkeypatch.setattr(
        processor,
        "route_folder",
        lambda document_type, base_folder: base_folder
        / processor.get_doc_types().get(document_type, {}).get("destination_folder", "Other"),
    )
    monkeypatch.setattr(
        review_service,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(executor, "encrypt_file_at_rest", lambda path: None)
    monkeypatch.setattr(
        review_service,
        "route_folder",
        lambda document_type, base_folder: base_folder
        / processor.get_doc_types().get(document_type, {}).get("destination_folder", "Other"),
    )
    return db_path


def _create_synthetic_pdf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = fitz.open()
    page = document.new_page()
    page.insert_text((48, 60), text, fontsize=10)
    document.save(path)
    document.close()


def test_high_confidence_synthetic_document_pipeline(
    isolated_processor,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    source_folder = tmp_path / "approved-local-folder"
    source = source_folder / "synthetic_identity.png"
    source_folder.mkdir()
    Image.new("RGB", (323, 204), color="white").save(source, dpi=(96, 96))
    source.with_suffix(source.suffix + ".txt").write_text(
        """
        SYNTHETIC TEST FIXTURE - NOT A REAL IDENTITY DOCUMENT
        Aadhaar UIDAI Unique Identification Government of India
        Name: Test Person
        Date of Birth: 01/01/2000
        Gender: Female
        Aadhaar: 2345 6789 0123
        """,
        encoding="utf-8",
    )
    temporary_directory = tmp_path / "ocr-temp"
    temporary_directory.mkdir()
    monkeypatch.setattr(
        preprocess_module.tempfile,
        "gettempdir",
        lambda: str(temporary_directory),
    )
    file_hash = hashlib.sha256(source.read_bytes()).hexdigest()

    document_id = processor.process_document(source, file_hash)

    expected_path = source_folder / "Identity" / "Aadhaar_Test_Person_0123.png"
    assert expected_path.is_file()
    assert not source.exists()
    assert list(temporary_directory.iterdir()) == []
    with database.get_connection(isolated_processor) as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        assert row["document_type"] == "aadhaar"
        assert row["decision"] == "GREEN"
        assert row["status"] == "processed"
        assert Path(row["current_path"]) == expected_path
        assert conn.execute(
            "SELECT COUNT(*) FROM fields WHERE document_id=?",
            (document_id,),
        ).fetchone()[0] >= 4
        assert conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE document_id=? AND action='move'",
            (document_id,),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM documents_fts WHERE rowid=?",
            (document_id,),
        ).fetchone()[0] == 1


def test_low_confidence_synthetic_document_review_and_approval(isolated_processor, tmp_path: Path):
    source_folder = tmp_path / "approved-local-folder"
    source = source_folder / "synthetic_unknown.pdf"
    _create_synthetic_pdf(source, "SYNTHETIC TEST FIXTURE - UNCLASSIFIED CONTENT")
    file_hash = hashlib.sha256(source.read_bytes()).hexdigest()

    document_id = processor.process_document(source, file_hash)

    with database.get_connection(isolated_processor) as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        assert row["document_type"] == "other"
        assert row["decision"] == "RED"
        assert row["status"] == "needs_review"
        assert Path(row["current_path"]).parent == tmp_path / "review" / "other"
        assert row["original_path"] == str(source)
        proposed_filename = row["proposed_filename"]
        assert conn.execute(
            "SELECT COUNT(*) FROM ocr_text WHERE document_id=?",
            (document_id,),
        ).fetchone()[0] == 1

    approved = review_service.approve_document(document_id)

    expected_path = source_folder / "Other" / proposed_filename
    assert expected_path.is_file()
    assert not source.exists()
    assert Path(approved["current_path"]) == expected_path
    assert approved["status"] == "approved"
    with database.get_connection(isolated_processor) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE document_id=? AND action='move'",
            (document_id,),
        ).fetchone()[0] == 2


def test_text_document_is_processed_without_loading_ocr_and_keeps_location_tag(
    isolated_processor,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    source = tmp_path / "notes.txt"
    source.write_text("Unclassified personal notes for review.", encoding="utf-8")

    class OCRMustNotLoad:
        def __init__(self):
            raise AssertionError("OCR should not load for a source with direct text")

    monkeypatch.setattr(processor, "OCREngine", OCRMustNotLoad)

    document_id = processor.process_document(source, location="Main office")

    with database.get_connection(isolated_processor) as conn:
        row = conn.execute("SELECT current_path FROM documents WHERE id=?", (document_id,)).fetchone()
        location_tag = conn.execute(
            """
            SELECT t.name FROM tags t
            JOIN document_tags dt ON dt.tag_id=t.id
            WHERE dt.document_id=? AND t.name='location:Main office'
            """,
            (document_id,),
        ).fetchone()
    assert row is not None
    assert Path(row["current_path"]).is_file()
    assert location_tag is not None
