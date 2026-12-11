"""The step every adapter ends with: record each extracted text as a harness capture."""

from __future__ import annotations

from collections.abc import Iterable

from src.agents.harness.capture import files
from src.agents.harness.capture.record import record_harness_capture
from src.agents.store.hub import Hub


def record_texts(hub: Hub, harness: str, agent_id: str, hub_session_id: str | None,
                 texts: Iterable[str], workspace: str) -> list[dict]:
    """``record_harness_capture`` for each text; the new ``MessageRecord``s, repeats left out."""
    captured = []
    for text in texts:
        record = record_harness_capture(hub, harness, agent_id, hub_session_id, text, files.lossy(workspace))
        if record is not None:
            captured.append(record)
    return captured
