# Rogue Play desk

Tauri shell for the control service in `control/`. The window loads the React
app and the app talks only to `http://127.0.0.1:8877`.

```bash
just dashboard            # API + Tauri
just dashboard-browser    # API + Vite at http://127.0.0.1:5177
cd dashboard && npm run tauri:build
```

`src-tauri/` is the Rust shell. `src/` is the React UI. `benchmark/` times a
small render helper. The control API is not started by Tauri itself; `just dashboard`
starts it first.

## Review

The **Review** screen (Art Review) is one grid for stills, clips, and 3D assets.
Type tabs filter **All / Images / Clips / Models**. Library tabs switch between
art-sample packs (`game/build/art_samples`), concept stills (`game/art/concepts`),
clips (`temp/renders/clips`), and models (`temp/renders/models`). Packs are a
read-only browser of generated stills (filename filters, thumbnail size, seed
badges, zoom, previous/next). Clips get frame stepping, slow motion, a loop
switch, side-by-side compare and the take record beside them; concept stills
open in the same zoom viewer; `.glb` models open in a dependency-free orbit
viewer (geometry and base colour only). Your verdict on media-root items
(keep / maybe / reject, a note, and "I watched every frame") is appended to
`media/verdicts.jsonl` in the data folder. Packs stay view-only. The desk never
writes to a media root and never decides for you.

Old hash routes `#/gallery` and `#/media` redirect to `#/review`. The former
Review screen is now **Job Queue** at `#/jobs` (alias `#/queue`). `#/review` is
the merged Review screen, not the job queue.

The header worktree picker lists every `git worktree list` entry of this repo.
Tick one or more trees to **read**; Review merges their files, each tagged with
its worktree id so the same relative path in two trees stays distinct. Choose
exactly one **write** target (any allowlisted tree) for blind pair reviews and
reveals, which are written into that tree's `game/build/art_samples`. Verdicts
stay under `$ROGUE_PLAY_DATA` and are tagged with the item's worktree id.
Environment overrides `ROGUE_PLAY_MEDIA_*` and `ROGUE_PLAY_PACKS` still win.
The running checkout is the default read set and write target. `repo_root()`,
pipeline jobs, workflows and the model ledger stay on the checkout that is
serving the API. Godot loads only
Theora `.ogv`; the browser build plays the generator's `.mp4` as well.

Unreviewed concept stills, clips and models (no owner verdict for that worktree id
and relative path) get a **New** badge and a highlight ring. Each type and library
tab shows an unreviewed count, and the Review nav item does too. **Unreviewed only**
hides items that already have a verdict. Pack stills under `game/build/art_samples`
are view-only and are excluded from this queue: they have no verdict log, and
opening one does not mark it reviewed.

Review deep links accept hash query params: `worktree` (comma-separated ids),
`library` (`concepts`, `clips`, `models`, or `packs`), `type` (`all`, `image`,
`video`, `model`), `paths` (comma-separated relative paths, optionally prefixed
with a library), and `unreviewed=1`. Example:
`#/review?worktree=art-lab&library=concepts&paths=mob-1/a.png,mob-1/b.png`.

## Tasks

The header bell lists open owner tasks (pending and in progress) with an
unread/pending count and a **Go** button that jumps to the task's in-app hash
link. The **Tasks** screen (Art Review) is the full queue, grouped as Pending,
In progress, Done, and Rejected. The owner can start, finish, reject with a
note, reopen, and mark notifications read. Agents add tasks with the CLI
(`python3 -m src.main task add` or `just task-add`) even when the desk server
is not running; see `control/README.md` and AGENTS.md §7.
