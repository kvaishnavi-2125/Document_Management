from pathlib import Path

import pytest

from docvault.agent.core import categories, database


def test_custom_categories_are_saved_and_listed_with_configured_categories(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_path = tmp_path / "categories.db"
    database.init_db(db_path)
    monkeypatch.setattr(
        categories,
        "get_connection",
        lambda: database.get_connection(db_path),
    )
    monkeypatch.setattr(categories, "init_db", lambda: None)
    monkeypatch.setattr(
        categories,
        "get_doc_types",
        lambda: {
            "income_certificate": {"destination_folder": "Finance"},
            "degree_certificate": {"destination_folder": "Education"},
        },
    )

    assert categories.add_custom_category("  Legal Records ") == "Legal Records"
    assert categories.add_custom_category("legal records") == "Legal Records"
    assert categories.require_category("LEGAL RECORDS") == "Legal Records"
    assert categories.require_category("Finance") == "Finance"
    assert categories.list_document_categories() == [
        {"name": "Education", "document_types": ["degree_certificate"]},
        {"name": "Finance", "document_types": ["income_certificate"]},
        {"name": "Legal Records", "document_types": []},
    ]


@pytest.mark.parametrize(
    "name",
    ["", ".", "..", "bad/name", "bad\\name", "trailing.", "control\nname"],
)
def test_custom_category_rejects_unsafe_names(name: str):
    with pytest.raises(ValueError):
        categories.validate_category_name(name)
