# Round 6 review: what to look at and decide

Status: proposals and checks for the owner. Nothing here is decided.

## 1. Stage 4 final boss: which two proposals make the hybrid?
Your earlier saved answers (not submitted): hybrid, solo in Phase 1 / Ascension 0, duo in Phase 2 or at higher Ascension. The "describe below" text was empty, so Gemini 3 cannot write the brief yet. The three proposals are in `docs/planning/stage-4-final-boss-proposals.md`: A = Lady Aurelia Vance (solo patroness), B = High Examiner Isolde Marceau and Commander Kaelen Rook (native endgame duo), C = Sovereign Selene of the Bleached Court with Vanguard Cassia (external threat).

```ask
[
 {"id": "hybrid-pair", "type": "multi", "prompt": "Which two proposals should the hybrid combine?", "hint": "Pick two",
  "options": ["A: Lady Aurelia Vance (solo patroness)", "B: Isolde Marceau and Kaelen Rook (native duo)", "C: Selene of the Bleached Court (+ Cassia)"], "other": true, "other_label": "Another combination"},
 {"id": "hybrid-describe", "type": "text", "prompt": "In your words: what should the hybrid take from each?", "hint": "A few lines are enough, for example who is solo in Phase 1 and who joins in Phase 2", "required": false}
]
```

## 2. Thalassa and the wings list
Your saved answers: staged path (visiting guest after the first Stage 4 defeat, promoted to resident after a Truce Assessment), Nyxara truce visits allowed. They were saved but never submitted.

```ask
[
 {"id": "thalassa-confirm", "type": "yesno", "prompt": "Confirm: Thalassa is a visiting guest after the first Stage 4 defeat, promoted to resident after a Truce Assessment, and Nyxara may make occasional truce visits?", "hint": "Suggested default: yes. Gemini 3 then writes the arc."},
 {"id": "wings-ok", "type": "single", "prompt": "Annex wings asset list: is the draft good enough to build the data file on?",
  "options": ["Yes, build on it", "Needs changes (tell me below)"], "other": true},
 {"id": "wings-notes", "type": "text", "prompt": "Wings list changes", "required": false}
]
```

## 3. Annex menu check (Gemini 3's #182, 2 minutes)
Launch the game, click **The Annex** on the main menu, check it shows 0/0 on a fresh profile, then press **Back** or Escape.

```ask
[
 {"id": "annex-menu", "type": "single", "prompt": "Did the Annex menu entry, the screen and Back work?",
  "options": ["Works", "Opens but looks wrong", "Does not open or does not return"], "other": true},
 {"id": "annex-menu-notes", "type": "text", "prompt": "What looked wrong?", "required": false}
]
```

## 4. Mistral's hub files (#181), three quick confirmations
The sim now applies the capped-power ceiling (placeholder 25%) and the ascension ladder (100 to 160%); a balance report prints for the fresh, mid and maxed presets; the hub validator runs in the export path.

```ask
[
 {"id": "balance-placeholders", "type": "single", "prompt": "Are placeholder balance numbers fine until you want a balance pass?",
  "options": ["Yes, keep placeholders", "Schedule a balance pass soon"], "other": true},
 {"id": "glossary-rows", "type": "single", "prompt": "The 13 Annex glossary rows reuse the English from the strings file. OK?",
  "options": ["OK", "I want different wording"], "other": true},
 {"id": "windows-export", "type": "yesno", "prompt": "Windows export is covered only through the Linux job because no Windows CMake preset exists. Acceptable for now?", "hint": "Suggested default: yes"}
]
```
