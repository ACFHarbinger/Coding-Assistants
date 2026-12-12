# Files copied from Rogue Play

Some of CA control is copied from Rogue Play's `control/` (plan Q1). The copies are pinned
to one RP commit. Since the union import (this tree holds RP's `control/` too) the server
files below are merges of both products, not copies: the Changes column says what each one
holds beyond RP's file. Change a `none` copy only by updating the pin; an edit made only
here is drift. The rest of RP's `control/` (`src/dashboard/`, `src/artlab/`, `src/supervise/`,
`controllers/`, the other tests) came over unchanged at the pin and is not listed.

Pinned RP commit: `3f5c24db3c3fdcdf866b19837a9f73037ed10fc3`

`test/test_upstream.py` checks every row: the CA file exists, the RP file
exists at the pin, and a row marked `none` is byte-identical to it. Set
`RP_REPO` to the RP checkout if it is not at the default path; without it the
test is skipped.

| CA path | RP path | Changes |
| --- | --- | --- |
| `src/shared/errors.py` | `control/src/shared/errors.py` | none |
| `src/shared/request.py` | `control/src/shared/request.py` | none |
| `src/__init__.py` | `control/src/__init__.py` | Restored from RP (CA's was empty): puts the repo root on `sys.path` so `common` imports, and the host repository too (`common.paths.repo_root()`), where `pipeline/` lives when this repository is a submodule. |
| `src/server/__init__.py` | `control/src/server/__init__.py` | Re-exports both products' names: `ArtLabHandler` and `ControlHandler` (one class), `DashboardHTTPServer` and `ControlHTTPServer` (one class), `check_start`, `_host_allowed`, `_static`. |
| `src/server/__main__.py` | `control/src/server/__main__.py` | Docstring names the one server; `python3 -m src.server` serves both route sets. |
| `src/server/handler.py` | `control/src/server/handler.py` | One `ControlHandler` (`ArtLabHandler` is an alias). After the shared gate (Host check, same-origin writes, body limits), a path under `/ca/` goes to CA's route table (OPEN, ANY and OVERSEER rows, access log, `serde_json` bodies, 405 with `Allow`); every other path, `/health` included, runs RP's chain unchanged (static, previews, media, playtests, adapters, pipeline, job routes, `routes.claims` and `routes.handle`) and writes `audit.jsonl`. `/health` is CA's (open on loopback, service `ca-control`, plus `families`, `pid`, `uptime_seconds`, `boot`). Rogue Play's media, playtests and pipeline methods are in `rp_handler.py`. On a host without `pipeline/`, a 500 of an RP route, and the catalog bridge's "communication failed" 503, become a 503 that says the host is not Rogue Play's. HEAD replies send no body; a 2xx OVERSEER GET on `/ca/` is logged at most once a minute per account and route. |
| `src/server/rp_handler.py` | `control/src/server/handler.py` | New. `_media_file`, `_playtests_stream`, `_send_ranged`, `_pipeline` and `_pipeline_heartbeat`, moved out of `handler.py` unchanged (a mixin). |
| `src/server/serving.py` | `control/src/server/serving.py` | One `ControlHTTPServer` (`DashboardHTTPServer` is an alias): CA's daemon threads, route table built at construction, configured host (default `127.0.0.1`, port 8878), IPv6 binds, `--allow-host`, lifecycle start and stop hooks, and RP's `allowed_hosts` and `allowed_origins`, `--session-kind`, `bind_warnings`, `session_kind_for`, `worker_control_url`, supervisor and catalog bridge. The supervisor and catalog bridge are made on first use, and started with the server only when the host repository has `pipeline/`. A non-loopback host with no account is refused (CA), not warned about (RP). `run()` reports a busy port or an unusable address as `error: cannot serve on host:port: ...` (exit 1). |
| `src/server/security.py` | `control/src/server/security.py` | `_host_allowed(server, host, policy)` holds both rules: policy `ca` (for `/ca/`) accepts the configured host, `--allow-host` names and, on a wildcard bind, any IP literal; policy `rp` (every other path) is RP's R1 rule, which does not accept IP literals on a wildcard bind; policy `health` (`GET /health`, which clients of both products probe by address) is served when either rule serves it. Both honour `ssh-forwarded`. `is_loopback` added. `_static`, the job and pipeline path patterns and the body limits are RP's. |
| `src/server/accounts.py` | `control/src/server/accounts.py` | One store at `<data root>/control/accounts.json` (`src.agents.paths`); RP's `$ROGUE_PLAY_DATA/accounts/accounts.json` is copied once into it when no CA store exists and `CA_HOME` is unset (never read in place; wrong mode or bad JSON is a 503). Two logs: `access_log` (`<data root>/control/access.jsonl`, `/ca/`) and RP's `audit` (`ROGUE_PLAY_HOT/audit.jsonl`). Grants, `require_grant` and `main` (bootstrap by name) are RP's; `set_enabled` and `role_of` are CA's. |
| `src/server/routes.py` | `control/src/server/routes.py` | CA's `RouteTable` for `/ca/` rows (refuses duplicates, unknown roles and unknown `{kind}`s) plus RP's `find`, `claims`, `handle`, `overseer_route`, `overseer_read` and prefix defaults. `ROLES` is both products' roles. `format_table()` prints RP's rows, then CA's, then the prefix defaults. `host_is_rogue_play()` is true when the host repository has `pipeline/`. |
| `src/server/rp_table.py` | `control/src/server/routes.py` | New. RP's route rows and extra roles (`JOB_TOKEN`, `OVERSEER_READ`, `OVERSEER_IN_ADAPTER`, `EXPORT_GRANT`, `BY_JOB_KIND`), unchanged except that `Route`, `ANY`, `OPEN`, `OVERSEER` and `JSON` come from `src.agents.routes`, and each handler module is imported through `_from`: one that cannot be imported (the host repository has no `pipeline/`) becomes a stand-in whose handlers answer 503 with the reason, so the server starts anyway. |
| `src/main.py` | `control/src/main.py` | RP's shim to `controllers/`; the docstring says which commands are CA's. |
| `controllers/studio_dispatch.py` | `control/controllers/studio_dispatch.py` | `serve` takes CA's arguments (`add_serve_arguments`, default port 8878, `--allow-host`) and passes them to `src.server.main`; `accounts bootstrap\|list\|add\|enable\|disable` is CA's, and RP's `accounts <name>` still means bootstrap. A `JobError` prints `error: ...` and exits 1. |
| `controllers/cli/arg_parser.py` | `control/controllers/cli/arg_parser.py` | The `serve` and `accounts` parsers as above. |
| `controllers/tools_dispatch.py` | `control/controllers/tools_dispatch.py` | The `accounts` tool is gone (it is a studio command now), so tool and studio names do not overlap. |

Tests that patch `ROGUE_PLAY_DATA` also patch `CA_HOME`, so a developer's own `CA_HOME` is never touched. Tests of RP's that CA's same-named files replaced are kept under `_rp`: `test/test_route_table_rp.py` and `test/test_accounts_rp.py` (RP's `test_route_table.py` and `test_accounts.py` at the pin; the second differs only in its two `/health` assertions, which follow CA's open loopback `/health`). `test/test_server.py` holds both products' tests.

## Rogue Play harness integration

Rogue Play owns `control/test/test_research_exp.py`, `test_style_lab_score_extra.py` and
`test_style_lab_significance.py`. The host workflow runs those files from its pinned
Rogue Play checkout against this app. Its private fake-process fixtures stay there.
This app's `control/test/_research_util.py` supplies the fixtures used by its own tests.

## The Rust sources

Docstrings that cite Rust files (`port of crates/hub/src/...`, `src-tauri/src/...`)
are history: lanes R2 and X2 deleted `crates/{hub,cli,claude,mcp}` and `src-tauri/`. They are at
commit `fd1d01ee`.
