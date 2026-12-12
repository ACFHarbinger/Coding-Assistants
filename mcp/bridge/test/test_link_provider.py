"""``LinkProvider`` local tools: in-process tools beside the forwarded ones."""

from __future__ import annotations

from typing import Any

import pytest

from app_link import LinkError
from link_provider import Gate, LinkProvider, LocalTool


def schema(name: str) -> dict[str, Any]:
    return {"name": name, "description": name, "inputSchema": {"type": "object", "properties": {}}}


class RecordingLink:
    def __init__(self) -> None:
        self.requests: list[tuple[str, Any]] = []

    def request(self, op: str, args: Any) -> Any:
        self.requests.append((op, args))
        if op == "down":
            raise LinkError("plugin is down")
        return {"op": op}


GATE = Gate(schema=schema("gated"), flag="--allow-gated", disabled="gated is off")


def provider(local: list[LocalTool], allow_gated: bool = False) -> tuple[LinkProvider, RecordingLink]:
    link = RecordingLink()
    return LinkProvider("s", "1", [schema("a"), schema("down")], GATE, link, allow_gated, local), link


def test_no_local_tools_leaves_the_list_and_calls_as_before() -> None:
    plain, link = provider([])
    assert [t["name"] for t in plain.tools()] == ["a", "down"]
    assert plain.call("a", {"x": 1}) == ('{\n  "op": "a"\n}', False)
    assert link.requests == [("a", {"x": 1})]
    gated, _ = provider([], allow_gated=True)
    assert [t["name"] for t in gated.tools()] == ["a", "down", "gated"]


def test_local_tools_follow_the_link_and_gated_tools() -> None:
    local = [LocalTool(schema("l1"), lambda args: {}), LocalTool(schema("l2"), lambda args: {})]
    assert [t["name"] for t in provider(local)[0].tools()] == ["a", "down", "l1", "l2"]
    assert [t["name"] for t in provider(local, True)[0].tools()] == [
        "a", "down", "gated", "l1", "l2",
    ]


def test_local_call_runs_in_process_and_is_not_forwarded() -> None:
    seen: list[Any] = []
    tool = LocalTool(schema("l"), lambda args: seen.append(args) or {"b": 1, "a": [2.0]})
    p, link = provider([tool])
    text, is_error = p.call("l", {"k": "v"})
    assert (text, is_error) == ('{\n  "a": [\n    2.0\n  ],\n  "b": 1\n}', False)
    assert seen == [{"k": "v"}]
    assert link.requests == []
    assert p.call("l", None) == ('{\n  "a": [\n    2.0\n  ],\n  "b": 1\n}', False)
    assert seen[-1] is None


def test_local_string_result_passes_through_and_a_raise_is_the_message_only() -> None:
    def boom(args: Any) -> Any:
        raise ValueError("no such thing")

    p, link = provider([LocalTool(schema("s"), lambda args: "plain"), LocalTool(schema("e"), boom)])
    assert p.call("s", {}) == ("plain", False)
    assert p.call("e", {}) == ("no such thing", True)
    assert link.requests == []


def test_link_tools_still_forward_and_report_link_errors() -> None:
    p, link = provider([LocalTool(schema("l"), lambda args: {})])
    assert p.call("a", {"x": 1})[1] is False
    assert p.call("down", None) == ("plugin is down", True)
    assert link.requests == [("a", {"x": 1}), ("down", None)]


def test_a_local_tool_cannot_take_a_link_or_gated_name() -> None:
    for name in ("a", "gated"):
        with pytest.raises(ValueError, match=name):
            provider([LocalTool(schema(name), lambda args: {})])
    with pytest.raises(ValueError):
        provider([LocalTool(schema("l"), lambda args: {}), LocalTool(schema("l"), lambda args: {})])
