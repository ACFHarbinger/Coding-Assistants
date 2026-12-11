# Native Dashboard Research Screen (`dashboard/src/screens/research`) — round 11l

Design journals (`docs/design/journals/*.md`), paper briefings (`docs/moon/research/journal-*.md`), experiment runs, and a Graphs tab,
against the control routes `/research/journals…` and `/research/runs…`.

## Paper briefings

Select a paper in **Research → Journals**. **Metrics** lets you select a source table and a measurement, with signed bars above the original values. Bracketed positions identify values in slash-separated measurements in their published order. **Examples** opens a thumbnail strip with captions and an enlarged preview. **Experiment queue** shows the selected experiment’s hypothesis, budget or gate as recorded in that paper. **Lessons and future work** collects the journal’s findings and open questions.

The journal detail API includes a `briefing` object for paper journals. Figure requests use `GET /research/journals/<id>/figures/<digest>`. The journal’s Example figures table supplies the path, SHA-256 prefix, NudeNet maximum and caption. The server verifies the hash before returning bytes. Repo assets resolve from the checkout. Paths beginning with `runs/` resolve under `ROGUE_PLAY_RESEARCH_RUNS` when configured outside the reference-frame library.

## Targets
- `research_core` (Qt-free C++17): `research_model.{hpp,cpp}` parses the journal and run
  JSON and handles filtering, sorting, delta colouring, and form and launch validation.
  JSON comes from `dashboard/src/core/json/json_lite.hpp`, which parses numbers without
  depending on the locale.
- `research_qt` (Qt 6 Widgets + Network): `ResearchClient` (async JSON, plus PNG decode on a
  private thread pool), `JournalsPanel`, `RunsPanel` + `LaunchDialog`, `ResearchWidget`,
  `ResearchScreen` (id `"research"`), and `register.{hpp,cpp}`.

## Runs tab side views (round 11m)
Next to the run list, `research_insights_panels.{hpp,cpp}` adds three views. The Qt-free
logic is in `research_insights.{hpp,cpp}` (part of `research_core`).
- **Lineage**: the runs as a tree, built from `GET /research/runs/lineage`. A run's parent
  is its recorded base. When no base is recorded, the parent comes from the Base cell of the
  journal row that cites the run, resolved through that journal's row IDs; those links are
  shown in italic. Each node shows its change, DEV/EVAL with the delta against its base, and
  the verdict of the newest journal row that cites it, coloured by verdict. Click a node to
  select the run in the browser.
- **Leaderboard**: the same nodes as a table, sortable by any column (header click). You can
  filter by agent prefix, verdict and seeds ("Only 101/202" or "Other seeds"). Runs scored on
  seeds other than 101/202 (`config.json` `workflow_defaults.seeds`) show their seeds in amber.
- **Queue**: polls every 2 s while the view is visible. It shows the launcher's jobs
  (`/research/runs/jobs`, with Cancel for an active job), ComfyUI's own queue
  (`GET /research/comfy/queue`; 503 shows "not answering"), and whether the GPU lock is held
  (`GET /research/gpu-lock`).

The Launch dialog has a **Sweep** mode. You write one edit template with `{v}` and give up
to 12 values; it sends `POST /research/runs/sweep`, which validates every job before it
queues any and names them `<name>_1…<name>_N`. **Add to journal…** in the run detail opens
the journal's Add result form, prefilled with: ID (the run name without `_agent_<agent>_`),
Base (the journal ID of the base run when a row cites it), Shots, Change, and DEV/EVAL as
`0.7549 (+0.0001)`, with U+2212 for a negative delta. You pick the verdict.

## What the numbers are worth (round 11n)

The Runs tab shows whether a delta means anything. The journal sections "Noise floor and
significance" and "Slot drift root cause and the warm-up" explain the numbers; the model is
`research_evidence.{hpp,cpp}` (Qt-free).

