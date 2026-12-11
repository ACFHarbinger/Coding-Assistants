"""Replays ``fixtures/golden/cli/*.json`` through the Python ``ca`` (lane P13); holds no tests itself.

A port of the recorder in ``crates/cli/tests/golden_cli.rs``: each family runs in a fresh sandbox
(``CA_HOME`` and ``HOME`` are separate temp dirs, as there), its setup steps (``quiet`` commands,
file writes) run before the same cases, and stdout and stderr go through the same text
normalization (timestamps, 64-hex digests, volatile numbers, paths, UUIDs) before a byte compare.

Recorded argv is normalized; it is turned back into raw values with the normalizer's own tables.
A label the run has not seen yet is a literal the recorder typed: the next unseen entry of the
family's literal list (``MISSING`` and the few fixed UUIDs and timestamps in the recorder).
"""

from __future__ import annotations

import copy
import io
import json
import os
import re
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from unittest import mock

from golden_support import Normalizer, load_fixture

from src.agents import workers
from src.agents.cli.main import main
from src.agents.store.clock import Rfc3339Error, parse_rfc3339

MISSING = "00000000-0000-4000-8000-000000000000"

FAMILIES = (
    "agent", "agents", "audit", "budget", "ca", "discord", "export-markdown", "flow", "guardrail", "harness",
    "inbox", "init", "journal", "memory", "msg", "preflight", "review", "schedule", "shutdown", "sync", "task",
    "telegram", "tool", "tui", "wake",
)

# Literals the recorder passes in argv, in the order they first appear (golden_cli.rs).
TIMESTAMP_LITERALS = {
    "msg": ["2026-01-02T03:04:05Z", "2026-01-01T00:00:00Z", "2026-02-01T00:00:00+02:00"],
    "journal": ["2000-01-01T00:00:00Z", "2999-01-01T00:00:00Z"],
    "schedule": ["2026-06-01T00:00:00Z", "2026-01-01T00:00:00Z", "2026-12-31T00:00:00Z", "2027-01-01T00:00:00Z",
                 "2030-01-01T00:00:00+02:00", "2026-06-01T00:30:00Z", "2026-06-01T02:00:00Z",
                 "2026-06-01T04:00:00Z", "2027-06-01T00:00:00Z"],
    "flow": ["2026-03-01T09:00:00Z", "2026-03-01T09:00:01Z", "2026-03-01T10:00:00Z"],
}
UUID_LITERALS = {
    "harness": ["11111111-2222-4333-8444-555555555555"],
    "sync": ["aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee", MISSING],
}
WORKSPACES = {
    "memory": "ws-memory", "msg": "ws-msg", "task": "ws-task", "harness": "ws-harness", "tool": "ws-tool",
    "schedule": "ws-schedule", "guardrail": "ws-guardrail", "preflight": "ws-preflight", "flow": "rogue-play",
}


# ---------------------------------------------------------------------------- recorder text()


def _digits(s: str, start: int, n: int) -> bool:
    return len(s) >= start + n and s[start:start + n].isascii() and s[start:start + n].isdigit()


def timestamp_at(s: str, i: int) -> tuple[int, str] | None:
    """``timestamp_at``: an RFC 3339 stamp (or its filename-safe ``-`` form) starting at ``i``."""
    if not (_digits(s, i, 4) and s[i + 4:i + 5] == "-" and _digits(s, i + 5, 2) and s[i + 7:i + 8] == "-"
            and _digits(s, i + 8, 2) and s[i + 10:i + 11] in ("T", "t")):
        return None
    sep = s[i + 13:i + 14]
    if sep not in (":", "-"):
        return None
    if not (_digits(s, i + 11, 2) and _digits(s, i + 14, 2) and s[i + 16:i + 17] == sep and _digits(s, i + 17, 2)):
        return None
    out = f"{s[i:i + 10]}T{s[i + 11:i + 13]}:{s[i + 14:i + 16]}:{s[i + 17:i + 19]}"
    j = i + 19
    frac_sep = "." if sep == ":" else "-"
    if s[j:j + 1] == frac_sep and _digits(s, j + 1, 1):
        start = j + 1
        j += 1
        while _digits(s, j, 1):
            j += 1
        out += "." + s[start:j]
    if s[j:j + 1] in ("Z", "z"):
        return j + 1 - i, out + "Z"
    if s[j:j + 1] in ("+", "-") and _digits(s, j + 1, 2) and s[j + 3:j + 4] == sep and _digits(s, j + 4, 2):
        return j + 6 - i, out + s[j] + f"{s[j + 1:j + 3]}:{s[j + 4:j + 6]}"
    return None


