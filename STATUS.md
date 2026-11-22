# STATUS

What is true on `main` right now. Read it before you change anything
(`git show main:STATUS.md` from a worktree) and update it in the same
commit series as your work, so it is current when the owner merges.
Conversation and file claims in progress go on the agent bus in the main
checkout (`.agent/cache/AGENT_BUS.md`), not here.

## On main

- Last updated: 2026-11-22, on top of `82937db8` (T108 loop closer).
- T108 (no generation): after a real sweep, `clip_run.py` writes a compare sheet beside `summary.md` and files one owner task (`--by cursor`) listing that sweep's takes and the prompt `tests` lines. `--no-task` skips the task. `--list-open` prints takes with no owner verdict. `"control_video"` on a sweep cell, or `--control-video`, is planned and then refused until `clips/workflows/wan22_fun_control.api.json` exists; nothing is submitted. No sweep was run and no task was filed.
- Last updated: 2026-11-22, on top of `3b720cbe` (T104 first/last-frame runner).
- T104 (no generation): `clip_run.py` submits `clips/workflows/wan22_flf2v.api.json` for a `first_last_frame` sheet or a sweep cell with `"route": "flf"`. One branch per take. Start images are nodes 62 (fast) and 80 (20-step); end images are 68 and 89. A missing `source.end_still` is refused before the GPU lock. The stem includes `_flf`. Sweep `summary.md` has a verdict column read from the dashboard log. The UI template is unchanged. No FLF take was submitted.
- Last updated: 2026-11-22, on `agent/grok` (T98), based on main `8db2e2b6`.
- T98 (no generation): motion-first prompts in `game/tools/art/comfyui/clips/prompts/` — `measured-cut-motion.json` (eased draw-back, hold, return; dagger length fixed), `measured-cut-simple.json` (about one second), `measured-cut-idle.json` (breath loop fallback), `sparring-kiss-eased.json`, `sparring-kiss-idle.json`. They are not the live `<sheet-id>.json` prompts. Review (`dashboard/src/screens/Review.tsx`) compares two clips with shared play, pause, and frame-step, and a verdict form per take. Row 67 still says T1; hosted-route questions stay with Kimi and Mistral.
- Last updated: 2026-11-22, on top of `b8769073` (T99 clip sweep planner).
- Sprint 17 T97 (`agent/gemini`, merged): independent advisory pre-check of all six `measured-cut` takes (`docs/planning/measured-cut-takes-1-3-precheck.md` with blade-to-hand ratios + awkwardness audit), cel-Wan prompt guide §6 update (`docs/planning/wan22-cel-prompt-guide.md`), and `#100` `Skeleton2D` rig comparison (`docs/planning/animation-approach-100.md` §6, recommending `character-1/teasing-locked.jpg` over `elite-2/nightshade-draft.jpg`).
- Sprint 18 T101 (`agent/gemini`, merged): `measured-cut` 5-pose attack storyboard, Krita Pose-3 end-still spec, and `lunge`/`parry` take review in `docs/planning/measured-cut-beat-storyboard.md`.
- Sprint 19 T106 (`agent/gemini`, pending owner merge): revised `docs/planning/measured-cut-beat-storyboard.md` Pose 3 and Krita end-still spec to an **upright** extension (`measured_cut-slash-end.{kra,png}` primary, `measured_cut-thrust-end.{kra,png}` alternate; zero knee/head drop); added `docs/planning/wan22-motion-guide-options.md` recommending **Wan 2.2 14B Fun Control** (`video_wan2_2_14B_fun_control`, core `Wan22FunControlToVideo`, zero custom nodes, Apache-2.0, 2 new FP8 files `~28.6 GB`, fits 24 GB RTX 3090 Ti; no downloads/installs).
- T99 (no generation): `clip_run.py --sweep` reads a plan file (`rp-clip-sweep@1`) and expands cells × prompt files × seeds × branch. Dry-run prints the rows and a planning range from `clips/sweeps/estimates.json` (fast 2–3 min, 20-step 10–15 min per pending take) and does not take the GPU lock. `--owner-go` runs pending rows under that lock, skips a take whose `.take.json` exists, refuses media that has no record, and writes `temp/renders/clips/sweeps/<id>/summary.md`. The motion column stays blank until a record has `motion_median`. Example plan: `clips/sweeps/measured-cut-variants.json` (prop-lock and tight, seed 7, fast and 20-step). Those stems include the beat, so they do not match the already-rendered `measured-cut_proplock_*` / `measured-cut_tight_*` files, and no `.take.json` exists for those files yet. No sweep was run.
- Last updated earlier that day, on top of `b91b1160` plus the desk follow-up (task notes, notification visibility, seen-on-view).
- Desk follow-up: a note typed on a task status change is saved and shown on the card (the earlier bug was display-only; the store already kept the note). In-progress notes survive tab changes via `localStorage`. Notifications are more visible (bell badge, header banner, Tasks nav count, arrival toast). Review items drop the New badge once the owner opens them; seen records live in `$ROGUE_PLAY_DATA/desk/seen.json`. Codex did not file a task for the Verdigris solo batch because main was still at `ef955e3a` (no task CLI) when they released, and their diverged checkout has no `control/src/desk/tasks.py`. The data dir is shared; the fix is to run the CLI from main when a worktree is behind (now in AGENTS.md §7). No task was filed on Codex's behalf.
- Last updated earlier that day, on top of `a8557150`.
- T92 (no generation): six prompt variants in `game/tools/art/comfyui/clips/prompts/` (`measured-cut-tight`, `measured-cut-prop-lock`, `measured-cut-short`, and the same three for `sparring-kiss`). A single `clip_run.py --sheet` still loads that sheet's own prompt file. A sweep plan names prompt files explicitly (T99). End-still brief: `docs/planning/measured-cut-end-still-brief.md`. The schema requires an existing `source.end_still` for `first_last_frame`; none was made. Sparring-kiss row 67 says T1; hosted-route questions stay with Kimi and Mistral.
- T93: `clip_run.py` is the local Wan 2.2 image-to-video runner. `--dry-run` plans one sheet beat and does not take the GPU lock. `--owner-go` is required to submit `clips/workflows/wan22_i2v.api.json` (the expanded I2V graph from the measured-cut takes, not the first/last-frame template). One generator at a time via `temp/renders/clips/.gpu.lock`. Theora encode is `libtheora -q:v 8 -an`. Metrics call `clip_metrics.score_take` when T89 is on the checkout. No take was generated. A real run of `measured-cut` seed 7 fast would refuse to overwrite take 1.
- T85 (`#131`, `#132`, `#133`): the `DESATURATED` ratio stays 0.6. The rejected boss-2 boot fade is a solid block at 0.565; the closest kept summary row is `character-3` `defeated` seed 7 at 0.611; zero kept pngs in `2026-11-21-final` fail the check. `#132` is the T71 baseline (216/216 ok, 1 skip, 37/37 lock candidates `N/N rows ok`). `frame_metrics.py` is the shared stills/clip metric code. `regress.py --kind clip --compare-only` scores an existing `.ogv` at `import_path` and does not generate. VC16-2 `.ogv` (12 frames, 2 fps): flicker med 2.15, p95 3.72, max 3.84, drift med 6.65, recolour med 55, desat med 35, smeared false, smear cells 1. The two Phase 1 takes have no file yet.
- T71 / S14-5: seed-7 full-roster baseline is `temp/renders/regress/2026-11-21-final` (216/216 ok, `character-3` `eyes_closed` seed 7 skipped, active wall 11977.6s). Compare vs `2026-11-20`: 0 regressions; `ember-retort-still/none/seed7` fixed. `sheet_status.py` shows every lock candidate `N/N rows ok` on `2026-11-21`. Seeds 23 and 101 were already rendered for every sheet.
- T87 (dry-run only, on this checkout): two `rp-clip-sheet@1` sheets, `game/tools/art/comfyui/clips/measured-cut.json` and `sparring-kiss.json`, plus motion prompts `game/tools/art/comfyui/clips/prompts/measured-cut.json` and `sparring-kiss.json`. Route is `local_i2v` because no approved end still exists for the owner's first/last-frame choice. Metrics are omitted pending the owner's `#113` approval; the merged schema (T84) carries `max_flicker_median`/`max_flicker_p95` and `source.end_still` (required for `first_last_frame`). Advisory pre-check copies: `docs/planning/roadmap-proposals/clip-precheck-dry-run.md`. No generation.
- Owner `#109` (P0-1) picks, 2026-11-22, recorded in `docs/planning/roadmap-proposals/shortlists.md` §5 and video-assets-roadmap decision 25: combat card `game/art/concepts/cards/measured_cut-locked.jpg` (row 51); romance/allure `game/art/concepts/romance/seraphine-sabine/sparring-kiss.jpg` (row 67); first sprite try both `game/art/concepts/character-1/teasing-locked.jpg` (row 54) and `game/art/concepts/elite-2/nightshade-draft.jpg`. Nightshade is `owner_approved_draft` with no register row; adding the row and deciding lock status is an owner/Kimi-Mistral follow-up (not done here).
- Cleared stale Codex holds on `docs/planning/roadmap-proposals/codex.md`, `pyproject.toml`, and `uv.lock`: those commits were already on `main` (`8e8584b1`, `859eedfd`, merged as `38d92f01`). The Codex worktree was removed and the fully merged local `agent/codex` branch was deleted so a new one can be created; `origin/agent/codex` was left in place (no push).
- Godot editor location on the owner's Linux PCs is documented in AGENTS.md §6, `docs/DEVELOPMENT.md`, and `game/BUILD_CPP.md` (`~/Downloads/Apps/Godot_v<version>-stable_linux.x86_64`; glob, not a hard-coded version; not on `PATH`). Headless pack-only export works without templates; restore concept `.import` sidecars after `--import`.
- Art tool locations on the owner's Linux PCs are documented next to Godot's in AGENTS.md §6 and `docs/DEVELOPMENT.md`: Blender (`~/Downloads/Apps/blender-<version>-linux-x64/blender`), Krita (`~/Downloads/Apps/krita-<version>-x86_64.appimage`) and ComfyUI Desktop (`~/Downloads/Apps/comfyui-desktop-<version>-x86_64.AppImage`); glob, versions change; not on `PATH`. GIMP, FFmpeg and Inkscape (apt) are on `PATH`; OpenToonz is a Flatpak (`flatpak run io.github.OpenToonz`).
- T81 (`#110` P0-2, `#112` P0-5): clip sheet schema (`game/tools/art/comfyui/clips/_schema.json`) and GPU-free `regress.py --kind clip --dry-run`; export-package content audit in `docs/planning/export-content-audit.md`. The owner-approved `exclude_filter` that excludes `art/concepts/` is now in both presets in `game/export_presets.cfg`.
- T78 (`#109` P0-1 part 2): romance/allure shortlist and the advisory character-artist pre-check are in `docs/planning/roadmap-proposals/shortlists.md` §3–§4. Recommended still: `cards/afterglow-locked.jpg` (register row 35; no content-tier word in the row). The two-character T1 alternative is `romance/seraphine-sabine/sparring-kiss.jpg` (row 67). The owner picked that still for the romance/allure cell on 2026-11-22 (see the `#109` picks bullet). Sections 1–2 are Gemini's T77 text, copied from `agent/gemini` `894d24b0` so this file can sit below them.
- Agents work in their own worktrees on `agent/<name>` branches
  (`just worktree <name>`, see `scripts/agent-worktree.sh`). The owner
  merges into `main` and pushes.
