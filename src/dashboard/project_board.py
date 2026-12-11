"""The overseer's kanban: GitHub Project #34 mirrored read-only, plus agent bus tasks as cards.

``GET /board/project`` merges the Project's items (columns in the order of its Status field)
with the bus board (``bus.board_report``). GitHub is read at most once per ``CACHE_SECONDS``
per process, behind a lock; when a read fails the last good board is served (``source``
``cache``) and it is also kept in ``<data>/dashboard/project_board_cache.json`` so a restart can
serve it. Bus cards are rebuilt on every request.

``POST /board/project/move`` sets the Status of one GitHub card. Bus tasks never move here.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from src.board.client import (
    FIELD_STATUS,
    STATUS_BACKLOG,
    STATUS_BLOCKED,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_READY,
    STATUS_REVIEW,
    BoardClient,
    BoardConfig,
    BoardError,
    format_utc,
    normalize_agent,
    utc_now,
)
from src.dashboard import bus as agent_bus
from src.shared.errors import JobError
from src.shared.paths import data_root

CACHE_SECONDS = 30.0
CACHE_FILE = "project_board_cache.json"
DEFAULT_COLUMNS = (STATUS_BACKLOG, STATUS_READY, STATUS_IN_PROGRESS, STATUS_BLOCKED,
                   STATUS_REVIEW, STATUS_DONE)
BUS_STATUS = {
    "open": STATUS_READY,
    "in_progress": STATUS_IN_PROGRESS,
    "blocked": STATUS_BLOCKED,
    "review": STATUS_REVIEW,
    "done": STATUS_DONE,
}
BUS_PREFIX = "bus:"
MOVE_REFUSED = "only GitHub cards move here; bus tasks move on the bus"


def _agent(raw: Any) -> str | None:
    text = str(raw or "").strip()
    return normalize_agent(text) if text else None


def _gh_error(exc: Exception) -> str:
    """The first line of gh's stderr out of a ``BoardError`` (``gh <args> failed: <stderr>``)."""
    text = str(exc)
    head, sep, tail = text.partition(" failed: ")
    if sep and head.startswith("gh "):
        text = tail
    lines = text.strip().splitlines()
    return lines[0].strip() if lines else "unknown error"


def _github_card(item: dict[str, Any], updated_at: str | None) -> dict[str, Any]:
    return {
        "id": item["item_id"],
        "kind": "github",
        "title": item["title"],
        "status": item["status"].strip(),
        "issue_number": item["issue_number"],
        "url": item["issue_url"] or None,
        "labels": item["labels"],
        "agent": _agent(item["agent"]),
        "lane": item["lane"] or None,
        "priority": item["priority"] or None,
        "size": item["size"] or None,
        "updated_at": updated_at,
        "stale": False,
        "movable": True,
    }


def bus_cards(now: datetime | None = None) -> list[dict[str, Any]]:
    """Bus tasks as cards. A card is stale when an open claim on its task is stale on the bus."""
    board = agent_bus.board_report(now)["board"]
    stale_tasks = {str(row["task"]) for row in agent_bus.claims_report(now)["stale"]
                   if row.get("task")}
    return [{
        "id": BUS_PREFIX + str(task["task"]),
        "kind": "bus",
        "title": str(task.get("title") or task["task"]),
        "status": str(task.get("status") or ""),  # bus status; place() turns it into a column
        "issue_number": None,
        "url": None,
        "labels": [],
        "agent": _agent(task.get("assignee")),
        "lane": None,
        "priority": None,
        "size": None,
        "updated_at": task.get("updated_at"),
        "stale": str(task["task"]) in stale_tasks,
        "movable": False,
    } for task in board]


