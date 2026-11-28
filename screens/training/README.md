# Native dashboard — Training screen (`#229`)

Native C++/Qt 6 port of `dashboard/src/screens/Training.tsx` (frozen web dashboard,
read as the spec). Talks to the existing Python control server on
`127.0.0.1:8877` over the same JSON routes the web screen used. The dashboard does
not launch training; these are pinned module plans only.

## Layout

- `training_model.{hpp,cpp}` — Qt-free C++17 core (`training_core`): parses the
  pinned plan (`GET /training`), network plans (`GET /training/networks`) and
  the one-level dataset browser (`GET /browse?path=`). Unit-tested without Qt
  in `test/training_core_test.cpp`.
- `training_screen.{hpp,cpp}` — Qt 6 Widgets layer (`training_qt`):
  `TrainingWidget` (network plan cards with available badges + copy-command
  buttons, pinned plan card, dataset directory browser) and `TrainingScreen`,
  an `rp::dashboard::Screen` adapter.
- `register.{hpp,cpp}` — `rp::dashboard::Screen` factory for the dashboard shell.
- `test/training_live_test.cpp` — POSIX loopback HTTP against a real isolated
  control server.
- `test/training_gui_smoke_test.cpp` — offscreen widget smoke.

## Build and test

Works both standalone and via `add_subdirectory(dashboard/screens/training)` from
the dashboard scaffold:

```bash
cmake -S dashboard/screens/training -B /tmp/rp-training-build
cmake --build /tmp/rp-training-build --parallel
ctest --test-dir /tmp/rp-training-build --output-on-failure
```

Live test against a real local control server (see the dashboard README for the
full fixture recipe):

```bash
RP_TRAINING_LIVE_PORT=18886 ctest --test-dir /tmp/rp-training-build -R training_live_test
```
