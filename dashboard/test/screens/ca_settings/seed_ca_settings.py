#!/usr/bin/env python3
"""Seed a scratch CA control through its own routes, for the ca-settings screenshots.

    python3 seed_ca_settings.py http://127.0.0.1:<port> <workspace dir>

Run it only against a control started with a temp CA_HOME, HOME and XDG dirs and a fake
keyring backend (never the real Secret Service): it saves a workspace, provider profiles,
harness settings, workspace overrides, budgets, a stored credential, a linked account, team
names and roles, and so a few settings audit rows. The credential value is a made-up test
string. Start that control with a PATH that holds no agent CLIs: GET
/ca/settings/harness-models runs the opencode, agy and grok CLIs it finds on PATH. Standard
library only; every call goes to the given loopback URL. The URL must be
http://127.0.0.1:<port> with nothing after the port; ports 8877, 8878 and 5555 (live servers
on this machine) are refused.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

LIVE_PORTS = frozenset({8877, 8878, 5555})

# A made-up value for the fake keyring; it is not a key for any service.
FAKE_SECRET = "sk-test-fake-value-for-screenshots"


def control_base(url: str) -> str:
    """``http://127.0.0.1:<port>`` for a scratch control URL; SystemExit for anything else."""
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError as err:
        raise SystemExit(f"not a control URL: {url} ({err})") from None
    if parts.scheme != "http" or parts.hostname != "127.0.0.1" or port is None:
        raise SystemExit(f"not a loopback control URL with a port: {url}")
    if parts.path not in ("", "/") or parts.query or parts.fragment or parts.username or parts.password:
        raise SystemExit(f"the control URL must end at the port: {url}")
    if port in LIVE_PORTS or port == 0:
        raise SystemExit(f"port {port} belongs to a live server on this machine; use a scratch control")
    return f"http://127.0.0.1:{port}"


def call(base: str, verb: str, path: str, body: dict | None = None) -> object:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, method=verb)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as err:
        raise SystemExit(f"{verb} {path}: HTTP {err.code} {err.read().decode('utf-8', 'replace')}") from None
    print(f"{verb} {path}: ok")  # never the body: one of them carries the fake credential
    return json.loads(raw) if raw else None


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    base, workspace = control_base(argv[1]), argv[2]

    call(base, "POST", "/ca/workspaces", {"name": "Demo workspace", "path": workspace})
    for agent in ("claude", "gemini", "grok"):
        call(base, "PATCH", "/ca/team", {"id": agent, "enrolled": True})
    call(base, "PATCH", "/ca/agents/display-name", {"agent_id": "claude", "display_name": "Claude Code"})
    call(base, "PATCH", "/ca/agents/role", {"agent_id": "claude", "role": "lead"})
    call(base, "PATCH", "/ca/agents/role", {"agent_id": "gemini", "role": "reviewer"})

    # Global defaults.
    call(base, "PUT", "/ca/settings/default-workspace", {"workspace": workspace})
    call(base, "PUT", "/ca/settings/default-session", {"workspace": None, "session": "main-chat"})
    call(base, "PATCH", "/ca/settings", {"workspace": None, "patch": {"backup_retention": 5}})
    call(base, "PUT", "/ca/settings/retention-days", {"workspace": None, "days": 90})

    # Provider profiles and harnesses.
    call(base, "POST", "/ca/settings/profiles", {"profile": {
        "name": "work", "provider": "claude", "model": None, "base_url": None,
        "secret": {"kind": "env_var", "name": "ANTHROPIC_API_KEY"}}})
    call(base, "POST", "/ca/settings/profiles", {"profile": {
        "name": "deepseek-direct", "provider": "deepseek", "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com", "secret": {"kind": "keychain", "id": "provider.deepseek.api_key"}}})
    for harness, capture, inject in (("claude", True, True), ("grok", False, True), ("opencode", True, False)):
        call(base, "PUT", "/ca/settings/harnesses", {"settings": {
            "harness": harness, "executable": harness, "workdir": None,
            "capture_polling": capture, "inject_permission": inject}})
    call(base, "PUT", "/ca/settings/harness-models/model", {"harness": "claude", "model": "opus"})
    call(base, "PUT", "/ca/settings/harness-models/effort", {"harness": "claude", "effort": "high"})
    call(base, "PUT", "/ca/settings/workspace-default-profile",
         {"workspace": workspace, "harness": "claude", "profile": "work"})

    # Workspace overrides.
    call(base, "PUT", "/ca/settings/default-session", {"workspace": workspace, "session": "demo-review"})
    call(base, "PATCH", "/ca/settings/orchestration",
         {"workspace": workspace, "patch": {"confirm_new_enrollment": False, "sandbox_strictness": "strict"}})
    call(base, "PUT", "/ca/settings/retention-days", {"workspace": workspace, "days": 30})
    call(base, "PUT", "/ca/settings/harness-models/workspace-model",
         {"workspace": workspace, "harness": "claude", "model": "sonnet"})

    # Wake policy and budgets.
    call(base, "PUT", "/ca/settings/standing-policy/allow-auto-wake", {"value": False})
    call(base, "PUT", "/ca/settings/agent-budgets", {"agent_id": "claude", "limit_units": 25.0})
    call(base, "PUT", "/ca/settings/agent-budgets", {"agent_id": "grok", "limit_units": 2.5})

    # Roles, a credential (fake keyring) and a linked account.
    call(base, "POST", "/ca/roles/assign", {"agent_id": "claude", "role_id": "cto"})
    call(base, "POST", "/ca/settings/credentials/set",
         {"field_id": "provider.deepseek.api_key", "value": FAKE_SECRET})
    call(base, "POST", "/ca/settings/credentials/accounts/link-cli",
         {"provider": "anthropic", "external_label": "demo@example.invalid"})

    # One creative bridge and one external server on, so the MCP tabs show written configs.
    call(base, "POST", "/ca/mcp/creative/set-enabled", {"workspace": workspace, "key": "coding-assistants-mcp-blender", "enabled": True})
    call(base, "POST", "/ca/mcp/external/set-enabled", {"workspace": workspace, "key": "perplexity", "enabled": True})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
