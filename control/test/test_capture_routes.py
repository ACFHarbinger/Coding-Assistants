"""Lane P8 part 2 capture routes over HTTP, the production seams and the Hermes export runner."""

from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from src.agents.harness.capture import hermes
from src.agents.harness.capture.context import Capture
from src.agents.harness.capture.dirnames import claude_dir_name, cursor_dir_name
from src.agents.harness.capture.seams import Seams
from src.agents.providers.deps import Deps, Ran
from src.agents.routes import ANY, MAX_BODY_LIMIT, OVERSEER, all_routes
from src.agents.routes import capture as capture_routes
from src.agents.store import open_hub
from src.agents.store.audit import list_audit_events
from src.server import accounts, routes
from src.shared.errors import JobError

from support import ServerCase, TempHome
from test_capture_fakes import offline_capture, register_harness_session, temp_dir

HARNESSES = ("claude", "codex", "cursor", "gemini", "grok", "muse", "qwen", "vibe", "kimi", "hermes")
ASSISTANT = '{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"%s"}]}}\n'


def _rows():
    return [r for r in all_routes() if getattr(r.call, "__module__", "").endswith(".routes.capture")]


class CaptureRouteTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.user_home = temp_dir(self)
        self.cx = offline_capture(self.user_home)
        patcher = mock.patch.object(capture_routes, "capture_context", lambda: self.cx)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_rows_roles_and_body_limits(self) -> None:
        rows = {(r.method, r.path): r for r in _rows()}
        expected = {("POST", f"/ca/harness/{h}/capture") for h in HARNESSES} | {("POST", "/ca/harness/captures")}
        self.assertEqual(set(rows), expected)  # one row per Tauri command of the family
        for key, row in rows.items():
            self.assertEqual(row.role, ANY if key[1] == "/ca/harness/captures" else OVERSEER, key)
        table = routes.table()
        for key, row in rows.items():
            self.assertEqual(table.body_limit(row), MAX_BODY_LIMIT if key[1] == "/ca/harness/captures" else 65_536)

    def test_partner_is_refused_a_poll_but_may_record(self) -> None:
        self.start()
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        for harness in HARNESSES:
            with self.subTest(harness=harness):
                self.assertEqual(self.call("POST", f"/ca/harness/{harness}/capture", {"workspace": "/w"},
                                           token=partner)[0], 403)
        status, _, out = self.call("POST", "/ca/harness/captures",
                                   {"harness": "codex", "agent_id": "chat", "body": "hi"}, token=partner)
        self.assertEqual(status, 200, out)

    def test_poll_round_trip_captures_once(self) -> None:
        self.start()
        workspace = self.user_home / "ws"
        workspace.mkdir()
        transcript = Path(self.cx.claude_projects()) / claude_dir_name(str(workspace)) / "disk-1.jsonl"
        transcript.parent.mkdir(parents=True)
        transcript.write_text(ASSISTANT % "polled reply", encoding="utf-8")
        with open_hub() as hub:
            register_harness_session(hub, "claude", str(workspace), "disk-1", None)
        body = {"workspace": str(workspace), "claude_session_id": None, "hub_session_id": "hub-1"}
        status, _, first = self.call("POST", "/ca/harness/claude/capture", body)
        self.assertEqual(status, 200, first)
        self.assertEqual((first["transcript_found"], first["scanned"]), (True, 1))
        self.assertEqual(first["captured"][0]["body"], "polled reply")
        self.assertEqual(first["captured"][0]["to_agent"], "session:hub-1")
        status, _, second = self.call("POST", "/ca/harness/claude/capture", body)
        self.assertEqual((status, second["captured"]), (200, []))

    def test_unregistered_poll_captures_nothing(self) -> None:
        self.start()
        status, _, out = self.call("POST", "/ca/harness/codex/capture", {"workspace": "/nowhere"})
        self.assertEqual((status, out), (200, {"transcript_found": False, "scanned": 0, "captured": []}))

    def test_bad_bodies_are_400(self) -> None:
        self.start()
        self.assertEqual(self.call("POST", "/ca/harness/kimi/capture", {})[0], 400)
        self.assertEqual(self.call("POST", "/ca/harness/kimi/capture", {"workspace": "/w", "kimi_session_id": 3})[0],
                         400)
        status, _, out = self.call("POST", "/ca/harness/captures", {"harness": "codex", "agent_id": "chat", "body": " "})
        self.assertEqual(status, 400)
        self.assertEqual(out, {"error": "invalid argument: harness capture body must not be empty"})

    def test_record_capture_dedups_and_takes_a_large_body(self) -> None:
        self.start()
        text = "x" * (200 * 1024)  # past the default 64 KiB request cap
        body = {"harness": "codex", "agent_id": "chat", "session_id": "s-1", "body": text, "workspace": "/w"}
        status, _, first = self.call("POST", "/ca/harness/captures", body)
        self.assertEqual(status, 200, first)
        self.assertEqual((first["from_agent"], first["to_agent"], first["workspace_path"]), ("chat", "session:s-1", "/w"))
        self.assertTrue(first["subject"].startswith("channel:session:s-1:capture:"))
        status, _, second = self.call("POST", "/ca/harness/captures", body)
        self.assertEqual((status, second), (200, None))


