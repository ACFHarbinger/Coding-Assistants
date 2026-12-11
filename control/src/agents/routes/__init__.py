"""The CA route contract: one row per route, one module per command family.

Each family is a module in this package (``routes/<family>.py``) that defines

    ROUTES: tuple[Route, ...]
    PARAMS: dict[str, str]   # optional: extra ``{kind}`` regexes the family's paths use
    BODY_LIMITS: dict[tuple[str, str], int]   # optional: (method, path) -> max body bytes

and nothing in this file lists the families: ``family_modules()`` finds them, so a lane adds
a family by adding a file. The server (lane P2) builds its table from ``all_routes()``.

``Route`` has the same fields as Rogue Play's ``control/src/server/routes.py`` so CA families
can move into RP's table at the merge unchanged. ``call`` receives a ``src.shared.request.Request``
(path parameters in ``args``, in order) and returns a JSON-able value; it refuses a request by
raising ``src.shared.errors.JobError(message, status)``.

Paths follow the plan (§5): ``/ca/<family>/<noun>``; reads ``GET``, creates ``POST``, partial
updates ``PATCH``, deletes ``DELETE``, actions ``POST …/<verb>``.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from types import ModuleType
from typing import NamedTuple

from src.shared.request import Request

# Who may call a route. Before the first account exists, every caller is the local overseer.
OPEN = "open"  # answered before authentication (only /health)
ANY = "any"  # any account
OVERSEER = "overseer"  # role checked and audited before the call runs

JSON = "application/json; charset=utf-8"

# Request bodies are JSON objects of at most this many bytes unless a family's BODY_LIMITS
# raises it for one row (attachments, transcript capture). No row may go past MAX_BODY_LIMIT.
DEFAULT_BODY_LIMIT = 65_536
MAX_BODY_LIMIT = 64 * 1024 * 1024

# Path parameter kinds shared by every family. A family adds its own in PARAMS.
PARAMS: dict[str, str] = {
    "id": r"[A-Za-z0-9_][A-Za-z0-9_.:-]{0,127}",
    "int": r"\d+",
    "segment": r"[^/]+",
    "rest": r".*",
}


class Route(NamedTuple):
    method: str
    path: str  # {kind} is a parameter of the kind ``kind`` in PARAMS
    role: str
    call: Callable[[Request], object] | str | None
    status: int | None = 200
    ctype: str | None = JSON


def family_modules() -> list[ModuleType]:
    """Every family module in this package, sorted by name."""
    names = sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_"))
    return [importlib.import_module(f"{__name__}.{name}") for name in names]


def all_routes() -> tuple[Route, ...]:
    """Every family's rows, in family order."""
    return tuple(row for module in family_modules() for row in getattr(module, "ROUTES", ()))


def all_params() -> dict[str, str]:
    """PARAMS plus every family's own kinds. A kind defined twice differently is an error."""
    merged = dict(PARAMS)
    for module in family_modules():
        for kind, pattern in getattr(module, "PARAMS", {}).items():
            if merged.get(kind, pattern) != pattern:
                raise ValueError(f"{module.__name__}: parameter kind {kind!r} already means {merged[kind]!r}")
            merged[kind] = pattern
    return merged


def all_body_limits() -> dict[tuple[str, str], int]:
    """Every family's BODY_LIMITS. A limit must be a positive int no larger than MAX_BODY_LIMIT."""
    merged: dict[tuple[str, str], int] = {}
    for module in family_modules():
        for key, limit in getattr(module, "BODY_LIMITS", {}).items():
            if isinstance(limit, bool) or not isinstance(limit, int) or not 0 < limit <= MAX_BODY_LIMIT:
                raise ValueError(f"{module.__name__}: body limit for {key!r} must be 1..{MAX_BODY_LIMIT}")
            if key in merged:
                raise ValueError(f"{module.__name__}: body limit for {key!r} set twice")
            merged[key] = limit
    return merged
