# Export-package content audit (#112, P0-5)

Checked 2026-11-21 on local `main` (`85b8854b`) in the `agent/rogue-play` worktree; originally no export filter was changed and no package was built. On 2026-11-21 the owner approved the proposed `exclude_filter` and it was applied to both presets in `game/export_presets.cfg`. Existing exclude entries were kept and the `art/concepts/` patterns were appended. The November 25 follow-up below verifies the Linux pack.

## 1. Why the initial audit used the presets

- The Godot editor binary is not on `PATH` (`GODOT` unset; `godot` not found).
- `~/.local/share/godot/export_templates` exists but is empty. Claude's P0-4 note (`docs/planning/godot-video-support-check.md`) already recorded the same gap. `game/tools/export/export_linux.sh` refuses to download templates.

The lists below therefore come from `game/export_presets.cfg` plus the `game/art/concepts/` tree, not from a built `.pck` or Linux export. A later packaged smoke (`#108`) should confirm them once templates and a Godot binary are available.

## 2. Current filters

Both presets (`Linux` and `Windows Desktop`) use:

- `export_filter="all_resources"` — the whole project's resources are candidates for the pack.
- `include_filter="data/**/*.json,scripts/build_stamp.json"` — extra non-resource files, not art.
- `exclude_filter="src/*,cmake/*,CMakeLists.txt,CMakePresets.json,BUILD_CPP.md,tools/*,tests/native/*,docs/*,art/concepts/*,art/concepts/*/*,art/concepts/*/*/*,art/concepts/*/*/*/*"` — existing entries kept; `art/concepts/` patterns added on 2026-11-21 by owner approval.

Section 3 is the pre-change inventory: those files were at risk under the old filter. The November 25 Linux pack inspection confirms the exclusions.

## 3. What a build would include from `art/concepts/`

There are **107** stills (`.jpg` / `.png`) and **2** draft clip file(s) under `game/art/concepts/`, plus **38** `.import` sidecars (not listed below).

**Already imported** (38 stills, with a `.import` sidecar): these are project resources today. Under `all_resources` they would be packed unless excluded.

**Not yet imported** (69 stills and both clip files, no sidecar): they are not resources until Godot imports them. Opening the project or running an editor export can import recognised types (JPEG, PNG, Theora `.ogv`). Treat them as at risk of inclusion. The `.mp4` is **not** a recognised `VideoStream` type (P0-4: only `.ogv`), so it is less likely to be packed as a video resource, but it still sits in the project tree.

### Draft clips

- `game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.mp4` (.mp4, no .import sidecar)
- `game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.ogv` (.ogv, no .import sidecar)

The courtyard pilot is `owner_approved_draft`, not a shipping asset; model, licence and seed are `unknown`. It must not ride into a playtest or release pack.

### Stills, by directory

**`game/art/concepts/boss-1/`**

- `thalassa-combat.jpg` (no sidecar)
- `thalassa-draft.jpg` (imported)

**`game/art/concepts/boss-2/`**

- `boss_2-draft.jpg` (imported)

**`game/art/concepts/boss-2/circlet-guard/`**

- `circlet-guard-combat.png` (no sidecar)

**`game/art/concepts/boss-2/circlet-guard/scenes/`**

- `circlet-guard-part-1-rivals.jpg` (no sidecar)
- `circlet-guard-part-2-night.jpg` (no sidecar)
- `circlet-guard-part-3-morning-after.jpg` (no sidecar)

**`game/art/concepts/boss-3/`**

- `nyxara-draft.jpg` (imported)
- `twin_sovereigns-duo-draft.jpg` (imported)

**`game/art/concepts/boss-3/scenes/`**

- `thalassas-marking.jpg` (no sidecar)
- `thalassas-reward-part-1.jpg` (imported)
- `thalassas-reward-part-2.jpg` (imported)
- `thalassas-wound-care.jpg` (no sidecar)

**`game/art/concepts/cards/`**

