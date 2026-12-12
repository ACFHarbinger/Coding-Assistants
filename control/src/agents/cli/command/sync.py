"""``ca sync`` (``command/sync.rs``): owner-started cloud sync over the local drive."""

from __future__ import annotations

from pathlib import Path

from src.agents.cli.errors import CliError
from src.agents.cli.output import print_pretty, println
from src.agents.store import sync_lock
from src.agents.store.hub import hub_schema_version
from src.agents.sync import history, ops, plan, review, tombstone, trust
from src.agents.sync.types import parse_device_id


def run(hub, _home, action, io) -> None:
    name, m = action
    home = Path(hub.data_dir)
    schema = hub_schema_version(hub.conn)
    out = io.stdout
    if name == "preview":
        print_pretty(out, plan.build_plan(home, schema, "preview"))
    elif name in ("up", "down", "sync", "retry"):
        print_pretty(out, plan.run_locked(home, schema, name))
    elif name == "cancel":
        sync_lock.release(home)
        println(out, '{"cancelled":true}')
    elif name == "conflicts":
        print_pretty(out, review.list_conflicts(home))
    elif name == "resolve":
        choice = review.parse_choice(m.get("choice"))
        print_pretty(out, review.apply_choice(hub, m.get("slug"), choice))
    elif name == "tombstones":
        print_pretty(out, tombstone.list_tombstones(home))
    elif name == "expired":
        print_pretty(out, tombstone.expired_cleanup_candidates(home))
    elif name == "purge-expired":
        if not m.get("confirm"):
            raise CliError("purge-expired requires --confirm")
        print_pretty(out, tombstone.purge_expired(hub, [], True))
    elif name == "devices":
        print_pretty(out, trust.list_trust(home))
    elif name in ("register", "revoke", "trust"):
        device = parse_device_id(m.get("id"))
        change = {"register": trust.register, "revoke": trust.revoke, "trust": trust.retrust}[name]
        print_pretty(out, change(home, device))
    elif name == "history":
        print_pretty(out, history.list_history(home))
    elif name == "diagnostics":
        print_pretty(out, history.export_diagnostics(home))
    elif name == "limits":
        print_pretty(out, ops.ensure_limits(home))
