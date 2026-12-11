#!/usr/bin/env python3
"""Seed a scratch CA control through its own routes, for the lane S2 screenshots.

    python3 seed_s2_screens.py http://127.0.0.1:<port> <workspace dir>

Run it only against a control started with a temp CA_HOME (and HOME): it writes tasks,
metrics, budgets, wakes, tagged sends, a workspace and team enrolments. Start that control
with a PATH that holds no agent CLIs (claude, codex, gemini, agy, ...): the ca-ops Usage tab
reads GET /ca/providers/quotas, and control runs any quota CLI it finds on PATH. Standard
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
    print(f"{verb} {path}: ok")
    return json.loads(raw) if raw else None


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    base, workspace = control_base(argv[1]), argv[2]

    # Hand-offs open approval gates under the default policy; the Rust golden script turns the
    # gate off first as well. The policy goes back to the default at the end.
    call(base, "PUT", "/ca/wakes/policy", {"policy": {"default_requires_human_gate": False, "allow_auto_wake": True}})
    for agent in ("claude", "gemini"):
        call(base, "PATCH", "/ca/team", {"id": agent, "enrolled": True})
    call(base, "POST", "/ca/workspaces", {"name": "Demo workspace", "path": workspace})

    linear = call(base, "POST", "/ca/tasks", {"args": {
        "title": "Port the quota parser", "workspace": workspace,
        "steps": [{"agent": "claude", "instruction": "Draft the port", "max_retries": 1},
                  {"agent": "gemini", "instruction": "Review the port", "max_retries": 1}],
        "max_parallel": None, "require_human_approval": False}})
    call(base, "POST", "/ca/tasks/advance", {"id": linear["id"], "from": None, "note": "start"})
    call(base, "POST", "/ca/tasks/advance", {"id": linear["id"], "from": "claude", "note": "port drafted"})
    call(base, "POST", "/ca/tasks/retry", {"id": linear["id"], "from": "gemini", "note": "tests fail on 3.12"})

    parallel = call(base, "POST", "/ca/tasks", {"args": {
        "title": "Screens for the overview", "workspace": None,
        "steps": [{"agent": "claude", "instruction": "Overview tab", "parallel_group": "g1"},
                  {"agent": "grok", "instruction": "Activity tab", "parallel_group": "g1"},
                  {"agent": "gemini", "instruction": "Merge both"}],
        "max_parallel": 2, "require_human_approval": False}})
    call(base, "POST", "/ca/tasks/advance", {"id": parallel["id"], "from": "human", "note": "go"})
    call(base, "POST", "/ca/tasks/complete-member", {"id": parallel["id"], "agent": "claude", "note": "overview done"})

    call(base, "POST", "/ca/tasks", {"args": {
        "title": "Write the release notes", "workspace": workspace,
        "steps": [{"agent": "gemini", "instruction": "Draft notes"}],
        "max_parallel": None, "require_human_approval": True}})

    for agent, lines, tokens, cached, chars in (("claude", 1240, 48210, 12800, 91000),
                                                ("gemini", 310, 22050, 4100, 30500),
                                                ("grok", 75, 9800, 0, 7200)):
        call(base, "POST", "/ca/metrics", {"agent": agent, "lines_written": lines, "tokens_used": tokens,
                                           "tokens_cached": cached, "output_chars": chars})

    call(base, "POST", "/ca/messages/tagged", {"from": "human", "to": ["claude"], "is_task": True, "is_wake": False,
                                               "body": "/goal port the scorecard tab"})
    call(base, "POST", "/ca/messages/tagged", {"from": "human", "to": ["gemini"], "is_task": False, "is_wake": True,
                                               "body": "review the overview screen"})
    call(base, "POST", "/ca/messages", {"from": "claude", "to": "gemini", "body": "Overview tab is ready for review."})

    first = call(base, "POST", "/ca/wakes", {"target": "grok", "reason": "Activity tab review", "human_gate": True})
    call(base, "POST", "/ca/wakes", {"target": "gemini", "reason": "Merge the screens", "human_gate": True})
    call(base, "POST", f"/ca/wakes/{first['id']}/resolve", {"status": "delivered"})
    call(base, "POST", "/ca/wakes", {"target": "claude", "reason": "Fix the 3.12 test", "human_gate": True})
    # Budgets last: a spent budget pauses its agent and blocks new wakes.
    for agent, limit, used in (("claude", 100, 42), ("gemini", 50, 41), ("grok", 10, 10)):
        call(base, "POST", "/ca/budget", {"agent": agent, "limit": limit})
        call(base, "POST", "/ca/budget/usage", {"agent": agent, "amount": used})
    call(base, "PUT", "/ca/wakes/policy", {"policy": {"default_requires_human_gate": True, "allow_auto_wake": True}})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
