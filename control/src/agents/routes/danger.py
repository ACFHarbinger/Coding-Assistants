"""Danger and retention routes (plan §5 rows "settings, standing policy, danger" and
"messaging").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``settings_purge_workspace_transcript`` | ``POST /ca/settings/danger/purge-transcript`` ``{workspace}`` | OVERSEER |
| ``settings_purge_workspace_memories`` | ``POST /ca/settings/danger/purge-memories`` ``{workspace}`` | OVERSEER |
| ``settings_purge_workspace_data`` | ``POST /ca/settings/danger/purge-workspace`` ``{workspace}`` | OVERSEER |
| (the TUI's "reset workspace overrides") | ``POST /ca/settings/danger/reset-workspace`` ``{workspace}`` | OVERSEER |
| ``hub_purge_stale_memories`` | ``POST /ca/memory/purge-stale`` | OVERSEER |
| ``hub_age_out_short_term`` | ``POST /ca/memory/age-out`` ``{hours?}`` | OVERSEER |

The workspace purges hard-delete and write one approved ``settings`` audit row in the same
transaction; they answer the row count (``{messages, memories}`` for the combined purge).
The workspace is trimmed and must not be empty; it matches as given and as its canonical
path. ``hours`` defaults to 72; memories it marks stale stay until a purge.
"""

from __future__ import annotations

from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.settings import SettingsStore, commands
from src.agents.store import purge
from src.shared.errors import JobError
from src.shared.request import Request

DEFAULT_AGE_OUT_HOURS = 72


def _workspace(request: Request) -> str:
    try:
        return purge.workspace_path(b.text(b.body(request), "workspace"))
    except purge.EmptyWorkspace as err:
        raise JobError(str(err)) from err


def settings_purge_workspace_transcript(request: Request) -> int:
    workspace = _workspace(request)
    return b.with_hub(lambda hub: purge.purge_messages_in_workspace_with_audit(hub, workspace))


def settings_purge_workspace_memories(request: Request) -> int:
    workspace = _workspace(request)
    return b.with_hub(lambda hub: purge.purge_memories_in_workspace_with_audit(hub, workspace))


def settings_purge_workspace_data(request: Request) -> dict:
    workspace = _workspace(request)
    messages, memories = b.with_hub(lambda hub: purge.purge_workspace_data_with_audit(hub, workspace))
    return {"messages": messages, "memories": memories}


def settings_reset_workspace_overrides(request: Request) -> dict:
    workspace = b.text(b.body(request), "workspace")

    def work(store: SettingsStore) -> dict:
        store.reset_workspace_overrides(workspace)
        store.save()
        commands.audit_setting("workspace-overrides", workspace, "reset")
        return store.effective(workspace).to_json()

    return commands.run_on_store(work)


def hub_purge_stale_memories(_request: Request) -> int:
    return b.with_hub(purge.purge_stale_memories)


def hub_age_out_short_term(request: Request) -> int:
    hours = b.opt_int(b.body(request), "hours")
    hours = DEFAULT_AGE_OUT_HOURS if hours is None else hours
    return b.with_hub(lambda hub: purge.mark_short_term_stale_older_than(hub, hours))


ROUTES = (
    Route("POST", "/ca/settings/danger/purge-transcript", OVERSEER, settings_purge_workspace_transcript),
    Route("POST", "/ca/settings/danger/purge-memories", OVERSEER, settings_purge_workspace_memories),
    Route("POST", "/ca/settings/danger/purge-workspace", OVERSEER, settings_purge_workspace_data),
    Route("POST", "/ca/settings/danger/reset-workspace", OVERSEER, settings_reset_workspace_overrides),
    Route("POST", "/ca/memory/purge-stale", OVERSEER, hub_purge_stale_memories),
    Route("POST", "/ca/memory/age-out", OVERSEER, hub_age_out_short_term),
)
