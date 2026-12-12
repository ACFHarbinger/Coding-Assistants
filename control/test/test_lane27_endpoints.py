"""Lane 27 telemetry sources: read-only ``/research/gpu-usage``, ``/research/datasets``, ``/bus/feed``."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from rp_host import needs_host, package

pytest = package("pytest")
from src.dashboard import bus as agent_bus
from src.dashboard.research import dataset_stats, gpu_usage
from src.server import routes
from src.shared.errors import JobError

BUS = """# AGENT_BUS

### 2026-12-02 08:00 · rogueplay · CLAIM GPU slot 0
`_agent_x` run.
— Rogue Play Cross

### 2026-12-02 08:05 · claude · CLAIM: Lane 6 bus tooling
— Claude Cross
"""


class _FakeSlots:
    """Stand-in for ``harness/src/style_lab/gpu_slot.py`` with no subprocesses."""

    def __init__(self) -> None:
        self.calls = 0

    def status(self) -> list[dict]:
        self.calls += 1
        return [
            {
                "slot": 0,
                "name": "local",
                "url": "http://127.0.0.1:8188",
                "cuda": "0",
                "remote": False,
                "host": None,
                "gpu_use": 42.5,
                "lock": "held",
                "holder": {"holder": "claude", "pid": 123, "started": "2026-12-02T08:00:00",
                           "purpose": "render"},
            },
            {"slot": 1, "url": "http://127.0.0.1:8189", "cuda": "1", "remote": False,
             "gpu_use": None, "lock": "free", "holder": None},
            {"slot": 2, "url": "http://gpu.example:8188", "remote": True, "host": "gpu.example",
             "gpu_use": None, "lock": "free", "holder": None},
        ]


def test_routes_are_get_only() -> None:
    assert routes.claims("GET", "/research/gpu-usage") is True
    assert routes.claims("GET", "/research/datasets") is True
    assert routes.claims("GET", "/bus/feed") is True
    for method, path in (("POST", "/research/gpu-usage"), ("PUT", "/research/datasets"),
                         ("POST", "/research/gpu-usage/x"), ("GET", "/research/gpu-usage/x"),
                         ("POST", "/bus/feed"), ("GET", "/bus/feed/x")):
        assert routes.claims(method, path) is False, (method, path)


@needs_host("harness/src/style_lab/gpu_slot.py")
def test_handle_serves_gpu_usage(monkeypatch: pytest.MonkeyPatch) -> None:
    status, payload, ctype = routes.handle("GET", "/research/gpu-usage", {}, None, b"", None)
    assert status == 200 and ctype.startswith("application/json")
    assert isinstance(payload.get("slots"), list)  # real helper or [] on a machine without ComfyUI


def test_gpu_usage_report_shape_and_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeSlots()
    gpu_usage._cache.update(at=0.0, payload=None)
    payload = gpu_usage.report(module=fake, now=datetime(2026, 12, 2, 14, 30))
    assert payload["generated_at"].startswith("2026-12-02T14:30")
    assert [row["slot"] for row in payload["slots"]] == [0, 1, 2]
    held, free, remote = payload["slots"]
    assert held["lock"] == "held" and held["gpu_use"] == 42.5
    assert held["holder"]["purpose"] == "render"
    assert free["lock"] == "free" and free["gpu_use"] is None
    assert remote["remote"] is True and remote["gpu_use"] is None
    assert fake.calls == 1
    # injectable module is never cached
    gpu_usage.report(module=fake, now=datetime(2026, 12, 2, 14, 30))
    assert fake.calls == 2


def test_gpu_usage_helper_errors_are_job_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    class Broken:
        def status(self):
            raise RuntimeError("nvidia-smi vanished")

    with pytest.raises(JobError):
        gpu_usage.report(module=Broken())


def test_dataset_stats_reads_e8_manifests(tmp_path: Path) -> None:
    root = tmp_path / "data"
    out = root / "sandbox" / "e8_smoke"
    out.mkdir(parents=True)
    (out / "e8_manifest.json").write_text(
        json.dumps({"schema": "rp-e8-manifest@1", "created_at": "2026-12-02T10:00:00+00:00",
                    "rows": [{"path": "a.png"}, {"path": "b.png"}]}), encoding="utf-8")
    (out / "e8_counts.json").write_text(
        json.dumps({"schema": "rp-e8-counts@1", "counts": {"total": 4, "pass": 2, "review": 1,
                                                           "excluded": 1}}), encoding="utf-8")
    (out / "e8_review.json").write_text(json.dumps({"rows": [{"path": "c.png"}]}), encoding="utf-8")
    payload = dataset_stats.report(root=root, now=datetime(2026, 12, 2, 14, 30))
    assert payload["root"] == "data"
    assert len(payload["datasets"]) == 1
    row = payload["datasets"][0]
    assert row["name"] == "e8_smoke" and row["path"] == "sandbox/e8_smoke"
    assert (row["total"], row["pass"], row["review"], row["excluded"]) == (4, 2, 1, 1)
    assert row["manifest_rows"] == 2
    assert str(root) not in json.dumps(payload)  # relative paths only


def test_dataset_stats_without_root_is_empty(tmp_path: Path) -> None:
    payload = dataset_stats.report(root=tmp_path / "missing")
    assert payload["datasets"] == []


@pytest.fixture()
def bus_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "AGENT_BUS.md"
    path.write_text(BUS, encoding="utf-8")
    monkeypatch.setenv("ROGUE_PLAY_BUS", str(path))
    return path


def test_bus_feed_events_and_claims(bus_file: Path) -> None:
    before = bus_file.read_bytes()
    payload = agent_bus.feed(limit=1)
    assert payload["bus_path_name"] == "AGENT_BUS.md"
    assert [event["agent"] for event in payload["events"]] == ["claude"]
    assert payload["events"][0]["kind"] == "CLAIM"
    full = agent_bus.feed()
    assert [event["kind"] for event in full["events"]] == ["CLAIM", "CLAIM"]
    assert [event["agent"] for event in full["events"]] == ["rogueplay", "claude"]
    assert [claim["agent"] for claim in full["open_claims"]] == ["rogueplay", "claude"]
    assert bus_file.read_bytes() == before  # read-only


def test_bus_feed_limit_validation(bus_file: Path) -> None:
    with pytest.raises(JobError):
        agent_bus.feed(limit="not-a-number")
    assert len(agent_bus.feed(limit=0)["events"]) == 1  # clamped to >= 1
    assert len(agent_bus.feed(limit=999)["events"]) == 2  # clamped to the posts that exist


def test_dataset_route_handle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROGUE_PLAY_DATA", str(tmp_path))
    status, payload, ctype = routes.handle("GET", "/research/datasets", {}, None, b"", None)
    assert status == 200 and ctype.startswith("application/json")
    assert payload["datasets"] == []
