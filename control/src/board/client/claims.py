"""Issue claiming, starting, heartbeats, blocking, completion and stale-claim detection.

Mixed into :class:`BoardClient` (split out of ``board_client.py``)."""

from __future__ import annotations

import contextlib
import fcntl
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

from .config import (
    _CLAIM_COMMENT_RE,
    _OWNER_BLOCK_TARGETS,
    FIELD_AGENT,
    FIELD_HEARTBEAT,
    FIELD_NEXT_ACTION,
    FIELD_NOW,
    FIELD_STATUS,
    STATUS_BLOCKED,
    STATUS_CLAIMED,
    STATUS_IN_PROGRESS,
    STATUS_NEEDS_OWNER,
    STATUS_REVIEW,
    BoardError,
    format_utc,
    normalize_agent,
    parse_utc,
    utc_now,
)


class _ClaimsMixin:
    """Issue claiming, starting, heartbeats, blocking, completion and stale-claim detection."""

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
