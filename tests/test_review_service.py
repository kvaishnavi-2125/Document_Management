from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from docvault.agent.core import database
from docvault.agent.pipeline import classifier
from docvault.agent.review import review_service


@pytest.fixture
def review_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "documents.db"
    local_folder = tmp_path / "approved_local_folder"
    database.init_db(db_path)
    monkeypatch.setattr(review_service, "get_connection", lambda: database.get_connection(db_path))
    monkeypatch.setattr(
        review_service,
        "route_folder",
        lambda document_type, base_folder=None: (base_folder or local_folder) / document_type,
    )

    source = tmp_path / "review" / "source.pdf"
    source.parent.mkdir()
    content = b"test document bytes"
    source.write_bytes(content)
    with database.get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents(
                original_filename,current_filename,original_path,current_path,sha256,
                document_type,decision,status,proposed_filename,proposed_folder
            ) VALUES (?,?,?,?,?,?,?,?,?,?)
            """,
            (
                source.name,
                source.name,
                str(local_folder / source.name),
                str(source),
                hashlib.sha256(content).hexdigest(),
                "identity",
                "YELLOW",
                "review_recommended",
                "Identity_Riya.pdf",
                str(local_folder / "identity"),
            ),
        )
        document_id = cursor.lastrowid
    return db_path, local_folder, source, document_id


def test_approving_review_item_moves_file_to_original_local_folder(review_store):
    db_path, local_folder, source, document_id = review_store

    approved = review_service.approve_document(document_id)

    expected = local_folder / "identity" / "Identity_Riya.pdf"
    assert expected.is_file()
    assert not source.exists()
    assert Path(approved["current_path"]) == expected
    assert approved["status"] == "approved"
    with database.get_connection(db_path) as conn:
        assert conn.execute(
            "SELECT COUNT(*) AS count FROM audit_log WHERE document_id=? AND action='move'",
            (document_id,),
        ).fetchone()["count"] == 1


def test_processing_document_cannot_be_approved(review_store):
    db_path, _, source, document_id = review_store
    with database.get_connection(db_path) as conn:
        conn.execute(
            "UPDATE documents SET status='processing' WHERE id=?",
            (document_id,),
        )

    with pytest.raises(review_service.DocumentNotAwaitingReviewError):
        review_service.approve_document(document_id)

    assert source.is_file()


def test_correcting_category_moves_and_renames_file(review_store):
    db_path, local_folder, source, document_id = review_store

    corrected = review_service.correct_document(
        document_id,
        {"document_type": "passport", "filename": "Passport_Riya.pdf"},
    )

    expected = local_folder / "passport" / "Passport_Riya.pdf"
    assert expected.is_file()
    assert not source.exists()
    assert Path(corrected["current_path"]) == expected
    assert corrected["document_type"] == "passport"
    assert corrected["proposed_folder"] == str(local_folder / "passport")
    with database.get_connection(db_path) as conn:
        assert conn.execute(
            "SELECT COUNT(*) AS count FROM audit_log WHERE document_id=? AND action='move'",
            (document_id,),
        ).fetchone()["count"] == 1


def test_correcting_folder_records_and_uses_original_local_path(review_store):
    _, local_folder, source, document_id = review_store

    corrected = review_service.correct_document(
        document_id,
        {"folder": "Reviewed"},
    )

    expected = local_folder / "Reviewed" / "Identity_Riya.pdf"
    assert expected.is_file()
    assert not source.exists()
    assert Path(corrected["current_path"]) == expected
    assert corrected["proposed_folder"] == str(local_folder / "Reviewed")


def test_correcting_drive_destination_category_keeps_classification_type(review_store):
    _, local_folder, source, document_id = review_store

    corrected = review_service.correct_document(
        document_id,
        {"destination_category": "Education", "filename": "Degree_Riya.pdf"},
    )

    expected = local_folder / "Education" / "Degree_Riya.pdf"
    assert expected.is_file()
    assert not source.exists()
    assert corrected["document_type"] == "identity"
    assert corrected["proposed_folder"] == str(local_folder / "Education")


def test_correcting_drive_destination_category_rejects_unknown_category(review_store):
    _, _, _, document_id = review_store

    with pytest.raises(ValueError):
        review_service.correct_document(
            document_id,
            {"destination_category": "..\\outside"},
        )


def test_corrected_folder_cannot_escape_original_local_folder(review_store):
    _, _, _, document_id = review_store

    with pytest.raises(ValueError, match="inside the document's original folder"):
        review_service.correct_document(
            document_id,
            {"folder": str(Path("outside").resolve())},
        )


def test_corrections_train_keyword_classifier_after_two_distinct_documents(
    review_store,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path, local_folder, _, first_id = review_store
    vocabulary = "mumbai alphaaccount zelvodistrict qwertyinvoice"
    sources = []
    with database.get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO ocr_text(document_id,page_number,text) VALUES (?,?,?)",
            (first_id, 1, vocabulary),
        )
        for index in range(2):
            source = tmp_path / f"learning-{index}.txt"
            source_content = f"private document {index}"
            source.write_text(source_content, encoding="utf-8")
            sources.append(source)
            cursor = conn.execute(
                """
                INSERT INTO documents(
                    original_filename,current_filename,original_path,current_path,sha256,
                    document_type,decision,status,proposed_filename,proposed_folder
                ) VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    source.name,
                    source.name,
                    str(local_folder / source.name),
                    str(source),
                    hashlib.sha256(source_content.encode("utf-8")).hexdigest(),
                    "other",
                    "YELLOW",
                    "review_recommended",
                    source.name,
                    str(local_folder / "other"),
                ),
            )
            conn.execute(
                "INSERT INTO ocr_text(document_id,page_number,text) VALUES (?,?,?)",
                (cursor.lastrowid, 1, vocabulary),
            )
            if index == 0:
                second_id = cursor.lastrowid

    for document_id in (first_id, second_id):
        review_service.correct_document(document_id, {"document_type": "private_document"})
    with database.get_connection(db_path) as conn:
        learned = conn.execute(
            """
            SELECT term,COUNT(DISTINCT document_id) AS examples
            FROM correction_keywords
            WHERE document_type='private_document'
            GROUP BY term
            """
        ).fetchall()
    assert len(learned) == 4
    assert all(row["examples"] == 2 for row in learned)

    monkeypatch.setattr(
        classifier,
        "get_settings",
        lambda: type("Settings", (), {"database_path": db_path})(),
    )
    monkeypatch.setattr(classifier, "init_db", lambda: database.init_db(db_path))
    monkeypatch.setattr(
        classifier,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(classifier, "_LEARNING_SCHEMA_PATH", None)

    result = classifier.classify(vocabulary)
    assert result.document_type == "private_document"
    assert len([item for item in result.evidence if item.startswith("learned_keyword:")]) == 4
