"""Animated V-Tuber avatar routes (plan §5 row "avatar, vtuber"; the vtuber half, U17 / #307).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_set_agent_animated_avatar`` | ``PATCH /ca/agents/avatar/animated`` ``{agent_id, enabled, character}`` | OVERSEER |
| ``hub_test_vtuber_bridge`` | ``POST /ca/vtuber/test`` ``{base_url}`` | OVERSEER |
| ``hub_forward_vtuber_speech`` | ``POST /ca/vtuber/forward`` ``{agent_id, text, character, base_url}`` | OVERSEER |

Bodies use the commands' Rust parameter names. Setting the preference writes a settings audit
row, answers the updated ``AgentRecord`` and publishes ``hub:agents-changed`` (payload
``None``), as the Tauri command did. The test answers ``{available, endpoint, message}``
and the forward ``{forwarded, error}``.

The forward is OVERSEER too: in Rust only the desktop window could call it (agents had no path
to Tauri commands), and its caller picks a loopback URL to post to.
"""

from __future__ import annotations

from src.agents import events, vtuber
from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.shared.errors import JobError
from src.shared.request import Request

AGENTS_CHANGED = "hub:agents-changed"


def _bool(data: dict, key: str) -> bool:
    value = data.get(key)
    if not isinstance(value, bool):
        raise JobError(f"{key} must be a boolean")
    return value


def hub_set_agent_animated_avatar(request: Request) -> dict:
    body = b.body(request)
    agent_id = b.text(body, "agent_id")
    enabled = _bool(body, "enabled")
    character = b.opt_text(body, "character")
    updated = b.with_hub(lambda hub: vtuber.set_agent_animated_avatar(hub, agent_id, enabled, character))
    events.publish(AGENTS_CHANGED, None)
    return updated


def hub_test_vtuber_bridge(request: Request) -> dict:
    return vtuber.test_vtuber_bridge(b.opt_text(b.body(request), "base_url"))


def hub_forward_vtuber_speech(request: Request) -> dict:
    body = b.body(request)
    agent_id = b.text(body, "agent_id")
    text = b.text(body, "text")
    character = b.opt_text(body, "character")
    base_url = b.opt_text(body, "base_url")
    return vtuber.forward_vtuber_speech(agent_id, text, character, base_url)


ROUTES = (
    Route("PATCH", "/ca/agents/avatar/animated", OVERSEER, hub_set_agent_animated_avatar),
    Route("POST", "/ca/vtuber/test", OVERSEER, hub_test_vtuber_bridge),
    Route("POST", "/ca/vtuber/forward", OVERSEER, hub_forward_vtuber_speech),
)
