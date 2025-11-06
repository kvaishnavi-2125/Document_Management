from __future__ import annotations

import hashlib
from pathlib import Path

import fitz
import pytest
from PIL import Image

from docvault.agent.pipeline.printing import create_authenticated_print_copy


def test_pdf_print_copy_contains_id_and_full_hash_without_changing_original(tmp_path: Path):
    source = tmp_path / "source.pdf"
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_text((48, 60), "Original page content")
    document.save(source)
    document.close()
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    destination = tmp_path / "print.pdf"

    create_authenticated_print_copy(source, destination, 42, original_hash)

    with fitz.open(destination) as printed:
        text = printed[0].get_text()
    assert "Original page content" in text
    assert "DOCVAULT PRINT COPY" in text
    assert "Document 42" in text
    assert original_hash in text
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash


def test_image_print_copy_has_an_authentication_mark(tmp_path: Path):
    source = tmp_path / "source.png"
    Image.new("RGB", (400, 600), "white").save(source, dpi=(96, 96))
    destination = tmp_path / "print.pdf"
    digest = "a" * 64

    create_authenticated_print_copy(source, destination, 9, digest)

    with fitz.open(destination) as printed:
        text = printed[0].get_text()
    assert "Document 9" in text
    assert digest in text


def test_authenticated_print_copy_rejects_unsupported_formats(tmp_path: Path):
    source = tmp_path / "notes.txt"
    source.write_text("Notes", encoding="utf-8")

    with pytest.raises(ValueError, match="supports PDF and image"):
        create_authenticated_print_copy(source, tmp_path / "print.pdf", 1, "a" * 64)
