"""Shared bits of ``ca telegram`` and ``ca discord``: loading ``src.agents.remote`` (lane P15)."""

from __future__ import annotations

import importlib

from src.shared.errors import JobError


def load(module: str):
    """Import ``src.agents.remote`` (or a submodule) when a command needs it, not before."""
    try:
        return importlib.import_module(module)
    except ModuleNotFoundError as err:
        if err.name is not None and (module == err.name or module.startswith(err.name + ".")):
            raise JobError(f"not ported yet: {module}", 501) from None
        raise


def field(record: object, name: str) -> object:
    """A ``BoundUser`` field, whether the port returns objects or dicts."""
    return record.get(name) if isinstance(record, dict) else getattr(record, name)


def expose(token: object) -> str:
    """``SecretString::expose``: a plain string passes through."""
    exposer = getattr(token, "expose", None)
    return exposer() if callable(exposer) else str(token)


def bound_users(bindings) -> list:
    users = bindings.bound_users
    return list(users() if callable(users) else users)


def bot_token(module) -> object:
    """``module.resolve_bot_token()`` with ``CA_HOME`` as the caller had it.

    Rust's file secret backend lives under ``default_hub_home()`` (``CA_HOME``), not ``--home``.
    """
    from src.agents.cli.command import caller_ca_home

    with caller_ca_home():
        return module.resolve_bot_token()
