"""``anyhow`` errors as ``main`` prints them (``Error: {msg}`` plus ``Caused by:``)."""

from __future__ import annotations


class CliError(Exception):
    """``anyhow::bail!`` / ``.context(..)``: a message and an optional cause line."""

    def __init__(self, message: str, cause: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.cause = cause


def report(error: BaseException) -> str:
    """Rust's ``Debug`` of an ``anyhow::Error`` returned from ``main``."""
    if isinstance(error, CliError) and error.cause is not None:
        return f"Error: {error.message}\n\nCaused by:\n    {error.cause}\n"
    return f"Error: {error}\n"


def os_error_text(err: OSError) -> str:
    """``std::io::Error``'s Display: ``No such file or directory (os error 2)``."""
    if err.errno is not None and err.strerror:
        return f"{err.strerror} (os error {err.errno})"
    return str(err)
