"""Keep every test off the real hub: the memory tools open $CA_HOME (default ~/RoguePlay-Data/ca)."""

import pytest


@pytest.fixture(autouse=True)
def _temp_ca_home(tmp_path, monkeypatch):
    monkeypatch.setenv("CA_HOME", str(tmp_path / "ca-home"))
