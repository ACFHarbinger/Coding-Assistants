"""``hub_consolidate_memories``: summarise clusters of short-term memories through an LLM.

The LLM call is injectable. CA control has no LLM client yet (lane P11), so the default
summarizer fails, and every cluster is skipped with Rust's notice: a provider failure never
changes the source memories. P11 calls ``set_summarizer`` with its ``chat_completion``.
"""

from __future__ import annotations

from collections.abc import Callable

from src.agents.store import open_hub
from src.agents.store.memory_consolidation import apply_consolidation, consolidation_clusters
from src.agents.store.text import trim
from src.shared.errors import JobError

# (model_config, prompt, workspace) -> summary text; raise for a provider error.
Summarizer = Callable[[object, str, "str | None"], str]

PROMPT = ("Summarize these related short-term memories into one concise durable episodic memory. "
          "Preserve decisions, constraints, and unresolved work. Do not invent facts.\n\n{source}")
SKIPPED = ("Memory consolidation skipped: no provider summary was available; "
           "source memories were unchanged.")


def _no_client(_model_config: object, _prompt: str, _workspace: str | None) -> str:
    raise JobError("no LLM client is ported to CA control yet", 503)


_summarizer: Summarizer = _no_client


def set_summarizer(summarizer: Summarizer | None) -> None:
    """Install the LLM call (``None`` restores the default, which always fails)."""
    global _summarizer
    _summarizer = summarizer or _no_client


def consolidate(model_config: object, workspace: str | None, summarizer: Summarizer | None = None) -> dict:
    """The ``ConsolidationReport``: ``{clusters, consolidated, skipped, notice}``."""
    summarize = summarizer or _summarizer
    with open_hub() as hub:
        clusters = consolidation_clusters(hub)
    report = {"clusters": len(clusters), "consolidated": 0, "skipped": 0, "notice": None}
    for cluster in clusters:
        source = "\n".join(f"- {found['body']}" for found in cluster)
        try:
            summary = summarize(model_config, PROMPT.format(source=source), workspace)
        except Exception:  # noqa: BLE001 — any provider error skips the cluster
            summary = None
        if not isinstance(summary, str) or not trim(summary):
            report["skipped"] += 1
            report["notice"] = SKIPPED
            continue
        try:
            with open_hub() as hub:
                apply_consolidation(hub, cluster, summary)
        except Exception:  # noqa: BLE001 — Rust counts a failed write as skipped
            report["skipped"] += 1
        else:
            report["consolidated"] += 1
    return report
