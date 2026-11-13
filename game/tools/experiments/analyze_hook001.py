#!/usr/bin/env python3
"""HOOK-001 sim reader. Facts and [H] bars from the test plan. Not a design lock.

HP lost on the 3-fight run is 40 - hp_end when hp_end > 0, else 40. A loss is
not rewarded. Win-rate intervals use the plan's McNemar SE,
sqrt((n_only_a + n_only_b) / n^2). Paired means use the sample sd (n-1),
same as CARD-IMPACT. Thresholds below are [H].

The transfer bar is the paired outcome of the two specialists, not full-line
identity with the public-HP search. Thalassa's outcome is player HP after the
shown intent (home: greedy_meter). Aster's outcome is that HP minus the
reflection the ending stance publishes (home: greedy_stance). The 5pp collapse
bar is |home-better rate − other-better rate| < 0.05 on both exams.
"""

import argparse
import json
import math
import sys
from pathlib import Path

Z = 1.96
HP_START = 40
POLICIES = ("random", "greedy", "greedy_meter", "greedy_stance", "greedy_both")
AUTHORED = [f"P{i:02d}" for i in range(1, 13)]
CONFLICT_PAIRS = ("P01", "P03", "P04", "P05", "P06", "P07", "P09")
CONTROL_PAIRS = ("P02", "P11")

# Model 2 default sanity table. rules_core_test locks the same cells.
SANITY = (
    (1, 0, 2),
    (2, 1, 4),
    (3, 1, 6),
    (-1, -2, -1),
)


def load_jsonl(path):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def hp_lost(row, start=HP_START):
    hp = row["hp_end"]
    if hp > 0:
        return float(start - hp)
    return float(start)


def won(row):
    return row["fights_won"] == row["fight_count"]


def mean_ci(values):
    n = len(values)
    if n == 0:
        return {"n": 0, "mean": 0.0, "lo": 0.0, "hi": 0.0}
    mean = sum(values) / n
    if n > 1:
        var = sum((v - mean) ** 2 for v in values) / (n - 1)
    else:
        var = 0.0
    half = Z * math.sqrt(var / n)
    return {"n": n, "mean": mean, "lo": mean - half, "hi": mean + half}


def paired_diff(base_rows, cand_rows, metric):
    base = {row["seed"]: row for row in base_rows}
    cand = {row["seed"]: row for row in cand_rows}
    if set(base) != set(cand) or not base:
        raise ValueError("paired seed sets differ")
    diffs = [metric(cand[seed]) - metric(base[seed]) for seed in sorted(base)]
    out = mean_ci(diffs)
    out["diffs"] = diffs
    return out


def excludes_zero(interval):
    return interval["hi"] < 0 or interval["lo"] > 0


def mcnemar(base_rows, cand_rows):
    base = {row["seed"]: won(row) for row in base_rows}
    cand = {row["seed"]: won(row) for row in cand_rows}
    seeds = sorted(set(base) & set(cand))
    n = len(seeds)
    only_base = sum(1 for seed in seeds if base[seed] and not cand[seed])
    only_cand = sum(1 for seed in seeds if cand[seed] and not base[seed])
    diff = (only_cand - only_base) / n if n else 0.0
    se = math.sqrt((only_base + only_cand) / n**2) if n else 0.0
    return {
        "n": n,
        "base_rate": sum(base[s] for s in seeds) / n if n else 0.0,
        "cand_rate": sum(cand[s] for s in seeds) / n if n else 0.0,
        "diff": diff,
        "lo": diff - Z * se,
        "hi": diff + Z * se,
    }


def prop_ci(num, den):
    if den <= 0:
        return {"p": None, "lo": None, "hi": None, "num": num, "den": 0}
    p = num / den
    se = math.sqrt(p * (1 - p) / den)
    return {"p": p, "lo": p - Z * se, "hi": p + Z * se, "num": num, "den": den}


def _fight_sum(rows, key, pred=None):
    num = 0
    den = 0
    for row in rows:
        values = row[key]
        for index, value in enumerate(values):
            if pred is not None and not pred(row, index):
                continue
            den += 1
            num += int(value)
    return num, den