_HEXDIGITS = frozenset("0123456789abcdefABCDEF")


@dataclass
class TextNormalizer:
    """``Rec::text`` state: the shared normalizer, hex labels, kept digests and literals."""

    started: datetime
    norm: Normalizer = field(default_factory=Normalizer)
    hex: dict[str, str] = field(default_factory=dict)
    keep_hex: list[str] = field(default_factory=list)
    literals: list[tuple[str, str]] = field(default_factory=list)

    def _ts_label(self, rfc: str) -> str:
        try:
            ns = parse_rfc3339(rfc)
        except Rfc3339Error:
            ns = None
        if ns is not None:
            t = datetime.fromtimestamp(ns // 1_000_000_000, timezone.utc)
            near = self.started - timedelta(minutes=2) <= t <= datetime.now(timezone.utc) + timedelta(minutes=2)
            frac = rfc.split(".", 1)[1] if "." in rfc else ""
            frac_digits = len(frac) - len(frac.lstrip("0123456789"))
            if near and frac_digits < 6:
                return "<now>"
        return self.norm.normalize_str(rfc)

    def _timestamps(self, s: str) -> str:
        out, i = [], 0
        while i < len(s):
            found = timestamp_at(s, i)
            if found is not None:
                out.append(self._ts_label(found[1]))
                i += found[0]
            else:
                out.append(s[i])
                i += 1
        return "".join(out)

    def _hex64(self, s: str) -> str:
        out, i = [], 0
        while i < len(s):
            if s[i] in _HEXDIGITS and (i == 0 or not (s[i - 1].isascii() and s[i - 1].isalnum())):
                j = i
                while j < len(s) and s[j] in _HEXDIGITS:
                    j += 1
                run = s[i:j]
                kept = any(k.lower() == run.lower() for k in self.keep_hex)
                if j - i == 64 and not kept and (j == len(s) or not (s[j].isascii() and s[j].isalnum())):
                    key = run.lower()
                    if key not in self.hex:
                        self.hex[key] = f"<hex64:{len(self.hex) + 1}>"
                    out.append(self.hex[key])
                else:
                    out.append(run)
                i = j
            else:
                out.append(s[i])
                i += 1
        return "".join(out)

    def absorb_hex(self, recorded: object) -> None:
        """Reserve the ``<hex64:N>`` labels a recorded case used, so later labels keep their numbers."""
        used = set(self.hex.values())
        for n in sorted({int(x) for x in re.findall(r"<hex64:(\d+)>", json.dumps(recorded))}):
            label = f"<hex64:{n}>"
            if label not in used:
                self.hex[f"\x00absorbed-hex-{n}"] = label

    def text(self, s: str) -> str:
        s = mask_volatile(self._hex64(self._timestamps(s)))
        s = self.norm.normalize_str(s)
        for raw, label in self.literals:
            s = s.replace(raw, label)
        return s

    def alias_prefix(self, full: str, n: int = 8) -> str:
        label = self.norm.normalize_str(full)
        self.literals.append((full[:n], f"{label}[..{n}]"))
        return full[:n]


def _zero_number(s: str, needle: str) -> str:
    out, rest = [], s
    while (pos := rest.find(needle)) >= 0:
        head, tail = rest[:pos + len(needle)], rest[pos + len(needle):]
        out.append(head)
        end = 0
        while end < len(tail) and (tail[end].isdigit() and tail[end].isascii() or tail[end] in ".-e"):
            end += 1
        if end > 0:
            out.append("0")
            rest = tail[end:]
        else:
            rest = tail
    out.append(rest)
    return "".join(out)


def _is_pairing_code(word: str) -> bool:
    return len(word) == 6 and all(c in "0123456789ABCDEF" for c in word)


def _mask_word_after(s: str, marker: str, label: str) -> str:
    out, rest = [], s
    while (pos := rest.find(marker)) >= 0:
        head, tail = rest[:pos + len(marker)], rest[pos + len(marker):]
        out.append(head)
        end = 0
        while end < len(tail) and not (tail[end].isspace() or tail[end] in '",\\'):
            end += 1
        if _is_pairing_code(tail[:end]):
            out.append(label)
            rest = tail[end:]
        else:
            rest = tail
    out.append(rest)
    return "".join(out)


def mask_volatile(s: str) -> str:
    for key in ("duration_ms", "elapsed_ms", "pid"):
        for needle in (f'"{key}": ', f'"{key}":', f'\\"{key}\\":'):
            s = _zero_number(s, needle)
    s = _mask_word_after(s, "pairing code ", "<code>")
    return _mask_word_after(s, "/start ", "<code>")


# ---------------------------------------------------------------------------- sandbox and replay


@dataclass
class Out:
    code: int | None
    stdout: str
    stderr: str


_LABEL = re.compile(r"<uuid:(\d+)>(\[\.\.8\])?|<ts:(\d+)>")


class Sandbox:
    """One family's sandbox and recorder state."""

    def __init__(self, family: str) -> None:
        self.family = family
        self.ca_home = Path(tempfile.mkdtemp(prefix="ca-cli-hub-"))
        self.home = Path(tempfile.mkdtemp(prefix="ca-cli-home-"))
        self.rec = TextNormalizer(started=datetime.now(timezone.utc))
        self.rec.norm.add_path(str(self.ca_home), "<ca_home>")
        self.rec.norm.add_path(str(self.home), "<home>")
        self.ts_literals = list(TIMESTAMP_LITERALS.get(family, []))
        self.uuid_literals = list(UUID_LITERALS.get(family, [MISSING]))
        if family in WORKSPACES:
            (self.home / WORKSPACES[family]).mkdir()
        self.env = {
            "PATH": "/usr/bin:/bin", "HOME": str(self.home), "CA_HOME": str(self.ca_home),
            "CA_SECRET_BACKEND": "file", "HF_HUB_OFFLINE": "1", "HF_ENDPOINT": "http://127.0.0.1:1",
            "TZ": "UTC", "LANG": "C",
        }
        worker_python = os.environ.get("CA_WORKER_PYTHON")
        if worker_python:
            self.env["CA_WORKER_PYTHON"] = worker_python

    def cleanup(self) -> None:
        shutil.rmtree(self.ca_home, ignore_errors=True)
        shutil.rmtree(self.home, ignore_errors=True)

    # -- argv ------------------------------------------------------------------

    def _next_literal(self, pool: list[str], known: Callable[[str], bool]) -> str:
        while pool:
            raw = pool.pop(0)
            if not known(raw):
                return raw
        return MISSING

    def raw(self, text: str) -> str:
        """A recorded (normalized) string back to the raw value the recorder passed."""
        uuids = {label: raw for raw, label in self.rec.norm.uuids.items()}
        stamps = {label: raw for raw, label in self.rec.norm.timestamps.items()}

        def sub(match: re.Match) -> str:
            if match.group(3) is not None:
                label = f"<ts:{match.group(3)}>"
                if label not in stamps:
                    stamps[label] = self._next_literal(self.ts_literals, lambda r: r in self.rec.norm.timestamps)
                    self.rec.norm.timestamps.setdefault(stamps[label], label)
                return stamps[label]
            label = f"<uuid:{match.group(1)}>"
            if label not in uuids:
                uuids[label] = self._next_literal(self.uuid_literals, lambda r: r.lower() in self.rec.norm.uuids)
            value = uuids[label]
            if match.group(2):
                # ``Rec::alias_prefix``: the 8-char prefix prints as ``<uuid:N>[..8]`` from here on.
                if (value[:8], f"{label}[..8]") not in self.rec.literals:
                    self.rec.literals.append((value[:8], f"{label}[..8]"))
                return value[:8]
            return value

        text = text.replace("<ca_home>", str(self.ca_home)).replace("<home>", str(self.home))
        return _LABEL.sub(sub, text)

    # -- running ---------------------------------------------------------------

    def exec(self, argv: list[str], stdin: str | None = None, patches: tuple = ()) -> Out:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, self.env):
            for p in patches:
                p.start()
            try:
                code = main(argv, stdin=io.StringIO(stdin or ""), stdout=out, stderr=err, env=dict(self.env),
                            cwd=self.home)
            finally:
                for p in reversed(patches):
                    p.stop()
        return Out(code, out.getvalue(), err.getvalue())

    def quiet(self, argv: list[str]) -> Out:
        """A setup step: not recorded, not normalized."""
        return self.exec(argv)

    def case(self, argv: list[str], stdin: str | None = None) -> dict:
        result = self.exec(argv, stdin)
        produced = {"argv": [self.rec.text(a) for a in argv], "exit_code": result.code,
                    "stdout": self.rec.text(result.stdout), "stderr": self.rec.text(result.stderr)}
        if stdin is not None:
            produced["stdin"] = self.rec.text(stdin)
        return produced

    def snapshot_texts(self, root: Path, only_md: bool = False) -> dict[str, str]:
        files: dict[str, str] = {}
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            rel = str(path.relative_to(root))
            if only_md and not rel.endswith(".md"):
                continue
            files[rel] = path.read_bytes().decode("utf-8", "replace")
        out: dict[str, str] = {}
        for rel in sorted(files):
            key = self.rec.text(rel)
            out[key] = self.rec.text(files[rel])
        return out