- `advance-locked.jpg` (imported)
- `afterglow-locked.jpg` (imported)
- `anchor-locked.jpg` (imported)
- `block-locked.jpg` (imported)
- `break_point-locked.jpg` (imported)
- `cross-locked.jpg` (imported)
- `draw-locked.jpg` (imported)
- `energy-locked.jpg` (imported)
- `escalate-locked.jpg` (imported)
- `feint-locked.jpg` (imported)
- `focus-locked.jpg` (imported)
- `hold_back-locked.jpg` (imported)
- `lunge-locked.jpg` (imported)
- `measured_cut-locked.jpg` (imported)
- `mutual_gaze-locked.jpg` (imported)
- `parry-locked.jpg` (imported)
- `pivot-locked.jpg` (imported)
- `pressure-locked.jpg` (imported)
- `recover-locked.jpg` (imported)
- `soften-locked.jpg` (imported)
- `strike-locked.jpg` (imported)
- `tease-locked.jpg` (imported)
- `tempo-locked.jpg` (imported)
- `tempt-locked.jpg` (imported)
- `weak-locked.jpg` (imported)
- `weave_guard-locked.jpg` (imported)
- `weave_strike-locked.jpg` (imported)
- `withdraw-locked.jpg` (imported)

**`game/art/concepts/character-1/`**

- `neutral-locked.jpg` (imported)
- `teasing-locked.jpg` (imported)

**`game/art/concepts/character-2/`**

- `character_2-draft.jpg` (imported)

**`game/art/concepts/character-3/`**

- `character_3-concept-peach.jpg` (no sidecar)
- `character_3-concept.jpg` (no sidecar)
- `character_3-draft.jpg` (imported)

**`game/art/concepts/character-4/`**

- `character_4-concept.jpg` (no sidecar)

**`game/art/concepts/elite-1/prelate/`**

- `prelate-allure-t1-defiant.jpg` (no sidecar)
- `prelate-allure-t1-devoted.jpg` (no sidecar)
- `prelate-combat.jpg` (no sidecar)

**`game/art/concepts/elite-2/`**

- `nightshade-draft.jpg` (no sidecar)

**`game/art/concepts/elite-3/necromancer/`**

- `necromancer-allure-t1.jpg` (no sidecar)
- `necromancer-combat.jpg` (no sidecar)

**`game/art/concepts/factions/church/`**

- `church-banner.jpg` (no sidecar)
- `church-symbol.jpg` (no sidecar)

**`game/art/concepts/factions/confederation/`**

- `confederation-banner.jpg` (no sidecar)
- `confederation-symbol.jpg` (no sidecar)

**`game/art/concepts/factions/conservatory/`**

- `conservatory-banner.jpg` (no sidecar)
- `conservatory-symbol.jpg` (no sidecar)

**`game/art/concepts/factions/covert-org/`**

- `armband-duties.jpg` (no sidecar)
- `armband-operations.jpg` (no sidecar)

**`game/art/concepts/mob-1/`**

- `chime_heart_bell-draft.jpg` (no sidecar)
- `cord_bound_bailiff-draft.jpg` (no sidecar)
- `ember_retort_still-draft.jpg` (no sidecar)
- `scissor_glaive_dancer-draft.jpg` (no sidecar)
- `sparring_mannequin-draft.jpg` (no sidecar)
- `verdigris_sabreur-draft.jpg` (no sidecar)

**`game/art/concepts/mob-2/coil-apron-technician/`**

- `coil-apron-technician-allure-t1.jpg` (no sidecar)
- `coil-apron-technician-combat.jpg` (no sidecar)

**`game/art/concepts/mob-2/lumen-rail-proctor/`**

- `lumen-rail-proctor-allure-t1.jpg` (no sidecar)
- `lumen-rail-proctor-combat.jpg` (no sidecar)

**`game/art/concepts/mob-3/brand-kept-acolyte/`**

- `brand-kept-acolyte-allure-t1.jpg` (no sidecar)
- `brand-kept-acolyte-combat.jpg` (no sidecar)

**`game/art/concepts/mob-3/clasp-rib-frame/`**

- `clasp-rib-frame-allure-t1.jpg` (no sidecar)
- `clasp-rib-frame-combat.jpg` (no sidecar)

**`game/art/concepts/mob-3/graft-pavise-warden/`**

- `graft-pavise-warden-allure-t1.jpg` (no sidecar)
- `graft-pavise-warden-combat.jpg` (no sidecar)

**`game/art/concepts/mob-3/hook-latch-retriever/`**

- `hook-latch-retriever-allure-t1.jpg` (no sidecar)
- `hook-latch-retriever-combat.jpg` (no sidecar)

