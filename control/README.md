# control/

The Python service behind the dashboard, the TUI, the `ca` CLI and Android: one HTTP server
(`python3 -m src.main serve`, port 8878) that serves two route families. CA's own live under
`/ca/` (the route contract in `src/agents/routes/`, roles `OPEN`, `ANY` and `OVERSEER`).
Rogue Play's (RP) keep their paths (`/tasks`, `/jobs`, `/media`, ...) and are answered by the
dashboard handlers in `src/dashboard/`. `GET /health` is shared. The server code uses only the
Python standard library; the character statistics (`src/dashboard/cast/`, run as a
subprocess) need PyYAML and jsonschema, and CA's workers under `src/agents/workers/` have
their own interpreters. `pyproject.toml` is the package metadata for the RP half. Image bytes,
telemetry ingests and the monetization ledger stay under `$ROGUE_PLAY_DATA`; CA's store is
`CA_HOME`, else `$ROGUE_PLAY_DATA/ca`.

```bash
cd control
PYTHONPATH=. python3 -m unittest discover -s test -v
PYTHONPATH=. python3 -m unittest discover -s benchmark -v
```

RP's tests also run under pytest from `control/` (the `conftest.py` there isolates the data
root, the GPU pool and the bus). A test of RP's that reads the host repository's `pipeline/`,
`game/` or `.agent/` needs that repository to be Rogue Play's (see "Host repository").

| Path | Purpose |
| --- | --- |
| `src/main.py` | The CLI, a shim over `controllers/`: `serve`, `routes`, `accounts` and RP's studio commands (`task`, `jobs`, `lore-*`, ...). |
| `controllers/` | Parser and dispatch of the CLI; `python3 -m controllers <command>` is the same CLI plus RP's tools. |
| `src/server/` | HTTP server, request gate, accounts and logs. `handler.py` has both products' dispatch; `routes.py` holds CA's `RouteTable` and RP's matching functions; `rp_table.py` is RP's route rows; `studio.html` is RP's page. Mirrors RP's `control/src/server/` (`UPSTREAM.md`). |
| `src/agents/routes/` | CA: one module per command family; `__init__.py` is the route contract. |
| `src/agents/paths.py` | CA's data root: `CA_HOME`, else `$ROGUE_PLAY_DATA/ca`. |
| `src/agents/events.py` | The event stream other modules publish to. |
| `src/agents/workers/` | Long-lived worker processes for code that needs non-stdlib packages (`__init__.py` is the protocol). |
| `src/shared/` | Request plumbing shared with Rogue Play (`UPSTREAM.md`), RP's record clock and data root. |
| `src/artlab/` | RP: review jobs, PNG edit, T0 screen, llama.cpp preset list. |
| `src/supervise/` | RP: pipeline job store, worker supervisor and brokers (the work itself is in `pipeline/`). |
| `src/dashboard/` | RP: catalog, ledger, curation, stats, economy, studio, training plans. |
| `src/dashboard/cast/` | RP: character statistics and card validator, `/cast/*` routes ([README](src/dashboard/cast/README.md)). |
| `test/` | Unit tests of both products. |
| `benchmark/` | Timing check for telemetry ingest. |
| `config/` | RP: host, port, ComfyUI URL, llama port, `allowed_hosts` and `allowed_origins`. |
| `validation/` | Layout check for this package. |

## Serving

```bash
cd control
PYTHONPATH=. python3 -m src.main serve --host 127.0.0.1 --port 8878
PYTHONPATH=. python3 -m src.main routes   # method, path, role and handler of every row
```

`--port` defaults to 8878 (RP's own `config/default.yaml` still says 8877: pass
`--port 8877` for an RP client that has not moved). `--host` defaults to
`network.control_host` in `settings.toml`, else `host` in `config/default.yaml`, else
`127.0.0.1`. Any host is allowed (plan D5), but the server refuses to start on a
non-loopback host until an account exists (a clear message names the bootstrap command):
with no accounts every caller is the overseer. Over a non-loopback host bearer tokens
travel over plain HTTP, and the server prints a warning at startup. `--allow-host NAME`
(repeatable) and `allowed_hosts` in `config/default.yaml` name the other `Host` values to
answer to. Job workers of a `0.0.0.0` or `::` server are handed a loopback
`ROGUE_PLAY_CONTROL_URL` (`http://127.0.0.1:<port>`), so their per-job token never
crosses the LAN; only a bind to one specific address hands out that address.
`--cpu-job-cap N` limits RP pipeline jobs on the CPU.