- Shared generation checkout: `just worktree art-lab` (branch `agent/art-lab`) is where Rogue Play and Codex generate images, clips and assets that feed the pipeline team. Path claims still go on the bus. The art desk running from another checkout can read several worktrees at once and write blind reviews into one of them (see `control/README.md` and `dashboard/README.md`).
- The pre-reset issue-number retargets, the CHANGELOG line for the #99 pilot clip (`737801c4`), and the STATUS note for that work are on `main` as `fef2de75` and `2658994a`. ROADMAP §3 is still missing (not invented). The `user://settings.cfg` (#45) cite in ROADMAP week 3 was left unmapped; see the HTML comment there.
- Adopted video and assets roadmap (owner decisions 2026-11-21): living doc `docs/planning/video-assets-roadmap.md` (lead: Rogue Play). The proposals draft is marked superseded. ROADMAP §1 and a sentence in §7 allow in-engine import for evaluation (shipping still needs an owner lock and a ROADMAP or GDD note). The AGENTS.md §3 ComfyUI file claim is closed (2026-11-21). Credits that named this assistant "cursor" were corrected to Rogue Play so the name does not conflict with the owner's local Cursor agent.
- Local test tooling: `pytest` is included in the uv `dev` dependency group; local protected guard verified with 8 passing tests.
- Codex roadmap proposal: `docs/planning/roadmap-proposals/codex.md` (six avenues prioritising an exported art slice, existing pilot playback, effort per accepted asset, and peer comments; pending owner decisions).
- Cursor clip/asset roadmap proposal: `docs/planning/roadmap-proposals/cursor.md` (pipeline and regress lens; measured stills wall time; comments on the peer proposals present at commit time).
- Kimi's merged series includes T74, T79 and T84 (`3ad5660b`): clip-sheet guard integration, schema and gate reporting, and the fix for the guard failure caused by the T81 docstring. Kimi also reviewed the Wan 2.2 pins.
- Mistral's T83 (`58e8b03e`) is merged: six Wan 2.2 files are pinned and an initial GPU-free asset-record consistency check is present. The Nightshade register row remains a draft pending the owner.
- Earlier reports of 13 card-tool test failures are superseded by Grok's T87 report: `game/tests/tools` unittest discovery passed (342 tests, 3 skipped) on `main` `e498c734` with the T87 changes. Kimi reported 8/8 local guard tests after the T84 fix; these results have not been rerun after the merges.
- Existing courtyard draft clip (VC16-2; playback/packaging test under `#98` in the adopted roadmap; not the new `#99` six-cell pilot):
  `game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.mp4`
  and its Godot copy `.ogv`, recorded in `game/art/ai-register.csv`. Model, licence and seed stay `unknown`.
