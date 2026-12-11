"""``ca guardrail`` (``command/guardrail.rs``): a thin wrapper over ``store.guardrails``."""

from __future__ import annotations

from src.agents.cli.errors import CliError
from src.agents.cli.output import print_pretty, println
from src.agents.cli.serde_errors import SerdeError, check_guardrail_spec
from src.agents.settings.text import ascii_lower, rust_debug
from src.agents.store import guardrails
from src.agents.store.text import trim


def parse_stage(raw: str) -> str:
    """``GuardrailStage::parse``: trimmed, ASCII case folded."""
    stage = ascii_lower(trim(raw))
    if stage not in (guardrails.INPUT, guardrails.OUTPUT):
        raise CliError(f"--stage must be input or output, got {rust_debug(raw)}")
    return stage


def parse_mode(raw: str) -> str:
    mode = ascii_lower(trim(raw))
    if mode not in (guardrails.BLOCKING, guardrails.PARALLEL):
        raise CliError("--mode must be blocking or parallel")
    return mode


def run(hub, _home, action, io) -> None:
    name, m = action
    out = io.stdout
    if name == "list":
        print_pretty(out, [guardrails.rule_json(r) for r in guardrails.list_guardrails(hub, m.get("workspace"))])
    elif name == "add":
        stage = parse_stage(m.get("stage"))
        mode = parse_mode(m.get("mode"))
        try:
            check_guardrail_spec(m.get("spec"))
            spec = guardrails.parse_spec(m.get("spec"))
        except (SerdeError, guardrails.SpecError) as err:
            raise CliError("--spec is not a guardrail spec", str(err)) from None
        rule = guardrails.add_guardrail(hub, m.get("name"), m.get("workspace"), stage, mode, spec)
        print_pretty(out, guardrails.rule_json(rule))
    elif name == "enable":
        print_pretty(out, guardrails.rule_json(guardrails.set_guardrail_enabled(hub, m.get("id"), m.get("on"))))
    elif name == "remove":
        guardrails.remove_guardrail(hub, m.get("id"))
        println(out, f"removed {m.get('id')}")
    elif name == "check":
        stage = parse_stage(m.get("stage"))
        text = m.get("text")
        content = io.stdin.read() if text == "-" else text
        verdict = guardrails.run_rules(guardrails.effective_guardrails(hub, stage, m.get("workspace")), content)
        print_pretty(out, verdict)
        if verdict["trips"]:  # GuardrailVerdict::halted; the first trip is the one reported
            raise CliError(f"tripwire: {verdict['trips'][0]['detail']}")
