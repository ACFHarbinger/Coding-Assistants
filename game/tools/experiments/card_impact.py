#!/usr/bin/env python3
"""CARD-IMPACT-001 runner (RP-30E, #41 #57): per-card ablation of the starting decks.

For each catalog (p_a, p_b) and each card in that catalog's starting deck,
play `--games` seeded runs with the greedy policy twice: once with the full
deck (baseline) and once with every copy of the card removed. Ablated decks
are written under the scratch dir only, never under `game/data`. The same
`--seed`/`--games` produce the same per-game seeds, so baseline and ablation
rows pair one-to-one by seed.

Per card it reports the win-rate change and the mean HP-lost change
(HP lost over the run = first encounter's starting player_hp - `hp_end`),
each with a paired normal-approximation 95% interval. An interval that
includes zero is marked "no detectable effect".

Standard library only. Deterministic. Prints no timestamps, no hostnames.
Facts only: no balance proposals, no EXP-001 verdict.
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

Z95 = 1.959963984540054


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def ablate_deck(deck: dict, card_id: str) -> tuple[dict, int]:
    """Return (deck without every copy of card_id, copies removed).

    Raises ValueError when the card is not in the deck.
    """
    cards = deck.get("deck")
    if not isinstance(cards, list):
        raise ValueError("deck JSON has no deck list")
    kept = [c for c in cards if c != card_id]
    removed = len(cards) - len(kept)
    if removed == 0:
        raise ValueError(f"card {card_id!r} is not in the starting deck")
    out = dict(deck)
    out["deck"] = kept
    return out, removed


def deck_card_ids(deck: dict) -> list[str]:
    """Unique card ids of the starting deck, in first-appearance order."""
    seen: list[str] = []
    for card in deck["deck"]:
        if card not in seen:
            seen.append(card)
    return seen


def run_condition(sim: Path, argv_prefix: list[str], game_dir: Path, cards_dir: Path,
        deck_path: Path, run_path: Path, seed: int, games: int, policy: str,
        max_turns: int, max_actions: int, out_path: Path) -> list[dict]:
    cmd = argv_prefix + [
        str(sim), "--seed", str(seed), "--games", str(games), "--policy", policy,
        "--cards", str(cards_dir), "--deck", str(deck_path), "--run", str(run_path),
        "--max-turns", str(max_turns), "--max-actions", str(max_actions),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"rp_sim failed (rc={proc.returncode}): {proc.stderr.strip()}")
    out_path.write_text(proc.stdout, encoding="utf-8")
    rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    if len(rows) != games:
        raise RuntimeError(f"expected {games} rows, got {len(rows)}")
    return rows


def rows_by_seed(rows: list[dict]) -> dict[int, dict]:
    by_seed = {}
    for row in rows:
        seed = row["seed"]
        if seed in by_seed:
            raise ValueError(f"duplicate seed {seed}")
        by_seed[seed] = row
    return by_seed


def row_win(row: dict) -> int:
    return 1 if row["fights_won"] == row["fight_count"] else 0


def row_hp_lost(row: dict, hp_start: int) -> float:
    return float(hp_start - row["hp_end"])


def paired_interval(base: dict[int, dict], abl: dict[int, dict], metric) -> dict:
    """Paired difference (ablation - baseline) with a 95% normal interval."""
    if set(base) != set(abl):
        raise ValueError("baseline and ablation seed sets differ; not paired")
    n = len(base)
    if n == 0:
        raise ValueError("no paired rows")
    diffs = [metric(abl[s]) - metric(base[s]) for s in sorted(base)]
    mean = sum(diffs) / n
    if n > 1:
        var = sum((d - mean) ** 2 for d in diffs) / (n - 1)
    else:
        var = 0.0
    half = Z95 * math.sqrt(var / n)
    lo, hi = mean - half, mean + half
    return {
        "n": n,
        "mean": mean,
        "lo": lo,
        "hi": hi,
        "detectable": not (lo <= 0.0 <= hi),
    }


def first_encounter_hp(game_dir: Path, run_path: Path) -> int:
    run = load_json(run_path)
    first = run["encounters"][0]
    if first.startswith("res://"):
        first = first[len("res://"):]
    encounter = load_json(game_dir / first)
    return int(encounter["player_hp"])


def shared_card_ids(game_dir: Path, catalogs: list[str]) -> set[str]:
    """Cards that also appear in another catalog's starting deck (shared primitives)."""
    decks = {}
    for name in catalogs:
        deck = load_json(game_dir / "data" / "decks" / f"{name}_full.json")
        decks[name] = set(deck["deck"])
    shared: set[str] = set()
    for name, cards in decks.items():
        for other, other_cards in decks.items():
            if other != name:
                shared |= cards & other_cards
    return shared


