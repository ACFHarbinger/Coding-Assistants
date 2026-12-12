"""GET /research/viz/*: the nine Insights data routes over small synthetic sources.

Every source root is pointed at a temp dir (task board, agent bus, HPO studies, research
runs, playtests, workbench transition log, asset register). Checks: payload shape per the
data contract, range filtering, empty states with a note, bad input -> 400, bearer auth over
a real loopback server, and that no builder writes or creates anything.
"""

from __future__ import annotations

import http.client
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from rp_host import package, require_host

pytest = package("pytest")
require_host("pipeline/src/core/contracts/__init__.py")  # src.dashboard.bridge imports it
from src.core import fsm
from src.dashboard.bridge import viz as viz_data
from src.server import routes, serve
from src.server.accounts import bootstrap_overseer, save_account
from src.shared.errors import JobError

NOW = datetime(2026, 12, 2, 12, 0)  # naive local, like the bus
RECENT = NOW - timedelta(days=2)
OLD = NOW - timedelta(days=60)


def _utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _bus_text() -> str:
    def hdr(dt: datetime, agent: str, rest: str) -> str:
        return f"### {dt:%Y-%m-%d %H:%M} · {agent} · {rest}"

    return "\n".join([
        "# AGENT_BUS", "",
        hdr(OLD, "alpha", "NOTE old housekeeping"), "old body", "",
        hdr(RECENT, "alpha", "CLAIM GPU slot 0"), "`_agent_alpha_trial` sweep on lane 7", "",
        hdr(RECENT + timedelta(hours=2), "alpha", "RELEASE GPU slot 0"), "done", "",
        hdr(RECENT + timedelta(hours=3), "beta", "CLAIM lane 9 work on `control/src/x.py`"), "",
        hdr(RECENT + timedelta(hours=4), "beta", "RESULT lane 9 work on `control/src/x.py`"), "",
        hdr(RECENT + timedelta(hours=5), "gamma", "NOTE agent/gamma-lane3 merged"), "",
        f"### [{NOW:%Y-%m-%d}] delta — NOTE date-only header from today", "",
    ]) + "\n"


def test_insights_reads_jsonl_and_closes_gpu_claim_by_reply(roots, monkeypatch):
    from src.dashboard import bus as agent_bus

    log = roots["bus"].with_name("events.jsonl")
    monkeypatch.setenv("ROGUE_PLAY_BUS_LOG", str(log))
    api = agent_bus._bus_log()
    claim = api.make_event(
        sender="alpha", ev_type="claim", title="GPU work", now=RECENT,
        refs={"gpu_slot": [0], "files": ["control/src/example.py"], "branch": "agent/example"},
    )
    api.append_event(log, claim)
    api.append_event(log, api.make_event(
        sender="alpha", ev_type="result", title="Ready for review", now=RECENT + timedelta(hours=1),
        refs={"gpu_slot": [0]},
    ))
    release_time = RECENT + timedelta(hours=2)
    api.append_event(log, api.make_event(
        sender="alpha", ev_type="release", reply_to=claim["id"], now=release_time,
    ))

    posts, available = viz_data.load_posts()
    assert available and len(posts) == 3
    assert viz_data.gpu_intervals(posts, NOW) == ([(0, RECENT, release_time)], {0})
    network = viz_data.build("network", {"range": ["1w"]}, now=NOW)
    assert network["source"] == ".agent/bus/events.jsonl"
    assert {"lane:agent/example", "path:control/src/example.py"} <= {
        node["id"] for node in network["nodes"]
    }


def _task(ident: str, created: datetime, steps: list[tuple[str, datetime]]) -> dict:
    history = [{"status": s, "at": _utc(t)} for s, t in steps]
    return {"id": ident, "title": "t", "description": "d", "created_by": "alpha", "created_at": _utc(created),
            "status": steps[-1][0], "history": history, "items": [], "read_at": None}


def _score(composite: float, per_image: list[tuple[str, float]]) -> dict:
    return {"composite_score": composite, "dino_style_cos": composite + 0.1, "dino_cos": composite - 0.1,
            "siglip_cos": composite, "dino_style_mmd2": 1 - composite, "cel_low_zdist": 2 - composite,
            "per_image": [{"file": f, "dino_style_cos": v, "dino_cos": v - 0.2, "siglip_cos": v - 0.1}
                          for f, v in per_image]}


