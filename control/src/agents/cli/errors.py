"""``anyhow`` errors as ``main`` prints them (``Error: {msg}`` plus ``Caused by:``)."""

from __future__ import annotations

import sqlite3

from src.agents.store.errors import StoreError


class CliError(Exception):
    """``anyhow::bail!`` / ``.context(..)``: a message and an optional cause line."""

    def __init__(self, message: str, cause: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.cause = cause


def report(error: BaseException) -> str:
    """Rust's ``Debug`` of an ``anyhow::Error`` returned from ``main``.

    One cause prints unnumbered; two or more print as ``0: ..``, ``1: ..``.
    """
    message, chain = str(error), []
    if isinstance(error, CliError):
        message = error.message
        if error.cause is not None:
            chain = [error.cause]
    elif isinstance(error, StoreError):
        message, chain = store_error_chain(error)
    if not chain:
        return f"Error: {message}\n"
    if len(chain) == 1:
        return f"Error: {message}\n\nCaused by:\n    {chain[0]}\n"
    lines = "".join(f"    {i}: {cause}\n" for i, cause in enumerate(chain))
    return f"Error: {message}\n\nCaused by:\n{lines}"


def store_error_chain(error: StoreError) -> tuple[str, list[str]]:
    """``HubError``'s Display and ``source()`` chain.

    ``Sqlite`` and ``Io`` wrap the library error (``#[from]``), so it is the first cause; a
    ``rusqlite::Error::SqliteFailure`` adds the ``libsqlite3_sys::Error`` behind it. ``Invalid``
    and ``NotFound`` have no source. The cause is read from ``__cause__`` / ``__context__``.
    """
    inner = error.__cause__ or error.__context__
    if error.kind == "io":
        text = os_error_text(inner) if isinstance(inner, OSError) else error.message
        return f"io: {text}", [text]
    if error.kind == "sqlite":
        chain = [error.message]
        code = getattr(inner, "sqlite_errorcode", None) if isinstance(inner, sqlite3.Error) else None
        if isinstance(code, int):
            chain.append(f"Error code {code}: {sqlite_errstr(code)}")
        return str(error), chain
    return str(error), []


# sqlite3ErrStr's table, which libsqlite3-sys 0.39's ``code_to_str`` reads via sqlite3_errstr.
_ERRSTR = (
    "not an error", "SQL logic error", None, "access permission denied", "query aborted",
    "database is locked", "database table is locked", "out of memory",
    "attempt to write a readonly database", "interrupted", "disk I/O error",
    "database disk image is malformed", "unknown operation", "database or disk is full",
    "unable to open database file", "locking protocol", None, "database schema has changed",
    "string or blob too big", "constraint failed", "datatype mismatch",
    "bad parameter or other API misuse", None, "authorization denied", None,
    "column index out of range", "file is not a database", "notification message", "warning message",
)


def sqlite_errstr(code: int) -> str:
    """``sqlite3_errstr(code)`` for an extended result code."""
    special = {516: "abort due to ROLLBACK", 100: "another row available", 101: "no more rows available"}
    if code in special:
        return special[code]
    primary = code & 0xFF
    text = _ERRSTR[primary] if 0 <= primary < len(_ERRSTR) else None
    return text or "unknown error"


def os_error_text(err: OSError) -> str:
    """``std::io::Error``'s Display: ``No such file or directory (os error 2)``."""
    if err.errno is not None and err.strerror:
        return f"{err.strerror} (os error {err.errno})"
    return str(err)