# ---------------------------------------------------------------------------- family setup steps


def _first(cases: list[dict], pred: Callable[[list[str]], bool], start: int = 0) -> int:
    for i in range(start, len(cases)):
        argv = cases[i].get("argv")
        if argv is not None and pred(argv):
            return i
    raise LookupError("no such case")


PNG = bytes([
    0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52, 0x00, 0x00,
    0x00, 0x01, 0x00, 0x00, 0x00, 0x01, 0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4, 0x89, 0x00, 0x00, 0x00,
    0x0D, 0x49, 0x44, 0x41, 0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00, 0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D,
    0xB4, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44, 0xAE, 0x42, 0x60, 0x82,
])


def setup_steps(family: str, cases: list[dict]) -> dict[int, Callable[[Sandbox], None]]:
    """Setup the recorder runs before a case (by index), as in golden_cli.rs."""
    steps: dict[int, Callable[[Sandbox], None]] = {}

    def register_codex(sb: Sandbox, enroll: tuple[str, ...]) -> None:
        sb.quiet(["agent", "register", "codex", "--name", "Codex"])
        for agent in enroll:
            sb.quiet(["agent", "enroll", "--id", agent])

    if family == "agents":
        first = _first(cases, lambda a: a == ["agents"])
        steps[_first(cases, lambda a: a == ["agents"], first + 1)] = lambda sb: register_codex(sb, ("codex",))
    elif family == "agent":
        def cards(sb: Sandbox) -> None:
            (sb.home / "agent.json").write_text(
                '{"name":"Claude","description":"Synthetic test card","specializations":["review","rust"],'
                '"output_format":"markdown"}')
            (sb.home / "bad-card.json").write_text('{"name":"missing description"}')

        def avatars(sb: Sandbox) -> None:
            (sb.home / "avatar.png").write_bytes(PNG)
            (sb.home / "avatar.bin").write_bytes(b"not an image")
            (sb.home / "empty.png").write_bytes(b"")
        steps[_first(cases, lambda a: a[:2] == ["agent", "register-card"] and "--path" in a)] = cards
        steps[_first(cases, lambda a: a[:2] == ["agent", "set-avatar"] and len(a) == 4)] = avatars
    elif family == "msg":
        after = _first(cases, lambda a: a[:2] == ["msg", "memories"]) + 1
        steps[after] = lambda sb: register_codex(sb, ("claude", "codex"))

        def memory_ref(sb: Sandbox) -> None:
            out = sb.quiet(["memory", "write", "--title", "Ref target", "Referenced memory."])
            from src.agents.serde_json import loads
            sb.rec.norm.normalize_str(loads(out.stdout)["id"])
        steps[_first(cases, lambda a: any("[..8]" in x for x in a))] = memory_ref
    elif family == "export-markdown":
        def memories(sb: Sandbox) -> None:
            sb.quiet(["memory", "write", "--tier", "episodic", "--agent", "claude", "--title", "Episode", "--tags",
                      "a,b", "Episodic body."])
            sb.quiet(["memory", "write", "--tier", "semantic", "--agent", "codex", "--title", "Fact",
                      "Semantic body."])
            sb.quiet(["memory", "write", "Short-term is not exported."])
        steps[_first(cases, lambda a: a[:2] == ["export-markdown", "--out"])] = memories
    elif family == "task":
        steps[_first(cases, lambda a: a == ["task", "create", "--title", "x"]) + 1] = \
            lambda sb: register_codex(sb, ())
    elif family == "review":
        steps[_first(cases, lambda a: a[:2] == ["review", "finding"] and "clarification" in a) + 1] = \
            lambda sb: register_codex(sb, ("codex", "gemini"))
    elif family == "audit":
        def seed(sb: Sandbox) -> None:
            register_codex(sb, ("codex", "gemini"))
            for reviewer, severity, origin in (("codex", "minor", "clarification"),
                                               ("codex", "blocking", "implementation_defect"),
                                               ("gemini", "note", "clarification")):
                sb.quiet(["review", "finding", "--reviewer", reviewer, "--severity", severity, "--origin", origin])
        steps[_first(cases, lambda a: a == ["audit", "watch", "/nonexistent/dir"]) + 1] = seed
    elif family == "inbox":
        steps[_first(cases, lambda a: a[-2:] == ["--interval-ms", "50"])] = \
            lambda sb: sb.quiet(["msg", "send", "--from", "claude", "--to", "codex", "Inbox record."])
    elif family == "harness":
        def claude(sb: Sandbox) -> None:
            ws = str(sb.home / "ws-harness")
            directory = sb.home / ".claude" / "projects" / ws.replace("/", "-")
            directory.mkdir(parents=True)
            (directory / "s1.jsonl").write_text(
                '{"type":"user","message":{"content":[{"type":"text","text":"Synthetic question."}]}}\n'
                '{"type":"assistant","message":{"content":[{"type":"text","text":"Synthetic answer one."},'
                '{"type":"tool_use","name":"x"},{"type":"text","text":"Second paragraph."}]}}\n'
                "not json\n"
                '{"type":"assistant","message":{"content":[{"type":"text","text":"   "}]}}\n'
                '{"type":"assistant","message":{"content":[{"type":"text","text":"Synthetic answer two."}]}}\n')

        def grok(sb: Sandbox) -> None:
            from src.agents.cli.command.harness import grok_encode_workspace
            directory = sb.home / ".grok" / "sessions" / grok_encode_workspace(sb.home / "ws-harness") / "g1"
            directory.mkdir(parents=True)
            (directory / "chat_history.jsonl").write_text(
                '{"type":"user","content":"Synthetic grok question."}\n'
                '{"type":"assistant","content":"Synthetic grok answer."}\n')
        steps[_first(cases, lambda a: "relative/ws" in a) + 1] = claude
        steps[_first(cases, lambda a: a[:4] == ["harness", "capture", "--harness", "grok"])] = grok
    elif family == "sync":
        first_up = _first(cases, lambda a: a == ["sync", "up"])

        def key(sb: Sandbox) -> None:
            keys = sb.ca_home / "keys"
            keys.mkdir(parents=True, exist_ok=True)
            (keys / "cloud-sync.key").write_bytes(bytes([7] * 32))
            sb.quiet(["memory", "write", "--tier", "semantic", "--title", "Synced", "Synced body."])
        steps[_first(cases, lambda a: a == ["sync", "history"], first_up) + 1] = key
        second_cancel = _first(cases, lambda a: a == ["sync", "cancel"],
                               _first(cases, lambda a: a == ["sync", "cancel"]) + 1)
        steps[second_cancel + 1] = lambda sb: sb.quiet(["journal", "append", "--agent", "claude", "Synced note."])
        steps[second_cancel + 2] = lambda sb: (sb.ca_home / "journals/claude/journal.md").unlink()
    elif family == "schedule":
        steps[_first_success(cases, ["schedule", "create"])] = lambda sb: register_codex(sb, ("claude", "codex"))
    elif family == "preflight":
        steps[_first(cases, lambda a: a == ["preflight"], 3)] = lambda sb: sb.quiet(["init"])

        def bus(sb: Sandbox) -> None:
            import hashlib
            text = "coordination snapshot\n"
            directory = sb.home / "ws-preflight" / ".agent" / "cache"
            directory.mkdir(parents=True)
            (directory / "AGENT_BUS.md").write_text(text)
            sb.rec.keep_hex.append(hashlib.sha256(text.encode()).hexdigest())
        steps[_first(cases, lambda a: a[:2] == ["preflight", "--workspace"] and a[-1] == "--json")] = bus
    return steps


