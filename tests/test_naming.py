from pathlib import Path

from docvault.agent.pipeline.extractor import ExtractedField
from docvault.agent.pipeline.naming import generate_filename, sanitize_filename


def test_sanitize_windows_invalid_chars():
    assert sanitize_filename('A<B>C:"D"') == "A_B_C__D_"


def test_generate_filename_preserves_extension():
    fields = {"name": ExtractedField("name", "Riya Sharma", 1, True), "pan_number": ExtractedField("pan_number", "ABCDE1234F", 1, True)}
    assert generate_filename("pan_card", fields, Path("x.pdf"), "abcdef123456").endswith(".pdf")