**`game/art/concepts/mob-3/suture-lectern-usher/`**

- `suture-lectern-usher-allure-t1.jpg` (no sidecar)
- `suture-lectern-usher-combat.jpg` (no sidecar)

**`game/art/concepts/mob-3/tuft-shield-steward/`**

- `tuft-shield-steward-allure-t1.jpg` (no sidecar)
- `tuft-shield-steward-combat.jpg` (no sidecar)

**`game/art/concepts/romance/seraphine-sabine/`**

- `collar-chain.jpg` (no sidecar)
- `courtyard-aftermath.jpg` (no sidecar)
- `sparring-kiss.jpg` (no sidecar)

**`game/art/concepts/world-map/proposals/`**

- `ak6-01.jpg` (no sidecar)
- `ak6-02.jpg` (no sidecar)
- `ak6-03.jpg` (no sidecar)
- `ak6-04.jpg` (no sidecar)
- `ak6-05.jpg` (no sidecar)
- `ak6-06.jpg` (no sidecar)
- `ak6-07.jpg` (no sidecar)
- `ak6-08.jpg` (no sidecar)
- `ak6-09.jpg` (no sidecar)
- `ak6-10.jpg` (no sidecar)
- `ak6-11.jpg` (no sidecar)
- `ak6-12.jpg` (no sidecar)
- `ak6-13.jpg` (no sidecar)
- `ak6-14.jpg` (no sidecar)
- `ak6-15.jpg` (no sidecar)
- `ak6-16.jpg` (no sidecar)
- `ak6-17.jpg` (no sidecar)
- `ak6-18.jpg` (no sidecar)
- `ak6-19.jpg` (no sidecar)
- `ak6-20.jpg` (no sidecar)

## 4. Applied `exclude_filter` (owner approved, 2026-11-21)

Leave the existing entries and append patterns that cover the current `art/concepts/` tree (four path segments under `art/concepts/`, e.g. `boss-2/circlet-guard/scenes/`). Godot's export globs may treat `*` as a single path segment, matching this repo's existing `src/*` / `docs/*` style, so the proposal is explicit rather than a single `**` (unverified without an export):

```
src/*,cmake/*,CMakeLists.txt,CMakePresets.json,BUILD_CPP.md,tools/*,tests/native/*,docs/*,art/concepts/*,art/concepts/*/*,art/concepts/*/*/*,art/concepts/*/*/*/*
```

If a later export shows that Godot 4.7.2 accepts `art/concepts/**` as recursive, that single token can replace the four `art/concepts` patterns. The four-pattern form was applied as approved.

Shipping or evaluation imports that should be in a pack ought to live outside `art/concepts/` (or be listed in a later include once the manifest says they may ship). In-engine import for evaluation is allowed; shipping still needs an owner lock and a ROADMAP or GDD note.

## 5. Linux pack verification, November 25

Using a clean archive of `2c699953`, Godot 4.7.2 imported the project and
exported the Linux preset with `--headless --export-pack Linux Linux.pck`.
The pack was 8,381,076 bytes. A separate empty Godot project mounted it with
`ProjectSettings.load_resource_pack` and recursively enumerated `res://`
with hidden entries enabled. This avoids mistaking loose source files in the
game checkout for files in the pack.

- The source concept tree held 368 JPEGs, 219 PNGs, one MP4 and one OGV.
  The mounted pack had zero entries under `res://art/concepts/`.
- All 587 concept texture import sidecars named a distinct cache target under
  `res://.godot/imported/`. None of those targets appeared in the mounted pack.
  As a positive control, the mount listed 370 entries under the import cache
  and all three runtime OGVs under `res://assets/clips/`.
- In the source project, the VC16-2 viewer played the courtyard OGV. After
  1.3 seconds its playback clock had advanced to 1.28 seconds and the draft
  label was visible to the scene tree. Model, licence and seed remain unknown.

This verifies Linux pack contents. Full executable startup is tracked in #108.
The Windows preset has the same concept exclusion patterns and was inspected
as configuration only.

## 6. Related tickets

- `#108` — packaged-build CI smoke, once a Linux export exists.
- `#98` / P0-4 — Theora `.ogv` is the engine format; the draft `.ogv` above is the packaging test candidate, still draft.