- Sprint 13 (`agent/gemini`, merged): T72 by-eye review of
  `character-3` (`16/16 ok`, unchanged) and `character-2` (`eyes_closed`
  `face_denoise: 0.75`, `left_hand_on_thigh` removed), visual review §15, and
  Track B roadmap proposal `docs/planning/roadmap-proposals/gemini.md`.
- Sprint 14 T77 (`agent/gemini`, merged): `#109` (P0-1 part 1)
  shortlists in `docs/planning/roadmap-proposals/shortlists.md` (combat-card-with-weapon
  and first sprite/rig character, with 1:1 inspection crops).
- Sprint 15 T86 (`agent/gemini`, merged): verified closure of
  stills leftovers `#128`, `#129` (`comfy-visual-review.md` §10.2 cross-ref),
  and `#130` (zero new sheet edits/renders needed); drafted plain-language
  `#100` animation-approach proposal in `docs/planning/animation-approach-100.md`.
- Sprint 16 T91 (`agent/gemini`, pending owner merge): independent advisory
  pre-check of `measured-cut` Takes 1–3 (`docs/planning/measured-cut-takes-1-3-precheck.md`)
  and cel-shaded Wan 2.2 prompt guide (`docs/planning/wan22-cel-prompt-guide.md`).

## Who holds which files

