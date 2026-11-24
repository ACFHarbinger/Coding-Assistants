# Research review: five decisions

Short agenda, about ten minutes. Everything autosaves. I recommend a default for each question and only count your answers as decisions.

## What happened

Five researchers wrote Round 1 on the **image stitcher and frame extractor**. I checked 169 claims against their sources. About six in ten held up fully; a few numbers and one licence were wrong and are fixed or flagged. The core design survived: treat anime pans as 2D translation plus zoom, align with masked phase correlation, and measure quality with a benchmark **before** writing stitcher code. Only this one topic has been researched so far (Topics 1 and 3 to 7 have not started), and four of the five critiques plus the synthesis are still unwritten.

## 1. Scope of the next research step

```ask
{"id": "next-research", "type": "single", "prompt": "What should the researchers do next?", "options": ["Finish Topic 2: the four missing critiques, the synthesis, then a short Round 2 on the open items (recommended)", "Pause Topic 2 now and start Topic 1 (task board and accountability)", "Stop research for now and go back to production work (art, clips, UI)"], "other": true, "hint": "Finishing Topic 2 gives you a design you can build from. The cost is time on this topic before the others."}
```

## 2. Licence risk appetite

```ask
{"id": "licence-rule", "type": "single", "prompt": "How strict should we be about licences for models and tools in the shipped game?", "options": ["Permissive only (MIT, BSD, Apache, LGPL used as a separate program); anything needing registration or a custom licence is out (recommended)", "Allow free-registration licences such as the Project Registration License (EfficientLoFTR, MatchAnything) if the terms are read first", "Decide case by case"], "other": true, "hint": "The blocked list already includes MatAnyone, RMBG, SuperPoint and pyiqa (non-commercial) and Overmix (GPL)."}
```

```ask
{"id": "gpl-legal", "type": "single", "prompt": "Do you want a legal read on rewriting GPL-3.0 ideas (Overmix) from scratch?", "options": ["No, we only use the ideas and write our own code (recommended)", "Yes, get a legal opinion first", "Skip Overmix-inspired ideas entirely"], "required": false}
```

## 3. Benchmark first

```ask
{"id": "benchmark-first", "type": "single", "prompt": "Build the synthetic stitch benchmark and rating harness before any stitcher code?", "options": ["Yes: synthetic pans, zooms, flat backgrounds and moving characters, plus your 0-4 ratings (recommended)", "No, prototype the stitcher first and measure afterwards"], "other": true, "hint": "The old stitcher's own metrics scored broken outputs as good, so a trustworthy yardstick comes first."}
```

## 4. What you want from this tool

```ask
{"id": "tool-goal", "type": "multi", "prompt": "What is the stitcher mainly for?", "options": ["Making clean backgrounds for scenes and cards", "Getting training frames for a character or style adapter", "Making wide panoramas for the world map", "Reusing existing anime clips as references"], "other": true}
```

## 5. Anything else

```ask
{"id": "research-free", "type": "text", "prompt": "Anything to change, add or drop in the research plan?", "required": false}
```
