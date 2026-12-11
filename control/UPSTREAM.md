# Files copied from Rogue Play

Some of CA control is copied from Rogue Play's `control/` so that the two
services can merge later (plan Q1). The copies are pinned to one RP commit.
Change a copy only by updating the pin; an edit made only here is drift.

Pinned RP commit: `bc8fe2c141b25e55d7570cf352880074c91ecbfc`

`test/test_upstream.py` checks every row: the CA file exists, the RP file
exists at the pin, and a row marked `none` is byte-identical to it. Set
`RP_REPO` to the RP checkout if it is not at the default path; without it the
test is skipped.

| CA path | RP path | Changes |
| --- | --- | --- |
| `src/shared/errors.py` | `control/src/shared/errors.py` | none |
| `src/shared/request.py` | `control/src/shared/request.py` | none |
| `src/server/__init__.py` | `control/src/server/__init__.py` | Re-exports only the CA server's names; RP's art lab, supervisor and catalog imports dropped. |
| `src/server/__main__.py` | `control/src/server/__main__.py` | Docstring names CA control. |
| `src/server/handler.py` | `control/src/server/handler.py` | `ArtLabHandler` is `ControlHandler`. `_dispatch` matches the route table built from `src.agents.routes` instead of RP's chain of special cases: OPEN rows skip authentication, OVERSEER rows check the role and write the access log, a known path with the wrong method is 405 with `Allow`. `/health` keeps RP's `ok`, `service`, `session` and adds `pid`, `uptime_seconds` and the event `boot`. Signed URLs, ranged files, uploads, pipeline jobs and `/accounts` dropped. `audit` is `access_log`. A 500 prints its traceback to stderr. HEAD replies send no body. A 2xx OVERSEER GET writes its `attempt` and outcome lines together, at most once a minute per (account, route pattern), so they stay paired; failures and other methods are logged every time (Cross, 2026-12-11). A JSON body is read on DELETE as on POST, PUT and PATCH (an empty one reads as `{}`), and a DELETE's query and body each get the other's string values they lack, so its arguments may come either way. |
| `src/server/serving.py` | `control/src/server/serving.py` | `ControlHTTPServer` with daemon threads, the route table built at construction (tests pass their own rows), a configured host (default `127.0.0.1`, port 8878), IPv6 binds and `--allow-host`. The loopback-only refusal is replaced by: refuse a non-loopback host while no account exists. No supervisor, catalog bridge or session-kind flag; the session kind is `loopback` or `network` from the host. `serve()` and the `serve` command run the `src.agents.lifecycle` start hooks once bound, and `shutdown` or `server_close` runs the stop hooks once. Without `--host`, the `serve` command binds `network.control_host` from `settings.toml` (default `127.0.0.1`). |
| `src/server/security.py` | `control/src/server/security.py` | `_host_allowed` accepts the configured host and `--allow-host` names as well as loopback, always on the bound port; a wildcard bind also accepts IP literals. `is_loopback` added. `_same_origin_write`, `_sanitize_json` and `_JSON_LIMIT` unchanged; the studio page, static files and job path patterns dropped. |
| `src/server/accounts.py` | `control/src/server/accounts.py` | Store at `<data root>/control/accounts.json` (`src.agents.paths`). `audit` is `access_log`, writing `<data root>/control/access.jsonl` (not `ROGUE_PLAY_HOT`), so it is not confused with the hub audit chain. Grants dropped (CA has none). `set_enabled` and `role_of` added. `main` dropped: the CLI is `src/main.py accounts`. |
| `src/server/routes.py` | `control/src/server/routes.py` | Holds no rows: `RouteTable` compiles the rows of `src.agents.routes` when the server is built, and refuses duplicates, unknown roles and unknown `{kind}`s. `_compile`, `find`, `FROM_CALL` handling, `_served_by` and `format_table` kept; prefix defaults and RP's row groups dropped. |
| `src/main.py` | `control/src/main.py` | RP's file is a shim to `controllers/`. CA's holds its own small parser: `serve`, `routes`, `accounts`. |

## The Rust sources

Docstrings that cite Rust files (`port of crates/hub/src/...`, `src-tauri/src/...`)
are history: lane R2 deleted `crates/{hub,cli,claude}`, the ported `crates/mcp`
servers and `src-tauri/`. They are at commit `fd1d01ee`. `crates/mcp` still holds,
unbuilt, the servers with no Python port (`blender`, `krita`, `godot`, `opentoonz`,
`core`, `bundle`).
