"""Measurements for the G1 report: lines, cold import, latency, delivery, dependency weight.

    cd spikes/graphql && PYTHONDONTWRITEBYTECODE=1 <venv>/bin/python bench.py [--quick]

Everything runs on 127.0.0.1 with port 0 and a temp CA_HOME. Prints one JSON object.
"""

from __future__ import annotations

import http.client
import importlib.metadata as md
import json
import logging
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import common as c

logging.disable(logging.CRITICAL)
QUICK = "--quick" in sys.argv
N = 300 if QUICK else 2000
N_HTTP = 100 if QUICK else 500
N_EVENTS = 100 if QUICK else 300
LIBS = ("ariadne", "graphene", "strawberry")
AGENT_FIELDS = ("id display_name created_at card_json team_member avatar_attachment_id role oversight_role "
                "effective_oversight_role custom_display_name animated_avatar vtuber_character")
MEMORY_FIELDS = ("id scope workspace_path tier agent_id title body tags_json created_at updated_at stale "
                 "source_event_id tool")


def pct(samples: list[float]) -> dict:
    s = sorted(samples)
    return {"p50_us": round(statistics.median(s) * 1e6, 1), "p95_us": round(s[int(len(s) * 0.95) - 1] * 1e6, 1),
            "n": len(s)}


def timed(fn, n: int, warm: int = 100) -> dict:
    for _ in range(warm):
        fn()
    out = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return pct(out)


# ---------------------------------------------------------------------------- lines of code


def loc(path: Path) -> dict:
    lines = path.read_text().splitlines()
    code = [ln for ln in lines if ln.strip() and not ln.strip().startswith("#")]
    return {"lines": len(lines), "code_lines": len(code)}


def lines_of_code() -> dict:
    out = {f"{lib}_app.py": loc(c.SPIKE_DIR / f"{lib}_app.py") for lib in LIBS}
    out["schema.graphql (ariadne loads it; the others generate it)"] = loc(c.SDL_PATH)
    out["common.py (shared by all three)"] = loc(c.SPIKE_DIR / "common.py")
    return out


# ---------------------------------------------------------------------------- cold import


