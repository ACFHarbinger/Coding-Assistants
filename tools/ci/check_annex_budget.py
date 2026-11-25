"""Check that one profile can buy the entire Annex after 60 wins and 140 losses."""

import argparse
import json
import sys
from graphlib import TopologicalSorter
from pathlib import Path


def check_budget(hub: Path) -> str:
    payouts = json.loads((hub / "payouts.json").read_text())
    wings = json.loads((hub / "annex_wings.json").read_text())["wings"]
    win_scrip = payouts["scrip_win"]
    loss_scrip = win_scrip * payouts["scrip_loss_pct"] // 100
    scrip = 60 * win_scrip + 140 * loss_scrip
    seals = 60 * payouts["seals_win"]

    # Boss victories are external milestones. All room prerequisites must be
    # earned on this profile, including earlier levels in the same wing.
    order = TopologicalSorter()
    prices = {}
    for wing in wings:
        prerequisite = wing["unlock_prereq"]
        for level in sorted(wing["levels"], key=lambda row: row["level"]):
            key = level["profile_unlock_key"]
            if key in prices:
                raise ValueError(f"duplicate unlock {key}")
            prices[key] = level["cost_points"], level["cost_wins"]
            if prerequisite and not prerequisite.startswith("boss_cleared:"):
                order.add(key, prerequisite)
            else:
                order.add(key)
            prerequisite = key

    for key in order.static_order():
        if key not in prices:
            raise ValueError(f"unknown room prerequisite {key}")
        points, wins = prices[key]
        scrip -= points
        seals -= wins
        if scrip < 0 or seals < 0:
            raise ValueError(
                f"cannot buy all levels: budget exhausted at {key} "
                f"(Scrip short by {max(0, -scrip)}, Seals short by {max(0, -seals)})"
            )
    return f"{len(prices)} levels affordable; {scrip} Scrip and {seals} Seals left"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hub", type=Path)
    try:
        print(check_budget(parser.parse_args().hub))
    except ValueError as error:
        sys.exit(str(error))
