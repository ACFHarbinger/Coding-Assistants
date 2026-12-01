---
name: run-control
description: Start, run, test and drive control/ - the loopback HTTP control API (art dashboard backend, /tasks, /media, /blind, /worktrees) and its CLI (`python3 -m src.main task|jobs|report|workflows|meta ...`, `python3 -m src.board list`). Use when asked to run the control server, hit its endpoints, file/list/update tasks safely, or run the control test suite.
---

control/ is a stdlib-only Python service: `python3 -m src.main serve` is the HTTP API,
the other `src.main` subcommands are a CLI over the same stores. Drive it with
`.claude/skills/run-control/smoke.sh`, which starts a server on a free port against a
throwaway data root, curls the main routes, runs the task CLI against the same store, and
stops the server by its own PID.

All paths below are relative to `control/` (inside whichever checkout or worktree you are
in). Every command was run from there.

## Safety first: never use the real data root

Every store (tasks, verdicts, seen, jobs, audit log, accounts) lives under
`$ROGUE_PLAY_DATA`, which **defaults to `~/RoguePlay-Data`** - the overseer's live data.
`tasks.json` there drives the overseer's dashboard bell. Any write you make (`task add`,
`POST /tasks`, `POST /media/verdict`, ...) without `ROGUE_PLAY_DATA` set lands in it.
Always export a temp dir first:

```bash
export ROGUE_PLAY_DATA=$(mktemp -d)/data PYTHONPATH=.
```

The overseer's own server usually holds `127.0.0.1:8877` (the default port). Check with
`ss -ltnp | grep 8877`; pick another port and never kill that PID.

## Prerequisites

Python >= 3.11 on PATH (`python3` here is 3.14; the uv venv is 3.12), `curl`, `jq`. No
third-party runtime deps. `gh` (authenticated) only for `src.board`.

## Setup

None for the server or CLI (stdlib). For pytest, the repo-root uv workspace already
contains `control`:

```bash
uv run --package rogue-play-control pytest -q test/test_tasks.py test/test_server.py
# -> 10 passed
```

## Run (agent path)

```bash
bash .claude/skills/run-control/smoke.sh
# ... == GET /health {"ok":true,"session":{"kind":"loopback",...}} ...
# -> SMOKE OK (port 51595, server pid 3265793); exit 0 on success
```

What it does: makes a sandbox (`mktemp -d`, or `SMOKE_DIR=...`), sets `ROGUE_PLAY_DATA`,
`ROGUE_PLAY_HOT`, `ROGUE_PLAY_PACKS` and every `ROGUE_PLAY_MEDIA_*` root into it, writes a
1x1 PNG at `media/concepts/smoke/a.png` and a 4-pair blind pack (`smoke-pack`, via
`src.dashboard.sandbox.seed_blind_pack`), starts `serve` on a free port, then exercises:

| step | sample response |
|---|---|
| `GET /health` | `{"ok":true,"session":{"kind":"loopback","account":{"name":"local","role":"overseer"},"accounts_initialized":false}}` |
| `GET /worktrees` | `{"read":["claude"],"write":"claude",...}` (lists real `git worktree list`, read-only) |
| `GET /media`, `GET /media/list?root=concepts&dir=smoke` | `[{"name":"a.png","reviewed":false,"seen":false}]` |
| `GET /media/unreviewed` | `{"total":1,"by_root":{"concepts":1,...},"by_worktree":{"default":1}}` |
| `POST /media/verdict` then `GET /media/verdicts` | `{"verdict":"keep","note":"smoke",...}` |
| `GET /blind` | `{"packs":["smoke-pack"]}` |
| `POST /tasks` -> `GET /tasks?open=1` -> `PATCH /tasks/<id>` -> `POST /tasks/read` | link auto-built: `#/review?worktree=art-lab&library=concepts&paths=smoke/a.png` |
| `Host: evil.example` / cross-site `Origin` write | `403` / `403` (request gate) |
| CLI `task add/update/list`, then `GET /tasks/<cli-id>` | API sees the CLI-written task |

Last step compares the sha256 of `~/RoguePlay-Data/dashboard/tasks.json` before/after (it
only warns on change: the overseer's server may write it). Knobs: `SMOKE_DIR=<dir>` (keep
the sandbox there), `KEEP=1`, `PORT=<n>`, `PYTHON=<interp>`. The sandbox is kept on
failure; `server.log` is inside it.

### Manual launch (to poke one route)

