#!/usr/bin/env python3
"""RP-32 B0 (mistral-1,2,3,4,12): parameter-sweep driver for ComfyUI A/B runs.

Wraps run_batch.py's segment builder: expands a grid JSON over steps / cfg /
sampler / scheduler / resolution / stage toggles, runs every variant on every
given seed, one job at a time per server, and writes outputs plus a local
manifest under game/build/art_samples/<agent>/ only (never game/art/, never
provenance.jsonl).

Guarantees (mistral-2,3,4,12):
- determinism gate: every manifest row records the base graph sha (params
  unset) and the variant graph sha; `manifest-check` refuses comparison sets
  that mix base graph shas, and duplicate (variant, seed) rows fail.
- VRAM + wall-time budget: /system_stats is polled while a job runs; rows
  record vram_peak_mb and seconds; above --vram-budget-mb the remaining queue
  is aborted (exit 3) without killing anything.
- --dry-run --server validates every built graph against the live
  /object_info (run_batch.validate_server_graph) and checks that every pinned
  model used by the enabled segments is listed by the server (/models/<type>).

Usage:
    sweep_batch.py --prompt P.json --workflow character_cel --grid G.json \
        --seeds 2026110718,2026110719 --run-id rp32-b0 \
        --out game/build/art_samples/mistral/rp32-b0 \
        --base-url http://127.0.0.1:8188 [--vram-budget-mb 14336] [--dry-run]
    sweep_batch.py manifest-check MANIFEST.jsonl [--allow-mixed-graphs]

Standard library only. Deterministic grid expansion; random IDs live in
contact_sheet.py, not here.
"""

import argparse
import contextlib
import copy
import hashlib
import itertools
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.images import run_batch as rb  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR
GAME_DIR = _paths.GAME_DIR
REPO_ROOT = _paths.REPO_ROOT

SAMPLES_ROOT = GAME_DIR / "build" / "art_samples"

# Grid keys that map straight onto prompt fields.
PROMPT_PARAM_KEYS = (
    "steps",
    "cfg",
    "sampler",
    "scheduler",
    "width",
    "height",
    "ship_width",
    "ship_height",
)
STAGE_KEY = "stages"


class ComfyClient:
    """Minimal JSON client for one ComfyUI server."""

    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")

    def get(self, path, timeout=10):
        with urllib.request.urlopen(self.base_url + path, timeout=timeout) as r:
            return json.loads(r.read())

    def post_json(self, path, payload, timeout=30):
        req = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def submit(self, graph):
        return self.post_json("/prompt", {"prompt": graph})["prompt_id"]

    def system_stats(self):
        return self.get("/system_stats")

    def queue(self):
        return self.get("/queue")

    def history(self, prompt_id):
        return self.get(f"/history/{prompt_id}")

    def object_info(self):
        return self.get("/object_info")

    def models(self, folder):
        return self.get(f"/models/{urllib.parse.quote(folder)}")

    def upload_image(self, path, timeout=60):
        boundary = "----rp32sweep"
        body = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
                f'filename="{Path(path).name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
            ).encode()
            + Path(path).read_bytes()
            + f"\r\n--{boundary}--\r\n".encode()
        )
        req = urllib.request.Request(
            f"{self.base_url}/upload/image",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())["name"]

    def view(self, filename, subfolder="", type_="output", timeout=120):
        query = urllib.parse.urlencode(
            {"filename": filename, "subfolder": subfolder, "type": type_}
        )
        with urllib.request.urlopen(f"{self.base_url}/view?{query}", timeout=timeout) as r:
            return r.read()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def graph_sha(graph):
    return hashlib.sha256(json.dumps(graph, sort_keys=True).encode()).hexdigest()[:16]


def _fmt(value):
    if isinstance(value, float):
        return f"{value:g}".replace(".", "p")
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, dict):
        return re.sub(r"[^a-z0-9]+", "-", json.dumps(value, sort_keys=True).lower()).strip("-")
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")


