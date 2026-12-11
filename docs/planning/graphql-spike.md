# GraphQL spike (lane G1, plan D3)

Cross asked "We can explore GraphQL" (D3). This lane wrote a GraphQL schema for three command families, served it with three Python libraries, built an event subscription, and measured all of it against CA control's JSON routes and the `/ca/events` long-poll.

**Recommendation:** keep the JSON routes and don't add GraphQL now. In this setup it buys little and costs a lot (§6).

Cross chose plain JSON routes on 2026-12-11, and the spike code was deleted. It is in git history at `faa195b0` (`git show faa195b0:spikes/graphql/<file>`). Nothing under `control/` changed. The paths and commands below refer to that commit.

## 1. What was built

| File | What it is |
| --- | --- |
| `spikes/graphql/schema.graphql` | The SDL for the agents family (P4, 6 commands), the memory family (P5, 19 commands, typed from `crates/hub/src/store/types.rs` and the `store_memory` fixtures) and the events family |
| `ariadne_app.py`, `graphene_app.py`, `strawberry_app.py` | The same schema in each library. Agents resolve through `control/src/agents/routes/agents.py` and events through `control/src/agents/events.py` (and `routes/events.py` for the query form). Memory resolves through an in-memory stub seeded from `fixtures/golden/store_memory/_seed.json`, because P5 has not landed |
| `common.py` | Shared code: the temp `CA_HOME`, the memory stub, the event stream, and a stdlib `ThreadingHTTPServer` with `POST /graphql`. With `Accept: text/event-stream`, a subscription is served as Server-Sent Events (SSE) |
| `test_spike.py` | Nine tests. All three schemas match the SDL (types, fields, arguments, defaults) and give identical answers to the same reads and mutations. `agents` equals `GET /ca/agents` field for field. The SSE stream delivers events, reconnects with `Last-Event-ID`, returns 410 before the stream starts, and ends with a 410 error on an overrun |
| `bench.py`, `results.json` | The measurements below and the raw output of the run they come from |

Every server binds `127.0.0.1` on port 0 and uses a temp `CA_HOME`.

Run the spike with the migration venv; system Python lacks the packages:

```bash
cd spikes/graphql
V=~/Repositories/Repo/Coding-Assistants/.ca-worktrees/claude-ca-dashboard-migration/.venv/bin/python
PYTHONDONTWRITEBYTECODE=1 $V -m unittest test_spike -v   # 9 tests, OK
PYTHONDONTWRITEBYTECODE=1 $V bench.py > results.json      # about 2 minutes
```

## 2. Schema decisions

- **Names.** Fields and arguments use snake_case, the same keys as the JSON bodies. Strawberry and graphene camel-case by default, so both have it switched off. Mutations drop the `hub_` prefix (`write_memory`).
- **`scalar JSON`.** Used for event payloads and `AgentCard.input_schema`. None of the three libraries ships a JSON scalar that behaves the same way:
  - strawberry has one;
  - ariadne and graphene need about 5 lines each;
  - graphene's `JSONString` returns a string, which is the wrong shape.
- **Commands that return `()`** become `Boolean!` and return `true`.
- **`hub_memories_for_topic`** returns a `BTreeMap<agent, Vec<MemoryRecord>>`. GraphQL has no map type, so this is `[TopicGroup { agent_id, memories }]`, sorted by key.
- **Semantic and hybrid search** return `ScoredMemory { score, memory }`. The Rust command flattens the record and adds `score` (`#[serde(flatten)]`), and GraphQL cannot flatten. So the two shapes differ.
- **Enums** (`MemoryTier`, `MemoryScope`, `LinkSuggestionMode`):
  - The Rust parsers accept aliases (`short-term`, `short`). A GraphQL enum does not, so callers lose them.
  - A bad value now fails validation with graphql-core's text ("Value 'long' does not exist in 'MemoryTier' enum."), not the golden text ("invalid argument: unknown memory tier: long (expected one of: …)").
  - Either the golden error cases for these commands cannot be met, or tier and scope stay `String`.
