# control/

CA control: the Python service that replaces the Rust hub and the Tauri back
end (ADR 0004, `docs/planning/dashboard-migration.md`). Its server code uses
only the Python standard library.

```bash
cd control
PYTHONPATH=. python3 -m unittest discover -s test -v
```

| Path | Purpose |
| --- | --- |
| `src/main.py` | The CLI: `serve`, `routes`, `accounts`. |
| `src/server/` | HTTP server, request gate, accounts and access log. Mirrors RP's `control/src/server/` (`UPSTREAM.md`). |
| `src/agents/routes/` | One module per command family; `__init__.py` is the route contract. |
| `src/agents/paths.py` | Data root: `CA_HOME`, else `$ROGUE_PLAY_DATA/ca`. |
| `src/agents/events.py` | The event stream other modules publish to. |
| `src/agents/workers/` | Long-lived worker processes for code that needs non-stdlib packages (`__init__.py` is the protocol). |
| `src/shared/` | Request plumbing copied from Rogue Play (`UPSTREAM.md`). |

## Serving

```bash
cd control
PYTHONPATH=. python3 -m src.main serve --host 127.0.0.1 --port 8878
PYTHONPATH=. python3 -m src.main routes   # method, path, role and handler of every row
```

`--host` defaults to `127.0.0.1` and `--port` to 8878 (RP control has 8877).
Any host is allowed (plan D5), but the server refuses to start on a
non-loopback host until an account exists: with no accounts every caller is
the overseer. Over a non-loopback host, bearer tokens travel over plain HTTP.

The request gate, before any route:

- **Host header.** It must name a loopback name, the `--host` value or an
  `--allow-host` name (repeatable), on the bound port. On a wildcard host
  (`0.0.0.0`, `::`) any IP address is accepted too, but no other name, which
  blocks DNS rebinding.
- **Same origin.** A write sent by a page on another origin is refused (403),
  as in RP.
- **Bodies.** `POST`, `PUT` and `PATCH` bodies are JSON objects of at most
  64 KiB (413 above that).

Errors are `{"error": message}` with the status of the `JobError` raised.
Bodies are read as `serde_json` reads them (`src/agents/serde_json.py`). NaN, Infinity, an f64 overflow, a lone
surrogate, nesting deeper than 127 levels, or bytes that are not UTF-8 get a 400,
`request body is not valid JSON: <reason>`, before the route runs. Read any other outside JSON
(provider responses, transcripts, CLI input) with the same module.

JSON bodies are capped at 64 KiB (413 above that). A family raises the cap for one
row with `BODY_LIMITS = {(method, path): bytes}`, up to 64 MiB.
An unknown path is 404; a known path with the wrong method is 405 with
`Allow`. Unknown paths need an account too.

`GET /health` needs no token on a loopback bind. On a network bind it needs a
valid token once accounts exist. It returns RP's shape plus three fields:

```json
{"ok": true, "service": "ca-control", "session": {"kind": "loopback",
 "account": {"name": "local", "role": "overseer"}, "accounts_initialized": false},
 "pid": 4242, "uptime_seconds": 17, "boot": "9f2c4e1a0b3d5c7e"}
```

`session.kind` is `loopback` or `network`; `session.account` is null when the
caller sent no valid token.

## Accounts

```bash
PYTHONPATH=. python3 -m src.main accounts bootstrap cross   # first overseer; prints the token once
PYTHONPATH=. python3 -m src.main accounts add pat --role partner
PYTHONPATH=. python3 -m src.main accounts list
PYTHONPATH=. python3 -m src.main accounts disable pat
PYTHONPATH=. python3 -m src.main accounts enable pat        # prints a new token
```

Roles are `overseer` and `partner`. `accounts add` on an existing name keeps
its role unless `--role` is given; a new account defaults to `partner`.
Every save rotates the account's token,
and the last enabled overseer cannot be disabled or demoted. Until the first
account exists, every request acts as the local overseer (`local`), and a
request that sends a token gets 401. After that, every route except `/health`
needs `Authorization: Bearer <token>`. A wrong or disabled token gets 401.

| Route role | Who may call it |
| --- | --- |
| `OPEN` | anyone (only `/health`) |
| `ANY` | any enabled account |
| `OVERSEER` | an overseer (403 otherwise); every call is written to the access log |

The store is `<data root>/control/accounts.json` (mode 0600). The access log
is `<data root>/control/access.jsonl`. It gets one line before an overseer
call runs (`attempt`) and one line with the status when it ends; a refused
call gets only the status line. Each line holds `who`, `when`, `what` and
`outcome`, never tokens or bodies. This is not the hub's `audit_events`
chain.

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
