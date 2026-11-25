# Round 8 review: Annex wing backdrops, plus one repo question

Status: for the owner. Nothing is a keeper.

## 1. Annex wing backdrops (#193)
Open the Review root `concepts`, folder `annex/codex-issue-193/`. Five wide backdrops, no characters, no text: `annex.bg.command_l1`, `annex.bg.fixer_l1`, `annex.bg.infirmary_l1`, `annex.bg.parlour_l1` and its T1 mood variant `annex.bg.parlour_l1-t1-mood`.

```ask
[
 {"id": "bg-command", "type": "scale", "prompt": "Command Table backdrop", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper"},
 {"id": "bg-fixer", "type": "scale", "prompt": "Fixer's wing backdrop", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper"},
 {"id": "bg-infirmary", "type": "scale", "prompt": "Infirmary backdrop", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper"},
 {"id": "bg-parlour", "type": "scale", "prompt": "Parlour backdrop (base)", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper"},
 {"id": "bg-parlour-t1", "type": "scale", "prompt": "Parlour T1 mood variant", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper", "required": false},
 {"id": "bg-notes", "type": "text", "prompt": "What should change (palette, size of the rooms, anything missing)?", "required": false}
]
```

## 2. Repo question from Gemini 2 (S10)
`AGENTS.md` section 3 still names the old ComfyUI paths (`game/tools/art/comfyui/...`) in a closed-claim note. Agents are not allowed to edit that file.

```ask
[
 {"id": "agents-md", "type": "single", "prompt": "Should I update the old paths in AGENTS.md section 3, or keep them as a historical record?",
  "hint": "Suggested default: keep it, the claim is closed and the note says what happened at the time",
  "options": ["Keep as historical record", "Update to the new pipeline/ paths"], "other": true}
]
```