- **Fields the JSON routes don't have**, added to show what GraphQL is for:
  - `Agent.card`: `card_json`, parsed;
  - `Agent.memories`;
  - `Memory.tags`;
  - `Memory.links`;
  - `MemoryLink.from` and `MemoryLink.to`.

  They make the graph recursive (`links { from { links { … } } }`). A real server would need depth and cost limits, and batching to avoid N+1 lookups; the spike has neither.
- **`Event.seq` is `Int`, which GraphQL limits to signed 32 bits.** The JSON cursor allows 18 digits. Seq restarts with the process, so 2³¹ is not reachable in practice. A seq past it would be a serialisation error, not a wrap.
- **Events appear twice:**
  - `Query.events(after, wait, boot)` is the long-poll as a query;
  - `Subscription.events(after, boot, topics)` is the push form.

  `topics` is new: it filters on the server, which the long-poll does not.

### Library differences found while building

- **Strawberry:**
  - gives every `Optional` argument a `= null` default in the printed schema;
  - needs `default_resolver=getitem` to resolve dicts;
  - collapses "field missing" and "field null" in input objects unless each field defaults to `UNSET`.

  That last point broke the card upsert. serde's `#[serde(default)]` takes a missing `specializations` but refuses `null`, and strawberry delivered `null` for an omitted field. Ariadne and graphene leave the key out. The spike drops `None` keys before calling the route. A client that sends an explicit `null` is refused in all three, as it is by Rust.
- **Graphene:**
  - `args` is a keyword argument of `graphene.Field`, so a GraphQL argument named `args` must be passed as `args={"args": …}`;
  - `global` cannot be a class attribute, so `MemoryScope` uses the functional Enum API;
  - subscriptions need an explicit `resolve_events` that returns the root.
- **Ariadne:**
  - leaves `data` out when validation fails, as the spec says; strawberry and graphene send `data: null`;
  - by default logs every resolver error with a traceback to stderr, and so does strawberry; graphene does not. Observed with one refused `search_memories` call per library.
- **Non-null root fields.** Every root field here is non-null. One failing field therefore nulls the whole `data`, and other fields in the same request are lost. That is normal GraphQL. A batched screen query would have to use nullable root fields to get partial results.

## 3. Measurements

**Setup.** Python 3.12.16 from the migration venv, on a 32-CPU machine. The load average was 3.7 at the start and 4.5 at the end, with nine other lanes running. The command was the `bench.py` line in §1, and the raw output is in `spikes/graphql/results.json`.

**What was measured:**
- **In-process series:** 2,000 iterations after 100 warm-up calls.
- **HTTP series:** 500 iterations, opening a new connection for each request.
- **Delivery series:** 300 events.
- **The hub:** 65 agents (50 seeded plus the built-in roster).
- **The memory stub:** 205 memories.

### Lines of code

Lines are non-blank and non-comment. `common.py` (414 lines) is shared by all three libraries and is not counted.

| Library | Its module | Plus SDL | Total |
| --- | --- | --- | --- |
| ariadne (schema-first) | 64 | 180 (`schema.graphql`, loaded) | 244 |
| graphene (code-first) | 201 | generated | 201 |
| strawberry (code-first) | 274 | generated | 274 |

All three cover the same 27 root fields: 11 queries, 15 mutations and 1 subscription.

### List query vs the JSON route, in process

Each figure includes `json.dumps` of the result. The JSON route figure includes opening `hub.db` and the SQLite query.

| Call | p50 µs | p95 µs |
| --- | --- | --- |
| `hub_list_agents` route function (65 rows) | 494 | 586 |
| ariadne `{ agents { 12 fields } }` | 2,451 | 2,836 |
| graphene, same | 2,390 | 2,831 |
| strawberry, same | 2,568 | 3,081 |
| graphql-core `execute` only, document pre-parsed and validated | 1,872 | 1,921 |
| memory stub `list()` (205 rows, no GraphQL) | 179 | 184 |
| ariadne `{ memories { 13 fields } }` | 4,887 | 5,323 |
| graphene, same | 4,660 | 5,233 |
| strawberry, same | 5,180 | 5,671 |
| graphql-core `execute` only, pre-parsed | 4,581 | 5,270 |

