"""Agent usage metric routes, ``/ca/metrics`` (plan §5 row "workflow tasks, budgets, metrics").

| Tauri command | Route |
| --- | --- |
| ``hub_list_agent_metrics`` | ``GET /ca/metrics`` |
| ``hub_record_agent_metrics`` | ``POST /ca/metrics`` ``{agent, lines_written, tokens_used, tokens_cached, output_chars}`` |
"""

from __future__ import annotations

from src.agents.routes import ANY, Route
from src.agents.routes.tasks import I64, body_of, int_arg, text_arg, with_hub
from src.agents.store import metrics
from src.shared.request import Request

COUNTERS = ("lines_written", "tokens_used", "tokens_cached", "output_chars")


def hub_list_agent_metrics(_request: Request) -> list[dict]:
    return with_hub(metrics.list_agent_metrics)


def hub_record_agent_metrics(request: Request) -> dict:
    body = body_of(request)
    agent = text_arg(body, "agent")
    lines, used, cached, chars = (int_arg(body, key, *I64) for key in COUNTERS)
    return with_hub(lambda hub: metrics.record_agent_metrics(hub, agent, lines, used, cached, chars))


ROUTES = (
    Route("GET", "/ca/metrics", ANY, hub_list_agent_metrics),
    Route("POST", "/ca/metrics", ANY, hub_record_agent_metrics),
)
