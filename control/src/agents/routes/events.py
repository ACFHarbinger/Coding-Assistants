"""``GET /ca/events``: the event stream as a cursor long-poll (plan D2; rules in control/README.md)."""

from __future__ import annotations

import math
import re

from src.agents import events
from src.agents.routes import ANY, JSON, Route
from src.shared.errors import JobError
from src.shared.request import Request

MAX_WAIT = 25.0
_AFTER = re.compile(r"\d{1,18}")
_WAIT = re.compile(r"\d{1,6}(?:\.\d{1,6})?")


def read(request: Request) -> tuple[int, dict, str]:
    """``(status, body, content type)``: 200 with events, or 410 when the cursor cannot go on."""
    log = events.log()
    after_text = request.q("after", None)
    wait_text = request.q("wait", None)
    boot_text = request.q("boot", None)
    wait = 0.0
    if wait_text is not None:
        if not _WAIT.fullmatch(wait_text):
            raise JobError("wait must be a number of seconds, 0 or more")
        wait = float(wait_text)
        if not math.isfinite(wait):
            raise JobError("wait must be a number of seconds, 0 or more")
        wait = min(wait, MAX_WAIT)
    if after_text is not None and not _AFTER.fullmatch(after_text):
        raise JobError("after must be a sequence number, 0 or more")
    try:
        if boot_text is not None and boot_text != log.boot:
            raise events.CursorGone("cursor is from another boot", log.oldest(), log.latest())
        if after_text is None:
            # No cursor: start from now.
            return 200, {"boot": log.boot, "events": [], "next": log.latest()}, JSON
        after = int(after_text)
        found = log.since(after, wait)
    except events.CursorGone as gone:
        return 410, {"error": str(gone), "boot": log.boot, "oldest": gone.oldest,
                     "latest": gone.latest}, JSON
    return 200, {"boot": log.boot, "events": found,
                 "next": found[-1]["seq"] if found else after}, JSON


ROUTES: tuple[Route, ...] = (
    # status and ctype None: read() returns all three.
    Route("GET", "/ca/events", ANY, read, None, None),
)
