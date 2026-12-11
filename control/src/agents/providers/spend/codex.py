"""Codex session spend (``harness/codex_spend.rs``).

``event_msg`` / ``token_count`` lines: ``last_token_usage`` is that turn's figure;
``total_token_usage`` is cumulative, so a later line counts only its increase over the
previous total in the file. A snapshot without an increase is not another billable turn.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.spend.turns import (
    HarnessTurnUsage, file_stem, nonblank_str, read_text, tail_start, u32_field,
)
from src.agents.store.text import trim


@dataclass(frozen=True)
class TokenCounts:
    prompt: int | None
    completion: int | None
    cache: int | None

    def measured(self) -> TokenCounts:
        return TokenCounts(_nonzero(self.prompt), _nonzero(self.completion), _nonzero(self.cache))

    def increase_over(self, previous: TokenCounts) -> TokenCounts:
        return TokenCounts(_increase(previous.prompt, self.prompt),
                           _increase(previous.completion, self.completion),
                           _increase(previous.cache, self.cache))

    def any(self) -> bool:
        return self.prompt is not None or self.completion is not None or self.cache is not None


def _nonzero(value: int | None) -> int | None:
    return value if value is not None and value > 0 else None


def _increase(previous: int | None, nxt: int | None) -> int | None:
    nxt = _nonzero(nxt)
    if nxt is None:
        return None
    if previous is None:
        return nxt
    if nxt > previous:
        return nxt - previous
    if nxt < previous:
        return nxt
    return None


def _counts(usage: object) -> TokenCounts | None:
    if not isinstance(usage, dict):
        return None
    counts = TokenCounts(u32_field(usage, "input_tokens"), u32_field(usage, "output_tokens"),
                         u32_field(usage, "cached_input_tokens"))
    return counts if counts.any() else None


def _token_line(line: object) -> tuple[TokenCounts | None, TokenCounts | None] | None:
    if v.as_str(v.get(line, "type")) != "event_msg":
        return None
    payload = v.get(line, "payload")
    if payload is None or v.as_str(v.get(payload, "type")) != "token_count":
        return None
    info = v.get(payload, "info")
    if info is None:
        return None
    return _counts(v.get(info, "total_token_usage")), _counts(v.get(info, "last_token_usage"))


def _json_id(value: object) -> str | None:
    if value is None:
        return None
    text = nonblank_str(value)
    if text is not None:
        return text
    number = v.as_u64(value)
    return str(number) if number is not None else None


def _event_identity(line: object, raw: str) -> str:
    payload = v.get(line, "payload")
    for found in (v.get(payload, "id"), v.get(payload, "event_id"), v.get(line, "id"),
                  v.get(line, "event_id")):
        ident = _json_id(found)
        if ident is not None:
            return ident
    return v.stable_line_id(raw)


def _session(lines: list[str], path: Path) -> str:
    for line in lines[:16]:
        try:
            value = v.loads(trim(line))
        except ValueError:
            continue
        if v.as_str(v.get(value, "type")) != "session_meta":
            continue
        found = nonblank_str(v.get(v.get(value, "payload"), "session_id"))
        if found is not None:
            return found
    stem = file_stem(path)
    return stem if stem else "unknown"


def _turn(line: object, raw: str, session: str, counts: TokenCounts) -> HarnessTurnUsage | None:
    if not counts.any():
        return None
    return HarnessTurnUsage("codex", "codex", "", None, counts.prompt, counts.completion, counts.cache,
                            f"{session}:{_event_identity(line, raw)}")


def codex_measured_turns(path: Path, tail_lines: int) -> list[HarnessTurnUsage]:
    raw = read_text(path)
    if raw is None:
        return []
    lines = v.rust_lines(raw)
    session = _session(lines, path)
    start = tail_start(len(lines), tail_lines)
    previous: TokenCounts | None = None
    turns: list[HarnessTurnUsage] = []
    for index, line in enumerate(lines):
        trimmed = trim(line)
        if not trimmed:
            continue
        try:
            value = v.loads(trimmed)
        except ValueError:
            continue
        parsed = _token_line(value)
        if parsed is None:
            continue
        total, last = parsed
        in_tail = index >= start
        if total is not None:
            recorded = total.increase_over(previous) if previous is not None else total.measured()
            previous = total
            if not recorded.any():
                continue
            if in_tail and last is None:
                turn = _turn(value, line, session, recorded)
                if turn is not None:
                    turns.append(turn)
        if in_tail and last is not None:
            turn = _turn(value, line, session, last.measured())
            if turn is not None:
                turns.append(turn)
    return turns
