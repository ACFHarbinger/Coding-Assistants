"""Bench Lab routes under ``/research/bench/`` (dispatched from ``dashboard/api.py``).

Launching a benchmark uses the existing ``POST /research/runs`` with ``"kind":
"benchmark"`` (same queue, GPU slots and cancel as ``exp.py`` jobs). Writes under
``/research/`` are overseer-only (``server/handler.py``).
"""

from __future__ import annotations

import re

from src.dashboard.bench import analytics as bench_analytics
from src.dashboard.bench import annotations as bench_annotations
from src.dashboard.bench import launch as bench_launch
from src.dashboard.bench import lora_norms as bench_lora_norms
from src.dashboard.bench import run_index
from src.dashboard.bench import runs as bench_runs
from src.dashboard.bench import training as bench_training
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.review.blind import bt as blind_bt

JSON = "application/json; charset=utf-8"
_TRAIN = re.compile(r"^/research/bench/training/([A-Za-z0-9_][A-Za-z0-9_.-]{0,127})$")
_TRAIN_NORMS = re.compile(r"^/research/bench/training/([A-Za-z0-9_][A-Za-z0-9_.-]{0,127})/norms$")
_RUN = re.compile(r"^/research/bench/runs/([A-Za-z0-9_][A-Za-z0-9_.-]{0,127})(?:/(image|image_info|annotations))?$")
_INDEX_RUN = re.compile(r"^/research/bench/index/([A-Za-z0-9_][A-Za-z0-9_.-]{0,127})$")


def _q(query: dict[str, list[str]], key: str) -> str:
    return (query.get(key) or [""])[0]


def claims(method: str, path: str) -> bool:
    if path == "/research/bench/index/rebuild":
        return method == "POST"  # overseer-only write, like other /research/ writes
    if path in {"/research/bench/configs", "/research/bench/analytics", "/research/bench/importance",
                "/research/bench/compare", "/research/bench/embedding",
                "/research/bench/training", "/research/bench/index",
                "/research/bench/blind/leaderboard", "/research/bench/blind/verdicts",
                "/research/bench/blind/next-pair"} or _TRAIN.fullmatch(path) or _TRAIN_NORMS.fullmatch(path) \
            or _INDEX_RUN.fullmatch(path):
        return method == "GET"
    run = _RUN.fullmatch(path)
    if run:
        return method == "GET" or (method == "PUT" and run.group(2) == "annotations")
    return False


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None):
    """Route a Bench Lab request.

    Workbench-launched runs (``source: "workbench"``, name ``wb-<id>``) appear in
    ``/research/bench/analytics``, ``/importance``, ``/training`` and ``/index``. Their
    ``dry_run: true`` placeholders are hidden unless the query has ``include_dry_runs=1``.
    """
    if method == "GET" and path == "/research/bench/configs":
        return 200, bench_launch.list_configs(), JSON
    if method == "GET" and path == "/research/bench/analytics":
        return 200, bench_analytics.analytics(workbench_bridge.want_dry(query)), JSON
    if method == "GET" and path == "/research/bench/importance":
        return 200, bench_analytics.parameter_importance(
            metric=_q(query, "metric") or "composite_score",
            score_key=_q(query, "score"),
            kind=_q(query, "kind") or "all",
            include_dry_runs=workbench_bridge.want_dry(query),
        ), JSON
    if method == "GET" and path == "/research/bench/compare":
        return 200, bench_analytics.compare_runs(
            _q(query, "a"), _q(query, "b"), score_key=_q(query, "score")
        ), JSON
    if method == "GET" and path == "/research/bench/embedding":
        runs = [r for r in _q(query, "runs").split(",") if r]
        dims = int(_q(query, "dims") or 3) if (_q(query, "dims") or "3").isdigit() else 0
        return 200, bench_analytics.embedding(runs, dims), JSON
    if method == "GET" and path == "/research/bench/training":
        return 200, bench_training.list_training(workbench_bridge.want_dry(query)), JSON
    train = _TRAIN.fullmatch(path)
    if method == "GET" and train:
        return 200, bench_training.get_training(train.group(1)), JSON
    norms = _TRAIN_NORMS.fullmatch(path)
    if method == "GET" and norms:  # LoRA layer norms / stable rank per saved epoch (read-only)
        return 200, bench_lora_norms.get_norms(norms.group(1)), JSON
    run = _RUN.fullmatch(path)
    if run:
        name, action = run.groups()
        if method == "GET" and action is None:
            return 200, bench_runs.compare(name), JSON
        if method == "GET" and action == "image":
            data, ctype = bench_runs.image_bytes(name, _q(query, "kind") or "gen", file=_q(query, "file"),
                                                 shot=_q(query, "shot"))
            return 200, data, ctype
        if method == "GET" and action == "image_info":
            return 200, bench_runs.image_info(name, _q(query, "kind") or "gen", file=_q(query, "file"),
                                              shot=_q(query, "shot")), JSON
        if method == "GET" and action == "annotations":
            return 200, bench_annotations.load(name), JSON
        if method == "PUT" and action == "annotations":
            return 200, bench_annotations.save(name, body or {}), JSON
    if path == "/research/bench/index" and method == "GET":
        dry = workbench_bridge.want_dry(query)
        return 200, {"summary": run_index.summary(dry), "runs": run_index.list_runs(include_dry_runs=dry)["runs"]}, JSON
    if path == "/research/bench/index/rebuild" and method == "POST":
        return 200, run_index.rebuild(), JSON
    index_run = _INDEX_RUN.fullmatch(path)
    if index_run and method == "GET":
        return 200, run_index.run_detail(index_run.group(1)), JSON
    if path == "/research/bench/blind/leaderboard" and method == "GET":
        return 200, blind_bt.pack_leaderboard(_q(query, "pack")), JSON
    if path == "/research/bench/blind/verdicts" and method == "GET":
        return 200, blind_bt.verdict_summary(), JSON
    if path == "/research/bench/blind/next-pair" and method == "GET":
        pack = _q(query, "pack")
        board = blind_bt.pack_leaderboard(pack)
        stats = {"items": {row["item"]: {"rating": row["rating"],
                                         "var": ((row["ci95"][1] - row["ci95"][0]) / 3.92) ** 2,
                                         "votes": row["wins"] + row["losses"]} for row in board["leaderboard"]}}
        return 200, {"pack": pack, "next_pair": blind_bt.next_pair(stats)}, JSON
    return None
