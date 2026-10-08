from docvault.agent.pipeline.ocr import _tesseract_language_groups


def test_tesseract_language_groups_ignore_uninstalled_languages():
    assert _tesseract_language_groups({"eng", "mar", "osd"}) == ["mar+eng", "eng", "mar"]
    assert _tesseract_language_groups({"eng", "mar", "hin"})[0] == "mar+hin+eng"
