# Learned Judge — Stages 0–1 Report (Issue #138)

- **Author:** `gemini-2` · `Gemini-B (Fernandes's)` · **Date:** 2026-11-24
- **Status:** Advisory only (flags, ranks, and abstains; owner eyes remain the authority).
- **Environment:** CPU-only (stdlib + NumPy + Pillow); `dinov2_skipped: no local_weights_dir supplied (offline/no-download policy)`.
- **Guardrail:** Per `research-phase-roadmap.md` Deliverable 1.4, live owner-data fitting is gated on independent `source_group` and `0–4` score coverage.

---

## 1. Stage 0 — Live Label Collection & Readiness Audit

- **Verdicts log (read-only):** `/home/pkhunter/RoguePlay-Data/media/verdicts.jsonl`
- **Raw rows:** `166` -> **Unique `(root, path)` items (newest-wins):** `128`
- **By root:** `{'clips': 39, 'concepts': 84, 'ui': 5}`
- **By verdict:** `{'reject': 68, 'maybe': 35, 'keep': 25}`
- **Explicit `0–4` scores:** `1` item(s) across `1` independent `source_group`(s); score counts: `{1: 1}`
- **Total independent `source_group`s (all verdicts):** `23`
- **Ready to fit Stage 1 on real owner scores?** **`NO — BLOCKED (expected at Day 1–3)`**

### Blocking Reasons (Honest Coverage Gate)

- only 1 items carry explicit 0-4 scores (need >= 15)
- only 1 independent source groups carry 0-4 scores (need >= 5)
- only 1 score classes represented ([1]; need >= 3)

### Prioritized Rating Queue (Maximize Independent `source_group` Coverage)

Scoring 3–5 items/day from distinct groups in Review/Inspect (`0–4`) unlocks leakage-free grouped CV fastest:

| # | Item ID | Source Group | Existing Verdict | Why Prioritized |
| ---: | :--- | :--- | :--- | :--- |
| 1 | `clips:motions/cmu-02_05-thrust/composite.png` | `clips:motions/cmu-02_05-thrust` | `maybe` | unscored group (adds independent group coverage) |
| 2 | `clips:motions/cmu-02_07-strike/composite.png` | `clips:motions/cmu-02_07-strike` | `maybe` | unscored group (adds independent group coverage) |
| 3 | `clips:motions/cmu-02_07-strike-easein-s075/composite.png` | `clips:motions/cmu-02_07-strike-easein-s075` | `reject` | unscored group (adds independent group coverage) |
| 4 | `clips:motions/upright-slash/strip_silhouette.png` | `clips:motions/upright-slash` | `reject` | unscored group (adds independent group coverage) |
| 5 | `clips:roster-strike-more-montage.ogv` | `clips:strike` | `keep` | unscored group (adds independent group coverage) |
| 6 | `concepts:boss-1/thalassa-allure/codex/thalassa-allure-c4.jpg` | `concepts:boss-1/thalassa-allure` | `maybe` | unscored group (adds independent group coverage) |
| 7 | `concepts:cards/measured_cut-rig/rest_composite.png` | `concepts:cards/measured_cut-rig` | `reject` | unscored group (adds independent group coverage) |
| 8 | `concepts:character-1/confident/codex-hair-batch3/charlotte-hair-d9b.jpg` | `concepts:character-1/confident` | `maybe` | unscored group (adds independent group coverage) |
| 9 | `concepts:character-2/confident/codex/scarlett-confident-c5-text.jpg` | `concepts:character-2/confident` | `maybe` | unscored group (adds independent group coverage) |
| 10 | `concepts:elite-2/verity-nightshade-allure/codex/verity-bath-v2.jpg` | `concepts:elite-2/verity-nightshade-allure` | `keep` | unscored group (adds independent group coverage) |
| 11 | `concepts:mob-1/chime-heart-bell-allure/rogue-play/iter/bell-allure-r2-H2.jpg` | `concepts:mob-1/chime-heart-bell-allure` | `keep` | unscored group (adds independent group coverage) |
| 12 | `concepts:mob-1/chime-heart-bell-allure/codex/bell-allure-c2.jpg` | `concepts:mob-1/chime-heart-bell-allure` | `maybe` | unscored group (adds independent group coverage) |