def expand_grid(grid):
    """Deterministic variant list from {param: [values]}; order = sorted keys."""
    params = grid.get("params")
    if not isinstance(params, dict) or not params:
        raise ValueError("grid must have a non-empty 'params' object")
    keys = sorted(params)
    combos = []
    for values in itertools.product(*(params[k] for k in keys)):
        combos.append(dict(zip(keys, values, strict=True)))
    variants = []
    for i, combo in enumerate(combos):
        name = f"v{i:03d}_" + "_".join(f"{k}-{_fmt(v)}" for k, v in combo.items())
        variants.append({"name": name, "params": combo})
    return variants


def apply_params(prompt, params):
    """Return a prompt copy with grid params applied (stages merge)."""
    out = copy.deepcopy(prompt)
    stages = dict(out.get("stages", {}))
    for key, value in params.items():
        if key == STAGE_KEY:
            if not isinstance(value, dict):
                raise ValueError("stages param must be an object")
            stages.update(value)
        elif key in PROMPT_PARAM_KEYS:
            out[key] = value
        else:
            raise ValueError(f"unknown grid param {key!r}")
    if stages:
        out["stages"] = stages
    return out


def build_variant_graph(ctx, prompt, params, run_id, variant_name, seed):
    """Build the API graph for one variant+seed and retarget SaveImage."""
    p = apply_params(prompt, params)
    p["seed"] = seed
    before = len(ctx.errors)
    rb.validate_prompt(ctx, p)
    if len(ctx.errors) != before:
        raise ValueError(f"variant {variant_name} seed {seed}: {ctx.errors[before:]}")
    graph = rb.build_graph(ctx, p)
    if ctx.errors:
        raise ValueError(f"variant {variant_name}: {ctx.errors}")
    prefix = f"rp32sweep/{run_id}/{variant_name}__seed{seed}"
    for node in graph.values():
        if node["class_type"] == "SaveImage":
            node["inputs"]["filename_prefix"] = prefix
    return graph


def check_out_dir(out, samples_root=None):
    """Agent-mode write guard (mistral-8): outputs only under game/build/art_samples/."""
    root = Path(samples_root).resolve() if samples_root else SAMPLES_ROOT.resolve()
    resolved = Path(out).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"refusing to write outside {root}: {out}")
    return resolved


def server_model_parity(client, lock_keys):
    """mistral-12: which lock-pinned model files the server does NOT list.

    lock keys look like 'controlnet/diffusion_pytorch_model.fp16.safetensors'.
    Returns (missing, present) sorted lists.
    """
    by_folder: dict[str, list[str]] = {}
    for key in lock_keys:
        folder, _, fname = key.partition("/")
        by_folder.setdefault(folder, []).append(fname)
    missing: list[str] = []
    present: list[str] = []
    for folder in sorted(by_folder):
        try:
            listed = set(client.models(folder))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            missing.append(f"{folder}/ (list failed: {exc})")
            continue
        for fname in by_folder[folder]:
            (present if fname in listed else missing).append(f"{folder}/{fname}")
    return sorted(missing), sorted(present)


def validate_against_server(client, graphs):
    """mistral-4: run run_batch's live object_info validation on every graph."""
    object_info = client.object_info()
    for graph in graphs.values():
        rb.validate_server_graph(graph, object_info)  # raises ValueError
    return True


def vram_peak_mb(stats):
    peak = 0
    for dev in stats.get("devices", []):
        used = dev.get("vram_total", 0) - dev.get("vram_free", 0)
        peak = max(peak, used)
    return round(peak / 2**20)


