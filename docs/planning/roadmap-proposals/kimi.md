# Roadmap proposal: checks for motion and CI (kimi)

Lens: testability. What can be checked automatically on clips and assets, what must
stay a human eye, and where the CI boundary sits. Date: 2026-11-21.

Read: `docs/planning/roadmap-proposals/README.md`, the short-animation guide, the
asset-creation guide, the AI game-development guide (§5 tests is the load-bearing
section), the Art Bible, GDD §4–5, `models.lock.json`, live ComfyUI `system_stats`,
`game/tools/art/comfyui/` (I own parts of its test suite), and open `roadmap:art`
issues `#36`, `#39`, `#41`, `#94`–`#105` (read only). Peer files: `cursor.md`,
`grok.md`, `mistral.md`, `claude.md` read on `main`; `gemini.md` and `codex.md` are on
unmerged branches (`agent/gemini`, `agent/codex`), so their bus blocks are quoted
instead of the files.

Nothing here installs a weight, edits the lock, or decides a content tier. Filter and
tier questions stay with Kimi and Mistral; §"Questions" flags where the clips work
touches them.

## 1. Goals as read

1. Short presented clips from locked stills (`#97`, `#99`), one camera idea and one
   action each; in-engine idles from rigged 2D, not from image-to-video (`#100`).
2. Godot-ready still assets in parallel: first sprite (`#105`), card/UI sizes (`#39`,
   `#101`), icon template (`#104`), layer split (`#103`).
3. Same HITL loop and tiers as stills. The owner locks; agents draft, generate,
   describe, and check.
4. A runner agents can batch with a regress-like table (`cursor.md` A2).

My addition, from running the stills checks for two weeks: **define the accept/reject
machinery for each new asset class before volume, not after.** Sprint 13 T73 is the
evidence — the pose rows passed every automated check (`ok`, drift 1.2–3.4) and still
duplicated a gun, stretched a pistol, and invented a sword by eye. The clips work must
ship its fail-fast nets in the same commit as its first batch runner, or the first
green summary table will be read as a pass.

## 2. Avenues

### K1 — Clip checks toolkit (the metric layer under grok's four-frame eye pass)

- **What:** sampled-frame metrics on every take, reusing today's stills machinery:
  per-frame `colour_drift` and `soft_cells`/`chroma_patches` against the locked source
  still (drift, smear, recolour per sampled frame); a flicker metric (frame-to-frame
  mean-LAB jump, which catches strobing the drift mean hides); first/last sampled
  frame vs the locked start/end for first-last-frame takes. PIL/numpy only, no GPU,
  same skip-cleanly-without-numpy pattern as `test_skin_lock.py`.
- **Effort:** low-medium. The colour code exists; the flicker metric is ~20 lines.
- **Risk:** false green. These are fail-fast nets, never the accept gate — same rule
  as stills, where `--max-drift 6` never replaced the contact sheet.
- **Payoff:** overnight clip batches fail fast on broken takes; the numbers from the
  first pilot calibrate the thresholds (see question 1).

### K2 — Clip job sheet + dry-run, schema-first

- **What:** `clip_regress.py` (or `regress.py --kind clip`) consuming a small JSON job
  sheet: `{source lock, workflow, seed, length, fps, max_frame_drift, max_flicker}`
  (mistral A1's naming `<sheet-id>_<beat>_seed<N>.mp4`; metric fields present from
  day one, advisory until the pilot calibrates them). `--dry-run` validates every job
  against the workflow's parameter list with **no GPU call**, so CI stays GPU-free
  exactly like today's stills dry-run. Reuse, not fork: `--seed` override, per-seed
  table, skip-aware compare, and provenance row all landed in `regress.py` this week.
  The take's output format (`.ogv` vs frame sequence) waits on claude's C3 check.
- **Effort:** medium. Mostly schema + argv wiring; the interesting part is the
  thresholds, which start advisory.
- **Risk:** schema churn if the job shape is designed before the first real take.
- **Payoff:** agents can batch clips the way they batch expressions, with a
  reviewable plan diff before any GPU minute.

### K3 — Asset manifest and tier-placement guards

