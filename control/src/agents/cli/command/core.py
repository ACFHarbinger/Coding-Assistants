"""The commands ``command/mod.rs`` runs inline: export, wake, journal, task, budget, audit."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from src.agents.cli.errors import CliError
from src.agents.cli.helpers import audit_file_hash, audit_process_context, path_join
from src.agents.cli.output import print_pretty, println
from src.agents.cli.serde_errors import SerdeError, check_steps
from src.agents.store import audit as audit_store
from src.agents.store import budgets, bus_entries, exports, journal as journal_store, sync_lock, tasks, wakes
from src.agents.store.tasks_steps import parse_steps_arg
from src.shared.errors import JobError


def export_markdown(hub, m, io) -> None:
    out = m.get("out")
    out_dir = None if out is None else Path(out)
    # The PathBuf as Rust builds it (out, else data_dir/markdown, then shared_memory.md).
    shown = path_join(out if out is not None else path_join(hub.data_dir, "markdown"), "shared_memory.md")
    if m.get("commit"):
        outcome = exports.export_markdown_git(hub, out_dir, m.get("message"))
        println(io.stdout, f"exported to {shown} "
                           f"({'committed' if outcome['committed'] else outcome['detail']})")
    else:
        exports.export_markdown(hub, out_dir)
        println(io.stdout, f"exported to {shown}")


def wake(hub, _home, action, io) -> None:
    name, m = action
    if name == "request":
        print_pretty(io.stdout, wakes.request_wake(hub, m.get("target"), m.get("reason"), m.get("message_id"),
                                                   bool(m.get("human_gate"))))
    elif name == "list":
        print_pretty(io.stdout, wakes.list_wakes(hub, m.get("target"), bool(m.get("pending_only"))))
    elif name == "resolve":
        status = m.get("status")
        if status not in ("delivered", "cancelled", "pending"):
            raise CliError(f"unknown wake status: {status}")
        wakes.set_wake_status(hub, m.get("id"), status)
        println(io.stdout, "ok")
    elif name == "policy":
        policy = wakes.get_wake_policy(hub)
        gate, auto = m.get("set_default_gate"), m.get("set_allow_auto")
        if gate is not None:
            policy["default_requires_human_gate"] = gate
        if auto is not None:
            policy["allow_auto_wake"] = auto
        if gate is not None or auto is not None:
            wakes.set_wake_policy(hub, policy)
        print_pretty(io.stdout, policy)


def journal(hub, _home, action, io) -> None:
    name, m = action
    if name == "append":
        if m.get("shared"):
            record = bus_entries.append_bus_entry(hub, m.get("agent"), m.get("topic"), m.get("entry"), m.get("issue"),
                                                  m.get("task"))
            print_pretty(io.stdout, record)
        else:
            journal_store.append_private_journal(hub, m.get("agent"), m.get("entry"))
            # data_dir.join("journals").join(agent).join("journal.md"), as given
            println(io.stdout, f"appended to {path_join(hub.data_dir, 'journals', m.get('agent'), 'journal.md')}")
    elif name == "list":
        flt = {"agent": m.get("agent"), "topic": m.get("topic"), "since": m.get("since"),
               "issue_ref": m.get("issue"), "task_id": m.get("task"), "limit": m.get("limit")}
        print_pretty(io.stdout, bus_entries.list_bus_entries(hub, flt))


def task(hub, _home, action, io) -> None:
    name, m = action
    out = io.stdout
    if name == "create":
        try:
            raw_steps = check_steps(m.get("steps"))
        except SerdeError as err:
            raise CliError(f"--steps JSON: {err}") from None
        try:
            steps = parse_steps_arg(raw_steps)
        except JobError as err:
            raise CliError(f"--steps JSON: {err}") from None
        print_pretty(out, tasks.create_task(hub, m.get("title"), m.get("workspace"), steps, m.get("max_parallel"),
                                            bool(m.get("require_approval"))))
    elif name == "list":
        print_pretty(out, tasks.list_tasks(hub, m.get("status")))
    elif name == "get":
        record = tasks.get_task(hub, m.get("id"))
        if record is None:
            raise CliError(f"task not found: {m.get('id')}")
        print_pretty(out, record)
    elif name == "advance":
        print_pretty(out, tasks.advance_task(hub, m.get("id"), m.get("from"), m.get("note")))
    elif name == "complete":
        print_pretty(out, tasks.complete_parallel_member(hub, m.get("id"), m.get("agent"), m.get("note")))
    elif name == "retry":
        print_pretty(out, tasks.retry_task(hub, m.get("id"), m.get("from"), m.get("note")))
    elif name == "cancel":
        print_pretty(out, tasks.cancel_task(hub, m.get("id")))


def budget(hub, _home, action, io) -> None:
    name, m = action
    out = io.stdout
    if name == "set":
        print_pretty(out, budgets.set_agent_budget(hub, m.get("agent"), m.get("limit")))
    elif name == "status":
        status = budgets.get_budget(hub, m.get("agent"))
        if status is None:
            raise CliError(f"no budget set for {m.get('agent')}")
        print_pretty(out, status)
    elif name == "spend":
        print_pretty(out, budgets.record_budget_usage(hub, m.get("agent"), m.get("amount")))
    elif name == "consume":
        print_pretty(out, budgets.try_consume_budget(hub, m.get("agent"), m.get("amount")))
    elif name == "pause":
        print_pretty(out, budgets.pause_for_budget(hub, m.get("agent"), m.get("task"), m.get("objective"),
                                                   m.get("completed"), m.get("missing"), m.get("delegate_to")))
    elif name == "resume":
        print_pretty(out, budgets.resume_agent(hub, m.get("agent")))


def audit(hub, _home, action, io) -> None:
    name, m = action
    conn = hub.conn
    if name == "watch":
        _watch(hub, m.get("root"), io)
    elif name == "pending":
        print_pretty(io.stdout, audit_store.list_audit_events(conn, True))
    elif name == "list":
        print_pretty(io.stdout, audit_store.list_audit_events(conn, False))
    elif name == "approve":
        if m.get("all"):
            for event in audit_store.list_audit_events(conn, True):
                audit_store.set_audit_status(conn, event["id"], "approved")
        else:
            if m.get("id") is None:
                raise CliError("provide an event id or --all")
            audit_store.set_audit_status(conn, m.get("id"), "approved")
        println(io.stdout, "approved")
    elif name == "quarantine":
        audit_store.set_audit_status(conn, m.get("id"), "quarantined")
        println(io.stdout, "quarantined")
    elif name == "verify":
        println(io.stdout, f"verified {audit_store.verify_audit_chain(conn)} audit events")


WATCH_INTERVAL = 0.5


def _snapshot(root: Path) -> dict[Path, tuple[int, int]]:
    seen: dict[Path, tuple[int, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            try:
                st = path.lstat()
            except OSError:
                continue
            seen[path] = (st.st_mtime_ns, st.st_size)
    return seen


def _watch(hub, root: str, io) -> None:
    """``audit watch``: record every change under ``root`` until interrupted.

    Rust uses the ``notify`` crate (inotify); the standard library has no file-event API, so
    this polls the tree every ``WATCH_INTERVAL`` seconds and reports created, modified and
    removed paths. A change that is undone between two polls is not seen.
    """
    sync_lock.ensure_mutable(hub.data_dir)
    real = Path(os.path.realpath(root, strict=True))
    if not real.is_dir():
        raise CliError(f"audit root is not a directory: {real}")
    println(io.stdout, f"watching {real} (Ctrl-C to stop)")
    before = _snapshot(real)
    argv = [sys.argv[0], *sys.argv[1:]]
    while True:
        time.sleep(WATCH_INTERVAL)
        after = _snapshot(real)
        changes = [(p, "created") for p in after if p not in before]
        changes += [(p, "modified") for p in after if p in before and after[p] != before[p]]
        changes += [(p, "removed") for p in before if p not in after]
        for path, operation in changes:
            relative = path.relative_to(real)
            event = audit_store.record_audit_event(hub, str(real), str(relative), operation,
                                                   audit_process_context(argv), audit_file_hash(path))
            println(io.stdout, f"{event['id']} {event['operation']} {event['path']}")
        before = after
