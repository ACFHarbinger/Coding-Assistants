"""The GitHub Project v2 board through ``gh`` (``github/project.rs``).

A board is ``{owner, project_number, columns: [{name, cards}], notice}``; a card has
``BoardCard``'s fields in serde order. ``CA_GH_PROJECT_OWNER`` and ``CA_GH_PROJECT_NUMBER``
pick the project, as in Rust.
"""

from __future__ import annotations

import os

from src.agents import github
from src.agents.store.errors import invalid

DEFAULT_PROJECT_OWNER = "ACFHarbinger"
DEFAULT_PROJECT_NUMBER = 21
DEFAULT_ISSUE_REPO = "ACFHarbinger/Coding-Assistants"
DEFAULT_BOARD_COLUMNS = ("Backlog", "On hold", "Ready", "Rejected", "In progress", "In review", "Done")
I64_MIN, I64_MAX = -(2**63), 2**63 - 1
U32_MAX = 2**32 - 1


def _as_i64(value: object) -> int | None:
    """``Value::as_i64``."""
    if isinstance(value, int) and not isinstance(value, bool) and I64_MIN <= value <= I64_MAX:
        return value
    return None


def _as_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _get(value: object, key: str) -> object:
    """``Value::get`` on an object; None for anything else."""
    return value.get(key) if isinstance(value, dict) else None


def parse_agent_issue_branch(branch: str) -> int | None:
    """``agent/<name>-<issue>`` -> the issue. The number after the last segment's first ``-``."""
    name = branch.rsplit("/", 1)[-1]
    if "-" not in name:
        return None
    after = name.split("-", 1)[1]
    digits = ""
    for ch in after:
        if not "0" <= ch <= "9":
            break
        digits += ch
    if not digits:
        return None
    value = int(digits)
    return value if value <= I64_MAX else None


def project_owner() -> str:
    return os.environ.get("CA_GH_PROJECT_OWNER", "").strip() or DEFAULT_PROJECT_OWNER


def project_number() -> int:
    raw = os.environ.get("CA_GH_PROJECT_NUMBER")
    if raw is not None:
        text = raw.strip()
        digits = text[1:] if text.startswith("+") else text
        if digits and all("0" <= c <= "9" for c in digits) and int(digits) <= U32_MAX:
            return int(digits)
    return DEFAULT_PROJECT_NUMBER


def card(
    card_id: str, kind: str, title: str, status: str, issue_number: int | None = None, url: str | None = None,
    labels: list[str] | None = None, github_assignees: list[str] | None = None,
    roster_assignees: list[str] | None = None, deadline: str | None = None,
    linked_branches: list[str] | None = None, size: str | None = None,
) -> dict:
    """A ``BoardCard`` dict in serde field order."""
    return {
        "id": card_id, "kind": kind, "title": title, "status": status, "issue_number": issue_number, "url": url,
        "labels": list(labels or []), "github_assignees": list(github_assignees or []),
        "roster_assignees": list(roster_assignees or []), "deadline": deadline,
        "linked_branches": list(linked_branches or []), "size": size,
    }


def _content_url(content: object) -> str | None:
    url = _as_str(_get(content, "url"))
    if url:
        return url
    number = _as_i64(_get(content, "number"))
    if number is None:
        return None
    repo = _as_str(_get(content, "repository")) or DEFAULT_ISSUE_REPO
    slug = "pull" if (_as_str(_get(content, "type")) or "Issue") == "PullRequest" else "issues"
    return f"https://github.com/{repo}/{slug}/{number}"


def _first(*values: str | None) -> str:
    """``a.or(b).unwrap_or(c)``: the first value that is not None (an empty string counts)."""
    return next(v for v in values if v is not None)


def _strings(value: object) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _card_from_item(item: object, linked: list[tuple[str, int]]) -> dict:
    content = _get(item, "content")
    issue = _as_i64(_get(content, "number"))
    assignees = []
    if isinstance(_get(item, "assignees"), list):
        for entry in _get(item, "assignees"):  # type: ignore[union-attr]
            login = entry if isinstance(entry, str) else _as_str(_get(entry, "login"))
            if login is not None:
                assignees.append(login)
    return card(
        _first(_as_str(_get(item, "id")), ""),
        "github",
        _first(_as_str(_get(item, "title")), _as_str(_get(content, "title")), "untitled"),
        _first(_as_str(_get(item, "status")), "Backlog"),
        issue_number=issue,
        url=_content_url(content),
        labels=_strings(_get(item, "labels")),
        github_assignees=assignees,
        linked_branches=[name for name, n in linked if n == issue] if issue is not None else [],
        size=_as_str(_get(item, "size")),
    )


