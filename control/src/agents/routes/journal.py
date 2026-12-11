"""Journal route, ``/ca/journal`` (plan §5 row "messaging").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_append_journal`` | ``POST /ca/journal`` ``{agent, entry}`` | ANY |

Appends one entry to ``<data dir>/journals/<agent>/journal.md`` and returns that path. The
file is private to the agent and never enters SQLite. An agent id that would leave the
journals folder (``..``, an absolute path) is refused; Rust did not check.
"""

from __future__ import annotations

from src.agents.routes import ANY, Route
from src.agents.routes import _p6_body as b
from src.agents.store import journal
from src.shared.request import Request


def hub_append_journal(request: Request) -> str:
    data = b.body(request)
    agent = b.text(data, "agent")
    entry = b.text(data, "entry")
    return b.with_hub(lambda hub: str(journal.append_private_journal(hub, agent, entry)))


ROUTES = (Route("POST", "/ca/journal", ANY, hub_append_journal),)
