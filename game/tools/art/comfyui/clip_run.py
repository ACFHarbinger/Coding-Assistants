#!/usr/bin/env python3
"""Local Wan 2.2 clip runner (T93). One generator, and only with --owner-go.

Dry-run prints the patched slots and does not touch ComfyUI or the GPU lock.
A real run requires --owner-go, holds ``temp/renders/clips/.gpu.lock`` for the
whole take, submits ``clips/workflows/wan22_i2v.api.json``, copies the mp4,
converts it to Theora ``.ogv`` (``libtheora -q:v 8 -an``, the command used on
take 1; Mistral's T90 step replaces this when it lands), writes a take record,
and scores the ``.ogv`` with ``clip_metrics.score_take`` when that module is
on the checkout (Kimi T89).

The motion string is screened with the stills deny-file guard at this call
site (whole-tag match). This module does not open the deny file.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[3]
GAME_DIR = REPO_ROOT / "game"
WORKFLOW_PATH = TOOLS_DIR / "clips" / "workflows" / "wan22_i2v.api.json"
LOCK_PATH = REPO_ROOT / "temp" / "renders" / "clips" / ".gpu.lock"
OUT_ROOT = REPO_ROOT / "temp" / "renders" / "clips"
MODELS_LOCK = TOOLS_DIR / "models.lock.json"
DEFAULT_BASE = "http://127.0.0.1:8188"
SHORT_SIDE = 480
POLL_TIMEOUT_S = 3600
POLL_INTERVAL_S = 5

# Expanded subgraph addresses from the API prompt that rendered the
# measured-cut fast takes. 129:131 is the "Enable 4steps LoRA?" toggle.
IMAGE_NODE = "97"
PROMPT_NODE = "129:93"
SIZE_NODE = "129:98"
SEED_NODE = "129:86"
PREFIX_NODE = "108"
TURBO_NODE = "129:131"
DURATION_NODE = "129:161"
FPS_NODE = "129:162"

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(TOOLS_DIR))
from pipeline.src.filter import banned_tags  # noqa: E402

import clip_sheet  # noqa: E402


class LockHeld(RuntimeError):
    """Another live process owns the GPU lock."""


@dataclass(frozen=True)
class PlannedTake:
    sheet_id: str
    beat_id: str
    seed: int
    branch: str
    still: Path
    prompt: str
    prompt_file: Path
    width: int
    height: int
    duration_s: float
    fps: float
    length: int
    prefix: str
    stem: str
    turbo: bool
    workflow_path: Path
    out_dir: Path


def length_frames(duration_s: float, fps: float) -> int:
    """Frames the graph's ``floor(a * b + 1)`` node produces from duration and fps."""
    return math.floor(duration_s * fps + 1)


def take_stem(sheet_id: str, beat_id: str, seed: int, branch: str) -> str:
    return f"{sheet_id}_{beat_id}_seed{seed}_{branch}"


def frame_size(path: Path, short: int = SHORT_SIDE) -> tuple[int, int]:
    """Fit a still inside a short side of `short`, both edges multiples of 16.

    measured_cut (864x1152) becomes 480x640, the size the fast takes used.
    """
    from PIL import Image

    with Image.open(path) as image:
        width, height = image.size
    if width >= height:
        scaled_w = round(short * width / height / 16) * 16
        return scaled_w, short
    scaled_h = round(short * height / width / 16) * 16
    return short, scaled_h


