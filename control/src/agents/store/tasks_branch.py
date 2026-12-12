"""Conditional branches on a workflow step (``store/tasks/branch.rs``).

When a stage with a branch completes, the branch's criteria pick the next stage. Criteria are
Schedule's gate criteria (``command``, ``max_lines_per_file``, ``min_tokens_written``), run by
Schedule's gate evaluator through the P5 ``os_tool`` sandbox. The evaluator is injected through
``set_gate_evaluator``; a serving control installs ``schedule_gate.evaluate_gate_subject``
(``src.agents.seam_wiring``). Without it (a bare import, no server) evaluating a branch is
refused with 501 after every check Rust makes first.

Targets, the back-edge retry budget and the ``task.branch_routed`` audit row are ported here.
"""

from __future__ import annotations

import json
from typing import Callable

from src.agents.store.audit import record_audit_event
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim
from src.shared.errors import JobError

U32_MAX = 2**32 - 1
U64_MAX = 2**64 - 1
NOT_PORTED = 501

# evaluator(hub, subject) -> {"passed": bool, "pending": bool, "outcomes": [{"detail": str}, ...]}
GateEvaluator = Callable[[Hub, dict], dict]
_gate_evaluator: GateEvaluator | None = None


class BranchError(ValueError):
    """A ``branch`` serde would refuse."""


def set_gate_evaluator(evaluator: GateEvaluator | None) -> GateEvaluator | None:
    """Install Schedule's gate evaluator (``evaluate_gate_subject``); returns the previous one."""
    global _gate_evaluator
    previous, _gate_evaluator = _gate_evaluator, evaluator
    return previous


# ---------------------------------------------------------------------------- serde shape


