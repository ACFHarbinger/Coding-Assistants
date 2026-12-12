"""Third-party stdio MCP servers (``crates/hub/src/mcp/external.rs`` and
``src-tauri/src/commands/settings/external_mcp.rs``).

The launcher (``npx``, ``pwm-mcp``, ``docker``) is written into the client configs as a bare
name, so the MCP client resolves it on its own ``PATH``; this process looks it up only to report
``launcherFound``. No credential is ever written into a config: Steam passes its two variables
with bare ``-e NAME``. ``authConfigured`` is a presence hint only: an API key is "configured"
when its variable is set in this process, a session login when its token file exists (the file
is never opened).
"""

from __future__ import annotations

import os
from typing import NamedTuple

from src.agents.mcp_config import McpServerEntry, registry
from src.agents.routes._body import with_hub
from src.agents.secret import env_value
from src.agents.store.hub import Hub
from src.agents.store.text import trim
from src.shared.errors import JobError

SUFFIX = "external"


class AuthKind(NamedTuple):
    """``none``, ``api_key`` (``env_var``), ``session_login`` (``setup_cmd``) or ``oauth`` (``setup_cmd``).

    ``oauth`` is a remote server that signs in through the client (Claude Code, Codex, ...): the token
    lives in that client's own store, so this process cannot tell whether it is signed in."""

    kind: str
    env_var: str | None = None
    setup_cmd: str | None = None

    def to_json(self) -> dict:
        if self.kind == "api_key":
            return {"kind": "api_key", "env_var": self.env_var}
        if self.kind in ("session_login", "oauth"):
            return {"kind": self.kind, "setup_cmd": self.setup_cmd}
        return {"kind": "none"}

    def configured(self) -> bool | None:
        if self.kind == "none":
            return True
        if self.kind == "api_key":
            value = env_value(self.env_var or "")
            return value is not None and bool(trim(value))
        return None


class ExternalServer(NamedTuple):
    key: str
    display_name: str
    command: str
    default_args: tuple[str, ...]
    auth: AuthKind
    docs_url: str
    notes: str
    auth_token_relpath: str | None
    launcher_aliases: tuple[str, ...]
    url: str | None = None  # a remote streamable-HTTP server; ``command`` is then empty and nothing is launched

    def auth_configured(self) -> bool | None:
        if self.auth.kind == "oauth":
            return None  # the client's own store holds the token; never looked for here
        if self.auth.kind == "session_login":
            home = os.environ.get("HOME")
            if self.auth_token_relpath is None or home is None:
                return False
            return token_file_exists_in(home, self.auth_token_relpath)
        return self.auth.configured()

    def launcher_probe_names(self) -> tuple[str, ...]:
        return (self.command, *self.launcher_aliases)


def token_file_exists_in(home: str, relpath: str) -> bool:
    """Whether ``home/relpath`` is a regular file; never opened."""
    return os.path.isfile(os.path.join(home, relpath))


CATALOG: tuple[ExternalServer, ...] = (
    ExternalServer(
        key="perplexity",
        display_name="Perplexity (API)",
        command="npx",
        default_args=("-y", "@perplexity-ai/mcp-server"),
        auth=AuthKind("api_key", env_var="PERPLEXITY_API_KEY"),
        docs_url="https://github.com/perplexityai/modelcontextprotocol",
        notes="Export PERPLEXITY_API_KEY in the shell that starts Claude Code / Gemini CLI. Coding Assistants "
              "never stores the key.",
        auth_token_relpath=None,
        launcher_aliases=(),
    ),
    ExternalServer(
        key="perplexity-web",
        display_name="Perplexity (subscription)",
        command="pwm-mcp",
        default_args=(),
        auth=AuthKind("session_login", setup_cmd="pwm login"),
        docs_url="https://github.com/jacob-bd/perplexity-web-mcp",
        notes="Quota-limited Perplexity subscription; the session token lasts ~30 days and then `pwm login` must "
              "be re-run. Coding Assistants never reads the token. Install: `uv tool install "
              "perplexity-web-mcp-cli`.",
        auth_token_relpath=".config/perplexity-web-mcp/token",
        launcher_aliases=("pwm",),
    ),
    ExternalServer(
        key="steam",
        display_name="Steam",
        command="docker",
        default_args=("run", "--rm", "-i", "-e", "STEAM_API_KEY", "-e", "STEAM_ID",
                      "ghcr.io/dsp/mcp-server-steam:latest"),
        auth=AuthKind("api_key", env_var="STEAM_API_KEY"),
        docs_url="https://github.com/dsp/mcp-server-steam",
        notes="Also requires STEAM_ID (the numeric SteamID64 to query) exported alongside STEAM_API_KEY in the "
              "shell that starts Claude Code / Gemini CLI / opencode. Coding Assistants never stores either value "
              "— the bare `-e NAME` form passes them from that shell's environment into the container without "
              "writing them into this workspace's config. Requires Docker and pulls "
              "ghcr.io/dsp/mcp-server-steam:latest on first use.",
        auth_token_relpath=None,
        launcher_aliases=(),
    ),
    ExternalServer(
        key="tripo",
        display_name="Tripo Studio (hosted 3D)",
        command="",
        default_args=(),
        auth=AuthKind("oauth", setup_cmd="claude mcp login tripo"),
        docs_url="https://github.com/Tripo-Developer/Tripo-Studio-MCP",
        notes="Hosted by Tripo: prompts and uploaded images leave this machine and generation spends Tripo "
              "credits. Sign in once per agent CLI (OAuth; Coding Assistants never sees or stores a token). "
              "A generated model is a draft until it has a provenance row and a licence check.",
        auth_token_relpath=None,
        launcher_aliases=(),
        url="https://msapi.tripo3d.ai/mcp",
    ),
)