def board_from_items(owner: str, number: int, items: list, linked: list[tuple[str, int]],
                     notice: str | None) -> dict:
    """Group items into the default columns; an unknown status gets a column at the end."""
    columns = [{"name": name, "cards": []} for name in DEFAULT_BOARD_COLUMNS]
    for item in items:
        new = _card_from_item(item, linked)
        column = next((c for c in columns if c["name"] == new["status"]), None)
        if column is None:
            columns.append({"name": new["status"], "cards": [new]})
        else:
            column["cards"].append(new)
    return {"owner": owner, "project_number": number, "columns": columns, "notice": notice}


def empty_project_board(notice: str | None) -> dict:
    return board_from_items(project_owner(), project_number(), [], [], notice)


def list_project_board(linked: list[tuple[str, int]]) -> dict:
    """The live board from ``gh project item-list``; ``StoreError`` when ``gh`` fails."""
    owner, number = project_owner(), project_number()
    value = github.gh_json(["project", "item-list", str(number), "--owner", owner, "--limit", "400",
                            "--format", "json"])
    items = _get(value, "items")
    return board_from_items(owner, number, items if isinstance(items, list) else [], linked, None)


def set_project_item_status(item_url: str, status: str) -> None:
    if not item_url.strip() or not status.strip():
        raise invalid("item url and status are required")
    github.gh_text(["project", "item-edit", str(project_number()), "--owner", project_owner(), "--url", item_url,
                    "--field", "Status", "--value", status])


# ---------------------------------------------------------------------------- serde decode


def _req(value: dict, key: str, check, what: str) -> object:
    if key not in value:
        raise ValueError(f"missing field `{key}`")
    if not check(value[key]):
        raise ValueError(f"`{key}` is not {what}")
    return value[key]


def _opt(value: dict, key: str, check, what: str) -> object:
    item = value.get(key)
    if item is not None and not check(item):
        raise ValueError(f"`{key}` is not {what}")
    return item


def _is_str_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def card_from_json(value: object) -> dict:
    """``BoardCard`` from its serde JSON, refusing what serde refuses (``ValueError``)."""
    if not isinstance(value, dict):
        raise ValueError("a card must be an object")
    is_str = lambda v: isinstance(v, str)  # noqa: E731
    return card(
        _req(value, "id", is_str, "a string"), _req(value, "kind", is_str, "a string"),
        _req(value, "title", is_str, "a string"), _req(value, "status", is_str, "a string"),
        issue_number=_opt(value, "issue_number", lambda v: _as_i64(v) is not None, "an integer"),
        url=_opt(value, "url", is_str, "a string"),
        labels=_req(value, "labels", _is_str_list, "a list of strings"),
        github_assignees=_req(value, "github_assignees", _is_str_list, "a list of strings"),
        roster_assignees=_req(value, "roster_assignees", _is_str_list, "a list of strings"),
        deadline=_opt(value, "deadline", is_str, "a string"),
        linked_branches=_req(value, "linked_branches", _is_str_list, "a list of strings"),
        size=_opt(value, "size", is_str, "a string"),
    )


def board_from_json(value: object) -> dict:
    """``ProjectBoard`` from its serde JSON (``ValueError`` on a shape serde would refuse)."""
    if not isinstance(value, dict):
        raise ValueError("a board must be an object")
    owner = _req(value, "owner", lambda v: isinstance(v, str), "a string")
    number = _req(value, "project_number", lambda v: _as_i64(v) is not None and 0 <= v <= U32_MAX, "a u32")
    raw_columns = _req(value, "columns", lambda v: isinstance(v, list), "a list")
    columns = []
    for column in raw_columns:  # type: ignore[union-attr]
        if not isinstance(column, dict):
            raise ValueError("a column must be an object")
        name = _req(column, "name", lambda v: isinstance(v, str), "a string")
        cards = _req(column, "cards", lambda v: isinstance(v, list), "a list")
        columns.append({"name": name, "cards": [card_from_json(c) for c in cards]})  # type: ignore[union-attr]
    notice = _opt(value, "notice", lambda v: isinstance(v, str), "a string")
    return {"owner": owner, "project_number": number, "columns": columns, "notice": notice}
