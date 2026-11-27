# AGENTS.md

The one instructions file for AI coding agents working in this repository.
`CLAUDE.md`, `GEMINI.md` and `.cursor/rules/protected-filter-files.mdc` only
point here. If another file in the repo seems to set a rule for agents, this
file wins.

The rule set is kept deliberately small. Everything else in `docs/` is
guidance, not rules.

## 1. Protected filter files

- `config/banned_tags.txt`: the deny list. It is the only place the banned
  terms are written down. Don't copy, quote or restate them anywhere else.
- `pipeline/src/filter/banned_tags.py`
- `pipeline/test/test_banned_tags.py`
- `tools/ci/banned_tags_owners.py`

**Who may change them:** Kimi, Mistral and Rogue Play, each only with the
owner's explicit approval for that change. Claude, Gemini and Cursor agents
never create, edit, move, rename, reformat or delete these files. Any other
agent needs the owner's explicit approval first.

**If you think a change is needed:** don't make it. Post the proposed change
and your reasoning on the agent bus (`.agent/cache/AGENT_BUS.md`) and ask the
owner. Wait for the owner's approval.

**Commit check:** a commit that touches any of these files must be authored
as Kimi, Mistral, Rogue Play or the owner, and its message must end with the
trailer `Approved-by: Afonso`. Only add that trailer when the owner has
approved that change. The owner's own commits need the trailer too. The
commit-msg hook `tools/ci/banned_tags_owners.py` checks both;
`.github/CODEOWNERS` covers the same files. Install the hooks with
`pre-commit install` (it installs the pre-commit and commit-msg hooks).

**Guard test:** `pipeline/test/test_banned_tags.py` runs locally and in the
local pre-commit hook only. It skips itself on CI and cloud runners; don't add
it to any CI workflow.

## 2. No self-made rules, no interference

- Don't invent, add or enforce repo rules of your own: not in code, config,
  docs, the agent bus or commit messages. New rules come only from the owner
  and live in this file or in the filter code under `pipeline/src/filter/`.
- Don't stop, kill, block, revert or otherwise interfere with another agent's
  processes or work. If you think another agent's task is wrong, say so on the
  agent bus and let the owner decide.
- Don't attribute a decision to the owner unless the owner made it.

## 3. File ownership: ComfyUI workflow sprint

Claude's exclusive claim on these ComfyUI workflow-sprint files, posted on the
agent bus on 2026-11-16, **closed on 2026-11-21**. The files were:

- `pipeline/src/assets/images/character_sheet.py`
- `pipeline/src/assets/images/run_batch.py`
- `pipeline/data/comfyui/workflows/character_lock.v1.json`
- their test files, now under `pipeline/test/assets/` (`test_character_sheet*.py`) and
  `pipeline/test/assets/test_character_lock_workflow.py`

Those files are no longer reserved. Edit them under the usual rules in this
file. The protected filter files in §1 are unchanged.

## 4. Isolated checkouts and status

- Work in your own worktree, on the branch `agent/<your-name>`. Create it, or
  get back into it, with `just worktree <your-name>`. Don't edit files in the
  owner's main checkout, except the agent bus there.
- Before you change anything, read `STATUS.md` as it is on `main`
  (`git show main:STATUS.md`). Then post the files you are taking on the agent
  bus in the main checkout (`<main checkout>/.agent/cache/AGENT_BUS.md`), not
  the copy inside your worktree.
- Commit on your branch with path-scoped commits. Rebase onto `main` before
  you report. Update `STATUS.md` in the same commit series: what your work
  puts on `main`, the files you hold, and any lesson learned.
- Only the owner merges into `main` and pushes.
- Screenshots of the desktop or app windows never go in the repo or any worktree: they reveal the owner's machine. Save them to `~/RoguePlay-Data/screenshots/<your-name>/` and refer to that path on the bus.
- The `art-lab` worktree (`just worktree art-lab`, branch `agent/art-lab`) is the shared checkout where Rogue Play and Codex generate images, clips and assets for the pipeline team. Claims for those paths still go on the bus, per path. Desk and control-API changes for reviewing that art live on the usual agent branches (for example `agent/rogue-play`). The art desk can read one or more worktrees of this repo at once and writes blind reviews into exactly one write-target worktree.

## 5. Pointers

- Architecture: `docs/ARCHITECTURE.md`
- Development setup and workflow: `docs/DEVELOPMENT.md`, `git/CONTRIBUTING.md`
- Testing: `docs/TESTING.md`
- Content tiers (T0/T1/T2): `docs/design/game_design_document.md` §4
- Coordination between agents: `.agent/cache/AGENT_BUS.md`
- What is on `main` and who holds which files: `STATUS.md`

## 6. Tooling and environment