`--session-kind` declares the transport: `loopback` (default on a loopback host),
`network` (the only kind on another host) or `ssh-forwarded`, which is operator-declared
because the server cannot tell a forwarded connection from a local one and trusts no
forwarding header. A kind that contradicts `--host` stops the server at startup. `session`
in `/health` and `/overview` carries the kind, the caller and `accounts_initialized`.

The request gate, before any route of either family:

- **Host header.** It must name a name the server serves, on the bound port; otherwise
  `403 host not allowed`. This blocks DNS rebinding and covers reads. Loopback names
  (`127.0.0.1`, `localhost`, `[::1]`), `allowed_hosts` and `--allow-host` entries (a bare entry
  matches on the bound port, `name:port` exactly) and the one address a specific bind names
  are served. A request with no `Host` header (HTTP/1.0) is served: browsers always send one.
  With `ssh-forwarded`, a loopback name on any port is served. **The two products differ on a
  wildcard bind (`0.0.0.0`, `::`):** for `/ca/` paths any IP address is served too; for
  Rogue Play's paths only the names above are. `/health` is probed by clients of both products
  (the Qt dashboard, the Android client), so it is served when either rule serves it: a LAN IP
  literal that is not listed is answered there, and refused on every Rogue Play route.
- **Same origin.** A `POST`, `PUT`, `PATCH` or `DELETE` whose `Origin` (or, without one,
  `Referer`) is not the origin the request was sent to is refused (`403 cross-site request
  refused`). With neither header, `Sec-Fetch-Site` must be `same-origin`, `none` or absent.
  The desktop app, the CLI and the job workers send none of these headers.
- **Bodies.** JSON objects, at most 64 KiB (413 above that) unless a route says more. A family
  raises the cap for one `/ca/` row with `BODY_LIMITS = {(method, path): bytes}`, up to 64 MiB.

CORS headers are sent only to origins listed in `allowed_origins` (`config/default.yaml`);
there is no wildcard. Both allow-lists are empty by default and read when the server starts:

```yaml
allowed_origins: moz-extension://<id>, http://localhost:5177   # may write and read (CORS)
allowed_hosts: 192.168.1.20, desk.example:8443                # extra Host names to serve
```

### Errors

`/ca/` routes answer `{"error": message}` with the status of the `JobError` raised. Bodies
are read as `serde_json` reads them (`src/agents/serde_json.py`): NaN, Infinity, an f64
overflow, a lone surrogate, nesting deeper than 127 levels, or bytes that are not UTF-8 get a
400, `request body is not valid JSON: <reason>`, before the route runs. Read any other
outside JSON (provider responses, transcripts, CLI input) with the same module. RP's routes
keep their own text, `body must be JSON`. An unknown `/ca/` path is 404; a known one with the
wrong method is 405 with `Allow`; unknown paths need an account too. RP's unknown paths are 404.

