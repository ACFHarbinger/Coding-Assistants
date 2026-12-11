"""Qwen Code end-of-session spend (``harness/qwen_spend.rs``).

``$QWEN_HOME/usage_record.jsonl`` (``~/.qwen`` by default): a later line with the same
``sessionId`` is a refreshed total, so only the increase over the previous total is recorded.
Other session ids are ignored.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.spend.turns import HarnessTurnUsage, read_text, record_harness_turn_usage
from src.agents.store.text import trim


def usage_record_path(deps: Deps) -> Path:
    raw = deps.var("QWEN_HOME")
    if raw is not None and trim(raw):
        return Path(trim(raw)) / "usage_record.jsonl"
    return deps.home() / ".qwen" / "usage_record.jsonl"


@dataclass(frozen=True)
class _Counts:
    prompt: int | None
    completion: int | None
    cache: int | None

    def increase_over(self, previous: _Counts) -> _Counts:
        return _Counts(_increase(previous.prompt, self.prompt),
                       _increase(previous.completion, self.completion),
                       _increase(previous.cache, self.cache))

    def any(self) -> bool:
        return self.prompt is not None or self.completion is not None or self.cache is not None


def _increase(previous: int | None, nxt: int | None) -> int | None:
    if nxt is None:
        return None
    if previous is not None and nxt == previous:
        return None
    if previous is not None and nxt > previous:
        return nxt - previous
    return nxt


def _sum(models: dict, keys: tuple[str, ...]) -> int | None:
    total = None
    for _, model in v.sorted_items(models):
        for key in keys:
            amount = v.u32_of(v.get(model, key))
            if amount is not None:
                total = min((total or 0) + amount, v.U32_MAX)
    return total


def _model_label(models: dict) -> str | None:
    names = sorted({trim(name) for name in models if trim(name)})
    return "+".join(names) if names else None


def session_turns(path: Path, session_id: str) -> list[HarnessTurnUsage]:
    session_id = trim(session_id)
    if not session_id:
        return []
    raw = read_text(path)
    if raw is None:
        return []
    previous: _Counts | None = None
    turns = []
    for line in v.rust_lines(raw):
        trimmed = trim(line)
        if not trimmed:
            continue
        try:
            value = v.loads(trimmed)
        except ValueError:
            continue
        found = v.as_str(v.get(value, "sessionId"))
        if found is None or trim(found) != session_id:
            continue
        models = v.get(value, "models")
        if not isinstance(models, dict):
            continue
        counts = _Counts(_sum(models, ("inputTokens",)), _sum(models, ("outputTokens", "thoughtsTokens")),
                         _sum(models, ("cachedTokens",)))
        if not counts.any():
            continue
        recorded = counts.increase_over(previous) if previous is not None else counts
        if previous is None:
            previous = counts
        else:
            previous = _Counts(
                counts.prompt if counts.prompt is not None else previous.prompt,
                counts.completion if counts.completion is not None else previous.completion,
                counts.cache if counts.cache is not None else previous.cache)
        if not recorded.any():
            continue
        turns.append(HarnessTurnUsage("qwen", "qwen", "", _model_label(models), recorded.prompt,
                                      recorded.completion, recorded.cache,
                                      f"{session_id}:{v.fnv1a64(line.encode('utf-8')):016x}"))
    return turns


def record_qwen_session_usage(hub, path: Path, session_id: str, hub_session_id: str | None) -> None:  # noqa: ANN001
    for turn in session_turns(path, session_id):
        record_harness_turn_usage(hub, hub_session_id, turn)
