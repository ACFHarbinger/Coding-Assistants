"""The typed JSON the CLI reads, as the Rust types ``serde_json::from_str`` fills.

``--steps``, ``--spec``, ``--gate-criteria`` and ``agent register-card`` print serde's message
(``missing field `description` at line 1 column 30``). The reader is ``src.agents.serde_json``;
this module only declares the Rust types. Each ``check_*`` returns the value in serde's object
form with defaults filled in, or raises ``SerdeError``.
"""

from __future__ import annotations

from src.agents.serde_json import (
    BOOL,
    STRING,
    U32,
    U64,
    USIZE,
    VALUE,
    ExtEnum,
    Field,
    Opt,
    Seq,
    SerdeError,
    Struct,
    Tagged,
    from_str,
)

__all__ = ["SerdeError", "check_agent_card", "check_gate_criteria", "check_guardrail_spec", "check_json",
           "check_steps"]

_STRINGS = Seq(STRING)


def _phrases(variant: str) -> Struct:
    return Struct(f"GuardrailSpec::{variant}", [Field("phrases", _STRINGS), Field("case_insensitive", BOOL, False)],
                  variant=True)


GUARDRAIL_SPEC = Tagged("GuardrailSpec", {
    "deny_phrases": _phrases("DenyPhrases"),
    "require_phrases": _phrases("RequirePhrases"),
    "max_chars": Struct("GuardrailSpec::MaxChars", [Field("max", USIZE)], variant=True),
    "no_secrets": None,
})

GATE_CHECK = ExtEnum("GateCheck", {
    "exit_code_zero": None,
    "at_most": Struct("GateCheck::AtMost", [Field("max", U64)], variant=True),
})

GATE_CRITERION = Tagged("GateCriterion", {
    "command": Struct("GateCriterion::Command",
                      [Field("program", STRING), Field("args", _STRINGS), Field("check", GATE_CHECK)], variant=True),
    "max_lines_per_file": Struct("GateCriterion::MaxLinesPerFile",
                                 [Field("max_lines", U64), Field("globs", _STRINGS)], variant=True),
    "min_tokens_written": Struct("GateCriterion::MinTokensWritten", [Field("min_tokens", U64)], variant=True),
})

GATE_COMBINATOR = ExtEnum("GateCombinator", {"all": None, "any": None})

BRANCH_TARGET = Tagged("BranchTarget", {
    "next": None,
    "stage": Struct("BranchTarget::Stage", [Field("index", U32)], variant=True),
    "done": None,
    "fail": None,
})

STEP_BRANCH = Struct("StepBranch", [
    Field("criteria", Seq(GATE_CRITERION)),
    Field("combinator", GATE_COMBINATOR, "all"),
    Field("on_pass", BRANCH_TARGET),
    Field("on_fail", BRANCH_TARGET, {"kind": "next"}),
])

_OPT_STRING = Opt(STRING)

WORKFLOW_STEP = Struct("WorkflowStep", [
    Field("agent", STRING),
    Field("role", _OPT_STRING, None),
    Field("instruction", STRING),
    Field("max_retries", U32, 0),
    Field("parallel_group", _OPT_STRING, None),
    Field("peer", _OPT_STRING, None),
    Field("branch", Opt(STEP_BRANCH), None),
    Field("sub_task_id", _OPT_STRING, None),
    Field("handoff_metadata", Opt(VALUE), None),
    Field("context_filter", _OPT_STRING, None),
])

AGENT_CARD = Struct("AgentCard", [
    Field("name", STRING),
    Field("description", STRING),
    Field("specializations", _STRINGS, []),
    Field("input_schema", Opt(VALUE), None),
    Field("output_format", _OPT_STRING, None),
])


def check_json(text: str) -> object:
    """``serde_json::Value``."""
    return from_str(text, VALUE)


def check_guardrail_spec(text: str) -> dict:
    return from_str(text, GUARDRAIL_SPEC)  # type: ignore[return-value]


def check_gate_criteria(text: str) -> list:
    """``Vec<GateCriterion>``."""
    return from_str(text, Seq(GATE_CRITERION))  # type: ignore[return-value]


def check_steps(text: str) -> list:
    """``Vec<WorkflowStep>``."""
    return from_str(text, Seq(WORKFLOW_STEP))  # type: ignore[return-value]


def check_agent_card(text: str) -> dict:
    return from_str(text, AGENT_CARD)  # type: ignore[return-value]
