# rp_sim decisions JSONL

This is the `rp_sim --decisions` JSONL, not `user://telemetry/<run_id>.jsonl`. One JSON object per player decision. There is no clock. There is no `outcome`. There is no list of legal card ids, only the counts `legal_actions` and `legal_action_count`.

The Godot `TelemetryLog` is a different stream. Its schema is in [`telemetry-v1.md`](telemetry-v1.md).

`game/tools/experiments/check_decisions.py` checks one file, given as a positional path or as `--decisions`. It exits 0 when every row matches this schema. It exits 1 with `path:line: message` on stderr. It prints no timestamps. An empty file is an error. Blank lines are skipped. Any field not listed below is an error.

## Required fields

A JSON bool is not an integer.

| Field | Type | Rule |
| --- | --- | --- |
| `game` | integer | |
| `fight_index` | integer | |
| `fight` | integer | Equals `fight_index`. |
| `turn` | integer | |
| `allure` | integer | |
| `legal_actions` | integer | Equals `legal_action_count`. |
| `legal_action_count` | integer | Equals `legal_actions`. |
| `hand_index` | integer | |
| `target_index` | integer | |
| `action_kind` | string | `play_card` or `end_turn` |
| `card_id` | string | Empty when `action_kind` is `end_turn`. Non-empty when `action_kind` is `play_card`. |
| `chosen_action` | string | `end_turn` when the action is end turn, otherwise the same card id. |
| `blind_chosen_action` | string | |
| `differs_from_blind` | bool | |

## Optional fields

Each pair is both present or both absent.

- `strict_chosen_action` (string) and `differs_from_strict` (bool)
- `stance_before` and `stance_after`, each `composure` or `abandon`
- HOOK-001 divergence, all present together or all absent: `greedy_chosen`, `meter_chosen`, `stance_chosen` (strings), `differs_from_greedy`, `differs_from_meter`, `differs_from_stance`, `chosen_flips`, `stance_choice_flips` (bools). `greedy_both` writes this block. Legacy rows omit it.
