"""Puts CA control (``<repo>/control``) on ``sys.path`` so ``src.agents.store`` imports.

The bridge reads and writes hub.db through control's store package, as the Rust binary
does through ``hub::HubStore``. Import this module before any ``src.agents`` import.
"""

from __future__ import annotations

import sys
from pathlib import Path

CONTROL_DIR = Path(__file__).resolve().parents[3] / "control"

if str(CONTROL_DIR) not in sys.path:
    sys.path.insert(0, str(CONTROL_DIR))


def hub_error_text(err: BaseException) -> str:
    """``HubError``'s ``Display`` for what the store raises."""
    import sqlite3

    from src.agents.store.errors import StoreError

    if isinstance(err, StoreError):
        return str(err)
    if isinstance(err, sqlite3.Error):
        return f"sqlite: {err}"
    if isinstance(err, OSError):
        from src.agents.providers.values import io_error_text

        return f"io: {io_error_text(err)}"
    return str(err)
