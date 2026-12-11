# 4. Port the logic to Python and C++; keep only the TUI in Rust

Date: 2026-12-10

## Status

Accepted. Supersedes the deferral in
[ADR 0003](0003-daemon-extraction-spike.md).

## Context

Coding-Assistants (CA) runs its logic in Rust: the `crates/hub` SQLite store,
the `ca` CLI, and the Tauri 2 back end in `src-tauri/`, under a React 19 UI.
The plan in [`dashboard-migration.md`](../planning/dashboard-migration.md)
moves CA onto the architecture of Project Rogue Play's control dashboard: a
native Qt 6 Widgets shell over a Python service. The aim is that the two apps
can later become one, sharing agent memory, the agent bus, settings and the
harnesses.

ADR 0003 kept everything in `src-tauri/` and deferred extracting a daemon
until the GraphQL API layer (RA1) defined its shape. Cross answered the
plan's open questions on 2026-12-10 (§1 and §2 of the plan). Those answers
replace that deferral with a full port, so the decision is recorded here.

## Decision

1. **Python owns state and everything that must outlive the window:** the
   SQLite store, files, processes, provider and network calls, and the
   listeners (TCP 5555, A2A). It runs as CA control, a service under
   `control/`. It listens on `127.0.0.1:8878` by default until the two apps
   merge.
2. **C++ owns the UI:** Qt 6 Widgets screens, Qt-free view models, and the
   interactive PTY terminal. Today only the terminal grid uses a PTY, so the
   PTY moves into the dashboard process and keystrokes never cross HTTP.
   Headless harness launches stay on plain pipes in Python.
3. **`crates/tui` stays Rust.** It stops linking `hub` and becomes an HTTP
   client of CA control.
4. **API style.** Plain JSON routes, `/ca/<family>/<noun>`, are the default.
   Events use a cursor long-poll, `GET /ca/events?after=<seq>`. The GraphQL
   spike (lane G1, `docs/planning/graphql-spike.md`) found no gain worth its
   costs, and Cross chose plain JSON routes on 2026-12-11. Nested reads get a
   purpose-built route, such as `GET /ca/memory/graph`.
5. **The loopback-only rule is overruled** for every listener. Port 5555
   keeps binding `0.0.0.0`. Control and A2A get a host setting that defaults
   to loopback, so nothing opens to the LAN unless someone asks.
6. **This supersedes ADR 0003's choice** to defer the extraction until RA1.
   The logic leaves Rust altogether rather than moving into a Rust daemon
   crate.

## Consequences

- Every invariant a rewrite must keep (the `hub.db` schema, the audit hash
  chain, the sync format, stored vectors, keyring entries, `settings.toml`,
  wire transcripts, `ca` output, command outputs) gets a golden fixture.
  Lane P1 records these from the Rust code while it still runs, and each port
  lane tests against them.
- The Tauri app keeps working until lane R2. R2 deletes Tauri, React and the
  ported Rust only once every fixture test passes and Cross agrees.
- Over HTTP, any account can call a route, whereas over Tauri only the local
  user could. So routes that run a process, touch a path, or change settings
  or credentials need the `OVERSEER` role.
- A control service on a non-loopback host sends bearer tokens over plain
  HTTP. TLS is a later option. Rogue Play's docs and its Server screen drop
  the loopback rule in lane R1.
- llama.cpp launches become a Python-supervised job instead of a PTY, so a
  server keeps running after the window closes.
- The Android app stays in Kotlin and keeps its wire protocol.
- ADR 0003 stays as written, per
  [ADR 0001](0001-record-architecture-decisions.md). This record does not
  decide its RD7 event-bus follow-up, which changes Rust code that the port
  will delete.