def server(key: str) -> ExternalServer | None:
    return next((s for s in CATALOG if s.key == key), None)


def owned_keys() -> list[str]:
    return [s.key for s in CATALOG]


def entry_for(spec: ExternalServer) -> McpServerEntry:
    return McpServerEntry(spec.key, spec.command, spec.default_args, spec.url)


def apply_to_workspace(workspace: str, entries: list[McpServerEntry]) -> list[str]:
    """Make exactly ``entries`` the workspace's external servers."""
    return registry.apply_to_workspace(workspace, entries, owned_keys(),
                                       "external MCP registration requires an absolute workspace path")


def enabled_keys(hub: Hub, workspace: str) -> list[str]:
    return registry.enabled_keys(hub, workspace, SUFFIX, lambda key: server(key) is not None)


# ---------------------------------------------------------------------------- the Settings commands


def enabled_entries(enabled: list[str]) -> list[McpServerEntry]:
    """Every enabled server, whether or not this process can see its launcher."""
    return [entry_for(spec) for spec in (server(key) for key in enabled) if spec is not None]


def status_row(spec: ExternalServer, enabled: list[str]) -> dict:
    if spec.url is not None:  # remote: nothing to find on PATH; ``url`` is additive for older dashboards
        return {"key": spec.key, "displayName": spec.display_name, "docsUrl": spec.docs_url,
                "auth": spec.auth.to_json(), "authConfigured": spec.auth_configured(), "notes": spec.notes,
                "launcherFound": True, "launcherPath": None, "enabled": spec.key in enabled, "url": spec.url}
    resolved = next((p for p in map(registry.resolve_binary, spec.launcher_probe_names()) if p is not None), None)
    return {
        "key": spec.key,
        "displayName": spec.display_name,
        "docsUrl": spec.docs_url,
        "auth": spec.auth.to_json(),
        "authConfigured": spec.auth_configured(),
        "notes": spec.notes,
        "launcherFound": resolved is not None,
        "launcherPath": None if resolved is None else str(resolved),
        "enabled": spec.key in enabled,
    }


def build_status(workspace: str, enabled: list[str], written: list[str]) -> dict:
    return {"workspace": workspace, "servers": [status_row(s, enabled) for s in CATALOG],
            "writtenConfigs": written}


def status(workspace: str) -> dict:
    """``external_mcp_status``."""
    registry.require_absolute(workspace)
    return build_status(workspace, with_hub(lambda hub: enabled_keys(hub, workspace)), [])


def set_enabled(workspace: str, key: str, enabled: bool) -> dict:
    """``external_mcp_set_enabled``."""
    if server(key) is None:
        raise JobError(f"unknown external MCP server: {key}", 404)
    registry.require_absolute(workspace)

    def work(hub: Hub) -> list[str]:
        keys = set(enabled_keys(hub, workspace))
        if enabled:
            keys.add(key)
        else:
            keys.discard(key)
        registry.set_enabled_keys(hub, workspace, SUFFIX, keys)
        return sorted(keys, key=lambda k: k.encode("utf-8"))

    keys = with_hub(work)
    written = registry.store_call(lambda: apply_to_workspace(workspace, enabled_entries(keys)))
    return build_status(workspace, keys, written)


def reapply(workspace: str) -> dict:
    """``external_mcp_reapply``."""
    registry.require_absolute(workspace)
    keys = with_hub(lambda hub: enabled_keys(hub, workspace))
    written = registry.store_call(lambda: apply_to_workspace(workspace, enabled_entries(keys)))
    return build_status(workspace, keys, written)
