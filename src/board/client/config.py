"""Board constants, config, time and agent helpers, and the gh runner.

Part of :mod:`src.board.client` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import dataclasses
import os
import re
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_OWNER = "ACFHarbinger"
DEFAULT_PROJECT_NUMBER = 34
_GH_TIMEOUT_SECONDS = 30
DEFAULT_REPO = "ACFHarbinger/Project-Rogue-Play"

STATUS_BACKLOG = "Backlog"
STATUS_READY = "Ready"
STATUS_CLAIMED = "Claimed"
STATUS_IN_PROGRESS = "In progress"
STATUS_BLOCKED = "Blocked"
STATUS_NEEDS_OWNER = "Needs ACFHarbinger"
STATUS_REVIEW = "Review"
STATUS_DONE = "Done"
STATUS_REJECTED = "Rejected"

FIELD_STATUS = "Status"
FIELD_AGENT = "Agent"
FIELD_LANE = "Lane"
FIELD_PRIORITY = "Priority"
FIELD_SIZE = "Size"
FIELD_DAY = "Day"
FIELD_NOW = "Now"
FIELD_NEXT_ACTION = "Next action"
FIELD_HEARTBEAT = "Heartbeat"
FIELD_DASHBOARD_TASK = "Dashboard task"

_AGENT_ALIASES: dict[str, str] = {
    "claude": "Claude",
    "gemini 1": "Gemini 1",
    "gemini-1": "Gemini 1",
    "gemini1": "Gemini 1",
    "gemini-a": "Gemini 1",
    "gemini a": "Gemini 1",
    "gemini 2": "Gemini 2",
    "gemini-2": "Gemini 2",
    "gemini2": "Gemini 2",
    "gemini-b": "Gemini 2",
    "gemini b": "Gemini 2",
    "gemini 3": "Gemini 3",
    "gemini-3": "Gemini 3",
    "gemini3": "Gemini 3",
    "gemini-c": "Gemini 3",
    "gemini c": "Gemini 3",
    "kimi": "Kimi",
    "mistral": "Mistral",
    "codex": "Codex",
    "grok": "Grok Bot",
    "grok bot": "Grok Bot",
    "grok-bot": "Grok Bot",
    "acfharbinger": "ACFHarbinger",
    "afonso": "ACFHarbinger",
    "owner": "ACFHarbinger",
}

_OWNER_BLOCK_TARGETS = {"afonso", "owner", "acfharbinger", "needs acfharbinger"}

_TRANSIENT_MARKERS = (
    "http 500",
    "http 502",
    "http 503",
    "http 504",
    "502 bad gateway",
    "503 service unavailable",
    "504 gateway",
    "rate limit",
    "secondary rate limit",
    "abuse detection",
    "timed out",
    "timeout",
    "connection reset",
    "tls handshake",
    "temporary failure",
)

_CLAIM_COMMENT_RE = re.compile(r"^\s*Claimed by\s+([^\(\n]+?)(?:\s*\(([^)]+)\))?\s*$", re.IGNORECASE)


class BoardError(RuntimeError):
    """Raised on configuration, gh CLI, schema, or arbitration errors."""


@dataclasses.dataclass(frozen=True)
class GhResult:
    returncode: int
    stdout: str
    stderr: str = ""


GhRunner = Callable[[list[str], str | None], GhResult]


@dataclasses.dataclass(frozen=True)
class BoardConfig:
    owner: str = DEFAULT_OWNER
    project_number: int = DEFAULT_PROJECT_NUMBER
    repo: str = DEFAULT_REPO
    data_dir: Path | None = None
    max_retries: int = 3
    base_backoff_s: float = 0.5
    claim_window_s: float = 600.0

    @classmethod
    def from_env(
        cls,
        *,
        owner: str | None = None,
        project_number: int | None = None,
        repo: str | None = None,
        data_dir: Path | None = None,
    ) -> BoardConfig:
        env_owner = os.environ.get("ROGUE_PLAY_BOARD_OWNER", "").strip()
        env_num = os.environ.get("ROGUE_PLAY_BOARD_NUMBER", "").strip()
        env_repo = os.environ.get("ROGUE_PLAY_BOARD_REPO", "").strip()
        num = project_number
        if num is None:
            num = int(env_num) if env_num else DEFAULT_PROJECT_NUMBER
        resolved_data = data_dir
        if resolved_data is None:
            raw_data = os.environ.get("ROGUE_PLAY_DATA", "").strip()
            resolved_data = Path(raw_data) if raw_data else Path.home() / "RoguePlay-Data"
        return cls(
            owner=owner or env_owner or DEFAULT_OWNER,
            project_number=num,
            repo=repo or env_repo or DEFAULT_REPO,
            data_dir=resolved_data,
        )

    @property
    def dashboard_dir(self) -> Path:
        root = self.data_dir if self.data_dir is not None else Path.home() / "RoguePlay-Data"
        return root / "dashboard"

    @property
    def schema_cache_path(self) -> Path:
        return self.dashboard_dir / "board_schema_cache.json"

    @property
    def claim_lock_path(self) -> Path:
        return self.dashboard_dir / "board_claim.lock"


def utc_now(now_fn: Callable[[], datetime] | None = None) -> datetime:
    dt = now_fn() if now_fn is not None else datetime.now(UTC)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def normalize_agent(agent: str) -> str:
    cleaned = " ".join(agent.strip().split())
    if not cleaned:
        raise BoardError("agent name is required")
    key = cleaned.lower()
    if key in _AGENT_ALIASES:
        return _AGENT_ALIASES[key]
    return cleaned


def default_gh_runner(args: list[str], input_text: str | None = None) -> GhResult:
    try:
        proc = subprocess.run(
            ["gh", *args],
            input=input_text,
            text=True,
            capture_output=True,
            check=False,
            timeout=_GH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        # A write may already have reached GitHub. Surface the timeout without replaying it.
        raise BoardError(f"GitHub board command timed out after {_GH_TIMEOUT_SECONDS} seconds") from exc
    except FileNotFoundError as exc:
        raise BoardError("gh CLI is not installed or not on PATH") from exc
    return GhResult(returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)


def _is_transient(stderr: str) -> bool:
    low = stderr.lower()
    return any(marker in low for marker in _TRANSIENT_MARKERS)


def _extract_issue_number(item: dict[str, Any]) -> int | None:
    content = item.get("content")
    if isinstance(content, dict):
        num = content.get("number")
        if isinstance(num, int):
            return num
        url = str(content.get("url") or "")
        match = re.search(r"/issues/(\d+)$", url)
        if match:
            return int(match.group(1))
    num = item.get("number")
    if isinstance(num, int):
        return num
    return None


def _normalize_item(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a ``gh project item-list --format json`` row into flat keys."""
    content = raw.get("content") if isinstance(raw.get("content"), dict) else {}
    labels = raw.get("labels")
    return {
        "labels": [name for name in labels if isinstance(name, str) and name] if isinstance(labels, list) else [],
        "item_id": str(raw.get("id") or ""),
        "issue_number": _extract_issue_number(raw),
        "issue_url": str(content.get("url") or ""),
        "content_type": str(content.get("type") or ""),
        "title": str(raw.get("title") or content.get("title") or ""),
        "status": str(raw.get("status") or ""),
        "agent": str(raw.get("agent") or ""),
        "lane": str(raw.get("lane") or ""),
        "priority": str(raw.get("priority") or ""),
        "size": str(raw.get("size") or ""),
        "day": str(raw.get("day") or ""),
        "now": str(raw.get("now") or ""),
        "next_action": str(raw.get("next action") or raw.get("next_action") or ""),
        "heartbeat": str(raw.get("heartbeat") or ""),
        "dashboard_task": str(raw.get("dashboard task") or raw.get("desk task") or raw.get("dashboard_task") or ""),
    }


def _lookup_case_insensitive(mapping: dict[str, Any], name: str) -> tuple[str, Any] | None:
    if name in mapping:
        return name, mapping[name]
    low = name.strip().lower()
    for key, val in mapping.items():
        if key.strip().lower() == low:
            return key, val
    return None
