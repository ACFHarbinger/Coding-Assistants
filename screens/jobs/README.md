# Native Dashboard Job Queue Screen (`dashboard/screens/jobs`) — Issue `#222`

Port of `dashboard/src/screens/JobQueue.tsx` against `control/src/artlab/jobs.py` and `control/src/dashboard/api.py` (`/workflows`, `/jobs`, `/jobs/<id>/{image,edit,undo,rating,decision,comfy}`).

## Targets
- `jobs_core` (Qt-free C++17): `jobs_model.{hpp,cpp}`
- `jobs_qt` (Qt 6 `Widgets` + `Network`): `JobQueueWidget`, `JobQueueScreen` (`rp::dashboard::Screen`, id `"jobs"`), `register.{hpp,cpp}` (`create_jobs_screen`, `jobs_screen_factory`)

## Build & Test
```bash
cmake -S dashboard/screens/jobs -B /tmp/rp-jobs-build -G Ninja
cmake --build /tmp/rp-jobs-build
ctest --test-dir /tmp/rp-jobs-build --output-on-failure
```
