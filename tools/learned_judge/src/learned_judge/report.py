"""Markdown report renderer for Stage 0 label audit + Stage 1 benchmark results."""

from __future__ import annotations

from datetime import date
from typing import Any

from .labels import CoverageAudit


def render_markdown_report(
    audit: CoverageAudit,
    benchmark: dict[str, Any],
    *,
    dinov2_status: str,
    report_date: str | None = None,
) -> str:
    today = report_date or date.today().isoformat()
    cv = benchmark["grouped_cv"]
    hn = benchmark["hard_negatives"]
    probes = benchmark["shortcut_probes"]

    lines: list[str] = [
        "# Learned Judge — Stages 0–1 Report (Issue #138)",
        "",
        f"- **Author:** `gemini-2` · `Gemini-B (Fernandes's)` · **Date:** {today}",
        "- **Status:** Advisory only (flags, ranks, and abstains; owner eyes remain the authority).",
        f"- **Environment:** CPU-only (stdlib + NumPy + Pillow); `{dinov2_status}`.",
        "- **Guardrail:** Per `research-phase-roadmap.md` Deliverable 1.4, live owner-data fitting is gated on independent `source_group` and `0–4` score coverage.",
        "",
        "---",
        "",
        "## 1. Stage 0 — Live Label Collection & Readiness Audit",
        "",
        f"- **Verdicts log (read-only):** `{audit.source_path}`",
        f"- **Raw rows:** `{audit.raw_row_count}` -> **Unique `(root, path)` items (newest-wins):** `{audit.unique_item_count}`",
        f"- **By root:** `{audit.root_counts}`",
        f"- **By verdict:** `{audit.verdict_counts}`",
        f"- **Explicit `0–4` scores:** `{audit.scored_item_count}` item(s) across `{audit.scored_source_groups}` independent `source_group`(s); score counts: `{audit.score_counts}`",
        f"- **Total independent `source_group`s (all verdicts):** `{audit.total_source_groups}`",
        f"- **Ready to fit Stage 1 on real owner scores?** **`{'YES' if audit.ready_to_fit else 'NO — BLOCKED (expected at Day 1–3)'}`**",
        "",
    ]

    if audit.blocking_reasons:
        lines.append("### Blocking Reasons (Honest Coverage Gate)")
        lines.append("")
        for reason in audit.blocking_reasons:
            lines.append(f"- {reason}")
        lines.append("")

    if audit.priority_queue:
        lines.extend(
            [
                "### Prioritized Rating Queue (Maximize Independent `source_group` Coverage)",
                "",
                "Scoring 3–5 items/day from distinct groups in Review/Inspect (`0–4`) unlocks leakage-free grouped CV fastest:",
                "",
                "| # | Item ID | Source Group | Existing Verdict | Why Prioritized |",
                "| ---: | :--- | :--- | :--- | :--- |",
            ]
        )
        for idx, row in enumerate(audit.priority_queue, start=1):
            lines.append(
                f"| {idx} | `{row['item_id']}` | `{row['source_group']}` | `{row['existing_verdict']}` | {row['reason']} |"
            )
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "## 2. Stage 1 — Grouped CV, Ordinal Baseline & Conformal Abstention (Synthetic Benchmark)",
            "",
            "Because real `0–4` score coverage is below the readiness gate above, **no production judge was fitted to real owner ratings**. Instead, the full Stage 1 pipeline (`tools/learned_judge/`) was validated end-to-end on a 12-scene synthetic grouped benchmark (`108` items across `12` independent `source_group`s, `6`-fold GroupKFold with zero group overlap, cross-conformal abstention `alpha=0.15`, `max_set_size=2`).",
            "",
            f"- **Features (`{len(benchmark['feature_names'])}` cheap CPU features; `luma_mean` excluded to block exposure shortcuts):** `{', '.join(benchmark['feature_names'])}`",
            f"- **DINOv2 hook:** `{dinov2_status}` (ready for local cache once owner approves weights; zero downloads).",
            "",
            "| Metric (Out-of-Fold Grouped CV) | Value | Notes |",
            "| :--- | ---: | :--- |",
            f"| Samples / Independent Groups / Folds | `{cv['n_samples']} / {cv['n_groups']} / {cv['n_folds']}` | Zero `source_group` leakage asserted per fold |",
            f"| Ordinal MAE (`0–4` scale) | `{cv['mae']:.4f}` | Lower is better |",
            f"| Spearman Rank Correlation | `{cv['spearman']:.4f}` | Ranking consistency across unseen scenes |",
            f"| Pairwise Concordance | `{cv['concordance']:.4f}` | Fraction of ordered pairs ranked correctly |",
            f"| Within-1 Score Accuracy (`|pred - y| <= 1`) | `{cv['within_one_acc']:.4f}` | Ordinal tolerance check |",
            f"| Conformal Empirical Coverage (`y in C(x)`) | `{cv['conformal_coverage']:.4f}` | Target `>= 0.85` (`alpha=0.15`, `q_hat={cv['q_hat']:.4f}`) |",
            f"| Conformal Abstention Rate | `{cv['abstain_rate']:.4f}` | Hands uncertain / OOD items to owner eyes |",
            "",
            "### Hard-Negative Set Evaluation (Unseen Scenes)",
            "",
            f"- **Hard negatives tested (`duplicated_torso`, `seam_step`, `periodic_ghost`, `stipple_point_cloud`):** `{hn['count']}`",
            f"- **Flagged or Abstained (`FLAG_LOW` / `REVIEW_BORDERLINE` / `ABSTAIN_OWNER_EYES`):** `{hn['flagged_or_abstained']}/{hn['count']}` (`{hn['recall'] * 100:.1f}%`)",
            f"- **Mean predicted rank:** clean = `{hn['mean_rank_clean']:.3f}` vs. hard negatives = `{hn['mean_rank_hard_neg']:.3f}` (separation gap = **`{hn['rank_gap']:.3f}`** on `0–4` scale)",
            f"- **Clean `score=4` false `FLAG_LOW` count:** `{hn['clean_false_flag_low']}`",
            "",
            "### Shortcut Probes (Held-Out Scenes)",
            "",
            "| Probe | Measurement | Result |",
            "| :--- | :--- | :--- |",
            f"| `brightness_shift_pm18` | max `|Δrank| = {probes['brightness_shift_pm18']['max_abs_rank_drift']}`, false `FLAG_LOW = {probes['brightness_shift_pm18']['false_flag_low_count']}` | **{'PASS' if probes['brightness_shift_pm18']['passed'] else 'FAIL'}** |",
            f"| `border_crop_jitter_2px` | max `|Δrank| = {probes['border_crop_jitter_2px']['max_abs_rank_drift']}`, false `FLAG_LOW = {probes['border_crop_jitter_2px']['false_flag_low_count']}` | **{'PASS' if probes['border_crop_jitter_2px']['passed'] else 'FAIL'}** |",
            f"| `horizontal_mirror_invariance` | mean `|Δrank| = {probes['horizontal_mirror_invariance']['mean_abs_rank_drift']}`, max `{probes['horizontal_mirror_invariance']['max_abs_rank_drift']}` | **{'PASS' if probes['horizontal_mirror_invariance']['passed'] else 'FAIL'}** |",
            f"| `label_permutation_null` | permuted Spearman `= {probes['label_permutation_null']['permuted_spearman']}`, MAE `= {probes['label_permutation_null']['permuted_mae']}` | **{'PASS' if probes['label_permutation_null']['passed'] else 'FAIL'}** |",
            "",
            "---",
            "",
            "## 3. Next Steps Once Owner Ratings Accumulate",
            "",
            "1. Keep collecting `0–4` ratings in Dashboard Review / Inspect across at least **5 independent source groups** (`>= 15` scored items across `>= 3` score classes — see Priority Queue above).",
            "2. Re-run `PYTHONPATH=tools/learned_judge/src python3 -m learned_judge audit` at Day 3 / Day 5 to check `ready_to_fit`.",
            "3. Optional GPU/cache upgrade (awaits owner go): pass `--dinov2-dir <local_path>` once `torch` + local Apache-2.0 DINOv2 weights are approved, comparing cheap-only vs. cheap+DINOv2 under the exact same grouped CV and shortcut probes.",
            "",
            "— **Gemini-B (Fernandes's)**",
            "",
        ]
    )
    return "\n".join(lines)
