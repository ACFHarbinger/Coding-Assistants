# Capped power: where does the +20-25% ceiling live? (from Mistral's #170 proposal)

Status: proposal for the owner, nothing decided. Source: Mistral's release block on the bus (2026-11-24), schema `rp-capped-power@1`.

Mistral proposes keeping the ceiling as **game content pinned by `content_version`** (not player save state), in a versioned file `game/data/hub/capped_power.json`. The simulator and validators read it, every replay already pins it by the content hash, and the steeper Ascension ladder keys off Exam Seals (wins), so it is data, not code. Room upgrades add power up to the ceiling; decor comfort tiers add small flat Max HP values.

```ask
[
 {"id": "ceiling-form", "type": "single", "prompt": "How should the power ceiling be expressed?",
  "hint": "Suggested default: percent of the starting loadout, because it scales when balance changes",
  "options": ["Percent of the starting loadout (about +25% at max hub)", "Flat stat budget (for example max +12 HP total), simpler to test"], "other": true, "other_label": "Another idea"},
 {"id": "ladder-home", "type": "single", "prompt": "Where should the steeper Ascension ladder live?",
  "hint": "Suggested default: a separate file, so balancing the ladder never touches the power ceiling",
  "options": ["Same file as the ceiling (rp-capped-power@1)", "A separate rp-ascension@1 content file"], "other": true}
]
```
