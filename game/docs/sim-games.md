# rp_sim game JSONL

This is the `rp_sim` game JSONL, not the Godot telemetry log and not the decisions JSONL. One JSON object per finished game (or per beam result). There is no clock.

The Godot `TelemetryLog` is a different stream (`user://telemetry/<run_id>.jsonl`). Its schema is in [`telemetry-v1.md`](telemetry-v1.md). The `rp_sim --decisions` stream is also different. Its schema is in [`sim-decisions.md`](sim-decisions.md).

`write_game_line` and `write_run_game_line` print the policy rows the cross-machine replay hashes. `write_search_line` prints beam rows. `game/tools/experiments/check_game_jsonl.py` checks one file, given as one positional path. It exits 0 when every row matches this schema. It exits 1 with `path:line: message` on stderr. It prints no timestamps. An empty file is an error. Blank lines are skipped. Any field not listed below is an error, including a clock (`timestamp`, `started_at`, `duration`, `hostname`, or any other name). A JSON bool is not an integer. The checker locks the shape of the rows the replay already prints. It does not recompute `log_fnv1a`.

The 10,000-game cell was not rerun. This is not a verdict.

## Policy row

No `search` field. `write_game_line` prints these fields and no others.

| Field | Type | Rule |
| --- | --- | --- |
| `seed` | integer | |
| `game` | integer | |
| `policy` | string | `random`, `greedy`, `greedy_blind`, `greedy_meter`, `greedy_blind_strict`, `greedy_stance`, or `greedy_both` |
| `outcome` | string | `win`, `loss`, or `timeout` |
| `turns` | integer | |
| `player_hp_end` | integer | The writer prints an int. |
| `enemies_alive_end` | integer | |
| `allure_end` | integer | |
| `events` | integer | |
| `log_fnv1a` | string | 16 lowercase hex characters |

## Run fields

`write_run_game_line` adds these fields to a policy row. They are present together or not at all. A policy row without `fights_won` must not include `fight_count`, `hp_end`, `fight_turns`, or `turns_per_fight`.

| Field | Type | Rule |
| --- | --- | --- |
| `fights_won` | integer | Required when any run field is present. |
| `fight_count` | integer | |
| `hp_end` | integer | Equal to `player_hp_end`. |
| `fight_turns` | array of integers | |
| `turns_per_fight` | array of integers | The same values as `fight_turns`, in the same order. |

## Beam row

`search` is present. `write_search_line` prints this shape. There is no `policy` field.

| Field | Type | Rule |
| --- | --- | --- |
| `seed` | integer | |
| `game` | integer | |
| `outcome` | null or string | `null`, or `win`, `loss`, or `timeout` |
| `turns` | integer | |
| `player_hp_end` | integer | |
| `enemies_alive_end` | integer | |
| `allure_end` | integer | |
| `events` | integer | |
| `log_fnv1a` | string | 16 lowercase hex characters |
| `search` | string | `beam` |
| `label` | string | `unwinnable`, `trivial`, or `interesting` |
| `search_incomplete` | bool | |

Run fields follow the same rule as a policy row. When `fights_won` is present, `fight_count`, `hp_end`, `fight_turns`, and `turns_per_fight` are required, `hp_end` equals `player_hp_end`, and the two turn arrays match. When `fights_won` is absent, those run fields are an error.

## HOOK-001 fields

Omitted on the legacy path (`--hook-model` not passed). When `hook_model` is present the rest of this block is present, and a beam row does not carry it. `greedy_stance` and `greedy_both` are the new policies. Fight arrays are one entry per fight, in fight order, and match `fight_turns` when that array is present. `fight_climax_turn` is 1-based and 0 when that fight did not Climax. `fight_stance_end` is `composure` or `abandon`.

| Field | Type |
| --- | --- |
| `hook_model` | string `1`, `2`, `3b`, `3a`, `4`, or `5` |
| `hook_params_id` | non-empty string |
| `fight_climax` | array of bool |
| `fight_climax_turn` | array of integers |
| `fight_flips` | array of integers |
| `fight_hook_plays` | array of integers |
| `fight_hook_offband` | array of integers |
| `fight_gain_plays` | array of integers |
| `fight_gain_abandon` | array of integers |
| `fight_entered_abandon` | array of bool |
| `fight_player_turns` | array of integers |
| `fight_turns_end_abandon` | array of integers |
| `fight_allure_end` | array of integers |
| `fight_stance_end` | array of `composure` or `abandon` |