def cold_import(runs: int = 7) -> dict:
    """Median wall time of a fresh interpreter importing a module, minus ``python -c pass``.

    The venv holds no .pyc files, so ``no_bytecode`` compiles every module on each run. ``cached``
    first writes bytecode to a PYTHONPYCACHEPREFIX in a temp dir (never into the venv).
    """
    prefix = tempfile.TemporaryDirectory(prefix="ca-g1-pyc-")
    envs = {
        "no_bytecode": {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(c.SPIKE_DIR)},
        "cached": {**{k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"},
                   "PYTHONPYCACHEPREFIX": prefix.name, "PYTHONPATH": str(c.SPIKE_DIR)},
    }
    home = "import common; common.use_temp_home(); "
    codes = {"python -c pass (baseline)": "pass"}
    codes.update({f"import {m}": f"import {m}" for m in ("graphql", "ariadne", "graphene", "strawberry")})
    codes["import control routes only (agents, events; no GraphQL)"] = (
        f"import sys; sys.path.insert(0, {str(c.CONTROL_DIR)!r}); "
        "import src.agents.routes.agents, src.agents.routes.events")
    codes["import common (control routes + graphql-core)"] = home
    codes.update({f"import {lib}_app (library + schema build + common)": home + f"import {lib}_app" for lib in LIBS})

    def wall(code: str, env: dict) -> float:
        samples = []
        for _ in range(runs):
            t = time.perf_counter()
            subprocess.run([sys.executable, "-c", code], env=env, check=True, cwd=c.SPIKE_DIR)
            samples.append(time.perf_counter() - t)
        return statistics.median(samples)

    out = {}
    for mode, env in envs.items():
        if mode == "cached":
            for code in codes.values():
                subprocess.run([sys.executable, "-c", code], env=env, check=True, cwd=c.SPIKE_DIR)
        base = wall("pass", env)
        out[mode] = {label: round((wall(code, env) - (0 if code == "pass" else base)) * 1e3, 1)
                     for label, code in codes.items()}
    out["unit"] = "ms; baseline absolute, the rest over baseline"
    prefix.cleanup()
    return out


# ---------------------------------------------------------------------------- in-process latency


def in_process(apps: dict) -> dict:
    from src.agents.routes import agents as agent_routes
    from src.shared.request import Request

    agents_q = f"{{ agents {{ {AGENT_FIELDS} }} }}"
    memories_q = f"{{ memories {{ {MEMORY_FIELDS} }} }}"
    out = {"agents_rows": len(c.agents_list()), "memory_rows": len(c.MEMORY.list())}
    out["GET /ca/agents route fn + json.dumps"] = timed(
        lambda: json.dumps(agent_routes.hub_list_agents(Request(args=(), query={}))), N)
    for lib, app in apps.items():
        out[f"{lib}: {{ agents {{12 fields}} }} + json.dumps"] = timed(lambda app=app: json.dumps(app.execute(agents_q)), N)
    from graphql import execute as gql_execute, parse, validate
    schema = apps["ariadne"].schema
    for label, q in (("agents", agents_q), ("memories", memories_q)):
        doc = parse(q)
        assert not validate(schema, doc)
        out[f"graphql-core execute only, pre-parsed {label} (ariadne schema) + json.dumps"] = timed(
            lambda doc=doc: json.dumps(gql_execute(schema, doc).data), N)
    out["memory stub list + json.dumps (no GraphQL)"] = timed(lambda: json.dumps(c.MEMORY.list()), N)
    for lib, app in apps.items():
        out[f"{lib}: {{ memories {{13 fields}} }} + json.dumps"] = timed(
            lambda app=app: json.dumps(app.execute(memories_q)), N)
    return out


# ---------------------------------------------------------------------------- over loopback HTTP


def over_http(apps: dict) -> dict:
    from src.server import serve as serve_control

    control = serve_control("127.0.0.1", 0)
    cport = control.server_address[1]
    out = {}

    def get_agents():
        conn = http.client.HTTPConnection("127.0.0.1", cport, timeout=10)
        conn.request("GET", "/ca/agents")
        body = conn.getresponse().read()
        conn.close()
        return body

    out["CA control GET /ca/agents (new connection each)"] = timed(get_agents, N_HTTP, 20)
    body = json.dumps({"query": f"{{ agents {{ {AGENT_FIELDS} }} }}"})
    for lib, app in apps.items():
        server = c.serve(app.execute, app.subscribe, port=0)
        port = server.server_address[1]

        def post(port=port):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/graphql", body, {"Content-Type": "application/json"})
            data = conn.getresponse().read()
            conn.close()
            return data

        out[f"{lib}: POST /graphql agents (new connection each)"] = timed(post, N_HTTP, 20)
        server.shutdown()
        server.server_close()
    control.shutdown()
    control.server_close()
    return out


# ---------------------------------------------------------------------------- event delivery


def delivery(app) -> dict:
    """Publish -> client receipt, for GET /ca/events (long-poll) and the SSE subscription."""
    from src.server import serve as serve_control

    c.events.reset()
    control = serve_control("127.0.0.1", 0)
    cport = control.server_address[1]
    gql = c.serve(app.execute, app.subscribe, port=0)
    gport = gql.server_address[1]
    lp, sse, stop = [], [], threading.Event()
    ready = threading.Barrier(3)

    def long_poll():
        conn = http.client.HTTPConnection("127.0.0.1", cport, timeout=30)
        conn.request("GET", "/ca/events")
        after = json.loads(conn.getresponse().read())["next"]
        ready.wait()
        while not stop.is_set():
            conn.request("GET", f"/ca/events?after={after}&wait=2")
            reply = json.loads(conn.getresponse().read())
            now = time.perf_counter_ns()
            for e in reply["events"]:
                lp.append((now - e["payload"]["t"]) / 1e9)
            after = reply["next"]

    def subscription():
        conn = http.client.HTTPConnection("127.0.0.1", gport, timeout=30)
        query = "subscription { events { seq payload } }"
        conn.request("POST", "/graphql", json.dumps({"query": query}),
                     {"Content-Type": "application/json", "Accept": "text/event-stream"})
        resp = conn.getresponse()
        time.sleep(0.2)  # let the stream reach EventLog.since() before the first publish
        ready.wait()
        while not stop.is_set():
            line = resp.fp.readline()
            if line.startswith(b"data: {"):
                now = time.perf_counter_ns()
                sse.append((now - json.loads(line[6:])["data"]["events"]["payload"]["t"]) / 1e9)
        conn.close()

    threads = [threading.Thread(target=long_poll, daemon=True), threading.Thread(target=subscription, daemon=True)]
    for t in threads:
        t.start()
    ready.wait()
    time.sleep(0.2)
    for _ in range(N_EVENTS):
        c.events.publish("agent-event", {"t": time.perf_counter_ns()})
        time.sleep(0.01)
    time.sleep(0.5)
    single = {"long-poll GET /ca/events": pct(lp), "SSE subscription": pct(sse)}

    # A burst: 100 events at once. Time until the client holds all of them.
    lp.clear()
    sse.clear()
    t0 = time.perf_counter_ns()
    for _ in range(100):
        c.events.publish("agent-event", {"t": t0})
    deadline = time.monotonic() + 5
    while (len(lp) < 100 or len(sse) < 100) and time.monotonic() < deadline:
        time.sleep(0.005)
    burst = {"long-poll: last of 100 (ms)": round(max(lp) * 1e3, 2) if len(lp) == 100 else None,
             "SSE: last of 100 (ms)": round(max(sse) * 1e3, 2) if len(sse) == 100 else None}
    stop.set()
    c.events.publish("agent-event", {"t": time.perf_counter_ns()})  # wake both readers
    for t in threads:
        t.join(3)
    for server in (control, gql):
        server.shutdown()
        server.server_close()
    return {"single events, 10 ms apart": single, "burst of 100": burst}


# ---------------------------------------------------------------------------- dependency weight


def _requires(dist: md.Distribution) -> list[str]:
    out = []
    for req in dist.requires or []:
        if "extra ==" in req or 'extra=="' in req:
            continue
        name = req.split(";")[0].split("[")[0]
        for sep in "<>=!~ (":
            name = name.split(sep)[0]
        marker = req.split(";", 1)[1] if ";" in req else ""
        if "python_version < \"3.1" in marker or "python_version < '3.1" in marker or "python_full_version < '3.1" in marker:
            continue  # backports this interpreter does not install
        out.append(name.strip())
    return out


def closure(name: str) -> list[str]:
    seen, todo = [], [name]
    while todo:
        n = todo.pop()
        key = n.lower().replace("_", "-")
        if key in seen:
            continue
        try:
            dist = md.distribution(n)
        except md.PackageNotFoundError:
            continue
        seen.append(key)
        todo.extend(_requires(dist))
    return seen


def dist_info(name: str) -> dict:
    dist = md.distribution(name)
    size = 0
    for f in dist.files or []:  # RECORD; the venv has no .pyc files
        p = Path(dist.locate_file(f))
        if p.is_file():
            size += p.stat().st_size
    lic = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
    if not lic or len(lic) > 40:
        lic = "; ".join(x.split(" :: ")[-1] for x in dist.metadata.get_all("Classifier") or [] if "License" in x)
    return {"version": dist.version, "licence": lic, "kib": round(size / 1024)}


def dependency_weight() -> dict:
    out = {}
    for top in ("graphql-core", "ariadne", "graphene", "strawberry-graphql"):
        names = closure(top)
        infos = {n: dist_info(n) for n in names}
        out[top] = {"packages": infos, "total_kib": sum(i["kib"] for i in infos.values())}
    return out


def main() -> None:
    tmp = c.use_temp_home()
    c.seed_agents(50)
    c.MEMORY.load_seed(extra=200)
    import ariadne_app
    import graphene_app
    import strawberry_app
    apps = {"ariadne": ariadne_app, "graphene": graphene_app, "strawberry": strawberry_app}
    result = {
        "python": sys.version.split()[0],
        "load_avg_at_start": os.getloadavg(),
        "cpus": os.cpu_count(),
        "iterations": {"in_process": N, "http": N_HTTP, "events": N_EVENTS},
        "lines_of_code": lines_of_code(),
        "in_process": in_process(apps),
        "over_http": over_http(apps),
        "delivery": {lib: delivery(app) for lib, app in apps.items()},
        "dependency_weight": dependency_weight(),
        "cold_import": cold_import(),
        "load_avg_at_end": os.getloadavg(),
    }
    print(json.dumps(result, indent=1))
    tmp.cleanup()


if __name__ == "__main__":
    main()
