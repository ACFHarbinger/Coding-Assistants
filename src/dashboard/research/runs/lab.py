"""Journal index, lineage, ComfyUI queue and GPU lock state.

Part of :mod:`src.dashboard.research.runs` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import fcntl
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from common.paths import repo_root

from src.shared.errors import JobError

# --------------------------------------------------------------------- lineage + leaderboard

def _seeds(config: dict | None) -> list[int] | None:
    if not isinstance(config, dict) or not isinstance(config.get("workflow_defaults"), dict):
        return None
    seeds = config["workflow_defaults"].get("seeds")
    if not isinstance(seeds, list) or not all(isinstance(x, int) and not isinstance(x, bool) for x in seeds):
        return None
    return list(seeds)


def _cited_run(cell: str | None) -> str | None:
    """Run folder a journal Run cell names (a bare name or a path ending in it)."""
    if not isinstance(cell, str):
        return None
    name = cell.strip().rstrip("/").rsplit("/", 1)[-1]
    return name if _RUN_NAME.fullmatch(name or "-") and name not in _RESERVED else None


def journal_index(journals: list[dict] | None = None) -> dict:
    """Journal rows keyed by the run they cite, plus each journal's ID -> run map.

    Returns ``{"by_run": {run: {journal, id, verdict, verdict_text, base}},
    "id_runs": {journal: {row id: run}}}``. Sessions are newest first, so the first
    row that cites a run (the newest) wins. A journal that fails to load is skipped.
    """
    from src.dashboard.research import journals as research_journals

    if journals is None:
        journals = []
        try:
            listed = research_journals.list_journals()["journals"]
        except (JobError, OSError, KeyError):
            listed = []
        for summary in listed:
            try:
                journals.append(research_journals.get_journal(summary["id"]))
            except (JobError, OSError, KeyError):
                continue
    by_run: dict = {}
    id_runs: dict = {}
    for journal in journals:
        jid = journal.get("id") or ""
        ids = id_runs.setdefault(jid, {})
        for session in journal.get("sessions") or []:
            for row in session.get("rows") or []:
                run = _cited_run(row.get("run"))
                if not run:
                    continue
                ids.setdefault(row.get("id") or "", run)
                by_run.setdefault(run, {"journal": jid, "id": row.get("id"), "verdict": row.get("verdict"),
                                        "verdict_text": row.get("verdict_text"), "base": row.get("base")})
    return {"by_run": by_run, "id_runs": id_runs}


def _split_node(pair: dict | None) -> dict | None:
    if not isinstance(pair, dict) or not isinstance(pair.get("value"), (int, float)):
        return None
    has_delta = isinstance(pair.get("delta"), (int, float))
    return {"value": pair["value"], "delta": pair["delta"] if has_delta else None,
            "delta_from": "summary" if has_delta else None}


def lineage(journals: list[dict] | None = None) -> dict:
    """Runs as a forest by base, for the lineage view and the leaderboard.

    A node's parent is its recorded base (summary.json, change.txt ``BASE=`` or the
    config) when that run exists. Otherwise, when a journal row cites the run, its Base
    cell is resolved through the same journal's row IDs to the run that row cites. No
    parent (or a cycle) makes the node a root. DEV/EVAL deltas come from summary.json,
    or are computed against the parent's score when the summary has none.
    """
    listed = list_runs()
    index = journal_index(journals)
    runs = listed["runs"]
    names = {r["name"] for r in runs}
    nodes: dict[str, dict] = {}
    for r in runs:
        seeds = _seeds(_config(run_dir(r["name"])))
        cite = index["by_run"].get(r["name"]) or {}
        ids = index["id_runs"].get(cite.get("journal", ""), {})
        parent, via = None, None
        if r["base"] in names and r["base"] != r["name"]:
            parent, via = r["base"], "run"
        else:
            for label in (cite.get("base"), r["base"]):
                target = ids.get(label) if label else None
                if target in names and target != r["name"]:
                    parent, via = target, "journal"
                    break
        nodes[r["name"]] = {
            "name": r["name"], "agent": r["agent"], "change": r["change"], "shots": r["shots"],
            "base": r["base"], "base_label": r["base"] or cite.get("base"),
            "parent": parent, "parent_via": via, "mtime": r["mtime"],
            "dev": _split_node(r["dev"]), "eval": _split_node(r["eval"]),
            "seeds": seeds, "standard_seeds": None if seeds is None else tuple(seeds) == STANDARD_SEEDS,
            "verdict": cite.get("verdict"), "verdict_text": cite.get("verdict_text"),
            "journal": cite.get("journal"), "row_id": cite.get("id"),
            "sig": r["sig"], "sig_splits": r["sig_splits"], "slot": r["slot"],
            "slot_warning": r["slot_warning"], "base_rebased": r["base_rebased"],
        }
    # Break cycles: walk up from each node; a revisit drops the edge that closes the loop.
    for name in sorted(nodes):
        seen = {name}
        cur = nodes[name]
        while cur["parent"] is not None:
            if cur["parent"] in seen:
                cur["parent"], cur["parent_via"] = None, None
                break
            seen.add(cur["parent"])
            cur = nodes[cur["parent"]]
    # Fill missing deltas from the parent's score.
    for node in nodes.values():
        parent = nodes.get(node["parent"]) if node["parent"] else None
        for split in ("dev", "eval"):
            mine = node[split]
            theirs = parent[split] if parent else None
            if mine and mine["delta"] is None and theirs:
                mine["delta"] = round(mine["value"] - theirs["value"], 4)
                mine["delta_from"] = "parent"
    ordered = [nodes[r["name"]] for r in runs]
    edges = [{"from": n["parent"], "to": n["name"], "via": n["parent_via"]} for n in ordered if n["parent"]]
    roots = [n["name"] for n in ordered if not n["parent"]]
    return {"root": listed["root"], "nodes": ordered, "edges": edges, "roots": roots}


# --------------------------------------------------------------------- queue watcher

def comfy_queue(timeout: float = 2.0) -> dict:
    """Compact summary of ComfyUI's own ``/queue`` (read-only). 503 when it does not answer."""
    try:
        with urllib.request.urlopen(f"{comfy_url()}/queue", timeout=timeout) as resp:
            data = json.loads(resp.read(4 * 1024 * 1024).decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, UnicodeError) as exc:
        raise JobError(f"ComfyUI is not answering at {comfy_url()}/queue ({type(exc).__name__})", 503) from exc
    if not isinstance(data, dict):
        raise JobError("ComfyUI /queue reply is not an object", 502)

    def items(key: str, state: str) -> list[dict]:
        out = []
        entries = data.get(key)
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, list) or len(entry) < 2:
                continue
            number, prompt_id = entry[0], entry[1]
            graph = entry[2] if len(entry) > 2 and isinstance(entry[2], dict) else {}
            ok = isinstance(number, (int, float)) and not isinstance(number, bool)
            out.append({"state": state, "number": number if ok else None,
                        "prompt_id": str(prompt_id)[:64], "nodes": len(graph)})
        return out

    running = items("queue_running", "running")
    pending = sorted(items("queue_pending", "pending"), key=lambda i: (i["number"] is None, i["number"] or 0))
    return {"running": len(running), "pending": len(pending), "items": (running + pending)[:25]}


