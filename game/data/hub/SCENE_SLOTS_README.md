# `rp-scene-slots@1` — Annex Venue Scene Slots (`scene_slots.json`)

**Status: data draft for owner review (`#197`). Data contract only — no scene writing, no shipped art, no Stage 4 final-boss references.**

## Purpose

[`scene_slots.json`](scene_slots.json) defines the layered scene-slot catalog for every `scene_venues` location owned by [`annex_wings.json`](annex_wings.json) (11 venues, 14 placeholder slots), implementing the owner's **Romance Option 3 (Annex & Courtship)** and **layered `T1`/`T2` Steam depot** decisions (`docs/design/game_design_document.md` §4, `docs/planning/home-base-and-romance-spec-v0.md` §4–§5).

## Schema Rules (Validated by `rp_validate_hub`)

Integer-only JSON (`rules_core/json.cpp` rejects floats). Every ID obeys `content_id` (`[A-Za-z0-9_.:]+`, no leading/trailing `.`).

| Field | Contract |
| --- | --- |
| `schema` / `schema_version` | `"rp-scene-slots@1"` / `1` |
| `slots[].id` | Unique `content_id` (`scene:<subject>:<beat>`) |
| `slots[].kind` | `"character"` (≥1 participant), `"pair"` (≥2), or `"group"` (≥3) |
| `slots[].participants` | Resident IDs cross-checked against `annex_wings.json` `residents[].id` (all strictly adult-coded, 18–60) |
| `slots[].adult_only` | Must be `true` |
| `slots[].venue` | Cross-checked against `annex_wings.json` `wings[].levels[].scene_venues` |
| `slots[].unlock` | `wing_id` + `min_wing_level` (1–3, cross-checked against `room:<wing_id>:l<level>` in `annex_wings.json`), `pair_meters` (`[{pair_id, min_level}]`, fight-only pair-meter thresholds `[H]`), and `required_unlocks` (`rp-profile@1` `meta_unlocks` keys — never a T2/DLC key) |
| `slots[].t1_fallback` | **Mandatory on every slot:** non-empty `manifest_id` + `tier` (`"T0"` or `"T1"`), standalone in Steam base game |
| `slots[].t2_optional` | Optional Steam `dlc_t2` overlay on the same composition; `gates_unlock` **must be `false`** so missing DLC or T2-off toggles never block meters, unlocks, or rewards |
| `slots[].variants` | Explicit **platonic parity:** non-empty `comrades` variant ID, optional `romance` variant ID, and `gameplay_parity: true` |

## Venue Coverage (`11/11` `annex_wings.json` Venues)

`command_table`, `parlour`, `private_suite`, `group_table`, `fixer_alcove`, `infirmary`, `bathhouse`, `archive`, `apothecary`, `workshop`, `sparring_hall`.

## Validation

Run through the existing hub validator path:

```bash
./game/build/linux-release/rp_validate_hub game/data/hub
ctest --test-dir game/build/linux-release -R hub_tests --output-on-failure
```
