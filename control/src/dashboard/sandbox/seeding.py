"""Port, health and pipeline discovery, and seeding a sandbox through the API.

Part of :mod:`src.dashboard.sandbox` (split from one module; the package re-exports every name)."""

from __future__ import annotations

import csv
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .fixtures import _SPARE_PORT_END, _SPARE_PORT_START

# ---------------------------------------------------------------------------
# Networking & process helpers
# ---------------------------------------------------------------------------


def find_spare_port(start: int = _SPARE_PORT_START, end: int = _SPARE_PORT_END) -> int:
    """Return the first unused loopback TCP port in [start, end] (never 8877)."""
    for port in range(start, end + 1):
        if port == 8877:
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"no free loopback port found in {start}..{end}")


def detect_pipeline_python() -> str:
    """Find a Python interpreter that can import Pillow + NumPy for stitch jobs."""
    candidates: list[str] = []
    if env_py := os.environ.get("ROGUE_PLAY_PIPELINE_PYTHON", "").strip():
        candidates.append(env_py)
    candidates.extend([
        str(repo_root() / "pipeline" / ".venv" / "bin" / "python"),
        str(Path.home() / "RoguePlay-Data" / "venvs" / "pyiqa-0.1.15" / "bin" / "python"),
        sys.executable,
    ])
    for py in candidates:
        if not py or not Path(py).exists():
            continue
        probe = subprocess.run(
            [py, "-c", "import PIL, numpy"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if probe.returncode == 0:
            return py
    return sys.executable


def _http(
    base_url: str,
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
    raw_body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
) -> tuple[int, Any]:
    url = base_url.rstrip("/") + path
    req_headers: dict[str, str] = {"Cache-Control": "no-store"}
    if headers:
        req_headers.update(headers)
    data: bytes | None = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    elif raw_body is not None:
        data = raw_body
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            if "application/json" in ctype:
                return resp.status, json.loads(raw.decode("utf-8"))
            return resp.status, raw
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path} failed (HTTP {exc.code}): {body_text}") from exc


def wait_for_health(base_url: str, timeout_s: float = 12.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            status, payload = _http(base_url, "GET", "/health", timeout=2.0)
            if status == 200 and isinstance(payload, dict) and payload.get("ok") is True:
                return payload
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.15)
    raise RuntimeError(f"sandbox control server did not become healthy at {base_url}: {last_err}")


# ---------------------------------------------------------------------------
# Seeding through the control server's own APIs
# ---------------------------------------------------------------------------


def seed_blind_pack(packs_dir: Path, pack_name: str = "sandbox-demo") -> Path:
    """Create a 4-pair SFW blind pack under ``<sandbox>/packs/<pack_name>/``."""
    pack_dir = packs_dir / pack_name
    pub = pack_dir / "public"
    priv = pack_dir / "PRIVATE"
    pub.mkdir(parents=True, exist_ok=True)
    priv.mkdir(parents=True, exist_ok=True)

    palettes = [
        (((36, 52, 118), (94, 156, 214)), ((145, 58, 48), (226, 148, 86))),
        (((142, 66, 98), (222, 160, 128)), ((34, 108, 96), (124, 206, 178))),
        (((56, 48, 92), (164, 124, 218)), ((168, 114, 42), (236, 208, 122))),
        (((124, 44, 58), (218, 112, 92)), ((40, 88, 134), (118, 188, 224))),
    ]
    # Alternate which side is the baseline (B0_v11) so Reveal shows balanced mapping.
    rows = []
    for idx, (left_c, right_c) in enumerate(palettes, start=1):
        png = make_pair_png(256, 128, left_c, right_c)
        (pub / f"pair_{idx:02d}.png").write_bytes(png)
        base_left = (idx % 2) == 1
        seed = 1000 + idx
        if base_left:
            rows.append([f"Pair {idx}", "L", "baseline", str(seed), f"sample_B0_v11_s{seed}.png"])
            rows.append([f"Pair {idx}", "R", "sandbox_v2", str(seed), f"sample_sandbox_v2_s{seed}.png"])
        else:
            rows.append([f"Pair {idx}", "L", "sandbox_v2", str(seed), f"sample_sandbox_v2_s{seed}.png"])
            rows.append([f"Pair {idx}", "R", "baseline", str(seed), f"sample_B0_v11_s{seed}.png"])

    with (priv / "mapping.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["pair", "cell", "variant", "seed", "source"])
        writer.writerows(rows)
    return pack_dir


def seed_sandbox_via_api(base_url: str, sandbox_root: Path) -> dict[str, Any]:
    """Populate every sandbox entity through the control server's own HTTP APIs."""
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    manifest: dict[str, Any] = {"seeded_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}

    # 1. Verify blind pack (4 pairs) through GET /blind & GET /blind/sandbox-demo
    _, blind_list = _http(base_url, "GET", "/blind")
    if "sandbox-demo" not in (blind_list.get("packs") or []):
        raise RuntimeError(f"blind pack 'sandbox-demo' not visible via /blind: {blind_list}")
    _, pack_meta = _http(base_url, "GET", "/blind/sandbox-demo")
    manifest["blind_pack"] = {"name": "sandbox-demo", "pairs": pack_meta.get("pairs", [])}

    # Pick a valid workflow name from GET /workflows
    _, wf_resp = _http(base_url, "GET", "/workflows")
    workflows = wf_resp.get("workflows") or []
    if not workflows:
        raise RuntimeError("control server returned no workflows via /workflows")
    wf_primary = workflows[0]
    wf_secondary = workflows[1] if len(workflows) > 1 else workflows[0]

    # 2. Seed 3 review jobs (2 pending + 1 kept/rated) via /jobs APIs
    job_specs = [
        ("sandbox.hero.portrait", wf_primary, 11001, "cel shaded palette test portrait, warm indigo gradient",
         make_gradient_png(256, 256, (34, 46, 108), (218, 128, 92), (240, 224, 206)), False),
        ("sandbox.arena.backdrop", wf_secondary, 11002, "cel shaded arena horizon gradient, cool teal sky",
         make_gradient_png(320, 180, (24, 88, 104), (168, 212, 178), (235, 198, 118)), False),
        ("sandbox.card.emblem", wf_primary, 11003, "emblematic crest placeholder, velvet crimson gradient",
         make_gradient_png(256, 256, (96, 28, 36), (224, 152, 98), (246, 232, 214)), True),
    ]
    job_ids: list[str] = []
    for asset_id, wf, seed, prompt, png, keep_it in job_specs:
        _, created = _http(
            base_url, "POST", "/jobs",
            json_body={"workflow": wf, "prompt": prompt, "seed": seed, "asset_id": asset_id},
        )
        jid = created["id"]
        _http(base_url, "POST", f"/jobs/{jid}/image", raw_body=png, headers={"Content-Type": "image/png"})
        if keep_it:
            _http(base_url, "POST", f"/jobs/{jid}/rating",
                  json_body={"overseer_rating": 4, "note": "Sandbox kept sample"})
            _http(base_url, "POST", f"/jobs/{jid}/decision",
                  json_body={"decision": "keep", "note": "Sandbox kept sample"})
        job_ids.append(jid)
    manifest["jobs"] = job_ids

    # 3. Seed 1 curation set with 3 SFW gradient PNGs via /sets APIs
    _, created_set = _http(base_url, "POST", "/sets", json_body={"name": "Sandbox Set"})
    set_id = created_set["id"]
    set_images = [
        ("palette_sunrise.png", make_gradient_png(256, 256, (186, 72, 62), (242, 196, 122), (250, 240, 225)),
         "Warm sunrise gradient placeholder", ["sandbox", "warm", "gradient"], 4, False),
        ("palette_harbor.png", make_gradient_png(320, 180, (28, 64, 116), (112, 188, 210), (236, 224, 196)),
         "Cool harbor gradient placeholder", ["sandbox", "cool", "landscape"], 3, False),
        ("palette_dusk.png", make_gradient_png(256, 256, (62, 34, 88), (196, 102, 134), (240, 214, 192)),
         "Dusk violet gradient placeholder (kept)", ["sandbox", "dusk", "kept"], 5, True),
    ]
    for name, png, caption, tags, rating, move_kept in set_images:
        _http(
            base_url, "POST", f"/sets/{set_id}/image",
            raw_body=png,
            headers={"Content-Type": "image/png", "X-Image-Name": name},
        )
        _http(base_url, "POST", f"/sets/{set_id}/caption", json_body={"image": name, "text": caption})
        _http(base_url, "POST", f"/sets/{set_id}/tags", json_body={"image": name, "tags": tags})
        _http(base_url, "POST", f"/sets/{set_id}/rating", json_body={"image": name, "overseer_rating": rating})
        if move_kept:
            _http(base_url, "POST", f"/sets/{set_id}/move", json_body={"image": name, "to": "kept"})
    manifest["curation_set"] = {"id": set_id, "images": [x[0] for x in set_images]}

    # 4. Seed 2 drafts via POST /drafts
    draft_ids: list[str] = []
    for title, wf, asset_id, seed, prompt in [
        ("Sandbox Landscape Study", wf_primary, "sandbox.draft.01", 20101,
         "cel shaded wide courtyard panorama, deep indigo shadows, clean ink"),
        ("Sandbox Card Frame Study", wf_secondary, "sandbox.draft.02", 20202,
         "emblematic card art composition, crisp cel shading, warm accent rim"),
    ]:
        _, draft = _http(
            base_url, "POST", "/drafts",
            json_body={"title": title, "workflow": wf, "asset_id": asset_id, "prompt": prompt, "seed": seed},
        )
        draft_ids.append(draft["id"])
    manifest["drafts"] = draft_ids

    # 5. Seed Economy ledger entries via POST /economy/entries
    ledger_ids: list[str] = []
    for entry_payload in [
        {"sku": "steam_direct", "kind": "cost", "date": today, "units": 1, "price_cents": 10000,
         "note": "Sandbox placeholder Steam Direct fee"},
        {"sku": "base", "kind": "sale", "date": today, "units": 3, "price_cents": 1499,
         "note": "Sandbox placeholder base build units"},
    ]:
        _, entry = _http(base_url, "POST", "/economy/entries", json_body=entry_payload)
        ledger_ids.append(entry["id"])
    manifest["economy_entries"] = ledger_ids

    # 6. Seed 1 finished ASP stitch run via POST /jobs/pipeline (kind="stitch")
    stitch_inputs_dir = sandbox_root / "stitch_inputs"
    stitch_out_dir = sandbox_root / "stitch"
    stitch_inputs_dir.mkdir(parents=True, exist_ok=True)
    stitch_out_dir.mkdir(parents=True, exist_ok=True)
    input_paths: list[str] = []
    for idx, off_x in enumerate((0, 44, 88), start=1):
        p = stitch_inputs_dir / f"sandbox_pan_{idx:02d}.png"
        p.write_bytes(make_pan_frame_png(240, 160, off_x, scene_width=360))
        input_paths.append(str(p))

    _, pjob = _http(
        base_url, "POST", "/jobs/pipeline",
        json_body={
            "kind": "stitch",
            "payload": {
                "inputs": input_paths,
                "mode": "panorama",
                "pan_engine": "asp",
                "pan_mode": "skip",
                "stem": "sandbox_pan",
                "out_dir": str(stitch_out_dir),
                "catalog": False,
            },
        },
    )
    stitch_job_id = pjob["id"]
    deadline = time.monotonic() + 45.0
    final_job = pjob
    while time.monotonic() < deadline:
        _, final_job = _http(base_url, "GET", f"/jobs/pipeline/{stitch_job_id}")
        if final_job.get("state") in {"succeeded", "failed", "cancelled"}:
            break
        time.sleep(0.2)
    if final_job.get("state") != "succeeded":
        raise RuntimeError(f"sandbox stitch job did not succeed: {final_job}")
    output_path = (final_job.get("result") or {}).get("output_path") or ""
    if not output_path or not Path(output_path).is_file():
        raise RuntimeError(f"sandbox stitch job output missing: {final_job}")
    # Confirm Stitch Workspace can read the generated sidecars cleanly via API
    qpath = urllib.parse.quote(output_path, safe="")
    _, ws = _http(base_url, "GET", f"/stitch/workspace?path={qpath}")
    manifest["stitch_run"] = {
        "job_id": stitch_job_id,
        "output_path": output_path,
        "has_poses": bool(ws.get("poses")),
        "has_match_graph": bool(ws.get("match_graph")),
        "has_adjustments": bool(ws.get("adjustments")),
    }

    # 7. Seed 1 Studio board + 2 Tasks (including 1 inline ```ask note)
    _, board = _http(
        base_url, "POST", "/studio/boards",
        json_body={
            "asset_id": "sandbox.board.01",
            "brief": "Explore cel-shaded sky palettes for the sandbox.",
            "prompt": "cel shaded twilight harbor skyline, crisp ink",
            "workflow": wf_primary,
            "seed": 30303,
        },
    )
    manifest["studio_board"] = board["id"]

    note_md = (
        "# Sandbox Quick Check\n\n"
        "Try answering this inline question to verify the native Tasks round trip.\n\n"
        "```ask\n"
        '{"id": "q_ok", "type": "yesno", "prompt": "Are all sandbox screens populated?", "required": true}\n'
        "```\n"
    )
    _, t1 = _http(
        base_url, "POST", "/tasks",
        json_body={
            "title": "Sandbox review walkthrough",
            "description": "Drive Blind, Editor, Curate, Drafts, Economy, Job Queue, and Stitch.",
            "where": "Blind / sandbox-demo",
            "created_by": "sandbox",
            "markdown": note_md,
        },
    )
    _, t2 = _http(
        base_url, "POST", "/tasks",
        json_body={
            "title": "Check sandbox Economy ledger",
            "description": "Verify placeholder cost and sale entries render cleanly.",
            "where": "Economy",
            "created_by": "sandbox",
        },
    )
    manifest["tasks"] = [t1["id"], t2["id"]]

    (sandbox_root / _SEED_MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


# Sibling imports come last so the modules can import each other in any order.
from .fixtures import (
    _SEED_MANIFEST,
    make_gradient_png,
    make_pair_png,
    make_pan_frame_png,
    repo_root,
)
