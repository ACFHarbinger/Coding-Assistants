# Charlotte v3 (single-character only), and one install question

Status: for the owner. Nothing is a keeper.

## 1. Charlotte v3
Open the Review root `concepts`, folder `charlotte-adapter-v3/`. One sheet per probe. Each sheet shows **v1 (left three), v2 (middle three) and v3 (right three)**, same prompts and seeds 11, 22, 33. v3 trained on 87 single-character images only (the multi-character rows dropped), same settings otherwise.

My own read: on `compare-p1-recall.jpg` all three v3 images are the dark-blue-haired Charlotte (v1 and v2 each had one blonde). On `compare-p6-bleed-control.jpg` (no trigger word) v3 shows one blonde image in three, against two in three for v1 and v2. Clearly better, not perfect.

```ask
[
 {"id": "v3-identity", "type": "scale", "prompt": "Identity: does v3 look like Charlotte?", "min": 0, "max": 4, "low_label": "no", "high_label": "yes, every time"},
 {"id": "v3-bleed", "type": "scale", "prompt": "Bleed: how rarely does the wrong look appear in v3?", "min": 0, "max": 4, "low_label": "most images", "high_label": "never"},
 {"id": "v3-vs-v2", "type": "single", "prompt": "Is v3 better than v2?", "options": ["Clearly better", "About the same", "Worse"], "other": true},
 {"id": "v3-next", "type": "single", "prompt": "What next?", "hint": "Suggested default: wait for your new varied stills and retrain once with them added",
  "options": ["Wait for the new varied stills, then retrain", "Keep v3 as the Charlotte adapter for now", "Try a stronger trigger or a lower LoRA strength", "Park Charlotte training"], "other": true}
]
```

## 2. Extract and Stitch: why nothing worked, and an install go
I tested the routes with a synthetic video. Two real causes: the Extract screen sent an empty output folder that the route rejected (fixed on main), and the worker's Python environment `pipeline/.venv` has no numpy or Pillow, so every stitch job failed. Until you answer below, start the control server with `ROGUE_PLAY_PIPELINE_PYTHON=$HOME/RoguePlay-Data/venvs/pyiqa-0.1.15/bin/python`, which already has both. Round 11 also fixes the video preview and the tab-switch reset.

```ask
[
 {"id": "install-venv", "type": "yesno", "prompt": "May an agent install numpy and Pillow (and later opencv-python-headless for the OpenCV panorama) into pipeline/.venv?", "hint": "Suggested default: yes, numpy and Pillow now; opencv after its licence line is recorded"}
]
```