def load_workflow(path: Path | None = None) -> dict[str, Any]:
    workflow = path or WORKFLOW_PATH
    data = json.loads(workflow.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{workflow}: workflow must be an API prompt object")
    return data


def apply_slots(graph: dict[str, Any], plan: PlannedTake, image_name: str) -> dict[str, Any]:
    """Return a copy of `graph` with this take's image, prompt, size, seed, and toggle."""
    patched = json.loads(json.dumps(graph))
    patched[IMAGE_NODE]["inputs"]["image"] = image_name
    patched[PROMPT_NODE]["inputs"]["text"] = plan.prompt
    patched[SIZE_NODE]["inputs"]["width"] = plan.width
    patched[SIZE_NODE]["inputs"]["height"] = plan.height
    patched[DURATION_NODE]["inputs"]["value"] = plan.duration_s
    patched[FPS_NODE]["inputs"]["value"] = plan.fps
    patched[SEED_NODE]["inputs"]["noise_seed"] = plan.seed
    patched[PREFIX_NODE]["inputs"]["filename_prefix"] = plan.prefix
    patched[TURBO_NODE]["inputs"]["value"] = plan.turbo
    return patched


def api_prompt(graph: dict[str, Any]) -> dict[str, Any]:
    """Drop editor titles. ComfyUI's /prompt wants class_type and inputs."""
    return {
        node_id: {"class_type": node["class_type"], "inputs": node["inputs"]}
        for node_id, node in graph.items()
    }


def screen_motion(sheet_id: str, motion: str) -> str | None:
    """Whole-tag deny-file screen of the motion string. Returns a reason on a hit."""
    hit_line = banned_tags.check([motion])
    if hit_line is None:
        return None
    banned_tags.log_hit(source="clip-run", item=sheet_id, line=hit_line)
    return f"deny-file hit at line {hit_line}: motion for {sheet_id!r} is screened out"


def _prompt_motion(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    motion = data.get("motion")
    if not isinstance(motion, str) or not motion.strip():
        raise ValueError(f"{path}: prompt file needs a motion string")
    return motion.strip()


def plan_take(
    sheet_id: str,
    beat_id: str | None,
    seed: int | None,
    branch: str,
    *,
    sheets_dir: Path | None = None,
    prompts_dir: Path | None = None,
    game_dir: Path | None = None,
    workflow_path: Path | None = None,
    out_root: Path | None = None,
    width: int | None = None,
    height: int | None = None,
) -> PlannedTake:
    """Resolve one sheet beat into the slots a run would patch. No GPU, no files written."""
    game = GAME_DIR if game_dir is None else game_dir
    data = clip_sheet.load_sheet(sheet_id, sheets_dir=sheets_dir)
    errors = clip_sheet.validate_sheet(data, game_dir=game)
    if errors:
        raise ValueError("; ".join(errors))
    beats = clip_sheet.parse_beats(data)
    if beat_id is None:
        if len(beats) != 1:
            raise ValueError(f"{sheet_id}: pass --beat ({', '.join(b.beat_id for b in beats)})")
        beat = beats[0]
    else:
        match = [item for item in beats if item.beat_id == beat_id]
        if not match:
            raise ValueError(f"{sheet_id}: unknown beat {beat_id!r}")
        beat = match[0]
    chosen = seed if seed is not None else int(data["seeds"][0])
    prompt_dir = (TOOLS_DIR / "clips" / "prompts") if prompts_dir is None else prompts_dir
    prompt_file = prompt_dir / f"{sheet_id}.json"
    motion = _prompt_motion(prompt_file)
    reason = screen_motion(sheet_id, motion)
    if reason:
        raise ValueError(reason)
    still = game / data["source"]["still"]
    if not still.is_file():
        raise ValueError(f"source still missing: {still}")
    if width is None or height is None:
        fitted_w, fitted_h = frame_size(still)
        width = fitted_w if width is None else width
        height = fitted_h if height is None else height
    stem = take_stem(sheet_id, beat.beat_id, chosen, branch)
    return PlannedTake(
        sheet_id=sheet_id,
        beat_id=beat.beat_id,
        seed=chosen,
        branch=branch,
        still=still,
        prompt=motion,
        prompt_file=prompt_file,
        width=width,
        height=height,
        duration_s=beat.duration_s,
        fps=beat.fps,
        length=length_frames(beat.duration_s, beat.fps),
        prefix=f"video/rp_{stem}",
        stem=stem,
        turbo=branch == "fast",
        workflow_path=workflow_path or WORKFLOW_PATH,
        out_dir=(OUT_ROOT if out_root is None else out_root) / sheet_id,
    )


def existing_outputs(plan: PlannedTake) -> list[Path]:
    return [
        path
        for suffix in (".mp4", ".ogv", ".take.json")
        if (path := plan.out_dir / f"{plan.stem}{suffix}").exists()
    ]


def format_plan(plan: PlannedTake) -> str:
    turbo = "on" if plan.turbo else "off"
    lines = [
        (f"clip-run {plan.sheet_id}  beat={plan.beat_id}  seed={plan.seed}  branch={plan.branch}"),
        f"  still {plan.still}",
        f"  size {plan.width}x{plan.height}  fps={plan.fps:g}  duration_s={plan.duration_s:g}"
        f"  length=floor({plan.duration_s:g}*{plan.fps:g}+1)={plan.length}  turbo={turbo}",
        f"  prefix {plan.prefix}",
        f"  prompt {plan.prompt}",
        f"  out {plan.out_dir / (plan.stem + '.mp4')}",
        "  dry-run: not submitting, no GPU lock",
    ]
    existing = existing_outputs(plan)
    if existing:
        lines.append("  dest exists; a real run would refuse to overwrite")
    return "\n".join(lines)


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _lock_pid(path: Path) -> int | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    pid = payload.get("pid") if isinstance(payload, dict) else None
    return pid if isinstance(pid, int) else None


@contextmanager
def gpu_lock(path: Path, plan: PlannedTake):
    """Hold the one-generator lock. A lock whose pid is dead is replaced."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {
            "pid": os.getpid(),
            "sheet": plan.sheet_id,
            "beat": plan.beat_id,
            "seed": plan.seed,
            "branch": plan.branch,
        }
    )
    acquired = False
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            holder = _lock_pid(path)
            if holder is not None and pid_alive(holder):
                raise LockHeld(f"GPU lock held by pid {holder}: {path}") from None
            path.unlink(missing_ok=True)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        acquired = True
        break
    if not acquired:
        raise LockHeld(f"GPU lock held: {path}")
    try:
        yield
    finally:
        if _lock_pid(path) == os.getpid():
            path.unlink(missing_ok=True)


def ogv_argv(mp4: Path, ogv: Path) -> list[str]:
    """ffmpeg command for the engine file. Take 1 used libtheora -q:v 8 with no audio."""
    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(mp4),
        "-c:v",
        "libtheora",
        "-q:v",
        "8",
        "-an",
        str(ogv),
    ]


def convert_mp4_to_ogv(mp4: Path, ogv: Path) -> list[str]:
    argv = ogv_argv(mp4, ogv)
    subprocess.run(argv, check=True)
    if not ogv.is_file():
        raise RuntimeError(f"ffmpeg wrote no ogv at {ogv}")
    return argv


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def pins_used(graph: dict[str, Any], lock_path: Path = MODELS_LOCK) -> list[dict[str, str]]:
    """Lock rows whose filename appears in the workflow."""
    blob = json.dumps(graph)
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    used = []
    for key, row in lock.get("models", {}).items():
        if Path(key).name in blob and isinstance(row, dict) and "sha256" in row:
            used.append({"key": key, "sha256": row["sha256"]})
    return used


def _comfy_json(url: str, payload: dict | None = None, timeout: int = 60) -> Any:
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def upload_image(base_url: str, path: Path) -> str:
    boundary = "----rpclip"
    body = (
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
            f'filename="{path.name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
        ).encode()
        + path.read_bytes()
        + f"\r\n--{boundary}--\r\n".encode()
    )
    request = urllib.request.Request(
        f"{base_url}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read())["name"]


def wait_for_prompt(base_url: str, prompt_id: str, timeout_s: int = POLL_TIMEOUT_S) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        time.sleep(POLL_INTERVAL_S)
        try:
            history = _comfy_json(f"{base_url}/history/{prompt_id}")
        except urllib.error.URLError:
            continue
        if prompt_id not in history:
            continue
        record = history[prompt_id]
        status = record.get("status", {}).get("status_str")
        if status == "error":
            raise RuntimeError(f"ComfyUI job {prompt_id} failed")
        outputs = record.get("outputs") or {}
        if outputs:
            return outputs
    raise RuntimeError(f"ComfyUI job {prompt_id} timed out after {timeout_s}s")


def mp4_item(outputs: dict) -> dict[str, Any]:
    for node_out in outputs.values():
        for item in node_out.get("images") or []:
            if str(item.get("filename", "")).endswith(".mp4"):
                return item
    raise RuntimeError("ComfyUI returned no mp4")


def run_on_comfy(base_url: str, graph: dict[str, Any], still: Path, dest_mp4: Path) -> str:
    """Upload the still, submit the patched prompt, and copy the mp4 to `dest_mp4`."""
    name = upload_image(base_url, still)
    # The caller passes an already patched graph except the uploaded name.
    graph[IMAGE_NODE]["inputs"]["image"] = name
    result = _comfy_json(f"{base_url}/prompt", {"prompt": api_prompt(graph)}, timeout=60)
    prompt_id = result["prompt_id"]
    item = mp4_item(wait_for_prompt(base_url, prompt_id))
    query = urllib.parse.urlencode(
        {
            "filename": item["filename"],
            "subfolder": item.get("subfolder", ""),
            "type": item.get("type", "output"),
        }
    )
    with urllib.request.urlopen(f"{base_url}/view?{query}", timeout=120) as response:
        data = response.read()
    dest_mp4.parent.mkdir(parents=True, exist_ok=True)
    dest_mp4.write_bytes(data)
    return prompt_id


def score_take_metrics(ogv: Path, still: Path) -> dict[str, Any]:
    """Kimi's harness when it is on this checkout. Skips cleanly when it is not."""
    try:
        clip_metrics = importlib.import_module("clip_metrics")
    except ImportError:
        return {"status": "skipped", "reason": "clip_metrics.py is not on this checkout (T89)"}
    score, _probes = clip_metrics.score_take(ogv, still)
    payload: dict[str, Any] = {"status": "scored"}
    for key in (
        "frames",
        "flicker_median",
        "flicker_p95",
        "flicker_max",
        "smeared",
        "smear_cells",
        "drift_median",
        "drift_p95",
        "drift_max",
        "recolour_cells",
        "desat_cells",
    ):
        if hasattr(score, key):
            value = getattr(score, key)
            payload[key] = round(value, 2) if isinstance(value, float) else value
    return payload


def _repo_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def take_record(
    plan: PlannedTake,
    graph: dict[str, Any],
    *,
    prompt_id: str,
    mp4: Path,
    ogv: Path,
    ffmpeg: list[str],
    metrics: dict[str, Any],
) -> dict[str, Any]:
    """One rendered take. Field list matches the T90 take-record brief."""
    return {
        "sheet_id": plan.sheet_id,
        "beat": plan.beat_id,
        "seed": plan.seed,
        "route": "local_i2v",
        "branch": plan.branch,
        "workflow": _repo_path(plan.workflow_path),
        "workflow_sha256": sha256_file(plan.workflow_path),
        "models": pins_used(graph),
        "prompt_file": _repo_path(plan.prompt_file),
        "prompt_sha256": sha256_file(plan.prompt_file),
        "width": plan.width,
        "height": plan.height,
        "frames": plan.length,
        "fps": plan.fps,
        "comfy_prompt_id": prompt_id,
        "mp4_sha256": sha256_file(mp4),
        "ogv_sha256": sha256_file(ogv),
        "ffmpeg": ffmpeg,
        "metrics": metrics,
    }


def execute(
    plan: PlannedTake,
    graph: dict[str, Any],
    *,
    base_url: str,
    lock_path: Path,
) -> Path:
    """Submit one take. Caller has already required --owner-go."""
    mp4 = plan.out_dir / f"{plan.stem}.mp4"
    ogv = plan.out_dir / f"{plan.stem}.ogv"
    record_path = plan.out_dir / f"{plan.stem}.take.json"
    existing = existing_outputs(plan)
    if existing:
        raise ValueError(f"refusing to overwrite {existing[0]}")
    with gpu_lock(lock_path, plan):
        patched = apply_slots(graph, plan, image_name=plan.still.name)
        prompt_id = run_on_comfy(base_url, patched, plan.still, mp4)
        ffmpeg = convert_mp4_to_ogv(mp4, ogv)
        metrics = score_take_metrics(ogv, plan.still)
        record = take_record(
            plan, patched, prompt_id=prompt_id, mp4=mp4, ogv=ogv, ffmpeg=ffmpeg, metrics=metrics
        )
        record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", required=True)
    parser.add_argument("--beat", default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--branch", choices=("fast", "20step"), default="fast")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--owner-go",
        action="store_true",
        help="required to submit. Dry-run does not need it and does not submit.",
    )
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("--height", type=int, default=None)
    parser.add_argument("--workflow", type=Path, default=None)
    parser.add_argument("--lock-file", type=Path, default=None)
    parser.add_argument("--out-root", type=Path, default=None)
    parser.add_argument("--base-url", default=os.environ.get("COMFYUI_URL", DEFAULT_BASE))
    args = parser.parse_args(list(argv) if argv is not None else None)

    if not args.dry_run and not args.owner_go:
        print(
            "clip_run: refused. Pass --dry-run to plan, or --owner-go to submit. "
            "Generation without owner-go is not run.",
            file=sys.stderr,
        )
        return 2
    try:
        planned = plan_take(
            args.sheet,
            args.beat,
            args.seed,
            args.branch,
            workflow_path=args.workflow,
            out_root=args.out_root,
            width=args.width,
            height=args.height,
        )
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(format_plan(planned))
        return 0
    graph = load_workflow(planned.workflow_path)
    lock = args.lock_file or LOCK_PATH
    try:
        record = execute(planned, graph, base_url=args.base_url.rstrip("/"), lock_path=lock)
    except LockHeld as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError, urllib.error.URLError, KeyError) as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 1
    print(f"clip_run: wrote {record}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