```bash
SB=$(mktemp -d -t rp-control.XXXXXX)
export ROGUE_PLAY_DATA=$SB/data PYTHONPATH=.
PORT=18977
python3 -m src.main serve --host 127.0.0.1 --port $PORT > $SB/server.log 2>&1 &
SERVER_PID=$!
for i in $(seq 1 50); do curl -sf http://127.0.0.1:$PORT/health >/dev/null && break; sleep 0.2; done
curl -s http://127.0.0.1:$PORT/tasks
# -> {"tasks": [], "unread": 0, "pending": 0, "open": 0}
curl -s -X POST -H 'Content-Type: application/json' -d '{"title":"t","description":"d","by":"me","link":"https://x.example"}' http://127.0.0.1:$PORT/tasks
# -> 400 {"error": "link must be an in-app hash route"}
kill $SERVER_PID; wait $SERVER_PID 2>/dev/null; rm -rf $SB
```

Ready marker in the log: `art dashboard http://127.0.0.1:<port>/`. The server logs no
per-request lines. Routes: `src/artlab/server.py` (gate, accounts, jobs, comfy, training)
and `src/dashboard/api.py` (tasks, media, blind, worktrees, research, lore, stats...).

### CLI (no server needed; same store as the API)

```bash
export ROGUE_PLAY_DATA=$(mktemp -d)/data PYTHONPATH=.
python3 -m src.main --help
python3 -m src.main task add --title "cli smoke" --description "from the CLI" --by smoke --item art-lab:game/art/concepts/smoke/a.png
python3 -m src.main task update <id> --status done --note ok
python3 -m src.main task list --status in_progress,done
python3 -m src.main jobs        # -> {"jobs": []}
python3 -m src.main workflows   # -> {"ok": true, "workflows": [...]}  (reads repo files only)
python3 -m src.main report      # telemetry + ledger summary
```

`just task-add` / `just tasks` / `just task-update` are thin wrappers (`PYTHONPATH=control`
from repo root) and honour the same `ROGUE_PLAY_DATA`.

### Board (GitHub Project #34)

Read-only use only - `claim/start/beat/block/done/mirror` write to GitHub issues:

```bash
python3 -m src.board list --limit 5
# ->  #1  [Review ]  -  -  -  Content tiers: allow T2 ...
```

## Run (human path)

`just art-serve` (port 8877) or `just dashboard` (native Qt app that auto-starts the API).
Both use the real `~/RoguePlay-Data` unless `ROGUE_PLAY_DATA` is set.

## Test

```bash
ROGUE_PLAY_DATA=$(mktemp -d) PYTHONPATH=. python3 -m unittest discover -s test
# -> Ran 625 tests in ~100s, OK
ROGUE_PLAY_DATA=$(mktemp -d) uv run --package rogue-play-control pytest -q
# -> 611 passed, 14 skipped (numpy-only style-lab tests) in ~95s; covers test/ + benchmark/
PYTHONPATH=. python3 -m unittest discover -s benchmark -p 'bench_*.py'   # -> Ran 1 test, OK
PYTHONPATH=. python3 validation/check_layout.py                         # -> control layout ok
```

One module / class / method:

```bash
PYTHONPATH=. python3 -m unittest discover -s test -p test_tasks.py          # -> Ran 8 tests, OK
PYTHONPATH=.:test python3 -m unittest test_tasks.TaskStoreTests.test_bad_links_and_items_rejected
uv run --package rogue-play-control pytest -q "test/test_tasks.py::TaskStoreTests::test_bad_links_and_items_rejected"
```

`just art::test` (repo root) runs the same unittest + benchmark commands but does not set
`ROGUE_PLAY_DATA`; prefix it with a temp one.

## Gotchas

- **`python3 -m unittest test.test_tasks` fails** with `ModuleNotFoundError: No module named
  'test.test_tasks'`: `control/test/` has no `__init__.py`, so `test` resolves to the stdlib
  test package. Use `discover -s test -p <file>` or put `test` on `PYTHONPATH` and name the
  module bare (`test_tasks.Class.method`).
- **Default port is taken** by the overseer's server: `serve` with no `--port` dies with
  `OSError: [Errno 98] Address already in use`. Always pass `--port`.
- **Unset `ROGUE_PLAY_DATA` = live overseer data.** That includes the unit tests' fallback
  paths; run them with a temp `ROGUE_PLAY_DATA` too.
- **`~/RoguePlay-Data/hot/` mtime changes every ~20 s** on its own (the overseer's server
  touching `jobs.sqlite3`). Don't mistake that for your run writing there; compare
  `tasks.json` by hash, not directory mtimes.
- **`tee /dev/stderr` inside a script run as `> log 2>&1`** truncates the log (it reopens
  the file at offset 0) - the first smoke draft lost half its output that way.
- **`ROGUE_PLAY_MEDIA_*` overrides** make listings tag items with worktree `default`
  instead of a worktree id (`by_worktree: {"default": 1}`); that is expected.