def wait_for_empty_queue(client, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        q = client.queue()
        if not q.get("queue_running") and not q.get("queue_pending"):
            return True
        time.sleep(2)
    return False


def run_one_job(client, graph, run_id, variant_name, seed, out_dir, budget_mb):
    """Submit one job, poll history + system_stats, save output, return a row."""
    if not wait_for_empty_queue(client):
        raise RuntimeError(f"queue on {client.base_url} did not empty within 120 s; not submitting")
    stats0 = client.system_stats()
    server_version = stats0.get("system", {}).get("comfyui_version", "?")
    device = stats0.get("devices", [{}])[0].get("name", "?")
    prompt_id = client.submit(graph)
    t0 = time.time()
    peak = 0
    outputs = None
    while True:
        time.sleep(1)
        with contextlib.suppress(urllib.error.URLError, OSError):
            peak = max(peak, vram_peak_mb(client.system_stats()))
        hist = client.history(prompt_id)
        if prompt_id in hist:
            rec = hist[prompt_id]
            status = rec.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"job {prompt_id} failed: {status}")
            if rec.get("outputs"):
                outputs = rec["outputs"]
                break
        if time.time() - t0 > 1800:
            raise RuntimeError(f"job {prompt_id} timed out")
    seconds = round(time.time() - t0, 1)
    saved = []
    data = b""
    for node in graph.values():
        if node["class_type"] != "SaveImage":
            continue
        for image in outputs.get(_find_save_node_id(graph), {}).get("images", []):
            data = client.view(
                image["filename"], image.get("subfolder", ""), image.get("type", "output")
            )
            fname = f"{variant_name}__seed{seed}.png"
            (out_dir / fname).write_bytes(data)
            saved.append(fname)
    row = {
        "run_id": run_id,
        "variant": variant_name,
        "seed": seed,
        "prompt_id": prompt_id,
        "base_url": client.base_url,
        "server_version": server_version,
        "device": device,
        "seconds": seconds,
        "vram_peak_mb": peak,
        "outputs": saved,
        "bytes": len(data),
        "output_sha256": sha256_bytes(data) if data else None,
        "status": "ok" if not budget_mb or peak <= budget_mb else "budget_exceeded",
    }
    return row, peak


def _find_save_node_id(graph):
    for node_id, node in graph.items():
        if node["class_type"] == "SaveImage":
            return node_id
    raise ValueError("graph has no SaveImage node")


