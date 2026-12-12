"""Provider quota composition (``commands/quota/quotas.rs``).

``all_quotas`` is ``hub_get_provider_quotas``; ``refresh_quota`` is
``hub_refresh_provider_quota`` (one probe plus a best-effort ``quota.snapshot`` audit row).
Mistral and Kimi each merge a remote budget half with a local-usage half; neither half can
fail the other.
"""

from __future__ import annotations

from src.agents.providers.deps import Deps
from src.agents.providers.model import LocalUsage, quota, unavailable_quota
from src.agents.providers.quota import (
    claude, codex, cursor, deepseek, gemini, grok, hermes, kimi, kimi_usage, mistral, muse,
    opencode, qwen, vibe_usage,
)


def llamacpp_quota(now: int) -> dict:
    return unavailable_quota("llamacpp", "local", "Local Llama.cpp",
                             "Local llama.cpp server offline or unmetered local execution", now)


def ollama_quota(now: int) -> dict:
    return unavailable_quota("ollama", "local", "Local Ollama",
                             "Local Ollama server offline or unmetered local execution", now)


def _compose(agent_id: str, title: str, budget: object, err: str | None, local: LocalUsage | None,
             now: int, err_tail: str, local_lead: str) -> dict:
    if err is None:
        return quota(agent_id, agent_id, title, "ok", budget.detail, budget.windows, now,  # type: ignore[attr-defined]
                     budget.balance, budget.balance_info, local)  # type: ignore[attr-defined]
    if local is None:
        return unavailable_quota(agent_id, agent_id, title, f"{err} {err_tail}", now)
    return quota(agent_id, agent_id, title, "ok", f"{local_lead} {err}", [], now, local_usage=local)


def compose_mistral_quota(admin: mistral.MistralAdminBudget | None, admin_err: str | None,
                          local: LocalUsage | None, now: int) -> dict:
    """``admin`` is the budget, or ``None`` with ``admin_err`` the reason it is missing."""
    return _compose("mistral", "Mistral Vibe", admin, admin_err, local, now,
                    "No Mistral Vibe sessions recorded yet either; run `vibe` once "
                    "(or `vibe --setup` if unauthenticated)",
                    "Locally recorded Vibe session usage.")


def compose_kimi_quota(managed: kimi.KimiManagedBudget | None, managed_err: str | None,
                       local: LocalUsage | None, now: int) -> dict:
    return _compose("kimi", "Kimi", managed, managed_err, local, now,
                    "No Kimi Code sessions recorded yet either; run `kimi` once "
                    "(or `kimi login` if unauthenticated).",
                    "Locally recorded Kimi session usage.")


def mistral_quota(deps: Deps) -> dict:
    try:
        budget, err = mistral.mistral_admin_budget(deps), None
    except mistral.MistralError as error:
        budget, err = None, str(error)
    return compose_mistral_quota(budget, err, vibe_usage.local_usage(deps), deps.now())


def kimi_quota(deps: Deps) -> dict:
    try:
        budget, err = kimi.kimi_managed_budget(deps), None
    except kimi.KimiError as error:
        budget, err = None, str(error)
    return compose_kimi_quota(budget, err, kimi_usage.local_usage(deps), deps.now())


def all_quotas(deps: Deps) -> list[dict]:
    """``hub_get_provider_quotas``, in the Rust order."""
    metered = deps.allow_metered()
    return [
        claude.claude_quota(deps),
        grok.grok_quota(deps),
        codex.codex_quota(deps),
        cursor.cursor_quota(deps),
        gemini.gemini_quota(deps, metered),
        opencode.opencode_quota(deps, metered),
        deepseek.deepseek_quota(deps),
        muse.muse_quota(deps, metered),
        mistral_quota(deps),
        qwen.qwen_quota(deps),
        kimi_quota(deps),
        hermes.hermes_quota(deps),
        llamacpp_quota(deps.now()),
        ollama_quota(deps.now()),
    ]


def probe_agent_quota(deps: Deps, agent_id: str) -> dict:
    """One provider by agent id (aliases as in Rust); unknown ids stay ``unavailable``."""
    metered = deps.allow_metered()
    probes = {
        "claude": lambda: claude.claude_quota(deps),
        "grok": lambda: grok.grok_quota(deps),
        "chat": lambda: codex.codex_quota(deps),
        "codex": lambda: codex.codex_quota(deps),
        "cursor": lambda: cursor.cursor_quota(deps),
        "gemini": lambda: gemini.gemini_quota(deps, metered),
        "opencode": lambda: opencode.opencode_quota(deps, metered),
        "deepseek": lambda: deepseek.deepseek_quota(deps),
        "muse": lambda: muse.muse_quota(deps, metered),
        "mistral": lambda: mistral_quota(deps),
        "vibe": lambda: mistral_quota(deps),
        "qwen": lambda: qwen.qwen_quota(deps),
        "kimi": lambda: kimi_quota(deps),
        "hermes": lambda: hermes.hermes_quota(deps),
        "hermes-agent": lambda: hermes.hermes_quota(deps),
        "llamacpp": lambda: llamacpp_quota(deps.now()),
        "ollama": lambda: ollama_quota(deps.now()),
    }
    probe = probes.get(agent_id)
    if probe is None:
        return unavailable_quota(agent_id, "unknown", agent_id, "Unknown provider agent id", deps.now())
    return probe()


def snapshot_of(quota_json: dict) -> dict:
    """The ``QuotaSnapshot`` a refresh records: balance total, first window's percent and label."""
    info = quota_json.get("balance_info")
    first = quota_json["windows"][0] if quota_json["windows"] else None
    return {
        "provider": quota_json["provider"],
        "balance": info["total"] if info is not None else None,
        "used_percent": first["used_percent"] if first is not None else None,
        "window_label": first["label"] if first is not None else None,
    }


def record_snapshot_best_effort(quota_json: dict, data_dir=None) -> None:  # noqa: ANN001
    """A snapshot failure never blocks the refresh."""
    from src.agents.providers import usage_store
    from src.agents.store import open_hub

    try:
        with open_hub(data_dir) as hub:
            usage_store.record_quota_snapshot(hub, **snapshot_of(quota_json))
    except Exception:  # noqa: BLE001  (Rust drops every error here)
        return


def refresh_quota(deps: Deps, agent_id: str, data_dir=None) -> dict:  # noqa: ANN001
    """``hub_refresh_provider_quota``. The snapshot row goes to ``data_dir``, else
    ``deps.data_root()``."""
    result = probe_agent_quota(deps, agent_id)
    record_snapshot_best_effort(result, data_dir if data_dir is not None else deps.data_root())
    return result