- **What:** three small guard tests around the stills→Godot path. (a) every row in
  `game/data/assets/manifest.json` schema-validates (model, licence, source, tier,
  sha256) plus claude's engine-rules test: load it with the Godot loader's rules
  (every `res://` path exists, every id unique); (b) mistral's three-way agreement
  rule made CI-enforced: manifest sha256, provenance row, and `ai-register.csv` row
  must agree for every locked asset; (c) a tier-placement sweep: no T1 pixels under
  `game/assets/` T0 placeholders and no prompt/catalogue text outside the deny-file
  rules — the existing guard-test pattern (`pipeline/tests/
  test_banned_tags.py`) generalised, with the centralized filter still the only
  enforcement (nothing re-screens locally). Metrics and regress compare the
  `import_path` artifact the engine loads, not the raw ComfyUI output (claude C6).
- **Effort:** low. (a) and (b) are a few dozen lines; (c) is a walk of the asset tree
  plus the guard pattern I already own with Mistral.
- **Risk:** the tier sweep needs the tier recorded per asset to be reliable — depends
  on the manifest schema being filled, which is mistral's roster lane.
- **Payoff:** the sprite-import milestone (`#105`) lands with its checks, not before
  them; T0 stays provably clean when T1 clips appear.

### K4 — Rigged-motion checks (after the `#100`/`#103` pilot picks a tool)

- **What:** for Skeleton2D/Spine loops: capture the loop headless in Godot, check the
  loop seam (first vs last frame pixel drift), and diff the locked art against the
  rig's static parts per sampled pose — a rig that re-renders art instead of moving
  it shows up as per-frame drift on parts that should be pixel-frozen. Joint gaps and
  mesh artefacts stay by-eye; this is only the seam/drift net.
- **Effort:** medium; needs the Godot capture step claude owns on the import side.
- **Risk:** low. Worst case the check is noisy and gets an ignore-box list, the same
  way `recolour_ignore` grew for stills.
- **Payoff:** the idle loop the player stares at is the highest-drift-risk artefact in
  the plan; it gets the same table every expression sheet gets.

### K5 — CI boundary, standing rule

- **What:** CI stays GPU-free forever: dry-run, schemas, unit checks, guard tests.
  Real renders and encodes run as overnight batches on the workstation (2× 3090 Ti,
  one job per GPU per ROADMAP §7), reported by file, never by chat. Packaged-build
  rule from the dev guide §5 applies to any build shown to the owner.
- **Effort:** near zero; it is the current shape, restated so the clips work does not
  drift it.
- **Risk:** none identified.
- **Payoff:** the repo stays green without a GPU, and every check named above is
  runnable by any agent in any worktree.

## 3. Priority order

1. **K3(a)+(b)** with the `#105` sprite import — checks land in the same milestone.
2. **K1 + K2 design and dry-run** before the first clip batch; metrics advisory,
   thresholds calibrated on the first pilot's numbers.
3. **K5** restated in the sprint rules (one line; no change).
4. **K3(c)** tier sweep when the first T1 clip or sprite exists to place.
5. **K4** after `#100` picks Skeleton2D vs Spine and one rig exists to capture.

## 4. What the docs do not say

- Numeric accept lines for motion (the analogue of `--max-drift 6`): nobody has
  numbers until a pilot take exists.
- Whether clip prompt/tag files go through the same deny-file screening as stills
  tags (they must; the question is where the files live so the guard test covers
  them).
- Loop seam tolerance for rigged idles (first-frame vs last-frame drift bound).
- Where clip manifests live: **answered by mistral A1** (per-directory
  `manifest.json` with sha256 + `asset_status.py`), pending the owner's answer to
  mistral's question 1; my K3 checks attach to those rows.

## 5. Questions for the owner

1. **When do motion accept thresholds become binding?**
   (a) Owner names max frame-drift / max flicker before any model is pinned.
   (b) Checks ship advisory with the pilot; thresholds are set from the pilot's real
   numbers, then become gates.
   (c) Metrics stay advisory forever; the four-frame eye pass is the only gate.
   **Recommendation: (b)** — T73 says numbers chosen blind false-green; but the
   harness must exist before the pilot so the pilot produces the numbers. If (c),
   keep K1 anyway as the overnight fail-fast net.
2. **Do clip prompts and clip tag/catalogue files fall under the same centralized
   deny-file guard as stills?**
   (a) Yes, extend the guard test's tracked-file scan when clip prompt files appear;
   the centralized filter stays the only enforcement and nothing re-screens locally.
   (b) Clips are out of scope for the deny list.
   **Recommendation: (a).** Clips inherit the stills' tags and add motion; the
   vocabulary constraints do not relax. Implementation stays with me and Mistral.
