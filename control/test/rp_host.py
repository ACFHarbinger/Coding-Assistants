"""Declare what a test needs from outside this repository.

Rogue Play's tests read its host repository (``pipeline/``, ``game/``, ``harness/``, ``infra/``,
``docs/`` and ``.agent/`` data) and some need an optional package. Coding-Assistants run alone has
neither, so such a test declares the need and skips, with one line that names what is missing.

- ``HOST``: the host repository, ``common.paths.repo_root()`` (``ROGUE_PLAY_HOST_ROOT``, else the
  superproject of a submodule, else this repository).
- ``needs_host(*paths)``: decorator for a test, a TestCase or a pytest function. It skips unless
  the host is Rogue Play's (it has ``pipeline/``) and holds every named path (relative to HOST).
- ``require_host(*paths)``: the same check for a module; call it at the top and the whole module
  skips (use it when the module cannot even be imported without the host).
- ``package(name, pip=None)``: import an optional package, or skip the module naming it.
- ``needs_package(name, pip=None)``: decorator form of ``package``.

When the host is Rogue Play's, its root is put on ``sys.path`` (after the existing entries), so
``harness``, ``pipeline`` and ``infra`` import. Standard library only: this file must import
where nothing else is installed.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

_F = TypeVar("_F", bound=Callable[..., Any])


def _host_root() -> Path:
    here = Path(__file__).resolve().parents[2]  # this repository, when common is not importable yet
    if str(here) not in sys.path:
        sys.path.append(str(here))
    from common.paths import repo_root

    return repo_root()


HOST: Path = _host_root()


def is_rogue_play_host() -> bool:
    """True when the host repository holds Rogue Play's ``pipeline/``."""
    return (HOST / "pipeline").is_dir()


def add_host_to_path() -> None:
    """Append the host root to ``sys.path`` when it is Rogue Play's (idempotent).

    Importing the host's modules would write ``__pycache__`` folders into it, which a test never
    does, so bytecode writing is switched off for the run."""
    if is_rogue_play_host() and str(HOST) not in sys.path:
        sys.path.append(str(HOST))
        if HOST != Path(__file__).resolve().parents[2]:
            sys.dont_write_bytecode = True
            os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")


def missing(*paths: str) -> str | None:
    """The skip reason, or ``None`` when the host is Rogue Play's and holds every path."""
    if not is_rogue_play_host():
        what = ", ".join(paths) if paths else "pipeline/"
        return (f"needs Rogue Play as the host repository ({what}); the host here is {HOST} "
                "and has no pipeline/ (set ROGUE_PLAY_HOST_ROOT)")
    gone = [p for p in paths if not (HOST / p).exists()]
    if gone:
        return f"the host repository {HOST} lacks {', '.join(gone)}"
    return None


def needs_host(*paths: str) -> Callable[[_F], _F]:
    """Skip the test, class or function unless the host is Rogue Play's and has every path."""
    reason = missing(*paths)
    if reason is None:
        return lambda obj: obj
    return unittest.skip(reason)


def require_host(*paths: str) -> None:
    """Skip the whole module (raise ``unittest.SkipTest``) unless the host has every path."""
    reason = missing(*paths)
    if reason is not None:
        raise unittest.SkipTest(reason)


def _absent(name: str, pip: str | None) -> str:
    """Why ``name`` cannot be imported: the package is not installed, or it lacks that submodule."""
    top = name.split(".")[0]
    try:
        installed = importlib.util.find_spec(top) is not None
    except (ImportError, ValueError):
        installed = False
    if installed and top != name:
        return f"the installed {pip or top} has no module {name}"
    return f"needs the optional package {pip or top} (import {top}), which is not installed"


def package(name: str, pip: str | None = None) -> Any:
    """Import ``name``, or skip the module naming the missing package (or the missing submodule)."""
    try:
        return importlib.import_module(name)
    except ImportError as err:
        if err.name and err.name != name and not name.startswith(err.name + "."):
            raise  # a different module failed inside the package: do not hide it
        raise unittest.SkipTest(_absent(name, pip)) from None


def needs_package(name: str, pip: str | None = None) -> Callable[[_F], _F]:
    """Skip the test or class when the optional package ``name`` is not installed."""
    try:
        found = importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        found = False
    if found:
        return lambda obj: obj
    return unittest.skip(_absent(name, pip))


def isolate_bus() -> None:
    """Keep GPU locks off the machine's real agent bus, as ``conftest.py`` does for pytest.

    A lock also claims its slot on the bus (``ROGUE_PLAY_BUS_GPU_CLAIMS``); a claim another agent
    holds there refuses the lock, and a test that takes one would write to the real bus. A test
    that checks the bridge sets the variables itself. ``unittest`` has no conftest, so a test module
    that imports this file gets the same default."""
    if "ROGUE_PLAY_BUS_LOG" not in os.environ:
        os.environ.setdefault("ROGUE_PLAY_BUS_GPU_CLAIMS", "0")


add_host_to_path()
isolate_bus()
