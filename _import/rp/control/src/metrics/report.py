"""Weekly report assembled from the live dashboard telemetry store and ledger.

Numbers come only from those functions. An empty data directory stays at zero.
The ledger is not a Steamworks report and telemetry is local JSONL.
"""

from __future__ import annotations

from src.dashboard.overseer.economy import summary
from src.dashboard.overseer.stats import current_report

_DISCLAIMER = (
    "The ledger is local and is not a Steamworks report. "
    "Telemetry is local JSONL. Nothing here is invented revenue."
)


def _rate_text(value: float | None) -> str:
    if value is None:
        return "none"
    return f"{value:.4f}"


def weekly_report() -> dict:
    telemetry = current_report()
    ledger = summary()
    rows = ledger.get("entries")
    entry_count = len(rows) if isinstance(rows, list) else 0
    view = {
        "runs": int(telemetry.get("runs") or 0),
        "wins": int(telemetry.get("wins") or 0),
        "losses": int(telemetry.get("losses") or 0),
        "win_rate": telemetry.get("win_rate"),
        "events": int(telemetry.get("events") or 0),
        "source": str(telemetry.get("source") or "none"),
    }
    money = {
        "gross_cents": int(ledger.get("gross_cents") or 0),
        "cost_cents": int(ledger.get("cost_cents") or 0),
        "net_cents": int(ledger.get("net_cents") or 0),
        "entries": entry_count,
    }
    markdown = "\n".join(
        [
            "## Telemetry",
            "",
            f"- runs: {view['runs']}",
            f"- wins: {view['wins']}",
            f"- losses: {view['losses']}",
            f"- win_rate: {_rate_text(view['win_rate'])}",
            f"- events: {view['events']}",
            f"- source: {view['source']}",
            "",
            "## Ledger",
            "",
            f"- gross_cents: {money['gross_cents']}",
            f"- cost_cents: {money['cost_cents']}",
            f"- net_cents: {money['net_cents']}",
            f"- entries: {money['entries']}",
            "",
        ]
    )
    return {
        "telemetry": view,
        "ledger": money,
        "markdown": markdown,
        "disclaimer": _DISCLAIMER,
    }