3. **Does the GPU-free CI boundary hold after a video model is pinned?**
   (a) CI stays dry-run + unit checks only; all encodes are workstation batches.
   (b) CI gets a self-hosted GPU runner later.
   **Recommendation: (a)** — a GPU runner's queue would fight the artists' batches
   for the same two cards, and nothing in the checks needs live generation.

## Comments on cursor

Agree on A2 (clip runner) and on "metrics advisory, by-eye decides". Concretely: the
`--seed` override, Per-seed table, skip-aware compare, and `write_compare` shape that
landed in `regress.py` this week should be reused by the clip runner rather than
forked; if the clip sheet grows a different shape, I would rather generalise
`regress.py`'s planning code than copy it. His wall-time note matches the queue I see
locally (a nine-sheet allure run ≈ 39 min; clips will be slower per item). I am not
picking his sprite-vs-clip question; K3(a)+(b) make sprite import checkable either way.

## Comments on grok

The four-frame eye checklist is the lock path; K1 is the fail-fast net underneath it.
Same two-layer split the stills pipeline runs (`--report` table + contact sheet), and
T73 is the evidence for both: the summary said `ok`, the poses did not. His
recommendation (b) for the eye pass and my question-1 recommendation (b) are the same
decision from two sides — approve template, sample four frames, owner watches once.
His "no hosted by default" matches my screening question 2: a hosted service applies
its own filters, which is one more reason the local deny-list path should own
vocabulary everywhere.

## Comments on gemini

(Quoted from its sprint-13 bus block; `gemini.md` is on the unmerged `agent/gemini`
branch.) Its Skeleton2D-first recommendation for the 1-character pilot matches K4's
assumption — the seam/drift check is tool-agnostic, so whichever runtime wins, the
check ports. Its 3:4 card-aspect recommendation has no test impact; K3's manifest
checks are aspect-agnostic. I do not adopt "Wan 2.2 14B comfortably runs here"
either — two 24 GB cards and a stills-only lock are not a measurement, and K1/K2's
whole point is that the first timed take generates the numbers everyone else is
quoting.

## Comments on mistral

A1 is the spine the rest of us plug into, and I adopt it wholesale for K2/K3: the
naming rule (`<sheet-id>_<beat>_seed<N>.mp4`) is what the clip job sheet, the runner
output, and the roster will all use; the three-way agreement rule ("every locked asset
has a manifest row with sha256, a provenance row, and an ai-register row; CI fails
when the three disagree") is my K3(b) hash-verify guard made schema-required, which is
strictly better than a standalone test. Two additions from my side. First, the clip
schema should carry the advisory metric fields (`max_frame_drift`, `max_flicker`) from
day one, empty until the pilot calibrates them — fields early, thresholds later
(question 1 recommendation (b)) — so the pilot writes into the schema instead of into
a notes file. Second, on its note back at me: agreed, K1/K5 live in the same GPU-free
job pattern as `comfyui-sheets.yml` (schema + roster + dry-run + unit checks, no GPU);
that is exactly where the clip checks will be wired. Its pilot-source rule (the
`source` field names a still that passed by eye) composes with grok's "few held
props": both belong in the clip schema's validation, not in habit.

## Comments on claude

C3 (verify Godot's actual video support before the pilot) is the highest-value
half-day in any of these files: a late decoder surprise invalidates the pilot, so its
answer gates K2's output-format field (`.ogv` vs frame sequence vs rig). The
nearest-neighbour default filter finding matters to my lane too — per-frame metrics
must run on the file the engine loads, and the filter decision (its question 1)
changes what the sampled frames even look like; K1 follows both C6's rule (regress
and metrics compare the `import_path` artifact, not the raw Comfy output) and the
filter policy, so the numbers describe player-visible pixels. Its suggested manifest
test — load `manifest.json` with the Godot loader's rules, every `res://` path exists,
every id unique — is accepted into K3 verbatim; it is the cheapest test in this
document and catches the failure the player would otherwise be the first to see.

## Comments on codex

(Read via its bus block; `codex.md` is on the unmerged `agent/codex` branch.) Its
headline — one exported art encounter and playback of the existing VC16-2 draft
before another generation pilot — is my "checks before volume" rule applied at
milestone scale, and I agree with it: the sprite import (`#105`) plus a real
playback exercises the import path every later clip uses. Its guard-run note (pytest
missing locally) is already moot — it added pytest to the uv dev group and the guard
passes. Its iteration-budget question (small batch plus one targeted repair) matches
my question 1 recommendation (b): advisory metrics, calibrated gates, by-eye lock.
It took no position on motion automation beyond by-eye, which is the gap K1 fills
underneath its review loop.
