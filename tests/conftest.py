from __future__ import annotations

import os
from pathlib import Path
import pytest

from docvault.agent.core import config, database


@pytest.fixture(autouse=True)
def configure_test_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_data_dir = tmp_path / "data"
    test_data_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DOCVAULT_API_TOKEN", "dev-local-token")
    monkeypatch.setenv("DOCVAULT_DATA_DIR", str(test_data_dir))
    monkeypatch.setenv("DOCVAULT_SIMULATION_MODE", "true")

    config.get_settings.cache_clear()

    with database._DEFAULT_CONNECTION_LOCK:
        if database._DEFAULT_CONNECTION is not None:
            try:
                database._DEFAULT_CONNECTION.close()
            except Exception:
                pass
            database._DEFAULT_CONNECTION = None
            database._DEFAULT_DB_NEEDS_ENCRYPTION = False

    database.init_db()

    yield

    with database._DEFAULT_CONNECTION_LOCK:
        if database._DEFAULT_CONNECTION is not None:
            try:
                database._DEFAULT_CONNECTION.close()
            except Exception:
                pass
            database._DEFAULT_CONNECTION = None
            database._DEFAULT_DB_NEEDS_ENCRYPTION = False

    config.get_settings.cache_clear()