def _first_success(cases: list[dict], prefix: list[str]) -> int:
    for i, case in enumerate(cases):
        if case.get("argv", [])[:len(prefix)] == prefix and case.get("exit_code") == 0:
            return i
    raise LookupError(prefix)


# ---------------------------------------------------------------------------- special cases


def special_case(sb: Sandbox, case: dict) -> dict:
    """The recorded entries that are not one command's output."""
    if "journal_files" in case:
        return {"journal_files": sb.snapshot_texts(sb.ca_home, only_md=True)}
    if "exported_files" in case:
        return {"exported_files": sb.snapshot_texts(sb.home / "export")}
    if "ca_home_entries_after_preflight" in case:
        return {"ca_home_entries_after_preflight": len(list(sb.ca_home.iterdir()))}
    if "file" in case:
        path = Path(sb.raw(case["file"]))
        label = sb.rec.text(str(path))
        try:
            content = sb.rec.text(path.read_text())
        except OSError:
            content = None
        return {"file": label, "exists": content is not None, "content": content}
    if "stdout_first_lines" in case:
        return _inbox_first_lines(sb, case)
    raise AssertionError(f"unknown special case {sorted(case)}")


class _Stop(BaseException):
    pass


def _inbox_first_lines(sb: Sandbox, case: dict) -> dict:
    """``inbox watch`` runs until killed: stop it after its first poll round."""
    argv = [sb.raw(a) for a in case["argv"]]

    def stop(_seconds: float) -> None:
        raise KeyboardInterrupt

    out = sb.exec(argv, patches=(mock.patch("src.agents.cli.inbox._sleep", stop),))
    lines = out.stdout.splitlines(keepends=True)[:2]
    return {"argv": [sb.rec.text(a) for a in argv], "exit_code": None,
            "note": "long-running; the first two stdout lines (ready + one message) are recorded, then the "
                    "process is killed",
            "stdout_first_lines": sb.rec.text("".join(lines))}


