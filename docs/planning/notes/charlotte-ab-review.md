# Charlotte adapter spike: review the A/B samples (mechanics-only)

Status: advisory scores and samples for the owner. Nothing here is a keeper. Write-up: `pipeline/data/generation/lora/dataset/charlotte-ab/RESULTS.md`.

**Where the images are:** Review and Inspect root `concepts`, folder `charlotte-adapter-spike/` (main checkout, 66 files, about 91 MB, not committed to git). Rate each one with the verdict and the 0-4 score.

- Start with the three contact sheets, one per seed (rows = the 7 probes, columns = base | A full set | B curated): `contact-seed11.png`, `contact-seed22.png`, `contact-seed33.png`.
- Then compare pairs in Inspect (open each link in the dashboard; they use worktree `main`):
  - Arm A vs arm B, probe 1 (recall): `#/inspect?a=concepts:charlotte-adapter-spike/a__p1-recall__11.png&b=concepts:charlotte-adapter-spike/b__p1-recall__11.png&worktree=main`
  - Arm A vs arm B, probe 4 (close-up): `#/inspect?a=concepts:charlotte-adapter-spike/a__p4-closeup__11.png&b=concepts:charlotte-adapter-spike/b__p4-closeup__11.png&worktree=main`
  - Bleed control, base vs arm A (probe 6, no trigger): `#/inspect?a=concepts:charlotte-adapter-spike/base__p6-bleed-control__11.png&b=concepts:charlotte-adapter-spike/a__p6-bleed-control__11.png&worktree=main`
  - Bleed control, base vs arm B: `#/inspect?a=concepts:charlotte-adapter-spike/base__p6-bleed-control__11.png&b=concepts:charlotte-adapter-spike/b__p6-bleed-control__11.png&worktree=main`
- Single images are named `<arm>__<probe>__<seed>.png`: arms `base`, `a`, `b`; probes `p1-recall`, `p2-unseen-outfit`, `p3-unseen-background`, `p4-closeup`, `p5-new-pose`, `p6-bleed-control`, `p7-multi-character`; seeds 11, 22, 33.

Summary: both adapters pull every probe far toward the dataset look (DINOv2 +0.15 to +0.25 over base); A (full set) and B (curated) are within noise. Both bleed: the no-trigger probe still draws the same dark-blue-haired look.

```ask
[
 {"id": "identity-a", "type": "scale", "prompt": "Arm A (full set): does it look like Charlotte on the trigger probes?", "min": 0, "max": 4, "low_label": "no", "high_label": "yes"},
 {"id": "identity-b", "type": "scale", "prompt": "Arm B (curated set): does it look like Charlotte on the trigger probes?", "min": 0, "max": 4, "low_label": "no", "high_label": "yes"},
 {"id": "bleed", "type": "single", "prompt": "Probe 6 (no trigger): is the bleed a problem?",
  "options": ["Yes, retrain to reduce it", "Minor, acceptable for a spike", "Not visible to me"], "other": true},
 {"id": "more-vs-curated", "type": "single", "prompt": "Does the full set beat the curated set?",
  "hint": "My read: no visible difference",
  "options": ["Full set (A) is better", "Curated (B) is better", "No visible difference"], "other": true},
 {"id": "next", "type": "single", "prompt": "What next for the adapter work?",
  "hint": "Suggested default: one retrain with the bleed fixes, then stop the spike",
  "options": ["One retrain with bleed fixes (CACHE_TE=1, lower rank, regularisation)", "Stop here and keep the spike as mechanics proof", "Collect more varied stills first"], "other": true},
 {"id": "notes", "type": "text", "prompt": "Anything else you noticed?", "required": false}
]
```
