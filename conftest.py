"""Keep automated tests away from the personal research library."""

import os
import tempfile

import pytest

_home = tempfile.TemporaryDirectory(prefix="researchai-tests-")
os.environ["RESEARCH_HOME"] = _home.name
os.environ["RESEARCH_MODEL"] = "qwen3:4b"


@pytest.fixture(autouse=True)
def isolated_history(monkeypatch, tmp_path):
    import app

    monkeypatch.setitem(app.app.config, "DATABASE", tmp_path / "test.sqlite3")
