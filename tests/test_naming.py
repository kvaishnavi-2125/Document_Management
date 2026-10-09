from pathlib import Path

from docvault.agent.core.database import get_connection, init_db
from docvault.agent.pipeline.extractor import ExtractedField
from docvault.agent.pipeline.naming import generate_filename, sanitize_filename


def test_sanitize_windows_invalid_chars():
    assert sanitize_filename('A<B>C:"D"') == "A_B_C__D_"


def test_generate_filename_preserves_extension():
    fields = {"name": ExtractedField("name", "Riya Sharma", 1, True), "pan_number": ExtractedField("pan_number", "ABCDE1234F", 1, True)}
    assert generate_filename("pan_card", fields, Path("x.pdf"), "abcdef123456").endswith(".pdf")


def test_generate_filename_uses_persisted_drive_template(tmp_path):
    init_db()
    with get_connection() as conn:
        previous = conn.execute(
            "SELECT filename_template,keywords_json FROM document_customizations WHERE document_type='pan_card'"
        ).fetchone()
        conn.execute(
            """
            INSERT INTO document_customizations(document_type,filename_template,keywords_json)
            VALUES ('pan_card','PAN_{number}','[]')
            ON CONFLICT(document_type) DO UPDATE SET filename_template=excluded.filename_template
            """
        )
    try:
        fields = {
            "pan_number": ExtractedField("pan_number", "ABCDE1234F", 1, True),
        }
        assert generate_filename("pan_card", fields, Path("x.pdf"), "abcdef123456") == "PAN_ABCDE1234F.pdf"
    finally:
        with get_connection() as conn:
            if previous:
                conn.execute(
                    """
                    UPDATE document_customizations
                    SET filename_template=?,keywords_json=?
                    WHERE document_type='pan_card'
                    """,
                    (previous["filename_template"], previous["keywords_json"]),
                )
            else:
                conn.execute(
                    "DELETE FROM document_customizations WHERE document_type='pan_card'"
                )


def test_marksheet_filename_template_supports_exam_and_name_aliases():
    init_db()
    with get_connection() as conn:
        previous = conn.execute(
            "SELECT filename_template,keywords_json FROM document_customizations WHERE document_type='ssc_marksheet'"
        ).fetchone()
        conn.execute(
            """
            INSERT INTO document_customizations(document_type,filename_template,keywords_json)
            VALUES ('ssc_marksheet','MarkSheet_{name}_{exam}_{year}','[]')
            ON CONFLICT(document_type) DO UPDATE SET filename_template=excluded.filename_template
            """
        )
    try:
        fields = {
            "student_name": ExtractedField("student_name", "Riya Sharma", 1, True),
            "examination": ExtractedField("examination", "SSC", 1, True),
            "year": ExtractedField("year", "2026", 1, True),
        }
        assert generate_filename(
            "ssc_marksheet",
            fields,
            Path("marksheet.pdf"),
            "abcdef123456",
        ) == "MarkSheet_Riya_Sharma_SSC_2026.pdf"
    finally:
        with get_connection() as conn:
            if previous:
                conn.execute(
                    """
                    UPDATE document_customizations
                    SET filename_template=?,keywords_json=?
                    WHERE document_type='ssc_marksheet'
                    """,
                    (previous["filename_template"], previous["keywords_json"]),
                )
            else:
                conn.execute(
                    "DELETE FROM document_customizations WHERE document_type='ssc_marksheet'"
                )
