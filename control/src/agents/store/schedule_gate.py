"""Gate criteria (``schedule/gate.rs``, ``gate_proposal.rs``, ``gate_subject.rs``, ``globset.rs``).

``min_tokens_written`` reads ``agent_metrics``. ``command`` and ``max_lines_per_file`` run
through the P5 ``os_tool`` sandbox in Rust; that sandbox is not ported to CA control yet, so
they call ``OS_TOOL_SUBMIT``. Unset, the hook answers "needs approval" without running anything:
the criterion waits (the tick reports ``waiting``), uses no attempt and never passes or fails on
its own. A serving control installs ``os_tool_submit`` (below) through ``src.agents.seam_wiring``. A deadline still ends the schedule. Proposals and approved
runs already on the audit chain (``os_tool.proposed`` / ``os_tool.ran`` rows that name this
schedule) are read exactly as Rust reads them.
"""

from __future__ import annotations

import json
import os
import re
import stat
from collections.abc import Callable
from pathlib import Path

from src.agents.store import audit, slice_stamp
from src.agents.store.hub import Hub
from src.agents.store.errors import StoreError
from src.agents.store.metrics import list_agent_metrics
from src.agents.store.schedule import try_audit
from src.agents.store.text import trim

DETAIL_LIMIT = 480
GATE_FIELD = "schedule_gate"
EXCLUDED_DIRS = (".git", "node_modules", "target", ".ca-worktrees", "dist", "build", ".venv", "__pycache__")
NOT_PORTED = ("os_tool is not wired in this process (a serving control installs it, src.agents.seam_wiring);"
              " the check waits for it")

# (hub, request, metadata) -> {"status": "ran" | "needs_approval" | "denied" | ...,
#   "exit_code": int | None, "stdout": str, "reason": str | None, "audit_id": str}
OsToolSubmit = Callable[[Hub, dict, dict], dict]
OS_TOOL_SUBMIT: OsToolSubmit | None = None


def os_tool_submit(hub: Hub, request: dict, metadata: dict) -> dict:
    """``os_tool::submit_with_metadata`` as ``gate.rs`` calls it: the workspace's sandbox
    strictness, the default timeout, and a slice stamp for the schedule or task that owns the
    check. The reply is the ``OsToolResult`` the criteria read."""
    from src.agents import os_tool

    strictness = os_tool.effective_strictness(request["workspace"])
    stamp = slice_stamp.registered(metadata[GATE_FIELD]["task_id"], None, None)
    return os_tool.submit(hub, request, strictness, os_tool.DEFAULT_TIMEOUT, stamp, metadata)


def _debug_str(text: str) -> str:
    from src.agents.settings.text import rust_debug

    return rust_debug(text)


def _debug_code(code: int | None) -> str:
    return "None" if code is None else f"Some({code})"


def bounded(text: str) -> str:
    return text if len(text) <= DETAIL_LIMIT else text[:DETAIL_LIMIT] + "…"


def _outcome(passed: bool, pending: bool, detail: str, audit_id: str | None = None) -> dict:
    out = {"passed": passed, "pending": pending, "detail": bounded(detail)}
    if audit_id is not None:
        out["audit_id"] = audit_id
    return out


def _status(outcome: dict) -> str:
    return "passed" if outcome["passed"] else "pending_approval" if outcome["pending"] else "failed"


def from_outcomes(combinator: str, outcomes: list[dict]) -> dict:
    if combinator == "all":
        passed = all(o["passed"] for o in outcomes)
        pending = not passed and not any(not o["passed"] and not o["pending"] for o in outcomes) and any(
            o["pending"] for o in outcomes)
    else:
        passed = any(o["passed"] for o in outcomes)
        pending = not passed and any(o["pending"] for o in outcomes)
    return {"passed": passed, "pending": pending, "outcomes": outcomes}


def command_passes(check: object, exit_code: int | None, stdout: str) -> bool:
    if exit_code != 0:
        return False
    if check == "exit_code_zero":
        return True
    words = stdout.split()
    if not words or not re.fullmatch(r"\+?[0-9]+", words[0]) or int(words[0]) >= 2**64:
        return False  # `parse::<u64>()` failed
    return int(words[0]) <= check["at_most"]["max"]  # type: ignore[index]


# ---------------------------------------------------------------------------- proposals


def proposal_metadata(task_id: str, index: int, key: str, attempt: int, stage: int | None) -> dict:
    return {GATE_FIELD: {"task_id": task_id, "criterion_index": index, "criterion_key": key,
                         "attempt": attempt, "stage": stage}}


def _json(text: object) -> object:
    try:
        return json.loads(text)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _link(event: dict) -> tuple[str, str, int, int | None] | None:
    value = _json(event["process_json"])
    gate = value.get(GATE_FIELD) if isinstance(value, dict) else None
    if not isinstance(gate, dict):
        return None
    task, key, attempt = gate.get("task_id"), gate.get("criterion_key"), gate.get("attempt")
    if not isinstance(task, str) or not isinstance(key, str):
        return None
    if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 0:
        return None
    stage = gate.get("stage")
    stage = stage if isinstance(stage, int) and not isinstance(stage, bool) and stage >= 0 else None
    return task, key, attempt & 0xFFFFFFFF, None if stage is None else stage & 0xFFFFFFFF


