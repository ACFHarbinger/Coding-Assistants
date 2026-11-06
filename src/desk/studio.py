"""Asset boards. A model may propose a prompt variant. The human accepts it."""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone

from src.artlab.artgate import screen_prompt
from src.artlab.jobs import JobError, create_job, data_root, workflow_names
from src.desk.assist import assist

_LOCK = threading.Lock()
_ID = re.compile(r"^[a-f0-9]{32}$")
_ASSET = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dir():
    path = data_root() / "desk" / "studio"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _public(record: dict) -> dict:
    return {
        "id": record["id"],
        "asset_id": record["asset_id"],
        "workflow": record["workflow"],
        "brief": record.get("brief") or "",
        "prompt": record.get("prompt") or "",
        "seed": record.get("seed") or 0,
        "status": record.get("status") or "brief",
        "variants": list(record.get("variants") or []),
        "job_id": record.get("job_id") or "",
        "created": record.get("created") or "",
    }


def _load(board_id: str) -> dict:
    if not _ID.fullmatch(board_id or ""):
        raise JobError("unknown board", 404)
    path = _dir() / f"{board_id}.json"
    if not path.is_file():
        raise JobError("unknown board", 404)
    return json.loads(path.read_text(encoding="utf-8"))


def _save(record: dict) -> None:
    path = _dir() / f"{record['id']}.json"
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def list_boards() -> list[dict]:
    found = []
    with _LOCK:
        for path in _dir().glob("*.json"):
            if _ID.fullmatch(path.stem):
                found.append(_public(json.loads(path.read_text(encoding="utf-8"))))
    found.sort(key=lambda item: item["created"], reverse=True)
    return found


def _check_prompt(prompt: str) -> str:
    if not isinstance(prompt, str) or not prompt.strip():
        raise JobError("prompt is empty")
    if len(prompt) > 4000:
        raise JobError("prompt is too long")
    refusal = screen_prompt(prompt)
    if refusal:
        raise JobError(refusal, 422)
    return prompt


def create_board(*, asset_id: str, brief: str, prompt: str, workflow: str, seed: object) -> dict:
    if not isinstance(asset_id, str) or not _ASSET.fullmatch(asset_id):
        raise JobError("asset id must be a short token")
    if not isinstance(workflow, str) or workflow not in workflow_names():
        raise JobError("unknown workflow")
    if not isinstance(brief, str) or len(brief) > 1000:
        raise JobError("brief is too long")
    prompt = _check_prompt(prompt)
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0 or seed > 2_147_483_647:
        raise JobError("seed must be an integer from 0 to 2147483647")
    record = {
        "id": uuid.uuid4().hex,
        "asset_id": asset_id,
        "workflow": workflow,
        "brief": brief.strip(),
        "prompt": prompt,
        "seed": seed,
        "status": "brief",
        "variants": [
            {"id": uuid.uuid4().hex, "source": "human", "prompt": prompt, "accepted": True},
        ],
        "job_id": "",
        "created": _now(),
    }
    with _LOCK:
        _save(record)
    return _public(record)


def add_variant(board_id: str, prompt: str, source: str = "human") -> dict:
    if source not in {"human", "llm"}:
        raise JobError("variant source must be human or llm")
    prompt = _check_prompt(prompt)
    with _LOCK:
        record = _load(board_id)
        record.setdefault("variants", []).append(
            {"id": uuid.uuid4().hex, "source": source, "prompt": prompt, "accepted": False}
        )
        record["status"] = "draft"
        _save(record)
        return _public(record)


def assist_board(board_id: str) -> dict:
    record = _load(board_id)
    suggestion = assist(record.get("prompt") or "", 9933)
    text = suggestion.get("text") or ""
    if suggestion.get("available") and text and screen_prompt(text) is None:
        board = add_variant(board_id, text, "llm")
    else:
        board = _public(record)
        if text and screen_prompt(text):
            suggestion = {**suggestion, "error": "suggestion is outside the T0 pipeline"}
            suggestion["text"] = ""
    return {"board": board, "suggestion": suggestion}


def accept_variant(board_id: str, variant_id: str, *, queue: bool = False) -> dict:
    if not isinstance(variant_id, str) or not variant_id:
        raise JobError("unknown variant", 404)
    job = None
    with _LOCK:
        record = _load(board_id)
        chosen = None
        for variant in record.get("variants") or []:
            variant["accepted"] = variant.get("id") == variant_id
            if variant["accepted"]:
                chosen = variant
        if chosen is None:
            raise JobError("unknown variant", 404)
        record["prompt"] = chosen["prompt"]
        record["status"] = "review"
        if queue:
            job = create_job(
                workflow=record["workflow"],
                prompt=record["prompt"],
                seed=record["seed"],
                asset_id=record["asset_id"],
            )
            record["job_id"] = job["id"]
            record["status"] = "queued"
        _save(record)
    return {"board": _public(record), "job": job}
