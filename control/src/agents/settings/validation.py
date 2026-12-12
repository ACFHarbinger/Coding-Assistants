"""Field validators, ported from ``crates/hub/src/settings/validation.rs``.

Each raises ``SettingsError`` with Rust's message, or returns the trimmed value Rust keeps.
"""

from __future__ import annotations

import ipaddress
from pathlib import PurePosixPath

from src.agents.settings import harness_ids
from src.agents.settings.model import (
    HarnessSettings,
    ProviderProfile,
    SecretReference,
    SettingsError,
)
from src.agents.settings.text import (
    ascii_lower,
    byte_len,
    is_ascii_alnum,
    is_ascii_alpha,
    split_whitespace,
    trim,
)

_SHELL_CHARS = set(";|&$`<>\n\r\0")


def validate_host(raw: object, key: str) -> str:
    """``network.<key>``: a plain IPv4 or IPv6 address (no brackets, zone or name), as the
    listeners' ``bind`` is checked. CA control's own key; Rust has no such field."""
    if not isinstance(raw, str):
        raise SettingsError(f"network.{key} must be a string")
    try:
        if "%" in raw:
            raise ValueError
        ipaddress.ip_address(raw)
    except ValueError:
        raise SettingsError(f"network.{key} must be an IP address") from None
    return raw


def normalize_workspace(workspace: str) -> str:
    """``normalize_workspace`` (``store/document.rs``): the trimmed path, never empty."""
    trimmed = trim(workspace)
    if not trimmed:
        raise SettingsError("workspace path must not be empty")
    return trimmed


def validate_profile_name(name: str) -> str:
    name = trim(name)
    if not name or byte_len(name) > 64:
        raise SettingsError("profile name must be 1..=64 characters")
    if not all(is_ascii_alnum(ch) or ch in "._-" for ch in name):
        raise SettingsError("profile name may contain only letters, digits, '.', '_' and '-'")
    reject_secret_looking(name, "profile name")
    return name


def validate_provider(provider: str) -> str:
    """The canonical harness id; aliases such as ``anthropic`` collapse to ``claude``."""
    try:
        return harness_ids.parse_harness(provider)
    except ValueError as err:
        raise SettingsError(str(err)) from None


def validate_secret(secret: SecretReference) -> None:
    if secret.kind == "keychain":
        ref = trim(secret.ref or "")
        if not ref or byte_len(ref) > 128:
            raise SettingsError("keychain id must be 1..=128 characters")
        reject_secret_looking(ref, "keychain id")
    elif secret.kind == "env_var":
        ref = trim(secret.ref or "")
        if (
            not ref
            or not (is_ascii_alpha(ref[0]) or ref[0] == "_")
            or not all(is_ascii_alnum(ch) or ch == "_" for ch in ref)
        ):
            raise SettingsError("environment variable name must look like FOO_BAR, not a value")


def validate_executable(executable: str) -> str:
    executable = trim(executable)
    if not executable:
        raise SettingsError("executable must not be empty")
    if len(split_whitespace(executable)) != 1 or any(ch in _SHELL_CHARS for ch in executable):
        raise SettingsError("executable must be a single program name or path, not a shell command")
    return executable


def validate_workdir(workdir: str) -> str:
    workdir = trim(workdir)
    if not workdir:
        raise SettingsError("workdir must not be empty")
    if not PurePosixPath(workdir).is_absolute():
        raise SettingsError("workdir must be an absolute path")
    if "\0" in workdir or "\n" in workdir:
        raise SettingsError("workdir contains invalid characters")
    return workdir


def validate_profile(profile: ProviderProfile) -> None:
    validate_profile_name(profile.name)
    validate_provider(profile.provider)
    if profile.model is not None:
        reject_secret_looking(profile.model, "model")
    if profile.base_url is not None:
        reject_secret_looking(profile.base_url, "base_url")
        if not (profile.base_url.startswith("https://") or profile.base_url.startswith("http://")):
            raise SettingsError("base_url must be an http(s) URL")
    validate_secret(profile.secret)


def validate_harness(settings: HarnessSettings) -> None:
    validate_provider(settings.harness)
    validate_executable(settings.executable)
    if settings.workdir is not None:
        validate_workdir(settings.workdir)


def reject_secret_looking(value: str, field: str) -> None:
    lower = ascii_lower(value)
    if any(marker in lower for marker in ("sk-", "bearer ", "api_key=", "token=")) or "\n" in value:
        raise SettingsError(
            f"{field} contains secret-like content or newline; keep secrets in keychain or env vars"
        )
