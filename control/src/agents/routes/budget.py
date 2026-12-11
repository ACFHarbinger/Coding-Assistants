"""Agent budget routes, ``/ca/budget`` (plan §5 row "workflow tasks, budgets, metrics").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_get_budget`` | ``GET /ca/budget?agent=`` | ANY |
| ``hub_set_agent_budget`` | ``POST /ca/budget`` ``{agent, limit}`` | OVERSEER |
| ``hub_record_budget_usage`` | ``POST /ca/budget/usage`` ``{agent, amount}`` | ANY |
| ``hub_consume_budget`` | ``POST /ca/budget/consume`` ``{agent, amount}`` | ANY |
| ``hub_resume_agent`` | ``POST /ca/budget/resume`` ``{agent}`` | OVERSEER |
| ``hub_pause_for_budget`` | ``POST /ca/budget/pause`` ``{args: {agent, task, objective, completed, missing, delegate_to}}`` | ANY |
| ``hub_gate_provider_call`` | ``POST /ca/budget/gate`` ``{args: {agent, amount, task, work_session_id, attribution, objective, completed, missing, delegate_to}}`` | ANY |
| ``hub_record_shutdown`` | ``POST /ca/budget/shutdown`` ``{args: {agent, task, objective, reason, delegate_to}}`` | ANY |

Setting a limit and lifting a pause are owner actions (Rust: "not something an agent should
call on itself"), so they need the overseer. ``hub_get_budget`` answers ``null`` for an agent
with no budget. ``amount`` defaults to 1 unit in the gate.
"""

from __future__ import annotations

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes._body import body_of, number_arg, object_arg, opt_text_arg, text_arg, with_hub
from src.agents.store import budgets, slice_stamp
from src.shared.errors import JobError
from src.shared.request import Request


def hub_get_budget(request: Request) -> dict | None:
    agent = request.query.get("agent")
    if not agent:
        raise JobError("agent is required")
    return with_hub(lambda hub: budgets.get_budget(hub, agent[0]))


def hub_set_agent_budget(request: Request) -> dict:
    body = body_of(request)
    agent, limit = text_arg(body, "agent"), number_arg(body, "limit")
    return with_hub(lambda hub: budgets.set_agent_budget(hub, agent, limit))


def hub_record_budget_usage(request: Request) -> dict:
    body = body_of(request)
    agent, amount = text_arg(body, "agent"), number_arg(body, "amount")
    return with_hub(lambda hub: budgets.record_budget_usage(hub, agent, amount))


def hub_consume_budget(request: Request) -> dict:
    body = body_of(request)
    agent, amount = text_arg(body, "agent"), number_arg(body, "amount")
    return with_hub(lambda hub: budgets.try_consume_budget(hub, agent, amount))


def hub_resume_agent(request: Request) -> dict:
    agent = text_arg(body_of(request), "agent")
    return with_hub(lambda hub: budgets.resume_agent(hub, agent))


def hub_pause_for_budget(request: Request) -> dict:
    args = object_arg(body_of(request), "args")
    fields = {
        "agent": text_arg(args, "agent", "args."),
        "task": opt_text_arg(args, "task", "args."),
        "objective": text_arg(args, "objective", "args."),
        "completed": text_arg(args, "completed", "args."),
        "missing": text_arg(args, "missing", "args."),
        "delegate_to": opt_text_arg(args, "delegate_to", "args."),
    }
    return with_hub(lambda hub: budgets.pause_for_budget(
        hub, fields["agent"], fields["task"], fields["objective"], fields["completed"], fields["missing"],
        fields["delegate_to"],
    ))


def hub_gate_provider_call(request: Request) -> dict:
    args = object_arg(body_of(request), "args")
    agent = text_arg(args, "agent", "args.")
    amount = number_arg(args, "amount", "args.", optional=True)
    task = opt_text_arg(args, "task", "args.")
    session = opt_text_arg(args, "work_session_id", "args.")
    attribution = opt_text_arg(args, "attribution", "args.")
    objective = text_arg(args, "objective", "args.")
    completed = text_arg(args, "completed", "args.")
    missing = text_arg(args, "missing", "args.")
    delegate_to = opt_text_arg(args, "delegate_to", "args.")
    stamp = slice_stamp.registered(task, session, agent)
    if attribution is not None:
        stamp["attribution"] = slice_stamp.parse_attribution(attribution)
    units = budgets.DEFAULT_PROVIDER_CALL_UNITS if amount is None else amount
    return with_hub(lambda hub: budgets.gate_provider_call(
        hub, agent, units, stamp, objective, completed, missing, delegate_to
    ))


def hub_record_shutdown(request: Request) -> dict:
    args = object_arg(body_of(request), "args")
    agent = text_arg(args, "agent", "args.")
    task = opt_text_arg(args, "task", "args.")
    objective = text_arg(args, "objective", "args.")
    reason = text_arg(args, "reason", "args.")
    delegate_to = opt_text_arg(args, "delegate_to", "args.")
    return with_hub(lambda hub: budgets.record_shutdown(hub, agent, task, objective, reason, delegate_to))


ROUTES = (
    Route("GET", "/ca/budget", ANY, hub_get_budget),
    Route("POST", "/ca/budget", OVERSEER, hub_set_agent_budget),
    Route("POST", "/ca/budget/usage", ANY, hub_record_budget_usage),
    Route("POST", "/ca/budget/consume", ANY, hub_consume_budget),
    Route("POST", "/ca/budget/resume", OVERSEER, hub_resume_agent),
    Route("POST", "/ca/budget/pause", ANY, hub_pause_for_budget),
    Route("POST", "/ca/budget/gate", ANY, hub_gate_provider_call),
    Route("POST", "/ca/budget/shutdown", ANY, hub_record_shutdown),
)
