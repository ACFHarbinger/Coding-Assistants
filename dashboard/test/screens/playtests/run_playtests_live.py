#!/usr/bin/env python3
"""Run playtests_live_driver against a real loopback control server on a temp data dir.

Everything lives under one temp directory (ROGUE_PLAY_DATA, ROGUE_PLAY_PLAYTESTS_DIR, telemetry
dir): the real ~/RoguePlay-Data and port 8877 are never touched. Seeds one session with notes,
scores and the telemetry fixture, plus a second one so Compare has two groups.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "control"))
sys.path.insert(0, str(ROOT / "control" / "test"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="pt_live_"))
    shots = Path(args.shots) if args.shots else tmp / "shots"
    for key, sub in (("ROGUE_PLAY_DATA", "data"), ("ROGUE_PLAY_HOT", "hot"),
                     ("ROGUE_PLAY_PLAYTESTS_DIR", "pt"), ("ROGUE_PLAY_TELEMETRY_DIR", "tele")):
        os.environ[key] = str(tmp / sub)
    for key in ("CA_HOME", "CA_DASHBOARD_TOKEN", "CA_CONTROL_URL"):
        os.environ.pop(key, None)  # the CA data root is then $ROGUE_PLAY_DATA/ca, for both sides
    (tmp / "tele").mkdir()
    sys.path.insert(0, str(ROOT / "dashboard" / "test" / "support"))
    from control_gate import import_or_skip
    try:  # imported after the environment above: control reads its paths at import time
        serve = import_or_skip("src.server", ROOT / "control").serve
        bootstrap_overseer = import_or_skip("src.server.accounts", ROOT / "control").bootstrap_overseer
    except SystemExit:
        shutil.rmtree(tmp, ignore_errors=True)  # a skip leaves no temp directory behind
        raise

    token = bootstrap_overseer("boss")
    server = serve("127.0.0.1", 0)
    host, port = server.server_address[:2]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(method, path, body=None, raw=None, headers=None):
        conn = http.client.HTTPConnection(host, port, timeout=30)
        h = {"Authorization": "Bearer " + token, **(headers or {})}
        data = raw
        if body is not None:
            data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        conn.request(method, path, body=data, headers=h)
        resp = conn.getresponse()
        out = resp.read()
        conn.close()
        if resp.status >= 300:
            raise SystemExit(f"seed {method} {path} -> {resp.status} {out[:200]!r}")
        return json.loads(out)

    notes = "# Live notes\n\nFelt **tight**."
    try:
        a = call("POST", "/playtests/sessions", {
            "tester": "t1", "prototype": "PA", "build": {"commit": "aaa111", "version": "1"}, "notes": notes,
            "scores": {"fun": 8, "clarity": 6, "pacing": 7}})
        call("POST", "/playtests/sessions", {
            "tester": "t2", "prototype": "PA", "build": {"commit": "bbb222", "version": "2"},
            "scores": {"fun": 5, "clarity": 7}})
        fixture = (ROOT / "control" / "test" / "fixtures" / "playtests" / "telemetry_sample.jsonl").read_bytes()
        call("POST", f"/playtests/sessions/{a['id']}/telemetry", raw=fixture,
             headers={"Content-Type": "application/octet-stream", "X-File-Name": "telemetry_sample.jsonl"})
        env = dict(os.environ, ROGUE_PLAY_DASHBOARD_TOKEN=token, QT_QPA_PLATFORM="offscreen")
        proc = subprocess.run([args.bin, f"http://{host}:{port}", a["id"], str(shots), notes],
                              env=env, timeout=90, check=False)
        print(f"screenshots in {shots}")
        return proc.returncode
    finally:
        server.shutdown()
        server.server_close()
        if not args.shots:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
