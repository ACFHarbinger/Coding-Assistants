"""Body and query checks shared by lane P6's route families (wakes, journal, audit, export,
attachments, danger). Not a family: the leading ``_`` keeps it out of ``family_modules()``.

Each check refuses with ``JobError(..., 400)``. Strings must be valid Unicode (a JSON body
can carry a lone surrogate escape, which Rust's ``String`` cannot hold).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from src.agents.store import StoreError, open_hub
from src.agents.store.hub import Hub
from src.shared.errors import JobError
from src.shared.request import Request

T = TypeVar("T")


def body(request: Request) -> dict:
    value = request.json if request.json is not None else {}
    if not isinstance(value, dict):
        raise JobError("request body must be a JSON object")
    return value


def _unicode(value: str, key: str) -> str:
    if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise JobError(f"{key} must be valid Unicode")
    return value


def text(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string")
    return _unicode(value, key)


def opt_text(data: dict, key: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string or null")
    return _unicode(value, key)


def opt_bool(data: dict, key: str) -> bool | None:
    value = data.get(key)
    if value is not None and not isinstance(value, bool):
        raise JobError(f"{key} must be a boolean or null")
    return value


def opt_int(data: dict, key: str) -> int | None:
    """An ``Option<i64>``: null or a whole number in range."""
    value = data.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not -(2**63) <= value < 2**63:
        raise JobError(f"{key} must be a 64-bit integer or null")
    return value


def query_text(request: Request, key: str) -> str | None:
    value = request.q(key, None)
    return None if value is None else _unicode(value, key)


def query_bool(request: Request, key: str) -> bool | None:
    value = request.q(key, None)
    if value is None:
        return None
    if value not in ("true", "false"):
        raise JobError(f"{key} must be true or false")
    return value == "true"


def with_hub(work: Callable[[Hub], T]) -> T:
    """Run ``work`` on a freshly opened hub; a store error becomes the request's error."""
    try:
        with open_hub() as hub:
            return work(hub)
    except StoreError as err:
        raise err.job_error() from err
