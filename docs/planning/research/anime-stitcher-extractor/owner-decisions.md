# Owner decisions, anime stitcher research (recorded by Claude, 2026-11-24)

Status: a record of what the owner answered in the dashboard note "Research review: five decisions" (2026-11-24). Not a repo rule; rules live in AGENTS.md.

| question | owner's answer |
| --- | --- |
| What next? | Finish Topic 2: the four missing critiques, the synthesis, then a short Round 2 on the open items. |
| Licence strictness | Allow free-registration licences such as the Project Registration License (EfficientLoFTR, MatchAnything) **if the terms are read first**. |
| Legal read on GPL ideas (Overmix) | No: use the ideas, write our own code. |
| Benchmark first? | Yes: synthetic pans, zooms, flat backgrounds and moving characters, plus the owner's 0-4 ratings, before any stitcher code. |
| Main purpose | Getting training frames for a character or style adapter; reusing existing anime clips as references. |

Free-text addition (owner's words): "Research as far as you can, you can also search for additional fiable anime metrics online, visualization and analysis tools (like showing pixel values of an image, visualizing heatmaps and intermediate outputs like edges detected, comparing various images visually and by metrics, etc.), the possibility of training our own RL agent as a judge on my reviews of the benchmarks, and more."

## What this adds to the plan

- **Q10 (new): reliable anime-specific quality metrics, plus visualization and analysis tools.** Pixel inspector, difference and heatmap views, intermediate outputs (edges, masks, flow, correlation surfaces), side-by-side compare with metrics. Prefer tools that fit the existing dashboard (Review screen, Editor) or run as small local web or notebook tools.
- **Q11 (new): a learned judge trained on the owner's reviews.** Reward-model or preference-learning options (including an RL-style agent) fit on the owner's 0-4 ratings and keep/maybe/reject verdicts, how much labelled data is enough, calibration, how it avoids the old metric inversions, and how it can only advise, never replace the owner (the owner's eye stays the authority).
- **Licence handling:** a registration-gated licence is no longer an automatic block. The terms must still be read from the licence text and recorded (what registration involves, whether commercial use is covered, whether weights have a separate licence).
- **Benchmark design (Q8) moves first** in the build order.

## Addendum (2026-11-24): pyiqa for research

Owner (chat): "We can still use pyiqa for research though." Recorded as: pyiqa / IQA-PyTorch (PolyForm Noncommercial 1.0.0) may be used for **internal research and experiments** (computing and comparing metrics on our own images). Conditions Claude records, not rules:

- Nothing from pyiqa (code or its bundled model weights) goes into the shipped game, the shipped tools, or any product code path. Reimplement any metric we decide to keep from its paper or a permissively licensed library.
- The licence's "noncommercial purpose" wording is the owner's call to apply to a commercial studio's research. This note is not legal advice; if there is doubt, the owner can ask for a legal read.
- Installing pyiqa and downloading its weights still needs an explicit owner go at the moment we do it (no install has happened).
- Individual metric weights inside pyiqa carry their own licences; check each one before use.

### Follow-up (2026-11-24): owner's reading vs the licence text

Owner (chat): pyiqa "allows research use for for-profit entities, as long as the use is not for a commercial related endeavor (e.g., training an internal model that generates no revenue is allowed)."

Claude read the PolyForm Noncommercial 1.0.0 text (raw GitHub file, HTTP 200; quotes limited to short phrases): "Any noncommercial purpose is a permitted purpose."; Personal Uses: "Personal use for research, experiment, and testing for the benefit of public knowledge," "without any anticipated commercial application"; Noncommercial Organizations: charitable, educational, public research organizations and similar, "regardless of the source of funding". The listed organizations do not include for-profit companies.

What the text supports: research with no anticipated commercial application is a permitted purpose. What it does not clearly support: a company using it to evaluate or tune pipelines for a product it will sell (the stitcher exists to produce training frames for the game's art). That reading is not legal advice. Safe uses under either reading: studying how metrics behave on public or sample images, writing the metric-selection write-up. Uses to avoid until the owner has a legal read or a written permission from the authors: running pyiqa as part of the stitcher benchmark gate, or tuning anything shipped against its scores. Alternative that avoids the question: reimplement the few metrics we keep (most are short formulas or sit in permissively licensed libraries such as scikit-image, OpenCV, DISTS (MIT), LPIPS (BSD-2), FLIP (BSD-3)).

### Second follow-up (2026-11-24): the CC BY-NC-SA 4.0 definition

Owner (chat): the licence in question is adapted from CC BY-NC-SA 4.0 (legalcode.en). Claude re-read the sources. Findings:

- The pyiqa repo's own `LICENSE` file is PolyForm Noncommercial 1.0.0 (title and Required Notice read). Its README says the work is under PolyForm Noncommercial "and the NTU S-Lab License ... for applicable components"; it does not say which components. The repo also lists `LICENSE-S-Lab` and `LICENSE-OpenAI-CLIP`.
- `LICENSE-S-Lab` ("S-Lab License 1.0") grants "Redistribution and use for non-commercial purpose"; it does not define the term, and says for commercial use "please contact the contributor(s)". The file itself does not say it was adapted from CC BY-NC-SA. The owner may be looking at a different component's licence (several metric model repos carry their own); Claude has not seen that file.
- CC BY-NC-SA 4.0, Section 1: NonCommercial means "not primarily intended for or directed towards commercial advantage or monetary compensation." Under that definition the owner's reading is much stronger: internal research that is not primarily directed at commercial advantage or money can be NonCommercial even when the user is a for-profit entity. It is a purpose test, not an entity test. Note it also has ShareAlike (adaptations must use the same licence) and attribution.
- So the answer depends on which licence governs which metric: PolyForm (repo code) vs S-Lab (undefined term) vs CC BY-NC-SA-derived (the owner's reading). Both PolyForm and CC turn on purpose, and tuning the stitcher that produces the game's art is the grey area under either.

Recorded stance (guideline, owner decides): research on metric behaviour is fine under every reading; running a metric inside the stitcher's benchmark gate or tuning shipped output against it should be checked per metric (read the licence of that metric's weights/code) before use. A per-metric licence table is the right deliverable; Round 2 Q10 follow-up should produce it for the metrics we actually want.
