"""Markdown notes with an answer board, attached to overseer tasks.

A note is a markdown document. Questions live inline as fenced ``ask`` blocks
holding one JSON object (or a list of objects)::

    ```ask
    {"id": "q1", "type": "single", "prompt": "Which one?",
     "options": ["A", "B"], "other": true}
    ```

Question types: ``single`` (pick one, optional "other" text), ``multi`` (pick
all that apply, optional "other" text), ``text`` (paragraph), ``short`` (one
line), ``scale`` (integer between ``min`` and ``max``) and ``yesno``.
Answers are stored on the task and can be read back with
``task answers <id>`` so an agent can act on them.
"""

from __future__ import annotations

import json
import re
from typing import Any

from src.shared.errors import JobError

MARKDOWN_MAX = 120_000
TYPES = ("single", "multi", "text", "short", "scale", "yesno")
OTHER = "__other__"

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
_FENCE_RE = re.compile(r"^```ask[ \t]*\n(.*?)\n```[ \t]*$", re.DOTALL | re.MULTILINE)
_PROMPT = 600
_OPTION = 200
_TEXT = 8000
_SHORT = 300


def _clip(value: object, limit: int, field: str) -> str:
    text = "" if value is None else str(value).strip()
    if len(text) > limit:
        raise JobError(f"{field} is too long (max {limit})")
    return text


def _question(raw: object) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise JobError("each ask block must hold a JSON object or a list of objects")
    qid = str(raw.get("id") or "").strip()
    if not _ID_RE.fullmatch(qid):
        raise JobError(f"question id {qid!r} must be lowercase letters, digits, - or _ (max 40)")
    kind = str(raw.get("type") or "").strip()
    if kind not in TYPES:
        raise JobError(f"question {qid}: type must be one of {', '.join(TYPES)}")
    prompt = _clip(raw.get("prompt"), _PROMPT, f"question {qid} prompt")
    if not prompt:
        raise JobError(f"question {qid}: prompt is required")
    question: dict[str, Any] = {
        "id": qid,
        "type": kind,
        "prompt": prompt,
        "required": raw.get("required", True) is not False,
    }
    hint = _clip(raw.get("hint"), _PROMPT, f"question {qid} hint")
    if hint:
        question["hint"] = hint
    if kind in ("single", "multi"):
        options = raw.get("options")
        if not isinstance(options, list) or not 2 <= len(options) <= 12:
            raise JobError(f"question {qid}: options must be a list of 2 to 12 choices")
        cleaned = [_clip(o, _OPTION, f"question {qid} option") for o in options]
        if any(not o for o in cleaned) or len(set(cleaned)) != len(cleaned):
            raise JobError(f"question {qid}: options must be non-empty and unique")
        question["options"] = cleaned
        question["other"] = raw.get("other", False) is True
        if question["other"]:
            question["other_label"] = _clip(raw.get("other_label") or "Something else", _OPTION, "other_label")
    if kind == "scale":
        low, high = raw.get("min", 1), raw.get("max", 5)
        if not (isinstance(low, int) and isinstance(high, int)) or isinstance(low, bool) or isinstance(high, bool):
            raise JobError(f"question {qid}: scale min and max must be integers")
        if not 0 <= low < high <= 10:
            raise JobError(f"question {qid}: scale needs 0 <= min < max <= 10")
        question["min"], question["max"] = low, high
        question["low_label"] = _clip(raw.get("low_label"), _OPTION, "low_label")
        question["high_label"] = _clip(raw.get("high_label"), _OPTION, "high_label")
    return question


def parse_questions(markdown: str) -> list[dict[str, Any]]:
    """Return the validated questions of a note, in document order."""
    questions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for match in _FENCE_RE.finditer(markdown or ""):
        try:
            payload = json.loads(match.group(1))
        except ValueError as exc:
            raise JobError(f"ask block is not valid JSON: {exc}") from exc
        for raw in payload if isinstance(payload, list) else [payload]:
            question = _question(raw)
            if question["id"] in seen:
                raise JobError(f"duplicate question id {question['id']!r}")
            seen.add(question["id"])
            questions.append(question)
    return questions


