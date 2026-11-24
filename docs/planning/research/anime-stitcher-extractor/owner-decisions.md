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

### Third follow-up (2026-11-24): the licence history confirms the owner's point

Owner (chat): the CC BY-NC-SA licence "is in the Git history". Claude read the repository history through the GitHub API and the files at specific commits:

- `24d8b00e` (2021-12-06, "Create LICENSE"): the file says the work "is licensed under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License" (full CC text; NonCommercial = "not primarily intended for or directed towards commercial advantage or monetary compensation"; no research-use clause).
- `ccac8043` (2026-04-09), message "chore: change CC license to PolyForm Noncommercial License 1.0.0": the licence changed to PolyForm Noncommercial 1.0.0.
- PyPI upload dates: every release through 0.1.15.post2 (2026-03-18) predates that commit, so by date those releases were published under CC BY-NC-SA 4.0 (inferred from dates; package contents were not inspected). Only 0.1.16 (2026-07-08) is shown with the PolyForm licence in its metadata.
- `LICENSE-S-Lab` (S-Lab License 1.0, a separate BSD-style non-commercial file added 2023) covers "applicable components"; for commercial use it says to contact the contributors.

Consequences, as a reading and not legal advice: the earlier Q10 review called pyiqa "not usable" because it only read the current licence. That was incomplete. An older release (0.1.15.post2 or earlier) falls under CC BY-NC-SA 4.0, whose NonCommercial test is purpose-based (see the second follow-up), which supports the owner's reading for internal research that is not primarily directed at commercial advantage or money. Points to check before relying on it: (1) which release we would pin, and that the weights and any S-Lab or CLIP-licensed components are separate licences with their own terms; (2) CC BY-NC-SA 4.0 adds attribution and ShareAlike; (3) whether the CC grant continues for copies obtained under it after the maintainer changed the licence (CC states that its licences are irrevocable as long as the licensee complies; confirm with a legal read if it matters); (4) the same purpose-based grey area remains for tuning shipped output against the scores, so keep pyiqa out of any shipped path.

The Q10 research file's licence verdict for pyiqa should be read as: current releases PolyForm Noncommercial (purpose limited), releases through 0.1.15.post2 CC BY-NC-SA 4.0. The summary table in `claude-review-summary.md` ("Not for a shipped game: pyiqa") is still correct for shipping, and wrong to read as "cannot be used for research".

## Addendum (2026-11-24): custom metrics (Q12)

Owner (chat): "We can also research how to create our own metrics that align with our objectives." Recorded as new question **Q12: designing our own metrics**, aligned with the project's objectives (clean stitched backgrounds, usable training frames, identity-faithful animation clips, readable attacks) and with the owner's ratings. It builds on Q8 (benchmark and veto-style gates), Q10 (existing metrics and Inspect view) and Q11 (a learned judge). Metrics we write ourselves also avoid the licence questions of third-party metric packages. Guidelines only; the owner's eye stays the authority.

## Addendum (2026-11-24): OpenPose commercial licence, and research use of non-commercial tools

Owner (chat): OpenPose "has a commercial license from CMU", and the other tools the Q12 file marks as not usable (non-commercial research licences) "can be used for research also".

Recorded stance (guideline, owner decides):
- **OpenPose:** the repository `LICENSE` read on 2026-11-24 is titled "ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY" and grants a licence "for noncommercial research purposes". It contains no commercial offer, contact or fee text, and it does not say whether pretrained weights are covered. A commercial licence from CMU is the owner's statement; Claude has not seen its terms. If the project wants OpenPose in a shipped path, the commercial licence terms (price, term, what it covers including weights) must be read and recorded first. Until then OpenPose is a research-only tool. (DWPose, already used by the clip guides, has its own licence status, still to be read.)
- **Other non-commercial research tools** (CoTracker CC BY-NC, pyiqa older releases, S-Lab-licensed components, and similar): usable for internal research and experiments under the purpose test discussed above, never in a shipped path, with each licence's text read and noted before first use. AGPL/GPL code (Bizarre Pose Estimator, Overmix, dandere2x) is run only as a separate research program or reimplemented from papers.
- The Q12 shortlist is therefore split into "research-time detectors" (any of the above) and "shippable-path detectors" (permissive licences or our own code); only the second kind is allowed to become a hard gate in tools the game ships or depends on.

### Follow-up (2026-11-24): OpenPose commercial terms, as quoted by the owner

Owner supplied this text (not read by Claude from its source; the licence is separate from the repository): "OpenPose, developed by Carnegie Mellon University, is licensed for academic and non-profit, non-commercial research use only under its own proprietary license agreement. Commercial use requires a separate non-exclusive commercial license negotiated through CMU's technology transfer office (FlintBox), which entails a non-refundable $25,000 USD annual royalty and explicitly prohibits use in the field of Sports."

Recorded consequences (guideline): this resolves the earlier gap (the repository `LICENSE` has no commercial text because the commercial route is a separate CMU/FlintBox agreement). A shipped-path use would cost a non-refundable USD 25,000 per year, so unless a clear need appears, OpenPose stays research-only and any detector the game depends on uses our own code or permissively licensed tools. The "Sports" exclusion does not affect this project. Next time the terms matter, read the FlintBox page itself, including whether pretrained weights are covered.
