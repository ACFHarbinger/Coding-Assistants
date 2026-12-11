"""The server's route table, built from the family modules' rows (``src.agents.routes``).

``python -m src.main routes`` prints it.

The ``call`` of a row is one of three things:

* a function: called with a ``Request``;
* a name: a method of ``ControlHandler`` answers it (only ``/health``, which needs the server);
* ``None``: claimed although nothing answers it, so it ends in 404.

``status`` and ``ctype`` None mean the function returns them: ``(status, data, ctype)`` when
both are None, ``(data, ctype)`` when only ``ctype`` is.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from src.agents import routes as contract
from src.agents.routes import Route
from src.shared.request import Request

# As the content type: the function returns (data, content type).
# As the status and the content type: it returns (status, data, content type).
FROM_CALL = None


def _compile(template: str, params: dict[str, str]) -> re.Pattern[str]:
    parts = re.split(r"\{(\w+)\}", template)  # literal, kind, literal, kind, ...
    for kind in parts[1::2]:
        if kind not in params:
            raise ValueError(f"{template}: unknown parameter kind {{{kind}}}")
    return re.compile("".join(
        f"({params[part]})" if index % 2 else re.escape(part)
        for index, part in enumerate(parts)))


class RouteTable:
    """Rows compiled once, matched by method and path."""

    def __init__(self, rows: Iterable[Route], params: dict[str, str],
                 body_limits: dict[tuple[str, str], int] | None = None) -> None:
        self.rows: tuple[Route, ...] = tuple(rows)
        seen: set[tuple[str, str]] = set()
        for row in self.rows:
            if not isinstance(row, Route):
                raise ValueError(f"not a Route: {row!r}")
            if row.role not in {contract.OPEN, contract.ANY, contract.OVERSEER}:
                raise ValueError(f"{row.method} {row.path}: unknown role {row.role!r}")
            if (row.method, row.path) in seen:
                raise ValueError(f"{row.method} {row.path}: listed twice")
            seen.add((row.method, row.path))
        self._compiled = tuple((row, _compile(row.path, params)) for row in self.rows)
        self._body_limits = dict(body_limits or {})
        for key in self._body_limits:
            if key not in seen:
                raise ValueError(f"body limit for {key[0]} {key[1]}: no such row")

    def body_limit(self, row: Route) -> int:
        """The most body bytes this row accepts."""
        return self._body_limits.get((row.method, row.path), contract.DEFAULT_BODY_LIMIT)

    def _matching(self, method: str, path: str):
        """``(row, path parameters)`` for every row that covers this request, in table order."""
        for row, pattern in self._compiled:
            if row.method in (method, "*"):
                found = pattern.fullmatch(path)
                if found:
                    yield row, found.groups()

    def find(self, method: str, path: str) -> tuple[Route, tuple[str | None, ...]] | None:
        """The first row for this request, with its path parameters."""
        return next(self._matching(method, path), None)

    def methods(self, path: str) -> list[str]:
        """The methods some row accepts on this path (for 405 and its Allow header)."""
        return sorted({row.method for row, pattern in self._compiled if pattern.fullmatch(path)})


def table() -> RouteTable:
    """Every family's rows, with every family's parameter kinds."""
    return RouteTable(contract.all_routes(), contract.all_params(), contract.all_body_limits())


def call(row: Route, request: Request) -> tuple[int, object, str]:
    """Run a function row and return (status, payload, content type)."""
    result = row.call(request)
    if row.status is FROM_CALL:
        return result
    if row.ctype is FROM_CALL:
        data, ctype = result
        return row.status, data, ctype
    return row.status, result, row.ctype


def _served_by(call: Callable | str | None) -> str:
    if call is None:
        return "nothing (404)"
    if isinstance(call, str):
        return f"server: {call}"
    if call.__name__ == "<lambda>":
        return f"{call.__module__.removeprefix('src.')}:{call.__code__.co_firstlineno}"
    return f"{call.__module__.removeprefix('src.')}.{call.__name__}"


def format_table(rows: Iterable[Route] | None = None) -> str:
    """The table as text: method, path, who may call it, what answers it."""
    rows = table().rows if rows is None else tuple(rows)
    lines = [("METHOD", "PATH", "WHO", "ANSWERED BY")]
    lines += [(r.method, r.path, r.role, _served_by(r.call)) for r in rows]
    widths = [max(len(line[column]) for line in lines) for column in range(3)]
    return "\n".join("  ".join([*(cell.ljust(width) for cell, width in zip(line, widths)), line[3]])
                     for line in lines)