**What the numbers show:**
- GraphQL execution costs about 1.7–1.8 µs per resolved field, taken from the pre-parsed rows minus the plain call. For a 65-row list the whole request is about 5× the JSON route; for 205 memories it is about 27× the stub.
- Parsing and validating a small query costs about 0.3–0.6 ms: the full ariadne call minus the pre-parsed one.
- The library on top hardly matters. All three run the same graphql-core executor, and strawberry is about 5–11% slower than the other two.

### Over loopback HTTP

| Call | p50 µs | p95 µs |
| --- | --- | --- |
| CA control `GET /ca/agents` | 1,075 | 1,462 |
| ariadne `POST /graphql` agents | 2,982 | 3,841 |
| graphene `POST /graphql` agents | 2,919 | 3,818 |
| strawberry `POST /graphql` agents | 3,057 | 4,069 |

Control's request also passes its Host check and account gate, and the spike server has neither, so this comparison flatters GraphQL. These are milliseconds. A dashboard would not feel either one.

### Cold import

Each figure is the median of 7 fresh interpreters, in ms above `python -c pass` (6–7 ms):
- **No bytecode:** the venv has no `.pyc` files, so every module compiles on every run.
- **Cached:** bytecode was first written to a `PYTHONPYCACHEPREFIX` in a temp dir, never into the venv.

| Import | No bytecode | Cached |
| --- | --- | --- |
| control routes only (agents, events) | 32 | 24 |
| `graphql` (graphql-core) | 120 | 54 |
| `ariadne` | 184 | 79 |
| `graphene` | 175 | 70 |
| `strawberry` | 243 | 94 |
| `ariadne_app` (library + schema build + common) | 207 | 94 |
| `graphene_app` | 211 | 92 |
| `strawberry_app` | 287 | 129 |

### Dependency weight

The size is the installed file bytes from each package's `RECORD`. Only dependencies that this Python installs are counted (no extras, no backports). The licences come from the package metadata.

| Package | Closure | KiB | Licences |
| --- | --- | --- | --- |
| graphql-core 3.2.14 | itself | 1,106 | MIT |
| graphene 3.4.3 | graphql-core, graphql-relay 3.2.0, python-dateutil 2.9.0.post0, six 1.17.0, typing-extensions 4.16.0 | 2,152 | MIT; python-dateutil Apache-2.0 or BSD-3-Clause; typing-extensions PSF-2.0 |
| ariadne 1.1.1 | graphql-core, starlette 1.10.0, anyio 4.16.0, idna 3.21, typing-extensions | 2,863 | BSD-3-Clause; MIT (anyio); BSD-3-Clause (starlette, idna); PSF-2.0 |
| strawberry-graphql 0.327.7 | graphql-core, cross-web 0.9.0, packaging 26.4, python-dateutil, six, typing-extensions | 3,453 | MIT; packaging Apache-2.0 or BSD-2-Clause; the rest as above |

Ariadne requires starlette and anyio even though this spike uses neither. All the licences are permissive and compatible with AGPL-3.0 and RP's commercial track.

## 4. Subscriptions vs the long-poll

**Why SSE.** `websockets`, `uvicorn` and `wsproto` are not in the venv, and this lane may not install packages. So graphql-ws over WebSockets could not be built without hand-writing RFC 6455 framing on top of `http.server`. The subscription is SSE in graphql-sse's "distinct connections" mode: `POST /graphql` with `Accept: text/event-stream`. It was built for all three libraries.

**How the stream works:**
- **Message ids.** Each event is sent as `event: next`, `id: <boot>:<seq>`, `data: {"data": {"events": {...}}}`.
- **Reconnect.** A reconnecting client sends `Last-Event-ID: <boot>:<seq>`, which becomes `after` and `boot`. So the cursor and the boot check from `GET /ca/events` map onto SSE with no new state.
- **410 before the stream:**
  - The cases are a cursor whose events were dropped, a cursor ahead of the server, and a boot mismatch.
  - The server checks them before it sends the 200, so the reply is a plain HTTP 410 whose body is `{"errors": [{..., "extensions": {"code": "CURSOR_GONE", "status": 410, "boot", "oldest", "latest"}}]}`.
