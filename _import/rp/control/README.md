# control/

Rogue Play's control service (loopback, `127.0.0.1`, by default). The server runs on the Python standard library; the
character statistics (`src/dashboard/cast/`, run as a subprocess) need PyYAML and jsonschema.
`pyproject.toml` is the package metadata. Image bytes, telemetry ingests, and the
monetization ledger stay under `$ROGUE_PLAY_DATA`.

```bash
cd control
PYTHONPATH=. python3 -m src.main serve
PYTHONPATH=. python3 -m src.main routes   # every route and who may call it
PYTHONPATH=. python3 -m src.main report
PYTHONPATH=. python3 -m src.main workflows
PYTHONPATH=. python3 -m unittest discover -s test -v
PYTHONPATH=. python3 -m unittest discover -s benchmark -v
```

| Directory | Purpose |
| --- | --- |
| `src/` | Service source. `python -m src.main` is the CLI. |
| `src/artlab/` | Review jobs, PNG edit, T0 screen, llama.cpp preset list. |
| `src/server/` | HTTP server, request gate, accounts and audit, studio page. `routes.py` is the route table. |
| `src/shared/` | Request error and checks, record clock, data root. |
| `src/supervise/` | Pipeline job store, worker supervisor and brokers (the work itself is in `pipeline/`). |
| `src/dashboard/` | Catalog, ledger, curation, stats, economy, studio, training plans. |
| `src/dashboard/cast/` | Character statistics and card validator, `/cast/*` routes ([README](src/dashboard/cast/README.md)). |
| `test/` | Unit tests. |
| `benchmark/` | Timing check for telemetry ingest. |
| `config/` | Host (default loopback), port, ComfyUI URL, llama port. |
| `validation/` | Layout check for this package. |

The native Qt dashboard lives in `dashboard/` and talks to `http://127.0.0.1:8877` by default (the
Tauri/React web dashboard under `dashboard/` was retired in #236).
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
  --title "Review Verdigris combat batch" \
  --description "Five combat stills for identity, hands and props." \
  --where "Review / concepts / mob-1" \
  --by codex \
  --item art-lab:game/art/concepts/mob-1/a.png \
  --item art-lab:game/art/concepts/mob-1/b.png

PYTHONPATH=control python3 -m src.main task list --status pending
PYTHONPATH=control python3 -m src.main task update <id> --status in_progress --note "started"
just task-add title="Review Verdigris combat batch" --description "..." --where "Review / concepts / mob-1" --by codex --item art-lab:game/art/concepts/mob-1/a.png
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

## Accounts and transport

Bootstrap the first overseer locally before using the API:

```bash
cd control
PYTHONPATH=. python3 -m controllers accounts afonso
```

This prints the new bearer token once. Store it privately; API requests use
`Authorization: Bearer <token>`. The account store is
`$ROGUE_PLAY_DATA/accounts/accounts.json` (0600). Until that store exists the
loopback dashboard runs as the implicit local overseer (`local` in the audit log), so
`just dashboard` keeps working before the dashboard client can send a token.
Once an overseer is bootstrapped every request needs a valid token; a wrong or
disabled token is 401. Static UI files and CORS preflight remain public
(see Request gate below for which origins get CORS headers).
Overseer-only `GET /accounts` lists names, roles and enabled flags (never tokens);
overseer-only `POST /accounts` accepts `name`, `role` (`overseer` or `partner`) and
optional `enabled` (default true). Updating an account rotates its token. The
last enabled overseer cannot be disabled or demoted.

Overseer checks precede dispatch for safety-list writes (`/filters/*`), source and
`paid_tier` writes (`/sources/*`), cloud/storage settings writes (`/settings/*`),
training/Comfy mutations and reviewed-confirm/promote. Pipeline filter and settings
write handlers are integration hooks: overseers receive 501 until those handlers
land; partners receive 403; reads fall through to 404. Partner search, curation, drafts and studio use their own
tokens. Image responses use `Cache-Control: no-store`.

Privileged attempts and outcomes append account, UTC time, route and status to
`$ROGUE_PLAY_HOT/audit.jsonl` (default `$ROGUE_PLAY_DATA/hot/audit.jsonl`). Bodies
and tokens are excluded. Accounts are managed on this workstation; no SSH account
shape is selected (architecture plan §13 item 11).

The host is a setting that defaults to `127.0.0.1` (loopback). `--host 0.0.0.0`, a LAN
address or a hostname is allowed when the overseer chooses it; the server then prints a
warning at startup, because bearer tokens travel over plain HTTP (TLS is a later option)
and, until an overseer is bootstrapped, every caller acts as the local overseer. The Host
check still runs on such a bind (see "Request gate"): list the LAN names and IPs that other
machines use in `allowed_hosts`, next to `host` in `control/config/default.yaml`. Job
workers of a `0.0.0.0` or `::` server are handed a loopback `ROGUE_PLAY_CONTROL_URL`
(`http://127.0.0.1:<port>`), so their per-job token never crosses the LAN; only a bind to
one specific address hands out that address. For an SSH forwarding deployment use
`python3 -m src.main serve --session-kind ssh-forwarded`. `/health` and `/overview`
include `session.kind` and the authenticated account. The kind is `loopback` on a
loopback bind and `network` on any other bind; `--session-kind loopback` with a
non-loopback `--host` (or `network` with a loopback one) stops the server at startup.
`ssh-forwarded` is operator-declared: the server cannot distinguish a forwarded
connection from a local one and does not trust forwarding headers. `session`
also reports `accounts_initialized`. The dashboard API client is unchanged;
token entry is a separate UI integration, so bootstrap the first overseer only
once the client can attach the header (or when a partner needs access).

### Request gate

Every request passes two checks before any route runs (`_host_allowed` and
`_same_origin_write` in `src/server/`):

- **Host.** On every bind, loopback or not, a request gets `403 host not allowed`
  unless its `Host` header is `127.0.0.1`, `localhost` or `[::1]` on the listening port,
  an `allowed_hosts` entry, or the one LAN address the server is bound to (on the
  listening port). This stops a web page that rebinds its own name to this server, and
  it covers reads too. `allowed_hosts` is empty by default, so a `0.0.0.0` bind answers
  only loopback names until the overseer lists the LAN names and IPs other machines use;
  a bare entry (`192.168.1.20`, `studio-box.lan`, `fe80::1`) matches on the listening
  port and `name:port` matches exactly. With `--session-kind ssh-forwarded` a loopback
  name on any port is accepted, because the forwarded local port is not known to the
  server. A request with no `Host` header (HTTP/1.0) is served: browsers always send one.
- **Writes from another origin.** A `POST`, `PUT`, `PATCH` or `DELETE` whose `Origin`
  (or, without one, `Referer`) is not the origin the request was sent to gets
  `403 cross-site request refused`. With neither header, `Sec-Fetch-Site` must be
  `same-origin`, `none` or absent. The desktop app, the CLI and the job workers send
  none of these headers. The bundled `/studio` page sends the server's own origin.

CORS headers are sent only to origins listed in `allowed_origins`; there is no
wildcard. `control/config/default.yaml` holds the two allow-lists, both empty by
default and read when the server starts:

```yaml
allowed_origins: moz-extension://<id>, http://localhost:5177   # may write and read (CORS)
allowed_hosts: 192.168.1.20, desk.example:8443                # extra Host names to serve
```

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
`filter_query`, `trigger` (default `rp_charlotte`), and `adult_confirmed: true`.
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
