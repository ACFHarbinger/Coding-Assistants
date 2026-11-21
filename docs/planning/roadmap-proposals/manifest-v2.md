# Manifest schema v2 — draft (P0-3, issue #111; paired with T80)

Draft only. Implementation of `asset_status.py` and the CI checks is P2-6 (#123). Written 2026-11-21 by Mistral on `agent/mistral`. Read-only inputs: `game/scripts/ui/asset_manifest.gd`, `game/data/assets/manifest.json` (schema_version 1), `game/art/ai-register.csv` columns, `game/tools/art/comfyui/provenance.jsonl` rows, `docs/planning/godot-video-support-check.md` (P0-4), `docs/planning/video-assets-roadmap.md` P0-3/P2-6, and Kimi's #116 guard findings (T79b, bus 2026-11-21). No protected filter file was opened for editing; the deny list is referenced by path only, never copied or restated here.

## 1. What v1 is (so v2 stays compatible)

The loader `game/scripts/ui/asset_manifest.gd` reads `res://data/assets/manifest.json` and uses exactly three entry fields: `id` and `path` (both required, non-empty) and `tier` (optional string). Root shape: `{ "schema_version": 1, "assets": [ ... ] }`. Rows in the wild also carry `kind`, `status`, `origin`, `author`, `created`, `notes`, but the loader ignores them.

**Compatibility rule for v2:** keep the root shape and the `assets` array; keep `id`, `path`, `tier`, `kind`, `status`, `origin`, `author`, `created`, `notes` with their v1 meanings; bump root `schema_version` to `2`; add the new fields as *optional* so a v1 loader (or any v1 consumer) keeps working unchanged — it ignores unknown fields. New code must treat an entry without the new fields as "not a clip/sprite_frames asset", never as an error.

## 2. v2 entry fields

| field | type | required | meaning |
| --- | --- | --- | --- |
| `id` | string | yes | kebab-case asset id; for clips `<sheet-id>_<beat>` (e.g. `character-1_neutral-locked_intro`), matching the stills naming; for sprite frames `<character>_<pose>_loop` |
| `path` | string | yes | engine-loadable file, `res://...` — v1-compat, read by the current loader |
| `import_path` | string | for `kind` = `clip`, `sprite_frames` | the file the engine actually imports; **must equal `path`** in v2 (CI checks the equality; P2-6 may later switch the loader to `import_path` with a `path` fallback, then drop the duplication) |
| `kind` | string | yes | v1 kinds unchanged (`card_art`, ...); v2 adds `clip` and `sprite_frames` |
| `status` | string | yes | `placeholder` / `draft` / `locked` — only `locked` assets are subject to the three-rows rule (§4) |
| `tier` | string | v1 assets | plain tier string, unchanged. **For `clip` and `sprite_frames`, `tier` is not stored**: the clip's tier is a *link* to its source still — see §3 |
| `fps` | int | `clip`, `sprite_frames` | e.g. `24` |
| `frames` | int | `clip`, `sprite_frames` | frame count; `frames / fps` must equal `duration_s` within 0.05 s |
| `duration_s` | number | `clip`, `sprite_frames` | seconds |
| `loop` | bool | `clip`, `sprite_frames` | `true` for idles/loops; presented beats `false` |
| `sha256` | string | when `status` = `locked` | hex sha256 of the file at `import_path` (the `.ogv` for clips), computed by the pipeline, not by hand |
| `source` | object | `clip`, `sprite_frames` | where the pixels came from (see §3) |
| `provenance_id` | string | when `status` = `locked` | the `asset_id`/`prompt_id` of the `provenance.jsonl` row that produced this file |
| `origin`, `author`, `created`, `notes` | v1 types | optional | unchanged; `notes` carries the ffmpeg command line for clips |

## 3. `source` object, and the tier-as-link rule

```json
"source": {
  "still": "art/concepts/romance/seraphine-sabine/courtyard-aftermath.jpg",
  "route": "local-comfyui | hosted:<service> | manual",
  "model": "checkpoints/... key in game/tools/art/comfyui/models.lock.json, or the hosted service's model id",
  "seed": 2026111142,
  "date": "2026-11-21"
}
```

- For a `clip`, `source.still` is required: the locked source still (a `game/art/concepts/...` path with an `ai-register.csv` row). The generator output (mp4/webm) is recorded in `notes` with the ffmpeg command; **`import_path`/`path` point at the Theora `.ogv`**, because the P0-4 check (`docs/planning/godot-video-support-check.md`) found Godot 4.7.2 loads only `.ogv` (`ResourceLoader` recognises `ogv/tres/res` for `VideoStream`; mp4 and webm have no loader). Motion metrics are computed on the `.ogv`, not the generator output.
- For `sprite_frames`, `source.still` is the locked figure the frames were cut/rigged from; `route` may be `manual`.
- **Tier link, not a second value:** a v2 clip/sprite_frames row carries **no `tier` field**. Its tier is resolved by following `source.still` to the still's own register/manifest row and reading that tier. Rationale: one stored value per fact; the clip cannot drift from its source still's tier. Open point for the owner: some source-still register rows do not name a tier word yet (T78 flagged rows 35/27) — the link rule needs the source still to carry a tier somewhere, so those rows need an owner reading before a clip can link to them (noted for Kimi/Mistral filter lane; not decided here).

## 4. The three-rows rule (CI fails when they disagree)

A locked asset (`status: "locked"`) must have all three, agreeing:

1. a **manifest row** (this file or a per-directory `manifest.json`, §5) with `sha256` matching the file on disk at `import_path`;
2. a **`game/tools/art/comfyui/provenance.jsonl` row** whose `asset_id` equals the manifest `provenance_id` and whose `outputs` list the imported path (for clips, the `.ogv`; the generator output may be a second row);
3. a **`game/art/ai-register.csv` row** whose `file` column is the imported path (for clips: the source still's row, linked via `source.still`).

CI (P2-6, #123) checks this GPU-free (hash + row lookup) and fails on any disagreement: missing row, duplicate rows, or sha256 mismatch. Draft assets are exempt; placeholders are exempt.

## 5. Central file vs per-directory files

- Per-directory `manifest.json` files (e.g. next to the assets they describe) are the **source of truth**, same `schema_version: 2` shape.
- `game/data/assets/manifest.json` is the **generated aggregate** the loader reads (`res://data/assets/manifest.json`); `asset_status.py` (P2-6) regenerates it from the per-directory files so the loader never hand-edits it.
- Until P2-6 lands, new entries may be added directly to the central file with the v2 fields; the loader ignores them safely.

## 6. Guard interaction (#116, with Kimi's T79b findings)

- Clip prompt, tag and catalogue files are covered by the existing deny-file guard **from their first commit**: the guard walks `git ls-files` with no extension allowlist, so any tracked file type is scanned. No protected file needs to change for clips.
- Matching stays line-based per the owner's spec: a deny entry as a whole line in any tracked file fails; a tag embedded mid-line inside JSON is screened at the call site via the guard's `check()` — the same division as stills sheets. That call site lives in the clip tool (P0-2, #110), not in the protected guard.
- Consequence for this schema: manifest and clip-sheet rows must **reference** prompt/tag files by path (like `provenance.jsonl`'s `prompt_file` and `ai-register.csv`'s `prompt_file`) and never embed tag or prompt text, so the line-based guard sees them as whole lines in the prompt files themselves and the manifest stays inert. The deny list itself is referenced as `config/banned_tags.txt` and never copied into this doc, the schema, or any manifest row.
- Minor observation carried from Kimi: guard invariant 1 scans `.py` files only for the deny-path name; leave as is unless the owner wants the extension set widened (that would be a protected-file edit and needs owner approval).

## 7. Example rows (draft shape)

```json
{
  "schema_version": 2,
  "assets": [
    {
      "id": "card.sample.art",
      "path": "res://assets/placeholders/sample_card.svg",
      "kind": "card_art",
      "status": "placeholder",
      "origin": "human",
      "author": "prototype",
      "created": "2026-10-13",
      "tier": "T1",
      "notes": "v1 row, unchanged — v2 loader-compatible."
    },
    {
      "id": "vc16-2_courtyard-aftermath-pilot",
      "path": "res://art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.ogv",
      "import_path": "res://art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.ogv",
      "kind": "clip",
      "status": "draft",
      "fps": 24,
      "frames": 145,
      "duration_s": 6.04,
      "loop": false,
      "sha256": "<hex of the .ogv>",
      "source": {
        "still": "art/concepts/romance/seraphine-sabine/courtyard-aftermath.jpg",
        "route": "hosted:<service>",
        "model": "<service model id>",
        "seed": null,
        "date": "2026-11-21"
      },
      "provenance_id": "vc16-2",
      "notes": "ffmpeg -i courtyard-aftermath-vial-pilot.mp4 ... .ogv; model/licence/seed unknown per the register row."
    },
    {
      "id": "character-1_neutral_idle_loop",
      "path": "res://assets/sprites/character-1/idle_loop.ogv",
      "import_path": "res://assets/sprites/character-1/idle_loop.ogv",
      "kind": "sprite_frames",
      "status": "draft",
      "fps": 12,
      "frames": 48,
      "duration_s": 4.0,
      "loop": true,
      "source": { "still": "art/concepts/character-1/neutral-locked.jpg", "route": "manual", "model": null, "seed": null, "date": "2026-11-21" }
    }
  ]
}
```

(The VC16-2 pilot row is `draft` — it predates this schema; `model`/`seed` stay `unknown` as recorded. The `sprite_frames` example shows a future rigged idle; `kind` names a frame sequence or an `.ogv` loop, per #100's open choice.)

## 8. Open questions for the owner

1. **Aggregation:** per-directory `manifest.json` as source of truth with the central file generated (my recommendation, §5), or central-only until P2-6?
2. **`path` vs `import_path` duplication:** keep both equal in v2 (loader untouched, my recommendation) or switch the loader to `import_path` with `path` fallback now?
3. **Tier link enforcement:** when a clip's source still has no tier word in its register row (T78's rows 35/27), the link resolves to nothing — require the still's row to name a tier before any clip links to it (recommendation), or let the owner set the clip's tier once, stored on the still's row?
4. **sprite_frames container:** frame sequence directory + `SpriteFrames`, or single `.ogv` loop file (the only video container Godot 4.7.2 loads) — ties into #100; this draft accepts either via `kind` + `import_path`.