`GET /health` needs no token on a loopback session, and a bad token there is ignored (RP's
`/health` answered 401; the merged server keeps CA's open `/health`). On any other session it needs a
valid token once accounts exist. It returns RP's shape plus fields of CA's:

```json
{"ok": true, "service": "ca-control", "families": ["ca-control", "rogue-play-dashboard"],
 "session": {"kind": "loopback", "account": {"name": "local", "role": "overseer"},
            "accounts_initialized": false},
 "pid": 4242, "uptime_seconds": 17, "boot": "9f2c4e1a0b3d5c7e"}
```

`session.account` is null when the caller sent no valid token. `families` lists the service
names of the products served, so a probe that looks for either name finds it.

## Accounts

One store serves both route families.

```bash
PYTHONPATH=. python3 -m src.main accounts bootstrap cross   # first overseer; prints the token once
PYTHONPATH=. python3 -m src.main accounts add pat --role partner
PYTHONPATH=. python3 -m src.main accounts list
PYTHONPATH=. python3 -m src.main accounts disable pat
PYTHONPATH=. python3 -m src.main accounts enable pat        # prints a new token
PYTHONPATH=. python3 -m controllers accounts cross          # RP's form: bootstrap
```

Roles are `overseer` and `partner`. `accounts add` on an existing name keeps its role unless
`--role` is given; a new account defaults to `partner`. Every save rotates the account's
token, and the last enabled overseer cannot be disabled or demoted. Until the first account
exists, every request acts as the local overseer (`local`), and a request that sends a token
gets 401. After that, every route except `/health` needs `Authorization: Bearer <token>`. A
wrong or disabled token gets 401. RP's `dataset_export` grant is kept in the same store
(`POST /accounts` with `grants`).

| Route role | Who may call it |
| --- | --- |
| `OPEN` | anyone (only `/health`) |
| `ANY` | any enabled account |
| `OVERSEER` | an overseer (403 otherwise); every call is written to the access log |

The store is `<data root>/control/accounts.json` (mode 0600), the CA data root. An RP install
whose accounts are in `$ROGUE_PLAY_DATA/accounts/accounts.json` and that has no CA store yet
has that file copied once into the CA store (mode 0600; the original is left alone and never
read again; nothing is copied when `CA_HOME` is set; a legacy file with the wrong mode or bad
JSON is refused with 503). The dashboard reads only the CA store, so both see the same accounts. Two logs, by route family:
`/ca/` calls go to `<data root>/control/access.jsonl`; RP's go to `$ROGUE_PLAY_HOT/audit.jsonl`
(default `$ROGUE_PLAY_DATA/hot/`). Both get one line before a privileged call runs
(`attempt`) and one with the status when it ends; a refused call gets only the status line.
A successful `OVERSEER` GET on `/ca/` is logged at most once a minute per account and route.
Each line holds `who`, `when`, `what` and `outcome`, never tokens or bodies. Neither is the
hub's `audit_events` chain.

Rogue Play's routes keep their own guards on top of the roles. `GET /accounts` (overseer
only) lists names, roles, enabled flags and grants, never tokens; `POST /accounts` and
`PUT /accounts` take `name`, `role` (`overseer` or `partner`), optional `enabled` (default
true) and `grants`. Overseer checks run before dispatch for safety-list writes (`/filters/*`),
source and `paid_tier` writes (`/sources/*`), cloud and storage settings writes
(`/settings/*`), training and Comfy mutations and reviewed-confirm or promote. The pipeline
filter and settings write handlers are integration hooks: an overseer gets 501 until those
land, a partner 403, and reads fall through to 404. Partner search, curation, drafts and
studio use their own tokens. The bundled `/studio` page and CORS preflight stay public.
Image responses use `Cache-Control: no-store`. The audit log holds account, UTC time, route
and status, never bodies or tokens.

## Events

`GET /ca/events?after=<seq>&wait=<seconds>&boot=<id>` (role `ANY`) is the
event stream as a long-poll (plan D2). Modules publish with
`src.agents.events.publish(topic, payload) -> seq`. The server keeps the last
1024 events in memory; nothing is written to disk.

```json
{"boot": "9f2c4e1a0b3d5c7e", "next": 42,
 "events": [{"seq": 42, "topic": "agent-event", "payload": {}, "at": "2026-12-10T12:00:00.000Z"}]}
```

Cursor rules:

1. Sequence numbers start at 1 and go up by 1. They restart with the process.
   `boot` is a random id drawn at process start, and every reply carries it.
2. With no `after`, the reply is "start from now": no events, and `next` is
   the latest seq. `wait` is ignored.
3. With `after`, events with seq > `after` come back at once if any exist.
   Otherwise the request is held for up to `wait` seconds (default 0, at most
   25) and returns as soon as one is published. An empty reply has
   `next == after`.
4. Pass `next` as `after` in the next request. `after=0` reads everything
   still kept, if nothing has been dropped yet.
5. **410 Gone** when the cursor cannot be continued:
   - events after it were dropped from the buffer;
   - it is greater than the latest seq (a cursor from before a restart);
   - `boot` is given and is not this process's boot id.

   The body is `{"error", "boot", "oldest", "latest"}`. Reload whatever
   state you show, then go on from `after=latest`.
6. A client that does not send `boot` must compare the reply's `boot` with
   the last one it saw. If they differ, the server restarted, so reload and
   start again from `next`.
7. A bad `after` (not a whole number, 0 or more) or `wait` (not a number,
   0 or more) is 400.

## Host repository

