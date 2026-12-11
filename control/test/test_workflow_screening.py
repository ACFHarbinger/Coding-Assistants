"""Lane P7: guardrail screening, handoff filters and metadata, and branch routing.

Ported from the Rust tests in ``crates/hub/src/guardrails``, ``store/handoff_filter.rs`` and
``store/tests/{guardrails,handoff_filter,workflow_branch}.rs``.
"""

from __future__ import annotations

import json
import unittest

from support import TempHome

from src.agents.store import open_hub, tasks, tasks_branch
from src.agents.store.audit import list_audit_events
from src.agents.store.errors import StoreError
from src.agents.store.messages import send_message
from src.agents.store.text import rust_lines
from src.agents.settings.text import rust_debug as rust_debug_str
from src.agents.store.guardrails import bounded, check, parse_spec, run_rules
from src.agents.store.handoff_filter import PriorLine, filter_attributed_prior, is_tool_noise, validate_handoff_metadata
from src.agents.store.tasks_handoff import original_handoff_body
from src.agents.store.tasks_steps import StepError, parse_step, steps_from_json, steps_json
from src.agents.store.wakes import set_wake_policy
from src.shared.errors import JobError


def step(agent: str, instruction: str = "do it", **extra) -> dict:
    return parse_step({"agent": agent, "instruction": instruction, **extra})


def rule(name: str, mode: str, spec: dict, enabled: bool = True) -> dict:
    return {"id": f"id-{name}", "name": name, "workspace": None, "stage": "input", "mode": mode,
            "spec": parse_spec(json.dumps(spec)), "enabled": enabled, "created_at": "2026-10-20T00:00:00Z"}


def body(text: str) -> PriorLine:
    return PriorLine(text, None, True)


class BuiltinTest(unittest.TestCase):
    def test_blocking_tripwire_short_circuits_everything_after_it(self) -> None:
        rules = [
            rule("deny", "blocking", {"kind": "deny_phrases", "phrases": ["rm -rf"], "case_insensitive": True}),
            rule("len", "blocking", {"kind": "max_chars", "max": 5}),
            rule("par", "parallel", {"kind": "max_chars", "max": 5}),
        ]
        verdict = run_rules(rules, "please RM -RF the build dir")
        self.assertEqual(verdict["checked"], 1)
        self.assertEqual([t["name"] for t in verdict["trips"]], ["deny"])
        self.assertEqual(verdict["trips"][0]["detail"], 'denied phrase present: "rm -rf"')

    def test_parallel_rules_all_run_after_blocking_passes(self) -> None:
        rules = [
            rule("len", "blocking", {"kind": "max_chars", "max": 100}),
            rule("p1", "parallel", {"kind": "max_chars", "max": 3}),
            rule("p2", "parallel", {"kind": "require_phrases", "phrases": ["DONE"]}),
            rule("p3", "parallel", {"kind": "max_chars", "max": 100}),
        ]
        verdict = run_rules(rules, "short reply")
        self.assertEqual(verdict["checked"], 4)
        self.assertEqual([t["name"] for t in verdict["trips"]], ["p1", "p2"])

    def test_disabled_rules_are_not_evaluated(self) -> None:
        verdict = run_rules([rule("off", "blocking", {"kind": "max_chars", "max": 1}, enabled=False)], "anything")
        self.assertEqual(verdict, {"checked": 0, "trips": []})

    def test_phrases_respect_the_case_flag(self) -> None:
        deny = parse_spec('{"kind":"deny_phrases","phrases":["force-push"]}')
        self.assertFalse(check(deny, "please Force-Push")[0])
        self.assertTrue(check(deny, "please force-push")[0])
        require = parse_spec('{"kind":"require_phrases","phrases":["done","tests pass"],"case_insensitive":true}')
        tripped, detail = check(require, "DONE but no suite ran")
        self.assertTrue(tripped)
        self.assertEqual(detail, 'required phrase missing: "tests pass"')
        self.assertFalse(check(require, "Done. Tests Pass.")[0])

    def test_max_chars_counts_characters_not_bytes(self) -> None:
        spec = parse_spec('{"kind":"max_chars","max":3}')
        self.assertEqual(check(spec, "héé"), (False, "3 chars <= 3"))
        self.assertEqual(check(spec, "hééé"), (True, "4 chars exceeds the 3-char limit"))

    def test_no_secrets_names_the_shape_never_the_token(self) -> None:
        spec = parse_spec('{"kind":"no_secrets"}')
        tripped, detail = check(spec, "use key=sk-abcdefghijklmnopqrstuvwxyz0123456789 please")
        self.assertTrue(tripped)
        self.assertEqual(detail, 'credential-shaped token with prefix "sk-" (39 chars)')
        pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIE...\n-----END RSA PRIVATE KEY-----"
        self.assertEqual(check(spec, pem), (True, "credential-shaped PEM private key block"))
        self.assertFalse(check(spec, "sk-short and AKIA prose")[0])
        self.assertFalse(check(spec, "ordinary instruction text")[0])
        self.assertFalse(check(spec, "ghp_" + "é" * 30)[0])  # only ASCII word characters count

    def test_debug_quoting_and_bound(self) -> None:
        self.assertEqual(rust_debug_str('a"b\\c\n\'d'), '"a\\"b\\\\c\\n\'d"')
        self.assertEqual(rust_debug_str("\x07"), '"\\u{7}"')
        self.assertEqual(bounded("x" * 241), "x" * 240 + "…")
        self.assertEqual(bounded(bounded("x" * 500)), "x" * 240 + "…")

    def test_spec_shapes(self) -> None:
        for bad in ('{"kind":"max_chars"}', '{"kind":"nope"}', '{"phrases":[]}', "not json",
                    '{"kind":"deny_phrases","phrases":"x"}', '{"kind":"max_chars","max":-1}'):
            with self.subTest(spec=bad), self.assertRaises(ValueError):
                parse_spec(bad)


