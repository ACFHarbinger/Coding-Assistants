"""Bench Lab routes under ``/research/bench/`` (dispatched from ``dashboard/api.py``).

Launching a benchmark uses the existing ``POST /research/runs`` with ``"kind":
"benchmark"`` (same queue, GPU slots and cancel as ``exp.py`` jobs). Writes under
``/research/`` are overseer-only (``artlab/server.py``).
"""

from __future__ import annotations

import re

from src.dashboard import bench_annotations, bench_launch, bench_runs

JSON = "application/json; charset=utf-8"
_RUN = re.compile(r"^/research/bench/runs/([A-Za-z0-9_][A-Za-z0-9_.-]{0,127})(?:/(image|image_info|annotations))?$")


def _q(query: dict[str, list[str]], key: str) -> str:
    return (query.get(key) or [""])[0]


def claims(method: str, path: str) -> bool:
    if path == "/research/bench/configs":
        return method == "GET"
    run = _RUN.fullmatch(path)
    if run:
        return method == "GET" or (method == "PUT" and run.group(2) == "annotations")
    return False


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None):
    if method == "GET" and path == "/research/bench/configs":
        return 200, bench_launch.list_configs(), JSON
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
    return None
