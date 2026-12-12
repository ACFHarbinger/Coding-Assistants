"""Keep every test off the real hub, the real HOME and the real Flatpak.

The memory tools open $CA_HOME. RP's discovery reads ~/.config/OpenToonz and
runs `flatpak info`, so each test gets a temp HOME and a guard `flatpak` that
only logs its argv and reports the app as not installed. Tests that need an
installed app set FLATPAK_BIN themselves.
"""

import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _temp_ca_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    home.mkdir()
    guard = tmp_path / "guard" / "flatpak"
    guard.parent.mkdir()
    guard.write_text(
        f'#!/bin/sh\necho "$@" >> {guard.parent}/flatpak.log\nexit 1\n', encoding="utf-8"
    )
    guard.chmod(0o755)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("CA_HOME", str(tmp_path / "ca-home"))
    monkeypatch.setenv("FLATPAK_BIN", str(guard))
    assert Path.home() == home and os.environ["FLATPAK_BIN"] == str(guard)
