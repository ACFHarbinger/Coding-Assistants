"""Control API for the agent bus: claims, feed, board, questions, and overseer answers.

Reads ``.agent/bus/events.jsonl`` (via ``ci/agent/bus_log.py``) when present or selected
through ``ROGUE_PLAY_BUS_LOG`` / a ``.jsonl`` ``ROGUE_PLAY_BUS``, falling back to legacy
``.agent/cache/AGENT_BUS.md`` (via ``ci/agent/bus_parse.py``) until cutover. Only
``POST /bus/answer`` and ``POST /bus/task`` (both OVERSEER-only) append to ``events.jsonl``;
all ``GET`` routes are strictly read-only and never expose absolute paths.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from common.paths import app_root, repo_root

from src.shared.errors import JobError

REPO_ROOT = repo_root()
_CI_AGENT_DIR = app_root() / "ci" / "agent"
_PARSER_PATH = _CI_AGENT_DIR / "bus_parse.py"
_LOG_PATH = _CI_AGENT_DIR / "bus_log.py"
_PARSER_MODULE = "rp_bus_parse"
_LOG_MODULE = "rp_bus_log"

FEED_LIMIT = 40


def _load_module(name: str, path: Path):
    module = sys.modules.get(name)
    if module is not None:
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise JobError(f"bus module {name} is not available", 500)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _parser():
    return _load_module(_PARSER_MODULE, _PARSER_PATH)


def _bus_log():
    return _load_module(_LOG_MODULE, _LOG_PATH)


def _resolve_active_path() -> Path:
    """Choose the active bus file: ROGUE_PLAY_BUS_LOG > ROGUE_PLAY_BUS > events.jsonl > AGENT_BUS.md."""
    log_mod = _bus_log()
    parser = _parser()
    env_log = os.environ.get(log_mod.ENV_BUS_LOG, "").strip()
    if env_log:
        return Path(env_log)
    env_bus = os.environ.get(parser.ENV_BUS, "").strip()
    if env_bus:
        return Path(env_bus)
    try:
        default_log = log_mod.default_bus_log_path(start=REPO_ROOT)
    except OSError:
        default_log = None
    if default_log is not None and default_log.is_file():
        return default_log
    try:
        return parser.resolve_bus_path(start=REPO_ROOT)
    except Exception as exc:
        raise JobError("agent bus path could not be resolved", 500) from exc


def _analyze_active(now: datetime | None = None) -> tuple[Path, dict[str, Any]]:
    path = _resolve_active_path()
    try:
        if path.suffix == ".jsonl":
            return path, _bus_log().analyze_log_file(path, now=now)
        return path, _parser().analyze_file(path, now)
    except FileNotFoundError as exc:
        raise JobError("agent bus file not found", 404) from exc
    except Exception as exc:
        if isinstance(exc, JobError):
            raise
        raise JobError(f"agent bus could not be read: {exc}", 500) from exc


def claims_report(now: datetime | None = None) -> dict[str, Any]:
    _, result = _analyze_active(now)
    return {
        "open_claims": result["open_claims"],
        "gpu_slots": result["gpu_slots"],
        "stale": result["stale"],
        "bus_path_name": result["bus_path_name"],
        "posts": result["posts"],
        "now": result["now"],
        "stale_after_minutes": result["stale_after_minutes"],
    }


def board_report(now: datetime | None = None) -> dict[str, Any]:
    _, result = _analyze_active(now)
    return {
        "board": result.get("board", []),
        "bus_path_name": result["bus_path_name"],
        "posts": result["posts"],
        "now": result["now"],
    }


def questions_report(
    now: datetime | None = None, *, include_answered: bool = False
) -> dict[str, Any]:
    _, result = _analyze_active(now)
    all_questions = result.get("questions", [])
    waiting = [q for q in all_questions if not q.get("answered")]
    shown = all_questions if include_answered else waiting
    return {
        "questions": shown,
        "all_count": len(all_questions),
        "waiting_count": len(waiting),
        "bus_path_name": result["bus_path_name"],
        "posts": result["posts"],
        "now": result["now"],
    }


def feed(limit: int = FEED_LIMIT) -> dict[str, Any]:
    """Recent bus events, newest last, plus the open-claim summary. Read-only."""
    try:
        value = FEED_LIMIT if limit is None else int(limit)
    except (TypeError, ValueError) as exc:
        raise JobError("limit must be an integer", 400) from exc
    keep = min(max(value, 1), 200)

    path, report = _analyze_active()
    if path.suffix == ".jsonl":
        events = report.get("events", [])[-keep:]
    else:
        parser = _parser()
        text = path.read_text(encoding="utf-8")
        posts = parser.parse_posts(text)
        events = [
            {
                "line": post.line,
                "when": post.ts.isoformat(timespec="minutes") if post.ts else "",
                "time_known": bool(post.time_known),
                "agent": post.agent_label or post.agent_key,
                "kind": post.kind,
                "title": post.title,
            }
            for post in posts[-keep:]
        ]

    return {
        "events": events,
        "open_claims": report["open_claims"],
        "gpu_slots": report["gpu_slots"],
        "stale": report["stale"],
        "bus_path_name": report["bus_path_name"],
        "posts": report["posts"],
        "now": report["now"],
    }


def post_answer(payload: dict[str, Any] | None, *, actor: str = "overseer") -> dict[str, Any]:
    """Append an overseer ``answer`` event for an existing ``question`` in ``events.jsonl``."""
    if not isinstance(payload, dict):
        raise JobError("JSON object body required", 400)
    reply_to = payload.get("reply_to")
    if not isinstance(reply_to, str) or not reply_to.strip():
        raise JobError("reply_to is required", 400)
    reply_to = reply_to.strip()

    option_key = payload.get("option")
    body_text = payload.get("body", "")
    if option_key is not None and not isinstance(option_key, str):
        raise JobError("option must be a string", 400)
    if not isinstance(body_text, str):
        raise JobError("body must be a string", 400)
    option_key = option_key.strip() if isinstance(option_key, str) and option_key.strip() else None
    body_text = body_text.strip()
    if not option_key and not body_text:
        raise JobError("provide 'option' or 'body'", 400)

    log_mod = _bus_log()
    try:
        log_path = log_mod.resolve_bus_log_path(start=REPO_ROOT)
    except Exception as exc:
        raise JobError("agent bus log path could not be resolved", 500) from exc
    if not log_path.is_file():
        raise JobError("agent bus log not found", 404)

    try:
        state = log_mod.analyze_log_file(log_path)
    except log_mod.BusLogError as exc:
        raise JobError(str(exc), 500) from exc

    question = next((q for q in state["questions"] if q["id"] == reply_to), None)
    if question is None:
        raise JobError(f"question {reply_to!r} not found", 404)

    if option_key is not None and question.get("options"):
        valid_keys = {o["key"]: o["label"] for o in question["options"]}
        if option_key not in valid_keys:
            raise JobError(
                f"unknown option {option_key!r}; expected one of {', '.join(sorted(valid_keys))}",
                400,
            )
        chosen_label = valid_keys[option_key]
        final_body = f"({option_key}) {chosen_label}" + (f"\n\n{body_text}" if body_text else "")
    elif option_key is not None:
        final_body = f"({option_key})" + (f"\n\n{body_text}" if body_text else "")
    else:
        final_body = body_text

    try:
        ev = log_mod.make_event(
            sender=actor,
            ev_type="answer",
            to=[question["from"]],
            task=question.get("task"),
            title=f"Answer: {question['title']}",
            reply_to=reply_to,
            body=final_body,
        )
        saved = log_mod.append_event(log_path, ev)
    except log_mod.BusLogError as exc:
        raise JobError(str(exc), 400) from exc

    return {"event": saved, "question_id": reply_to}


def post_task(payload: dict[str, Any] | None, *, actor: str = "overseer") -> dict[str, Any]:
    """Append a structured overseer ``task`` event to ``events.jsonl``."""
    if not isinstance(payload, dict):
        raise JobError("JSON object body required", 400)
    raw_title = payload.get("title")
    if not isinstance(raw_title, str) or not raw_title.strip():
        raise JobError("title is required", 400)
    title = raw_title.strip()

    raw_body = payload.get("body", "")
    if raw_body is None:
        raw_body = ""
    if not isinstance(raw_body, str):
        raise JobError("body must be a string", 400)
    body_text = raw_body.strip() or title

    raw_task = payload.get("task")
    if raw_task is not None and not isinstance(raw_task, str):
        raise JobError("task must be a string", 400)
    task_id = raw_task.strip() if isinstance(raw_task, str) and raw_task.strip() else None

    raw_to = payload.get("to")
    recipients: list[str] = []
    if isinstance(raw_to, str):
        recipients = [item.strip() for item in raw_to.split(",") if item.strip()]
    elif isinstance(raw_to, list):
        if not all(isinstance(item, str) for item in raw_to):
            raise JobError("to entries must be strings", 400)
        recipients = [item.strip() for item in raw_to if item.strip()]
    elif raw_to is not None:
        raise JobError("to must be a string or list of strings", 400)

    raw_status = payload.get("status", "open")
    if not isinstance(raw_status, str) or not raw_status.strip():
        raise JobError("status must be a non-empty string", 400)
    status = raw_status.strip()

    log_mod = _bus_log()
    try:
        log_path = log_mod.resolve_bus_log_path(start=REPO_ROOT)
    except Exception as exc:
        raise JobError("agent bus log path could not be resolved", 500) from exc

    if task_id is None:
        import uuid

        task_id = f"T-{uuid.uuid4().hex[:6]}"

    try:
        ev = log_mod.make_event(
            sender=actor,
            ev_type="task",
            to=recipients or None,
            task=task_id,
            title=title,
            status=status,
            body=body_text,
        )
        saved = log_mod.append_event(log_path, ev)
    except log_mod.BusLogError as exc:
        raise JobError(str(exc), 400) from exc

    return {"event": saved, "task": task_id}
