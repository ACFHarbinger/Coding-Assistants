# Hub data files (#175): two quick confirmations

Status: proposal. Mistral added `game/data/hub/capped_power.json` (`rp-capped-power@1`, percent ceiling about 25) and `game/data/hub/ascension.json` (`rp-ascension@1`, keyed on wins) with a validator. The simulator pins them but does not apply the ceiling yet, and every balance number is a placeholder.

```ask
[
 {"id": "room-ids", "type": "single", "prompt": "Who should own the room ids that the power file references (room:<wing>:l3)?",
  "hint": "Suggested default: the annex_wings.json draft (#179) owns them and the power file follows",
  "options": ["annex_wings.json (#179) owns the room ids", "capped_power.json owns them for now"], "other": true},
 {"id": "validator-release", "type": "yesno", "prompt": "Should the hub validator (rp_validate_hub) also run in the release and export path?",
  "hint": "Suggested default: yes, so a broken hub file can never ship"}
]
```