def _write_json(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def _set_mtime(path: Path, dt: datetime) -> None:
    ts = dt.timestamp()
    os.utime(path, (ts, ts))


@pytest.fixture()
def roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """Point every source at ``tmp_path/<name>`` (nothing created yet)."""
    paths = {
        "data": tmp_path / "data", "bus": tmp_path / "bus" / "AGENT_BUS.md", "hpo": tmp_path / "hpo",
        "runs": tmp_path / "runs", "playtests": tmp_path / "playtests", "repo": tmp_path / "repo",
    }
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(paths["data"]))
    monkeypatch.setenv("ROGUE_PLAY_BUS", str(paths["bus"]))
    monkeypatch.setenv("ROGUE_PLAY_HPO_DIR", str(paths["hpo"]))
    monkeypatch.setenv("ROGUE_PLAY_RESEARCH_RUNS", str(paths["runs"]))
    monkeypatch.setenv("ROGUE_PLAY_PLAYTESTS_DIR", str(paths["playtests"]))
    monkeypatch.setenv("ROGUE_PLAY_LAUNCHER_LOG", str(paths["data"] / "dashboard" / "launcher.jsonl"))
    monkeypatch.setattr(viz_data.sources, "repo_root", lambda: paths["repo"])
    viz_data._BUS_CACHE.clear()
    return paths


@pytest.fixture()
def populated(roots: dict[str, Path]) -> dict[str, Path]:
    # Task board: one recent task done, one old rejected then reopened, one recent still pending.
    _write_json(roots["data"] / "dashboard" / "tasks.json", {"tasks": [
        _task("a" * 32, RECENT, [("pending", RECENT), ("in_progress", RECENT + timedelta(hours=1)),
                                 ("done", RECENT + timedelta(hours=2))]),
        _task("b" * 32, OLD, [("pending", OLD), ("rejected", OLD + timedelta(days=1)), ("pending", RECENT)]),
        _task("c" * 32, RECENT, [("pending", RECENT)]),
    ]})
    roots["bus"].parent.mkdir(parents=True)
    roots["bus"].write_text(_bus_text(), encoding="utf-8")
    # HPO: one recent study, one old one.
    for name, when, n in (("study_recent", RECENT, 5), ("study_old", OLD, 3)):
        _write_json(roots["hpo"] / name / "study.json", {
            "schema": "rp-hpo-study@1", "strategy": "random", "evaluator": "synthetic", "n_trials": n,
            "n_failed": 1, "best": {"index": 0, "objective": 0.5}, "pareto": [0], "trials": []})
        _set_mtime(roots["hpo"] / name / "study.json", when)
    # Research runs: base (old), child (recent) with per-image scores, other (recent).
    runs = roots["runs"]
    _write_json(runs / "_agent_alpha_base" / "score_dev_t1.json", _score(0.5, [("shot_a_s101.png", 0.4)]))
    _write_json(runs / "_agent_alpha_child" / "score_dev_t1.json",
                _score(0.7, [("shot_a_s101.png", 0.8), ("shot_a_s202.png", 0.6), ("shot_b_s101.png", 0.9)]))
    _write_json(runs / "_agent_alpha_child" / "summary.json", {"base": "_agent_alpha_base"})
    _write_json(runs / "_agent_alpha_other" / "score_dev_t1.json", _score(0.6, [("shot_a_s101.png", 0.5)]))
    _set_mtime(runs / "_agent_alpha_base", OLD)
    _set_mtime(runs / "_agent_alpha_child", RECENT)
    _set_mtime(runs / "_agent_alpha_other", RECENT - timedelta(hours=1))
    # Playtests: two sessions (one old).
    for ident, when, fun in (("1" * 32, RECENT, 8), ("2" * 32, OLD, 3)):
        _write_json(roots["playtests"] / ident / "session.json", {
            "id": ident, "created_at": _utc(when), "status": "final",
            "scores": {"fun": fun, "clarity": 7, "difficulty": None, "pacing": 4, "appeal": None, "would_replay": None}})
    # Workbench transition log: one run done recently.
    log = fsm.TransitionLog(roots["data"] / "workbench" / "transitions.jsonl")
    m = fsm.WORKBENCH_RUN_MACHINE
    log.append(fsm.TransitionRecord(m.name, "r1", None, "queued", RECENT.timestamp()))
    log.append(fsm.TransitionRecord(m.name, "r1", "queued", "running", RECENT.timestamp()))
    log.append(fsm.TransitionRecord(m.name, "r1", "running", "done", RECENT.timestamp()))
    # Asset register.
    reg = roots["repo"] / "game" / "art" / "ai-register.csv"
    reg.parent.mkdir(parents=True)
    reg.write_text(
        "file,model,version,licence,licence_url,seed,prompt_file,date,use,notes\n"
        f"game/art/concepts/mob-1/a.png,Gen A,1,unknown,,1,,{RECENT:%Y-%m-%d},concept,\n"
        f"game/art/concepts/mob-1/b.png,Gen A,1,unknown,,2,,{OLD:%Y-%m-%d},concept,\n"
        f"game/art/ui/icon.png,none,,project-owned (hand-authored),,,,{RECENT:%Y-%m-%d},ui,\n",
        encoding="utf-8")
    return roots