def make_doc(markdown: object) -> dict[str, Any]:
    text = str(markdown or "").replace("\r\n", "\n")
    if not text.strip():
        raise JobError("markdown is required")
    if len(text) > MARKDOWN_MAX:
        raise JobError(f"markdown is too long (max {MARKDOWN_MAX})")
    return {"markdown": text, "questions": parse_questions(text)}


def _clean_answer(question: dict[str, Any], raw: object) -> object:
    """Validate one answer without requiring it. Returns the stored form, or None when empty."""
    kind = question["type"]
    qid = question["id"]
    if raw is None or raw == "":
        return None
    if kind in ("text", "short"):
        return _clip(raw, _TEXT if kind == "text" else _SHORT, f"answer {qid}") or None
    if kind == "yesno":
        if raw not in ("yes", "no"):
            raise JobError(f"answer {qid}: must be yes or no")
        return raw
    if kind == "scale":
        if isinstance(raw, bool) or not isinstance(raw, int) or not question["min"] <= raw <= question["max"]:
            raise JobError(f"answer {qid}: must be an integer from {question['min']} to {question['max']}")
        return raw
    if not isinstance(raw, dict):
        raise JobError(f"answer {qid}: expected an object")
    options = question["options"]
    other = _clip(raw.get("other"), _TEXT, f"answer {qid} other")
    if other and not question.get("other"):
        raise JobError(f"answer {qid}: this question has no other option")
    if kind == "single":
        choice = str(raw.get("choice") or "")
        if choice and choice != OTHER and choice not in options:
            raise JobError(f"answer {qid}: unknown choice")
        if choice == OTHER and not question.get("other"):
            raise JobError(f"answer {qid}: this question has no other option")
        if not choice:
            return None
        return {"choice": choice, "other": other if choice == OTHER else ""}
    choices = raw.get("choices") or []
    if not isinstance(choices, list) or any(c not in options for c in choices):
        raise JobError(f"answer {qid}: unknown choice")
    ordered = [o for o in options if o in choices]
    if not ordered and not other:
        return None
    return {"choices": ordered, "other": other}


def clean_answers(questions: list[dict[str, Any]], raw: object, *, submit: bool) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise JobError("answers must be an object")
    known = {q["id"]: q for q in questions}
    for key in raw:
        if key not in known:
            raise JobError(f"unknown question {key!r}")
    values: dict[str, Any] = {}
    for qid, question in known.items():
        value = _clean_answer(question, raw.get(qid))
        if value is not None:
            values[qid] = value
    if submit:
        missing = [q["id"] for q in questions if q["required"] and not _is_answered(q, values.get(q["id"]))]
        if missing:
            raise JobError("answer the required questions first: " + ", ".join(missing))
    return values


def _is_answered(question: dict[str, Any], value: object) -> bool:
    if value is None:
        return False
    if question["type"] == "single" and isinstance(value, dict):
        return bool(value["choice"]) and (value["choice"] != OTHER or bool(value["other"]))
    return True


def summary(note: dict[str, Any]) -> str:
    """Plain-text answers for an agent reading the result."""
    doc = note.get("doc") or {}
    answers = (note.get("answers") or {}).get("values") or {}
    lines: list[str] = []
    for question in doc.get("questions") or []:
        value = answers.get(question["id"])
        lines.append(f"[{question['id']}] {question['prompt']}")
        lines.append("  -> " + _render(question, value))
    return "\n".join(lines)


def _render(question: dict[str, Any], value: object) -> str:
    if value is None:
        return "(no answer)"
    if question["type"] == "single" and isinstance(value, dict):
        if value["choice"] == OTHER:
            return f"other: {value['other']}"
        return str(value["choice"])
    if question["type"] == "multi" and isinstance(value, dict):
        parts = list(value["choices"]) + ([f"other: {value['other']}"] if value["other"] else [])
        return "; ".join(parts) if parts else "(none)"
    return str(value)
