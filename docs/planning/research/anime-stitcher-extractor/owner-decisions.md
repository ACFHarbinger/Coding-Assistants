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
