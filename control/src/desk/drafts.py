"""Prompt drafts. Accepting a draft queues a job. The model does not accept one."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone

from src.artlab.artgate import screen_prompt
from src.artlab.jobs import JobError, create_job, data_root, workflow_names

_LOCK = threading.Lock()
_NAME = __import__("re").compile(r"^[a-f0-9]{32}$")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dir():
    path = data_root() / "desk" / "drafts"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _public(record: dict) -> dict:
    return {
        "id": record["id"],
        "title": record.get("title") or "",
        "workflow": record.get("workflow") or "",
        "asset_id": record.get("asset_id") or "",
        "prompt": record.get("prompt") or "",
        "seed": record.get("seed") or 0,
        "status": record.get("status") or "open",
        "created": record.get("created") or "",
        "job_id": record.get("job_id") or "",
    }


def list_drafts() -> list[dict]:
    found = []
    with _LOCK:
        for path in _dir().glob("*.json"):
            if not _NAME.fullmatch(path.stem):
                continue
            found.append(_public(json.loads(path.read_text(encoding="utf-8"))))
    found.sort(key=lambda item: item["created"], reverse=True)
    return found


def _save(record: dict) -> None:
    path = _dir() / f"{record['id']}.json"
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def create_draft(*, title: str, workflow: str, asset_id: str, prompt: str, seed: object) -> dict:
    if not isinstance(title, str) or not title.strip():
        title = "Untitled draft"
    if len(title) > 80:
        raise JobError("title is too long")
    if not isinstance(workflow, str) or workflow not in workflow_names():
        raise JobError("unknown workflow")
    if not isinstance(prompt, str) or not prompt.strip():
        raise JobError("prompt is empty")
    refusal = screen_prompt(prompt)
    if refusal:
        raise JobError(refusal, 422)
    if asset_id and (not isinstance(asset_id, str) or not __import__("re").fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}", asset_id)):
        raise JobError("asset id must be a short token")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0 or seed > 2_147_483_647:
        raise JobError("seed must be an integer from 0 to 2147483647")
    record = {
        "id": uuid.uuid4().hex,
        "title": title.strip(),
        "workflow": workflow,
        "asset_id": asset_id or "",
        "prompt": prompt,
        "seed": seed,
        "status": "open",
        "created": _now(),
        "job_id": "",
    }
    with _LOCK:
        _save(record)
    return _public(record)


def draft_text(draft_id: str) -> str:
    if not _NAME.fullmatch(draft_id or ""):
        raise JobError("unknown draft", 404)
    path = _dir() / f"{draft_id}.json"
    if not path.is_file():
        raise JobError("unknown draft", 404)
    return str(json.loads(path.read_text(encoding="utf-8")).get("prompt") or "")


def accept_draft(draft_id: str) -> dict:
    if not _NAME.fullmatch(draft_id or ""):
        raise JobError("unknown draft", 404)
    with _LOCK:
        path = _dir() / f"{draft_id}.json"
        if not path.is_file():
            raise JobError("unknown draft", 404)
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("status") == "accepted":
            raise JobError("draft is already accepted", 409)
        job = create_job(
            workflow=record["workflow"],
            prompt=record["prompt"],
            seed=record["seed"],
            asset_id=record.get("asset_id") or None,
        )
        record["status"] = "accepted"
        record["job_id"] = job["id"]
        _save(record)
    return {"draft": _public(record), "job": job}
