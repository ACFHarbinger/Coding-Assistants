# Telemetry v1

Local JSONL written by `TelemetryLog` to `user://telemetry/<run_id>.jsonl`. One JSON object per line. Schema version 1. Rows contain no personal data. The only wall-clock value is `started_at` on `run_start`.

The Godot logger is a different stream from the `rp_sim --decisions` JSONL described in [`sim-decisions.md`](sim-decisions.md).

`run_id` combines the run file's `id`, the seed, and a random 128-bit suffix. Replaying the same seed creates a separate file; this logger-only identifier does not affect simulation RNG.

Logging is the constant `ENABLED` in `game/scripts/telemetry/telemetry_log.gd`. In the editor it stays off under `--headless` unless a smoke sets `TelemetryLog.smoke_on`. Exported playtest builds log by default, including `--headless`. Settings shows the telemetry folder and can open it. There is no on/off toggle.

The logger copies values. It does not apply combat rules. `fight_seed` comes from the bridge snapshot as an unsigned decimal string, preserving all 64 bits through JSON readers. `encounter_id` also comes from the bridge snapshot (the run encounter file stem).

## Every row

| Field | Type | Source |
| --- | --- | --- |
| `schema_version` | number `1` | logger |
| `event` | string | logger |
| `run_id` | string | run file `id`, seed and random suffix |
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
| `replay_header` | string | snapshot `replay_header`: the `rp-replay-header@1` JSON line (seed, `rules_version`, `content_version`, `snapshot_hash`, frozen `rp-profile@1`) written at run start (#184); empty when no profile was attached |

The deck JSON has no id field. The stem of `p_a_full.json` is `p_a_full`.

## `fight_start`

| Field | Type | Source |
| --- | --- | --- |
| `encounter_id` | string | snapshot `encounter_id` |
| `fight_seed` | unsigned decimal string | snapshot `fight_seed`, derived by rules_core |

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

## `stance_changed`

One row per step `StanceFlipped` event (kind 13). P-A runs usually omit this.

| Field | Type | Source |
| --- | --- | --- |
| `stance_from` | number | event `a` |
| `stance_to` | number | event `b` |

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
