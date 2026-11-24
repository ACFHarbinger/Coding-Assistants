# Attack clip skin5 verdict, and the Charlotte dataset v2 go

Status: for the owner. Nothing is a keeper.

## 1. Attack clip skin5 (#155)
Open the Review root `clips`, folder `measured-cut/`:
- `measured-cut_attack-skin5_idle-alert_seed7.ogv` (the new one) and `measured-cut_attack-skin4_idle-alert_seed7.ogv` (the previous one, never reviewed).
- `measured-cut-skin5-vs-skin4.crops.png`: top row skin4, bottom row skin5, frames 4, 9, 11 and 13 at 2x.

What changed: the stair-stepped seam in the hair fill where the hand was is softened. Still wrong (my own read): a dark knot of the old guard beside the dagger at frames 9 to 13, a lighter rectangular patch above the cuff at frames 9 to 11, the body is frozen, and the frame 4 to 5 snap is only eased. The metrics pass but they also passed the clips you rejected.

```ask
[
 {"id": "skin5-score", "type": "scale", "prompt": "Rate skin5", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper"},
 {"id": "skin4-score", "type": "scale", "prompt": "Rate skin4 (optional)", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper", "required": false},
 {"id": "attack-route", "type": "single", "prompt": "If skin5 is not good enough, what should I try next?",
  "hint": "Suggested default: the first-and-last-frame route, because three skin variants fixed one flaw each and left others",
  "options": ["Keep iterating the skin route (skin6)", "First-and-last-frame route: hand-corrected first and last frames with a generated middle (needs the GPU and your go)", "Re-render only the hand and blade region", "Park the attack clip for now"], "other": true},
 {"id": "attack-go", "type": "yesno", "prompt": "If you chose a GPU route: do I have your go to use GPU 0 for it?", "required": false}
]
```

## 2. Charlotte dataset v2 (#180)
From your review: identity 3 of 4 for both arms, bleed is a problem, next step is more varied stills. Likely cause of the blonde and red-haired results: 159 of 256 images show Charlotte with another character but are captioned only `charlotte_rp, 1girl, multiple`. I can recaption on the CPU now.

```ask
[
 {"id": "recaption-go", "type": "yesno", "prompt": "Should I recaption the multi-character images now (2girls, per-person tags, a second trigger for the other character), using the manifest descriptions to see who is in each image?", "hint": "Suggested default: yes. CPU only, no GPU."},
 {"id": "stills-ready", "type": "single", "prompt": "Are your new varied Charlotte stills in the dataset folder yet?",
  "options": ["Yes, include them", "Not yet, recaption the current files first", "I will tell you when they are ready"], "other": true},
 {"id": "retrain-go", "type": "yesno", "prompt": "After recaptioning, may I retrain one arm on GPU 0 to compare the bleed probe?", "hint": "Suggested default: yes, one arm, same settings plus a text-encoder change"}
]
```
