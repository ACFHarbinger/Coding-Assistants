# Charlotte v2 (recaptioned) versus v1: did the bleed go away?

Status: for the owner. Nothing is a keeper.

Open the Review root `concepts`, folder `charlotte-adapter-v2/`. One sheet per probe, `compare-p1-recall.jpg` to `compare-p7-multi-character.jpg`. On each sheet the **left three images are v1** (old captions) and the **right three are v2** (recaptioned, curated 215 images, text encoder cached). Same prompts and seeds 11, 22, 33.

My own read, for you to confirm or overrule:
- **Bleed is not fixed.** On `compare-p6-bleed-control.jpg` (no trigger word in the prompt) and `compare-p1-recall.jpg`, v2 still produces the blonde character in the second and third seed, about the same count as v1. Recaptioning the multi-character images was not enough on its own.
- Charlotte (short dark-blue hair) is still recognisable in seed 11 for both.
- Likely next causes: the blonde character is still strongly present in the single-character images too, or the trigger is too weak against the base look. Options below.

```ask
[
 {"id": "v2-identity", "type": "scale", "prompt": "Identity: does v2 look like Charlotte (short dark-blue hair)?", "min": 0, "max": 4, "low_label": "no", "high_label": "yes, every time"},
 {"id": "v2-bleed", "type": "scale", "prompt": "Bleed: how often does the wrong (blonde or other) look appear in v2?", "min": 0, "max": 4, "low_label": "most images", "high_label": "never"},
 {"id": "v2-vs-v1", "type": "single", "prompt": "Is v2 better than v1?", "options": ["Clearly better", "About the same", "Worse"], "other": true},
 {"id": "v2-next", "type": "single", "prompt": "What should I try next?",
  "hint": "Suggested default: wait for your new varied stills, then train on only single-character images with a stronger trigger",
  "options": ["Train on single-character images only (drop the multi-character ones)", "Wait for the new varied stills and retrain with them", "Lower the LoRA strength and add negative tags for the blonde look", "Park Charlotte training for now"], "other": true},
 {"id": "v2-gpu", "type": "yesno", "prompt": "If you picked a retrain: do I have your go to use GPU 0 again?", "required": false}
]
```
