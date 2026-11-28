# Native Dashboard Tasks Screen (`dashboard/screens/tasks`) — Issue `#222`

Port of `dashboard/src/screens/Tasks.tsx` and `dashboard/src/components/NoteReader.tsx` against `control/src/dashboard/{tasks,notes}.py`.

## Targets
- `tasks_core` (Qt-free C++17): `tasks_model.{hpp,cpp}` — `/tasks` parsing, status grouping/transitions, inline markdown + fenced ```` ```ask ```` block segmentation, all 6 question types (`single`, `multi`, `text`, `short`, `scale`, `yesno`), required validation, plain-text answer summary, and `PATCH /tasks/<id>` / `PUT /tasks/<id>/answers` JSON builders.
- `tasks_qt` (Qt 6 `Widgets` + `Network`): `TasksWidget`, `NoteReaderWidget`, `TasksScreen` (`rp::dashboard::Screen`, id `"tasks"`), and `register.{hpp,cpp}` (`create_tasks_screen`, `tasks_screen_factory`).

## Build & Test
```bash
cmake -S dashboard/screens/tasks -B /tmp/rp-tasks-build -G Ninja
cmake --build /tmp/rp-tasks-build
ctest --test-dir /tmp/rp-tasks-build --output-on-failure
```
