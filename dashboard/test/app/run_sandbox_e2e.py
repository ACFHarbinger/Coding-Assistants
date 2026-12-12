#!/usr/bin/env python3
"""Automated offscreen end-to-end test driver for native dashboard sandbox flows (#257).

Starts an isolated throwaway sandbox under ``/tmp/sandbox_e2e_<pid>/sandbox``
on a spare loopback port (never touching real ``~/RoguePlay-Data/``,
``~/RoguePlay-Data/sandbox/``, or port ``8877``), seeds all sandbox entities
through ``control/src/dashboard/sandbox/``, runs ``dashboard_sandbox_e2e``
(``QT_QPA_PLATFORM=offscreen`` by default; ``--real-window`` for live Wayland
verification with external screenshots), asserts server-side truth directly on
the control HTTP APIs afterwards, and guarantees server termination & cleanup.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _load_sandbox_module():
    root = _repo_root()
    sys.path.insert(0, str(root / "dashboard" / "test" / "support"))
    from control_gate import import_or_skip, skip_unless_rogue_play_host

    # control/ imports the repository's `common` package, so the repo root is on the path too.
    import_or_skip("src.server", root / "control")  # the server the test starts must import too
    module = import_or_skip("src.dashboard.sandbox", root / "control")
    skip_unless_rogue_play_host(root / "control")  # the sandbox seeds Rogue Play's workflows
    return module


def _assert(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(f"CONTROL API ASSERT FAILED: {msg}")
    print(f"CONTROL API OK: {msg}", flush=True)


def _assert_server_truth(
    sb: Any,
    base_url: str,
    manifest: dict[str, Any],
    *,
    sandbox_root: Path,
    port: int,
    manual_sandbox_before: tuple[bool, float | None],
) -> None:
    # 0. Isolation guards
    _assert(port != 8877, f"spare port {port} != 8877")
    _assert(
        sandbox_root.resolve() != sb.real_data_root().resolve(),
        "sandbox root is not real ~/RoguePlay-Data",
    )
    manual_dir = sb.default_sandbox_root()
    manual_after = (manual_dir.exists(), manual_dir.stat().st_mtime if manual_dir.exists() else None)
    _assert(
        manual_after == manual_sandbox_before,
        "manual ~/RoguePlay-Data/sandbox was not touched by automated test",
    )

    # 1. Blind: e2e-bot submitted + pack revealed
    _, blind_info = sb._http(base_url, "GET", "/blind/sandbox-demo")
    reviewers = blind_info.get("reviewers") or []
    submitted_e2e = [
        r for r in reviewers
        if (isinstance(r, dict) and r.get("name") == "e2e-bot" and r.get("submitted") is True)
        or r == "e2e-bot"
    ]
    _assert(len(submitted_e2e) >= 1, f"Blind reviewers contains submitted e2e-bot ({reviewers})")
    _assert(blind_info.get("revealed") is True, "Blind pack sandbox-demo is revealed")

    # 2. Editor crop + Job Queue new job
    _, jobs_resp = sb._http(base_url, "GET", "/jobs")
    jobs = jobs_resp.get("jobs") or []
    _assert(len(jobs) == 4, f"GET /jobs has 4 jobs (3 seeded + 1 queued), got {len(jobs)}")
    cropped = [
        j for j in jobs
        if len(j.get("edits") or []) >= 1 and j.get("width") == 128 and j.get("height") == 128
    ]
    _assert(len(cropped) >= 1, "Editor crop persisted (len(edits) >= 1, 128x128)")
    queued = [j for j in jobs if j.get("asset_id") == "e2e.queue.01"]
    _assert(len(queued) == 1, "Job Queue created e2e.queue.01")

    # 3. Curate caption
    _, set_resp = sb._http(base_url, "GET", "/sets/sandbox-set")
    images = set_resp.get("images") or []
    captioned = [im for im in images if im.get("caption") == "e2e verified sunset study"]
    _assert(len(captioned) >= 1, "Curate caption persisted on sandbox-set")

    # 4. Economy entry
    _, econ_resp = sb._http(base_url, "GET", "/economy")
    entries = econ_resp.get("entries") or []
    _assert(len(entries) == 3, f"GET /economy has 3 entries (2 seeded + 1 added), got {len(entries)}")
    added = [
        e for e in entries
        if e.get("sku") == "base"
        and e.get("kind") == "sale"
        and int(e.get("units") or 0) == 2
        and int(e.get("price_cents") or 0) == 1950
        and e.get("note") == "e2e sandbox sale"
    ]
    _assert(len(added) == 1, "Economy entry (base/sale x2 @ $19.50) persisted")

    # 5. Tasks ask-note answer & status transition
    ask_task_id = (manifest.get("tasks") or [""])[0]
    _, tasks_resp = sb._http(base_url, "GET", "/tasks")
    tasks = tasks_resp.get("tasks") or []
    matched_task = next((t for t in tasks if t.get("id") == ask_task_id), None)
    _assert(matched_task is not None, f"Seeded ask task {ask_task_id} present in GET /tasks")
    assert matched_task is not None
    _assert(
        matched_task.get("status") == "done",
        f"Tasks ask note transitioned to done (got {matched_task.get('status')})",
    )
    answers = matched_task.get("answers") or {}
    _assert(bool(answers.get("submitted_at")), "Tasks ask note has submitted_at timestamp")
    _assert(
        (answers.get("values") or {}).get("q_ok") == "yes",
        f"Tasks ask note recorded q_ok=yes (got {answers.get('values')})",
    )

    # 6. Stitch Workspace seeded ASP run & sidecars
    stitch_out = (manifest.get("stitch_run") or {}).get("output_path") or ""
    _assert(bool(stitch_out), "Seeded stitch output path recorded in manifest")
    qpath = urllib.parse.quote(stitch_out, safe="")
    _, ws_resp = sb._http(base_url, "GET", f"/stitch/workspace?path={qpath}")
    poses = ws_resp.get("poses") or {}
    pose_rows = poses.get("poses") or poses.get("frames") or []
    _assert(
        bool(poses) and len(pose_rows) >= 2,
        f"Stitch Workspace ASP poses sidecar readable via GET /stitch/workspace ({len(pose_rows)} poses)",
    )
    _assert(bool(ws_resp.get("match_graph")), "Stitch Workspace match_graph sidecar present")
    _assert(bool(ws_resp.get("adjustments")), "Stitch Workspace adjustments sidecar present")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run offscreen E2E test over sandbox flows (#257).")
    parser.add_argument(
        "--bin",
        dest="binary",
        default=str(_repo_root() / "dashboard" / "build" / "debug" / "dashboard_sandbox_e2e"),
        help="Path to compiled dashboard_sandbox_e2e binary.",
    )
    parser.add_argument(
        "--real-window",
        action="store_true",
        help="Run with the live desktop QPA platform instead of QT_QPA_PLATFORM=offscreen.",
    )
    parser.add_argument(
        "--screenshots-dir",
        default="",
        help="Optional directory outside the repository to save screenshots (e.g. ~/RoguePlay-Data/screenshots/gemini-2).",
    )
    args = parser.parse_args(argv)

    repo = _repo_root()
    binary = Path(args.binary).resolve()
    if not binary.is_file():
        print(f"dashboard_sandbox_e2e binary not found: {binary}", file=sys.stderr)
        return 2

    shots_dir = ""
    if args.screenshots_dir:
        resolved_shots = Path(args.screenshots_dir).expanduser().resolve()
        if repo.resolve() in resolved_shots.parents or resolved_shots == repo.resolve():
            print(
                f"REFUSED: --screenshots-dir must live outside the repository (AGENTS.md §4): {resolved_shots}",
                file=sys.stderr,
            )
            return 2
        resolved_shots.mkdir(parents=True, exist_ok=True)
        shots_dir = str(resolved_shots)

    sb = _load_sandbox_module()
    manual_dir = sb.default_sandbox_root()
    manual_before = (manual_dir.exists(), manual_dir.stat().st_mtime if manual_dir.exists() else None)

    tmp_parent = Path(tempfile.mkdtemp(prefix="rp_sandbox_e2e_"))
    sandbox_root = sb.validate_sandbox_root(tmp_parent / "sandbox")
    sandbox_root.mkdir(parents=True, exist_ok=True)
    packs_dir = sandbox_root / "packs"
    sb.seed_blind_pack(packs_dir, "sandbox-demo")

    port = sb.find_spare_port(start=18900, end=18980)
    assert port != 8877
    base_url = f"http://127.0.0.1:{port}"

    srv_env = {k: v for k, v in os.environ.items()
               if k not in ("CA_HOME", "CA_DASHBOARD_TOKEN", "CA_CONTROL_URL")}
    ctrl_pp = str(repo / "control")
    existing_pp = srv_env.get("PYTHONPATH", "")
    srv_env["PYTHONPATH"] = f"{ctrl_pp}:{repo}:{existing_pp}" if existing_pp else f"{ctrl_pp}:{repo}"
    srv_env["ROGUE_PLAY_DATA"] = str(sandbox_root)
    srv_env["ROGUE_PLAY_PACKS"] = str(packs_dir)
    srv_env["ROGUE_PLAY_PIPELINE_PYTHON"] = sb.detect_pipeline_python()
    srv_env["ROGUE_PLAY_CONTROL_URL"] = base_url

    server = subprocess.Popen(
        [sys.executable, "-m", "src.main", "serve", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(repo),
        env=srv_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        sb.wait_for_health(base_url, timeout_s=15.0)
        manifest = sb.seed_sandbox_via_api(base_url, sandbox_root)

        stitch_out = (manifest.get("stitch_run") or {}).get("output_path") or ""
        ask_task_id = (manifest.get("tasks") or [""])[0]

        gui_env = {k: v for k, v in os.environ.items()
                   if k not in ("CA_HOME", "CA_DASHBOARD_TOKEN", "CA_CONTROL_URL")}
        gui_env["ROGUE_PLAY_DATA"] = str(sandbox_root)
        gui_env["ROGUE_PLAY_PACKS"] = str(packs_dir)
        gui_env["ROGUE_PLAY_CONTROL_URL"] = base_url
        if not args.real_window:
            gui_env["QT_QPA_PLATFORM"] = "offscreen"

        cmd = [
            str(binary),
            "--port",
            str(port),
            "--data-root",
            str(sandbox_root),
            "--repo-root",
            str(repo),
            "--stitch-output",
            stitch_out,
            "--ask-task-id",
            ask_task_id,
        ]
        if shots_dir:
            cmd.extend(["--screenshots-dir", shots_dir])

        proc = subprocess.run(cmd, env=gui_env, check=False)
        if proc.returncode != 0:
            print(f"dashboard_sandbox_e2e exited with code {proc.returncode}", file=sys.stderr)
            return proc.returncode

        _assert_server_truth(
            sb,
            base_url,
            manifest,
            sandbox_root=sandbox_root,
            port=port,
            manual_sandbox_before=manual_before,
        )
        print("dashboard_sandbox_e2e: PASS", flush=True)
        return 0
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=3.0)
        shutil.rmtree(tmp_parent, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
