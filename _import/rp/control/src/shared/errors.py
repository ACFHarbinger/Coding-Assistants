"""The error a control request ends with."""

from __future__ import annotations


class JobError(Exception):
    """A request the dashboard can refuse without a traceback."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status
