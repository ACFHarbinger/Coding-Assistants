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

## Graphs hook
`ResearchWidget::set_graphs_widget(QWidget*)` (also `ResearchScreen::set_graphs_widget`)
replaces the Graphs placeholder page. The tab takes ownership, and `nullptr` restores the
placeholder. The editor itself lives in `graphs/`.

## Deep links
`#/research?tab=journals|runs|graphs&journal=<id>&run=<name>`

## Tests
- `research_core_tests` runs on `test/fixtures/*.json`. The fixtures were generated from the
  real journal and follow the research API contract.
- `research_gui_smoke_test` (offscreen) runs against an in-process fake control server
  that serves those fixtures.