class FilterTest(unittest.TestCase):
    def test_strip_then_cap_keeps_the_tail(self) -> None:
        lines = [body("keep-a"), body("Tool: read src/lib.rs"), body('{"type":"tool_use","name":"bash"}'),
                 body("keep-b"), body("keep-c")]
        self.assertEqual(filter_attributed_prior(lines, "strip_tools,cap:2"), "keep-b\nkeep-c")

    def test_summarize_is_a_digest(self) -> None:
        out = filter_attributed_prior([body("alpha"), body("beta secret middle"), body("gamma")], "summarize")
        self.assertEqual(out, "3 lines, 30 chars\nfirst: alpha\nlast: gamma")

    def test_steps_after_summarize_run_left_to_right(self) -> None:
        three = lambda: [body("alpha"), body("beta secret middle"), body("gamma")]  # noqa: E731
        self.assertEqual(filter_attributed_prior(three(), "summarize,cap:1"), "last: gamma")
        tail = filter_attributed_prior(three(), "cap:1,summarize")
        self.assertEqual(tail, "1 lines, 5 chars\nfirst: gamma\nlast: gamma")
        stripped = filter_attributed_prior([body('{"tool_calls":[]}')], "summarize,strip_tools")
        self.assertEqual(stripped, "1 lines, 17 chars")

    def test_strip_tools_sees_the_stored_line_before_attribution(self) -> None:
        lines = [
            PriorLine("Tool: read src/lib.rs", "grok -> claude (message): ", True),
            PriorLine('{"type":"RUN_COMMAND"}', "grok -> claude (message): ", True),
            PriorLine("keep-visible", "gemini -> claude (message): ", True),
            PriorLine("note: tail", None, False),
        ]
        self.assertEqual(filter_attributed_prior(lines, "strip_tools"),
                         "gemini -> claude (message): keep-visible\nnote: tail")

    def test_bad_filters_fail(self) -> None:
        for spec in ("drop_all", "cap:0", "cap:10001", "cap: 5", "cap:x", "strip_tools,,cap:1", ""):
            with self.subTest(spec=spec), self.assertRaises(StoreError):
                filter_attributed_prior([body("x")], spec)
        self.assertEqual(filter_attributed_prior([body("a"), body("b")], "cap:+1"), "b")

    def test_deeply_nested_json_is_not_noise_and_never_crashes(self) -> None:
        typed = '{"type":"VIEW_FILE","x":%s}'
        self.assertTrue(is_tool_noise(typed % ("[" * 120 + "]" * 120)))
        self.assertFalse(is_tool_noise(typed % ("[" * 127 + "]" * 127)))  # serde_json's recursion limit
        self.assertTrue(is_tool_noise('{"type":"VIEW_FILE","s":"%s"}' % ("[" * 200)))  # brackets in a string
        self.assertFalse(is_tool_noise("[" * 200_000))

    def test_json_serde_refuses_is_not_noise(self) -> None:
        typed = '{"type":"VIEW_FILE","x":%s}'
        for value in ('"\\ud800"', '"\\udc00x"', "1e400", "-1e400", "1" + "0" * 400, "NaN", "Infinity"):
            with self.subTest(value=value):
                self.assertFalse(is_tool_noise(typed % value))
        self.assertFalse(is_tool_noise('{"\\ud800":1,"type":"VIEW_FILE"}'))  # a key counts too
        for value in ('"\\ud83d\\ude00"', "1e300", "1e-400", "18446744073709551616", "-0"):
            with self.subTest(value=value):
                self.assertTrue(is_tool_noise(typed % value))

    def test_rust_lines_and_old_bodies(self) -> None:
        self.assertEqual(rust_lines("a\r\nb\n\nc\n"), ["a", "b", "", "c"])
        self.assertEqual(rust_lines(""), [])
        # str::lines keeps a bare trailing \r on the last line (std's own doc example).
        self.assertEqual(rust_lines("done\r"), ["done\r"])
        self.assertEqual(rust_lines("a\r\nb\r"), ["a", "b\r"])
        self.assertEqual(rust_lines("a\n\r"), ["a", "\r"])
        self.assertEqual(rust_lines("foo\nbar\n\r\nbaz\r"), ["foo", "bar", "", "baz\r"])
        self.assertEqual(rust_lines("\n"), [""])
        self.assertEqual(original_handoff_body("I\n\n---\nPrior context:\nold"), "I")
        self.assertEqual(
            original_handoff_body("I\n\n---\nPrior context:\nold\n\n---\nRemote result (a@p):\nR"),
            "I\n\n---\nRemote result (a@p):\nR",
        )