def proposal(events: list[dict], task_id: str, key: str, attempt: int, stage: int | None) -> dict | None:
    for event in reversed(events):
        if event["operation"] == "os_tool.proposed" and _link(event) == (task_id, key, attempt, stage):
            return event
    return None


def approved_run(events: list[dict], proposal_id: str) -> dict | None:
    for event in reversed(events):
        if event["operation"] != "os_tool.ran":
            continue
        value = _json(event["process_json"])
        if isinstance(value, dict) and value.get("proposed_id") == proposal_id:
            return event
    return None


def run_output(event: dict) -> tuple[int | None, bool, str] | None:
    value = _json(event["process_json"])
    if value is None:
        return None
    if not isinstance(value, dict):
        return None, False, ""
    code = value.get("exit_code")
    code = code if isinstance(code, int) and not isinstance(code, bool) else None
    timed_out = value.get("timed_out") if isinstance(value.get("timed_out"), bool) else False
    stdout = value.get("stdout_preview") if isinstance(value.get("stdout_preview"), str) else ""
    return code, timed_out, stdout


# ---------------------------------------------------------------------------- globset.rs


def walk_workspace_files(workspace: Path) -> list[Path]:
    """Regular files under ``workspace``; symlinks are never followed; build dirs skipped."""
    out: list[Path] = []
    stack = [workspace]
    while stack:
        directory = stack.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                mode = entry.stat(follow_symlinks=False).st_mode
                if stat.S_ISLNK(mode):
                    continue
                if stat.S_ISDIR(mode):
                    if entry.name not in EXCLUDED_DIRS:
                        stack.append(Path(entry.path))
                elif stat.S_ISREG(mode):
                    out.append(Path(entry.path))
    return out


def _match_segment(pattern: bytes, text: bytes) -> bool:
    if not pattern:
        return not text
    if pattern[:1] == b"*":
        return _match_segment(pattern[1:], text) or (bool(text) and _match_segment(pattern, text[1:]))
    if pattern[:1] == b"?":
        return bool(text) and _match_segment(pattern[1:], text[1:])
    return bool(text) and pattern[0] == text[0] and _match_segment(pattern[1:], text[1:])


def _match_segments(pat: list[str], segs: list[str]) -> bool:
    if not pat:
        return not segs
    if pat[0] == "**":
        return _match_segments(pat[1:], segs) or (bool(segs) and _match_segments(pat, segs[1:]))
    return bool(segs) and _match_segment(pat[0].encode(), segs[0].encode()) and _match_segments(pat[1:], segs[1:])


def glob_match(pattern: str, relative_path: str) -> bool:
    return _match_segments([s for s in pattern.split("/") if s], [s for s in relative_path.split("/") if s])


# ---------------------------------------------------------------------------- evaluation


def _workspace_error(workspace: str) -> str | None:
    path = Path(workspace)
    if not path.is_dir():
        return "workspace is missing or not a directory"
    try:
        os.listdir(path)
    except OSError as error:
        return f"{error.strerror} (os error {error.errno})"
    return None


def _not_ported(hub: Hub, request: dict, metadata: dict) -> dict:
    return {"status": "needs_approval", "exit_code": None, "stdout": "", "reason": NOT_PORTED, "audit_id": None}


def _approved_outcome(program: str, args: list[str], check: object, run: dict) -> dict:
    label = f"{program} {' '.join(args)}"
    parsed = run_output(run)
    if parsed is None:
        return _outcome(False, False, f"{label}: approved run metadata is unreadable")
    code, timed_out, stdout = parsed
    passed = not timed_out and command_passes(check, code, stdout)
    return _outcome(passed, False, f"{label}: approved exit={_debug_code(code)} stdout={_debug_str(trim(stdout))}")


