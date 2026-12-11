"""Golden replay of ``fixtures/golden/parsers/capture_<harness>.json`` (lane P8 part 2).

Each case is replayed the way ``src-tauri/src/golden_rec/parsers.rs`` ``run_capture`` recorded
it: files written under a scratch root, registrations made, then the polls run through the
harness's ``*_from`` entry point on one hub. The output (poll outcomes with ids, clocks and the
capture uuid blanked; the ``provider.usage`` rows; the registration) must match byte for byte.
Also replays ``workspace_dir_names.json``, ``hermes_export_texts.json`` and
``kimi_wire_helpers.json``.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from golden_support import fixture_text, load_fixture
from src.agents.harness.capture import (
    claude, codex, cursor, dirnames, gemini, grok, hermes, kimi, muse, qwen, vibe,
)
from src.agents.serde_json import loads
from src.agents.store import audit, open_hub
from src.agents.store.errors import StoreError
from src.agents.store.jsontext import to_fixture_text
from src.shared.errors import JobError
from test_capture_fakes import (
    get_harness_session, offline_capture, register_harness_session, register_managed_harness_session,
    write_file,
)

AREA = "parsers"


def _blank(record: dict) -> None:
    for key in ("id", "created_at", "acked_at"):
        value = record.get(key)
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            record[key] = f"<{key}>"
    subject = record.get("subject")
    if isinstance(subject, str) and ":capture:" in subject:
        record["subject"] = subject[: subject.find(":capture:")] + ":capture:<uuid>"


def _paths_apply(value: object, paths: list[tuple[str, str]]) -> object:
    if isinstance(value, str):
        for prefix, label in paths:
            value = value.replace(prefix, label)
        return value
    if isinstance(value, list):
        return [_paths_apply(item, paths) for item in value]
    if isinstance(value, dict):
        return {key: _paths_apply(item, paths) for key, item in value.items()}
    return value


def _hermes_poll(root, hub, cx, ws, disk, hub_session):  # noqa: ANN001, ANN201
    try:
        export = (root / "export.jsonl").read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        export = hermes.ExportError("hermes sessions export failed")
    return hermes.capture_with_export(hub, ws, disk, hub_session, str(root / "usage"), export)


POLL = {
    "claude": lambda root, hub, cx, ws, d, h: claude.capture_claude_session_from(str(root), hub, cx, ws, d, h),
    "codex": lambda root, hub, cx, ws, d, h: codex.capture_codex_session_from(str(root), hub, cx, ws, d, h),
    "cursor": lambda root, hub, cx, ws, d, h: cursor.capture_cursor_session_from(str(root), hub, cx, ws, d, h),
    "gemini": lambda root, hub, cx, ws, d, h: gemini.capture_gemini_session_from(str(root), hub, cx, ws, d, h),
    "grok": lambda root, hub, cx, ws, d, h: grok.capture_grok_session_from(str(root), hub, cx, ws, d, h),
    "muse": lambda root, hub, cx, ws, d, h: muse.capture_muse_session_from(str(root), hub, cx, ws, d, h),
    "qwen": lambda root, hub, cx, ws, d, h: qwen.capture_with_usage(
        str(root / "projects"), hub, cx, ws, d, h, str(root / "usage_record.jsonl")),
    "vibe": lambda root, hub, cx, ws, d, h: vibe.capture_vibe_session_from(str(root), hub, cx, ws, d, h),
    "kimi": lambda root, hub, cx, ws, d, h: kimi.capture_kimi_session_from(str(root), hub, cx, ws, d, h),
    "hermes": _hermes_poll,
}


def replay_case(harness: str, case: dict) -> dict:
    """``run_capture`` for one recorded case; the case with a freshly computed output."""
    data = case["input"]
    with tempfile.TemporaryDirectory(prefix="ca-golden-capture-") as tmp_name:
        tmp = Path(tmp_name)
        root, home = tmp / "root", tmp / "home"
        root.mkdir()
        home.mkdir()
        paths = sorted([(str(home), "<home>"), (str(root), "<root>"), (str(tmp), "<tmp>")],
                       key=lambda pair: -len(pair[0].encode("utf-8")))
        with mock.patch.dict(os.environ, {"CA_HOME": str(tmp / "hub"), "HOME": str(home)}):
            cx = offline_capture(home)
            for item in data["files"]:
                write_file(root, item["path"], item["content"], item.get("mtime"))
            with open_hub() as hub:
                for reg in data["register"]:
                    if reg["managed"]:
                        register_managed_harness_session(hub, harness, reg["workspace"], reg["disk_session_id"], 1234)
                    else:
                        register_harness_session(hub, harness, reg["workspace"], reg["disk_session_id"], None)
                polls = []
                for poll in data["polls"]:
                    for item in poll.get("write", []):
                        write_file(root, item["path"], item["content"], item.get("mtime"))
                    try:
                        result = POLL[harness](root, hub, cx, data["workspace"], poll["disk_session_id"],
                                               poll["hub_session_id"])
                    except (StoreError, JobError) as err:
                        polls.append({"err": str(err)})
                        continue
                    result = {**result, "captured": [dict(r) for r in result["captured"]]}
                    for record in result["captured"]:
                        _blank(record)
                    polls.append({"ok": result})
                usage_rows = [loads(e["process_json"]) for e in audit.list_audit_events(hub.conn)
                              if e["operation"] == "provider.usage"]
                row = get_harness_session(hub, harness, data["workspace"])
                registration = None if row is None else {
                    "disk_session_id": row["disk_session_id"], "mode": row["mode"], "state": row["state"]}
    output = _paths_apply({"polls": polls, "usage_rows": usage_rows, "registration": registration}, paths)
    return {"name": case["name"], "input": data, "output": output}


class CaptureGoldenTest(unittest.TestCase):
    maxDiff = None

    def replay(self, harness: str) -> None:
        name = f"capture_{harness}.json"
        fixture = load_fixture(AREA, name)
        cases = []
        for case in fixture["cases"]:
            replayed = replay_case(harness, case)
            with self.subTest(case=case["name"]):
                self.assertEqual(replayed["output"], case["output"])
            cases.append(replayed)
        self.assertEqual(to_fixture_text({"cases": cases}), fixture_text(AREA, name))

    def test_claude(self) -> None:
        self.replay("claude")

    def test_codex(self) -> None:
        self.replay("codex")

    def test_cursor(self) -> None:
        self.replay("cursor")

    def test_gemini(self) -> None:
        self.replay("gemini")

    def test_grok(self) -> None:
        self.replay("grok")

    def test_muse(self) -> None:
        self.replay("muse")

    def test_qwen(self) -> None:
        self.replay("qwen")

    def test_vibe(self) -> None:
        self.replay("vibe")

    def test_kimi(self) -> None:
        self.replay("kimi")

    def test_hermes(self) -> None:
        self.replay("hermes")


class HelperGoldenTest(unittest.TestCase):
    maxDiff = None

    def test_workspace_dir_names(self) -> None:
        fixture = load_fixture(AREA, "workspace_dir_names.json")
        cases = [{"name": c["name"], "input": c["input"], "output": {
            "claude": dirnames.claude_dir_name(c["input"]), "cursor": dirnames.cursor_dir_name(c["input"]),
            "grok": dirnames.grok_dir_name(c["input"]), "qwen": dirnames.qwen_dir_name(c["input"])}}
            for c in fixture["cases"]]
        self.assertEqual(to_fixture_text({"cases": cases}), fixture_text(AREA, "workspace_dir_names.json"))

    def test_hermes_export_texts(self) -> None:
        fixture = load_fixture(AREA, "hermes_export_texts.json")
        cases = [{"name": c["name"], "input": c["input"], "output": hermes.assistant_texts_from_export(
            c["input"]["export"], c["input"]["tail_messages"])} for c in fixture["cases"]]
        self.assertEqual(to_fixture_text({"cases": cases}), fixture_text(AREA, "hermes_export_texts.json"))

    def test_kimi_wire_helpers(self) -> None:
        fixture = load_fixture(AREA, "kimi_wire_helpers.json")
        by_name = {c["name"]: c for c in fixture["cases"]}
        agents = by_name["kimi_capture_agent_id"]["input"]
        ids = [{"input": a, "output": kimi.kimi_capture_agent_id(a)} for a in agents]
        enumerations = []
        texts = []
        with tempfile.TemporaryDirectory(prefix="ca-kimi-wire-") as tmp_name:
            tmp = Path(tmp_name)
            for item in by_name["kimi_session_wire_logs"]["output"]:
                directory = tmp / item["name"]
                for f in item["input"]["files"]:
                    write_file(directory, f["path"], f["content"], f.get("mtime"))
                logs = kimi.kimi_session_wire_logs(str(directory / item["input"]["main_wire"]))
                enumerations.append({"name": item["name"], "input": item["input"], "output": [
                    [agent, os.path.relpath(path, directory)] for agent, path in logs]})
            for item in by_name["recent_kimi_wire_texts"]["output"]:
                path = tmp / "multiplexed.jsonl"
                path.write_text(item["input"]["content"], encoding="utf-8")
                got = kimi.recent_kimi_wire_texts(str(path), item["input"]["tail_lines"], item["input"]["wire_agent"])
                texts.append({"name": item["name"], "input": item["input"],
                              "output": [{"agent": c.agent, "text": c.text} for c in got]})
        doc = {"cases": [
            {"name": "kimi_capture_agent_id", "input": agents, "output": ids},
            {"name": "kimi_session_wire_logs", "input": None, "output": enumerations},
            {"name": "recent_kimi_wire_texts", "input": None, "output": texts},
        ]}
        self.assertEqual(to_fixture_text(doc), fixture_text(AREA, "kimi_wire_helpers.json"))


if __name__ == "__main__":
    unittest.main()