- **Overrun during the stream.** Once the 200 has gone out, the status can't change. An overrun therefore arrives as a `next` message with that error, followed by `complete`. The client reloads its state and starts again from `latest`, as with the long-poll.
- **Keep-alive.** A comment line goes out every 15 s, so a dead client is noticed. No test exercised this path.

**Where the SSE cursor mapping falls short of the long-poll.** The mapping needs new client state in three places:
- **No cursor before the first event.** A client that subscribes without `after` and drops before any event arrives has no id. It reconnects "from now" and silently loses the gap. The long-poll always returns `next`, so the client always holds a cursor. A subscriber should therefore first read `{ events { boot next } }` and subscribe with `after` and `boot`, as the sketch in §5 does.
- **Resuming after a 410.** The client must reload and then continue from the `latest` in the error's extensions. Clearing the id and reopening "from now" would lose events published during the reload.
- **The `topics` filter.** It makes `Last-Event-ID` lag behind the stream. A quiet filter can then reconnect with a cursor that has fallen out of the 1024-event buffer and get a 410 that need not have happened.

**Delivery latency** is the time from `publish()` to the client holding the event, with both servers in the same process and real loopback sockets:

| Library under the SSE | Long-poll p50 / p95 µs | SSE p50 / p95 µs | Burst of 100, long-poll | Burst of 100, SSE |
| --- | --- | --- | --- | --- |
| ariadne | 453 / 747 | 546 / 931 | 2.2 ms | 7.7 ms |
| graphene | 473 / 729 | 589 / 974 | 1.6 ms | 6.6 ms |
| strawberry | 492 / 769 | 600 / 1,074 | 1.6 ms | 8.7 ms |

**Single events** arrive equally fast on both, under 1 ms. The long-poll has no gap to lose, because a held poll is waiting when the event is published.

**On a burst** the long-poll wins: one reply carries every event. SSE runs a GraphQL execution and sends a frame for each event. Each burst figure is one sample per library.

**What each costs the server:**
- **Long-poll.** A held poll uses one handler thread for at most 25 s, and the handler is synchronous.
- **SSE subscription.** It holds one handler thread for its whole life. That thread runs its own asyncio loop and a `to_thread` helper blocked in `EventLog.since()`.
- **Clean-up after a disconnect is fiddly.** The spike hit one race: after a client left, the event stream called `to_thread` once the handler's loop had shut its executor, raising "cannot schedule new futures after shutdown". `common.py` works around it by ending the stream on that error; the cause was not diagnosed. After a client leaves, the helper thread can stay blocked for up to 25 s.

**The client side:**
- **SSE** needs only QtNetwork (`QNetworkAccessManager`), which the dashboard already links. But `ApiClient` reads a reply once it finishes and judges success by the HTTP status. A stream needs a new class that reads on `readyRead`, parses the SSE lines and reconnects with `Last-Event-ID` (sketch in §5).
- **graphql-ws** would need `Qt6::WebSockets`:
  - Only the runtime is installed: `dpkg-query -W libqt6websockets6` gives `6.10.2-1`, and `qt6-websockets-dev` is not installed, so there is no CMake config.
  - It also needs a WebSocket server in control.
  - It has no `Last-Event-ID`, so the client would have to keep the cursor itself.

**The stdlib-only rule.** The rule (ADR 0004, `control/README.md`) has no clean way to host GraphQL in control:
- **In the server process.** This breaks the rule. graphql-core alone is 1.1 MB of pure Python with no dependencies on 3.12 or later, so it is the smallest version of the break.
- **In a worker (`workers/__init__.py`).** This doesn't fit:
  - A worker serves one request at a time, so it cannot hold a subscription.
  - The event log lives in memory in the server process, so a worker can't reach it.
  - Every resolver would have to call back into the server's routes, putting a second hop on every field.
