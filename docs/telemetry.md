# Telemetry Event Schema (v1)

> **Specification Version**: 1.0.0<br>
> **Schema Version**: `1`<br>
> **Status**: Locked & Active<br>
> **Source Writer**: [`game/scripts/telemetry/telemetry_log.gd`](../game/scripts/telemetry/telemetry_log.gd)<br>
> **Validator**: [`game/tools/telemetry/check_telemetry.py`](../game/tools/telemetry/check_telemetry.py)<br>
> **Associated Issue**: #40

---

## Table of Contents

- [Overview & Principles](#overview--principles)
- [Storage & Lifecycle](#storage--lifecycle)
- [Common Row Envelope](#common-row-envelope)
- [Event Catalog](#event-catalog)
  - [1. `run_start`](#1-run_start)
  - [2. `fight_start`](#2-fight_start)
  - [3. `card_played`](#3-card_played)
  - [4. `meter_changed`](#4-meter_changed)
  - [5. `stance_changed`](#5-stance_changed)
  - [6. `fight_end`](#6-fight_end)
  - [7. `run_end`](#7-run_end)
- [Type System & Validation Rules](#type-system--validation-rules)
- [Validation & CI Verification](#validation--ci-verification)
- [Sample JSONL Stream](#sample-jsonl-stream)

---

## Overview & Principles

Project Rogue Play implements local, deterministic, schema-versioned telemetry structured as line-delimited JSON (JSONL). The stream records high-level game session lifecycle transitions, combat progression, and mechanical hook interactions (Allure meter dynamics and duelist stance flipping) for evaluation and balancing.

### Design Principles

1. **Local-First & Offline**: Logs are stored strictly on the player's local device (`user://telemetry/`). There is no automated server sync, background network beacon, or cloud upload.
2. **Zero Personally Identifiable Information (PII)**: Rows contain no usernames, device identifiers, IP addresses, hardware fingerprints, or geolocation data.
3. **Deterministic Timestamps**: The only wall-clock time captured is `started_at` in the initial `run_start` row to distinguish separate play sessions. All subsequent progression is indexed by discrete, deterministic sequence counters (`seq`, `fight_index`, `turn`).
4. **Separation from Simulator Decision Traces**: This client telemetry logger is distinct from the C++ headless simulator decision log (`rp_sim --decisions`), which is documented separately in [`game/docs/sim-decisions.md`](../game/docs/sim-decisions.md).
5. **No Rule Evaluation**: The telemetry writer (`TelemetryLog`) operates strictly as an observer; it copies state snapshots and step event payloads without applying gameplay logic, scoring, or RNG derivations.

---

## Storage & Lifecycle

- **Directory Path**: `user://telemetry/` (resolved on desktop to e.g. `~/.local/share/godot/app_userdata/Project Rogue Play/telemetry/` on Linux).
- **File Naming Pattern**: `<run_id>.jsonl`
- **Run Identifier (`run_id`)**: Formatted as:
  ```text
  <run_file_id>-<run_seed>-<random_hex_128>
  ```
  - `run_file_id`: Stem or `id` declared in the run definition JSON (e.g. `p_a_run` or `p_b_run`). If unavailable, defaults to `run`.
  - `run_seed`: Unsigned integer seed supplied to `load_run`.
  - `random_hex_128`: 32-character hexadecimal string generated via Godot's cryptographic RNG (`Crypto.generate_random_bytes(16).hex_encode()`). This ensures that replaying the exact same seed never overwrites earlier telemetry files.
- **Activation & Gating**:
  - Controlled by the `ENABLED` boolean constant in `telemetry_log.gd`.
  - **In Editor**: Active during interactive play. Suppressed in `--headless` execution unless explicitly overridden via `TelemetryLog.smoke_on = true`.
  - **Exported Builds**: Active by default across both windowed and headless runs.
  - **Player Transparency**: The Settings menu under the Gameplay tab displays the local telemetry directory path and provides an "Open telemetry folder" button (`OS.shell_open`).

---

## Common Row Envelope

Every row in the JSONL stream is a single-line JSON object containing exactly six mandatory envelope fields, followed by event-specific payload fields. No unknown or extra fields are permitted.

| Field | Type | Description | Source |
| --- | --- | --- | --- |
| `schema_version` | integer | Fixed literal `1` for the active schema format. | Logger constant |
| `event` | string | Event type identifier from the locked catalog. | Logger |
| `run_id` | string | Unique identifier for the active multi-fight run. | Generated at run start |
| `seq` | integer | Strictly monotonic sequence counter. Starts at `1` and increments by `1` per emitted row. | Logger state |
| `fight_index` | integer | Zero-based index of the current fight within the run. | `RulesCore` snapshot |
| `turn` | integer | Current combat turn number (starts at 1). | `RulesCore` snapshot |

---

## Event Catalog

### 1. `run_start`

Emitted immediately when a new run session begins via `TelemetryLog.begin_run()`.

```json
{
  "schema_version": 1,
  "event": "run_start",
  "run_id": "p_a_run-1-4a8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "seq": 1,
  "fight_index": 0,
  "turn": 0,
  "run_seed": 1,
  "deck_id": "p_a_full",
  "rules_build": "0.1.0-native",
  "started_at": "2026-10-30T12:00:00Z"
}
```

| Field | Type | Description |
| --- | --- | --- |
| `run_seed` | integer | Initial random seed supplied to start the run. |
| `deck_id` | string | Filename stem of the starting player deck (e.g. `p_a_full` or `p_b_full`). |
| `rules_build` | string | Build and version string reported by `RulesCore.version()`. |
| `started_at` | string | UTC timestamp in ISO-8601 format (`YYYY-MM-DDTHH:MM:SSZ`). |

---

### 2. `fight_start`

Emitted at the start of each individual combat encounter in the run.

```json
{
  "schema_version": 1,
  "event": "fight_start",
  "run_id": "p_a_run-1-4a8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "seq": 2,
  "fight_index": 0,
  "turn": 1,
  "encounter_id": "e1_sparring_partner",
  "fight_seed": "18374619284719284"
}
```

| Field | Type | Description |
| --- | --- | --- |
| `encounter_id` | string | Encounter definition identifier from the run specification. |
| `fight_seed` | string | 64-bit unsigned integer formatted as an ASCII decimal string (up to 20 digits, ≤ `18446744073709551615`) to avoid precision loss across JSON parsers. |

---

### 3. `card_played`

Emitted when a card action resolves successfully through the rules core (`EVENT_CARD_PLAYED` kind 5).

```json
{
  "schema_version": 1,
  "event": "card_played",
  "run_id": "p_a_run-1-4a8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "seq": 3,
  "fight_index": 0,
  "turn": 1,
  "card_id": "strike",
  "target_index": 0,
  "energy_before": 3,
  "energy_after": 2
}
```

| Field | Type | Description |
| --- | --- | --- |
| `card_id` | string | Card identifier from the player's hand before `step()` execution. |
| `target_index` | integer | Zero-based index of the targeted character (or 0 for untargeted/all). |
| `energy_before` | integer | Player energy pool before card play resolution. |
| `energy_after` | integer | Player energy pool after card play deduction. |

---

### 4. `meter_changed`

Emitted when combat events modify the Allure meter (`EVENT_METER_CHANGED` kind 10). Primarily observed in Prototype A encounters.

```json
{
  "schema_version": 1,
  "event": "meter_changed",
  "run_id": "p_a_run-1-4a8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "seq": 4,
  "fight_index": 0,
  "turn": 1,
  "allure_before": 0,
  "allure_after": 2,
  "band": 0
}
```

| Field | Type | Description |
| --- | --- | --- |
| `allure_before` | integer | Allure meter value before the event. |
| `allure_after` | integer | Allure meter value after the event. |
| `band` | integer | Current Allure band index (0 through 3), updated if an `AllureThresholdCrossed` event accompanies the change. |

---

### 5. `stance_changed`

Emitted when duelist stance flips (`EVENT_STANCE_FLIPPED` kind 13). Primarily observed in Prototype B encounters.

```json
{
  "schema_version": 1,
  "event": "stance_changed",
  "run_id": "p_b_run-1-7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b",
  "seq": 5,
  "fight_index": 0,
  "turn": 2,
  "stance_from": 0,
  "stance_to": 1
}
```

| Field | Type | Description |
| --- | --- | --- |
| `stance_from` | integer | Prior stance index (`0` for Composure, `1` for Abandon). |
| `stance_to` | integer | New active stance index (`0` for Composure, `1` for Abandon). |

---

### 6. `fight_end`

Emitted once when combat reaches a terminal outcome (`win` or `loss`).

```json
{
  "schema_version": 1,
  "event": "fight_end",
  "run_id": "p_a_run-1-4a8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "seq": 6,
  "fight_index": 0,
  "turn": 3,
  "outcome": "win",
  "turns": 3,
  "player_hp": 42
}
```

| Field | Type | Description |
| --- | --- | --- |
| `outcome` | string | Terminal fight state: strictly `"win"` or `"loss"`. |
| `turns` | integer | Total combat turns elapsed in this fight. |
| `player_hp` | integer | Player hit points remaining at fight conclusion. |

---

### 7. `run_end`

Emitted once at the termination of the entire run (after the final fight concludes or upon player defeat).

```json
{
  "schema_version": 1,
  "event": "run_end",
  "run_id": "p_a_run-1-4a8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "seq": 7,
  "fight_index": 2,
  "turn": 4,
  "won": true,
  "fights_completed": 3
}
```

| Field | Type | Description |
| --- | --- | --- |
| `won` | boolean | `true` if all run encounters were defeated; `false` on defeat. |
| `fights_completed` | integer | Count of fights successfully cleared during the run. |

---

## Type System & Validation Rules

[`game/tools/telemetry/check_telemetry.py`](../game/tools/telemetry/check_telemetry.py) enforces the following strict rules:

1. **No Extra Fields**: Any key present in a row that is not in `COMMON` or the specific event's declaration in `FIELDS` triggers an immediate exit failure (`unknown field`).
2. **No Missing Fields**: All declared fields for the event and envelope must be present.
3. **Monotonic Sequences**:
   - The first row in any file must have `seq == 1`.
   - Every subsequent row must satisfy `seq == previous_seq + 1`.
4. **Data Type Strictness**:
   - Integers must be valid JSON numbers without fractional components; booleans are explicitly rejected as integers.
   - Booleans must be native JSON `true` or `false` (only valid on `won`).
   - Strings must be non-empty ASCII or UTF-8.
   - `started_at` must conform to exact ISO-8601 UTC representation: `YYYY-MM-DDTHH:MM:SSZ` (length 20).
   - `fight_seed` must be an ASCII decimal string between 1 and 20 digits, representing a value ≤ `18446744073709551615` (unsigned 64-bit integer limit).

---

## Validation & CI Verification

The telemetry schema and logger are continuously verified in the project test pipeline:

1. **Headless Integration Test**:
   [`game/tests/telemetry_smoke.gd`](../game/tests/telemetry_smoke.gd) runs headlessly on Godot 4.7.2:
   - Sets `TelemetryLog.smoke_on = true`.
   - Executes a multi-fight run through `grey_box_fight.tscn`.
   - Asserts non-destructive file creation when replaying seed 1.
   - Asserts distinct seeds per fight.
   - Confirms emission of `run_start`, `fight_start`, `card_played`, `fight_end`, and `run_end`.
   - Copies `/tmp/rp_telemetry_smoke.jsonl`.
2. **Schema Checker**:
   Runs the standalone Python standard-library validator:
   ```bash
   python3 game/tools/telemetry/check_telemetry.py /tmp/rp_telemetry_smoke.jsonl
   ```
   Exits `0` on clean validation.
3. **CI Pipeline**:
   Both steps run as part of the primary GitHub Actions workflow (`.github/workflows/godot-game.yml`) and local test harness (`game/tools/ci/local_run.sh`).

---

## Sample JSONL Stream

Below is an annotated sequence from a real 1-fight run replay:

```jsonl
{"schema_version":1,"event":"run_start","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":1,"fight_index":0,"turn":0,"run_seed":1,"deck_id":"p_a_full","rules_build":"0.1.0-native","started_at":"2026-10-30T12:30:00Z"}
{"schema_version":1,"event":"fight_start","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":2,"fight_index":0,"turn":1,"encounter_id":"e1_sparring_partner","fight_seed":"18374619284719284"}
{"schema_version":1,"event":"card_played","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":3,"fight_index":0,"turn":1,"card_id":"strike","target_index":0,"energy_before":3,"energy_after":2}
{"schema_version":1,"event":"meter_changed","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":4,"fight_index":0,"turn":1,"allure_before":0,"allure_after":2,"band":0}
{"schema_version":1,"event":"card_played","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":5,"fight_index":0,"turn":1,"card_id":"tempt","target_index":0,"energy_before":2,"energy_after":1}
{"schema_version":1,"event":"meter_changed","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":6,"fight_index":0,"turn":1,"allure_before":2,"allure_after":5,"band":1}
{"schema_version":1,"event":"fight_end","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":7,"fight_index":0,"turn":2,"outcome":"win","turns":2,"player_hp":50}
{"schema_version":1,"event":"run_end","run_id":"p_a_run-1-9f2d1e0a8b7c6d5e4f3a2b1c0d9e8f7a","seq":8,"fight_index":0,"turn":2,"won":true,"fights_completed":1}
```
