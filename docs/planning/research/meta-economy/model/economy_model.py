#!/usr/bin/env python3
"""Meta-economy sketch model for Rogue Play (stdlib only).

EVERY NUMBER HERE IS AN ASSUMPTION chosen to make shapes comparable.
Nothing is measured, nothing is a design decision. See README.md.

Run:  python3 economy_model.py            (prints markdown tables)
      python3 economy_model.py --players 4000 --seed 7
"""
import argparse
import random
import statistics

# ---------------------------------------------------------------- players
# ASSUMPTION: runs per hour and base win rate (no meta power) by skill tier.
TIERS = {
    "casual":  {"runs_per_hour": 1.0, "base_win": 0.08},
    "average": {"runs_per_hour": 1.4, "base_win": 0.25},
    "strong":  {"runs_per_hour": 1.8, "base_win": 0.55},
}
MAX_RUNS = 3000      # give up after this many runs ("not reached")
WIN_CAP = 0.95
COST_SCALE = 0.4   # ASSUMPTION: global sink-cost multiplier (tuning knob)

# ---------------------------------------------------------------- shapes
# payout = {currency: (win, loss)}  (mean per run; loss is noisy 0.5x..1.5x)
# rare = {currency: (win_amount, p_loss_gets_1)}  discrete drops
# sink = (name, {currency: cost}, power_points, min_wins, key_tag or None)
# power_points = absolute win-rate gain (ASSUMPTION), 0 for options.

TENDRILS = {
    "label": "Tendrils+",
    "note": "one currency, lighthouse base, mixed power and options",
    "payout": {"light": (100, 35)},
    "rare": {},
    "sinks": [
        ("Lamp room (cosmetic hub)",        {"light": 100},  0.00, 0, None),
        ("Keeper cabin: 2nd character",     {"light": 350},  0.00, 0, "char2"),
        ("Stores I (+start HP)",            {"light": 300},  0.02, 0, None),
        ("Archive I (card pool +8)",        {"light": 400},  0.00, 0, None),
        ("Forge I (upgrade option)",        {"light": 500},  0.02, 0, None),
        ("Pair hall (relationship combos)", {"light": 600},  0.00, 0, "pair"),
        ("Stores II",                       {"light": 600},  0.02, 0, None),
        ("Archive II (card pool +8)",       {"light": 700},  0.00, 0, None),
        ("Gallery (potions, relics)",       {"light": 800},  0.01, 0, None),
        ("Forge II",                        {"light": 900},  0.02, 0, None),
        ("Beacon I (ascension 1-3)",        {"light": 900},  0.00, 3, "asc"),
        ("Stores III",                      {"light": 1000}, 0.02, 0, None),
        ("Archive III (card pool +8)",      {"light": 1100}, 0.00, 0, None),
        ("Beacon II (ascension 4-6)",       {"light": 1200}, 0.00, 8, None),
        ("Top lantern (3rd character)",     {"light": 1400}, 0.00, 5, "char3"),
    ],
}

HAMLET = {
    "label": "Hamlet",
    "note": "three currencies, building tiers, NPC recruitment",
    "payout": {"marks": (90, 30), "favor": (3, 1)},
    "rare": {"crests": (3, 0.25)},     # win: 3 crests; loss: 1 with p=0.25
    "sinks": [
        ("Tavern I",                         {"marks": 120},                0.00, 0, None),
        ("Recruit: 2nd character",           {"marks": 250, "favor": 6},    0.00, 0, "char2"),
        ("Smithy I",                         {"marks": 300},                0.02, 0, None),
        ("Library I (card pool +8)",         {"marks": 350},                0.00, 0, None),
        ("Chapel I",                         {"marks": 400, "favor": 4},    0.02, 0, None),
        ("Recruit: pair-quest NPC",          {"marks": 400, "favor": 10},   0.00, 0, "pair"),
        ("Smithy II",                        {"marks": 500, "crests": 4},   0.03, 0, None),
        ("Library II (card pool +8)",        {"marks": 550, "favor": 6},    0.00, 0, None),
        ("Tavern II (potions, relics)",      {"marks": 600, "crests": 4},   0.01, 0, None),
        ("Chapel II",                        {"marks": 700, "crests": 6},   0.03, 0, None),
        ("Watchtower (ascension 1-3)",       {"marks": 700, "crests": 6},   0.00, 3, "asc"),
        ("Smithy III",                       {"marks": 800, "crests": 8},   0.03, 0, None),
        ("Library III (card pool +8)",       {"marks": 850, "favor": 8},    0.00, 0, None),
        ("Watchtower II (ascension 4-6)",    {"marks": 900, "crests": 8},   0.00, 8, None),
        ("Recruit: 3rd character",           {"marks": 1000, "favor": 20},  0.00, 5, "char3"),
    ],
}