- **Vendored graphql-core.** This keeps to the rule in name only.

## 5. Qt client sketch

This is not built. These members were checked in the Qt 6.8 docs (6.10.2 is installed): `QNetworkRequest::setTransferTimeout(std::chrono::milliseconds)` (since 6.7), `HttpStatusCodeAttribute`, `QIODevice::canReadLine`, `QByteArray::chopped`, `QWebSocket::open(QNetworkRequest, QWebSocketHandshakeOptions)` (since 6.4) and `QWebSocketHandshakeOptions::setSubprotocols`. `nam_` is the screen's `QNetworkAccessManager`, and `token` comes from `core/auth`.

**One query:**

```cpp
QNetworkRequest req(QUrl("http://127.0.0.1:8878/graphql"));
req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
req.setRawHeader("Authorization", "Bearer " + token);
const QJsonObject body{{"query", "{ agents { id display_name role memories { id title } } }"}};
QNetworkReply* reply = nam_->post(req, QJsonDocument(body).toJson(QJsonDocument::Compact));
connect(reply, &QNetworkReply::finished, this, [this, reply] {
  reply->deleteLater();
  const QJsonObject doc = QJsonDocument::fromJson(reply->readAll()).object();
  // GraphQL answers 200 with "errors": the HTTP status is not the error signal.
  if (const QJsonArray errors = doc.value("errors").toArray(); !errors.isEmpty()) {
    show_error(errors.first().toObject().value("message").toString());
    return;
  }
  model_.set_agents(doc.value("data").toObject().value("agents").toArray());
});
```

**One subscription, over SSE.** The client first reads the cursor with `{ events { boot next } }`, so it always has an `after` to resume from (§4).

```cpp
// Opens POST /graphql with Accept: text/event-stream and reads it line by line.
// boot_ and after_ come from `{ events { boot next } }` before the first open().
void EventStream::open() {
  QNetworkRequest req(QUrl("http://127.0.0.1:8878/graphql"));
  req.setHeader(QNetworkRequest::ContentTypeHeader, "application/json");
  req.setRawHeader("Accept", "text/event-stream");
  req.setRawHeader("Authorization", "Bearer " + token_);
  req.setTransferTimeout(std::chrono::seconds(40));  // the server sends a keep-alive every 15 s
  const QJsonObject body{
      {"query", "subscription($after: Int, $boot: String) "
                "{ events(after: $after, boot: $boot) { seq topic payload at } }"},
      {"variables", QJsonObject{{"after", after_}, {"boot", boot_}}}};
  reply_ = nam_->post(req, QJsonDocument(body).toJson(QJsonDocument::Compact));
  connect(reply_, &QIODevice::readyRead, this, &EventStream::read_lines);
  connect(reply_, &QNetworkReply::finished, this, &EventStream::finished);
}

void EventStream::read_lines() {
  while (reply_->canReadLine()) {
    const QByteArray line = reply_->readLine().chopped(1);  // drop "\n"
    if (line.isEmpty()) { dispatch(event_, data_); event_.clear(); data_.clear(); continue; }
    if (line.startsWith(':')) continue;                       // keep-alive
    if (line.startsWith("event: ")) event_ = line.mid(7);
    else if (line.startsWith("data: ")) data_ += line.mid(6);
    // "id: <boot>:<seq>" is not needed: dispatch() sets after_ from each event's seq.
  }
}

// dispatch() emits each event and sets after_ = seq. On an error frame with
// extensions.code == "CURSOR_GONE" it stores gone_latest_ = extensions.latest.
void EventStream::finished() {
  const int status = reply_->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
  const QJsonObject body = status == 410 ? QJsonDocument::fromJson(reply_->readAll()).object() : QJsonObject{};
  reply_->deleteLater();
  if (status == 410) {
    const QJsonObject ext = body["errors"].toArray().first().toObject()["extensions"].toObject();
    gone_latest_ = ext["latest"].toInteger();
    boot_ = ext["boot"].toString();
  }
  if (gone_latest_ >= 0) {  // reload what the screen shows, then go on from latest
    after_ = gone_latest_;
    gone_latest_ = -1;
    emit reload_needed();
  }
  QTimer::singleShot(backoff_.next(), this, &EventStream::open);
}
```

