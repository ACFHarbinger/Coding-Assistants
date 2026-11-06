# control/

Rogue Play's loopback control service. The runtime is the Python standard library.
`pyproject.toml` is the package metadata. Image bytes, telemetry ingests, and the
monetization ledger stay under `$ROGUE_PLAY_DATA`.

```bash
cd control
PYTHONPATH=. python3 -m src.main serve
PYTHONPATH=. python3 -m src.main report
PYTHONPATH=. python3 -m src.main workflows
PYTHONPATH=. python3 -m unittest discover -s test -v
PYTHONPATH=. python3 -m unittest discover -s benchmark -v
```

| Directory | Purpose |
| --- | --- |
| `src/` | Service source. `python -m src.main` is the CLI. |
| `src/artlab/` | Review jobs, PNG edit, T0 screen, llama.cpp preset list. |
| `src/desk/` | Catalog, ledger, curation, stats, economy, studio, training plans. |
| `test/` | Unit tests. |
| `benchmark/` | Timing check for telemetry ingest. |
| `config/` | Loopback host, port, ComfyUI URL, llama port. |
| `validation/` | Layout check for this package. |

The Tauri dashboard lives in `dashboard/` and talks only to `http://127.0.0.1:8877`.
`just dashboard` starts the API and the desktop shell. `just dashboard-browser` starts
the same API with the Vite page. Neither command launches ComfyUI or training.