def _build(name: str, now: datetime = NOW, **query: str) -> dict:
    data = viz_data.build(name, {k: [v] for k, v in query.items()}, now=now)
    json.dumps(data, allow_nan=False)  # strict JSON
    assert {"name", "range", "source", "empty", "note"} <= set(data)
    assert data["name"] == name and isinstance(data["note"], str) and isinstance(data["empty"], bool)
    return data


ROUTES = [("summary", {}), ("flows", {"kind": "tasks"}), ("flows", {"kind": "assets"}), ("network", {}),
          ("machines", {}), ("activity", {"kind": "bus"}), ("activity", {"kind": "gpu"}),
          ("activity", {"kind": "tasks"}), ("scores", {}), ("diverging", {"kind": "playtests"}),
          ("diverging", {"kind": "bench"}), ("radar", {}), ("bubbles", {"kind": "hpo"}),
          ("bubbles", {"kind": "assets"})]


# ------------------------------------------------------------------ routing


def test_routes_are_claimed_for_get_only() -> None:
    for name in viz_data.NAMES:
        assert routes.claims("GET", f"/research/viz/{name}") is True
        assert routes.claims("POST", f"/research/viz/{name}") is False
    assert routes.claims("GET", "/research/viz/other") is False
    assert routes.claims("GET", "/research/viz/summary/x") is False


def test_handle_dispatches(populated) -> None:
    status, payload, ctype = routes.handle("GET", "/research/viz/radar", {"range": ["all"]}, None, b"", None)
    assert (status, ctype) == (200, "application/json; charset=utf-8")
    assert payload["name"] == "radar"


def test_bad_range_kind_metric_are_400(roots) -> None:
    for name, query in (("summary", {"range": ["2w"]}), ("flows", {"kind": ["people"]}),
                        ("activity", {"kind": ["x"]}), ("scores", {"metric": ["nope"]})):
        with pytest.raises(JobError) as err:
            viz_data.build(name, query, now=NOW)
        assert err.value.status == 400
    with pytest.raises(JobError) as err:
        viz_data.build("nope", {}, now=NOW)
    assert err.value.status == 404


# ------------------------------------------------------------------ empty sources


def test_every_route_empty_and_honest_without_sources(roots) -> None:
    for name, query in ROUTES:
        data = _build(name, **query)
        if name == "machines":
            # The tables exist even with no data; every count is zero.
            assert data["machines"] and all(not any(m["counts"].values()) for m in data["machines"])
            continue
        assert data["empty"] is True, (name, query)
        assert data["note"], (name, query)
    assert "no HPO studies under temp/hpo yet" in _build("bubbles", kind="hpo")["note"]
    assert _build("summary")["kpis"] == []
    # Nothing was created while reading.
    for key in ("data", "bus", "hpo", "runs", "playtests", "repo"):
        assert not roots[key].exists(), key


# ------------------------------------------------------------------ payloads


def test_summary_kpis_and_deltas(populated) -> None:
    data = _build("summary", range="1w")
    kpis = {k["id"]: k for k in data["kpis"]}
    assert set(kpis) == {"open_tasks", "bus_posts", "gpu_claimed", "hpo_trials", "bench_runs", "playtest_sessions"}
    for k in kpis.values():
        assert {"id", "label", "value", "unit", "delta", "caption", "spark"} <= set(k)
        assert len(k["spark"]) == 7
    assert kpis["open_tasks"]["value"] == 2  # b reopened + c pending
    assert kpis["open_tasks"]["delta"] == 2  # none open a week ago (b was rejected)
    assert kpis["bus_posts"]["value"] == 6 and kpis["bus_posts"]["delta"] == 6  # today's date-only post counts
    assert kpis["hpo_trials"]["value"] == 5
    assert kpis["bench_runs"]["value"] == 2
    assert kpis["playtest_sessions"]["value"] == 1
    assert 0 < kpis["gpu_claimed"]["value"] < 100 and kpis["gpu_claimed"]["unit"] == "%"
    everything = _build("summary", range="all")
    assert {k["id"]: k["delta"] for k in everything["kpis"]}["bus_posts"] is None
    assert {k["id"]: k["value"] for k in everything["kpis"]}["bus_posts"] == 7