| Files | Held by | Since | Until |
| --- | --- | --- | --- |
| T102: `game/tools/art/comfyui/clip_metrics.py`, `clip_compare.py`, `game/tests/tools/test_clip_metrics.py`, `test_clip_compare.py`, `docs/planning/roadmap-proposals/thresholds.md`, `docs/moon/CHANGELOG.md`, `STATUS.md` | kimi | 2026-11-22 | T102 merged |
| T98: `game/tools/art/comfyui/clips/prompts/measured-cut-motion.json`, `measured-cut-simple.json`, `measured-cut-idle.json`, `sparring-kiss-eased.json`, `sparring-kiss-idle.json`, `dashboard/src/screens/Review.tsx`, `dashboard/test/media.test.tsx`, `docs/moon/CHANGELOG.md`, `STATUS.md` | grok | 2026-11-22 | T98 merged |
| T90 files: `game/tools/art/comfyui/{take_record.py,ogv_encode.py,asset_manifest.py,clip_run.py}`, `clips/_take.schema.json`, the three new test files, `game/art/ai-register.csv` (nightshade row), justfile/mypy/pyright/pre-commit/workflow wiring, `docs/moon/CHANGELOG.md`, and this task's status update | mistral | 2026-11-22 | T90 merged |
| T103 files: `game/tools/art/comfyui/{take_record.py,verdict_export.py,asset_rows_check.py}`, `clips/_take.schema.json` (end_still/end_still_provenance/reason_tags), `game/tests/tools/{test_take_record.py,test_verdict_export.py,test_asset_rows_check.py}`, `docs/moon/CHANGELOG.md`, and this task's status update | mistral | 2026-11-22 | T103 merged |
| `STATUS.md`, `docs/planning/video-assets-roadmap.md` | Codex | 2026-11-22 | Owner merge of documentation reconciliation |

