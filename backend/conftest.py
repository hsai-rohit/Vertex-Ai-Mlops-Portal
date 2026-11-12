# Its presence makes pytest put backend/ on the import path, so tests can "import costs".

import pytest

from config import settings


@pytest.fixture(autouse=True)
def temporary_runs_database(monkeypatch, tmp_path):
    """Every test gets its own empty run database file, so tests never touch the real runs.db."""
    monkeypatch.setitem(settings, "runs_database", str(tmp_path / "runs.db"))
