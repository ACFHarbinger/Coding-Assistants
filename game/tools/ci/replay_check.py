#!/usr/bin/env python3
"""Compare three recorded P-A E1 greedy replays to the published md5 (#37).

Does not build rp_sim. Writes replay-check-<hostname>.json in the current
directory. Exits non-zero when a run differs from the recorded hash or from
the other runs.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

RECORDED_HASH = "5a9ea2ce3293360fe3ee8bda066d009f"
MAIN_RP_SIM = Path(
    "/home/pkhunter/Repositories/Repo/Project-Rogue-Play/game/build/rp_sim"
)
GODOT = Path("/home/pkhunter/Downloads/Apps/Godot_v4.7.2-stable_linux.x86_64")
REPO_ROOT = Path(__file__).resolve().parents[3]


def find_rp_sim() -> Path | None:
    local = REPO_ROOT / "game/build/rp_sim"
    if local.is_file() and os.access(local, os.X_OK):
        return local
    if MAIN_RP_SIM.is_file() and os.access(MAIN_RP_SIM, os.X_OK):
        return MAIN_RP_SIM
    return None


def read_godot_version() -> str:
    if not GODOT.is_file() or not os.access(GODOT, os.X_OK):
        return "unknown"
    try:
        proc = subprocess.run(
            [str(GODOT), "--version"],
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    text = proc.stdout.strip()
    if not text and proc.returncode == 0:
        text = proc.stderr.strip()
    if proc.returncode != 0 or not text:
        return "unknown"
    return text


def read_compiler_version(binary: Path) -> str:
    readelf = shutil.which("readelf")
    if readelf is None:
        return "unknown"
    try:
        proc = subprocess.run(
            [readelf, "-p", ".comment", str(binary)],
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
    except OSError:
        return "unknown"
    if proc.returncode != 0:
        return "unknown"
    found: list[str] = []
    for line in proc.stdout.splitlines():
        bracket = line.find("]")
        if "[" not in line or bracket < 0:
            continue
        text = line[bracket + 1 :].strip()
        if text and text not in found:
            found.append(text)
    if not found:
        return "unknown"
    return "; ".join(found)


def command_prefix() -> list[str]:
    cmd: list[str] = []
    taskset = shutil.which("taskset")
    if taskset:
        cmd.extend([taskset, "-c", "0"])
    nice = shutil.which("nice")
    if nice:
        cmd.extend([nice, "-n", "19"])
    return cmd


def run_cell(cmd: list[str]) -> tuple[int, str, str]:
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None
    assert proc.stderr is not None
    digest = hashlib.md5()
    while True:
        chunk = proc.stdout.read(1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
    err = proc.stderr.read().decode("utf-8", errors="replace")
    return proc.wait(), digest.hexdigest(), err


def os_string() -> str:
    info = os.uname()
    return f"{info.sysname} {info.release} {info.machine}"


def write_report(hostname: str, payload: dict[str, object]) -> None:
    safe = hostname.replace("/", "_").replace("\x00", "") or "unknown"
    path = Path.cwd() / f"replay-check-{safe}.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    hostname = socket.gethostname() or "unknown"
    cards = REPO_ROOT / "game/data/cards/p_a"
    deck = REPO_ROOT / "game/data/decks/p_a_full.json"
    encounter = REPO_ROOT / "game/data/encounters/p_a/e1_sparring_partner.json"
    rp_sim = find_rp_sim()
    if rp_sim is None:
        print("Error: rp_sim binary not found or not executable", file=sys.stderr)
        return 1
    missing = [path for path in (cards, deck, encounter) if not path.exists()]
    if missing:
        for path in missing:
            print(f"Error: missing {path}", file=sys.stderr)
        return 1

    cmd = command_prefix() + [
        str(rp_sim),
        "--seed",
        "1",
        "--games",
        "10000",
        "--policy",
        "greedy",
        "--cards",
        str(cards),
        "--deck",
        str(deck),
        "--encounter",
        str(encounter),
    ]
    hashes: list[str] = []
    failed_run = False
    for index in range(1, 4):
        code, digest, err = run_cell(cmd)
        hashes.append(digest)
        print(f"run {index} {digest} recorded {RECORDED_HASH}", flush=True)
        if code != 0:
            failed_run = True
            if err:
                sys.stderr.write(err)
                if not err.endswith("\n"):
                    sys.stderr.write("\n")
            print(f"Error: rp_sim exited {code} on run {index}", file=sys.stderr)
    match_recorded = all(item == RECORDED_HASH for item in hashes)
    match_each_other = len(set(hashes)) == 1
    ok = (not failed_run) and match_recorded and match_each_other
    write_report(
        hostname,
        {
            "hostname": hostname,
            "os": os_string(),
            "godot_version": read_godot_version(),
            "compiler_version": read_compiler_version(rp_sim),
            "hashes": hashes,
            "recorded_hash": RECORDED_HASH,
            "result": "pass" if ok else "fail",
        },
    )
    if not ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
