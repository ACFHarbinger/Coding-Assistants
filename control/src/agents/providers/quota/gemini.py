"""Antigravity CLI (``agy``) quota (``commands/quota/gemini.rs``).

``agy --print "/usage"`` prints a tab-separated table: family, label, ``N%`` remaining (or
``disabled``), reset time. It costs a model turn, so it runs only when metered probes are on.
"""

from __future__ import annotations

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.model import METERED_PROBE_DISABLED_DETAIL, quota, unavailable_quota, window
from src.agents.store.text import trim

HARNESS_TITLE = "Google Antigravity CLI"
ARGV = ["agy", "--output-format", "text", "--print-timeout", "25s", "--print", "/usage"]


def _unavailable(detail: str, now: int) -> dict:
    return unavailable_quota("gemini", "google", HARNESS_TITLE, detail, now)


def parse_usage_line(line: str) -> dict | None:
    fields = line.split("\t")
    if len(fields) < 3:
        return None
    family, label, percent = trim(fields[0]), trim(fields[1]), trim(fields[2])
    resets_field = trim(fields[3]) if len(fields) > 3 else ""
    if not family or not label:
        return None
    if v.eq_ascii(percent, "disabled"):
        used, remaining = 100, 0
    else:
        parsed = v.parse_i32(percent.rstrip("%"))
        if parsed is None:
            return None
        used, remaining = max(100 - parsed, 0), parsed
    resets_at = v.rfc3339_secs(resets_field) if resets_field else None
    return window(label, family, used, remaining, resets_at)


def gemini_quota(deps: Deps, allow_metered: bool) -> dict:
    if not allow_metered:
        return _unavailable(METERED_PROBE_DISABLED_DETAIL, deps.now())
    # No outer timeout, as in Rust: `agy` bounds itself with `--print-timeout 25s`.
    try:
        ran = deps.run(ARGV, cwd=str(deps.home()), max_lines=200)
    except OSError as err:
        return _unavailable(f"agy unavailable: {v.io_error_text(err)}", deps.now())
    windows = [w for w in (parse_usage_line(line) for line in ran.lines) if w is not None]
    if not windows:
        return _unavailable('agy --print "/usage" returned no recognizable quota rows; '
                            "run `agy` and log in if unauthenticated", deps.now())
    return quota("gemini", "google", HARNESS_TITLE, "ok", None, windows, deps.now())
