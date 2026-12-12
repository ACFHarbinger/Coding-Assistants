"""Body and query checks shared by route families. Not a family: the leading ``_`` keeps it
out of ``family_modules()``. Each check refuses with ``JobError(..., 400)``.

Two sets, kept apart because their refusal texts differ and the routes' texts must not change:

* ``body``, ``text``, ``opt_text``, ``opt_bool``, ``opt_int``, ``query_*``: wakes, journal, audit,
  export, attachments, danger. Strings must be valid Unicode (a JSON body can carry a lone
  surrogate escape, which Rust's ``String`` cannot hold).
* ``body_of``, ``object_arg``, ``text_arg``, ``opt_text_arg``, ``number_arg``, ``int_arg``: the
  workflow routes (tasks, budget, metrics). ``body_of`` reads the body as serde_json would.

``with_hub`` serves both.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TypeVar

from src.agents.serde_json import serde_value
from src.agents.store import StoreError, open_hub
from src.agents.store.hub import Hub
from src.shared.errors import JobError
from src.shared.request import Request

T = TypeVar("T")
I64 = (-(2**63), 2**63 - 1)


# ---------------------------------------------------------------------------- bodies (Unicode-checked)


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


# ---------------------------------------------------------------------------- queries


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


# ---------------------------------------------------------------------------- bodies (workflow routes)


def body_of(request: Request) -> dict:
    """The JSON body as serde_json would read it: NaN, 1e400 and lone surrogates are a 400."""
    body = request.body
    if not isinstance(body, dict):
        raise JobError("request body must be a JSON object")
    try:
        return serde_value(body)  # type: ignore[return-value]
    except ValueError as err:
        raise JobError(f"request body is not valid JSON: {err}") from err


def object_arg(body: dict, key: str) -> dict:
    value = body.get(key)
    if not isinstance(value, dict):
        raise JobError(f"{key} must be an object")
    return value


def text_arg(body: dict, key: str, where: str = "") -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise JobError(f"{where}{key} must be a string")
    return value


def opt_text_arg(body: dict, key: str, where: str = "") -> str | None:
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise JobError(f"{where}{key} must be a string or null")
    return value


def number_arg(body: dict, key: str, where: str = "", optional: bool = False) -> float | None:
    value = body.get(key)
    if value is None and optional:
        return None
    refusal = JobError(f"{where}{key} must be a number" + (" or null" if optional else ""))
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise refusal
    try:
        number = float(value)  # an int past f64's range is out of range for serde too
    except OverflowError:
        raise refusal from None
    if not math.isfinite(number):
        raise refusal
    return number


def int_arg(body: dict, key: str, low: int, high: int, where: str = "", optional: bool = False) -> int | None:
    value = body.get(key)
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise JobError(f"{where}{key} must be an integer from {low} to {high}" + (" or null" if optional else ""))
    return value


# ---------------------------------------------------------------------------- the hub


def with_hub(work: Callable[[Hub], T]) -> T:
    """Run ``work`` on a freshly opened hub; a store error becomes the request's error."""
    try:
        with open_hub() as hub:
            return work(hub)
    except StoreError as err:
        raise err.job_error() from err
