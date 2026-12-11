"""Settings family: ``settings.toml`` reads and writes, standing policy, harness models.

| Tauri command | Route |
| --- | --- |
| ``settings_get_effective(workspace?)`` | ``GET /ca/settings/effective?workspace=`` |
| ``settings_get_load_status`` | ``GET /ca/settings/load-status`` |
| ``settings_list_profiles`` | ``GET /ca/settings/profiles`` |
| ``settings_list_harnesses(workspace?)`` | ``GET /ca/settings/harnesses?workspace=`` |
| ``settings_update`` | ``PATCH /ca/settings`` ``{workspace?, patch: {backup_retention?, control_host?, a2a_host?}}`` |
| ``settings_reset_field`` | ``POST /ca/settings/reset-field`` ``{workspace, field}`` |
| ``settings_set_default_workspace`` | ``PUT /ca/settings/default-workspace`` ``{workspace?}`` |
| ``settings_set_default_session`` | ``PUT /ca/settings/default-session`` ``{workspace?, session?}`` |
| ``settings_upsert_profile`` | ``POST /ca/settings/profiles`` ``{profile}`` |
| ``settings_rename_profile`` | ``POST /ca/settings/profiles/rename`` ``{from, to}`` |
| ``settings_remove_profile`` | ``DELETE /ca/settings/profiles?name=`` |
| ``settings_set_workspace_default_profile`` | ``PUT /ca/settings/workspace-default-profile`` ``{workspace, harness, profile}`` |
| ``settings_reset_workspace_default_profile`` | ``DELETE /ca/settings/workspace-default-profile?workspace=&harness=`` |
| ``settings_update_harness`` | ``PUT /ca/settings/harnesses`` ``{settings}`` |
| ``settings_update_orchestration`` | ``PATCH /ca/settings/orchestration`` ``{workspace?, patch}`` |
| ``settings_set_retention_days`` | ``PUT /ca/settings/retention-days`` ``{workspace?, days?}`` |
| ``settings_get_standing_policy`` | ``GET /ca/settings/standing-policy?workspace=`` |
| ``settings_set_confirm_wakes`` | ``PUT /ca/settings/standing-policy/confirm-wakes`` ``{value}`` |
| ``settings_set_allow_auto_wake`` | ``PUT /ca/settings/standing-policy/allow-auto-wake`` ``{value}`` |
| ``settings_list_agent_budgets`` | ``GET /ca/settings/agent-budgets`` |
| ``settings_set_agent_budget`` | ``PUT /ca/settings/agent-budgets`` ``{agent_id, limit_units}`` |
| ``settings_get_harness_model_options`` | ``GET /ca/settings/harness-models/options?harness=&refresh=`` |
| ``settings_get_all_harness_options`` | ``GET /ca/settings/harness-models?refresh=`` |
| ``settings_set_harness_model`` | ``PUT /ca/settings/harness-models/model`` ``{harness, model?}`` |
| ``settings_set_harness_effort`` | ``PUT /ca/settings/harness-models/effort`` ``{harness, effort?}`` |
| ``settings_set_workspace_harness_model`` | ``PUT /ca/settings/harness-models/workspace-model`` ``{workspace, harness, model}`` |
| ``settings_reset_workspace_harness_model`` | ``DELETE /ca/settings/harness-models/workspace-model?workspace=&harness=`` |
| ``settings_set_workspace_harness_effort`` | ``PUT /ca/settings/harness-models/workspace-effort`` ``{workspace, harness, effort}`` |
| ``settings_reset_workspace_harness_effort`` | ``DELETE /ca/settings/harness-models/workspace-effort?workspace=&harness=`` |
| (none: CA control's ``[network]`` hosts) | ``GET /ca/settings/network`` |
| (the TUI's ``[tui]`` toggles) | ``PATCH /ca/settings/tui`` ``{prefix_chord?, unicode_fallback?, bell_notification?, high_contrast?}`` |
| (the TUI's backup list) | ``GET /ca/settings/backups`` |
| (the TUI's backup restore) | ``POST /ca/settings/backups/restore`` ``{name}`` |
| (the TUI's quarantine) | ``POST /ca/settings/quarantine`` |
| (the TUI's workspace reset) | ``POST /ca/settings/danger/reset-workspace`` ``{workspace}``, in ``danger.py`` |

Every call opens the file again, as the Tauri commands did. A missing or broken file
still answers reads with the defaults; only load-status says why, and never with the path.
The write and policy commands are in ``src/agents/settings/commands.py``. A write changes
the store, saves (atomically, keeping a backup), adds one settings audit
row per changed field (field, scope and action as Rust names them) and answers as the
command did. A file that did not load is never overwritten: the save refusal is Rust's
text, which names the path. All rows are OVERSEER (settings, and the model probes run
processes). None of these commands emitted a Tauri event.

The TUI rows had no Tauri command: the TUI called ``SettingsStore`` itself. ``PATCH /ca/settings/tui``
answers the effective settings, refuses a field outside the four or of the wrong type (400, nothing
saved), and adds one ``tui.<field>`` audit row per field it changed. The backup list is file names,
newest first. A restore takes one of those names (never a path; a missing one is a 404), copies the
current file to the backups first when it loaded, and adds a ``settings.file`` audit row; it answers
the name. The quarantine moves a ``settings.toml`` that did not load to ``settings.toml.invalid.<stamp>``,
writes the defaults, audits the same way and answers the new file name (a file that loaded is a 409).
"""

from __future__ import annotations

from src.agents.routes import OVERSEER, Route
from src.agents.settings import SettingsStore, commands
from src.shared.request import Request


def _workspace(req: Request) -> str | None:
    return req.q("workspace", None)


def effective(req: Request) -> dict:
    return SettingsStore.open().effective(_workspace(req)).to_json()


def load_status(req: Request) -> dict:
    del req
    return SettingsStore.open().load.to_json()


def profiles(req: Request) -> list[dict]:
    del req
    return [profile.to_json() for profile in SettingsStore.open().list_profiles()]


def harnesses(req: Request) -> list[dict]:
    return [row.to_json() for row in SettingsStore.open().effective(_workspace(req)).harnesses]


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/settings/effective", OVERSEER, effective),
    Route("GET", "/ca/settings/load-status", OVERSEER, load_status),
    Route("GET", "/ca/settings/profiles", OVERSEER, profiles),
    Route("GET", "/ca/settings/harnesses", OVERSEER, harnesses),
) + commands.ROUTES
