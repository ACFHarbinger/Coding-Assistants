# Charlotte adapter spike: review the A/B samples (mechanics-only)

Status: advisory scores and samples for the owner. Nothing here is a keeper. Write-up: `generation/lora/dataset/charlotte-ab/RESULTS.md`.

Open in Inspect (root `clips`): the contact sheet `charlotte-eval/contact_seed11.png` (rows = 7 probes, columns = base | A full set | B curated, seed 11) and the single images `charlotte-eval/<arm>__<probe>__<seed>.png` (arms `base`, `a`, `b`; probes `p1-recall`, `p2-unseen-outfit`, `p3-unseen-background`, `p4-closeup`, `p5-new-pose`, `p6-bleed-control`, `p7-multi-character`; seeds 11, 22, 33). Suggested pairs: `a__p1-recall__11` vs `b__p1-recall__11`, and `base__p6-bleed-control__11` vs `a__p6-bleed-control__11`.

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
