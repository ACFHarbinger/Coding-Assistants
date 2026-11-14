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

## Accounts and transport

Bootstrap the first owner locally before using the API:

```bash
cd control
PYTHONPATH=. python3 -m src.artlab.accounts afonso
```

This prints the new bearer token once. Store it privately; API requests use
`Authorization: Bearer <token>`. The account store is
`$ROGUE_PLAY_DATA/accounts/accounts.json` (0600). Until that store exists the
loopback desk runs as the implicit local owner (`local` in the audit log), so
`just dashboard` keeps working before the dashboard client can send a token.
Once an owner is bootstrapped every request needs a valid token; a wrong or
disabled token is 401. Static UI files and CORS preflight remain public.
Owner-only `GET /accounts` lists names, roles and enabled flags (never tokens);
owner-only `POST /accounts` accepts `name`, `role` (`owner` or `partner`) and
optional `enabled` (default true). Updating an account rotates its token. The
last enabled owner cannot be disabled or demoted.

Owner checks precede dispatch for safety-list writes (`/filters/*`), source and
`paid_tier` writes (`/sources/*`), cloud/storage settings writes (`/settings/*`),
training/Comfy mutations and adult-confirm/promote. Pipeline filter and settings
write handlers are integration hooks: owners receive 501 until those handlers
land; partners receive 403; reads fall through to 404. Partner search, curation, drafts and studio use their own
tokens. Image responses use `Cache-Control: no-store`.

Privileged attempts and outcomes append account, UTC time, route and status to
`$ROGUE_PLAY_HOT/audit.jsonl` (default `$ROGUE_PLAY_DATA/hot/audit.jsonl`). Bodies
and tokens are excluded. Accounts are managed on this workstation; no SSH account
shape is selected (architecture plan §13 item 11).

The server stays on loopback. For an SSH forwarding deployment use
`python3 -m src.main serve --session-kind ssh-forwarded`. `/health` and `/overview`
include `session.kind` and the authenticated account. The kind defaults to
`loopback` and is operator-declared: the server cannot distinguish a forwarded
connection from a local one and does not trust forwarding headers. `session`
also reports `accounts_initialized`. The dashboard API client is unchanged;
token entry is a separate UI integration, so bootstrap the first owner only
once the client can attach the header (or when a partner needs access).

## Pipeline jobs

`src/pipeline/` supervises one subprocess per job. Its SQLite table lives at
`$ROGUE_PLAY_HOT/jobs.sqlite3` (default `$ROGUE_PLAY_DATA/hot/jobs.sqlite3`),
separate from the art queue. Start the service with
`python3 -m src.main serve --cpu-job-cap 2`; `python3 -m src.main jobs` lists
persisted jobs without starting a scheduler. Larger priority values run first; equal priorities use creation order.

- `POST /jobs/pipeline`: `{kind, payload, priority?, gpu_request?, confirm?}`.
- `GET /jobs/pipeline` and `GET /jobs/pipeline/{id}`: list or inspect jobs.
- `POST /jobs/pipeline/{id}/cancel`: cancel a queued job or terminate its process group.

Kinds are `crawl`, `frames`, `enrich`, `train`, `eval`, `sweep`, and `asset`.
Creation and cancellation of the last four require an owner; creation also
requires `confirm: true`. Crawl payloads default to `dry_run: true`.

Workers run as `python -m rogue_play_pipeline <kind> --job <id>`, using
`pipeline/.venv/bin/python` or `ROGUE_PLAY_PIPELINE_PYTHON`. The supervisor passes
`ROGUE_PLAY_JOB_DB` with the resolved database path. **Workers are row-reading
stubs:** `succeeded` means the row was validated; no crawl, training, generation,
or other backend work runs yet.

GPU requests use the §3.1 request shape through a persistent `gpu-broker` child
and its `LeasePool`; the API never imports the pipeline package. CPU workers
receive an empty `CUDA_VISIBLE_DEVICES`; GPU workers receive their leased UUIDs.
Worker heartbeats can be forwarded through `Supervisor.heartbeat`; process
existence does not refresh a heartbeat. Cancel sends SIGTERM, then SIGKILL after
the grace period. A lease is released only once the entire group has exited.
A failed broker refuses further GPU placement until restart.

States are `queued`, `running`, `cancelling`, `succeeded`, `failed`, `cancelled`,
and `interrupted`. Startup marks running/cancelling rows interrupted, cleans up
recorded orphan process groups, and blocks dispatch until they exit. Shutdown
cancels active workers and leaves queued jobs for the next start. Supervision
uses Linux process groups and `/proc`; Windows clients use the same HTTP API.
