"""Character budget for memories pasted into a role prompt (``agent/memory_format.rs``).

Sizes here count characters (code points), as Rust's ``chars().count()``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from src.agents.memory.text import f32


@dataclass(frozen=True)
class RecallHit:
    id: str
    title: str | None
    body: str
    scope: str
    tier: str
    score: float  # an f32 value


def fit_to_budget(hits: list[RecallHit], budget: int) -> list[RecallHit]:
    """Keep a prefix of ``hits`` whose rendered size fits in ``budget`` characters.

    A hit that does not fit is dropped, and so is everything after it. A body that fits only
    in part is cut and marked with ``…``.
    """
    remaining = budget
    recalled: list[RecallHit] = []
    for hit in hits:
        overhead = (len(hit.title) if hit.title is not None else 0) + 80
        if remaining <= overhead:
            break
        body = truncate(hit.body, remaining - overhead)
        remaining = max(remaining - (overhead + len(body)), 0)
        recalled.append(replace(hit, body=body))
    return recalled


def format_prompt(memories: list[RecallHit]) -> str:
    """Rust formats ``score: f32`` with ``{:.3}``: the score is rounded to f32 first, so a
    recall that hands over a wider float still prints as Rust would."""
    return "\n\n".join(
        f"{index}. [{memory.scope} / {memory.tier}, score {f32(memory.score):.3f}] "
        f"{memory.title if memory.title is not None else 'Untitled memory'}\n{memory.body}"
        for index, memory in enumerate(memories, start=1)
    )


def truncate(value: str, max_chars: int) -> str:
    return value[:max_chars] + "…" if len(value) > max_chars else value
