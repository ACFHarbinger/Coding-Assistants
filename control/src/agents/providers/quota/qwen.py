"""Qwen Code local usage (``commands/quota/qwen.rs``).

Sums the last 500 session lines of ``$QWEN_HOME/usage_record.jsonl`` (``~/.qwen`` by
default): ``inputTokens`` prompt, ``outputTokens`` + ``thoughtsTokens`` completion,
``cachedTokens`` cached, tool successes and failures. No network.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.model import LocalUsage, quota, unavailable_quota
from src.agents.store.text import trim

AGENT_ID = "qwen"
PROVIDER = "qwen"
HARNESS_TITLE = "Qwen Code"
MAX_SESSIONS_SCANNED = 500
PLAN_CONSOLE_DETAIL = ("Locally recorded Qwen Code session usage. Remaining Token Plan credits are "
                       "not exposed to the Coding Plan API key; check the Qwen Cloud / Model Studio "
                       "Coding Plan console.")
NO_SESSIONS_DETAIL = "No Qwen Code sessions recorded yet (~/.qwen/usage_record.jsonl); run `qwen` once"


def qwen_home(deps: Deps) -> Path:
    return deps.dir_var("QWEN_HOME", deps.home() / ".qwen")


def usage_record_path(deps: Deps) -> Path:
    return qwen_home(deps) / "usage_record.jsonl"


def _counter(value: object, key: str) -> int:
    number = v.as_i64(v.get(value, key))
    return number if number is not None and number >= 0 else 0


def _sum_models(models: object, key: str) -> int:
    if not isinstance(models, dict):
        return 0
    total = 0
    for _, model in v.sorted_items(models):
        total = v.sat_add(total, _counter(model, key))
    return total


def _epoch_secs(value: object) -> int | None:
    n = v.as_i64(value)
    if n is None and v.as_f64(value) is not None:
        n = v.to_i64(v.as_f64(value))
    if n is None or n <= 0:
        return None
    return n // 1000 if n >= 1_000_000_000_000 else n


def _session_start(record: object) -> int | None:
    found = v.get(record, "startTime")
    start = _epoch_secs(found) if found is not None else None
    if start is None:
        found = v.get(record, "timestamp")
        start = _epoch_secs(found) if found is not None else None
    return start


def accumulate(total: LocalUsage, record: object) -> None:
    total.sessions += 1
    models = v.get(record, "models")
    if models is not None:
        total.prompt_tokens = v.sat_add(total.prompt_tokens, _sum_models(models, "inputTokens"))
        total.completion_tokens = v.sat_add(v.sat_add(total.completion_tokens, _sum_models(models, "outputTokens")),
                                            _sum_models(models, "thoughtsTokens"))
        total.cached_tokens = v.sat_add(total.cached_tokens, _sum_models(models, "cachedTokens"))
    tools = v.get(record, "tools")
    if tools is not None:
        total.tool_calls_succeeded = v.sat_add(total.tool_calls_succeeded, _counter(tools, "totalSuccess"))
        total.tool_calls_failed = v.sat_add(total.tool_calls_failed, _counter(tools, "totalFail"))
    started = _session_start(record)
    if started is not None:
        total.earliest(started)


def local_usage_from(path: Path) -> LocalUsage | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    window: deque = deque(maxlen=MAX_SESSIONS_SCANNED)
    for chunk in raw.split(b"\n"):
        try:
            line = chunk.decode("utf-8")
        except UnicodeDecodeError:
            break  # BufRead::lines stops at the first line that is not UTF-8
        line = trim(line.removesuffix("\r"))
        if not line:
            continue
        try:
            window.append(v.loads(line))
        except ValueError:
            continue
    total = LocalUsage()
    for record in window:
        accumulate(total, record)
    return total if total.sessions > 0 else None


def qwen_quota_from_local(local: LocalUsage | None, now: int) -> dict:
    if local is None:
        return unavailable_quota(AGENT_ID, PROVIDER, HARNESS_TITLE, NO_SESSIONS_DETAIL, now)
    return quota(AGENT_ID, PROVIDER, HARNESS_TITLE, "ok", PLAN_CONSOLE_DETAIL, [], now, local_usage=local)


def qwen_quota(deps: Deps) -> dict:
    return qwen_quota_from_local(local_usage_from(usage_record_path(deps)), deps.now())