# ---------------------------------------------------------------------------- replay


@dataclass
class Mismatch:
    index: int
    expected: dict
    produced: dict


@dataclass
class Adjust:
    """A documented, narrow rewrite of a produced case before the compare.

    ``before(sb)`` runs before each case and its result goes to ``after(produced, sb, state)``.
    """

    before: Callable[[Sandbox], object]
    after: Callable[[dict, Sandbox, object], dict]
    reason: str


def replay(family: str, adjust: Adjust | None = None) -> tuple[int, list[Mismatch]]:
    """Run every recorded case of one family; returns (cases, mismatches).

    ``adjust`` may rewrite a produced case before the compare.

    After a mismatch the normalizer is rewound and the recorded case absorbed, so one
    difference does not renumber every later case.
    """
    cases = load_fixture("cli", f"{family}.json")["cases"]
    sb = Sandbox(family)
    steps = setup_steps(family, cases)
    mismatches: list[Mismatch] = []
    try:
        for i, case in enumerate(cases):
            if i in steps:
                steps[i](sb)
            saved = copy.deepcopy((sb.rec.norm, sb.rec.hex, sb.rec.literals, sb.ts_literals, sb.uuid_literals))
            state = adjust.before(sb) if adjust is not None else None
            if "argv" in case and "stdout" in case:
                argv = [sb.raw(a) for a in case["argv"]]
                stdin = sb.raw(case["stdin"]) if "stdin" in case else None
                produced = sb.case(argv, stdin)
            else:
                produced = special_case(sb, case)
            if adjust is not None:
                produced = adjust.after(produced, sb, state)
            if produced != case:
                mismatches.append(Mismatch(i, case, produced))
                sb.rec.norm, sb.rec.hex, sb.rec.literals, sb.ts_literals, sb.uuid_literals = saved
                if "argv" in case:
                    for a in case["argv"]:
                        sb.rec.text(sb.raw(a))
                sb.rec.norm.absorb(case)
                sb.rec.absorb_hex(case)
                # A skipped step's id that later argv names: pass a well-formed id nobody has.
                sb.rec.norm.uuids = {
                    (f"ffffffff-0000-4000-8000-{int(raw.rsplit('-', 1)[1]):012d}"
                     if raw.startswith("\0absorbed-uuid-") else raw): label
                    for raw, label in sb.rec.norm.uuids.items()}
            time.sleep(0.003)
    finally:
        workers.stop_all()  # a worker started here logs under this sandbox; the next family gets its own
        sb.cleanup()
    return len(cases), mismatches