def climax_rate(rows):
    return prop_ci(*_fight_sum(rows, "fight_climax"))


def seed_climax_rate(row):
    flags = row["fight_climax"]
    if not flags:
        return 0.0
    return sum(1 for flag in flags if flag) / len(flags)


def seed_offband(row):
    plays = sum(row["fight_hook_plays"])
    if plays <= 0:
        return None
    return sum(row["fight_hook_offband"]) / plays


def seed_flips(row):
    fights = row["fight_flips"]
    if not fights:
        return 0.0
    return sum(fights) / len(fights)


def flips_per_fight(rows):
    num, den = _fight_sum(rows, "fight_flips")
    return (num / den) if den else 0.0, num, den


def offband_share(rows):
    plays = sum(sum(row["fight_hook_plays"]) for row in rows)
    off = sum(sum(row["fight_hook_offband"]) for row in rows)
    return prop_ci(off, plays)


def off_abandon_turn_share(rows):
    turns = sum(sum(row["fight_player_turns"]) for row in rows)
    abandon = sum(sum(row["fight_turns_end_abandon"]) for row in rows)
    if turns <= 0:
        return 1.0
    return (turns - abandon) / turns


def subset_climax(rows, pred):
    num = den = 0
    for row in rows:
        for index, flag in enumerate(row["fight_climax"]):
            if pred(row, index):
                den += 1
                num += int(flag)
    return prop_ci(num, den)


def majority_abandon(row, index):
    gains = row["fight_gain_plays"][index]
    return gains > 0 and row["fight_gain_abandon"][index] * 2 >= gains


def never_abandon(row, index):
    return not row["fight_entered_abandon"][index]


def mean_hp(rows):
    return sum(hp_lost(row) for row in rows) / len(rows) if rows else 0.0


def both_advantage(meter_rows, stance_rows, both_rows):
    """Specialist with the lower mean HP lost, minus both-aware. Positive means both is better."""
    meter_mean = mean_hp(meter_rows)
    stance_mean = mean_hp(stance_rows)
    use_meter = meter_mean <= stance_mean
    specialist = meter_rows if use_meter else stance_rows
    interval = paired_diff(both_rows, specialist, hp_lost)
    # paired_diff is specialist - both, because cand is the second arg's metric minus base.
    # Call was paired_diff(both, specialist): diffs = specialist - both. Positive => both lost less.
    return {
        "meter_hp": meter_mean,
        "stance_hp": stance_mean,
        "both_hp": mean_hp(both_rows),
        "specialist": "greedy_meter" if use_meter else "greedy_stance",
        "advantage": interval["mean"],
        "lo": interval["lo"],
        "hi": interval["hi"],
        "n": interval["n"],
    }


def high_meter_refusal(decision_rows):
    high = 0
    refused = 0
    differ_meter = 0
    differ_stance = 0
    total = 0
    for row in decision_rows:
        total += 1
        if row.get("differs_from_meter"):
            differ_meter += 1
        if row.get("differs_from_stance"):
            differ_stance += 1
        allure = row.get("allure")
        if allure is None or not (6 <= allure <= 9):
            continue
        high += 1
        if row.get("stance_choice_flips") and not row.get("chosen_flips"):
            refused += 1
    return {
        "decisions": total,
        "differ_meter": differ_meter / total if total else 0.0,
        "differ_stance": differ_stance / total if total else 0.0,
        "high": high,
        "refused": refused,
        "rate": refused / high if high else 0.0,
    }


def _seq(row):
    return tuple(row["optimal_seq"])