OPTIONS = {
    "label": "Options-only",
    "note": "StS-like: points buy unlocks, no power; ascension is win-gated",
    "payout": {"pts": (60, 30)},       # ASSUMPTION: flatter win/loss ratio
    "rare": {},
    "sinks": [
        ("Cards batch 1",                    {"pts": 100},  0.0, 0, None),
        ("2nd character",                    {"pts": 250},  0.0, 0, "char2"),
        ("Relics batch 1",                   {"pts": 250},  0.0, 0, None),
        ("Cards batch 2",                    {"pts": 300},  0.0, 0, None),
        ("Pair combos",                      {"pts": 350},  0.0, 0, "pair"),
        ("Relics batch 2",                   {"pts": 400},  0.0, 0, None),
        ("Cards batch 3",                    {"pts": 450},  0.0, 0, None),
        ("Events and potions",               {"pts": 500},  0.0, 0, None),
        ("Ascension 1-3",                    {"pts": 500},  0.0, 3, "asc"),
        ("Cards batch 4",                    {"pts": 600},  0.0, 0, None),
        ("Relics batch 3",                   {"pts": 600},  0.0, 0, None),
        ("Ascension 4-6",                    {"pts": 600},  0.0, 8, None),
        ("3rd character",                    {"pts": 700},  0.0, 5, "char3"),
    ],
}

SHAPES = [TENDRILS, HAMLET, OPTIONS]
KEYS = ["char2", "pair", "asc", "char3"]
KEY_LABEL = {"char2": "2nd character", "pair": "pair combos",
             "asc": "ascension 1-3", "char3": "3rd character"}


def run_income(shape, won, rng):
    inc = {}
    for cur, (w, l) in shape["payout"].items():
        base = w if won else l
        inc[cur] = base * (1.0 if won else rng.uniform(0.5, 1.5))
    for cur, (w, p) in shape["rare"].items():
        inc[cur] = w if won else (1 if rng.random() < p else 0)
    return inc


def simulate(shape, tier, rng, forced=None):
    """One player. forced = True (all wins) / False (all losses) / None."""
    wallet = {c: 0.0 for c in list(shape["payout"]) + list(shape["rare"])}
    idx, power, wins = 0, 0.0, 0
    got = {}
    sinks = shape["sinks"]
    for run in range(1, MAX_RUNS + 1):
        wr = min(WIN_CAP, TIERS[tier]["base_win"] + power)
        won = forced if forced is not None else (rng.random() < wr)
        wins += won
        if forced is not None:
            # deterministic path: mean payouts, no noise
            for cur, (w, l) in shape["payout"].items():
                wallet[cur] += w if won else l
            for cur, (w, p) in shape["rare"].items():
                wallet[cur] += w if won else p
        else:
            for cur, amt in run_income(shape, won, rng).items():
                wallet[cur] += amt
        # strict queue: buy next item whenever affordable and win-gate met
        while idx < len(sinks):
            name, cost, pw, minw, key = sinks[idx]
            if wins < minw or any(wallet[c] < v * COST_SCALE for c, v in cost.items()):
                break
            for c, v in cost.items():
                wallet[c] -= v * COST_SCALE
            power += pw
            if key:
                got[key] = run
            idx += 1
        if idx == len(sinks):
            got["full"] = run
            break
    got["wins"] = wins
    got["final_wr"] = min(WIN_CAP, TIERS[tier]["base_win"] + power)
    return got


def pct(vals, q):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(q * len(vals)))]


def fmt(runs_list, n, rph):
    """median runs / hours and share not reached."""
    ok = [r for r in runs_list if r is not None]
    miss = 1 - len(ok) / n
    if not ok or miss > 0.5:
        return f"not reached ({miss:.0%} never)"
    m = statistics.median(ok)
    s = f"{m:.0f} / {m / rph:.0f}h"
    if miss > 0:
        s += f" ({miss:.0%} never)"
    return s