def test_flows_tasks_is_a_dag_and_range_filtered(populated) -> None:
    data = _build("flows", kind="tasks")
    cols = {n["id"]: n["column"] for n in data["nodes"]}
    assert all(cols[link["source"]] < cols[link["target"]] for link in data["links"])
    assert ("0:created", "1:pending") in {(link["source"], link["target"]) for link in data["links"]}
    reopened = [link for link in data["links"] if link["target"] == "3:pending"]
    assert reopened and reopened[0]["value"] == 1
    week = _build("flows", kind="tasks", range="1w")
    assert sum(link["value"] for link in week["links"]) < sum(link["value"] for link in data["links"])
    assert not any(link["target"] == "2:rejected" for link in week["links"])


def test_flows_assets(populated) -> None:
    data = _build("flows", kind="assets")
    labels = {n["label"] for n in data["nodes"]}
    assert {"generator", "hand-made", "Gen A", "concepts", "ui", "licence unknown (not shippable)"} <= labels
    assert "tier" in data["note"]
    week = _build("flows", kind="assets", range="1w")
    first = [link for link in week["links"] if link["source"] == "src:generator"]
    assert first[0]["value"] == 1


def test_network(populated) -> None:
    data = _build("network")
    ids = {n["id"]: n["kind"] for n in data["nodes"]}
    assert ids["agent:alpha"] == "agent" and ids["lane:lane 9"] == "lane"
    assert ids["path:control/src/x.py"] == "path" and ids["lane:agent/gamma-lane3"] == "lane"
    kinds = {(e["source"], e["target"], e["kind"]) for e in data["edges"]}
    assert ("agent:beta", "path:control/src/x.py", "claim") in kinds
    assert ("agent:beta", "path:control/src/x.py", "release") in kinds
    assert all(e["weight"] > 0 for e in data["edges"])


def test_machines_introspected(populated) -> None:
    data = _build("machines", range="1w")
    machines = {m["id"]: m for m in data["machines"]}
    assert {"workbench_run", "research_run", "task_board"} <= set(machines)
    wb = machines["workbench_run"]
    assert wb["initial"] == "queued" and "done" in wb["terminal"]
    assert {"from": "queued", "event": "running", "to": "running"} in wb["transitions"]
    assert wb["counts"]["done"] == 1
    board = machines["task_board"]
    assert board["counts"]["pending"] == 1 and board["counts"]["done"] == 1  # task b was created 60 days ago


def test_activity(populated) -> None:
    bus = _build("activity", kind="bus", range="1w")
    assert len(bus["days"]) == 8 and bus["max"] >= 1
    assert all(0 <= c[0] < len(bus["days"]) and 0 <= c[1] < 24 for c in bus["cells"])
    # The date-only post from today has no real hour: it is counted in the note, never drawn
    # (bus_parse would place it at 23:59 / now and fake a busy hour).
    assert sum(c[2] for c in bus["cells"]) == 5
    assert [len(bus["days"]) - 1, NOW.hour, 1] not in bus["cells"]
    assert "1 date-only posts in range have no hour" in bus["note"] and bus["unit"] == "posts"
    gpu = _build("activity", kind="gpu", range="1w")
    assert sum(c[2] for c in gpu["cells"]) == pytest.approx(120.0)  # slot 0 held two hours
    assert gpu["unit"] == "slot-min"
    tasks_heat = _build("activity", kind="tasks", range="all")
    assert len(tasks_heat["days"]) <= viz_data.MAX_DAYS and tasks_heat["cells"]


def test_scores(populated) -> None:
    data = _build("scores")
    assert data["run"] == "_agent_alpha_child" and data["metric"] == "dino_style_cos"
    assert data["shots"] == ["shot_a", "shot_b"] and data["seeds"] == [101, 202]
    assert {"shot": "shot_a", "seed": 202, "value": 0.6, "run": "_agent_alpha_child"} in data["cells"]
    other = _build("scores", run="_agent_alpha_base", metric="dino_cos")
    assert other["run"] == "_agent_alpha_base" and other["cells"][0]["value"] == pytest.approx(0.2)
    with pytest.raises(JobError):
        viz_data.build("scores", {"run": ["../etc"]}, now=NOW)


def test_diverging(populated) -> None:
    play = _build("diverging", kind="playtests", range="1w")
    rows = {s["label"]: s for s in play["series"]}
    assert rows["fun"] == {"label": "fun", "up": 1, "down": 0}
    assert rows["pacing"]["down"] == 1
    both = {s["label"]: s for s in _build("diverging", kind="playtests")["series"]}
    assert both["fun"]["down"] == 1 and both["fun"]["up"] == 1
    bench = _build("diverging", kind="bench")
    assert bench["series"] == [{"label": "_agent_alpha_child", "up": 0.2, "down": 0.0, "delta": 0.2,
                                "base": "_agent_alpha_base"}]


