"""``ca preflight`` (``preflight.rs``): the read-only C13 owner-run inspector.

It never creates the hub, settings or anything under ``.agent/``: the hub is opened read-only
and only when ``hub.db`` already exists.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.agents.cli.errors import CliError
from src.agents.cli.helpers import audit_file_hash
from src.agents.cli.output import lossy, print_pretty
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub


def open_existing_read_only(home: Path) -> Hub:
    """``HubStore::open_existing_read_only``: no migration, no new files."""
    db = home / "hub.db"
    if not db.is_file():
        raise StoreError("not_found", f"no hub.db under {home}")
    try:
        conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5.0)
    except sqlite3.Error as err:
        raise StoreError("sqlite", str(err)) from err
    return Hub(conn, home)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def summarize_harness(row: dict) -> dict:
    socket = row["leader_socket"]
    return {
        "harness": row["harness"], "workspace": row["workspace"], "disk_session_id": row["disk_session_id"],
        "mode": row["mode"], "state": row["state"], "leader_socket": socket,
        "socket_present": None if socket is None else os.path.exists(socket),
        "managed_pid": row["managed_pid"], "pid_alive": row["pid_alive"], "writer_owner": row["writer_owner"],
        "writer_acquired_at": row["writer_acquired_at"],
    }


def _collect_files(directory: Path) -> list[Path]:
    files: list[Path] = []
    for entry in os.scandir(directory):
        path = Path(entry.path)
        if path.is_dir():
            files.extend(_collect_files(path))
        elif path.is_file():
            files.append(path)
    return files


def fallback_hashes(root: str, cwd: Path) -> list[dict]:
    """The Markdown-bus fallback files' digests; paths are shown as Rust joins them."""
    def entry(shown: str) -> dict:
        real = Path(shown) if os.path.isabs(shown) else cwd / shown
        return {"path": shown, "sha256": audit_file_hash(real) if real.is_file() else None}

    hashes = [entry(os.path.join(root, ".agent/cache/AGENT_BUS.md"))]
    messages = os.path.join(root, ".agent/messages")
    real_messages = Path(messages) if os.path.isabs(messages) else cwd / messages
    if real_messages.is_dir():
        try:
            found = sorted(_collect_files(real_messages), key=lambda p: p.parts)
        except OSError:
            found = []
        for path in found:
            relative = path.relative_to(real_messages)
            hashes.append(entry(os.path.join(messages, str(relative))))
    return hashes


def inspect(home: Path, workspace: str | None, session_id: str | None, cwd: Path) -> dict:
    if workspace is not None and not os.path.isabs(workspace):
        raise CliError("--workspace must be an absolute path")
    notes: list[str] = []
    try:
        hub = open_existing_read_only(home)
    except StoreError as err:
        notes.append(f"hub not opened: {err}")
        hub = None
    session = None
    team: list[str] = []
    harness_sessions: list[dict] = []
    if hub is not None:
        from src.agents.store import harness_sessions as hs, sessions, team as team_store

        try:
            team = [a["id"] for a in team_store.list_team_members(hub)]
            if session_id is not None:
                found = next((s for s in sessions.list_work_sessions(hub) if s["id"] == session_id), None)
                if found is None:
                    raise CliError(f"work session {session_id} was not found")
                session = {"id": found["id"], "name": found["name"], "members": found["member_ids"]}
            for row in hs.list_harness_sessions(hub):
                if workspace is not None and Path(row["workspace"]) != Path(workspace):
                    continue
                harness_sessions.append(summarize_harness(row))
        finally:
            hub.close()
    elif session_id is not None:
        raise CliError("--session requires an existing Hub database")
    return {
        "generated_at": utc_now(),
        "hub_home": str(home),
        "hub_present": hub is not None,
        "workspace": workspace,
        "session": session,
        "team": team,
        "harness_sessions": harness_sessions,
        "fallback_hashes": fallback_hashes(workspace if workspace is not None else ".", cwd),
        "notes": notes,
    }


def render_markdown(report: dict) -> str:
    out = ["## C13 preflight (ca preflight)\n\n",
           f"- **Date (UTC):** {report['generated_at']}\n",
           f"- **Hub home:** `{report['hub_home']}`\n",
           f"- **Hub present:** {'true' if report['hub_present'] else 'false'}\n",
           f"- **Workspace root (absolute):** "
           f"{report['workspace'] if report['workspace'] is not None else '(not provided; hashed cwd)'}\n"]
    session = report["session"]
    if session is not None:
        out.append(f"- **Named session id / title:** `{session['id']}` / {session['name']}\n")
        out.append(f"- **Session members:** {', '.join(session['members'])}\n")
    else:
        out.append("- **Named session id / title:** (not requested)\n")
    team = ", ".join(report["team"]) if report["team"] else "(none / hub missing)"
    out.append(f"- **Enrolled team:** {team}\n")
    out.append("\n### A. Preflight hashes\n\n**Before**\n\n")
    if not report["fallback_hashes"]:
        out.append("    (no .agent fallback files found)\n")
    for row in report["fallback_hashes"]:
        out.append(f"    {row['sha256'] if row['sha256'] is not None else 'MISSING'}  {row['path']}\n")
    out.append("\n### Registered harness sessions\n\n")
    if not report["harness_sessions"]:
        out.append("(none)\n")
    for row in report["harness_sessions"]:
        line = (f"- `{row['harness']}` workspace=`{row['workspace']}` thread=`{row['disk_session_id']}` "
                f"mode={row['mode']} state={row['state']}")
        if row["leader_socket"] is not None:
            line += f" socket=`{row['leader_socket']}` present={'true' if row['socket_present'] else 'false'}"
        if row["managed_pid"] is not None:
            line += f" pid={row['managed_pid']} alive={'true' if row['pid_alive'] else 'false'}"
        if row["writer_owner"] is not None:
            line += f" writer=`{row['writer_owner']}`"
            if row["writer_acquired_at"] is not None:
                line += f" acquired=`{row['writer_acquired_at']}`"
        out.append(line + "\n")
    if report["notes"]:
        out.append("\n### Notes\n\n")
        out.extend(f"- {note}\n" for note in report["notes"])
    out.append("\nThis inspector does **not** pass C13. Paste into the #113 evidence template after the live run.\n")
    return "".join(out)


def run(home: Path, workspace: str | None, session: str | None, as_json: bool, io) -> None:
    report = inspect(home, workspace, session, io.cwd)
    if as_json:
        print_pretty(io.stdout, report)
    else:
        io.stdout.write(lossy(render_markdown(report)))
        io.stdout.flush()
    if not report["hub_present"] and session is not None:
        raise CliError("--session requires an existing Hub database")