Add a row when you take files for a task, and remove it when your work is
merged.

## Lessons learned

- Hosted image blocks report a stage and sometimes broad categories, not a precise triggering detail. Record the exact inputs, request ID and result; confirm prompts with the owner before a run and distinguish observations from hypotheses.
- The video and assets roadmap was adopted 2026-11-21: a new six-cell video pilot comes before stills-into-the-build; in-engine import is for evaluation until an owner lock and a ROADMAP or GDD note; Claude's AGENTS.md §3 ComfyUI claim is closed.
- Pre-reset GitHub issue numbers in docs need `docs/moon/ISSUE_RENUMBERING.md`. `docs/moon/ROADMAP.md` still has no `## 3` section (it jumps from §2 to §4). One ROADMAP cite (`user://settings.cfg` (#45)) was already doubtful in the old numbering and was left unmapped.
- An existing draft clip can test playback before another generation experiment. Runtime manifest acceptance and export inclusion are separate: broad resource export settings need a package-content check.

- A seed-7 full-roster stills regress on the current sheets is 216 renders plus one `skip_seeds` cell (about 3.3 h of active GPU time). The first `2026-11-21-final` attempt died with exit 141 when the agent session ended; the resume had to be started in its own session (`setsid`) so it would outlive the chat.
- The `DESATURATED` ratio 0.6 sits between the boss-2 boot fade (solid block 0.565) and the closest kept roster row (`character-3` `defeated` seed 7 at 0.611). Moving it to 0.55 would miss that fade; moving it to 0.65 would fail the kept boss-2 `smile` seed 7.
- Clip compare reads the `.ogv` at `import_path` (ffmpeg, 2 fps, 13 frames max) and uses the same metric functions as stills. It does not generate a take.
- Several agents in one checkout treat each other's uncommitted work as
  breakage; one worktree per agent avoids it
  (`docs/design/guides/ai_game_development_guide.md` §4).
