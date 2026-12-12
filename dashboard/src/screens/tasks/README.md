# Native Dashboard Tasks Screen (`dashboard/src/screens/tasks`) — Issue `#222`

Port of `dashboard/src/screens/Tasks.tsx` and `dashboard/src/components/NoteReader.tsx` against `control/src/dashboard/{tasks,notes}.py`.

## Targets
- `tasks_core` (Qt-free C++17): `tasks_model.{hpp,cpp}` — `/tasks` parsing, status grouping/transitions, inline markdown + fenced ```` ```ask ```` block segmentation, all 6 question types (`single`, `multi`, `text`, `short`, `scale`, `yesno`), required validation, plain-text answer summary, and `PATCH /tasks/<id>` / `PUT /tasks/<id>/answers` JSON builders.
- `tasks_qt` (Qt 6 `Widgets` + `Network`): `TasksWidget`, `NoteReaderWidget`, `TasksScreen` (`rp::dashboard::Screen`, id `"tasks"`), and `register.{hpp,cpp}` (`create_tasks_screen`).

## Build & Test
```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^tasks_' --output-on-failure
```
