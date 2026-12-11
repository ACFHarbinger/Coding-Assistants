"""``ca msg`` (``command/msg.rs``)."""

from __future__ import annotations

from src.agents.cli.errors import CliError
from src.agents.cli.helpers import require_human_authored, tagged_dispatch_workspace
from src.agents.cli.output import compact_sorted, print_pretty, println
from src.agents.store import messages, tagged


def run(hub, _home, action, io) -> None:
    name, m = action
    out = io.stdout
    if name == "send":
        kind = messages.parse_kind(m.get("kind"))
        if messages.requires_tagged_send(kind):
            raise CliError(f"kind {kind} must use `ca msg tag --wake` so enrollment and wake policy are recorded")
        args = (m.get("from"),)
        if m.get("to") == "team":
            records = messages.send_message_to_team(hub, *args, kind, m.get("body"), m.get("subject"),
                                                    m.get("workspace"), m.get("task"))
            print_pretty(out, records)
            return
        print_pretty(out, messages.send_message(hub, m.get("from"), m.get("to"), kind, m.get("body"),
                                                m.get("subject"), m.get("workspace"), m.get("task")))
    elif name == "tag":
        _tag(hub, m, io)
    elif name == "poll":
        print_pretty(out, messages.poll_messages(hub, m.get("to"), not m.get("no_ack")))
    elif name == "list":
        status = None if m.get("status") is None else messages.parse_status(m.get("status"))
        print_pretty(out, messages.list_messages(hub, m.get("to"), status))
    elif name == "channel":
        print_pretty(out, messages.list_channel_messages(hub, m.get("channel"), m.get("limit")))
    elif name == "read":
        print_pretty(out, messages.mark_read(hub, m.get("agent"), m.get("scope"), m.get("at")))
    elif name == "readers":
        print_pretty(out, messages.list_read_markers(hub, m.get("scope")))
    elif name == "memories":
        print_pretty(out, messages.list_message_memories(hub, m.get("message_id")))
    elif name == "status":
        status = messages.parse_status(m.get("status"))
        print_pretty(out, messages.set_message_status(hub, m.get("id"), status))
    elif name == "edit":
        require_human_authored(hub, m.get("from"), m.get("id"))
        print_pretty(out, messages.update_broadcast(hub, m.get("id"), m.get("body")))
    elif name == "delete":
        require_human_authored(hub, m.get("from"), m.get("id"))
        println(out, f'{{"deleted": {messages.delete_broadcast(hub, m.get("id"))}}}')


def _tag(hub, m, io) -> None:
    workspace = m.get("workspace")
    dispatch_workspace = tagged_dispatch_workspace(m.get("dispatch"), workspace)
    is_task, is_wake, body = bool(m.get("task")), bool(m.get("wake")), m.get("body")
    outcomes = tagged.send_tagged_message(hub, m.get("from"), m.get("to") or [], is_task, is_wake, body,
                                          m.get("subject"), workspace, m.get("task_id"), m.get("session"))
    if dispatch_workspace is not None:
        _dispatch(hub, outcomes, dispatch_workspace, m, is_task, is_wake, body, io)
    print_pretty(io.stdout, outcomes)


def _dispatch(hub, outcomes, workspace, m, is_task, is_wake, body, io) -> None:
    """Inject each accepted target through its harness; one JSON line per target on stderr."""
    from src.agents.cli.command import default_hub_home
    from src.agents.harness import inject
    from src.agents.settings.store import SettingsStore

    # SettingsStore::open(hub::default_hub_home()): CA_HOME or the default root, not --home.
    settings = SettingsStore.open(default_hub_home() / "settings.toml")
    for outcome in (o for o in outcomes if o["accepted"]):
        try:
            eff = settings.effective_harness(workspace, outcome["to_agent"])
            model, effort, workspace_kimi = eff.selected_model, eff.selected_effort, eff.selected_kimi_mode
        except Exception:  # noqa: BLE001 - Rust maps any settings error to "no selection"
            model = effort = workspace_kimi = None
        request = {
            "harness": outcome["to_agent"], "workspace": workspace, "session_id": m.get("session"),
            "message_id": outcome["message_id"], "body": body, "is_task": is_task, "is_wake": is_wake,
            "model": model, "effort": effort,
            # resolve_kimi_task_mode: the --kimi-mode flag wins over the workspace override.
            "kimi_mode": m.get("kimi_mode") if m.get("kimi_mode") is not None else workspace_kimi,
        }
        try:
            event = {"type": "harness_dispatch", "target": outcome["to_agent"], "message_id": outcome["message_id"],
                     "result": inject.inject_harness_with_store(hub, request), "error": None}
        except Exception as err:  # noqa: BLE001 - every failure is reported per target, as in Rust
            event = {"type": "harness_dispatch", "target": outcome["to_agent"], "message_id": outcome["message_id"],
                     "result": None, "error": str(err)}
        println(io.stderr, compact_sorted(event))