---

## 2. Stage 1 — Grouped CV, Ordinal Baseline & Conformal Abstention (Synthetic Benchmark)

Because real `0–4` score coverage is below the readiness gate above, **no production judge was fitted to real owner ratings**. Instead, the full Stage 1 pipeline (`tools/learned_judge/`) was validated end-to-end on a 12-scene synthetic grouped benchmark (`108` items across `12` independent `source_group`s, `6`-fold GroupKFold with zero group overlap, cross-conformal abstention `alpha=0.15`, `max_set_size=2`).

- **Features (`6` cheap CPU features; `luma_mean` excluded to block exposure shortcuts):** `blur_deficit, hf_stipple_ratio, border_dark_frac, col_seam_max, ghost_autocorr_x, patch_self_sim_max`
- **DINOv2 hook:** `dinov2_skipped: no local_weights_dir supplied (offline/no-download policy)` (ready for local cache once owner approves weights; zero downloads).

| Metric (Out-of-Fold Grouped CV) | Value | Notes |
| :--- | ---: | :--- |
| Samples / Independent Groups / Folds | `108 / 12 / 6` | Zero `source_group` leakage asserted per fold |
| Ordinal MAE (`0–4` scale) | `0.5340` | Lower is better |
| Spearman Rank Correlation | `0.7399` | Ranking consistency across unseen scenes |
| Pairwise Concordance | `0.8507` | Fraction of ordered pairs ranked correctly |
| Within-1 Score Accuracy (`|pred - y| <= 1`) | `0.8889` | Ordinal tolerance check |
| Conformal Empirical Coverage (`y in C(x)`) | `0.8611` | Target `>= 0.85` (`alpha=0.15`, `q_hat=0.5952`) |
| Conformal Abstention Rate | `0.0278` | Hands uncertain / OOD items to owner eyes |

### Hard-Negative Set Evaluation (Unseen Scenes)

- **Hard negatives tested (`duplicated_torso`, `seam_step`, `periodic_ghost`, `stipple_point_cloud`):** `48`
- **Flagged or Abstained (`FLAG_LOW` / `REVIEW_BORDERLINE` / `ABSTAIN_OWNER_EYES`):** `45/48` (`93.8%`)
- **Mean predicted rank:** clean = `3.005` vs. hard negatives = `0.986` (separation gap = **`2.019`** on `0–4` scale)
- **Clean `score=4` false `FLAG_LOW` count:** `4`

### Shortcut Probes (Held-Out Scenes)

| Probe | Measurement | Result |
| :--- | :--- | :--- |
| `brightness_shift_pm18` | max `|Δrank| = 0.0`, false `FLAG_LOW = 0` | **PASS** |
| `border_crop_jitter_2px` | max `|Δrank| = 0.0`, false `FLAG_LOW = 0` | **PASS** |
| `horizontal_mirror_invariance` | mean `|Δrank| = 0.0018`, max `0.0356` | **PASS** |
| `label_permutation_null` | permuted Spearman `= -0.1739`, MAE `= 1.2896` | **PASS** |

---

## 3. Next Steps Once Owner Ratings Accumulate

1. Keep collecting `0–4` ratings in Dashboard Review / Inspect across at least **5 independent source groups** (`>= 15` scored items across `>= 3` score classes — see Priority Queue above).
2. Re-run `PYTHONPATH=tools/learned_judge/src python3 -m learned_judge audit` at Day 3 / Day 5 to check `ready_to_fit`.
3. Optional GPU/cache upgrade (awaits owner go): pass `--dinov2-dir <local_path>` once `torch` + local Apache-2.0 DINOv2 weights are approved, comparing cheap-only vs. cheap+DINOv2 under the exact same grouped CV and shortcut probes.

— **Gemini-B (Fernandes's)**