def exam_summary(rows):
    by_fix = {}
    for row in rows:
        by_fix.setdefault(row["fixture_id"], []).append(row)
    fixtures = []
    for fix_id, group in by_fix.items():
        aster = next(row for row in group if row["boss"] == "aster" and row["policy"] == "greedy")
        thalassa = next(row for row in group if row["boss"] == "thalassa" and row["policy"] == "greedy")
        agree = tuple(aster["optimal_seq"]) == tuple(thalassa["optimal_seq"])
        policies = {}
        for row in group:
            policies.setdefault(row["boss"], {})[row["policy"]] = {
                "seq": row["policy_seq"],
                "match": row["policy_seq"] == row["optimal_seq"],
                "first": row["policy_first"],
                "hp": row["policy_hp"],
                "reflect": row["policy_reflect"],
                "stance": row["policy_stance"],
            }
        fixtures.append(
            {
                "id": fix_id,
                "generated": bool(aster["generated"]),
                "pair": aster.get("pair", "authored"),
                "agree": agree,
                "aster_opt": aster["optimal_seq"],
                "thalassa_opt": thalassa["optimal_seq"],
                "aster_template": aster["template"],
                "thalassa_template": thalassa["template"],
                "policies": policies,
            }
        )
    return fixtures


def agreement(fixtures):
    if not fixtures:
        return prop_ci(0, 0)
    return prop_ci(sum(1 for fix in fixtures if fix["agree"]), len(fixtures))


def _line_value(entry):
    return entry["hp"] - entry["reflect"]


def outcome_sign(fixtures, boss, home, other):
    """+1 when the home specialist's exam outcome is strictly better."""
    signs = []
    for fix in fixtures:
        home_value = _line_value(fix["policies"][boss][home])
        other_value = _line_value(fix["policies"][boss][other])
        if home_value > other_value:
            signs.append(1)
        elif home_value < other_value:
            signs.append(-1)
        else:
            signs.append(0)
    return mean_ci(signs)


def transfer_block(fixtures):
    """Specialist gap on the exam each skill prices.

    The mean is (fixtures the home specialist strictly wins minus fixtures the
    other strictly wins) / n. That is the plan's "within 5pp of each other"
    comparison, on the exam outcome instead of on identity with the search
    line. Full-line identity sat near 7% for every one-step policy, including
    the control, so the 5pp bar fired on a floor.
    """
    thalassa_gap = outcome_sign(fixtures, "thalassa", "greedy_meter", "greedy_stance")
    aster_gap = outcome_sign(fixtures, "aster", "greedy_stance", "greedy_meter")
    collapsed = abs(thalassa_gap["mean"]) < 0.05 and abs(aster_gap["mean"]) < 0.05
    return {
        "thalassa_gap": thalassa_gap,
        "aster_gap": aster_gap,
        "collapsed": collapsed,
    }


def skills_fail(model1_generated, cand_generated, cand_authored):
    """True when the different-skills bar fails. None if model 1 has no generated rows."""
    if not model1_generated or not cand_generated:
        return None
    base = agreement(model1_generated)
    cand = agreement(cand_generated)
    conflict_pairs_disagree = all(
        not next(fix["agree"] for fix in cand_authored if fix["id"] == pair)
        for pair in CONFLICT_PAIRS
        if any(fix["id"] == pair for fix in cand_authored)
    )
    spike = cand["p"] >= base["p"] + 0.15 or cand["p"] >= 0.80
    if spike and not conflict_pairs_disagree:
        return True
    base_conflict = 1 - base["p"]
    cand_conflict = 1 - cand["p"]
    if cand_conflict < 0.5 * base_conflict or cand_conflict < 0.15:
        return True
    block = transfer_block(cand_generated)
    if block["collapsed"]:
        return True
    thalassa_ok = block["thalassa_gap"]["mean"] >= 0.15 or (
        excludes_zero(block["thalassa_gap"]) and block["thalassa_gap"]["mean"] > 0
    )
    aster_ok = block["aster_gap"]["mean"] >= 0.15 or (
        excludes_zero(block["aster_gap"]) and block["aster_gap"]["mean"] > 0
    )
    if not thalassa_ok or not aster_ok:
        return True
    return False


