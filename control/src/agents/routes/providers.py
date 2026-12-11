"""Providers family: quotas and health (``commands/quota/quotas.rs``, ``commands/health/health.rs``).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_get_provider_quotas`` | ``GET /ca/providers/quotas`` | overseer |
| ``hub_refresh_provider_quota(agent_id)`` | ``POST /ca/providers/quotas/refresh`` | overseer |
| ``hub_get_provider_health`` | ``GET /ca/providers/health`` | any |
| ``hub_refresh_provider_health(agent_id)`` | ``POST /ca/providers/health/refresh`` | any |

Quota reads run ``codex``, ``agy`` and ``opencode`` (the last two cost a model turn when metered
probes are on), call provider APIs with stored credentials, may rewrite the Kimi token file and
write a ``quota.snapshot`` audit row, so they are overseer-only. Health reads only look at
``PATH``, credential files and the secret lookup, and are open to any account.
"""

from __future__ import annotations

from collections.abc import Callable

from src.agents.providers import health, quotas
from src.agents.providers.deps import Deps
from src.agents.routes import ANY, OVERSEER, Route
from src.shared.errors import JobError
from src.shared.request import Request

# Tests replace this with ``lambda: Deps.offline(tmp)``. The secret lookup is the environment
# until lane P10's credential store lands.
deps_factory: Callable[[], Deps] = Deps.live


def _agent_id(request: Request) -> str:
    body = request.body
    if not isinstance(body, dict):
        raise JobError("request body must be a JSON object")
    agent_id = body.get("agent_id")
    if not isinstance(agent_id, str):
        raise JobError("agent_id must be a string")
    return agent_id


def get_quotas(request: Request) -> list[dict]:
    del request
    return quotas.all_quotas(deps_factory())


def refresh_quota(request: Request) -> dict:
    agent_id = _agent_id(request)
    return quotas.refresh_quota(deps_factory(), agent_id)


def get_health(request: Request) -> list[dict]:
    del request
    return health.all_health(deps_factory())


def refresh_health(request: Request) -> dict:
    return health.probe(deps_factory(), _agent_id(request))


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/providers/quotas", OVERSEER, get_quotas),
    Route("POST", "/ca/providers/quotas/refresh", OVERSEER, refresh_quota),
    Route("GET", "/ca/providers/health", ANY, get_health),
    Route("POST", "/ca/providers/health/refresh", ANY, refresh_health),
)
