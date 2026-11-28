"""Thin stdlib client for GitHub Project #34 over the ``gh`` CLI (#139).

Design invariants (from docs/planning/research/task-board/):
- Multi-field item updates use a single aliased GraphQL mutation (not N
  ``gh project item-edit`` calls).
- Project/field/option IDs are cached under
  ``$ROGUE_PLAY_DATA/dashboard/board_schema_cache.json`` and refreshed on miss.
- ``claim_issue`` serializes local processes with ``fcntl.flock`` and uses
  GitHub issue-comment ``createdAt`` order as the server-side tie-breaker.
- ``done_issue`` moves Status to ``Review`` (never ``Done``).
- ``block_issue`` maps overseer blockers (``afonso`` / ``owner`` / ``acfharbinger``)
  to ``Needs ACFHarbinger``, and other blockers to ``Blocked``.
- ``find_stale`` is strictly read-only and never auto-releases claims.
"""

from __future__ import annotations

import contextlib
import dataclasses
import fcntl
import json
import os
import random
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

DEFAULT_OWNER = "ACFHarbinger"
DEFAULT_PROJECT_NUMBER = 34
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
    ) -> "BoardConfig":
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
    dt = now_fn() if now_fn is not None else datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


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
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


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
        )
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
    return {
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


class BoardClient:
    """High-level operations on GitHub Project #34 backed by ``gh``."""

    def __init__(
        self,
        config: BoardConfig | None = None,
        *,
        runner: GhRunner | None = None,
        now_fn: Callable[[], datetime] | None = None,
        sleep_fn: Callable[[float], None] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.config = config or BoardConfig.from_env()
        self._runner = runner or default_gh_runner
        self._now_fn = now_fn
        self._sleep_fn = sleep_fn or time.sleep
        self._rng = rng or random.Random()
        self._schema_mem: dict[str, Any] | None = None

    def _run_gh(self, args: list[str], *, input_text: str | None = None) -> str:
        attempts = max(1, self.config.max_retries + 1)
        last_err = ""
        for attempt in range(attempts):
            res = self._runner(args, input_text)
            if res.returncode == 0:
                return res.stdout
            last_err = (res.stderr or res.stdout or f"exit {res.returncode}").strip()
            if attempt + 1 < attempts and _is_transient(last_err):
                cap = self.config.base_backoff_s * (2**attempt)
                delay = self._rng.uniform(0.0, cap)
                self._sleep_fn(delay)
                continue
            raise BoardError(f"gh {' '.join(args[:3])} failed: {last_err}")
        raise BoardError(f"gh {' '.join(args[:3])} failed: {last_err}")

    def _run_gh_json(self, args: list[str], *, input_text: str | None = None) -> Any:
        out = self._run_gh(args, input_text=input_text)
        try:
            return json.loads(out) if out.strip() else {}
        except json.JSONDecodeError as exc:
            raise BoardError(f"gh returned invalid JSON for {' '.join(args[:3])}: {exc}") from exc

    def _run_graphql(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables
        data = self._run_gh_json(["api", "graphql", "--input", "-"], input_text=json.dumps(payload))
        if not isinstance(data, dict):
            raise BoardError("GraphQL response was not a JSON object")
        errors = data.get("errors")
        if isinstance(errors, list) and errors:
            msgs = "; ".join(str(err.get("message") or err) for err in errors if isinstance(err, dict))
            raise BoardError(f"GraphQL error: {msgs or errors}")
        return data

    # --- Schema discovery & caching ---

    def load_schema(self, *, refresh: bool = False) -> dict[str, Any]:
        if not refresh and self._schema_mem is not None:
            return self._schema_mem
        cache_path = self.config.schema_cache_path
        if not refresh and cache_path.is_file():
            try:
                cached = json.loads(cache_path.read_text(encoding="utf-8"))
                if (
                    isinstance(cached, dict)
                    and cached.get("owner") == self.config.owner
                    and cached.get("project_number") == self.config.project_number
                    and cached.get("project_id")
                    and isinstance(cached.get("fields"), dict)
                ):
                    self._schema_mem = cached
                    return cached
            except (OSError, json.JSONDecodeError):
                pass
        schema = self._fetch_schema_live()
        self._schema_mem = schema
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(tmp, cache_path)
        except OSError:
            pass
        return schema

    def _fetch_schema_live(self) -> dict[str, Any]:
        view = self._run_gh_json(
            [
                "project",
                "view",
                str(self.config.project_number),
                "--owner",
                self.config.owner,
                "--format",
                "json",
            ]
        )
        project_id = str(view.get("id") or "")
        if not project_id:
            raise BoardError(f"project #{self.config.project_number} view did not return a node id")
        raw_fields = self._run_gh_json(
            [
                "project",
                "field-list",
                str(self.config.project_number),
                "--owner",
                self.config.owner,
                "--format",
                "json",
            ]
        )
        fields_list = raw_fields.get("fields") if isinstance(raw_fields, dict) else raw_fields
        if not isinstance(fields_list, list):
            raise BoardError("gh project field-list returned unexpected structure")
        fields: dict[str, dict[str, Any]] = {}
        for field in fields_list:
            if not isinstance(field, dict):
                continue
            name = str(field.get("name") or "")
            fid = str(field.get("id") or "")
            if not name or not fid:
                continue
            ftype = str(field.get("type") or "")
            options: dict[str, str] = {}
            for opt in field.get("options") or []:
                if isinstance(opt, dict) and opt.get("name") and opt.get("id"):
                    options[str(opt["name"])] = str(opt["id"])
            fields[name] = {
                "id": fid,
                "type": ftype,
                "options": options,
            }
        return {
            "owner": self.config.owner,
            "project_number": self.config.project_number,
            "project_id": project_id,
            "cached_at": format_utc(utc_now(self._now_fn)),
            "fields": fields,
        }

    # --- Batched GraphQL multi-field mutation ---

    def build_batch_update_payload(
        self,
        item_id: str,
        updates: dict[str, str | float | int],
        *,
        schema: dict[str, Any] | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Build ONE aliased GraphQL mutation updating multiple ProjectV2 fields."""
        if not updates:
            raise BoardError("no field updates provided")
        sch = schema or self.load_schema()
        project_id = str(sch["project_id"])
        fields_map: dict[str, dict[str, Any]] = sch["fields"]

        var_decls = ["$projectId: ID!", "$itemId: ID!"]
        variables: dict[str, Any] = {"projectId": project_id, "itemId": item_id}
        aliases: list[str] = []

        for idx, (field_name, raw_value) in enumerate(updates.items()):
            found = _lookup_case_insensitive(fields_map, field_name)
            if found is None:
                raise BoardError(f"unknown project field {field_name!r}")
            canonical_name, meta = found
            field_id = str(meta["id"])
            options: dict[str, str] = meta.get("options") or {}
            ftype = str(meta.get("type") or "")

            fvar = f"f{idx}"
            vvar = f"v{idx}"
            var_decls.append(f"${fvar}: ID!")
            variables[fvar] = field_id

            if options or "SingleSelect" in ftype:
                opt_found = _lookup_case_insensitive(options, str(raw_value))
                if opt_found is None:
                    valid = ", ".join(sorted(options))
                    raise BoardError(
                        f"unknown option {raw_value!r} for field {canonical_name!r}; expected one of: {valid}"
                    )
                _, option_id = opt_found
                var_decls.append(f"${vvar}: String!")
                variables[vvar] = option_id
                value_expr = f"{{ singleSelectOptionId: ${vvar} }}"
            elif isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool) and "Number" in ftype:
                var_decls.append(f"${vvar}: Float!")
                variables[vvar] = float(raw_value)
                value_expr = f"{{ number: ${vvar} }}"
            else:
                var_decls.append(f"${vvar}: String!")
                variables[vvar] = str(raw_value)
                value_expr = f"{{ text: ${vvar} }}"

            aliases.append(
                f"  u{idx}: updateProjectV2ItemFieldValue(input: {{\n"
                f"    projectId: $projectId\n"
                f"    itemId: $itemId\n"
                f"    fieldId: ${fvar}\n"
                f"    value: {value_expr}\n"
                f"  }}) {{ projectV2Item {{ id }} }}"
            )

        query = "mutation(" + ", ".join(var_decls) + ") {\n" + "\n".join(aliases) + "\n}"
        return query, variables

    def update_item_fields(self, item_id: str, updates: dict[str, str | float | int]) -> dict[str, Any]:
        """Execute a batched GraphQL update, refreshing cached schema once on miss."""
        try:
            query, variables = self.build_batch_update_payload(item_id, updates)
        except BoardError:
            schema = self.load_schema(refresh=True)
            query, variables = self.build_batch_update_payload(item_id, updates, schema=schema)
        return self._run_graphql(query, variables)

    # --- Listing and lookup ---

    def list_items(
        self,
        *,
        status: str | None = None,
        agent: str | None = None,
        lane: str | None = None,
        day: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        raw = self._run_gh_json(
            [
                "project",
                "item-list",
                str(self.config.project_number),
                "--owner",
                self.config.owner,
                "--limit",
                str(limit),
                "--format",
                "json",
            ]
        )
        rows = raw.get("items") if isinstance(raw, dict) else raw
        if not isinstance(rows, list):
            raise BoardError("gh project item-list returned unexpected structure")
        items = [_normalize_item(row) for row in rows if isinstance(row, dict)]
        norm_agent = normalize_agent(agent) if agent else None
        filtered: list[dict[str, Any]] = []
        for item in items:
            if status and item["status"].strip().lower() != status.strip().lower():
                continue
            if norm_agent and item["agent"].strip().lower() != norm_agent.lower():
                continue
            if lane and lane.strip().lower() not in item["lane"].strip().lower():
                continue
            if day and item["day"].strip().lower() != day.strip().lower():
                continue
            filtered.append(item)
        return filtered

    def find_item_for_issue(self, issue_number: int) -> dict[str, Any]:
        for item in self.list_items():
            if item["issue_number"] == issue_number:
                return item
        raise BoardError(
            f"issue #{issue_number} is not on Project #{self.config.project_number}"
        )

    def ensure_issue_on_board(self, issue_number: int) -> dict[str, Any]:
        for item in self.list_items():
            if item["issue_number"] == issue_number:
                return item
        issue_url = f"https://github.com/{self.config.repo}/issues/{issue_number}"
        added = self._run_gh_json(
            [
                "project",
                "item-add",
                str(self.config.project_number),
                "--owner",
                self.config.owner,
                "--url",
                issue_url,
                "--format",
                "json",
            ]
        )
        item_id = str(added.get("id") or "") if isinstance(added, dict) else ""
        if item_id:
            return {
                "item_id": item_id,
                "issue_number": issue_number,
                "issue_url": issue_url,
                "title": str(added.get("title") or ""),
                "status": "",
                "agent": "",
                "lane": "",
                "priority": "",
                "size": "",
                "day": "",
                "now": "",
                "next_action": "",
                "heartbeat": "",
                "dashboard_task": "",
            }
        return self.find_item_for_issue(issue_number)

    # --- Local flock + server comment arbitration ---

    @contextlib.contextmanager
    def _claim_lock(self) -> Iterator[None]:
        lock_path = self.config.claim_lock_path
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a+", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    def _post_issue_comment(self, issue_number: int, body: str) -> None:
        self._run_gh(
            [
                "issue",
                "comment",
                str(issue_number),
                "--repo",
                self.config.repo,
                "--body",
                body,
            ]
        )

    def _issue_comments(self, issue_number: int) -> list[dict[str, Any]]:
        data = self._run_gh_json(
            [
                "issue",
                "view",
                str(issue_number),
                "--repo",
                self.config.repo,
                "--json",
                "comments",
            ]
        )
        comments = data.get("comments") if isinstance(data, dict) else []
        return [c for c in comments if isinstance(c, dict)] if isinstance(comments, list) else []

    def claim_issue(
        self,
        issue_number: int,
        agent: str,
        *,
        now_text: str | None = None,
        next_action: str | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        """Claim an issue with local flock + GitHub comment ``createdAt`` tie-break."""
        canonical_agent = normalize_agent(agent)
        now_dt = utc_now(self._now_fn)
        stamp = format_utc(now_dt)

        with self._claim_lock():
            item = self.ensure_issue_on_board(issue_number)
            cur_status = item["status"].strip().lower()
            cur_agent = item["agent"].strip()
            if (
                not force
                and cur_status in {STATUS_CLAIMED.lower(), STATUS_IN_PROGRESS.lower()}
                and cur_agent
                and cur_agent.lower() != canonical_agent.lower()
            ):
                raise BoardError(
                    f"issue #{issue_number} is already {item['status']} by {cur_agent}"
                )

            self._post_issue_comment(issue_number, f"Claimed by {canonical_agent} ({stamp})")
            comments = self._issue_comments(issue_number)
            winner = self._resolve_claim_winner(comments, now_dt)
            if winner is not None and winner.lower() != canonical_agent.lower() and not force:
                raise BoardError(
                    f"claim race lost on issue #{issue_number}: {winner} posted an earlier claim comment"
                )

            updates: dict[str, str | float | int] = {
                FIELD_STATUS: STATUS_CLAIMED,
                FIELD_AGENT: canonical_agent,
                FIELD_HEARTBEAT: stamp,
            }
            if now_text is not None:
                updates[FIELD_NOW] = now_text
            if next_action is not None:
                updates[FIELD_NEXT_ACTION] = next_action
            self.update_item_fields(item["item_id"], updates)

        return {
            "issue_number": issue_number,
            "item_id": item["item_id"],
            "agent": canonical_agent,
            "status": STATUS_CLAIMED,
            "heartbeat": stamp,
            "winner": winner or canonical_agent,
        }

    def _resolve_claim_winner(
        self,
        comments: list[dict[str, Any]],
        reference_now: datetime,
    ) -> str | None:
        """Return the earliest ``Claimed by <Agent>`` inside the active claim window."""
        cutoff = reference_now - timedelta(seconds=self.config.claim_window_s)
        candidates: list[tuple[datetime, int, str]] = []
        for idx, comment in enumerate(comments):
            body = str(comment.get("body") or "")
            first_line = body.splitlines()[0] if body else ""
            match = _CLAIM_COMMENT_RE.match(first_line)
            if not match:
                continue
            created = parse_utc(str(comment.get("createdAt") or ""))
            if created is None or created < cutoff:
                continue
            candidates.append((created, idx, normalize_agent(match.group(1))))
        if not candidates:
            return None
        candidates.sort(key=lambda row: (row[0], row[1]))
        return candidates[0][2]

    # --- Lifecycle transitions ---

    def start_issue(
        self,
        issue_number: int,
        *,
        now_text: str,
        agent: str | None = None,
        next_action: str | None = None,
    ) -> dict[str, Any]:
        item = self.find_item_for_issue(issue_number)
        stamp = format_utc(utc_now(self._now_fn))
        updates: dict[str, str | float | int] = {
            FIELD_STATUS: STATUS_IN_PROGRESS,
            FIELD_NOW: now_text,
            FIELD_HEARTBEAT: stamp,
        }
        canonical_agent: str | None = None
        if agent:
            canonical_agent = normalize_agent(agent)
            updates[FIELD_AGENT] = canonical_agent
        if next_action is not None:
            updates[FIELD_NEXT_ACTION] = next_action
        self.update_item_fields(item["item_id"], updates)
        return {
            "issue_number": issue_number,
            "item_id": item["item_id"],
            "status": STATUS_IN_PROGRESS,
            "agent": canonical_agent or item["agent"],
            "now": now_text,
            "heartbeat": stamp,
        }

    def heartbeat_issue(
        self,
        issue_number: int,
        *,
        now_text: str | None = None,
        next_action: str | None = None,
    ) -> dict[str, Any]:
        item = self.find_item_for_issue(issue_number)
        stamp = format_utc(utc_now(self._now_fn))
        updates: dict[str, str | float | int] = {FIELD_HEARTBEAT: stamp}
        if now_text is not None:
            updates[FIELD_NOW] = now_text
        if next_action is not None:
            updates[FIELD_NEXT_ACTION] = next_action
        self.update_item_fields(item["item_id"], updates)
        return {
            "issue_number": issue_number,
            "item_id": item["item_id"],
            "heartbeat": stamp,
            "now": now_text if now_text is not None else item["now"],
        }

    def block_issue(
        self,
        issue_number: int,
        *,
        on: str,
        note: str = "",
        comment: bool = False,
    ) -> dict[str, Any]:
        item = self.find_item_for_issue(issue_number)
        stamp = format_utc(utc_now(self._now_fn))
        target_status = (
            STATUS_NEEDS_OWNER
            if on.strip().lower() in _OWNER_BLOCK_TARGETS
            else STATUS_BLOCKED
        )
        summary = f"Blocked on {on.strip()}: {note.strip()}" if note.strip() else f"Blocked on {on.strip()}"
        updates: dict[str, str | float | int] = {
            FIELD_STATUS: target_status,
            FIELD_NEXT_ACTION: summary,
            FIELD_HEARTBEAT: stamp,
        }
        self.update_item_fields(item["item_id"], updates)
        if comment:
            self._post_issue_comment(issue_number, summary)
        return {
            "issue_number": issue_number,
            "item_id": item["item_id"],
            "status": target_status,
            "next_action": summary,
            "heartbeat": stamp,
        }

    def done_issue(
        self,
        issue_number: int,
        *,
        note: str = "",
        next_action: str = "Overseer review",
        comment: bool = False,
    ) -> dict[str, Any]:
        """Move an issue to ``Review`` (never ``Done``; only the overseer closes Done)."""
        item = self.find_item_for_issue(issue_number)
        stamp = format_utc(utc_now(self._now_fn))
        updates: dict[str, str | float | int] = {
            FIELD_STATUS: STATUS_REVIEW,
            FIELD_NEXT_ACTION: next_action,
            FIELD_HEARTBEAT: stamp,
        }
        if note.strip():
            updates[FIELD_NOW] = note.strip()
        self.update_item_fields(item["item_id"], updates)
        if comment and note.strip():
            self._post_issue_comment(issue_number, f"Ready for review: {note.strip()}")
        return {
            "issue_number": issue_number,
            "item_id": item["item_id"],
            "status": STATUS_REVIEW,
            "now": note.strip() if note.strip() else item["now"],
            "next_action": next_action,
            "heartbeat": stamp,
        }

    # --- Stale detection (strictly read-only; Overseer Ruling #7) ---

    def find_stale(
        self,
        *,
        hours: float = 2.0,
        include_claimed: bool = False,
    ) -> list[dict[str, Any]]:
        """Report stale items without modifying or releasing any claim."""
        if hours < 0:
            raise BoardError("hours must be >= 0")
        now_dt = utc_now(self._now_fn)
        threshold = timedelta(hours=hours)
        active_statuses = {STATUS_IN_PROGRESS.lower()}
        if include_claimed:
            active_statuses.add(STATUS_CLAIMED.lower())

        stale: list[dict[str, Any]] = []
        for item in self.list_items():
            if item["status"].strip().lower() not in active_statuses:
                continue
            hb = parse_utc(item["heartbeat"])
            if hb is None:
                stale.append({**item, "stale_reason": "missing_heartbeat", "age_hours": None})
                continue
            age = now_dt - hb
            if age >= threshold:
                stale.append(
                    {
                        **item,
                        "stale_reason": "expired_heartbeat",
                        "age_hours": round(age.total_seconds() / 3600.0, 2),
                    }
                )
        return stale