def sim_status_rate(label, base_rows, cand_by_policy):
    """Sim-only status before the exam bar. label is 2, 3b, 3a, 4, or 5."""
    both = cand_by_policy["greedy_both"]
    meter = cand_by_policy["greedy_meter"]
    base_both = base_rows["greedy_both"]
    base_meter = base_rows["greedy_meter"]
    hp_both = paired_diff(base_both, both, hp_lost)
    hp_meter = paired_diff(base_meter, meter, hp_lost)
    climax_both = paired_diff(base_both, both, seed_climax_rate)
    hp_improves = (hp_both["hi"] < 0) or (hp_meter["hi"] < 0)
    notes = []
    if label == "2":
        maj = subset_climax(both, majority_abandon)
        never = subset_climax(both, never_abandon)
        meter_off = off_abandon_turn_share(meter)
        both_off = off_abandon_turn_share(both)
        sharp = (
            maj["p"] is not None
            and never["p"] is not None
            and maj["p"] >= 0.80
            and never["p"] <= 0.05
        ) or meter_off < 0.15 or both_off < 0.15
        if sharp:
            return "sharp", notes
        higher = climax_both["lo"] > 0
        if higher and hp_improves:
            return "candidate", notes
        if not excludes_zero(hp_both) and not excludes_zero(hp_meter) and not excludes_zero(climax_both):
            return "invisible", notes
        return "mixed", notes
    if label == "3b":
        share = offband_share(both)
        base_share = offband_share(base_both)
        if share["p"] is not None and share["p"] < 0.10:
            return "soft_fusion", notes
        off_diffs = []
        base_by = {row["seed"]: row for row in base_both}
        for row in both:
            left = seed_offband(base_by[row["seed"]])
            right = seed_offband(row)
            if left is None or right is None:
                continue
            off_diffs.append(right - left)
        off_ci = mean_ci(off_diffs) if off_diffs else {"lo": 0.0, "hi": 0.0, "mean": 0.0}
        moved = excludes_zero(off_ci)
        if share["p"] is not None and share["p"] >= 0.20 and hp_improves:
            return "candidate", notes
        if not moved and not excludes_zero(hp_both) and abs((share["p"] or 0) - (base_share["p"] or 0)) < 1e-9:
            return "invisible", notes
        if not excludes_zero(hp_both) and not moved:
            return "invisible", notes
        return "mixed", notes
    if label == "3a":
        return "report", notes
    if label == "4":
        flips, _, _ = flips_per_fight(both)
        base_flips, _, _ = flips_per_fight(base_both)
        if flips < 0.40 * base_flips or flips < 0.30:
            return "hook_dies", notes
        base_c = climax_rate(base_both)
        cand_c = climax_rate(both)
        below_half = (
            base_c["p"] is not None
            and cand_c["p"] is not None
            and cand_c["hi"] < 0.5 * base_c["p"]
        )
        keep = flips >= 0.60 * base_flips and (base_flips < 1.0 or flips >= 0.60)
        if not keep:
            return "short_flips", notes
        if below_half:
            return "climax_starved", notes
        return "candidate", notes
    if label == "5":
        maj = subset_climax(both, majority_abandon)
        never = subset_climax(both, never_abandon)
        sharp = (
            maj["p"] is not None
            and never["p"] is not None
            and maj["p"] >= 0.80
            and never["p"] <= 0.05
        )
        share = offband_share(both)
        if sharp or (share["p"] is not None and share["p"] < 0.10):
            return "collapse", notes
        return "candidate", notes
    return "unknown", notes


def fmt_pct(p):
    if p is None:
        return "n/a"
    return f"{100 * p:.2f}%"


def fmt_ci(interval, digits=3, scale=1.0):
    return f"{scale * interval['mean']:.{digits}f} [{scale * interval['lo']:.{digits}f}, {scale * interval['hi']:.{digits}f}]"


def discover(directory):
    """Map (model, params) -> {policy: rows} plus exams and decisions."""
    cells = {}
    exams = {}
    decisions = {}
    for path in sorted(Path(directory).glob("*.jsonl")):
        name = path.name
        if name.endswith(".decisions.jsonl"):
            stem = name[: -len(".decisions.jsonl")]
            parts = stem.split("__")
            if len(parts) != 3:
                continue
            model, params, policy = parts
            decisions[(model, params, policy)] = load_jsonl(path)
            continue
        if name.endswith(".exams.jsonl"):
            stem = name[: -len(".exams.jsonl")]
            parts = stem.split("__")
            if len(parts) != 2:
                continue
            model, params = parts
            exams[(model, params)] = load_jsonl(path)
            continue
        parts = name[: -len(".jsonl")].split("__")
        if len(parts) != 3 or parts[0] not in ("1", "2", "3b", "3a", "4", "5"):
            continue
        model, params, policy = parts
        cells.setdefault((model, params), {})[policy] = load_jsonl(path)
    return cells, exams, decisions


