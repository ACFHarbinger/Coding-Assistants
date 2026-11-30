# Native Dashboard Research Screen (`dashboard/screens/research`) — round 11l

Research journals (`docs/design/journals/*.md`), experiment runs, and a Graphs tab,
against the control routes `/research/journals…` and `/research/runs…`.

## Targets
- `research_core` (Qt-free C++17): `research_model.{hpp,cpp}` parses the journal and run
  JSON and handles filtering, sorting, delta colouring, and form and launch validation.
  `json_lite.hpp` is a private copy in its own namespace that parses numbers without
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
- `research_core_tests` runs on `test/fixtures/*.json`. The fixtures were generated from the
  real journal and follow the research API contract.
- `research_gui_smoke_test` (offscreen) runs against an in-process fake control server
  that serves those fixtures.
