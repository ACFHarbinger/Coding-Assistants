"""The server's routes: CA's contract table and Rogue Play's table, side by side.

``python -m src.main routes`` prints both.

CA's rows come from the family modules (``src.agents.routes``) and are compiled into a
``RouteTable`` when the server is built. The ``call`` of a CA row is one of three things:

* a function: called with a ``Request``;
* a name: a method of ``ControlHandler`` answers it (only ``/health``, which needs the server);
* ``None``: claimed although nothing answers it, so it ends in 404.

``status`` and ``ctype`` None mean the function returns them: ``(status, data, ctype)`` when
both are None, ``(data, ctype)`` when only ``ctype`` is.

Rogue Play's rows (``rp_table.ROUTES``) are matched by the module-level ``find``, ``claims``,
``handle``, ``overseer_route`` and ``overseer_read``, as in Rogue Play. They use the same
``Route`` tuple. A path under ``/ca/`` is CA's; the handler gives every other path to Rogue
Play's functions (see ``ControlHandler._dispatch``). If Rogue Play's handlers cannot be
imported, ``RP_UNAVAILABLE`` says why, ``ROUTES`` is empty and those paths answer 503.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from src.agents import routes as contract
from src.agents.routes import ANY, JSON, OPEN, OVERSEER, Route
from src.shared.request import Request

# As the content type: the function returns (data, content type).
# As the status and the content type: it returns (status, data, content type).
FROM_CALL = None
PNG = "image/png"

try:
    from src.server import rp_table
except Exception as exc:  # noqa: BLE001 - any failure to load a handler module is reported, not raised
    rp_table = None
    RP_UNAVAILABLE: str | None = f"{type(exc).__name__}: {exc}"
else:
    RP_UNAVAILABLE = None

if rp_table is not None:
    from src.server.rp_table import (  # noqa: F401
        _ALL_PATHS,
        _ALL_PREFIXES,
        _PARAMS,
        _READ_METHODS,
        _READ_PREFIXES,
        _WRITE_METHODS,
        _WRITE_PATHS,
        _WRITE_PREFIXES,
        _WRITE_SUFFIXES,
        BY_JOB_KIND,
        EXPORT_GRANT,
        JOB_TOKEN,
        OVERSEER_IN_ADAPTER,
        OVERSEER_READ,
        ROUTES,
    )
else:
    ROUTES: tuple[Route, ...] = ()
    _PARAMS: dict[str, str] = {}
    _ALL_PATHS = frozenset()
    _ALL_PREFIXES = _WRITE_PATHS = _WRITE_PREFIXES = _WRITE_SUFFIXES = ()
    _READ_PREFIXES = ()
    _WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
    _READ_METHODS = frozenset({"GET", "HEAD"})
    JOB_TOKEN = "job-token"
    OVERSEER_READ = "overseer-read"
    OVERSEER_IN_ADAPTER = "overseer (adapter)"
    EXPORT_GRANT = "overseer or dataset_export"
    BY_JOB_KIND = "any (overseer by job kind)"

# Every role a row may carry: CA's three and Rogue Play's other ways to say who may call it.
ROLES = frozenset({OPEN, ANY, OVERSEER, JOB_TOKEN, OVERSEER_READ, OVERSEER_IN_ADAPTER,
                   EXPORT_GRANT, BY_JOB_KIND})


def host_is_rogue_play() -> bool:
    """True when the host repository (``common.paths.repo_root()``) holds Rogue Play's ``pipeline/``."""
    from common.paths import repo_root

    return (repo_root() / "pipeline").is_dir()


def _compile(template: str, params: dict[str, str] | None = None) -> re.Pattern[str]:
    params = _PARAMS if params is None else params
    parts = re.split(r"\{(\w+)\}", template)  # literal, kind, literal, kind, ...
    for kind in parts[1::2]:
        if kind not in params:
            raise ValueError(f"{template}: unknown parameter kind {{{kind}}}")
    return re.compile("".join(
        f"({params[part]})" if index % 2 else re.escape(part)
        for index, part in enumerate(parts)))