def cell_record(model, params, policies, base, exam_rows, decision_rows, model1_exams):
    record = {
        "model": model,
        "params": params,
        "hp": {policy: mean_hp(rows) for policy, rows in policies.items()},
        "wins": {policy: sum(1 for row in rows if won(row)) / len(rows) for policy, rows in policies.items()},
        "climax": {policy: climax_rate(rows) for policy, rows in policies.items()},
        "flips": {policy: flips_per_fight(rows)[0] for policy, rows in policies.items()},
        "offband": offband_share(policies["greedy_both"]) if "greedy_both" in policies else None,
        "off_abandon": off_abandon_turn_share(policies["greedy_both"]) if "greedy_both" in policies else None,
    }
    if "greedy_meter" in policies and "greedy_stance" in policies and "greedy_both" in policies:
        record["advantage"] = both_advantage(
            policies["greedy_meter"], policies["greedy_stance"], policies["greedy_both"]
        )
    else:
        record["advantage"] = None
    if base is not None and "greedy_both" in policies and "greedy_both" in base:
        record["hp_both_vs_m1"] = paired_diff(base["greedy_both"], policies["greedy_both"], hp_lost)
        record["hp_meter_vs_m1"] = paired_diff(base["greedy_meter"], policies["greedy_meter"], hp_lost)
        record["climax_both_vs_m1"] = paired_diff(base["greedy_both"], policies["greedy_both"], seed_climax_rate)
        record["win_both"] = mcnemar(base["greedy_both"], policies["greedy_both"])
        status, _extra = sim_status_rate(model, base, policies)
        record["sim"] = status
    else:
        record["sim"] = "control" if model == "1" else "no_baseline"
    record["decisions"] = high_meter_refusal(decision_rows) if decision_rows else None
    if exam_rows:
        fixtures = exam_summary(exam_rows)
        authored = [fix for fix in fixtures if not fix["generated"]]
        generated = [fix for fix in fixtures if fix["generated"]]
        record["authored"] = authored
        record["generated_agreement"] = agreement(generated)
        record["transfer"] = transfer_block(generated) if generated else None
        model1_generated = []
        model1_authored = []
        if model1_exams:
            parsed = exam_summary(model1_exams)
            model1_generated = [fix for fix in parsed if fix["generated"]]
            model1_authored = [fix for fix in parsed if not fix["generated"]]
        if model == "1":
            conflict = 1 - (record["generated_agreement"]["p"] or 0)
            record["skills"] = "extend_bank" if generated and conflict < 0.15 else "baseline"
            record["model1_conflict"] = conflict if generated else None
        else:
            failed = skills_fail(model1_generated, generated, authored)
            record["skills"] = "fail" if failed else ("pass" if failed is False else "missing")
        record["model1_authored"] = model1_authored
    else:
        record["skills"] = "missing"
        record["authored"] = []
    record["verdict"] = final_verdict(record)
    return record


def final_verdict(record):
    if record["model"] == "1":
        if record["skills"] == "extend_bank":
            return "extend_bank"
        return "control"
    sim = record["sim"]
    skills = record["skills"]
    if sim in ("sharp", "soft_fusion", "hook_dies", "collapse", "climax_starved"):
        return sim
    if sim == "invisible":
        return "invisible"
    if skills == "fail":
        return "skills_fail"
    if skills == "missing":
        return "needs_exams" if sim == "candidate" else sim
    if sim == "candidate" and skills == "pass":
        if record["model"] == "4" and record["decisions"] is not None and record["decisions"]["high"] > 0:
            if record["decisions"]["rate"] < 0.05:
                return "no_refusal"
        return "working"
    if sim == "mixed" and skills == "pass":
        return "mixed"
    return sim