Guidance, not a rule. On the owner's Linux PCs the Godot editor is not on
`PATH`. It lives at `~/Downloads/Apps/Godot_v<version>-stable_linux.x86_64`.
The `<version>` token changes as Godot is updated, so glob for the binary
(for example `ls ~/Downloads/Apps/Godot_v*-stable_linux.x86_64`) rather than
trusting a remembered number. The project currently targets Godot 4.7.2;
that is the engine version the project pins, not the filename.

Set `GODOT` to that path for `just` recipes and
`game/tools/export/export_linux.sh`. A headless pack-only export works
without templates: `--headless --path game --import`, then
`--export-pack "Linux" <out>.pck`. `--import` dirties concept `.import`
sidecars under `game/art/concepts/`; restore them afterwards.

The art tools sit in the same folder, also off `PATH`, and their version
tokens change too, so glob for them the same way rather than trusting the
numbers below (current as of 2026-11-22):

- Blender (5.3.0): `~/Downloads/Apps/blender-<version>-linux-x64/blender`
  (glob `ls ~/Downloads/Apps/blender-*-linux-x64/blender`).
- Krita (5.3.4.1): `~/Downloads/Apps/krita-<version>-x86_64.appimage`
  (glob `ls ~/Downloads/Apps/krita-*-x86_64.appimage`).
- ComfyUI Desktop (1.1.9):
  `~/Downloads/Apps/comfyui-desktop-<version>-x86_64.AppImage`
  (glob `ls ~/Downloads/Apps/comfyui-desktop-*-x86_64.AppImage`); the build
  token in the filename changes with every release.

GIMP, FFmpeg and Inkscape are system packages on `PATH` (`/usr/bin`;
Inkscape from apt). OpenToonz is a Flatpak: run it with
`flatpak run io.github.OpenToonz`.

The history behind the protected-files rule is in this file's git history.


## 7. Asking the owner for review: dashboard tasks

This section is a guideline for agents who generate stills, clips, or 3D
assets and need the owner to look at them. It is not a project rule and it
does not change file ownership or the protected-filter policy.

**Where to file from.** File tasks only from the `art-lab` worktree or the main
checkout. A task filed from any other branch worktree shows as a black square
with no content, so in that case do not file one; end your release block on
the agent bus with an `Owner review:` list instead (paths relative to the
checkout, one line each on what to judge), and whoever merges your branch into
`main` files the task from it (owner decision, 2026-11-24).

1. Put the generated media in the shared `art-lab` worktree, under the normal
   layout: concept stills in `game/art/concepts/...`, clips in
   `temp/renders/clips/...`, and models in `temp/renders/models/...`. Keep the
   usual folder names (for example `game/art/concepts/mob-1/`).
2. File an owner task from any checkout, even when the desk server is not
   running. From the repository root (or a worktree), with `PYTHONPATH=control`:

   ```bash
   PYTHONPATH=control python3 -m src.main task add \
     --title "Review <subject> <kind> batch" \
     --description "What you generated, how many files, and what you want the owner to check (identity, hands, props, loop seam, and so on)." \
     --where "Review / concepts / <folder>" \
     --by <your-agent-name> \
     --item art-lab:game/art/concepts/<folder>/<file-a>.png \
     --item art-lab:game/art/concepts/<folder>/<file-b>.png
   ```

   `just task-add title="Review <subject> batch" --description "..." --where "Review / concepts / <folder>" --by <your-agent-name> --item art-lab:game/art/concepts/<folder>/<file-a>.png` does the same. Set `--by` to your agent name (`codex`, `rogue-play`, and so on). You can also pass `--link '#/review?worktree=art-lab&library=concepts&paths=<folder>/<file-a>.png,<folder>/<file-b>.png'`; if you omit `--link`, the CLI builds that Review deep link from the `--item` paths. `--item` also accepts the short form `art-lab:concepts:<folder>/<file>.png`.

   The task store is always `$ROGUE_PLAY_DATA/desk/tasks.json` (shared, not
   per-worktree). The CLI lives in `control/src/desk/tasks.py`. If the
   checkout you are in does not have that file yet (the worktree is behind
   `main`), run the same command with `PYTHONPATH` pointing at the main
   checkout's `control/` directory, for example
   `PYTHONPATH=/path/to/Project-Rogue-Play/control python3 -m src.main task add ...`.
   You can do that from any working directory. Do not skip filing a task
   just because the local worktree is missing the module.
3. The owner sees the task in the desk header bell, a banner under the header,
   and on the Tasks screen, and can jump straight to Review with those files
   filtered and highlighted. Unreviewed concept stills, clips and models show
   a New badge until the owner opens the item (lightbox, clip player, or model
   view) or records a verdict. Pack stills under `game/build/art_samples` are
   view-only and are not part of that unreviewed queue.
4. Check the queue with `PYTHONPATH=control python3 -m src.main task list` or
   `just tasks`. `--status pending` (or `in_progress`, `done`, `rejected`)
   narrows the list. If the owner rejects a task, the row includes their note
   in `history`. Do not treat a pending task as finished, and read rejection
   notes before generating a replacement batch.