_COMPILED = tuple((row, _compile(row.path)) for row in ROUTES)


def _matching(method: str, path: str):
    """``(row, path parameters)`` for every Rogue Play row that covers this request, in table order."""
    for row, pattern in _COMPILED:
        if row.method in (method, "*"):
            found = pattern.fullmatch(path)
            if found:
                yield row, found.groups()


def find(method: str, path: str) -> tuple[Route, tuple[str | None, ...]] | None:
    """The first Rogue Play row for this request, with its path parameters."""
    return next(_matching(method, path), None)


def claims(method: str, path: str) -> bool:
    """True when the request is a Rogue Play dashboard route, so ``handle()`` gets it."""
    return any(not isinstance(row.call, str) for row, _ in _matching(method, path))


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None, raw: bytes,
           image_name: str | None):
    """Return (status, payload, content_type), or None when nothing answers."""
    for row, args in _matching(method, path):
        if isinstance(row.call, str):
            continue
        if row.call is None:
            return None
        result = row.call(Request(args, query, body, raw, image_name))
        if row.status is FROM_CALL:
            return result
        if row.ctype is FROM_CALL:
            data, ctype = result
            return row.status, data, ctype
        return row.status, result, row.ctype
    return None


def overseer_route(method: str, path: str) -> bool:
    """True when the server must check the overseer role, and audit, before anything else."""
    if path in _ALL_PATHS or path.startswith(_ALL_PREFIXES):
        return True
    if method in _WRITE_METHODS and (path in _WRITE_PATHS or path.startswith(_WRITE_PREFIXES)
                                     or path.endswith(_WRITE_SUFFIXES)):
        return True
    return any(row.role == OVERSEER for row, _ in _matching(method, path))


def overseer_read(method: str, path: str) -> bool:
    """True for an overseer-only read that is not audited."""
    if method not in _READ_METHODS:
        return False
    return path.startswith(_READ_PREFIXES) or any(
        row.role == OVERSEER_READ for row, _ in _matching(method, path))


class RouteTable:
    """Rows compiled once, matched by method and path."""

    def __init__(self, rows: Iterable[Route], params: dict[str, str],
                 body_limits: dict[tuple[str, str], int] | None = None) -> None:
        self.rows: tuple[Route, ...] = tuple(rows)
        seen: set[tuple[str, str]] = set()
        for row in self.rows:
            if not isinstance(row, Route):
                raise ValueError(f"not a Route: {row!r}")
            if row.role not in ROLES:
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


def _prefix_defaults() -> list[str]:
    lines = ["", "Prefix defaults (they apply with or without a row; a trailing * is a prefix):"]
    for label, paths, prefixes, suffixes in (
        ("overseer, every method", _ALL_PATHS, _ALL_PREFIXES, ()),
        ("overseer, writes", _WRITE_PATHS, _WRITE_PREFIXES, _WRITE_SUFFIXES),
        ("overseer-read, reads", (), _READ_PREFIXES, ()),
    ):
        shown = [*sorted(paths), *(p + "*" for p in prefixes), *("*" + s for s in suffixes)]
        lines.append(f"  {label}: {' '.join(shown)}")
    return lines


def format_table(rows: Iterable[Route] | None = None) -> str:
    """The table as text: method, path, who may call it, what answers it.

    With ``rows``, just those (CA's form). Without, Rogue Play's rows, then CA's, then Rogue
    Play's prefix defaults."""
    if rows is None:
        shown_rows = (*ROUTES, *table().rows)
    else:
        shown_rows = tuple(rows)
    lines = [("METHOD", "PATH", "WHO", "ANSWERED BY")]
    lines += [(r.method, r.path, r.role, _served_by(r.call)) for r in shown_rows]
    widths = [max(len(line[column]) for line in lines) for column in range(3)]
    text = ["  ".join([*(cell.ljust(width) for cell, width in zip(line, widths)), line[3]])
            for line in lines]
    if rows is None:
        text += _prefix_defaults()
        if RP_UNAVAILABLE:
            text += ["", f"Rogue Play routes are not loaded: {RP_UNAVAILABLE}"]
    return "\n".join(text)
