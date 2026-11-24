# Topic 2 (`anime-stitcher-extractor`) Round 2 Research: Q11, a learned judge trained on the owner's ratings

- **Author:** Claude (Fernandes's), 2026-11-24. Research only: web pages read, nothing downloaded, installed or run against external services. Protected filter files untouched and not quoted.
- **Status:** proposals and evidence, not repo rules. Owner proposals are guidelines. The owner's eye stays the authority: any learned judge only advises, flags and ranks.
- **Inputs read:** `owner-decisions.md`, `round-1-plan.md`, `claude-review-summary.md`, `round-1-research-mistral.md` (Q8), `docs/planning/hardware/six-gpu-rig-plan.md`, and the verdict log (read-only).
- **Access date for every web claim:** 2026-11-24. Page text was read through a fetch tool that returns a summary of the page, so quotes are of the page text as that tool returned it. Where a page did not show a licence or number, the claim says so instead of filling the gap from memory.

## Executive proposals

1. **"RL agent as a judge" should be a reward model, not an RL agent.** The standard recipe is a preference or ordinal model (Bradley-Terry on pairs, or ordinal regression on 0-4) on top of frozen features. RL only appears downstream, if ever, as a policy that tunes stitcher parameters against the judge. That step is where reward hacking lives, so it comes last and stays optional.
2. **Start tiny and cheap.** With about 125 distinct rated items in the current log (and none yet rated 0-4), a judge can only be a cheap baseline: hand metrics plus a frozen-feature linear or tree model, with conformal abstention. Do not fine-tune a VLM until there are many hundreds of labels (this threshold is my inference, see 1.5).
3. **Build the vetoes first, as rules, outside the learned model.** The old stitcher failed because a metric (GT-SSIM) outranked a human and the human veto was one-directional. The learned judge must be allowed to lower an output's rank or flag it, and never to override an owner rating or a hard-negative veto upward.
4. **The most important test is a holdout of known failures** (duplicated limbs, torn faces, ghosting, seam steps). A judge that scores any of them above "maybe" has learned the wrong thing.
5. **Licences are mostly fine for the cheap path** (DINOv2 Apache-2.0, SigLIP Apache-2.0 per HF metadata, scikit-learn BSD-3, LightGBM MIT). Several famous judges are not safe to ship or even to use as dependencies (Q-Align repo has a non-commercial S-Lab licence file, OpenAI CLIP's card puts deployed use out of scope). The judge is a dev-time tool, not shipped in the game, which softens but does not remove the issue.

---

## Part 0. What the repo already has (local evidence)

- **Claim 0.1: The verdict log is small, 3-class, and has no 0-4 field.**
  - Source: `/home/pkhunter/RoguePlay-Data/media/verdicts.jsonl`, read by script on 2026-11-24 (read-only). Quote: first record keys are `ts, root, path, size, verdict, watched_all, note, worktree`.
  - Figures: 163 lines; 125 distinct (root, path) pairs; by root and verdict: clips reject 49 / maybe 10 / keep 6; concepts reject 39 / maybe 31 / keep 19; ui keep 9; 51 lines carry a non-empty note; timestamps span about 40 hours.
  - Confidence: high. Evidence level: project data, own count. Design: one rater (the owner), mixed content (clips, concept stills, UI), not stitch outputs.
  - Implication: it is about 65 clip verdicts and 89 concept verdicts, heavily skewed to reject, and not yet about stitching.
- **Claim 0.2: The owner is not perfectly self-consistent, which caps what any judge can reach.**
  - Source: same log. 24 of the 125 paths have more than one verdict line; in 7 of those the verdict differs between lines (my count; some may be deliberate re-reviews after a regenerate, since the log has no regeneration id).
  - Confidence: medium (cause of the flips not recorded). Evidence level: own count.
  - Implication: log a re-rating deliberately and flag intent, so test-retest agreement can be measured rather than guessed.
- **Claim 0.3: The old stitcher's metric inversion is documented, and it is exactly the risk for a learned judge.**
  - Source: `round-1-research-mistral.md` §8.1, quoting the Image-Toolkit report: "There has never been a human-rated coherence score in the loop." The same section records `human_coherence_veto` firing only when human ratings were loaded and finding the metric blind to a duplicated torso (test84: incoherent output beat the coherent one by +0.046 GT-SSIM). 97 tests: 10 asp_better / 45 simple_better / 41 comparable / 1 insufficient.
  - Confidence: high (verified by the earlier review). Evidence level: project report and source code, not peer-reviewed.
- **Claim 0.4: Hardware.** `six-gpu-rig-plan.md` describes today as 2x RTX 3090 Ti at x8/x4 and a planned six 3090-class cards (2x 3090, 2x 3090 Ti, 2 more) via a PCIe switch. Confidence: high. Evidence level: project doc. Implication: a LoRA on a 2-8B VLM or a ViT feature extractor fits on one 24 GB card; no multi-GPU is needed for anything in Stages 0-2.

---

## Part A. What a "learned judge" should be

### A1. Reward modelling from preferences and ratings

- **Claim 1.1: Learning a reward from human comparisons is an established method, and needed little feedback relative to environment interactions in the original work.**
  - URL: https://arxiv.org/abs/1706.03741. Title: Deep reinforcement learning from human preferences. Date: v1 12 Jun 2017, v4 17 Feb 2023.
  - Quote: the authors report needing human feedback on "less than one percent of our agent's interactions with the environment."
  - Confidence: high. Evidence: peer-reviewed paper (venue not read on the page). Design: RL tasks with simulated and real human feedback; I did not read the label counts, only the fraction. Do not read it as "a few labels are enough for an image judge".
- **Claim 1.2: The RLHF reward model is trained on ranked comparisons of outputs, the same shape as the owner's pairwise picks.**
  - URL: https://arxiv.org/abs/2203.02155. Title: Training language models to follow instructions with human feedback. Date: 4 Mar 2022.
  - Quote: RL from human feedback is run "using rankings of model outputs" (abstract). The page I read gave no reward-model size or comparison count.
  - Confidence: high on the method, no number available. Evidence: preprint.
- **Claim 1.3: Ordinal regression exists for ordered labels like 0-4 and avoids plain cross-entropy's loss of ordering.**
  - URL: https://arxiv.org/abs/1901.07884. Title: Rank consistent ordinal regression for neural networks with application to age estimation (CORAL). Date: v1 20 Jan 2019, v7 13 Nov 2020.
  - Quote: common losses "ignore the ordering between labels" and CORAL "aims to keep rank predictions monotonic".
  - Confidence: high. Evidence: peer-reviewed (Pattern Recognition Letters 2020, per the page). Design: age-estimation image benchmarks, not stitching.
  - Licence: not checked (method only; trivial to reimplement).
- **Claim 1.4: Bradley-Terry itself was not sourced.** I did not open a primary BT source. Treat "pairwise logistic loss on score difference" as the standard formulation, as used in the reward-model papers above and in HPSv3 (Claim 3.4), and mark it unverified from a primary page.
  - Confidence: low for any claim beyond the method name.
- **Claim 1.5 (inference, not sourced): label-count tiers.** I found no source stating how many labels a single-owner image judge needs. My reading of the evidence: tens of labels (below about 100) only support calibration of a hand-metric score or a linear map; low hundreds support a linear probe or small GBM with wide uncertainty; around a thousand or more are where fine-tuning a VLM starts to be defensible. Large public judges used 100k+ comparisons (Claims 3.1, 3.4), and the cheap calibration result in Claim 5.2 used a handful of examples on a pre-trained judge.
  - Confidence: low. Evidence level: reasoned inference from the cited scale gap.

### A2. Small-data methods

- **Claim 2.1: DINOv2 is built to give features that work without finetuning.**
  - URL: https://arxiv.org/abs/2304.07193. Title: DINOv2: Learning Robust Visual Features without Supervision. Date: v1 14 Apr 2023, v2 2 Feb 2024.
  - Quote: features that work "across image distributions and tasks without finetuning." The abstract page I read did not describe linear probing explicitly.
  - Confidence: medium for "frozen features are the intended use"; the linear-probe protocol numbers are in the body, which I did not open. Evidence: preprint.
- **Claim 2.2: A published aesthetic judge is a small network over frozen CLIP embeddings.**
  - URL: https://github.com/christophschuhmann/improved-aesthetic-predictor. Title: improved-aesthetic-predictor (README).
  - Quote: "a simple neural net that takes CLIP embeddings as inputs." Training data size not stated on the page.
  - Confidence: medium. Evidence: README. Licence read: Apache-2.0 (sidebar label; the licence text itself not opened).
- **Claim 2.3: LoRA trains a tiny fraction of parameters, which is why it is the small-data VLM option.**
  - URL: https://arxiv.org/abs/2106.09685. Title: LoRA: Low-Rank Adaptation of Large Language Models. Date: v1 17 Jun 2021, v2 16 Oct 2021.
  - Quote: "LoRA can reduce the number of trainable parameters by 10,000 times" versus full GPT-3 175B fine-tuning, and cuts GPU memory 3x.
  - Confidence: high. Evidence: preprint (venue not read). It says nothing about how few labels are safe.
- **Claim 2.4: Tree models are competitive on medium-sized tabular data, which fits "hand metrics -> verdict".**
  - URL: https://arxiv.org/abs/2207.08815. Title: Why do tree-based models still outperform deep learning on tabular data? Date: 18 Jul 2022.
  - Quote: "tree-based models remain state-of-the-art on medium-sized data," about 10K samples. Design: 45 tabular datasets.
  - Confidence: high for the finding, but the owner will have about 100-1000 rows, below the "medium" regime studied; at that size a regularised logistic model is at least as defensible. Evidence: preprint (venue not read).
- **Claim 2.5: Fitting a linear map on a judge's outputs with few examples is a published way to align a frozen judge to an individual rater.**
  - URL: https://arxiv.org/abs/2502.04997. Title: Aligning Black-box Language Models with Human Judgments. Date: 7 Feb 2025 (NAACL 2025 Findings).
  - Quote: "Our approach learns a linear mapping between the LLM's outputs and human judgments." It needs only "a small set of calibration examples"; the abstract reports 142% average agreement improvement across 29 tasks.
  - Confidence: medium. Evidence: peer-reviewed. These are text-LLM tasks, not images; the abstract does not say what the 142% is measured against, so do not read it as an absolute agreement level.

### A3. Public preference and quality judges (what exists, at what scale)

- **Claim 3.1: ImageReward was trained at 137k scale, on text-to-image, not on animation or stitching.**
  - URL: https://arxiv.org/abs/2304.05977. Title: ImageReward: Learning and Evaluating Human Preferences for Text-to-Image Generation. Date: v1 12 Apr 2023, v4 28 Dec 2023.
  - Quote: the annotation pipeline "collects 137k expert comparisons to date." It also proposes ReFL, tuning a diffusion model against the scorer.
  - Confidence: high. Evidence: preprint (venue not read). Licence: code Apache-2.0 (repo sidebar, and raw LICENSE opened: "Apache License Version 2.0"); the HF model card for THUDM/ImageReward states Apache-2.0. Commercial use permitted by the licence text. Note the data derive from DiffusionDB prompts and images; I did not read the dataset's own terms.
- **Claim 3.2: HPS v1 and PickScore show preference classifiers beat CLIP similarity at predicting humans.**
  - URLs: https://arxiv.org/abs/2303.14420 (Human Preference Score, 25 Mar 2023, ICCV 2023) and https://arxiv.org/abs/2305.01569 (Pick-a-Pic, 2 May 2023).
  - Quotes: "HPS outperforms CLIP in predicting human choices"; PickScore "exhibits superhuman performance on the task of predicting human preferences." Neither page gave a dataset size or accuracy figure.
  - Confidence: medium (abstract-level only). Evidence: peer-reviewed / preprint. Licence: PickScore code MIT (repo sidebar); the model card for PickScore_v1 had no licence field ("empty or missing yaml metadata"), so weight licence is unknown; it was fine-tuned from CLIP-H. The Pick-a-Pic dataset page returned HTTP 401, so dataset terms were not read. HPSv2 code Apache-2.0 (raw LICENSE opened); HPSv2 weights page and dataset gave 401 or no licence, so weight terms not verified. Verdict: code reusable, weights unverified, do not depend on them.
- **Claim 3.3: Q-Align reaches state of the art by training an LMM on text-defined rating levels, matching the owner's 0-4 labels.**
  - URL: https://arxiv.org/abs/2312.17090. Title: Q-Align: Teaching LMMs for Visual Scoring via Discrete Text-Defined Levels. Date: 28 Dec 2023.
  - Quote: "we propose to emulate this subjective process and teach LMMs with text-defined rating levels instead of scores." Reported better than direct-score variants.
  - Confidence: high for the design idea. Evidence: preprint (venue not read). Licence: conflicting. The GitHub repo (https://github.com/Q-Future/Q-Align) lists `LICENSE` and `S-Lab-LICENSE`, and the raw `LICENSE` opens with "S-Lab License 1.0 ... Redistribution and use for non-commercial purpose in source and binary forms". The HF card for q-future/one-align says "License: mit". The model is built on modified mPLUG-Owl2 code (README). I did not read mPLUG-Owl2's or its Llama base's terms. Verdict: **treat as non-commercial until the conflict is resolved; use the idea, not the code or weights.**
- **Claim 3.4: HPSv3 moves to a VLM preference model with an uncertainty-aware ranking loss, trained on 1.17M pairwise comparisons.**
  - URL: https://arxiv.org/abs/2508.03789. Title: HPSv3: Towards Wide-Spectrum Human Preference Score. Date: v1 5 Aug 2025, v2 22 Aug 2025 (ICCV 2025).
  - Quote: the dataset has "1.08M text-image pairs and 1.17M annotated pairwise comparisons."
  - Confidence: high. Evidence: peer-reviewed. Licence: not read (repo and weights not opened in this run). Note the scale: about four orders of magnitude above anything the owner can label.
- **Claim 3.5: VideoScore predicts five video-quality dimensions with a regression head, on 37.6K videos.**
  - URL: https://arxiv.org/abs/2406.15252. Title: VideoScore: Building Automatic Metrics to Simulate Fine-grained Human Feedback for Video Generation. Date: v1 21 Jun 2024, v3 14 Oct 2024.
  - Quote: VideoFeedback has "human-provided multi-aspect score over 37.6K synthesized videos"; Spearman 77.1 with humans on VideoFeedback-test.
  - Confidence: high. Evidence: preprint (venue not read). Licence: HF model card TIGER-Lab/VideoScore: "released under Apache-2.0"; GitHub code MIT (sidebar). Built on Mantis-8B-Idefics2 or Qwen2-VL (card), whose own terms I did not read for Mantis. Domain: generated realistic video, not 2D anime stitching.
- **Claim 3.6: VBench breaks video quality into 16 dimensions and validates each against human preference annotations.**
  - URL: https://arxiv.org/abs/2311.17982. Title: VBench: Comprehensive Benchmark Suite for Video Generative Models. Date: 29 Nov 2023.
  - Quote: annotations meant to "validate our benchmarks' alignment with human perception." Dimensions include motion smoothness and temporal flickering.
  - Confidence: medium (licence and per-dimension correlations not read). Evidence: preprint (venue not read). Useful as a checklist of what to measure; not an anime judge.
- **Claim 3.7: Learned deep-feature perceptual metrics beat PSNR/SSIM on human similarity judgments, but are similarity, not coherence, metrics.**
  - URL: https://arxiv.org/abs/1801.03924. Title: The Unreasonable Effectiveness of Deep Features as a Perceptual Metric (LPIPS). Date: v1 11 Jan 2018.
  - Quote: "perceptual similarity is an emergent property shared across deep visual representations."
  - Confidence: high. Evidence: preprint (venue not read). Combined with Mistral Q8 (a similarity metric cannot see a duplicated limb), a similarity score is a feature to feed the judge, not the judge. Dataset size not on the page.
- **Claim 3.8: There is no anime-specific, stitch-specific or animation-coherence preference dataset that I could find.** A search for anime image-quality datasets returned general AIGC sets: AGIQA-1K (arXiv 2303.12618, 22 Mar 2023) has 1,080 AI-generated images with a subjective experiment, and its abstract lists no anime subset. Confidence: medium (negative result; search engine only). Evidence: search results plus one abstract. Consequence: public judges transfer poorly by default, which is the case for building the owner's own.

---

## Part B. Calibration, abstention, and what overfitting looks like

- **Claim 4.1: Conformal prediction gives distribution-free set guarantees, so a judge can say "unsure" with a stated coverage.**
  - URL: https://arxiv.org/abs/2107.07511. Title: A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification. Date: v1 15 Jul 2021, v6 7 Dec 2022.
  - Quote: the sets "possess explicit, non-asymptotic guarantees" and contain the truth with a user-chosen probability, such as 90%; the tutorial covers distribution shift and models that abstain.
  - Confidence: high. Evidence: tutorial/preprint. The guarantee assumes the calibration and test items are exchangeable. That assumption is the weak spot here: items from a new stitcher version or new shot types are shifted, so the guarantee should be treated as optimistic. I did not read the page text on exchangeability, this is my statement.
- **Claim 4.2: Conformal intervals on VLM judges were wide, task-dependent, and narrower with cleaner multi-annotator labels.**
  - URL: https://arxiv.org/abs/2604.25235. Title: VLM Judges Can Rank but Cannot Score: Task-Dependent Uncertainty in Multimodal Evaluation. Date: v1 28 Apr 2026, v2 29 Apr 2026.
  - Quote: intervals span "about 40% of the score range for aesthetics and natural images" and about 70% for chart/maths; on a clean multi-annotator benchmark intervals were 4.5x narrower. Design: 3 judges, 14 task categories.
  - Confidence: medium (one preprint, recent, single read of the abstract). Evidence: preprint. Implication for a single-rater setup: noisy single-annotator labels give wide intervals, so expect the judge to be good for ranking and flags, poor for absolute scores. The page says "ranking-scoring decoupling".
- **Claim 4.3: Shortcut learning is the general mechanism behind a judge that "learned the wrong thing".**
  - URL: https://arxiv.org/abs/2004.07780. Title: Shortcut Learning in Deep Neural Networks. Date: v1 16 Apr 2020, v5 21 Nov 2023 (Nature Machine Intelligence).
  - Quote: "Shortcuts are decision rules that perform well on standard benchmarks" but fail under more demanding conditions.
  - Confidence: high. Evidence: peer-reviewed perspective, not an experiment. In this repo a likely shortcut is image source or resolution (clips vs concepts), file size, or brightness, since the log is mixed and skewed to reject.
- **Claim 4.4: LLM/VLM judges carry position, verbosity and self-enhancement biases.**
  - URL: https://arxiv.org/abs/2306.05685. Title: Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. Date: v1 9 Jun 2023, v4 24 Dec 2023.
  - Quote: strong judges reach "over 80% agreement" with human preferences, on par with human-human agreement; listed biases include position bias.
  - Confidence: high for the text domain. Evidence: peer-reviewed (NeurIPS 2023 Datasets and Benchmarks, per the page). Not a vision result. Disagreement: Claim 4.2 says calibrated VLM judges rank well but score badly; this one says agreement is fine. They are consistent only if "agreement" means pairwise ranking.
  - Mistral's Q8 already proposed a Qwen2-VL pairwise veto. Position bias is the reason to run both orders.

---

## Part C. Active learning, overoptimisation and reward hacking

- **Claim 5.1: Active selection of which pairs to label improves label efficiency in reward modelling, using classical experimental design on the last linear layer.**
  - URL: https://arxiv.org/abs/2502.04354. Title: Reviving The Classics: Active Reward Modeling in Large Language Model Alignment. Date: 4 Feb 2025 (ICML 2025 as "Active Reward Modeling").
  - Quote: "incorporating cross-prompt comparisons in active reward modeling significantly enhances labeling efficiency." Selection favours pairs that explore the representation space with moderate reward differences.
  - Confidence: medium. Evidence: peer-reviewed. Design: LLMs 2B-8B, 2 datasets, 8 scoring algorithms (from the search snippet, not the fetched page). Text domain; assumes a decent frozen feature space, which a DINOv2/SigLIP probe has.
  - Disagreement on method: a 2026 preprint (arXiv 2602.01581, seen in search results only, not opened) argues G- and D-optimality may not suit preference learning. I did not verify it.
- **Claim 5.2: Overoptimising a learned reward hurts the true objective; ensembles and a KL penalty reduce this.**
  - URLs: https://arxiv.org/abs/2210.10760 (Gao, Schulman, Hilton, 19 Oct 2022) and https://arxiv.org/abs/2310.02743 (Coste et al., v1 4 Oct 2023, ICLR 2024).
  - Quotes: "optimizing its value too much can hinder ground truth performance"; conservative ensemble objectives for best-of-n "practically eliminates overoptimization," with a synthetic setup adding 25% label noise.
  - Confidence: high on the direction, medium on transfer. Evidence: preprints / ICLR 2024. Design: synthetic gold-reward-model setups in language, not human raters in vision. Gao et al. also find the effect depends on dataset size and reward-model size.
  - Implication: any Stage 3 policy search should use best-of-n selection (not gradient RL), an ensemble of at least 3-5 probes, early stopping on a held-out owner check, and a cap on how far parameters move from the current defaults.
- **Claim 5.3: Reward hacking is formally unavoidable for any non-trivial proxy over all stochastic policies.**
  - URL: https://arxiv.org/abs/2209.13085. Title: Defining and Characterizing Reward Hacking. Date: v1 27 Sep 2022, v2 5 Mar 2025.
  - Quote: over all stochastic policies "two reward functions can be unhackable together only if one is constant."
  - Confidence: high. Evidence: preprint (theory). It says hacking is a risk to design for; it does not say how large it is for a 6-parameter stitcher.
- **Claim 5.4: Preference models have been used as the optimiser's target in image generation (ReFL, CoHP), with caveats.**
  - ImageReward (Claim 3.1) tunes diffusion with ReFL; HPSv3 (Claim 3.4) picks the best image per step with an iterative method. Both authors report gains "in a human-aligned way", per the abstracts only. Confidence: medium. The sources are the authors' own evaluations, so there is a conflict of interest and no independent check was read.
- **Disagreement to keep:** the generator-tuning literature (3.1, 3.4) presents optimising against a learned judge as working; the overoptimisation literature (5.2, 5.3) shows the gain turns negative past a point. Both are right: the question is where the turn happens, and that needs the owner's holdout (Part D), not a paper.

---

## Part D. Failure modes from the repo's history and how to guard against them

Everything in this part is a design proposal; sources are Part 0 and Part B.

1. **Vetoes sit outside the learned model.** Hard no-reference vetoes from Mistral Q8 (periodic ghost, non-periodic duplication scan, line-art fracture, seam step) run first. A veto trip caps the output at "reject" for ranking purposes, whatever the judge says. The judge may add a "flag" but must never remove a veto. This is the fix for the old one-directional human veto: the owner can override in either direction, and the log records it.
2. **The owner's rating is a hard override in both directions.** Judge score is shown next to the owner's score during review only after the owner has clicked (to avoid anchoring), and is never used to auto-accept anything.
3. **Hard-negative set from known failures.** Build a fixed set (suggest 30-60 items) of known-bad stitch outputs: duplicated limbs and torsos (Image-Toolkit test07/53/84 class), torn faces, ghosting, seam steps, plus synthetic ones generated with the Q8 synthetic suite where ground truth is known. Rules: held out of all training; the judge is scored on whether every one lands in the bottom bucket. Also keep a **matched-pair set**: the same sequence stitched well and badly, to prove the judge looks at defects and not at content or resolution.
4. **Holdouts that reveal the wrong thing learned.**
   - Split by **source clip and by character/scene**, never by image (neighbouring frames leak).
   - A **leave-one-stitcher-version-out** split: train on versions 1..n-1, test on n.
   - **Shortcut probes:** correlate the judge's score with file size, resolution, mean brightness, and aspect ratio; any |rho| above the owner's own ratings' correlation with those is a warning (Claim 4.3).
   - **Counterfactual tests:** paste a duplicated limb into a good output; score must drop. Blur or downscale a good output; the judge should not rate it above the sharp one.
   - **Metric inversion check:** keep GT-SSIM, LPIPS and DISTS as columns; the judge must beat them on rank correlation with the owner on the holdout, and the report must say where each disagrees (the test84 pattern).
   - **Test-retest ceiling:** re-rate about 20 items a week apart (cf. Claim 0.2); the judge cannot be expected to agree with the owner more than the owner does with themselves.
5. **Do not ask the judge for absolute scores.** Claims 4.2 and 4.4 point to ranking and flagging as the reliable uses. Report Spearman and pairwise accuracy, and abstain (conformal) when the interval spans two or more rating levels.

---

## Part E. Staged plan sized for one owner

**Stage 0 (no model; do now).** Use the existing dashboard.
- Add the 0-4 coherence scale for stitch outputs next to keep/maybe/reject; keep a one-line note field (already there; 51 of 163 verdicts have notes).
- Per sitting: **10-15 items, under 10 minutes**, then stop. Randomise order; mix known-good, known-bad and duplicates (re-ratings).
- Log per verdict: item id and content hash, stitcher version and parameters, rating, timestamp, time spent, `watched_all`, session id, whether the item is a deliberate re-rating, and which defect tags apply (free list: duplicate, tear, ghost, seam step, other). Do not log judge scores at this stage.
- Target about 150-300 stitch items across 10-20 short sessions. Reserve about 40 as an untouched final test and the hard-negative set.
- Success: test-retest agreement measured (item above); label counts per rating level (no empty bucket).

**Stage 1 (baseline, after about 150 labels).**
- Features: the hand metrics already in Image-Toolkit/Q8 (seam step, line-art fracture, duplication scan, GT metrics where available) plus frozen embeddings (DINOv2 and/or SigLIP; Part F).
- Models: regularised ordinal or logistic regression, a small GBM on hand metrics only, and a probe on embeddings. 5-fold grouped cross-validation (by clip), conformal abstention, bootstrap ensembles.
- Success looks like: beats a "predict the majority class (reject)" baseline, which matters because the log is about 70-75% reject in clips; beats every single hand metric on Spearman against the owner; passes the hard-negative set; and its disagreements with the owner are readable (shown as heatmaps in the Q10 tools). If it only matches the majority baseline, stop: the data are not enough yet.

**Stage 2 (active learning, after about 300 labels).**
- Ask the owner to rate the items the ensemble disagrees on or the interval is widest for, plus 20% random items (to keep the estimate honest and to detect drift). Keep a hard cap of 15 per session. Surface the judge's top "flags" as a review queue instead of a full-set rating chore.
- Success looks like: same holdout accuracy with fewer labels than random order (needs a small simulated comparison on the existing labels first, to check before trusting Claim 5.1 in this domain).

**Stage 3 (optional, only if Stage 1-2 succeed).**
- Policy tuning: best-of-n or Bayesian search over the stitcher's few parameters, with the judge plus vetoes as the objective, ensemble-pessimistic score (Claim 5.2), and the owner reviewing the final top-k.
- Stop rules: the owner's holdout score stops improving, the shortcut probes fire, or the hard-negative set slips. Plain RL with a neural policy is not recommended at this label count.

**What to hold out, always:** the hard-negative set, the matched pairs, a final 40-item owner-rated test never used in selection, and the most recent stitcher version.

---

## Part F. Licences and compute (code AND weights)

| tool / model | code licence (read) | weights licence (read) | commercial use | compute |
| --- | --- | --- | --- | --- |
| DINOv2 | Apache-2.0 (README: "DINOv2 code and model weights are released under the Apache License 2.0") | Apache-2.0 (same sentence; HF `facebook/dinov2-base` metadata "apache-2.0"). Note: XRay-DINO and Cell-DINO weights in the same repo are non-commercial research | Yes for main DINOv2 | Features on one 3090 Ti; no training |
| DINOv3 | not read | gated HF; "DINOv3 License" read from Meta page: grant of a "non-exclusive, worldwide, non-transferable and royalty-free limited license"; requires "Built with DINOv3" notice if distributing; prohibits military, nuclear, espionage and weapons uses; terms can change | Apparently yes, not explicitly stated; I did not see an adult-content restriction in the summary I read, but I read it through a summariser, so a human read of the full text is needed before use. Registration-gated, so it falls under the owner's "read terms first" rule | One GPU |
| SigLIP (so400m-patch14-384) | not read (big_vision) | HF metadata "apache-2.0"; card has no extra terms | Yes per metadata | One GPU |
| OpenAI CLIP | MIT (raw LICENSE, "Copyright (c) 2021 OpenAI") | Card (openai/clip-vit-large-patch14) states "Any deployed use case of the model - whether commercial or not - is currently out of scope"; no licence field on the page | Code MIT yes; weights: a research-use statement conflicts with a game dependency, so avoid | One GPU |
| open_clip | MIT (raw LICENSE, Gabriel Ilharco et al.) | varies per checkpoint, none read on the repo page | Code yes; check each checkpoint | One GPU |
| ImageReward | Apache-2.0 | Apache-2.0 (HF card) | Yes by licence text | One GPU, text-to-image, poor domain fit |
| PickScore | MIT (sidebar) | unknown (no licence field); built from CLIP-H | Unverified for weights | One GPU |
| HPSv2 | Apache-2.0 (raw LICENSE) | not read (gated page 401) | Unverified for weights and data | One GPU |
| Q-Align / OneAlign | repo has S-Lab License 1.0, non-commercial ("Redistribution and use for non-commercial purpose") | HF card says MIT; conflict | **Treat as non-commercial** | 7B-class VLM; one 24 GB card for inference |
| VideoScore | MIT (sidebar) | Apache-2.0 (HF card); base Mantis-8B-Idefics2 or Qwen2-VL, Mantis terms not read | Yes for these files; check base | 8B BF16, about 16 GB weights; fits a 3090 Ti for inference, LoRA tight |
| Qwen2-VL-7B-Instruct | Apache-2.0 (repo sidebar) | Apache-2.0 (HF card) | Yes | LoRA on one 24 GB card plausible, not tested here |
| Qwen2.5-VL-7B-Instruct | not read | Apache-2.0 (HF card for 7B); the card does not state 3B or 72B licences | Yes for 7B | as above |
| PEFT | Apache-2.0 (sidebar) | n/a | Yes | n/a |
| scikit-learn | BSD-3-Clause (README) | n/a | Yes | CPU |
| LightGBM | MIT (README line) | n/a | Yes | CPU |

- Licence status labels: "read" means seen on the page or raw LICENSE as returned by my fetch tool; GitHub sidebar labels are not full licence texts and are noted as such.
- The judge is a development-time tool, not shipped in the game, so many distribution clauses (attribution, redistribution) do not bind the shipped product. Models whose terms I could not read should still not be used for training data generation without reading them.
- **Compute:** Stages 0-2 are CPU or one RTX 3090 Ti (feature extraction on a few hundred images is minutes). A LoRA on a 7-8B VLM is the only step near the 24 GB limit. The planned six-GPU rig is not needed for Q11 and should not be a reason to scale the judge up before the labels exist.

---

## Disagreements and open tensions (both sides)

- **Fine-tune a VLM vs probe frozen features.** Q-Align and VideoScore show VLM-based scoring beating older metrics at 10K-100K+ labels (Claims 3.3, 3.5); the small-label calibration paper (Claim 2.5) and the conformal paper (Claim 4.2) suggest that, at tens to hundreds, a linear map plus uncertainty is safer. Nothing I read tests this on a single rater.
- **Judge for ranking vs for scoring.** Claim 4.2 (rank but not score) vs Claim 4.4 (80% agreement). See the note there.
- **Optimise against a judge.** Generator-side papers report gains (3.1, 3.4); overoptimisation papers report a turn past which the true score falls (5.2, 5.3).
- **Active learning.** Positive for LLM reward models (5.1); open theoretical dispute on the selection criterion (seen only in search results). The domain here (images, one rater) is untested.

## What could not be found

- A source stating how many labels a single-rater image or animation judge needs (tens/hundreds/thousands). The tiers in 1.5 are inference.
- Any anime-specific, stitch-specific or 2D-animation-coherence preference dataset or judge.
- Primary source for Bradley-Terry (not opened).
- Weights and dataset licences for PickScore weights, Pick-a-Pic data, HPSv2 weights, HPDv2 (401 errors or missing fields); HPSv3 and DINOv3 repo licence; SigLIP code licence; Mantis licence; mPLUG-Owl2/Llama-2 terms behind Q-Align.
- Body-text numbers: ImageReward/HPS/PickScore accuracies, DINOv2 linear-probe results, LPIPS judgment count (the fetch tool saw abstracts only).
- Any evidence on single-annotator judges specifically (the search returned only multi-annotator or text-task work).
- Dashboard internals (how a 0-4 field would be added); not inspected.

## Self-check (random 10 claims re-opened)

Re-opened on 2026-11-24 through different URLs than the first read (export.arxiv.org abstract pages, raw GitHub files), because the arXiv PDFs came back as unreadable binary. Ten claims checked, all confirmed:

| claim | source re-opened | result |
| --- | --- | --- |
| 1.1 | export.arxiv.org/abs/1706.03741 | confirmed: "less than one percent of our agent's interactions" |
| 2.4 | export.arxiv.org/abs/2207.08815 | confirmed: "tree-based models remain state-of-the-art on medium-sized data"; 45 datasets |
| 3.5 | export.arxiv.org/abs/2406.15252 | confirmed: over 37.6K videos from 11 generators; Spearman 77.1 |
| 4.1 | export.arxiv.org/abs/2107.07511 | confirmed: "explicit, non-asymptotic", 90% example; exchangeability not re-read (my own statement, labelled so) |
| 4.2 | export.arxiv.org/abs/2604.25235 | confirmed: ~40% / ~70% / 4.5x; 3 judges, 14 categories |
| 5.2 | export.arxiv.org/abs/2310.02743 | confirmed: 25% label noise, "practically eliminates overoptimization", up to 70% (BoN) |
| 5.3 | export.arxiv.org/abs/2209.13085 | confirmed (exact wording: "two reward functions can only be unhackable if one of them is constant") |
| 2.5 | export.arxiv.org/abs/2502.04997 | confirmed; one correction made: the abstract gives no baseline for the 142%, text fixed |
| Part F DINOv2 | raw dinov2 README | confirmed: "DINOv2 code and model weights are released under the Apache License 2.0" |
| 3.3 Q-Align licence | raw S-Lab-LICENSE | confirmed: "S-Lab License 1.0", "Redistribution and use for non-commercial purpose" |

Other corrections made after writing: venue labels that I had added from memory and not read on any page were removed or marked "venue not read". Claim 5.1's "8 scoring algorithms, 2 datasets" comes from a search snippet, not the fetched page, and is labelled so. Not re-checked: the licence rows for PickScore, HPSv2, ImageReward, VideoScore and the DINOv3 summary (single read each; the DINOv3 grant text came through a summariser and needs a human read).