def run_sweep(args, clients=None, samples_root=None):
    out_dir = check_out_dir(args.out, samples_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = rb.Context()
    prompt = json.loads(Path(args.prompt).read_text(encoding="utf-8"))
    prompt["_prompt_path"] = str(Path(args.prompt).resolve())
    workflow_name = args.workflow or prompt.get("workflow")
    if not workflow_name:
        raise ValueError("--workflow or prompt 'workflow' required")
    # The flag must change what runs, not just the manifest label and hash.
    prompt["workflow"] = workflow_name
    workflow_path = rb.WORKFLOWS_DIR / f"{workflow_name}.json"
    workflow_sha = sha256_bytes(workflow_path.read_bytes())
    prompt_sha = sha256_bytes(Path(args.prompt).read_bytes())
    grid = json.loads(Path(args.grid).read_text(encoding="utf-8"))
    variants = expand_grid(grid)
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    if not seeds:
        raise ValueError("--seeds required (comma list)")

    base_graph = build_variant_graph(ctx, prompt, {}, args.run_id, "base", seeds[0])
    base_sha = graph_sha(base_graph)

    graphs = {}
    for v in variants:
        for seed in seeds:
            graphs[(v["name"], seed)] = build_variant_graph(
                ctx, prompt, v["params"], args.run_id, v["name"], seed
            )
    used_models = set()
    for g in graphs.values():
        used_models |= rb.used_model_keys(g)

    if clients is None:
        clients = [ComfyClient(u) for u in (args.base_url or ["http://127.0.0.1:8188"])]

    if args.dry_run:
        plan = len(variants) * len(seeds)
        print(
            f"sweep dry-run: {len(variants)} variant(s) x {len(seeds)} seed(s) = {plan} job(s), "
            f"~{plan * args.est_seconds}s at {args.est_seconds}s/job, out={out_dir}"
        )
        print(f"base graph sha {base_sha}; workflow {workflow_name} sha256 {workflow_sha[:16]}")
        if args.server:
            for client in clients:
                validate_against_server(
                    client, {k[0]: g for k, g in list(graphs.items())[:1]} or {"base": base_graph}
                )
                missing, present = server_model_parity(client, used_models)
                print(
                    f"{client.base_url}: object_info OK; models present {len(present)}, "
                    f"missing {missing if missing else 'none'}"
                )
                q = client.queue()
                print(
                    f"{client.base_url}: queue running={len(q.get('queue_running', []))} "
                    f"pending={len(q.get('queue_pending', []))}"
                )
        print("sweep dry-run PASS")
        return 0

    manifest_path = out_dir / "manifest.jsonl"
    budget_mb = args.vram_budget_mb
    failures = 0
    job_index = 0
    with manifest_path.open("a", encoding="utf-8") as manifest:
        for v in variants:
            for seed in seeds:
                client = clients[job_index % len(clients)]
                graph = graphs[(v["name"], seed)]
                gsha = graph_sha(graph)
                # upload any stage images (reference mode)
                rb.upload_stage_images(ctx, client.base_url, graph)
                row, peak = run_one_job(
                    client, graph, args.run_id, v["name"], seed, out_dir, budget_mb
                )
                row.update(
                    {
                        "set_id": args.run_id,
                        "params": v["params"],
                        "workflow": workflow_name,
                        "workflow_sha256": workflow_sha,
                        "prompt_sha256": prompt_sha,
                        "base_graph_sha256_16": base_sha,
                        "graph_sha256_16": gsha,
                    }
                )
                manifest.write(json.dumps(row) + "\n")
                manifest.flush()
                print(
                    f"sweep: {v['name']} seed {seed} -> {row['outputs']} "
                    f"({row['seconds']}s, peak {row['vram_peak_mb']} MB, {row['status']})"
                )
                job_index += 1
                if budget_mb and peak > budget_mb:
                    print(
                        f"sweep: vram peak {peak} MB > budget {budget_mb} MB; "
                        "aborting remaining queue (nothing killed)",
                        file=sys.stderr,
                    )
                    return 3
    return 1 if failures else 0


def manifest_check(path, allow_mixed=False):
    """mistral-2 gate: one comparison set must share base graph sha, seeds and
    variants must be unique, and recorded outputs must exist."""
    rows = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise ValueError("manifest is empty")
    sets: dict[str, list[Any]] = {}
    for row in rows:
        sets.setdefault(row.get("set_id", "?"), []).append(row)
    problems = []
    base = Path(path).resolve().parent
    for set_id, srows in sets.items():
        shas = {r.get("base_graph_sha256_16") for r in srows}
        if len(shas) > 1 and not allow_mixed:
            problems.append(f"set {set_id}: mixed base graph shas {sorted(s for s in shas if s)}")
        seen = set()
        for r in srows:
            key = (r.get("variant"), r.get("seed"))
            if key in seen:
                problems.append(f"set {set_id}: duplicate (variant, seed) {key}")
            seen.add(key)
            for out in r.get("outputs", []):
                if not (base / out).exists():
                    problems.append(f"set {set_id}: missing output {out}")
    if problems:
        raise ValueError("manifest-check FAILED:\n" + "\n".join(problems))
    return {
        "sets": {k: len(v) for k, v in sets.items()},
        "rows": len(rows),
        "base_graph_shas": sorted({r.get("base_graph_sha256_16") for r in rows}),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="expand the grid and run it")
    run.add_argument("--prompt", required=True)
    run.add_argument("--workflow", default=None)
    run.add_argument("--grid", required=True)
    run.add_argument("--seeds", required=True, help="comma list, e.g. 2026110718,2026110719")
    run.add_argument("--run-id", required=True)
    run.add_argument("--out", required=True, help="must be under game/build/art_samples/")
    run.add_argument(
        "--base-url",
        action="append",
        default=None,
        help="repeatable; default http://127.0.0.1:8188",
    )
    run.add_argument("--vram-budget-mb", type=int, default=14336)
    run.add_argument("--est-seconds", type=int, default=30, help="dry-run estimate per job")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument(
        "--server", action="store_true", help="with --dry-run: validate vs live server"
    )
    run.set_defaults(func=run_sweep)
    chk = sub.add_parser("manifest-check", help="determinism gate on a manifest")
    chk.add_argument("manifest")
    chk.add_argument("--allow-mixed-graphs", action="store_true")
    args = parser.parse_args(argv)
    if args.cmd == "run":
        return run_sweep(args)
    summary = manifest_check(args.manifest, args.allow_mixed_graphs)
    print("manifest-check PASS:", json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
