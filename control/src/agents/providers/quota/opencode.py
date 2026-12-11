"""OpenCode Go quota (``commands/quota/opencode.rs``).

``opencode run "/ogc-usage"`` (the ``opencode-go-usage`` plugin) prints rolling, weekly and
monthly percentages with ``resets in 4h 56m`` durations; a reply the model reworded is read
by a looser fallback. It costs a model turn, so it runs only when metered probes are on.
"""

from __future__ import annotations

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.model import METERED_PROBE_DISABLED_DETAIL, quota, unavailable_quota, window
from src.agents.store.text import split_whitespace, trim

HARNESS_TITLE = "OpenCode Go"
AGENT_ID = "opencode"
PROVIDER = "opencode-go"
ARGV = ["opencode", "run", "/ogc-usage"]
TIMEOUT = 30.0


def _unavailable(detail: str, now: int) -> dict:
    return unavailable_quota(AGENT_ID, PROVIDER, HARNESS_TITLE, detail, now)


def _reset_seconds(text: str) -> int | None:
    total = 0
    saw = False
    for part in split_whitespace(text):
        raw = part.encode("utf-8")
        amount = v.parse_i64(raw[:-1].decode("utf-8", errors="replace"))
        if amount is None:
            return None
        unit = raw[-1:]
        if unit == b"s":
            total += amount
        elif unit == b"m":
            total += amount * 60
        elif unit == b"h":
            total += amount * 3_600
        elif unit == b"d":
            total += amount * 86_400
        else:
            return None
        saw = True
    return total if saw else None


def _make_window(label: str, used: int, resets_secs: int | None, now: int) -> dict:
    used = v.clamp_int(used, 0, 100)
    return window(f"{label} (OpenCode Go)", "OpenCode Go", used, 100 - used,
                  now + resets_secs if resets_secs is not None else None)


def _percent_positions(text: bytes) -> list[tuple[int, int]]:
    out = []
    for i, byte in enumerate(text):
        if byte != ord("%"):
            continue
        start = i
        while start > 0 and (48 <= text[start - 1] <= 57 or text[start - 1] == 46):  # digit or "."
            start -= 1
        if start < i:
            number = v.parse_f64(text[start:i].decode("ascii").strip("."))
            if number is not None:
                out.append((start, v.as_i32(v.rust_round(number))))
    return out


def parse_usage_line(line: str, now: int) -> dict | None:
    line = trim(line)
    if line.startswith("- "):
        line = trim(line[2:])
    for label in ("Rolling", "Weekly", "Monthly"):
        if line.startswith(f"{label}:"):
            rest = line[len(label) + 1:]
            break
    else:
        return None
    number = v.parse_f64(trim(rest.split("%", 1)[0]))
    if number is None:
        return None
    used = v.clamp_int(v.as_i32(v.rust_round(number)), 0, 100)
    resets_in = None
    head, sep, after = rest.rpartition("resets in")
    if sep:
        resets_in = _reset_seconds(trim(after.rstrip(")")))
    return window(f"{label} (OpenCode Go)", "OpenCode Go", used, 100 - used,
                  now + resets_in if resets_in is not None else None)


def windows_from_report(text: str, now: int) -> list[dict]:
    strict = [w for w in (parse_usage_line(line, now) for line in v.rust_lines(text)) if w is not None]
    if len(strict) >= 2:
        return strict
    lower = text.lower().encode("utf-8")
    pcts = _percent_positions(lower)
    if not pcts:
        return strict
    out = []
    for label, key in (("Rolling", b"rolling"), ("Weekly", b"weekly"), ("Monthly", b"monthly")):
        label_pos = lower.find(key)
        if label_pos < 0:
            continue
        after = next((p for p in pcts if p[0] >= label_pos), None)
        nearest = min(pcts, key=lambda p: abs(p[0] - label_pos))  # first of equal minima
        used = (after or nearest)[1]
        resets = None
        tail = lower[label_pos:].decode("utf-8", errors="replace")
        _, sep, rest = tail.partition("resets in")
        if sep:
            piece = rest.lstrip()
            for stop in (")", ",", "\n"):
                piece = piece.split(stop, 1)[0]
            resets = _reset_seconds(piece)
        out.append(_make_window(label, used, resets, now))
    return out


def opencode_quota(deps: Deps, allow_metered: bool) -> dict:
    if not allow_metered:
        return _unavailable(METERED_PROBE_DISABLED_DETAIL, deps.now())
    try:
        ran = deps.run(ARGV, timeout=TIMEOUT, max_lines=500)
    except OSError as err:
        return _unavailable(f"opencode unavailable: {v.io_error_text(err)} — opencode run "
                            '"/ogc-usage" requires the opencode-usage plugin', deps.now())
    if ran.timed_out:
        return _unavailable('opencode run "/ogc-usage" did not answer within 30s (is the '
                            "opencode-go-usage plugin installed and authenticated?)", deps.now())
    text = "\n".join(ran.lines)
    windows = windows_from_report(text, deps.now())
    if windows:
        return quota(AGENT_ID, PROVIDER, HARNESS_TITLE, "ok", None, windows, deps.now())
    snippet = ""
    for line in v.rust_lines(text):
        line = trim(line)
        if line and not line.startswith("⚠") and not line.startswith(">"):
            snippet = line[:120]
            break
    if not snippet:
        return _unavailable('opencode run "/ogc-usage" produced no output (is the opencode-go-usage '
                            "plugin installed and authenticated?)", deps.now())
    return _unavailable(f'opencode ran /ogc-usage but no quota rows could be read from its reply '
                        f'(got: "{snippet}")', deps.now())