def _lock_state(path: Path) -> str:
    """``held`` when someone holds an exclusive flock on ``path``, else ``free``."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0))
    except FileNotFoundError:
        return "free"
    except OSError as exc:
        raise JobError(f"cannot read the GPU lock: {exc.strerror}", 500) from exc
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "held"
        fcntl.flock(fd, fcntl.LOCK_UN)
        return "free"
    finally:
        os.close(fd)


def gpu_lock_state() -> dict:
    """Lock state of every GPU slot: ``{"lock", "slots": [{"index", "url", "cuda", "lock"}]}``.

    ``lock`` is the first slot's state (``gpu.lock``; what older clients read); each entry of
    ``slots`` is ``held`` or ``free`` for that slot's own lock file."""
    try:
        pool = pool_slots()
    except ValueError as exc:
        raise JobError(f"bad GPU pool: {exc}", 500) from exc
    slots = [dict(_slot_view(slot), lock=_lock_state(slot["lock"])) for slot in pool]
    return {"lock": _lock_state(gpu_lock_path()), "slots": slots}


# --------------------------------------------------------------------- launcher

_LAB_PATHS = None


def lab_paths():
    """The style lab's ``lab_paths`` module (stdlib only), loaded from the harness by path:
    the GPU slot pool, its lock files and ``acquire_slot`` are defined there once."""
    global _LAB_PATHS
    if _LAB_PATHS is None:
        import importlib.util

        path = repo_root() / "harness" / "src" / "style_lab" / "lab_paths.py"
        spec = importlib.util.spec_from_file_location("_style_lab_paths", path)
        if spec is None or spec.loader is None:
            raise JobError("the style lab's lab_paths.py is missing", 500)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _LAB_PATHS = module
    return _LAB_PATHS


def pool_slots() -> list[dict]:
    """The GPU slot pool (``lab_paths.gpu_slots``): one ComfyUI and lock file per slot."""
    return lab_paths().gpu_slots()


def comfy_up(timeout: float = 3.0, url: str | None = None) -> bool:
    try:
        with urllib.request.urlopen(f"{url or comfy_url()}/system_stats", timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def comfy_interrupt(slot: dict, timeout: float = 3.0) -> None:
    """``POST <slot url>/interrupt``: stop the prompt that ComfyUI is running now."""
    req = urllib.request.Request(f"{slot['url']}/interrupt", data=b"{}",
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp.read()


def default_command(job: dict) -> list[str]:
    if job["request"].get("kind") == "benchmark":  # Bench Lab: pipeline.benchmark run/score/sheet
        from src.dashboard.bench import launch as bench_launch
        return bench_launch.command(job)
    cmd = [style_python(), str(repo_root() / "harness" / "src" / "style_lab" / "exp.py"),
           job["request"]["name"], job["request"]["shots"], job["request"]["edit"]]
    # Optional exp.py flags the launch form can tick (both default to off).
    if job["request"].get("rebase"):
        cmd.append("--rebase")
    if job["request"].get("extra"):
        cmd.append("--extra")
    return cmd


# Sibling imports come last so the modules can import each other in any order.
from .paths import (
    _RESERVED,
    _RUN_NAME,
    STANDARD_SEEDS,
    _config,
    comfy_url,
    gpu_lock_path,
    run_dir,
    style_python,
)
from .run_launcher import _slot_view
from .runs import list_runs