class BranchShapeTest(unittest.TestCase):
    def test_branch_json_is_struct_order_with_defaults(self) -> None:
        parsed = step("tester", "run tests", branch={
            "on_fail": {"kind": "stage", "index": 0, "extra": 1},
            "criteria": [{"check": "exit_code_zero", "args": ["test"], "program": "cargo", "kind": "command"}],
            "on_pass": {"kind": "done"},
        })
        self.assertEqual(
            steps_json([parsed]),
            '[{"agent":"tester","role":null,"instruction":"run tests","max_retries":0,"parallel_group":null,'
            '"peer":null,"branch":{"criteria":[{"kind":"command","program":"cargo","args":["test"],'
            '"check":"exit_code_zero"}],"combinator":"all","on_pass":{"kind":"done"},'
            '"on_fail":{"kind":"stage","index":0}},"sub_task_id":null,"handoff_metadata":null,'
            '"context_filter":null}]',
        )
        self.assertNotIn("branch", steps_json([step("a")]))

    def test_content_forms_of_gate_check_and_the_combinator_map_form(self) -> None:
        def branch(check: object, **extra) -> dict:
            return step("t", branch={"criteria": [{"kind": "command", "program": "true", "args": [], "check": check}],
                                     "on_pass": {"kind": "next"}, **extra})["branch"]

        # GateCheck is read from serde's buffered Content (GateCriterion is internally tagged).
        for check in ("exit_code_zero", {"exit_code_zero": None}, {"exit_code_zero": {}}):
            with self.subTest(check=check):
                self.assertEqual(branch(check)["criteria"][0]["check"], "exit_code_zero")
        self.assertEqual(branch({"at_most": [7]})["criteria"][0]["check"], {"at_most": {"max": 7}})
        for check in ({"exit_code_zero": 0}, {"exit_code_zero": []}, {"at_most": [1, 2]}, {"at_most": None},
                      {"exit_code_zero": None, "at_most": {"max": 1}}):
            with self.subTest(check=check), self.assertRaises(StepError):
                branch(check)
        # GateCombinator is read by serde_json itself: {"any": null} yes, {"any": {}} no.
        self.assertEqual(branch("exit_code_zero", combinator={"any": None})["combinator"], "any")
        for combinator in ({"any": {}}, {"some": None}, None):
            with self.subTest(combinator=combinator), self.assertRaises(StepError):
                branch("exit_code_zero", combinator=combinator)

    def test_handoff_metadata_is_read_as_serde_reads_it(self) -> None:
        self.assertEqual(step("a", handoff_metadata={"priority": 10**29})["handoff_metadata"], {"priority": 1e29})
        self.assertEqual(step("a", handoff_metadata={"priority": 2**64 - 1})["handoff_metadata"],
                         {"priority": 2**64 - 1})
        for metadata in ({"priority": float("nan")}, {"priority": float("inf")}, {"priority": 10**400},
                         {"reason": "r\udc00"}):
            with self.subTest(metadata=metadata), self.assertRaises(StepError):
                step("a", handoff_metadata=metadata)
        for bad in (float("nan"), float("-inf")):  # the re-check at dispatch refuses them too
            with self.subTest(bad=bad), self.assertRaises(StoreError):
                validate_handoff_metadata({"priority": bad})

    def test_an_unreadable_stored_branch_empties_the_steps(self) -> None:
        good = {"agent": "a", "instruction": "x"}
        bad = {"agent": "b", "instruction": "y", "branch": {"criteria": [], "on_pass": {"kind": "sideways"}}}
        self.assertEqual(steps_from_json(json.dumps([good, bad])), [])
        self.assertEqual(len(steps_from_json(json.dumps([good]))), 1)


class ScreeningStoreTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        self.ws = str(self.home / "ws")
        (self.home / "ws").mkdir()
        self.serial = 0
        with open_hub() as hub:
            set_wake_policy(hub, {"default_requires_human_gate": False, "allow_auto_wake": True})

    def add_rule(self, name: str, stage: str, spec: dict, workspace: str | None = None, mode: str = "blocking") -> str:
        self.serial += 1
        rule_id = f"rule-{self.serial}"
        with open_hub() as hub:
            hub.conn.execute(
                "INSERT INTO guardrail_rules(id, name, workspace_path, stage, mode, spec_json, enabled, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, 1, ?)",
                (rule_id, name, workspace, stage, mode, json.dumps(spec), f"2026-10-20T00:00:{self.serial:02d}+00:00"),
            )
        return rule_id

    def create(self, steps: list[dict], workspace: str | None = None, title: str = "t") -> dict:
        with open_hub() as hub:
            return tasks.create_task(hub, title, workspace, steps, 4, False)

    def advance(self, task_id: str, sender: str | None = None, note: str | None = None) -> dict:
        with open_hub() as hub:
            return tasks.advance_task(hub, task_id, sender, note)

    def complete(self, task_id: str, agent: str, note: str | None = None) -> dict:
        with open_hub() as hub:
            return tasks.complete_parallel_member(hub, task_id, agent, note)

    def say(self, sender: str, text: str, task_id: str) -> None:
        with open_hub() as hub:
            send_message(hub, sender, "human", "message", text, None, self.ws, task_id)

    def refused(self, work, *args) -> str:
        with self.assertRaises(StoreError) as caught:
            work(*args)
        self.assertEqual(caught.exception.kind, "invalid")
        return str(caught.exception)

    def audit(self, operation: str | None = None) -> list[dict]:
        with open_hub() as hub:
            events = list_audit_events(hub.conn)
        return [e for e in events if operation is None or e["operation"] == operation]

    def messages(self, agent: str | None = None) -> list[dict]:
        with open_hub() as hub:
            rows = hub.conn.execute(
                "SELECT to_agent, kind, body, context_body FROM messages ORDER BY created_at, rowid").fetchall()
        return [{"to": r[0], "kind": r[1], "body": r[2], "context_body": r[3]} for r in rows
                if agent is None or r[0] == agent]

    def wakes(self) -> int:
        with open_hub() as hub:
            return hub.conn.execute("SELECT COUNT(*) FROM wake_requests").fetchone()[0]

    # ------------------------------------------------------------------------ guardrails

    def test_input_trip_sends_nothing_and_audits_without_the_content(self) -> None:
        self.add_rule("no-destructive", "input", {"kind": "deny_phrases", "phrases": ["rm -rf"],
                                                   "case_insensitive": True}, workspace=self.ws)
        task = self.create([step("dev", "please rm -rf the build dir")], self.ws)
        message = self.refused(self.advance, task["id"])
        self.assertEqual(message, "invalid argument: input guardrail 'no-destructive' tripped:"
                                  ' denied phrase present: "rm -rf"')
        with open_hub() as hub:
            after = tasks.get_task(hub, task["id"])
        self.assertEqual((after["status"], after["last_message_id"], after["attempts"]), ("pending", None, {}))
        self.assertEqual((self.messages(), self.wakes()), ([], 0))
        [row] = self.audit("guardrail.tripped")
        self.assertEqual((row["root_path"], row["path"]), (self.ws, self.ws))
        self.assertEqual(json.loads(row["process_json"]), {
            "checked": 1, "content_chars": 27, "detail": 'denied phrase present: "rm -rf"', "mode": "blocking",
            "rule": "no-destructive", "rule_id": "rule-1", "spec_kind": "deny_phrases", "stage": "input",
            "subject": {"id": task["id"], "kind": "task"}, "trips": 1,
        })
        self.assertNotIn("build dir", row["process_json"])
        # A workspace rule does not reach another workspace, nor an unscoped task.
        for workspace in ("/other/ws", None):
            other = self.create([step("dev", "please rm -rf the build dir")], workspace)
            self.assertEqual(self.advance(other["id"])["status"], "running")

    def test_hub_wide_trip_audits_under_the_data_dir(self) -> None:
        self.add_rule("tiny", "input", {"kind": "max_chars", "max": 3})
        task = self.create([step("dev", "too long")])
        self.refused(self.advance, task["id"])
        [row] = self.audit("guardrail.tripped")
        with open_hub() as hub:
            self.assertEqual(row["root_path"], str(hub.data_dir))

    def test_parallel_input_trip_stamps_no_watermark(self) -> None:
        self.add_rule("tiny", "input", {"kind": "max_chars", "max": 5})
        task = self.create([step("a", "ok", parallel_group="g"), step("b", "far too long", parallel_group="g")])
        self.assertIn("'tiny' tripped", self.refused(self.advance, task["id"]))
        self.assertEqual((self.messages(), self.wakes()), ([], 0))

    def test_output_rule_holds_the_stage_until_replies_are_acceptable(self) -> None:
        rule_id = self.add_rule("must-report", "output", {"kind": "require_phrases", "phrases": ["tests pass"],
                                                          "case_insensitive": True})
        task = self.create([step("dev", "implement"), step("reviewer", "review")], self.ws)
        self.advance(task["id"])
        self.say("dev", "shipped it, didn't run anything", task["id"])
        self.assertIn("output guardrail 'must-report' tripped", self.refused(self.advance, task["id"], "dev"))
        with open_hub() as hub:
            self.assertEqual(tasks.get_task(hub, task["id"])["step_index"], 0)
        self.assertEqual(self.messages("reviewer"), [])
        # The note is screened too; the earlier bad reply still trips after a good one.
        self.assertIn("must-report", self.refused(self.advance, task["id"], "dev", "done"))
        self.say("dev", "Tests pass: 12/12", task["id"])
        self.refused(self.advance, task["id"], "dev")
        with open_hub() as hub:
            hub.conn.execute("UPDATE guardrail_rules SET enabled = 0 WHERE id = ?", (rule_id,))
        self.assertEqual(self.advance(task["id"], "dev")["step_index"], 1)

    def test_output_screens_only_replies_after_the_watermark(self) -> None:
        self.add_rule("terse", "output", {"kind": "max_chars", "max": 8})
        task = self.create([step("dev", "implement"), step("reviewer", "review")], self.ws)
        self.say("dev", "a very long reply from before the stage", task["id"])
        self.advance(task["id"])
        self.say("reviewer", "a long reply from another agent", task["id"])
        self.say("dev", "ok", task["id"])
        self.assertEqual(self.advance(task["id"], "dev")["step_index"], 1)

    def test_parallel_members_are_screened_on_completion(self) -> None:
        self.add_rule("no-secrets", "output", {"kind": "no_secrets"}, mode="parallel")
        task = self.create([step("dev_a", "a", parallel_group="g"), step("dev_b", "b", parallel_group="g")], self.ws)
        self.advance(task["id"])
        self.say("dev_a", "token is ghp_abcdefghijklmnopqrstuvwxyz0123456789", task["id"])
        message = self.refused(self.complete, task["id"], "dev_a")
        self.assertIn("credential-shaped", message)
        self.assertNotIn("abcdefghij", message)
        self.assertEqual(self.complete(task["id"], "dev_b", "clean")["open_agents"], ["dev_a"])

    def test_an_unreadable_rule_is_a_500(self) -> None:
        self.add_rule("broken", "input", {"kind": "unknown"})
        task = self.create([step("dev")])
        with self.assertRaises(StoreError) as caught:
            self.advance(task["id"])
        self.assertEqual((caught.exception.kind, caught.exception.status), ("sqlite", 500))

    # ------------------------------------------------------------------------ handoffs

    def test_unfiltered_handoff_keeps_the_note_and_skips_audit(self) -> None:
        task = self.create([step("grok", "INSTR-PLAIN")], "/tmp/p17")
        self.advance(task["id"], "human", "plan ready")
        [handoff] = self.messages("grok")
        self.assertEqual(handoff["body"], "INSTR-PLAIN\n\n---\nPrior note: plan ready")
        self.assertFalse([e for e in self.audit() if e["operation"].startswith("handoff.")])

    def test_filter_strips_noise_caps_history_and_audits_metadata(self) -> None:
        coded = step("claude", "INSTR-KEEP", handoff_metadata={"reason": "REASON-ONLY", "priority": 2},
                     context_filter="strip_tools,cap:2")
        task = self.create([coded], "/tmp/p17")
        with open_hub() as hub:
            send_message(hub, "system", "system", "system", "WATERMARK-NOISE", None, "/tmp/p17", task["id"])
            send_message(hub, "grok", "claude", "message",
                                   'keep-a\nTool: read src/lib.rs\n{"type":"tool_use","name":"bash"}\nkeep-b',
                                   None, "/tmp/p17", task["id"])
        self.advance(task["id"], "human", "note-tail")
        handoff = next(m for m in self.messages("claude") if m["kind"] == "handoff")
        self.assertEqual(handoff["body"], "INSTR-KEEP\n\n---\nPrior context:\nkeep-b\nnote: note-tail")
        self.assertEqual(handoff["context_body"], "INSTR-KEEP\n\n---\nPrior note: note-tail")
        [meta] = self.audit("handoff.metadata")
        self.assertEqual(meta["process_json"], json.dumps({
            "metadata": {"priority": 2, "reason": "REASON-ONLY"}, "stage": "1/1/a1/claude",
            "task_id": task["id"], "to_agent": "claude"}, separators=(",", ":")))
        self.assertEqual(meta["root_path"], "/tmp/p17")
        [filtered] = self.audit("handoff.context_filtered")
        prior = 'grok -> claude (message): keep-a\nTool: read src/lib.rs\n{"type":"tool_use","name":"bash"}\nkeep-b\nnote: note-tail'
        self.assertEqual(json.loads(filtered["process_json"]), {
            "after_chars": len("keep-b\nnote: note-tail"), "before_chars": len(prior), "filter": "strip_tools,cap:2",
            "stage": "1/1/a1/claude", "task_id": task["id"], "to_agent": "claude"})

    def test_a_bare_trailing_carriage_return_stays_in_the_prior_context(self) -> None:
        task = self.create([step("claude", "first"), step("gemini", "go", context_filter="cap:5")], "/tmp/p17")
        self.advance(task["id"])
        with open_hub() as hub:
            send_message(hub, "claude", "gemini", "chat", "done\r", None, "/tmp/p17", task["id"])
        self.advance(task["id"], "claude")
        handoff = [m for m in self.messages("gemini") if m["kind"] == "handoff"][-1]
        prior = "human -> claude (handoff): first\nclaude -> gemini (chat): done\r"
        self.assertEqual(handoff["body"], f"go\n\n---\nPrior context:\n{prior}")
        [filtered] = self.audit("handoff.context_filtered")
        stats = json.loads(filtered["process_json"])
        self.assertEqual((stats["before_chars"], stats["after_chars"]), (63, 63))  # 62 if the \r were dropped
        self.assertEqual(len(prior), 63)

    def test_audit_root_is_dot_without_a_workspace(self) -> None:
        task = self.create([step("grok", "x", handoff_metadata={"reason": "r"})])
        self.advance(task["id"])
        [meta] = self.audit("handoff.metadata")
        self.assertEqual((meta["root_path"], meta["path"]), (".", "."))

    def test_bad_metadata_and_filters_are_refused_before_a_task_exists(self) -> None:
        cases = (
            ({"handoff_metadata": "nope"}, "handoff_metadata must be a JSON object with reason and/or priority"),
            ({"handoff_metadata": {}}, "handoff_metadata must include reason and/or priority"),
            ({"handoff_metadata": {"reason": " "}}, "handoff_metadata.reason must be a non-empty string"),
            ({"handoff_metadata": {"priority": True}}, "handoff_metadata.priority must be a string or number"),
            ({"handoff_metadata": {"zeta": 1, "agent": "root"}}, "handoff_metadata key 'agent' is not reason or priority"),
            ({"context_filter": "strip_tools,,cap:1"}, "context_filter has an empty step"),
            ({"context_filter": "cap:0"}, "context_filter cap must be from 1 to 10000"),
        )
        for extra, message in cases:
            with self.subTest(extra=extra):
                error = self.refused(self.create, [step("a"), step("b", **extra)])
                self.assertEqual(error, f"invalid argument: step 1: {message}")
        with open_hub() as hub:
            self.assertEqual(tasks.list_tasks(hub), [])

    def test_sequential_filtered_handoffs_keep_original_replies_once(self) -> None:
        steps = [step("grok", "instruction", context_filter="strip_tools") for _ in range(6)]
        task = self.create(steps)
        for index in range(6):
            running = self.advance(task["id"])
            with open_hub() as hub:
                text = hub.conn.execute("SELECT body FROM messages WHERE id = ?",
                                        (running["last_message_id"],)).fetchone()[0]
            self.assertEqual(text.count("Prior context:"), int(index > 0))
            self.assertEqual(text.count("instruction"), index + 1)
            for previous in range(index):
                self.assertEqual(text.count(f"reply-{previous:02d}"), 1)
            with open_hub() as hub:
                send_message(hub, "grok", "human", "message", f"reply-{index:02d}", None, None, task["id"])

    def test_parallel_filtered_dispatch_uses_the_preflight_snapshot(self) -> None:
        self.add_rule("short input", "input", {"kind": "max_chars", "max": 50})
        steps = [step(agent, "instruction", context_filter="strip_tools", parallel_group="both")
                 for agent in ("grok", "claude")]
        running = self.advance(self.create(steps)["id"])
        self.assertEqual(len(running["open_agents"]), 2)
        for agent in ("grok", "claude"):
            [handoff] = [m for m in self.messages(agent) if m["kind"] == "handoff"]
            self.assertEqual(handoff["body"], "instruction")

    # ------------------------------------------------------------------------ branches

    def branch(self, on_pass: dict, on_fail: dict | None = None) -> dict:
        value = {"criteria": [{"kind": "command", "program": "true", "args": [], "check": "exit_code_zero"}],
                 "on_pass": on_pass}
        if on_fail is not None:
            value["on_fail"] = on_fail
        return value

    def evaluate(self, *results: bool | None) -> list[dict]:
        """Install a fake gate evaluator answering pass (True), fail (False) or pending (None)."""
        answers, seen = list(results), []

        def fake(hub, subject: dict) -> dict:
            seen.append(subject)
            answer = answers.pop(0)
            return {"passed": bool(answer), "pending": answer is None,
                    "outcomes": [{"detail": "true: awaiting human approval" if answer is None else "true: ok"}]}

        previous = tasks_branch.set_gate_evaluator(fake)
        self.addCleanup(tasks_branch.set_gate_evaluator, previous)
        return seen

    def test_create_validates_branches(self) -> None:
        cases = (
            ([step("a", branch={"criteria": [], "on_pass": {"kind": "next"}})], self.ws,
             "step 0: branch needs at least one criterion"),
            ([step("a", branch=self.branch({"kind": "stage", "index": 5}))], self.ws,
             "step 0: branch targets stage 5 but the task has 1 stage(s)"),
            ([step("a", branch=self.branch({"kind": "next"}))], "  ",
             "step 0: branch criteria run in the task workspace; set workspace_path"),
            ([step("a", parallel_group="g", branch=self.branch({"kind": "next"})),
              step("b", parallel_group="g", branch=self.branch({"kind": "next"}))], self.ws,
             "stage 0: only one step may define a branch"),
        )
        for steps, workspace, message in cases:
            with self.subTest(message=message):
                self.assertEqual(self.refused(self.create, steps, workspace), f"invalid argument: {message}")

    def test_branch_evaluation_is_501_until_an_evaluator_is_installed(self) -> None:
        previous = tasks_branch.set_gate_evaluator(None)
        self.addCleanup(tasks_branch.set_gate_evaluator, previous)
        task = self.create([step("planner", branch=self.branch({"kind": "done"})), step("dev")], self.ws)
        self.advance(task["id"])
        with self.assertRaises(JobError) as caught:
            self.advance(task["id"], "planner")
        self.assertEqual(caught.exception.status, 501)
        with open_hub() as hub:
            after = tasks.get_task(hub, task["id"])
        self.assertEqual((after["status"], after["step_index"]), ("running", 0))
        self.assertEqual(self.audit("task.branch_routed"), [])

    def test_passing_branch_skips_to_its_target_and_records_the_route(self) -> None:
        seen = self.evaluate(True)
        plan = step("planner", "plan", branch=self.branch({"kind": "stage", "index": 2}))
        task = self.create([plan, step("dev"), step("reviewer")], self.ws)
        self.advance(task["id"])
        routed = self.advance(task["id"], "planner", "nothing to implement")
        self.assertEqual((routed["status"], routed["step_index"]), ("running", 2))
        self.assertEqual((self.messages("dev"), len(self.messages("reviewer"))), ([], 1))
        self.assertEqual((seen[0]["stage"], seen[0]["attempt"], seen[0]["agents"]), (0, 1, ["planner"]))
        [row] = self.audit("task.branch_routed")
        self.assertEqual(row["process_json"], json.dumps(
            {"from_stage": 0, "passed": True, "routed_to": {"stage": 2}, "step_index": 0, "task_id": task["id"]},
            separators=(",", ":")))
        self.assertEqual(row["root_path"], self.ws)

    def test_failing_branch_takes_on_fail_and_the_default_is_linear(self) -> None:
        self.evaluate(False)
        task = self.create([step("planner", branch=self.branch({"kind": "done"})), step("dev")], self.ws)
        self.advance(task["id"])
        self.assertEqual(self.advance(task["id"], "planner")["step_index"], 1)
        self.assertEqual(self.advance(task["id"], "dev")["status"], "done")

    def test_done_and_fail_targets_finish_early(self) -> None:
        self.evaluate(True, False)
        task = self.create([step("planner", branch=self.branch({"kind": "done"})), step("dev")], self.ws)
        self.advance(task["id"])
        self.assertEqual(self.advance(task["id"], "planner")["status"], "done")
        failing = self.create([step("tester", branch=self.branch({"kind": "next"}, {"kind": "fail"})), step("dev")],
                              self.ws)
        self.advance(failing["id"])
        self.assertEqual(self.advance(failing["id"], "tester")["status"], "failed")
        self.assertEqual(self.messages("dev"), [])
        routed = [json.loads(e["process_json"])["routed_to"] for e in self.audit("task.branch_routed")]
        self.assertEqual(routed, ["done", {"failed": "step 0: branch routed to fail (true: ok)"}])

    def test_back_edge_loops_within_max_retries_then_fails(self) -> None:
        self.evaluate(False, False)
        dev = step("dev", "implement", max_retries=1)
        tester = step("tester", "test", branch=self.branch({"kind": "next"}, {"kind": "stage", "index": 0}))
        task = self.create([dev, tester], self.ws)
        self.advance(task["id"])
        self.advance(task["id"], "dev")
        looped = self.advance(task["id"], "tester")
        self.assertEqual((looped["status"], looped["step_index"], looped["attempts"]["0"]), ("running", 0, 2))
        self.advance(task["id"], "dev")
        self.assertEqual(self.advance(task["id"], "tester")["status"], "failed")
        self.assertEqual(len(self.messages("dev")), 2)

    def test_pending_approval_refuses_without_routing(self) -> None:
        self.evaluate(None)
        task = self.create([step("planner", branch=self.branch({"kind": "done"})), step("dev")], self.ws)
        self.advance(task["id"])
        message = self.refused(self.advance, task["id"], "planner")
        self.assertEqual(message, "invalid argument: step 0: branch is awaiting human approval"
                                  " (true: awaiting human approval); approve the os_tool proposal, then advance again")
        self.assertEqual(self.audit("task.branch_routed"), [])

    def test_parallel_stage_branch_uses_the_whole_stage(self) -> None:
        seen = self.evaluate(True)
        a = step("dev_a", parallel_group="impl", branch=self.branch({"kind": "done"}))
        b = step("dev_b", parallel_group="impl")
        task = self.create([a, b, step("reviewer")], self.ws)
        self.advance(task["id"])
        self.complete(task["id"], "dev_a")
        self.complete(task["id"], "dev_b")
        self.assertEqual(self.advance(task["id"], "dev_b")["status"], "done")
        self.assertEqual(seen[0]["agents"], ["dev_a", "dev_b"])
        self.assertEqual(self.messages("reviewer"), [])


if __name__ == "__main__":
    unittest.main()
