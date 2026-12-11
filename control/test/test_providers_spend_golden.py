"""Harness spend parsers against ``fixtures/golden/parsers/spend_*.json``.

Files are written to temp dirs as the recorder wrote them; ``spend_vibe`` runs against a fresh
hub in a temp ``CA_HOME`` per case and compares the ``provider.usage`` rows each step added.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from golden_support import GOLDEN_ROOT, fixture_text, load_fixture
from src.agents.providers.spend import claude, codex, hermes, kimi, qwen, vibe
from src.agents.store import audit, open_hub
from src.agents.store.jsontext import to_fixture_text


def turns_json(turns: list) -> list:
    return [turn.to_json() for turn in turns]


def write(path: Path, content: str, mtime: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8"))
    if mtime is not None:
        os.utime(path, ns=(mtime * 1_000_000_000, mtime * 1_000_000_000))


def claude_case(case: dict, tmp: Path) -> object:
    data = case["input"]
    write(tmp / data["file_name"], data["content"])
    return turns_json(claude.claude_recent_assistant_turns(tmp / data["file_name"], data["tail_lines"]))


def codex_case(case: dict, tmp: Path) -> object:
    data = case["input"]
    write(tmp / data["file_name"], data["content"])
    return [{"tail_lines": item["tail_lines"],
             "turns": turns_json(codex.codex_measured_turns(tmp / data["file_name"], item["tail_lines"]))}
            for item in case["output"]]


def hermes_case(case: dict, tmp: Path) -> object:
    data = case["input"]
    for item in data["files"]:
        write(tmp / item["path"], item["content"], item.get("mtime"))
    target = tmp if data["path"] == "." else tmp / data["path"]
    return [turn.to_json() for turn in hermes.hermes_usage_turns(target, data["session_id"])]


def kimi_case(case: dict, tmp: Path) -> object:
    data = case["input"]
    write(tmp / data["path"], data["content"])
    return turns_json(kimi.kimi_measured_turns(tmp / data["path"], data["tail_lines"],
                                               data["capture_session_id"]))


def qwen_case(case: dict, tmp: Path) -> object:
    data = case["input"]
    write(tmp / "usage_record.jsonl", data["content"])
    return turns_json(qwen.session_turns(tmp / "usage_record.jsonl", data["session_id"]))


def usage_rows(hub) -> list:  # noqa: ANN001
    return [json.loads(event["process_json"]) for event in audit.list_audit_events(hub.conn)
            if event["operation"] == "provider.usage"]


def vibe_case(case: dict, tmp: Path) -> object:
    data = case["input"]
    steps_out = []
    with mock.patch.dict(os.environ, {"CA_HOME": str(tmp / "hub")}), open_hub(tmp / "hub") as hub:
        seen = 0
        for step in data["steps"]:
            directory = tmp / "sessions" / step["dir"]
            directory.mkdir(parents=True, exist_ok=True)
            if step["meta_json"] is not None:
                write(directory / "meta.json", step["meta_json"])
            vibe.record_vibe_session_spend(hub, directory / "messages.jsonl", step["capture_session_id"],
                                           step["hub_session_id"])
            rows = usage_rows(hub)
            steps_out.append({"rows_added": rows[seen:]})
            seen = len(rows)
        from src.agents.providers import usage_store

        keys = {sid: usage_store.latest_absolute_spend_key(hub, sid) for sid in data["key_sessions"]}
    return {"steps": steps_out, "latest_absolute_keys": keys}


CASES = {
    "spend_claude.json": claude_case,
    "spend_codex.json": codex_case,
    "spend_hermes.json": hermes_case,
    "spend_kimi.json": kimi_case,
    "spend_qwen.json": qwen_case,
    "spend_vibe.json": vibe_case,
}


def rebuild(name: str) -> object:
    doc = copy.deepcopy(load_fixture("parsers", name))
    for case in doc["cases"]:
        with tempfile.TemporaryDirectory() as tmp:
            case["output"] = CASES[name](case, Path(tmp))
    return doc


class SpendGoldenTest(unittest.TestCase):
    def test_every_spend_fixture_is_covered(self) -> None:
        on_disk = sorted(p.name for p in (GOLDEN_ROOT / "parsers").glob("spend_*.json"))
        self.assertEqual(on_disk, sorted(CASES))

    def test_fixtures_byte_for_byte(self) -> None:
        for name in sorted(CASES):
            with self.subTest(fixture=name):
                self.assertEqual(to_fixture_text(rebuild(name)), fixture_text("parsers", name))


if __name__ == "__main__":
    unittest.main()
