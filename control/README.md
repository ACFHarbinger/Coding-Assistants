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
`$ROGUE_PLAY_DATA/accounts/accounts.json` (0600). Missing accounts or tokens do
not grant local access. Static UI files and CORS preflight remain public.
`GET /accounts` lists names, roles and enabled flags without tokens; owner-only
`POST /accounts` accepts `name`, `role` (`owner` or `partner`) and optional
`enabled` (default true). Updating an account rotates its token. The last enabled
owner cannot be disabled or demoted.

Owner checks precede dispatch for safety-list writes (`/filters/*`), source and
`paid_tier` writes (`/sources/*`), cloud/storage settings writes (`/settings/*`),
training/Comfy mutations and adult-confirm/promote. Pipeline filter and settings
handlers are integration hooks: owners receive 501 until those handlers land;
partners receive 403. Partner search, curation, drafts and studio use their own
tokens. Image responses use `Cache-Control: no-store`.

Privileged attempts and outcomes append account, UTC time, route and status to
`$ROGUE_PLAY_HOT/audit.jsonl` (default `$ROGUE_PLAY_DATA/hot/audit.jsonl`). Bodies
and tokens are excluded. Accounts are managed on this workstation; no SSH account
shape is selected (architecture plan §13 item 11).

The server stays on loopback. For an SSH forwarding deployment use
`python3 -m src.main serve --session-kind ssh-forwarded`. `/health` and `/overview`
include `session.kind` and the authenticated account. The kind defaults to
`loopback` and is operator-declared: the server cannot distinguish a forwarded
connection from a local one and does not trust forwarding headers. The existing
dashboard API client is unchanged; token entry/attachment is a separate UI
integration, so the current unauthenticated dashboard cannot yet call the API.
