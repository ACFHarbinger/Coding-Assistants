# Telemetry v1

Local JSONL written by `TelemetryLog` to `user://telemetry/<run_id>.jsonl`. One JSON object per line. Schema version 1. Rows contain no personal data. The only wall-clock value is `started_at` on `run_start`.

`run_id` is the run file's `id` plus the seed passed to `load_run` (`p_a_run-1`). The same seed overwrites that file.

Logging is the constant `ENABLED` in `game/scripts/telemetry/telemetry_log.gd`. It stays off under `--headless` unless a smoke sets `TelemetryLog.smoke_on`. There is no settings toggle.

The logger copies values. It does not apply combat rules. `fight_seed` on fight 0 is the `load_run` seed, which the bridge defines as that fight's seed. A later fight's derived seed is not on the snapshot, and this logger does not recompute it, so `fight_seed` on those rows is still that run seed. `encounter_id` is the file stem from the run's encounter list at `fight_index`.

## Every row

| Field | Type | Source |
| --- | --- | --- |
| `schema_version` | number `1` | logger |
| `event` | string | logger |
| `run_id` | string | run file `id` and the `load_run` seed |
| `seq` | number | logger, starts at 1, increases by 1 |
| `fight_index` | number | snapshot `fight_index` |
| `turn` | number | snapshot `turn` |

## `run_start`

| Field | Type | Source |
| --- | --- | --- |
| `run_seed` | number | seed argument accepted by `load_run` |
| `deck_id` | string | file stem of the deck path passed to `load_catalog_dir` |
| `rules_build` | string | `RulesCore.version()` |
| `started_at` | string | UTC `YYYY-MM-DDTHH:MM:SSZ` |

The deck JSON has no id field. The stem of `p_a_full.json` is `p_a_full`.

## `fight_start`

| Field | Type | Source |
| --- | --- | --- |
| `encounter_id` | string | stem of `encounters[fight_index]` in the run file |
| `fight_seed` | number | `load_run` seed (exact for fight 0; see above) |

## `card_played`

| Field | Type | Source |
| --- | --- | --- |
| `card_id` | string | `id` on the hand row at the played index, from the snapshot before `step` |
| `target_index` | number | `b` on the step `CardPlayed` event |
| `energy_before` | number | snapshot `energy` before `step` |
| `energy_after` | number | snapshot `energy` after `step` |

## `meter_changed`

One row per step `MeterChanged` event.

| Field | Type | Source |
| --- | --- | --- |
| `allure_before` | number | event `a` |
| `allure_after` | number | event `b` |
| `band` | number | `b` of a following `AllureThresholdCrossed` event in that step, otherwise the snapshot `allure_band` from before this change |

## `fight_end`

| Field | Type | Source |
| --- | --- | --- |
| `outcome` | `win` or `loss` | snapshot `outcome` |
| `turns` | number | snapshot `turn` |
| `player_hp` | number | snapshot `player_hp` |

## `run_end`

Written when the snapshot says the run is finished.

| Field | Type | Source |
| --- | --- | --- |
| `won` | bool | snapshot `run_won` |
| `fights_completed` | number | snapshot `fight_count` when `run_won` is true, otherwise snapshot `fight_index` (fights won before the loss) |

`game/tools/telemetry/check_telemetry.py` checks that every line parses, that each event has only its fields, and that `seq` starts at 1 and increases by one.
