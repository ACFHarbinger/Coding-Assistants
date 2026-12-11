"""Claude Channel and Grok leader routes, ``/ca/harness/claude-channel`` and ``/ca/harness/grok``
(plan lane P8 part 2).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``claude_channel_list_workspaces`` | ``GET /ca/harness/claude-channel/workspaces`` | ANY |
| ``claude_channel_rename_workspace`` | ``PATCH /ca/harness/claude-channel/workspaces`` ``{workspace, name}`` | OVERSEER |
| ``claude_channel_delete_workspace`` | ``DELETE /ca/harness/claude-channel/workspaces?workspace=`` | OVERSEER |
| ``claude_channel_is_connected`` | ``GET /ca/harness/claude-channel/connected?workspace=`` | OVERSEER |
| ``claude_channel_connect`` | ``POST /ca/harness/claude-channel/connect`` ``{workspace}`` | OVERSEER |
| ``hub_grok_leader_status`` | ``GET /ca/harness/grok/leader[?workspace=]`` | OVERSEER |
| ``hub_grok_list_live_sessions`` | ``GET /ca/harness/grok/live-sessions`` | OVERSEER |
| ``hub_grok_connect`` | ``POST /ca/harness/grok/connect`` ``{workspace, resume}`` | OVERSEER |

Rename and delete change the Channel config files and the Hub registration. ``connected``
runs ``ps`` and ``claude agents --json``; ``connect`` opens a terminal (and, for Grok, may
start ``grok agent leader``). The Grok reads look at ``~/.grok`` and the caller's workspace
path. ``claude_channel_connect`` answers ``null``.
"""

from __future__ import annotations

from dataclasses import asdict

from src.agents.claude_channel import grok, terminal, workspaces
from src.agents.claude_channel.context import Channel
from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _body as b
from src.shared.errors import JobError
from src.shared.request import Request

WORKSPACES = "/ca/harness/claude-channel/workspaces"


def channel_context() -> Channel:
    """The production ``Channel``; tests patch this to use fakes."""
    return Channel()


def _query_workspace(request: Request) -> str:
    workspace = b.query_text(request, "workspace")
    if workspace is None:
        raise JobError("workspace is required")
    return workspace


def claude_channel_list_workspaces(request: Request) -> list[dict]:
    return b.with_hub(workspaces.list_channel_workspaces)


def claude_channel_rename_workspace(request: Request) -> None:
    data = b.body(request)
    workspace, name = b.text(data, "workspace"), b.text(data, "name")
    b.with_hub(lambda hub: workspaces.rename_channel_workspace(hub, workspace, name))


def claude_channel_delete_workspace(request: Request) -> None:
    workspace = _query_workspace(request)
    ch = channel_context()
    b.with_hub(lambda hub: workspaces.delete_channel_workspace(hub, ch, workspace))


def claude_channel_is_connected(request: Request) -> bool:
    return terminal.is_channel_session_live(channel_context(), _query_workspace(request))


def claude_channel_connect(request: Request) -> None:
    workspace = b.text(b.body(request), "workspace")
    ch = channel_context()
    b.with_hub(lambda hub: terminal.launch_claude_channel_session(hub, ch, workspace))


def hub_grok_leader_status(request: Request) -> dict:
    return grok.grok_leader_status(channel_context(), b.query_text(request, "workspace"))


def hub_grok_list_live_sessions(request: Request) -> list[dict]:
    return [asdict(row) for row in grok.list_active_grok_sessions(channel_context())]


def hub_grok_connect(request: Request) -> dict:
    data = b.body(request)
    workspace = b.text(data, "workspace")
    resume = data.get("resume")
    if not isinstance(resume, bool):
        raise JobError("resume must be a boolean")
    ch = channel_context()
    return b.with_hub(lambda hub: grok.connect_grok_leader_session(hub, ch, workspace, resume))


ROUTES = (
    Route("GET", WORKSPACES, ANY, claude_channel_list_workspaces),
    Route("PATCH", WORKSPACES, OVERSEER, claude_channel_rename_workspace),
    Route("DELETE", WORKSPACES, OVERSEER, claude_channel_delete_workspace),
    Route("GET", "/ca/harness/claude-channel/connected", OVERSEER, claude_channel_is_connected),
    Route("POST", "/ca/harness/claude-channel/connect", OVERSEER, claude_channel_connect),
    Route("GET", "/ca/harness/grok/leader", OVERSEER, hub_grok_leader_status),
    Route("GET", "/ca/harness/grok/live-sessions", OVERSEER, hub_grok_list_live_sessions),
    Route("POST", "/ca/harness/grok/connect", OVERSEER, hub_grok_connect),
)
