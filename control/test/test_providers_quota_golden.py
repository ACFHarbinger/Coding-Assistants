"""Quota parsers against ``fixtures/golden/parsers/quota_*.json``.

Each fixture is rebuilt whole from its stored inputs and our outputs, then compared byte for
byte with ``to_fixture_text``. ``fetched_at`` is blanked to ``<fetched_at>`` as the recorder
does; OpenCode windows carry ``resets_in_secs`` (computed with ``now = 0``). File-based cases
are written to a temp dir (with the recorded mtimes); nothing reads a real home.
"""

from __future__ import annotations

import copy
import os
import tempfile
import unittest
from pathlib import Path

from golden_support import fixture_text, load_fixture
from src.agents.providers.model import LocalUsage
from src.agents.providers.quota import (
    cursor, gemini, grok, hermes, kimi, kimi_usage, mistral, muse, opencode, qwen, vibe_usage,
)
from src.agents.providers import quotas
from src.agents.store.jsontext import to_fixture_text

NOW = 0


def blank_fetched_at(value: object) -> object:
    if isinstance(value, dict):
        return {k: ("<fetched_at>" if k == "fetched_at" else blank_fetched_at(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [blank_fetched_at(v) for v in value]
    return value


def local_json(local: LocalUsage | None) -> dict | None:
    return None if local is None else local.to_json()


def fold(accumulate, records: list) -> dict:  # noqa: ANN001
    total = LocalUsage()
    for record in records:
        accumulate(total, record)
    return total.to_json()


def in_tree(case_input: dict, read) -> object:  # noqa: ANN001
    """Write ``files`` under a temp root (with mtimes) and call ``read(root / path)``."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for item in case_input["files"]:
            path = root / item["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(item["content"], encoding="utf-8")
            if "mtime" in item:
                os.utime(path, (item["mtime"], item["mtime"]))
        return read(root / case_input["path"])


def opencode_window(window: dict | None) -> dict | None:
    if window is None:
        return None
    out = dict(window)
    out["resets_in_secs"] = out.pop("resets_at")
    return out


def budget_json(budget: object) -> dict:
    return {"windows": budget.windows, "balance": budget.balance,  # type: ignore[attr-defined]
            "balance_info": budget.balance_info, "detail": budget.detail}  # type: ignore[attr-defined]


def kimi_managed(payload: object) -> dict:
    try:
        return {"ok": budget_json(kimi.parse_managed_usage_payload(payload))}
    except kimi.KimiError as err:
        return {"err": str(err)}


def kimi_compose(case_input: dict) -> dict:
    local = case_input["local_usage"]
    local = LocalUsage.from_json(local) if local is not None else None
    if case_input["managed_payload"] is not None:
        try:
            budget, err = kimi.parse_managed_usage_payload(case_input["managed_payload"]), None
        except kimi.KimiError as error:
            budget, err = None, str(error)
    else:
        budget, err = None, case_input["managed_err"]
    return quotas.compose_kimi_quota(budget, err, local, NOW)


def booster(raw: object) -> dict | None:
    found = kimi.parse_booster_wallet(raw)
    return None if found is None else {"balance": found[0], "balance_info": found[1]}


def kimi_config(raw: str) -> dict:
    cfg = kimi.parse_kimi_config_toml(raw)
    return {"base_url": cfg.base_url, "oauth_key": cfg.oauth_key, "oauth_host": cfg.oauth_host,
            "api_key": cfg.api_key}


def cursor_period(period: object) -> dict:
    return {
        "check_usage_schema": cursor.check_usage_schema(period),
        "windows_from_period_usage": cursor.windows_from_period_usage(period),
        "balance_info_from_period_usage": cursor.balance_info_from_period_usage(period),
        "cursor_quota_from_period": cursor.cursor_quota_from_period(period, NOW),
    }


def cursor_auth(case_input: dict) -> dict:
    details = cursor.cursor_auth_details_from(case_input["vault_token"], case_input["file_content"],
                                              case_input["now_epoch"])
    return {"token_present": details.token_present, "auth_expires_at": details.auth_expires_at,
            "is_expired": details.is_expired, "file_present": details.file_present,
            "detail_installed": details.detail(True), "detail_not_installed": details.detail(False)}


def vibe_facts(raw: str | None) -> dict:
    facts = vibe_usage.vibe_whoami_facts_from_bytes(raw.encode() if raw is not None else None)
    return {"authenticated": facts.authenticated, "cache_present": facts.cache_present,
            "plan_name": facts.plan_name, "plan_type": facts.plan_type,
            "detail_installed": facts.detail(True), "detail_not_installed": facts.detail(False)}


def from_local(make):  # noqa: ANN001, ANN201
    return lambda local: make(LocalUsage.from_json(local) if local is not None else None, NOW)


# (fixture, case name) -> function of one sub-case input
SUBCASES = {
    ("quota_cursor.json", "period_usage"): cursor_period,
    ("quota_cursor.json", "token_from_auth_file"): cursor.token_from_auth_file,
    ("quota_cursor.json", "parse_jwt_expiry"): cursor.parse_jwt_expiry,
    ("quota_cursor.json", "parse_expiry_value"): cursor.parse_expiry_value,
    ("quota_cursor.json", "cursor_auth_details_from"): cursor_auth,
    ("quota_grok.json", "grok_token_from_auth"): grok.grok_token_from_auth,
    ("quota_grok.json", "grok_windows_from_value"): grok.grok_windows_from_value,
    ("quota_hermes.json", "accumulate"): lambda i: fold(hermes.accumulate, i["records"]),
    ("quota_hermes.json", "local_usage_from"):
        lambda i: local_json(in_tree(i, hermes.local_usage_from)),
    ("quota_hermes.json", "hermes_quota_from_local"): from_local(hermes.hermes_quota_from_local),
    ("quota_kimi.json", "parse_managed_usage_payload"): kimi_managed,
    ("quota_kimi.json", "parse_booster_wallet"): booster,
    ("quota_kimi.json", "parse_kimi_config_toml"): kimi_config,
    ("quota_kimi.json", "resolve_token_storage_name"): kimi.resolve_token_storage_name,
    ("quota_kimi.json", "compose_kimi_quota"): kimi_compose,
    ("quota_kimi_usage.json", "accumulate_line"): lambda i: fold(kimi_usage.accumulate_line, i["records"]),
    ("quota_kimi_usage.json", "local_usage_from"):
        lambda i: local_json(in_tree(i, kimi_usage.local_usage_from)),
    ("quota_vibe_usage.json", "accumulate"): lambda i: fold(vibe_usage.accumulate, i["records"]),
    ("quota_vibe_usage.json", "local_usage_from"):
        lambda i: local_json(in_tree(i, vibe_usage.local_usage_from)),
    ("quota_vibe_usage.json", "vibe_whoami_facts_from_bytes"): vibe_facts,
    ("quota_qwen.json", "accumulate"): lambda i: fold(qwen.accumulate, i["records"]),
    ("quota_qwen.json", "local_usage_from"): lambda i: local_json(in_tree(i, qwen.local_usage_from)),
    ("quota_qwen.json", "qwen_quota_from_local"): from_local(qwen.qwen_quota_from_local),
    ("quota_muse.json", "muse_api_creds_from"):
        lambda raw: list(found) if (found := muse.muse_api_creds_from(raw)) is not None else None,
    ("quota_muse.json", "subscription_from_stream"): muse.subscription_from_stream,
    ("quota_muse.json", "muse_quota_from_subscription"):
        lambda sub: muse.muse_quota_from_subscription(sub, NOW),
    ("quota_opencode.json", "parse_usage_line"):
        lambda line: opencode_window(opencode.parse_usage_line(line, NOW)),
    ("quota_opencode.json", "windows_from_report"):
        lambda text: [opencode_window(w) for w in opencode.windows_from_report(text, NOW)],
}


def mistral_limit(text: str) -> tuple[str, object]:
    if text == "Uncapped":
        return (mistral.UNCAPPED, None)
    if text.startswith("Capped(") and text.endswith(")"):
        return (mistral.CAPPED, float(text[len("Capped("):-1]))
    if text.startswith('Failed("') and text.endswith('")'):
        return (mistral.FAILED, text[len('Failed("'):-2])
    raise AssertionError(f"unknown limit {text}")


def mistral_case(case: dict) -> object:
    case_input = case["input"]
    if "admin_err" in case_input:
        local = case_input["local_usage"]
        return quotas.compose_mistral_quota(None, case_input["admin_err"],
                                            LocalUsage.from_json(local) if local is not None else None, NOW)
    summary = mistral.summarize_usage(case_input["usage_body"])
    budgets = []
    if summary is not None:
        for limit in case_input["limits"]:
            budget = mistral.budget_from_summary(summary, mistral_limit(limit["value"]))
            budgets.append({"limit": limit["name"],
                            "quota": quotas.compose_mistral_quota(budget, None, None, NOW)})
    return {"summary_present": bool(budgets), "budgets": budgets}


# fixtures whose cases are flat: one function of the whole case
FLAT = {
    "quota_gemini.json": lambda case: gemini.parse_usage_line(case["input"]),
    "quota_mistral.json": mistral_case,
}


def rebuild(name: str) -> object:
    doc = copy.deepcopy(load_fixture("parsers", name))
    for case in doc["cases"]:
        if name in FLAT:
            case["output"] = FLAT[name](case)
            continue
        fn = SUBCASES[(name, case["name"])]
        for sub in case["output"]:
            sub["output"] = fn(sub["input"])
    return blank_fetched_at(doc)


FIXTURES = sorted({name for name, _ in SUBCASES} | set(FLAT))


class QuotaGoldenTest(unittest.TestCase):
    def test_every_quota_fixture_is_covered(self) -> None:
        from golden_support import GOLDEN_ROOT

        on_disk = sorted(p.name for p in (GOLDEN_ROOT / "parsers").glob("quota_*.json"))
        self.assertEqual(on_disk, FIXTURES)

    def test_fixtures_byte_for_byte(self) -> None:
        for name in FIXTURES:
            with self.subTest(fixture=name):
                self.assertEqual(to_fixture_text(rebuild(name)), fixture_text("parsers", name))


if __name__ == "__main__":
    unittest.main()
