# Native Dashboard Job Queue Screen (`dashboard/src/screens/jobs`) — Issue `#222`

Port of `dashboard/src/screens/JobQueue.tsx` against `control/src/artlab/jobs.py` and `control/src/dashboard/api/` (`/workflows`, `/jobs`, `/jobs/<id>/{image,edit,undo,rating,decision,comfy}`).

## Targets
- `jobs_core` (Qt-free C++17): `jobs_model.{hpp,cpp}`
- `jobs_qt` (Qt 6 `Widgets` + `Network`): `JobQueueWidget`, `JobQueueScreen` (`rp::dashboard::Screen`, id `"jobs"`), `register.{hpp,cpp}` (`create_jobs_screen`)

## Build & Test
```bash
cd dashboard
cmake --preset debug   # `core-only` without Qt 6
cmake --build --preset debug -j 8
ctest --test-dir build/debug -R '^jobs_' --output-on-failure
```