**What the plan's long-poll needs instead:** a loop of `ApiClient::get_json("/ca/events?after=N&wait=25")` with a transfer timeout above 25 s. `ApiClient` already does this, and no new class is needed.

**What graphql-ws would need instead:**
- `QWebSocket::open(QNetworkRequest, QWebSocketHandshakeOptions)` with `setSubprotocols({"graphql-transport-ws"})`, available since 6.4;
- `connection_init`, `subscribe`, `next` and `complete` messages over `textMessageReceived`;
- the cursor kept in the client and sent in `variables` on each reconnect.

## 6. Recommendation

**Best candidate of the three: ariadne.**
- It takes the least code: 64 lines plus the SDL.
- The SDL is the contract file, which a C++ client can read too.
- Its speed is level with graphene's.

Its costs:
- it pulls in starlette and anyio, which nothing here uses;
- it logs resolver tracebacks by default.

Graphene has the lightest dependency closure but about three times the code. Strawberry has the most code, the slowest import and the heaviest closure. For subscriptions the library makes no measurable difference (§4).

**Keep the JSON routes. Do not add GraphQL beside them now, and do not switch.**

**What GraphQL would cost here:**
1. **It breaks the stdlib-only rule, or needs a second server.** At minimum graphql-core (1.1 MB) goes into the control process (§4). A worker cannot host it.
2. **It bypasses the route contract.** One `/graphql` row gets one role, one body limit and one access-log entry. Every row today carries:
   - its own role (`ANY` or `OVERSEER`);
   - its own entry in the overseer access log;
   - its own `BODY_LIMITS`;
   - 404 and 405 behaviour.

   With GraphQL, role checks and the audit move to every resolver or a directive. A mutation document holding several fields would need per-field logging. That is where a security bug would come from.
3. **It is slower:**
   - about 5× in process on a 65-row list;
   - about 2.8× over HTTP;
   - about 0.6 ms per request just to parse and validate.

   None of that matters for a dashboard, but nothing is gained in return.
4. **It breaks fidelity with Rust.** Enums drop the Rust parse aliases and the golden error text. Several fields need a new shape:
   - scored search results lose the flattened record;
   - `memories_for_topic`'s map becomes a list;
   - input objects collapse missing and null.

   The port lanes test against byte-exact golden fixtures, and GraphQL would be a second shape to keep in step.
5. **Subscriptions don't beat the long-poll:**
   - single events arrive in the same time;
   - bursts are about 4× slower;
   - each subscriber holds a thread for its whole life;
   - the Qt client needs a new streaming class.

   SSE does map the cursor semantics cleanly (`Last-Event-ID`, then 410). The same SSE framing could serve plain JSON from `/ca/events` with no GraphQL at all, if push is ever wanted.

**What GraphQL would buy:** a screen could fetch a nested graph (agents → memories → links) in one round trip and pick its fields. The memory graph view (`ca-memory`, S1) is the one place this helps. A purpose-built JSON route, such as `GET /ca/memory/graph?memory_id=&depth=`, gets the same with none of the costs above.

**If Cross still wants GraphQL:**
- **Approach.** Add it beside the JSON routes, read-only (queries only, no mutations or subscriptions), as one `ANY` row `POST /ca/graphql`, after P5.
- **Library.** Use graphql-core directly, schema-first. Ariadne's 64 lines plus `schema.graphql` show how small that is: ariadne is graphql-core plus a resolver map, and it pulls in starlette and anyio for nothing here. This variant was not built.
- **Safeguards.** Add a depth and cost limit and a per-request resolver budget.
- **Rules.** Record the exception to the stdlib-only rule in an ADR.
- **Cost.** About one lane, plus keeping the SDL in step with every family that joins it.
