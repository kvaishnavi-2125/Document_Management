from pathlib import Path

from docvault.agent.pipeline import router


def test_route_folder_uses_supplied_local_folder(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: type("Settings", (), {"organized_dir": tmp_path / "organized"})(),
    )
    monkeypatch.setattr(
        router,
        "get_doc_types",
        lambda: {"passport": {"destination_folder": "Identity"}},
    )
    local_folder = tmp_path / "approved"

    assert router.route_folder("passport", local_folder) == local_folder / "Identity"