def markdown_table(catalog: str, rows: list[dict]) -> str:
    lines = [
        f"### {catalog}",
        "",
        "| card | kind | d win rate | 95% CI | d mean HP lost | 95% CI | verdict |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        wr = r["win_rate"]
        hp = r["hp_lost"]
        verdict = "detectable" if (wr["detectable"] or hp["detectable"]) else "no detectable effect"
        lines.append(
            f"| {r['card']} | {r['kind']} | {wr['mean'] * 100:+.2f} pp "
            f"| [{wr['lo'] * 100:+.2f}, {wr['hi'] * 100:+.2f}] "
            f"| {hp['mean']:+.3f} | [{hp['lo']:+.3f}, {hp['hi']:+.3f}] | {verdict} |"
        )
    return "\n".join(lines)


def run_catalog(args, catalog: str, shared: set[str]) -> dict:
    game_dir = Path(args.game_dir)
    cards_dir = game_dir / "data" / "cards" / catalog
    deck_path = game_dir / "data" / "decks" / f"{catalog}_full.json"
    run_path = game_dir / "data" / "runs" / f"{catalog}_run.json"
    deck = load_json(deck_path)
    hp_start = first_encounter_hp(game_dir, run_path)

    out_dir = Path(args.out_dir) / catalog
    scratch = Path(args.scratch_dir) / catalog
    out_dir.mkdir(parents=True, exist_ok=True)
    scratch.mkdir(parents=True, exist_ok=True)

    sim = Path(args.sim)
    if not sim.is_absolute():
        sim = repo_root() / sim
    if not (sim.exists() and sim.stat().st_mode & 0o111):
        raise RuntimeError(f"rp_sim binary not found or not executable: {sim}")
    prefix: list[str] = []
    if shutil.which("taskset"):
        prefix += ["taskset", "-c", "0"]
    prefix += ["nice", "-n", "19"]

    base_rows = run_condition(sim, prefix, game_dir, cards_dir, deck_path, run_path,
            args.seed, args.games, args.policy, args.max_turns, args.max_actions,
            out_dir / "baseline.jsonl")
    base = rows_by_seed(base_rows)

    results = []
    for card_id in deck_card_ids(deck):
        ablated, removed = ablate_deck(deck, card_id)
        ablated_path = scratch / f"deck_without_{card_id}.json"
        ablated_path.write_text(json.dumps(ablated, indent=2) + "\n", encoding="utf-8")
        abl_rows = run_condition(sim, prefix, game_dir, cards_dir, ablated_path, run_path,
                args.seed, args.games, args.policy, args.max_turns, args.max_actions,
                out_dir / f"without_{card_id}.jsonl")
        abl = rows_by_seed(abl_rows)
        win = paired_interval(base, abl, row_win)
        hp = paired_interval(base, abl, lambda row: row_hp_lost(row, hp_start))
        results.append({
            "card": card_id,
            "kind": "shared" if card_id in shared else "catalog",
            "copies_removed": removed,
            "win_rate": win,
            "hp_lost": hp,
            "baseline_win_rate": sum(row_win(r) for r in base_rows) / len(base_rows),
            "baseline_mean_hp_lost": sum(row_hp_lost(r, hp_start) for r in base_rows) / len(base_rows),
        })
    results.sort(key=lambda r: (r["win_rate"]["mean"], r["hp_lost"]["mean"]), reverse=True)
    summary = {
        "catalog": catalog,
        "seed": args.seed,
        "games": args.games,
        "policy": args.policy,
        "hp_start": hp_start,
        "max_turns": args.max_turns,
        "max_actions": args.max_actions,
        "cards": results,
    }
    (out_dir / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sim", default="game/build/rp_sim", help="rp_sim binary (RP_SIM env also honored)")
    parser.add_argument("--game-dir", default=str(repo_root() / "game"))
    parser.add_argument("--catalogs", nargs="+", default=["p_a", "p_b"])
    parser.add_argument("--games", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--policy", default="greedy", choices=["greedy", "random", "greedy_blind", "greedy_meter", "greedy_blind_strict"])
    parser.add_argument("--max-turns", type=int, default=200)
    parser.add_argument("--max-actions", type=int, default=10000)
    parser.add_argument("--out-dir", default="/tmp/card-impact-001")
    parser.add_argument("--scratch-dir", default=None, help="defaults to <out-dir>/scratch")
    args = parser.parse_args(argv)

    if args.games < 1:
        parser.error("--games must be >= 1")
    if not args.scratch_dir:
        args.scratch_dir = str(Path(args.out_dir) / "scratch")

    shared = shared_card_ids(Path(args.game_dir), args.catalogs)
    all_tables = []
    for catalog in args.catalogs:
        summary = run_catalog(args, catalog, shared)
        all_tables.append(markdown_table(catalog, summary["cards"]))
        base_wr = summary["cards"][0]["baseline_win_rate"] if summary["cards"] else float("nan")
        print(f"[{catalog}] baseline win rate {base_wr:.4f}, mean HP lost "
              f"{summary['cards'][0]['baseline_mean_hp_lost'] if summary['cards'] else float('nan'):.3f}, "
              f"{len(summary['cards'])} cards ablated -> {args.out_dir}/{catalog}/results.json")
    print()
    print("\n\n".join(all_tables))
    return 0


if __name__ == "__main__":
    sys.exit(main())