def main():
    global COST_SCALE
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--cost-scale", type=float, default=COST_SCALE)
    a = ap.parse_args()
    COST_SCALE = a.cost_scale

    print("## Table A: median runs / median hours to unlock (Monte Carlo)\n")
    print(f"{a.players} simulated players per cell, seed {a.seed}, cost scale {COST_SCALE}. "
          "Cell = runs / hours. All inputs are assumptions.\n")
    cols = KEYS + ["full"]
    for shape in SHAPES:
        print(f"### {shape['label']} ({shape['note']})\n")
        print("| Tier | " + " | ".join(KEY_LABEL.get(k, "full unlock") for k in cols)
              + " | final win rate |")
        print("|---|" + "---|" * (len(cols) + 1))
        for tier, t in TIERS.items():
            rng = random.Random(f"{a.seed}-{shape['label']}-{tier}")
            res = [simulate(shape, tier, rng) for _ in range(a.players)]
            row = [fmt([r.get(k) for r in res], a.players, t["runs_per_hour"])
                   for k in cols]
            fw = statistics.mean(r["final_wr"] for r in res)
            print(f"| {tier} | " + " | ".join(row) + f" | {fw:.0%} |")
        print()

    print("## Table B: full-unlock spread, p10 / median / p90 hours\n")
    print("| Shape | Tier | p10 | median | p90 |\n|---|---|---|---|---|")
    for shape in SHAPES:
        for tier, t in TIERS.items():
            rng = random.Random(f"B-{a.seed}-{shape['label']}-{tier}")
            res = [simulate(shape, tier, rng).get("full") for _ in range(a.players)]
            ok = [r for r in res if r is not None]
            if len(ok) < 0.5 * a.players:
                print(f"| {shape['label']} | {tier} | - | not reached | - |")
                continue
            h = [r / t["runs_per_hour"] for r in ok]
            print(f"| {shape['label']} | {tier} | {pct(h,.1):.0f}h | "
                  f"{statistics.median(h):.0f}h | {pct(h,.9):.0f}h |")
    print()

    print("## Table C: deterministic paths (every run won / every run lost)\n")
    print("Mean payouts, no noise, no power feedback on income. "
          "Runs to full unlock and hours at each tier's runs/hour.\n")
    print("| Shape | Path | Runs to char2 | Runs to full | casual h | average h | strong h |")
    print("|---|---|---|---|---|---|---|")
    for shape in SHAPES:
        for path, forced in (("all wins", True), ("all losses", False)):
            r = simulate(shape, "average", random.Random(0), forced=forced)
            full = r.get("full")
            if full is None:
                print(f"| {shape['label']} | {path} | {r.get('char2','-')} | "
                      f"not reached (win-gated) | - | - | - |")
                continue
            hs = [f"{full / t['runs_per_hour']:.0f}h" for t in TIERS.values()]
            print(f"| {shape['label']} | {path} | {r.get('char2','-')} | {full} | "
                  + " | ".join(hs) + " |")
    print()

    print("## Table D: sensitivity, average tier, median hours to full unlock\n")
    print("Loss payout as a share of win payout (win payout held fixed); "
          "Tendrils+ and Options-only shown.\n")
    print("| Loss/win payout ratio | Tendrils+ | Options-only |\n|---|---|---|")
    for ratio in (0.10, 0.35, 0.60, 1.00):
        cells = []
        for base in (TENDRILS, OPTIONS):
            cur = list(base["payout"])[0]
            w, _ = base["payout"][cur]
            shp = dict(base)
            shp["payout"] = {cur: (w, w * ratio)}
            rng = random.Random(f"D-{a.seed}-{ratio}-{base['label']}")
            res = [simulate(shp, "average", rng).get("full") for _ in range(a.players)]
            ok = [r for r in res if r is not None]
            rph = TIERS["average"]["runs_per_hour"]
            cells.append(f"{statistics.median(ok)/rph:.0f}h" if len(ok) > a.players / 2
                         else "not reached")
        print(f"| {ratio:.2f} | {cells[0]} | {cells[1]} |")
    print()
    tot = {s["label"]: {} for s in SHAPES}
    for s in SHAPES:
        for _, cost, pw, _, _ in s["sinks"]:
            for c, v in cost.items():
                tot[s["label"]][c] = tot[s["label"]].get(c, 0) + v
        tot[s["label"]]["power_total"] = sum(x[2] for x in s["sinks"])
    print("Total sink cost and total win-rate power (assumed):", tot)


if __name__ == "__main__":
    main()
