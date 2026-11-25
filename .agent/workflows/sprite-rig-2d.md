# Workflow: 2D character idle (split from #100, owner accepted)

- **Transparent character idles** -> Skeleton2D rig in Godot: cut the locked still into layers in Krita (`skills/krita`), one layer per part (head, torso, each arm, hair, props), keep a `.kra` source, export per-part PNGs with transparency, assemble and animate in Godot. First candidates: `character-1/teasing-locked.jpg` and `elite-2/nightshade-draft.jpg` (try both).
- **Opaque full-frame loops** -> single looping `.ogv` (`workflows/clip-take.md`, `skills/video-ogv`).
- Hand-drawn frame animation (smears, expression changes) -> OpenToonz (`skills/opentoonz`), rendered to PNG sequence then `.ogv`.
Cut-outs must keep the locked identity; do not repaint faces. Owner reviews every part export.

## Rig clip provenance and review gate (T139, verified; render recipe lands with T136/T138)

Every rendered rig clip under `temp/renders/rigs/<stem>/` (frames/, strip.png, `<stem>.ogv`,
from `pipeline/src/assets/sprites/rig_preview.py` reading `rp-rig-parts@1` + `rp-rig-keys@1`) carries a
`<stem>.rig.json` record (`rp-rig-clip-record@1`, schema `game/tools/art/comfyui/rigs/_rig.schema.json`):
source still path + sha256, parts.json path + sha256 (part-set row in
`game/tools/art/comfyui/rigs/rig-parts.jsonl`), keys file + sha256, tool name + version,
resolution/frames/fps, output hashes, metrics. A rig clip is therefore traceable like a Wan
take. The part set itself is registered in `rigs/rig-parts.jsonl` — `measured-cut-rig` points at
`game/art/concepts/cards/measured_cut-rig/parts.json` (T136, Kimi) cut from
`game/art/concepts/cards/measured_cut-locked.jpg` (sha256 pinned in the register); the row stays
`pending` until the parts land on a shared tree, `approved` once they do.

Gate and review plumbing (all CPU, all wired into `just comfy-check`):

- `python3 pipeline/src/assets/sprites/rig_record.py --check` — validates the register (source-still
  sha256 always; parts.json sha256 when approved/present) and every rig record (parts row match,
  keys/strip/ogv hashes on disk).
- `python3 pipeline/src/assets/registry/verdict_export.py [--check]` — also folds owner verdicts with
  log root `"rigs"` (path `<stem>/<stem>.ogv`) into the rig record's `owner_verdict`
  (advisory reason tags, incl. `distortion`).
- `python3 pipeline/src/assets/videos/clip_lessons.py [--check]` — renders a "Rig clips" section into
  `docs/planning/clip-lessons.md`.

Lesson recorded in the ledger (sprint 25): a full-body Wan 2.2 swing is rejected even on the
20-step branch — body/face distortion (owner, fun-slash 20-step ts 1795398547/1795398568) — and
the fast branch is texture noise (ts 1795387531/1795387534). So: big body motion = this 2D rig;
Wan only for subtle loops on the locked still.

## Verified render recipe (sprint 26, T141/T142/T144 — all steps proven on the measured-cut lock)

1. **Cut with binary alpha masks along real shapes** — no feather, no Voronoi edge smear at rest
   (T136 v1 feathered parts scored rest_diff mean_abs 6.96/255 = FAIL and streaked the rest frame;
   T141 v2 binary masks + painted hidden regions score 0.0 exactly).
2. **Paint hidden regions as plain continuation of the underlying part** (nearest-seed fill,
   relaxed with visible pixels pinned), kept on separate Krita layers so it only shows when the
   covering part moves away. Do not repaint the face. List what cannot be cut in `uncut`.
3. **Rest-diff gate FIRST, before any keyframes**: composite all parts at rest in painter order
   and compare with the locked still — `rig_preview.py --check-rest` (mean_abs over 1.5 exits 1;
   target 0.0) and the `rest_diff` block in `parts.json`. Fix the parts until frame 0 reproduces
   the lock; only then write keys. `rig_record.py` refuses to register any rig clip whose
   part set is missing or over that threshold (T144), and `just comfy-check` lists every rig
   clip by rest diff and owner verdict.
4. **Then keys** (`rp-rig-keys@1`, within the safe per-part bounds in
   `docs/planning/measured-cut-rig-attack.md` §6) — `just rig-preview <keys.json>` renders
   frames/, strip.png, the .ogv, and the `<stem>.rig.json` record.
   `feather`/`pad` are per-part options for use UNDER rotation only — a non-zero feather changes
   the rest score, so it stays 0 at rest. `painter_order` overrides re-seat parts per frame.
5. **Owner reviews** in the dashboard (verdicts fold from log root `"rigs"` into the record;
   `clip_lessons.py` renders the Rig clips ledger section).
