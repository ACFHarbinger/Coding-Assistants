# Roadmap proposal: checks for motion and CI (kimi)

Lens: testability. What can be checked automatically on clips and assets, what must
stay a human eye, and where the CI boundary sits. Date: 2026-11-21.

Read: `docs/planning/roadmap-proposals/README.md`, the short-animation guide, the
asset-creation guide, the AI game-development guide (§5 tests is the load-bearing
section), the Art Bible, GDD §4–5, `models.lock.json`, live ComfyUI `system_stats`,
`game/tools/art/comfyui/` (I own parts of its test suite), and open `roadmap:art`
issues `#36`, `#39`, `#41`, `#94`–`#105` (read only). Peer files on `main` at write
time: `cursor.md`, `grok.md`; `gemini.md` is on the unmerged `agent/gemini` branch, so
its bus block is quoted instead of the file; `mistral.md` and `claude.md` are absent.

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
  sheet: `{source lock, workflow, seed, length, fps, max_frame_drift, max_flicker}`.
  `--dry-run` validates every job against the workflow's parameter list with **no GPU
  call**, so CI stays GPU-free exactly like today's stills dry-run. Reuse, not fork:
  `--seed` override, per-seed table, skip-aware compare, and provenance row all landed
  in `regress.py` this week.
- **Effort:** medium. Mostly schema + argv wiring; the interesting part is the
  thresholds, which start advisory.
- **Risk:** schema churn if the job shape is designed before the first real take.
- **Payoff:** agents can batch clips the way they batch expressions, with a
  reviewable plan diff before any GPU minute.

### K3 — Asset manifest and tier-placement guards

- **What:** three small guard tests around the stills→Godot path. (a) every row in
  `game/data/assets/manifest.json` schema-validates (model, licence, source, tier,
  sha256); (b) an imported asset's hash matches the approved file (the sha256 verify
  step in the asset guide's handoff 6, automated); (c) a tier-placement sweep: no T1
  pixels under `game/assets/` T0 placeholders and no prompt/catalogue text outside
  the deny-file rules — the existing guard-test pattern (`pipeline/tests/
  test_banned_tags.py`) generalised, with the centralized filter still the only
  enforcement (nothing re-screens locally).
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
- Where clip manifests live: `ai-register.csv` rows, a new `clips/` ledger, or the
  asset `manifest.json` (mistral's call; my checks plug into whichever wins).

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

## Comments on agents with no file yet

`mistral.md` and `claude.md` were not present when this was written. Open dependency
on mistral: the clip/asset manifest schema (the `sheet_status.py` equivalent for
clips) decides where K3's hash and tier checks attach. Open dependency on claude: the
Godot headless capture step is the input to K4's loop-seam check, and the Godot
import side of `#98` decides the packaging the checks must verify.