- **Noise chip** (`real`, `noise`, `mixed`, or `–` when the run has no `significance.json`):
  a column in the run list, the leaderboard and the lineage tree, with a filter in the first
  two. A DEV or EVAL delta inside the noise floor is never coloured green or red, in any
  table or tile. A run that was not analysed keeps the colour of its sign.
- **Noise floor and significance** (run detail): one sentence for the run, one line per split
  (`EVAL real: +0.0199 [95% CI −0.0035, +0.0458], floor ±0.0167 · shots ↑6 ↓2 · one shot (dev3)
  carries 57% of this`), a table of every metric's delta with its interval over shots, and the
  minimum detectable delta.
- **Diagnostics** (run detail, when the run has `score_extra_*.json`): CSD, DreamSim, Gram,
  face-crop DINO, lineart edge metrics and the rest, with base → run deltas when
  `summary.json` has the pairs. The "Better" column says which way is good; the colour
  follows it.
- **Slots**: a Slot column in the run list and the leaderboard, the slot in the detail's
  header line and in the job box, and a Slot column in the queue's job table. A run compared
  with a base from another slot that was not rebased gets `⚠` in the list and an amber
  warning in the detail; a rebased run gets a plain note. The Queue view lists every slot of
  the pool with its lock and the job that holds it (`GET /research/gpu-lock` `slots`).
- **Launch dialog**: `Rebase` and `Extra diagnostics` boxes (`exp.py --rebase` / `--extra`),
  for one launch or for every job of a sweep. The body is unchanged when neither is ticked.
  A launch is no longer refused while another job runs: the launcher has one worker per slot.
- **Image grid**: the seed columns come from the run's own images, so a run on seeds
  303/404/… shows all of them, each with its T1 box. Images whose names are not
  `<shot>_s<seed>.png` are listed under "Other images". An image that should be there and is
  not gets a marked tile ("deleted (see the T1 note)" or "missing"), and the amber box above
  names it and says when the score covers a different number of images than the folder or
  the base.
- **HTTP client**: every request has a transfer timeout (20 s by default,
  `ResearchClient::set_transfer_timeout_ms`). The queue watcher also gives up on a round
  whose reply never comes (`PollGate`), so one hung request cannot stop it.

## Graphs hook
`ResearchWidget::set_graphs_widget(QWidget*)` (also `ResearchScreen::set_graphs_widget`)
replaces the Graphs placeholder page. The tab takes ownership, and `nullptr` restores the
placeholder. The editor itself lives in `graphs/`.

## Deep links
`#/research?tab=journals|runs|graphs&journal=<id>&run=<name>&view=list|lineage|leaderboard|queue`

## Tests
- `research_insights_tests` (Qt-free) covers lineage order (including cycles), the
  leaderboard filters and sort, the queue replies, sweep validation, the journal-row prefill,
  and score text under a comma-decimal locale. `lineage.json` came from the lineage route on a
  copy of a few real run folders.
- `research_core_tests` runs on `dashboard/test/screens/research/fixtures/*.json`. The fixtures were generated from the
  real journal and follow the research API contract.
- `research_gui_smoke_test` (offscreen) runs against an in-process fake control server
  that serves those fixtures.
- `research_evidence_tests` (Qt-free) covers the noise labels and the no-colour rule, the
  significance text, the diagnostics rows, slots, the per-slot queue rows, the launch flags,
  seeds taken from the images, deleted images and score coverage, and the poll gate. Its
  fixtures (`runs_v2.json`, `lineage_v2.json`, `run_*.json`, `gpu_lock_slots.json`,
  `jobs_slots.json`) are replies of the control server on a scratch copy of a few real run
  folders, with the root, reference frame names, prompts and ports rewritten.
- `research_evidence_gui_smoke_test` (offscreen) drives the same through the widgets,
  including a request that never answers.
- `research_offscreen_shots` is not a test. It renders the screen with `QWidget::grab()` on
  the offscreen platform against a control server you start yourself, and writes PNGs to a
  folder outside the repo. No window is opened.
