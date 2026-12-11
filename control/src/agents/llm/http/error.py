"""Structured errors for direct HTTP model calls (``src-tauri/src/client/http/error.rs``).

``DirectHttpError`` is Rust's enum as one exception class: ``kind`` is the variant, ``str()``
is Rust's ``Display`` (what crossed into ``LLMClient``'s ``String`` error channel), and
``code()`` the stable code. Build one with the variant-named factories
(``DirectHttpError.Timeout()``, ``DirectHttpError.Api(message=...)``). It is a ``JobError``, so
a route that lets it through answers with its text and a status: 503 unauthenticated, 504
timeout, 409 cancelled, 502 otherwise.

``OpenAIError`` stands in for ``async_openai::error::OpenAIError``, the error type of the
chat-completions path in ``complete.py``; ``map_openai_error`` maps it as Rust does. Messages
never include the API key or the prompt.
"""

from __future__ import annotations

from src.shared.errors import JobError

UNAUTHENTICATED = "unauthenticated"
TRANSPORT = "transport"
TIMEOUT = "timeout"
API = "api"
INVALID_RESPONSE = "invalid_response"
CANCELLED = "cancelled"

_STATUS = {UNAUTHENTICATED: 503, TRANSPORT: 502, TIMEOUT: 504, API: 502, INVALID_RESPONSE: 502,
           CANCELLED: 409}


class DirectHttpError(JobError):
    """Failure class for an OpenAI-compatible ``chat/completions`` call."""

    def __init__(self, kind: str, text: str = "") -> None:
        if kind not in _STATUS:
            raise ValueError(f"unknown DirectHttpError kind {kind!r}")
        self.kind = kind
        self.text = text  # the variant's field: ``hint`` or ``message``; empty for unit variants
        super().__init__(self.display(), _STATUS[kind])

    # Variant constructors, named as Rust's.
    @classmethod
    def Unauthenticated(cls, hint: str) -> DirectHttpError:  # noqa: N802
        return cls(UNAUTHENTICATED, hint)

    @classmethod
    def Transport(cls, message: str) -> DirectHttpError:  # noqa: N802
        return cls(TRANSPORT, message)

    @classmethod
    def Timeout(cls) -> DirectHttpError:  # noqa: N802
        return cls(TIMEOUT)

    @classmethod
    def Api(cls, message: str) -> DirectHttpError:  # noqa: N802
        return cls(API, message)

    @classmethod
    def InvalidResponse(cls, message: str) -> DirectHttpError:  # noqa: N802
        return cls(INVALID_RESPONSE, message)

    @classmethod
    def Cancelled(cls) -> DirectHttpError:  # noqa: N802
        return cls(CANCELLED)

    @property
    def hint(self) -> str:
        return self.text

    @property
    def message(self) -> str:
        return self.text

    def code(self) -> str:
        return self.kind

    @classmethod
    def unavailable(cls, hint: str) -> DirectHttpError:
        return cls.Unauthenticated(hint)

    def is_retryable(self) -> bool:
        """Whether a fallback model in a gateway chain should be tried."""
        return self.kind in (TRANSPORT, TIMEOUT, API, INVALID_RESPONSE)

    def display(self) -> str:
        if self.kind == UNAUTHENTICATED:
            return self.text
        if self.kind == TRANSPORT:
            return f"OpenAI-compatible request failed ({self.text})"
        if self.kind == TIMEOUT:
            return "OpenAI-compatible request timed out. Check connectivity and retry."
        if self.kind == API:
            return f"OpenAI-compatible API error: {self.text}"
        if self.kind == INVALID_RESPONSE:
            return f"OpenAI-compatible response was invalid ({self.text})"
        return "Task cancelled"

    def __str__(self) -> str:
        return self.display()

    def __eq__(self, other: object) -> bool:
        return isinstance(other, DirectHttpError) and (self.kind, self.text) == (other.kind, other.text)

    def __hash__(self) -> int:
        return hash((self.kind, self.text))

    def __repr__(self) -> str:
        return f"DirectHttpError({self.kind!r}, {self.text!r})"


class OpenAIError(Exception):
    """``async_openai::error::OpenAIError``, as far as ``chat`` / ``chat_stream`` raise it.

    ``kind``: ``reqwest`` (``timeout`` and ``connect`` as reqwest's flags), ``api`` (``message``
    is ``api_error.message``), ``json_deserialize`` (``message`` is the parse error; the raw
    body is never kept), ``stream`` (``message`` is the ``StreamError`` display),
    ``invalid_argument``, ``file``.
    """

    def __init__(self, kind: str, message: str, *, timeout: bool = False, connect: bool = False,
                 status: int | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.timeout = timeout
        self.connect = connect
        self.status = status


def map_openai_error(error: OpenAIError) -> DirectHttpError:
    """``map_openai_error``."""
    if error.kind == "reqwest":
        if error.timeout:
            return DirectHttpError.Timeout()
        return DirectHttpError.Transport(error.message)
    if error.kind == "api":
        return DirectHttpError.Api(error.message)
    if error.kind == "stream":
        return DirectHttpError.Transport(error.message)
    # json_deserialize, invalid_argument, file save/read: the raw body stays out of the message.
    return DirectHttpError.InvalidResponse(error.message)