def place(options: list[str], github: list[dict[str, Any]],
          bus: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Columns in option order, then one trailing column per unknown GitHub status."""
    columns: dict[str, list[dict[str, Any]]] = {name: [] for name in options}
    by_lower = {name.lower(): name for name in options}
    first = options[0] if options else STATUS_BACKLOG
    for card in github:
        status = card["status"]
        name = by_lower.get(status.lower(), status) if status else first
        columns.setdefault(name, []).append({**card, "status": name})
    for card in bus:
        name = BUS_STATUS.get(card["status"].lower(), "")
        name = by_lower.get(name.lower(), first)
        columns.setdefault(name, []).append({**card, "status": name})
    return [{"name": name, "cards": cards} for name, cards in columns.items()]


class ProjectBoard:
    """The GitHub half of the board, its 30 s cache and its last good copy on disk."""

    def __init__(self, client: BoardClient | None = None, *,
                 cache_path: Path | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 now_fn: Callable[[], datetime] | None = None) -> None:
        if client is None:
            client = BoardClient(BoardConfig.from_env(data_dir=data_root()))
        self.client = client
        self.cache_path = cache_path or client.config.dashboard_dir / CACHE_FILE
        self._clock = clock
        self._now_fn = now_fn
        self._lock = threading.Lock()
        self._attempted_at: float | None = None  # clock time of the last gh read, good or not
        self._error: str | None = None  # gh stderr of the last read when it failed
        self._good: dict[str, Any] | None = self._read_disk()

    # --- the GitHub half --------------------------------------------------------------------

    def _read_disk(self) -> dict[str, Any] | None:
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if (not isinstance(data, dict) or data.get("project") != self._project()
                or not isinstance(data.get("options"), list)
                or not isinstance(data.get("cards"), list)):
            return None
        return data

    def _write_disk(self, good: dict[str, Any]) -> None:
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(good, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, self.cache_path)
        except OSError:
            pass  # the in-memory copy still serves this process

    def _project(self) -> dict[str, Any]:
        return {"owner": self.client.config.owner, "number": self.client.config.project_number}

    def _fetch(self) -> dict[str, Any]:
        # A live schema read keeps GitHub's option order; the client's disk copy is sorted.
        schema = self.client.load_schema(refresh=True)
        status = (schema.get("fields") or {}).get(FIELD_STATUS) or {}
        options = list((status.get("options") or {}).keys())
        items = self.client.list_items()
        times = self.client.item_update_times([item["item_id"] for item in items if item["item_id"]])
        cards = [_github_card(item, times.get(item["item_id"])) for item in items]
        return {"project": self._project(), "options": options, "cards": cards,
                "fetched_at": format_utc(utc_now(self._now_fn))}

    def github(self) -> tuple[dict[str, Any] | None, str, str | None]:
        """The last good GitHub board, its source and the last gh error; reads GitHub when due."""
        with self._lock:
            now = self._clock()
            if self._attempted_at is None or now - self._attempted_at >= CACHE_SECONDS:
                self._attempted_at = now
                try:
                    good = self._fetch()
                except BoardError as exc:
                    self._error = _gh_error(exc)
                else:
                    self._error = None
                    self._good = good
                    self._write_disk(good)
            if self._good is None:
                return None, "none", self._error
            return self._good, "cache" if self._error else "live", self._error

    def drop_cache(self) -> None:
        with self._lock:
            self._attempted_at = None

    # --- the routes -------------------------------------------------------------------------

    def report(self) -> dict[str, Any]:
        good, source, error = self.github()
        notice = f"GitHub unreachable: {error}" if error else None
        if source == "none" and notice is None:
            notice = "GitHub has not been read yet"
        try:
            bus = bus_cards()
        except JobError as exc:
            bus = []
            notice = f"{notice}; agent bus: {exc}" if notice else f"agent bus: {exc}"
        options = good["options"] if good else list(DEFAULT_COLUMNS)
        return {
            "project": self._project(),
            "columns": place(options, good["cards"] if good else [], bus),
            "fetched_at": good["fetched_at"] if good else None,
            "source": source,
            "notice": notice,
        }

    def move(self, body: dict[str, Any] | None) -> dict[str, Any]:
        if not isinstance(body, dict):
            raise JobError("JSON object body required", 400)
        item_id, status = body.get("id"), body.get("status")
        if not isinstance(item_id, str) or not isinstance(status, str):
            raise JobError("id and status must be strings", 400)
        if item_id.startswith(BUS_PREFIX):
            raise JobError(MOVE_REFUSED, 400)
        good, _, _ = self.github()
        if good is None or not any(card["id"] == item_id for card in good["cards"]):
            raise JobError(MOVE_REFUSED, 400)
        option = next((name for name in good["options"]
                       if name.lower() == status.strip().lower()), None)
        if option is None:
            raise JobError(f"unknown status: {status}", 400)
        try:
            self.client.update_item_fields(item_id, {FIELD_STATUS: option})
        except BoardError as exc:
            raise JobError(f"GitHub: {_gh_error(exc)}", 502) from exc
        self.drop_cache()
        return {"ok": True, "board": self.report()}


_service: ProjectBoard | None = None
_service_lock = threading.Lock()


def service() -> ProjectBoard:
    """The process's board, built on first use (the data root is read then, not at import)."""
    global _service
    with _service_lock:
        if _service is None:
            _service = ProjectBoard()
        return _service


def use(board: ProjectBoard | None) -> None:
    """Swap the process's board (tests), or drop it so the next call builds a new one."""
    global _service
    with _service_lock:
        _service = board


def report() -> dict[str, Any]:
    return service().report()


def move(body: dict[str, Any] | None) -> dict[str, Any]:
    return service().move(body)