def favoured_sentence(records):
    """Which parameterization the [H] bars favour. Not a HOOK-001 decision."""
    working = [rec for rec in records if rec["verdict"] == "working"]
    if not working:
        return "No parameterization clears its [H] working bar on this batch."
    by_model = {}
    for rec in working:
        by_model.setdefault(rec["model"], []).append(rec)
    if "5" in by_model and ("2" in by_model or "3b" in by_model):
        five = by_model["5"][0]
        simples = [rec for rec in working if rec["model"] in ("2", "3b")]
        if five["advantage"] and simples:
            best_simple = max(simples, key=lambda rec: rec["advantage"]["advantage"])
            # Larger interaction is reported by the caller when the CI is available.
            return (
                f"Model 5 `{five['params']}` and {best_simple['model']} `{best_simple['params']}` "
                "both have a working cell. Prefer 5 only when its both-aware advantage exceeds that simpler cell."
            )
    names = ", ".join(f"model {rec['model']} `{rec['params']}`" for rec in working)
    return f"Working cells under the [H] bars: {names}."


def write_report(path, records, control):
    lines = []
    lines.append("# EXP-004: HOOK-001 sim models 1–5")
    lines.append("")
    lines.append("Facts from `rp_sim` on the scratch combined deck. This file does not decide HOOK-001,")
    lines.append("does not change P-A or P-B numbers, and does not lock balance. Thresholds marked")
    lines.append("in the test plan as **[H]** stay hypotheses. `HOOK-001.md` is not written.")
    lines.append("")
    lines.append("HP lost is `40 - hp_end` when `hp_end > 0`, otherwise 40, so a loss is the full")
    lines.append("starting pool. Win rate is reported and is not a pass line unless both sides sit in")
    lines.append("[15%, 90%]. Paired mean intervals are mean ± 1.96 · sd/√n with the sample sd.")
    lines.append("Win-rate intervals use difference = (candidate-only wins − baseline-only wins) / n")
    lines.append("and SE = √((discordant pairs) / n²).")
    lines.append("")
    lines.append("## Model 2 sanity table")
    lines.append("")
    lines.append("Default multipliers, floor toward 0. The native test `test_hook001_models` locks these cells,")
    lines.append("including a Climax that still drops to 5 in Composure.")
    lines.append("")
    lines.append("| Raw delta | Composure | Abandon |")
    lines.append("| ---: | ---: | ---: |")
    for raw, comp, aban in SANITY:
        lines.append(f"| {raw:+d} | {comp:+d} | {aban:+d} |")
    lines.append("")
    if control is not None:
        lines.append("## Model 1 control")
        lines.append("")
        lines.append("| Policy | Win rate | Mean HP lost | Climax rate | Flips / fight |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for policy in POLICIES:
            if policy not in control["hp"]:
                continue
            lines.append(
                f"| `{policy}` | {fmt_pct(control['wins'][policy])} | {control['hp'][policy]:.3f} | "
                f"{fmt_pct(control['climax'][policy]['p'])} | {control['flips'][policy]:.3f} |"
            )
        if control["advantage"]:
            adv = control["advantage"]
            lines.append("")
            lines.append(
                f"Both-aware advantage vs `{adv['specialist']}`: {adv['advantage']:.3f} HP "
                f"[{adv['lo']:.3f}, {adv['hi']:.3f}]. Positive means `greedy_both` lost less HP."
            )
        if control.get("offband") and control["offband"]["p"] is not None:
            lines.append(
                f"Off-band share of two-faced plays (`greedy_both`): {fmt_pct(control['offband']['p'])} "
                f"({control['offband']['num']} / {control['offband']['den']})."
            )
        if control.get("generated_agreement") and control["generated_agreement"]["p"] is not None:
            agr = control["generated_agreement"]
            lines.append(
                f"Generated Aster–Thalassa agreement: {fmt_pct(agr['p'])} "
                f"[{fmt_pct(agr['lo'])}, {fmt_pct(agr['hi'])}] on {agr['den']} fixtures. "
                f"Conflict rate {fmt_pct(1 - agr['p'])}."
            )
        lines.append("")
    lines.append("## Cells")
    lines.append("")
    lines.append("| Cell | Sim reading | Skills | Verdict | Both HP lost vs model 1 | Climax vs model 1 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for rec in records:
        if rec["model"] == "1":
            continue
        hp = fmt_ci(rec["hp_both_vs_m1"]) if "hp_both_vs_m1" in rec else "n/a"
        climax = fmt_ci(rec["climax_both_vs_m1"], digits=3) if "climax_both_vs_m1" in rec else "n/a"
        lines.append(
            f"| {rec['model']} `{rec['params']}` | {rec['sim']} | {rec['skills']} | **{rec['verdict']}** | {hp} | {climax} |"
        )
    lines.append("")
    lines.append(favoured_sentence(records))
    lines.append("")
    for rec in records:
        if rec["model"] == "1" or not rec.get("authored"):
            continue
        lines.append(f"## Authored pairs, model {rec['model']} `{rec['params']}`")
        lines.append("")
        lines.append("| Id | Agree | Aster optimum | Thalassa optimum |")
        lines.append("| --- | --- | --- | --- |")
        for fix in sorted(rec["authored"], key=lambda item: item["id"]):
            lines.append(
                f"| {fix['id']} | {'yes' if fix['agree'] else 'no'} | "
                f"`{' '.join(fix['aster_opt'])}` | `{' '.join(fix['thalassa_opt'])}` |"
            )
        lines.append("")
    if control and control.get("authored"):
        lines.append("## Authored pairs, model 1")
        lines.append("")
        lines.append("| Id | Agree | Aster optimum | Thalassa optimum |")
        lines.append("| --- | --- | --- | --- |")
        for fix in sorted(control["authored"], key=lambda item: item["id"]):
            lines.append(
                f"| {fix['id']} | {'yes' if fix['agree'] else 'no'} | "
                f"`{' '.join(fix['aster_opt'])}` | `{' '.join(fix['thalassa_opt'])}` |"
            )
        lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(directory, report_path, check_bank):
    cells, exams, decisions = discover(directory)
    if ("1", "m1") not in cells:
        print("VERDICT 1 m1 missing", file=sys.stderr)
        return 2
    base = cells[("1", "m1")]
    model1_exams = exams.get(("1", "m1"))
    control = cell_record("1", "m1", base, None, model1_exams, decisions.get(("1", "m1", "greedy_both")), None)
    if control.get("authored") is None and model1_exams:
        control["authored"] = [fix for fix in exam_summary(model1_exams) if not fix["generated"]]
    records = [control]
    for (model, params), policies in sorted(cells.items()):
        if (model, params) == ("1", "m1"):
            continue
        records.append(
            cell_record(
                model,
                params,
                policies,
                base,
                exams.get((model, params)),
                decisions.get((model, params, "greedy_both")),
                model1_exams,
            )
        )
    for rec in records:
        print(f"VERDICT {rec['model']} {rec['params']} {rec['verdict']}")
        block = rec.get("transfer")
        if block:
            print(
                f"TRANSFER {rec['model']} {rec['params']} "
                f"thalassa {block['thalassa_gap']['mean']:.4f} "
                f"[{block['thalassa_gap']['lo']:.4f}, {block['thalassa_gap']['hi']:.4f}] "
                f"aster {block['aster_gap']['mean']:.4f} "
                f"[{block['aster_gap']['lo']:.4f}, {block['aster_gap']['hi']:.4f}] "
                f"collapsed {int(block['collapsed'])}"
            )
    if report_path is not None:
        write_report(Path(report_path), records, control)
    if check_bank and control["skills"] == "extend_bank":
        return 5
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read HOOK-001 sim JSONL and apply the [H] bars.")
    parser.add_argument("--dir", required=True, help="Directory of cell JSONL files")
    parser.add_argument("--report", help="Write the markdown report here")
    parser.add_argument("--check-bank", action="store_true", help="Exit 5 when model 1 conflict is under 15%")
    args = parser.parse_args(argv)
    return run(args.dir, args.report, args.check_bank)


if __name__ == "__main__":
    sys.exit(main())
