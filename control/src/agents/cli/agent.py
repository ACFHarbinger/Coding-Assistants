"""``ca agent`` (``agent/mod.rs``): identities, team roster, Agent Cards and avatars."""

from __future__ import annotations

import os
from pathlib import Path

from src.agents.cli.errors import CliError, os_error_text
from src.agents.cli.output import print_pretty, println
from src.agents.cli.serde_errors import SerdeError, check_agent_card
from src.agents.store import agents, avatars, team
from src.agents.store.text import trim

_MIMES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


def guess_image_mime(path: str) -> str:
    """By extension (ASCII case folded); anything else is ``application/octet-stream``."""
    name = os.path.basename(path)
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem:
        return "application/octet-stream"
    return _MIMES.get(ext.lower() if ext.isascii() else ext, "application/octet-stream")


def namespaced_id(agent_id: str, team_name: str | None) -> str:
    """``--team cross`` stores ``cross/<id>``; an id already under ``cross/`` is kept."""
    team_name = None if team_name is None else (trim(team_name) or None)
    if team_name is None:
        return agent_id
    if "/" in team_name:
        raise CliError("--team must not contain '/'")
    prefix, slash, _ = agent_id.partition("/")
    if not slash:
        return f"{team_name}/{agent_id}"
    if prefix == team_name:
        return agent_id
    raise CliError(f"id '{agent_id}' is already namespaced under '{prefix}', not '{team_name}'")


def _read_text(path: str) -> str:
    try:
        raw = Path(path).read_bytes()
    except OSError as err:
        raise CliError(os_error_text(err)) from None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise CliError("stream did not contain valid UTF-8") from None


def run(hub, _home, action, io) -> None:
    name, m = action
    out = io.stdout
    if name == "list":
        print_pretty(out, agents.list_agents(hub))
    elif name == "team":
        print_pretty(out, team.list_team_members(hub))
    elif name in ("enroll", "unenroll"):
        print_pretty(out, team.set_team_member(hub, m.get("id"), name == "enroll"))
    elif name == "register":
        full_id = namespaced_id(m.get("id"), m.get("team"))
        print_pretty(out, agents.register_agent(hub, full_id, m.get("name")))
    elif name == "register-card":
        text = _read_text(m.get("path"))
        try:
            card = check_agent_card(text)
        except SerdeError as err:
            raise CliError(str(err)) from None
        agents.upsert_agent_card(hub, m.get("agent"), card)
        println(out, f"registered card for {m.get('agent')}")
    elif name == "set-avatar":
        agent_id, path = m.get("agent_id"), m.get("path")
        try:
            data = Path(path).read_bytes()
        except OSError as err:
            raise CliError(f"failed to read {path}: {os_error_text(err)}") from None
        if not data:
            raise CliError(f"{path} is empty")
        filename = os.path.basename(path.rstrip("/")) if path.rstrip("/") else "avatar"
        mime = guess_image_mime(path)
        record = avatars.set_agent_avatar(hub, agent_id, filename or "avatar", mime, data)
        println(io.stderr, f"set avatar for {agent_id} ({len(data)} bytes, {mime}, {filename or 'avatar'})")
        print_pretty(out, record)
    elif name == "clear-avatar":
        record = avatars.clear_agent_avatar(hub, m.get("agent_id"))
        println(io.stderr, f"cleared avatar for {m.get('agent_id')}")
        print_pretty(out, record)