def test_radar(populated) -> None:
    data = _build("radar")
    assert "composite_score" in data["axes"] and len(data["axes"]) >= 3
    assert all(0 <= v <= 1 for s in data["series"] for v in s["values"])
    assert data["series"][0]["id"] == "_agent_alpha_child"  # best composite first
    i = data["axes"].index("cel_low_zdist")
    assert "cel_low_zdist" in data["inverted"] and data["series"][0]["values"][i] == 1.0  # lowest zdist = best
    week = _build("radar", range="1w")
    assert {s["id"] for s in week["series"]} == {"_agent_alpha_child", "_agent_alpha_other"}


def test_bubbles(populated) -> None:
    hpo = _build("bubbles", kind="hpo", range="1w")
    assert [i["id"] for i in hpo["items"]] == ["study_recent"] and hpo["items"][0]["value"] == 5
    assert _build("bubbles", kind="hpo")["items"][1]["value"] == 3
    assets = _build("bubbles", kind="assets")
    top = assets["items"][0]
    assert (top["group"], top["label"], top["value"], top["extra"]["licence_unknown"]) == ("concepts", "Gen A", 2, 2)


# ------------------------------------------------------------------ no writes


def _snapshot(root: Path) -> dict[str, tuple[int, int]]:
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            p = Path(dirpath) / name
            st = p.lstat()
            out[str(p)] = (st.st_mtime_ns, st.st_size)
    return out


def test_no_builder_writes(populated, tmp_path: Path) -> None:
    before = _snapshot(tmp_path)
    for rng in viz_data.RANGES:
        for name, query in ROUTES:
            _build(name, range=rng, **query)
    assert _snapshot(tmp_path) == before


def test_symlinked_run_is_not_followed(populated, tmp_path: Path) -> None:
    outside = tmp_path / "outside" / "_agent_zeta_evil"
    _write_json(outside / "score_dev_t1.json", _score(0.99, [("shot_z_s101.png", 0.99)]))
    (populated["runs"] / "_agent_zeta_evil").symlink_to(outside, target_is_directory=True)
    assert "_agent_zeta_evil" not in {s["id"] for s in _build("radar")["series"]}
    assert "_agent_zeta_evil" not in _build("scores")["runs"]
    evil_study = tmp_path / "outside" / "evil_study"
    _write_json(evil_study / "study.json", {"schema": "rp-hpo-study@1", "strategy": "random", "n_trials": 99})
    (populated["hpo"] / "evil_study").symlink_to(evil_study, target_is_directory=True)
    (populated["hpo"] / "linked_file").mkdir()
    (populated["hpo"] / "linked_file" / "study.json").symlink_to(evil_study / "study.json")
    ids = {i["id"] for i in _build("bubbles", kind="hpo")["items"]}
    assert ids == {"study_recent", "study_old"}


# ------------------------------------------------------------------ auth over a real server


def _get(server, path: str, token: str | None) -> tuple[int, dict]:
    host, port = server.server_address[:2]
    conn = http.client.HTTPConnection(host, port, timeout=30)
    try:
        conn.request("GET", path, headers={"Authorization": "Bearer " + token} if token else {})
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read() or b"{}")
    finally:
        conn.close()


def test_bearer_auth_over_loopback(populated, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_HOT", str(populated["data"] / "hot"))
    overseer = bootstrap_overseer("boss")
    partner = save_account("pal", "partner")["token"]
    server = serve("127.0.0.1", 0)
    try:
        for name, query in ROUTES:
            qs = "&".join(f"{k}={v}" for k, v in {**query, "range": "all"}.items())
            path = f"/research/viz/{name}?{qs}"
            assert _get(server, path, None)[0] == 401, path
            status, body = _get(server, path, overseer)
            assert status == 200 and body["name"] == name, (path, body)
        assert _get(server, "/research/viz/summary?range=bogus", overseer)[0] == 400
        # Overseer-only, like /bus/claims, /playtests and /research/bench/: the routes
        # aggregate agent names, file paths, playtest scores and bench runs.
        for name, query in ROUTES:
            qs = "&".join(f"{k}={v}" for k, v in {**query, "range": "all"}.items())
            assert _get(server, f"/research/viz/{name}?{qs}", partner)[0] == 403, name
    finally:
        server.shutdown()
        server.server_close()
