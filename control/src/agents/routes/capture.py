"""Harness transcript capture routes, ``/ca/harness/<harness>/capture`` (plan lane P8 part 2).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_capture_<harness>_session`` (10) | ``POST /ca/harness/<harness>/capture`` ``{workspace, <harness>_session_id, hub_session_id}`` | OVERSEER |
| ``hub_record_harness_capture`` | ``POST /ca/harness/captures`` ``{harness, agent_id, session_id, body, workspace}`` | ANY |

``<harness>`` is one of claude, codex, cursor, gemini, grok, muse, qwen, vibe, kimi, hermes.
A poll reads the harness's own transcript files under the server user's home (and Hermes runs
``hermes sessions export``), so it is OVERSEER. It answers the ``<Harness>CaptureOutcome``
``{transcript_found, scanned, captured}``. ``hub_record_harness_capture`` answers the new
message, or ``null`` for text already captured.
"""

from __future__ import annotations

from src.agents.harness import capture as cap
from src.agents.harness.capture.context import Capture
from src.agents.routes import ANY, MAX_BODY_LIMIT, OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.harness.capture.record import record_harness_capture
from src.shared.request import Request

CAPTURES_PATH = "/ca/harness/captures"


def capture_context() -> Capture:
    """The production ``Capture``; tests patch this to point at temp homes and fakes."""
    return Capture()


def _poll(harness: str):  # noqa: ANN202
    def hub_capture_session(request: Request) -> dict:
        data = b.body(request)
        workspace = b.text(data, "workspace")
        disk_session_id = b.opt_text(data, f"{harness}_session_id")
        hub_session_id = b.opt_text(data, "hub_session_id")
        cx = capture_context()
        return b.with_hub(lambda hub: cap.capture(hub, cx, harness, workspace, disk_session_id, hub_session_id))

    hub_capture_session.__name__ = f"hub_capture_{harness}_session"
    return hub_capture_session


def hub_record_harness_capture(request: Request) -> dict | None:
    data = b.body(request)
    harness, agent_id, body = b.text(data, "harness"), b.text(data, "agent_id"), b.text(data, "body")
    session_id, workspace = b.opt_text(data, "session_id"), b.opt_text(data, "workspace")
    return b.with_hub(lambda hub: record_harness_capture(hub, harness, agent_id, session_id, body, workspace))


ROUTES = (
    *(Route("POST", f"/ca/harness/{harness}/capture", OVERSEER, _poll(harness)) for harness in cap.HARNESSES),
    Route("POST", CAPTURES_PATH, ANY, hub_record_harness_capture),
)

# A captured assistant turn can be long; the same ceiling as attachments.
BODY_LIMITS = {("POST", CAPTURES_PATH): MAX_BODY_LIMIT}
