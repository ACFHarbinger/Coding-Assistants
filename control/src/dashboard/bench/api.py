"""Bench Lab: what the ``/research/bench/`` routes read from a request.

Launching a benchmark uses the existing ``POST /research/runs`` with ``"kind":
"benchmark"`` (same queue, GPU slots and cancel as ``exp.py`` jobs).

Workbench-launched runs (``source: "workbench"``, name ``wb-<id>``) appear in
``/research/bench/analytics``, ``/importance``, ``/training`` and ``/index``. Their
``dry_run: true`` placeholders are hidden unless the query has ``include_dry_runs=1``.
"""

from __future__ import annotations

from src.dashboard.bench import analytics as bench_analytics
from src.dashboard.bench import annotations as bench_annotations
from src.dashboard.bench import run_index
from src.dashboard.bench import runs as bench_runs
from src.dashboard.bench import training as bench_training
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.review.blind import bt as blind_bt
from src.shared.request import Request


def analytics(r: Request):
    return bench_analytics.analytics(workbench_bridge.want_dry(r.query))


def importance(r: Request):
    return bench_analytics.parameter_importance(
        metric=r.q("metric") or "composite_score",
        score_key=r.q("score"),
        kind=r.q("kind") or "all",
        include_dry_runs=workbench_bridge.want_dry(r.query),
    )


def compare(r: Request):
    return bench_analytics.compare_runs(r.q("a"), r.q("b"), score_key=r.q("score"))


def embedding(r: Request):
    runs = [name for name in r.q("runs").split(",") if name]
    dims = int(r.q("dims") or 3) if (r.q("dims") or "3").isdigit() else 0
    return bench_analytics.embedding(runs, dims)


def trainings(r: Request):
    return bench_training.list_training(workbench_bridge.want_dry(r.query))


def image(r: Request):
    return bench_runs.image_bytes(r.args[0], r.q("kind") or "gen", file=r.q("file"),
                                  shot=r.q("shot"))


def image_info(r: Request):
    return bench_runs.image_info(r.args[0], r.q("kind") or "gen", file=r.q("file"),
                                 shot=r.q("shot"))


def save_annotations(r: Request):
    return bench_annotations.save(r.args[0], r.body)


def index(r: Request):
    dry = workbench_bridge.want_dry(r.query)
    return {"summary": run_index.summary(dry),
            "runs": run_index.list_runs(include_dry_runs=dry)["runs"]}


def next_pair(r: Request):
    pack = r.q("pack")
    board = blind_bt.pack_leaderboard(pack)
    stats = {"items": {row["item"]: {"rating": row["rating"],
                                     "var": ((row["ci95"][1] - row["ci95"][0]) / 3.92) ** 2,
                                     "votes": row["wins"] + row["losses"]}
                       for row in board["leaderboard"]}}
    return {"pack": pack, "next_pair": blind_bt.next_pair(stats)}
