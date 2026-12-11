"""Where CA control keeps its data (plan D6).

``CA_HOME`` wins when set and not blank, as in ``crates/hub/src/paths.rs``. Otherwise the root
is ``<ROGUE_PLAY_DATA>/ca``, where ``ROGUE_PLAY_DATA`` defaults to ``~/RoguePlay-Data`` as in
Rogue Play's ``common/paths.py``.

The Rust app's ``~/.coding-assistants`` is never written here: existing data is copied into
the new root by a later, explicit step, never moved.
"""

from __future__ import annotations

import os
from pathlib import Path


def data_root() -> Path:
    ca_home = os.environ.get("CA_HOME", "").strip()
    if ca_home:
        return Path(ca_home)  # used as the directory itself, as in Rust (no ~ expansion)
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    rp_root = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data"
    return rp_root / "ca"


def hub_db() -> Path:
    return data_root() / "hub.db"


def settings_toml() -> Path:
    return data_root() / "settings.toml"
