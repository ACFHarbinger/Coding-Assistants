"""Per-endpoint API keys for an attached OpenAI-compatible service
(``src-tauri/src/client/endpoint_auth.rs``).

The vault slot is ``endpoint.`` plus the FNV-1a 64 hash of the validated address, as 16 hex
digits. Two roles on the same address share a key; another address is another slot. The key is
never returned.

**Seam.** The address check is ``validate_openai_compatible_endpoint``
(``client/endpoint_link.rs``, WHATWG URL parsing), which the endpoint-link lane owns and has
not ported. Until ``set_endpoint_validator`` installs it, every call here is a 501. A validator
takes the raw text and returns the trimmed address, or raises ``JobError`` with
``ENDPOINT_URL_ERROR``.
"""

from __future__ import annotations

from collections.abc import Callable

from src.agents import secret
from src.agents.secret.string import SecretString
from src.agents.store.text import trim
from src.shared.errors import JobError

KEY_PREFIX = "endpoint."
MAX_API_KEY_LEN = 4096
SAVE_FAILED = "Could not save the API key."
CLEAR_FAILED = "Could not clear the API key."
BAD_KEY = "Enter an API key without line breaks, or clear the saved key."

Validator = Callable[[str], str]


def _not_ported(raw: str) -> str:
    del raw
    raise JobError("not ported yet: validate_openai_compatible_endpoint", 501)


_validator: Validator = _not_ported


def set_endpoint_validator(validator: Validator | None) -> Validator:
    """Install the endpoint-link lane's validator (``None`` restores the 501); returns the old one."""
    global _validator
    previous, _validator = _validator, validator or _not_ported
    return previous


def fnv1a64(data: bytes) -> int:
    value = 0xCBF29CE484222325
    for byte in data:
        value ^= byte
        value = (value * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def endpoint_secret_key(endpoint: str) -> str:
    """The vault key for this exact validated address; an invalid address fails first."""
    validated = _validator(endpoint)
    return f"{KEY_PREFIX}{fnv1a64(validated.encode('utf-8')):016x}"


def http_api_key(require_hosted_openai_key: bool, api_base: str) -> SecretString | None:
    """Hosted OpenAI reads ``OPENAI_API_KEY``; any other base reads its own slot."""
    if require_hosted_openai_key:
        key = "OPENAI_API_KEY"
    else:
        try:
            key = endpoint_secret_key(api_base)
        except JobError:
            return None
    return secret.resolve(key)


def endpoint_credential_state(endpoint: str) -> dict:
    """``EndpointCredentialStatus``: ``{"is_set": bool}``."""
    return {"is_set": secret.secret_status(endpoint_secret_key(endpoint)).is_set}


def acceptable_api_key(value: str) -> bool:
    value = trim(value)
    return (bool(value) and len(value.encode("utf-8", "surrogatepass")) <= MAX_API_KEY_LEN
            and not any(c in "\0\n\r" for c in value))


def save_endpoint_api_key(endpoint: str, api_key: str) -> dict:
    key = endpoint_secret_key(endpoint)
    if not acceptable_api_key(api_key):
        raise JobError(BAD_KEY)
    try:
        secret.set_secret(key, trim(api_key))
    except secret.SecretError:
        raise JobError(SAVE_FAILED, 500) from None
    return endpoint_credential_state(endpoint)


def clear_endpoint_api_key(endpoint: str) -> dict:
    key = endpoint_secret_key(endpoint)
    try:
        secret.clear_secret(key)
    except secret.SecretError:
        raise JobError(CLEAR_FAILED, 500) from None
    return endpoint_credential_state(endpoint)