RP's handlers read `game/`, `pipeline/` and `.agent/` of the host repository:
`common.paths.repo_root()` is `ROGUE_PLAY_HOST_ROOT`, else the superproject when this
repository is a git submodule, else this repository. That folder is also put on `sys.path`
(`src/__init__.py`), which is how `pipeline.src.core.contracts` is found. When the host is not
Rogue Play (no `pipeline/`), the server still starts and RP's routes that need the host
answer `503` with one reason (`this route needs files of the host repository, which is not
Rogue Play's (it has no pipeline/)`): any RP route whose module fails with a 500 (the original
text goes to stderr), a catalog bridge that cannot start, and a handler module that cannot be
imported at all (its stand-in names the import error). CA's `/ca/` routes and `/health` are
unaffected.
The RP pipeline supervisor and catalog bridge are made on first use (`serve()` called from
code, tests) or, for `python3 -m src.main serve`, at start when the host has a `pipeline/`.

## Rogue Play routes

The native Qt dashboard lives in `dashboard/` and talks to this server (the Tauri/React web
dashboard was retired in #236).
`just dashboard` builds and starts the dashboard app. The app's **Server** screen
starts, stops and restarts the API as a child process, attaches to an API already
running on the configured port instead of launching a second one, and shows
`/health`, PID, uptime and a live log tail. Launch options (`--host`,
`--port`, `--cpu-job-cap`, `--session-kind`) are editable in that screen's form;
auto-start on dashboard open is a persisted setting, off by default. The app only
ever stops a server it started itself. Neither the app nor the API launches
ComfyUI or training.

`GET /worktrees` lists every `git worktree list` entry that shares this repo's
git-common-dir, plus the current read set and write target. `PUT /worktree` with
`{ "read": ["id", ...], "write": "id" }` updates the selection (read set non-empty;
write may be any allowlisted tree; ids or absolute paths; `..` and NUL rejected).
The selection is overseer-only once accounts exist, is kept in memory and under
`$ROGUE_PLAY_DATA/dashboard/worktree.json`, and affects only media roots
(`game/art/concepts`, `temp/renders/clips`, `temp/renders/models`) and
`packs_root` (`game/build/art_samples`, including blind review writes).
`ROGUE_PLAY_MEDIA_*` and `ROGUE_PLAY_PACKS` still override those paths.
`repo_root()` itself is unchanged.

## Overseer tasks

`$ROGUE_PLAY_DATA/dashboard/tasks.json` holds overseer tasks and notifications. Writes
take an exclusive lock and replace the file atomically, so the CLI and the API
can share the store. The dashboard server does not need to be running for an agent
to file a task. The store is shared across worktrees (`$ROGUE_PLAY_DATA`). If a
worktree does not yet contain `control/src/dashboard/overseer/tasks.py`, run the CLI with
`PYTHONPATH` pointed at the main checkout's `control/` directory.

```bash
# From the repository root (or any worktree). PYTHONPATH=control is required.
PYTHONPATH=control python3 -m src.main task add \
  --title "Review combat batch" \
  --description "Five combat stills for identity, hands and props." \
  --where "Review / concepts / mob-1" \
  --by codex \
  --item art-lab:game/art/concepts/mob-1/a.png \
  --item art-lab:game/art/concepts/mob-1/b.png

PYTHONPATH=control python3 -m src.main task list --status pending
PYTHONPATH=control python3 -m src.main task update <id> --status in_progress --note "started"
just task-add title="Review combat batch" --description "..." --where "Review / concepts / mob-1" --by codex --item art-lab:game/art/concepts/mob-1/a.png
just tasks --status pending
just task-update id="<id>" --status done --note "kept"
```

`--item` is `worktree:path` under `game/art/concepts`, `temp/renders/clips`, or
`temp/renders/models` (short form: `art-lab:concepts:mob-1/a.png`). If `--link`
is omitted, the CLI builds a Review deep link from the items. Links must be
in-app hash routes (`#/review?...`); external URLs and `javascript:` are
rejected. Title, description, where, and created_by are length-capped.

`GET /tasks` lists tasks (optional `status`, `open=1`). `POST /tasks` creates
one. `PATCH /tasks/<id>` updates `status` (`pending`, `in_progress`, `done`,
`rejected`), an optional `note`, and `read`. `POST /tasks/read` marks open
tasks read. Status moves: pending → in_progress / done / rejected; in_progress
→ done / rejected / pending; done or rejected → pending (reopen).

`GET /media/unreviewed` counts concept stills, clips and models that the overseer
has not opened and has not given a verdict, across the selected read
worktrees. `POST /media/seen` records that the overseer opened an item
(`$ROGUE_PLAY_DATA/dashboard/seen.json`, locked and replaced atomically, keyed by
worktree id and relative path). Listings set `reviewed` (has a verdict) and
`seen` (opened) on each file. Pack stills are not counted and are not recorded
as seen.

### Outfit batches root and Review metadata

`outfits` is an extra, read-only media root outside the repo: the outfit-mining
full pass at `~/.rp-staging/outfit-mining/fullpass` (override with
`ROGUE_PLAY_MEDIA_OUTFITS`). Only its `curated/` and `batches/` folders are
reachable. It is the same for every worktree, so its listings, verdicts, seen
records and metadata carry no worktree id.

Overseer metadata per Review item lives in `$ROGUE_PLAY_DATA/media/meta.jsonl`
(append-only, beside `verdicts.jsonl`, tagged with the worktree like verdicts;
the newest row per item wins). Fields: `characters`, `series`, `concepts`,
`tags`, `labels`, `tier` (T0/T1/T2) and `note`. A saved field is a manual
override and always wins; leaving it out of the next save resets it to
automatic. Automatic values come from the curated index
(`curated/index.json`) and the batch manifests (`batches/*/batch.json`).

- `GET /media/meta?root=&path=[&worktree=]`: `auto`, `manual`, `effective`, and
  read-only `info` (caption, warnings, school flag, allowed target tiers).
- `POST /media/meta` `{root, path, worktree?, overrides}`: saves the full
  override set. When the image maps to a curated record, it also exports every
  override to `curated/overrides.json` (keyed by curated id) and runs
  `ROGUE_PLAY_OUTFIT_SCRIPTS/curated_sync.py` (default
  `~/.rp-staging/outfit-mining/scripts`), so `curated_query.py --character …`
  sees the overseer's values first.
- `GET /media/meta/list?root=&dir=`: per-image tier (and whether it is manual),
  school-uniform flag, warnings and manual fields, for grid badges.
- `GET /media/meta/suggest`: autocomplete values. `POST /media/meta/sync`
  re-exports and re-syncs.

CLI (no server needed):

```bash
PYTHONPATH=control python3 -m src.main meta show --root outfits --path batches/batch-01/<file>.jpg
PYTHONPATH=control python3 -m src.main meta sync
PYTHONPATH=control python3 -m src.main meta batch-task --dir batches/batch-02 --by rogue-play
```

`meta batch-task` files an overseer task whose Go link is
`#/review?library=outfits&dir=<folder>`, with the T2 and school-flag counts in
the description. Task items also accept `<tree>:outfits:<path>`.

## Pipeline jobs

`src/supervise/` supervises one subprocess per job. Its SQLite table lives at
`$ROGUE_PLAY_HOT/jobs.sqlite3` (default `$ROGUE_PLAY_DATA/hot/jobs.sqlite3`),
separate from the art queue. Start the service with
`python3 -m src.main serve --cpu-job-cap 2`; `python3 -m src.main jobs` lists
persisted jobs without starting a scheduler. Larger priority values run first; equal priorities use creation order.

- `POST /jobs/pipeline`: `{kind, payload, priority?, gpu_request?, confirm?}`.
- `GET /jobs/pipeline` and `GET /jobs/pipeline/{id}`: list (newest first) or inspect jobs.
- `POST /jobs/pipeline/{id}/cancel`: cancel a queued job or terminate its process group.
- `POST /jobs/pipeline/{id}/heartbeat`: worker-only; the per-job token in
  `ROGUE_PLAY_JOB_TOKEN`, never an account bearer token. Forwards to
  `Supervisor.heartbeat`.

Kinds are `crawl`, `frames`, `enrich`, `train`, `eval`, `sweep`, and `asset`.
Creation and cancellation of the last four require an overseer; creation also
requires `confirm: true`. Crawl payloads default to `dry_run: true`.

Workers run as `python -m pipeline.src <kind> --job <id>` from the repository root, using
`ROGUE_PLAY_PIPELINE_PYTHON`, else `pipeline/.venv/bin/python` if it exists, else the control interpreter. The supervisor passes
`ROGUE_PLAY_JOB_DB` with the resolved database path, a per-job
`ROGUE_PLAY_JOB_TOKEN` (hashed in `worker_processes`), and
`ROGUE_PLAY_CONTROL_URL` for the loopback dashboard. The stub worker POSTs one
heartbeat over urllib. **Workers are row-reading stubs:** `succeeded` means the
row was validated; no crawl, training, generation, or other backend work runs yet.

GPU requests use the §3.1 request shape through a persistent `gpu-broker` worker
and its `LeasePool`; the API never imports the pipeline package. CPU workers
receive an empty `CUDA_VISIBLE_DEVICES`; GPU workers receive their leased UUIDs.
Process existence does not refresh a heartbeat. A broker snapshot of `stale`
marks the job `suspect` and those cards stay blocked until the process group
exits. Cancel sends SIGTERM, then SIGKILL after the grace period. A lease is
released only once the entire group has exited. A failed broker refuses further
GPU placement until restart.

States are `queued`, `running`, `cancelling`, `succeeded`, `failed`, `cancelled`,
and `interrupted`. Startup marks running/cancelling rows interrupted, cleans up
recorded orphan process groups, and blocks dispatch until they exit. Shutdown
cancels active workers and leaves queued jobs for the next start. Supervision
uses Linux process groups and `/proc`; Windows clients use the same HTTP API.

## Catalog routes

The service lazily starts `python -m pipeline.src catalog-broker`. That
stdio worker owns the SQLite connection and query compiler; control imports no
pipeline package. It reads the current filter/config files on each request.

- `GET /catalog/images`: `q` or JSON `query`, repeated `tag`, `source_site`,
  `review_state`, `content_tier`, `site_rating`, `media_type`, `dataset`, `limit`
  (1–200), and opaque `cursor` filters. Returns `images`, cursor and drop stats.
- `GET /catalog/images/{id}`: visible image metadata; a current permanent-list
  hit returns 404, including on direct lookup.
- `GET /catalog/search`: the shared tag language via `q`/`query`, metadata filters,
  cursor, actual total and per-search drop stats. GET hits retain the catalog
  row schema. `POST /catalog/search` accepts the structured form and projects
  `image_id`, `sha256_prefix`, string tags and the actual total into the existing
  Search screen's response shape.
- `GET /catalog/stats?dataset=`: catalog or immutable dataset aggregates.
- `POST /pipeline/query/preview`: `{source, query}` returns the
  dashboard's `effective`, `compiled`, `preview_count`, `drop_stats` shape.
  `preview_scope: catalog` identifies actual local catalog counts; it does not
  estimate an upstream site's listing. `source` selects the compiler adapter;
  `source:...` in the query or `source_site` filters the catalog rows.
- `GET /ingest/tag-vocab`: a visibly marked stub list from the allowlist and
  recorded tag fixture, pending the pinned WD vocabulary.

`POST /catalog/datasets` accepts `image_ids`, `purpose`, optional `name`,
`filter_query`, `trigger` (a default trigger word), and `adult_confirmed: true`.
The overseer can export; a partner needs the `dataset_export` grant, assigned through
overseer-only `POST /accounts` using `grants: ["dataset_export"]` (`[]` revokes it).
This rotates the account token as other account updates do. Every selected T1/T2
image must already have a passed appearance review recorded in the catalog.
The request cannot supply replacement provenance or review fields.

Snapshots go to `$ROGUE_PLAY_HOT/datasets/{version_id}` through the storage guard
and `export_snapshot` dataset gate before the version is recorded. Existing
snapshots are never overwritten. A refused export creates no dataset version.
`POST /sets/{id}/promote` runs the same hot-tier guard in a short subprocess
before it copies kept images into `$ROGUE_PLAY_DATA/dashboard/ready/{id}`. A
tripped guard is HTTP 409 and leaves any previous ready directory in place.
Partner catalog responses use `Cache-Control: no-store`. Dataset mutations are
audited without request bodies or tokens. A broken bridge returns 503 and never
silently retries a mutation.

## Local research graph

`just rgraph` manages a SQLite graph under `$ROGUE_PLAY_DATA/research/graph.sqlite`
(default `~/RoguePlay-Data/research/graph.sqlite`). Set `RGRAPH_DB` or pass
`--db FILE` before the command to select another database. The CLI uses the
control package's optional `graph` dependency. The control server can use the
same `ResearchGraph` API from `control.src.graph`.

```sh
just rgraph seed --offline
just rgraph query --type Paper
just rgraph evidence idea:plug-and-play-multi-stage-agent-memory-t0-t3
just rgraph export --format jsonl -o /tmp/research-graph.jsonl
just rgraph --db /tmp/research-copy.sqlite import /tmp/research-graph.jsonl
```

JSONL stores one typed node or edge per line. The original JSON snapshot
format remains available via `export --format json`. Both import formats
validate edge types and apply the whole file in one transaction. Use
`--format mermaid` or `--format dot` for diagrams. Add a paper from arXiv
with `just rgraph arxiv ARXIV_ID --by NAME`; that command fetches metadata.