class ProductionSeamsTest(TempHome):
    """Until lane P8 part 1 lands, a poll that needs a registration write answers 501."""

    def test_cursor_self_registration_is_501_until_ported(self) -> None:
        home = temp_dir(self)
        cx = Capture(deps=Deps.offline(home), seams=Seams())
        chat = Path(cx.cursor_projects()) / cursor_dir_name("/w") / "agent-transcripts" / "c1" / "c1.jsonl"
        chat.parent.mkdir(parents=True)
        chat.write_text('{"role":"assistant","message":{"content":[{"type":"text","text":"hi"}]}}\n', encoding="utf-8")
        from src.agents.harness.capture import cursor

        with open_hub() as hub:
            with self.assertRaises(JobError) as caught:
                cursor.capture_cursor_session(hub, cx, "/w", "c1", None)
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("not ported yet: register_harness_session", 501))

    def test_get_harness_session_reads_the_owner_store(self) -> None:
        with open_hub() as hub:
            self.assertIsNone(Seams().get_harness_session(hub, "claude", "/w"))
            register_harness_session(hub, "claude", "/w", "d-1", None)
            self.assertEqual(Seams().get_harness_session(hub, "claude", "/w")["disk_session_id"], "d-1")


class HermesExportTest(TempHome):
    """``export_session_text`` with a scripted ``hermes``; no real CLI runs."""

    def _cx(self, run) -> Capture:  # noqa: ANN001
        home = temp_dir(self)
        bin_dir = home / "bin"
        bin_dir.mkdir()
        (bin_dir / "hermes").write_text("", encoding="utf-8")  # found on PATH, never executed
        return offline_capture(home, env={"PATH": str(bin_dir)}, run=run)

    def test_success_reads_the_export_file(self) -> None:
        seen = {}

        def run(argv, **kwargs):  # noqa: ANN001, ANN003, ANN202
            seen["argv"], seen["timeout"] = argv, kwargs.get("timeout")
            line = {"messages": [{"role": "assistant", "content": "exported"}]}
            Path(argv[-1]).write_text(json.dumps(line) + "\n", encoding="utf-8")
            return Ran([], 0)

        cx = self._cx(run)
        text = hermes.export_session_text(cx, "sess-9")
        self.assertEqual(hermes.assistant_texts_from_export(text, 200), ["exported"])
        self.assertEqual(seen["argv"][1:7], ["sessions", "export", "--format", "jsonl", "--session-id", "sess-9"])
        self.assertTrue(seen["argv"][0].endswith("/bin/hermes"))
        self.assertEqual(seen["timeout"], 60.0)
        self.assertFalse(Path(seen["argv"][-1]).exists())  # the temp file is removed

    def test_failures_keep_the_rust_texts(self) -> None:
        cases = [
            (lambda argv, **kw: Ran([], 1, stderr="  boom\n"), "`hermes sessions export` failed: boom"),
            (lambda argv, **kw: Ran([], None, timed_out=True), "hermes sessions export timed out"),
        ]
        for run, message in cases:
            with self.subTest(message=message):
                with self.assertRaises(hermes.ExportError) as caught:
                    hermes.export_session_text(self._cx(run), "s")
                self.assertEqual(str(caught.exception), message)

        def refuse(argv, **kw):  # noqa: ANN001, ANN003, ANN202
            raise FileNotFoundError(2, "No such file or directory")

        with self.assertRaises(hermes.ExportError) as caught:
            hermes.export_session_text(self._cx(refuse), "s")
        self.assertEqual(str(caught.exception),
                         "could not run `hermes sessions export`: No such file or directory (os error 2)")

    def test_export_failure_still_records_usage_through_the_poll(self) -> None:
        cx = self._cx(lambda argv, **kw: Ran([], 3, stderr="nope"))
        usage = Path(cx.hermes_usage_dir())
        usage.mkdir(parents=True)
        (usage / "s-1.json").write_text('{"input_tokens":3,"output_tokens":4,"session_id":"s-1"}', encoding="utf-8")
        with open_hub() as hub:
            register_harness_session(hub, "hermes", "/w", "s-1", None)
            with self.assertRaises(hermes.ExportError):
                hermes.capture_hermes_session(hub, cx, "/w", None, "hub-1")
            rows = [e for e in list_audit_events(hub.conn) if e["operation"] == "provider.usage"]
        self.assertEqual(len(rows), 1)
