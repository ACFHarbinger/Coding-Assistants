"""Standing policy and agent budgets as Settings shows them
(``src-tauri/src/commands/settings/standing_policy.rs``).

Nothing here is in ``settings.toml``: the wake gate stays in ``hub.db``'s
``meta.wake_policy`` and budgets in ``agent_budgets``, where every wake and budget path
reads them. Settings only composes the view and edits through the hub store.
"""

from __future__ import annotations

from src.agents.settings.model import EffectiveOrchestrationPolicy
from src.agents.store import budgets
from src.agents.store.hub import Hub


def snapshot(confirm_wakes: bool, allow_auto_wake: bool, orchestration: EffectiveOrchestrationPolicy) -> dict:
    """``StandingPolicySnapshot``, in its field order."""
    return {
        "confirm_wakes": confirm_wakes,
        "allow_auto_wake": allow_auto_wake,
        "orchestration": orchestration.to_json(),
    }


def list_agent_budgets(hub: Hub) -> list[dict]:
    """``HubStore::list_agent_budgets``: every budget, ``ORDER BY agent_id``.

    The budget store has no list function yet, so the ids are selected here and each row is
    read through ``budgets.get_budget``."""
    rows = hub.conn.execute("SELECT agent_id FROM agent_budgets ORDER BY agent_id").fetchall()
    found = (budgets.get_budget(hub, row[0]) for row in rows)
    return [budget for budget in found if budget is not None]