def _uint(value: object, high: int, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= high:
        raise BranchError(f"{where} must be an integer from 0 to {high}")
    return value


def _text(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise BranchError(f"{where} must be a string")
    return value


def _texts(value: object, where: str) -> list[str]:
    if not isinstance(value, list):
        raise BranchError(f"{where} must be a list of strings")
    return [_text(v, f"{where}[{i}]") for i, v in enumerate(value)]


def _kind(value: object, where: str) -> str:
    if not isinstance(value, dict):
        raise BranchError(f"{where} must be an object")
    if "kind" not in value:
        raise BranchError(f"{where}: missing field `kind`")
    return _text(value["kind"], f"{where}.kind")


def _check(value: object, where: str) -> object:
    """``GateCheck`` (externally tagged): ``"exit_code_zero"`` or ``{"at_most": {"max": n}}``.

    It sits inside the internally tagged ``GateCriterion``, so serde reads it from buffered
    ``Content``: the unit variant may also be written ``{"exit_code_zero": null}`` or
    ``{"exit_code_zero": {}}``, and ``at_most``'s body may be the one-element list ``[n]``.
    """
    if value == "exit_code_zero":
        return "exit_code_zero"
    if isinstance(value, dict) and len(value) == 1:
        if "exit_code_zero" in value and value["exit_code_zero"] in (None, {}):
            return "exit_code_zero"
        body = value.get("at_most")
        if isinstance(body, list) and len(body) == 1:
            return {"at_most": {"max": _uint(body[0], U64_MAX, f"{where}.at_most.max")}}
        if isinstance(body, dict):
            if "max" not in body:
                raise BranchError(f"{where}.at_most: missing field `max`")
            return {"at_most": {"max": _uint(body["max"], U64_MAX, f"{where}.at_most.max")}}
    raise BranchError(f"{where} must be \"exit_code_zero\" or {{\"at_most\": {{\"max\": n}}}}")


def _combinator(value: object, where: str) -> str:
    """``GateCombinator``: ``"all"`` / ``"any"``, or ``{"all": null}`` (serde_json's map form)."""
    if isinstance(value, dict) and len(value) == 1:
        [(name, body)] = value.items()
        if body is None:
            value = name
    if value not in ("all", "any"):
        raise BranchError(f"{where} must be \"all\" or \"any\"")
    return value  # type: ignore[return-value]


def _criterion(value: object, where: str) -> dict:
    kind = _kind(value, where)
    if kind == "command":
        for key in ("program", "args", "check"):
            if key not in value:
                raise BranchError(f"{where}: missing field `{key}`")
        return {
            "kind": kind,
            "program": _text(value["program"], f"{where}.program"),
            "args": _texts(value["args"], f"{where}.args"),
            "check": _check(value["check"], f"{where}.check"),
        }
    if kind == "max_lines_per_file":
        for key in ("max_lines", "globs"):
            if key not in value:
                raise BranchError(f"{where}: missing field `{key}`")
        return {
            "kind": kind,
            "max_lines": _uint(value["max_lines"], U64_MAX, f"{where}.max_lines"),
            "globs": _texts(value["globs"], f"{where}.globs"),
        }
    if kind == "min_tokens_written":
        if "min_tokens" not in value:
            raise BranchError(f"{where}: missing field `min_tokens`")
        return {"kind": kind, "min_tokens": _uint(value["min_tokens"], U64_MAX, f"{where}.min_tokens")}
    raise BranchError(f"{where}: unknown variant `{kind}`")


def _target(value: object, where: str) -> dict:
    kind = _kind(value, where)
    if kind == "stage":
        if "index" not in value:
            raise BranchError(f"{where}: missing field `index`")
        return {"kind": kind, "index": _uint(value["index"], U32_MAX, f"{where}.index")}
    if kind in ("next", "done", "fail"):
        return {"kind": kind}
    raise BranchError(f"{where}: unknown variant `{kind}`")


def parse_branch(value: object, where: str = "branch") -> dict:
    """``StepBranch`` in struct field order, defaults filled in, unknown keys dropped."""
    if not isinstance(value, dict):
        raise BranchError(f"{where} must be an object")
    for key in ("criteria", "on_pass"):
        if key not in value:
            raise BranchError(f"{where}: missing field `{key}`")
    if not isinstance(value["criteria"], list):
        raise BranchError(f"{where}.criteria must be a list")
    combinator = _combinator(value.get("combinator", "all"), f"{where}.combinator")
    on_fail = value.get("on_fail")
    return {
        "criteria": [_criterion(c, f"{where}.criteria[{i}]") for i, c in enumerate(value["criteria"])],
        "combinator": combinator,
        "on_pass": _target(value["on_pass"], f"{where}.on_pass"),
        "on_fail": {"kind": "next"} if on_fail is None and "on_fail" not in value else _target(on_fail, f"{where}.on_fail"),
    }


def branch_json(branch: dict) -> str:
    """serde's struct order (the dicts above are built in it), compact."""
    return json.dumps(branch, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------------------- create


def validate_branches(steps: list[dict], stages: list[list[int]], workspace_path: str | None) -> None:
    for stage_index, idxs in enumerate(stages):
        branched = [i for i in idxs if steps[i].get("branch") is not None]
        if len(branched) > 1:
            raise invalid(f"stage {stage_index}: only one step may define a branch")
        if not branched:
            continue
        step_index = branched[0]
        branch = steps[step_index]["branch"]
        if not trim(workspace_path or ""):
            raise invalid(f"step {step_index}: branch criteria run in the task workspace; set workspace_path")
        if not branch["criteria"]:
            raise invalid(f"step {step_index}: branch needs at least one criterion")
        for target in (branch["on_pass"], branch["on_fail"]):
            if target["kind"] == "stage" and target["index"] >= len(stages):
                raise invalid(
                    f"step {step_index}: branch targets stage {target['index']} but the task has {len(stages)} stage(s)"
                )


# ---------------------------------------------------------------------------- advance


def _evaluate(hub: Hub, subject: dict) -> dict:
    if _gate_evaluator is None:
        raise JobError(
            "branch criteria need Schedule's gate evaluator, which control installs when it serves"
            " (src.agents.seam_wiring) and which is not installed in this process; advance the task through a"
            " running control (POST /ca/tasks/advance on `python -m src.main serve`), or remove the step's `branch`",
            NOT_PORTED,
        )
    return _gate_evaluator(hub, subject)


def decide_next_stage(hub: Hub, task: dict, stages: list[list[int]]) -> tuple[str, object]:
    """What follows the completed stage: ``("activate", i)``, ``("complete", None)`` or ``("fail", reason)``."""
    current = max(task["step_index"], 0)

    def linear() -> tuple[str, object]:
        return ("complete", None) if current + 1 >= len(stages) else ("activate", current + 1)

    if current >= len(stages):
        return ("complete", None)
    found = next(((i, task["steps"][i]["branch"]) for i in stages[current] if task["steps"][i].get("branch") is not None), None)
    if found is None:
        return linear()
    step_index, branch = found
    workspace = trim(task["workspace_path"] or "")
    if not workspace:
        raise invalid(f"step {step_index}: branch criteria need a task workspace_path")
    attempt = task["attempts"].get(str(current), 1)
    subject = {
        "id": task["id"],
        "workspace": workspace,
        "attempt": attempt,
        "stage": current,
        "criteria": branch["criteria"],
        "combinator": branch["combinator"],
        "token_baseline": {},
        "agents": [task["steps"][i]["agent"] for i in stages[current]],
        "audit_operation": "task.branch_checked",
        "audit_key": "task_id",
    }
    result = _evaluate(hub, subject)
    summary = "; ".join(outcome["detail"] for outcome in result["outcomes"])
    if result["pending"]:
        raise invalid(
            f"step {step_index}: branch is awaiting human approval ({summary}); approve the os_tool proposal,"
            " then advance again"
        )
    target = branch["on_pass"] if result["passed"] else branch["on_fail"]
    kind = target["kind"]
    if kind == "next":
        decision = linear()
    elif kind == "done":
        decision = ("complete", None)
    elif kind == "fail":
        decision = ("fail", f"step {step_index}: branch routed to fail ({summary})")
    else:
        index = target["index"]
        if index >= len(stages):
            raise invalid(f"step {step_index}: branch targets stage {index} out of range")
        prior = task["attempts"].get(str(index))
        max_retries = max((task["steps"][i]["max_retries"] for i in stages[index]), default=0)
        if prior is not None and prior > max_retries:
            decision = (
                "fail",
                f"step {step_index}: branch back-edge to stage {index} exhausted max_retries ({max_retries});"
                f" attempts={prior}",
            )
        else:
            decision = ("activate", index)
    routed_to: object
    if decision[0] == "activate":
        routed_to = {"stage": decision[1]}
    elif decision[0] == "complete":
        routed_to = "done"
    else:
        routed_to = {"failed": decision[1]}
    body = {
        "task_id": task["id"],
        "from_stage": current,
        "step_index": step_index,
        "passed": result["passed"],
        "routed_to": routed_to,
    }
    try:
        record_audit_event(hub, workspace, workspace, "task.branch_routed", to_compact(body))
    except Exception:  # Rust ignores this write's result (`let _ =`)
        pass
    return decision
