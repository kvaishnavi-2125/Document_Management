from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile

from docvault.agent.pipeline.preprocess import extract_source_text, preprocess_document


def _docx_bytes() -> bytes:
    output = BytesIO()
    with ZipFile(output, "w") as document:
        document.writestr(
            "word/document.xml",
            """
            <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
              <w:body>
                <w:p><w:r><w:t>Invoice number INV-42</w:t></w:r></w:p>
                <w:p><w:r><w:t>Total amount 1200</w:t></w:r></w:p>
              </w:body>
            </w:document>
            """,
        )
    return output.getvalue()


def test_extracts_text_without_executing_html_content():
    content = b"<h1>Travel booking</h1><script>hidden()</script><p>Guest &amp; room</p>"

    text = extract_source_text(content, ".html")

    assert "Travel booking" in text
    assert "Guest & room" in text
    assert "hidden" not in text


def test_extracts_utf8_text_and_docx_body():
    assert extract_source_text(b"\xef\xbb\xbfhello \xe2\x9c\x93", ".txt") == "hello \u2713"
    assert extract_source_text(_docx_bytes(), ".docx") == "Invoice number INV-42\nTotal amount 1200"


def test_docx_preprocessing_uses_direct_text(tmp_path):
    path = tmp_path / "invoice.docx"
    path.write_bytes(_docx_bytes())

    result = preprocess_document(path)

    assert result.image_paths == []
    assert result.direct_text[0]["text"] == "Invoice number INV-42\nTotal amount 1200"