class _Evaluator:
    def __init__(self, hub: Hub, subject: dict, events: list[dict]) -> None:
        self.hub = hub
        self.subject = subject
        self.events = events

    def command(self, program: str, args: list[str], check: object, index: int, key: str) -> dict:
        label = f"{program} {' '.join(args)}"
        s = self.subject
        found = proposal(self.events, s["id"], key, s["attempt"], s["stage"])
        if found is not None:
            run = approved_run(self.events, found["id"])
            if run is not None:
                return _approved_outcome(program, args, check, run)
            status = found["status"]
            if status == "pending":
                return _outcome(False, True, f"{label}: awaiting human approval", found["id"])
            if status == "quarantined":
                return _outcome(False, False, f"{label}: approval was denied")
            if status == "approved":
                return _outcome(False, False, f"{label}: proposal is approved but has no run result")
            return _outcome(False, False, f"{label}: proposal status is {status}")
        request = {"program": program, "args": list(args), "cwd": s["workspace"], "workspace": s["workspace"]}
        metadata = proposal_metadata(s["id"], index, key, s["attempt"], s["stage"])
        result = (OS_TOOL_SUBMIT or _not_ported)(self.hub, request, metadata)
        status = result.get("status")
        if status == "ran":
            stdout = result.get("stdout") or ""
            code = result.get("exit_code")
            return _outcome(command_passes(check, code, stdout), False,
                            f"{label}: exit={_debug_code(code)} stdout={_debug_str(trim(stdout))}")
        if status == "needs_approval":
            return _outcome(False, True, f"{label}: {result.get('reason') or 'approval required'}",
                            result.get("audit_id"))
        if status == "denied":
            return _outcome(False, False, f"{label}: {result.get('reason') or 'denied'}")
        return _outcome(False, False, f"{label}: os_tool status is {status}")

    def max_lines(self, max_lines: int, globs: list[str], index: int) -> dict:
        workspace = Path(self.subject["workspace"])
        offenders: list[str] = []
        pending: dict | None = None
        checked = 0
        try:
            files = walk_workspace_files(workspace)
        except OSError as error:
            raise StoreError("io", f"{error.strerror} (os error {error.errno})") from None
        for file in files:
            try:
                relative = file.relative_to(workspace).as_posix()
            except ValueError:
                continue
            if not any(glob_match(glob, relative) for glob in globs):
                continue
            checked += 1
            outcome = self.command("wc", ["-l", str(file)], {"at_most": {"max": max_lines}}, index,
                                   f"lines:{index}:{relative}")
            if not outcome["passed"] and not outcome["pending"]:
                offenders.append(relative)
            elif outcome["pending"]:
                pending = outcome
        if offenders:
            return _outcome(False, False,
                            f"{len(offenders)}/{checked} file(s) over {max_lines} lines: {', '.join(offenders)}")
        if pending is not None:
            return _outcome(False, True, f"{checked} file(s) matched; {max_lines}-line check {pending['detail']}",
                            pending.get("audit_id") or "")
        return _outcome(True, False, f"{checked} file(s) matched, all <= {max_lines} lines")

    def min_tokens(self, min_tokens: int) -> dict:
        s = self.subject
        if not s["token_baseline"]:
            return _outcome(False, False, "no token baseline; measurement is unavailable")
        metrics = list_agent_metrics(self.hub)
        if not s["agents"]:
            return _outcome(False, False, "no eligible token targets")
        short: list[str] = []
        for agent_id in s["agents"]:
            if agent_id not in s["token_baseline"]:
                short.append(f"{agent_id}: no token baseline")
                continue
            metric = next((m for m in metrics if m["agent_id"] == agent_id), None)
            if metric is None:
                short.append(f"{agent_id}: no measurement")
                continue
            delta = max(0, metric["tokens_used"] - s["token_baseline"][agent_id])
            if delta < min_tokens:
                short.append(f"{agent_id}: {delta}/{min_tokens}")
        if not short:
            return _outcome(True, False, f"all agents reached {min_tokens} tokens written")
        return _outcome(False, False, f"short of {min_tokens} tokens written: {', '.join(short)}")


def subject_for_schedule(task: dict, agents: list[str]) -> dict:
    return {
        "id": task["id"], "workspace": task["workspace"], "attempt": task["attempts"], "stage": None,
        "criteria": task["gate_criteria"], "combinator": task["gate_combinator"],
        "token_baseline": dict(task["token_baseline"]), "agents": agents,
        "audit_operation": "schedule.gate_checked", "audit_key": "schedule_id",
    }


def evaluate_gate_subject(hub: Hub, subject: dict) -> dict:
    """``GateCheckResult``: ``{passed, pending, outcomes}``. Audited once per evaluation."""
    error = _workspace_error(subject["workspace"])
    if error is not None:
        return {"passed": False, "pending": False,
                "outcomes": [_outcome(False, False, f"workspace {subject['workspace']}: {error}")]}
    if not subject["criteria"]:
        return {"passed": True, "pending": False, "outcomes": []}
    evaluator = _Evaluator(hub, subject, audit.list_audit_events(hub.conn))
    outcomes = []
    for index, criterion in enumerate(subject["criteria"]):
        kind = criterion["kind"]
        if kind == "command":
            outcomes.append(evaluator.command(criterion["program"], criterion["args"], criterion["check"], index,
                                              f"command:{index}"))
        elif kind == "max_lines_per_file":
            outcomes.append(evaluator.max_lines(criterion["max_lines"], criterion["globs"], index))
        else:
            outcomes.append(evaluator.min_tokens(criterion["min_tokens"]))
    result = from_outcomes(subject["combinator"], outcomes)
    details = [{"status": _status(o), "detail": o["detail"], "audit_id": o.get("audit_id")} for o in outcomes]
    try_audit(hub, subject["workspace"], subject["audit_operation"], {
        subject["audit_key"]: subject["id"], "passed": result["passed"], "pending": result["pending"],
        "combinator": subject["combinator"], "outcomes": details,
    })
    return result


def evaluate_gate_criteria(hub: Hub, task: dict, agents: list[str]) -> dict:
    return evaluate_gate_subject(hub, subject_for_schedule(task, agents))

