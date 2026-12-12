#!/usr/bin/env python3
"""Open one dashboard screen against a throwaway control server, with and without accounts.

``screen_token_test`` runs twice, each time against its own server on a spare loopback port
and its own temporary data root: once with no accounts store (no token may be sent) and
once with a bootstrapped overseer (every request must carry the token). The server records
every response. A 401 fails the test, and so does a route the screen should have called but
did not. All media and records are generated here; the real data root, the real art folders
and port 8877 are never used.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

NOTE = (
    "# Token check\n\n"
    "```ask\n"
    '{"id": "q_ok", "type": "yesno", "prompt": "Does this load?", "required": true}\n'
    "```\n"
)

# screen -> (navigation uri, routes the server must see). A route is (method, regex on the
# request path, fewest successful (2xx) answers). With 0 the route only has to be called:
# the throwaway server has nothing to answer it with.
SCREENS: dict[str, tuple[str, list[tuple[str, str, int]]]] = {
    "review": ("#/review?library=concepts", [
        ("GET", r"/media/list\?root=concepts", 1),
        # the opened still; the grid thumbnails have their own check below
        ("GET", r"/media/file\?root=concepts", 1),
        ("GET", r"/media/meta\?", 1),
        ("GET", r"/media/info\?", 1),
        ("POST", r"/media/seen$", 1),
        ("POST", r"/media/verdict$", 1),
    ]),
    "drafts": ("drafts", [
        ("GET", r"/drafts$", 1),
        ("POST", r"/drafts$", 1),
        ("POST", r"/drafts/\w+/assist$", 1),
        ("POST", r"/drafts/\w+/accept$", 1),
    ]),
    "presets": ("presets", [("GET", r"/presets$", 1), ("GET", r"/bible$", 1)]),
    "provenance": ("provenance", [("GET", r"/provenance\?", 1)]),
    "search": ("search", [
        ("GET", r"/session$", 0),
        ("POST", r"/pipeline/query/preview$", 0),
        ("POST", r"/catalog/search$", 0),
    ]),
    "training": ("training", [
        ("GET", r"/training$", 1),
        ("GET", r"/training/networks$", 1),
        ("GET", r"/browse", 0),
        ("GET", r"/workbench/runs", 1),
    ]),
    "tasks": ("tasks", [
        ("GET", r"/tasks$", 1),
        ("PUT", r"/tasks/[\w-]+/answers$", 1),
        ("POST", r"/tasks/read$", 1),
    ]),
    "overview": ("overview", [("GET", r"/overview$", 1)]),
    "jobs": ("jobs", [
        ("GET", r"/jobs$", 1),
        ("GET", r"/jobs/\w+/image", 1),
        ("POST", r"/jobs$", 1),
        ("GET", r"/workbench/runs", 1),
    ]),
    "library": ("library", [("GET", r"/catalog$", 1), ("GET", r"/ledger$", 1)]),
    "curate": ("curate", [
        ("GET", r"/sets$", 1),
        ("GET", r"/sets/[\w-]+$", 1),
        ("POST", r"/sets/[\w-]+/image$", 1),
    ]),
    "dataset": ("dataset", [("GET", r"/dataset/stats|/catalog/stats|/stats", 0)]),
    "gallery": ("#/gallery?dir=demo", [("GET", r"/gallery", 2)]),
    "inspect": ("#/inspect?a=concepts:still_a.png&b=concepts:still_b.png", [
        ("GET", r"/media/file\?root=concepts", 2),
    ]),
    "media": ("#/media?root=concepts", [("GET", r"/media/list\?root=concepts", 1)]),
    "studio": ("studio", [("GET", r"/studio/boards", 1), ("GET", r"/workflows$", 1)]),
    "stitch": ("stitch", [("GET", r"/jobs/pipeline", 1)]),
    "stitch-workspace": ("#/stitch-workspace?path=/nonexistent/token-check.png", [
        ("GET", r"/stitch/workspace\?", 0),
    ]),
    "research": ("research", [("GET", r"/research/", 1)]),
}


# libmpv's own fetch, expected from the review test when the player is built (--player).
PLAYER_ROUTE = ("GET", r"/media/file\?root=concepts&path=still_a\.png&player=1$", 1)


def seed(base: Path, port: int, call) -> dict[str, str]:
    """Records the screens need, created through the server before any account exists."""
    from src.dashboard.sandbox import make_gradient_png

    png = make_gradient_png(96, 64, (30, 60, 120), (220, 150, 90), (240, 230, 210))
    (base / "concepts" / "still_a.png").write_bytes(png)
    (base / "concepts" / "still_b.png").write_bytes(png)
    # Listed as a clip by its name; the review screen only has to hand it to the player.
    (base / "concepts" / "clip_c.webm").write_bytes(png)
    (base / "packs" / "demo").mkdir()
    (base / "packs" / "demo" / "pack_a.png").write_bytes(png)
    upload = base / "upload.png"
    upload.write_bytes(png)

    workflow = call("GET", "/workflows")["workflows"][0]
    job = call("POST", "/jobs", {"workflow": workflow, "prompt": "gradient", "seed": 1,
                                 "asset_id": "token.job"})
    call("POST", f"/jobs/{job['id']}/image", raw=png, headers={"Content-Type": "image/png"})
    call("POST", "/sets", {"name": "Token Set"})
    call("POST", "/drafts", {"title": "Token draft", "workflow": workflow,
                             "asset_id": "token.draft", "prompt": "gradient", "seed": 2})
    task = call("POST", "/tasks", {"title": "Token task", "description": "check",
                                   "where": "Tasks", "created_by": "test", "markdown": NOTE})
    return {"task": task["id"], "png": str(upload)}


def run_mode(binary: str, screen: str, with_accounts: bool, player: bool) -> int:
    base = Path(tempfile.mkdtemp(prefix="screen_token_"))
    for key, sub in (
        ("ROGUE_PLAY_DATA", "data"), ("ROGUE_PLAY_HOT", "hot"), ("ROGUE_PLAY_PACKS", "packs"),
        ("ROGUE_PLAY_MEDIA_CLIPS", "clips"), ("ROGUE_PLAY_MEDIA_CONCEPTS", "concepts"),
        ("ROGUE_PLAY_MEDIA_UI", "ui"), ("ROGUE_PLAY_MEDIA_MODELS", "models"),
        ("ROGUE_PLAY_MEDIA_ART_MODELS", "art_models"), ("ROGUE_PLAY_MEDIA_OUTFITS", "outfits"),
        ("HOME", "home"), ("XDG_CONFIG_HOME", "config"), ("XDG_CACHE_HOME", "cache"),
        ("XDG_DATA_HOME", "share"),
    ):
        (base / sub).mkdir()
        os.environ[key] = str(base / sub)
    os.environ["ROGUE_PLAY_AGENT_BUS"] = str(base / "bus.md")
    os.environ["ROGUE_PLAY_BUS"] = str(base / "bus.md")
    (base / "repo").mkdir()  # the dashboard's repo root: no local art, so media goes over HTTP
    os.environ.pop("ROGUE_PLAY_DASHBOARD_TOKEN", None)
    os.environ.pop("ROGUE_PLAY_CONTROL_URL", None)
    # The CA data root is then $ROGUE_PLAY_DATA/ca for the control server and the dashboard alike.
    for key in ("CA_HOME", "CA_DASHBOARD_TOKEN", "CA_CONTROL_URL"):
        os.environ.pop(key, None)

    sys.path.insert(0, str(REPO / "dashboard" / "test" / "support"))
    from control_gate import import_or_skip, skip_unless_rogue_play_host
    try:  # imported after the environment above: control reads its paths at import time
        serve = import_or_skip("src.server", REPO / "control").serve
        bootstrap_overseer = import_or_skip("src.server.accounts", REPO / "control").bootstrap_overseer
        skip_unless_rogue_play_host(REPO / "control")
    except SystemExit:
        shutil.rmtree(base, ignore_errors=True)  # a skip leaves no temp directory behind
        raise

    server = serve("127.0.0.1", 0)
    host, port = server.server_address[:2]
    seen: list[tuple[str, str, int, str, str]] = []
    token = ""

    def log_request(handler, code="-", size="-"):
        seen.append((handler.command, handler.path, int(code),
                     handler.headers.get("Content-Type") or "",
                     handler.headers.get("Authorization") or ""))

    def call(method, path, body=None, raw=None, headers=None):
        conn = http.client.HTTPConnection(host, port, timeout=30)
        sent = dict(headers or {})
        data = raw
        if body is not None:
            data, sent["Content-Type"] = json.dumps(body).encode(), "application/json"
        conn.request(method, path, body=data, headers=sent)
        resp = conn.getresponse()
        out = resp.read()
        conn.close()
        if resp.status >= 300:
            raise SystemExit(f"seed {method} {path} -> {resp.status} {out[:200]!r}")
        return json.loads(out)

    try:
        assert port != 8877
        seeded = seed(base, port, call)
        if with_accounts:
            token = bootstrap_overseer("boss")
        server.RequestHandlerClass.log_request = log_request
        uri, routes = SCREENS[screen]
        if player and screen == "review":
            routes = [*routes, PLAYER_ROUTE]
        # The dashboard decodes thumbnails straight from the media roots it can see. Hiding
        # them sends the thumbnail worker over HTTP, which is one of the paths under test.
        env = {k: v for k, v in os.environ.items() if not k.startswith("ROGUE_PLAY_MEDIA_")}
        env.update(QT_QPA_PLATFORM="offscreen", CUDA_VISIBLE_DEVICES="")
        proc = subprocess.run(
            [binary, "--screen", screen, "--port", str(port), "--data-root", str(base / "data"),
             "--repo-root", str(base / "repo"), "--nav", uri, "--task", seeded["task"],
             "--png", seeded["png"]],
            env=env, timeout=90, check=False)
        problems = [] if proc.returncode == 0 else [f"driver exited {proc.returncode}"]
    finally:
        server.shutdown()
        server.server_close()
        shutil.rmtree(base, ignore_errors=True)

    refused = sorted({f"{m} {p}" for m, p, code, _, _ in seen if code == 401})
    problems += [f"401 on {r}" for r in refused]
    expected = f"Bearer {token}" if with_accounts else ""
    wrong = sorted({f"{m} {p}" for m, p, _, _, auth in seen if auth != expected})
    problems += [f"wrong Authorization header on {r}" for r in wrong]
    for method, pattern, fewest in routes:
        hits = [code for m, p, code, _, _ in seen if m == method and re.match(pattern, p)]
        good = sum(1 for code in hits if 200 <= code < 300)
        if not hits or good < fewest:
            problems.append(f"{method} {pattern}: wanted {max(fewest, 1)}, answers {hits}")
    if screen == "review":
        # Only the thumbnail worker fetches files before any item is opened (the driver
        # waits for it); opening one is what asks for /media/info.
        paths = [p for _, p, _, _, _ in seen]
        opened = next((i for i, p in enumerate(paths) if p.startswith("/media/info?")), len(paths))
        thumbs = {p for _, p, code, _, _ in seen[:opened]
                  if p.startswith("/media/file?root=concepts") and code == 200}
        if len(thumbs) < 2:
            problems.append(f"thumbnail worker fetched {len(thumbs)} of 2 grid images")
    if screen == "curate":
        kinds = {kind for m, p, _, kind, _ in seen if m == "POST" and p.endswith("/image")}
        if kinds != {"image/png"}:
            problems.append(f"curate upload content type was {sorted(kinds)}")

    mode = "with accounts" if with_accounts else "without accounts"
    for line in problems:
        print(f"FAIL [{screen}, {mode}] {line}", flush=True)
    if not problems:
        print(f"OK [{screen}, {mode}] {len(seen)} requests, no 401", flush=True)
    return 1 if problems else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bin", required=True, help="the screen_token_test binary")
    parser.add_argument("--screen", required=True, choices=sorted(SCREENS))
    parser.add_argument("--mode", choices=("open", "accounts"), help="run one mode only")
    parser.add_argument("--player", action="store_true", help="the clip player is built")
    args = parser.parse_args()
    binary = str(Path(args.bin).resolve())
    if args.mode:
        return run_mode(binary, args.screen, args.mode == "accounts", args.player)
    extra = ["--player"] if args.player else []
    # A fresh process per mode: the control modules keep state from their environment.
    codes = [subprocess.run([sys.executable, __file__, "--bin", binary, "--screen", args.screen,
                             "--mode", mode, *extra], check=False).returncode
             for mode in ("open", "accounts")]
    if codes and all(code == 77 for code in codes):
        return 77  # both modes skipped (control/ not importable); ctest shows it as skipped
    return 1 if any(codes) else 0


if __name__ == "__main__":
    raise SystemExit(main())
