#!/usr/bin/env python3
"""Local Wan 2.2 clip runner (T93) and sweep planner (T99).

One generator, and only with --owner-go. Dry-run prints the patched slots, or
the sweep plan and its planning-time estimate, and does not touch ComfyUI or
the GPU lock. A real run holds ``temp/renders/clips/.gpu.lock``, submits
``clips/workflows/wan22_i2v.api.json``, copies the mp4, converts it to Theora
``.ogv`` via ``ogv_encode`` (T90), writes a take record, and scores the
``.ogv`` with ``clip_metrics.score_take`` when that module is on the checkout.

A sweep file is the product of cells, prompt files, seeds and branch. One
``--owner-go`` runs the pending rows in order. A row whose take record already
exists is skipped. A fun_control row whose guide has no owner ``keep`` is
``waiting``, not an error, and is not submitted. ``--only-guide`` and
``--fast-only`` narrow the plan before that check. A sheet with
``source.end_still``, or a sweep cell with ``"route": "flf"``, uses
``clips/workflows/wan22_flf2v.api.json`` (one branch per take).
``"route": "fun_control"`` with a ``control_video`` uses
``clips/workflows/wan22_fun_control.api.json``. The motion string is screened
with the stills deny-file guard at this call site (whole-tag match). This
module does not open the deny file.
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
from datetime import date
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.videos import ogv_encode  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR
REPO_ROOT = _paths.REPO_ROOT
GAME_DIR = _paths.GAME_DIR
WORKFLOW_PATH = TOOLS_DIR / "clips" / "workflows" / "wan22_i2v.api.json"
FLF_WORKFLOW_PATH = TOOLS_DIR / "clips" / "workflows" / "wan22_flf2v.api.json"
# API export of the gallery template video_wan2_2_14B_fun_control (T114).
CONTROL_WORKFLOW_PATH = TOOLS_DIR / "clips" / "workflows" / "wan22_fun_control.api.json"
ESTIMATES_PATH = TOOLS_DIR / "clips" / "sweeps" / "estimates.json"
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

# FLF API graph. Fast is the 4-step LoRA branch; 20step is the standard branch.
# Image nodes follow the README (62/80 start, 68/89 end), not the muted group's
# crossed wires in the UI template. See clips/workflows/README.md.
FLF_FAST_IDS = (
    "38",
    "37",
    "56",
    "39",
    "6",
    "7",
    "62",
    "68",
    "91",
    "92",
    "54",
    "55",
    "67",
    "57",
    "58",
    "8",
    "60",
    "61",
)
FLF_STANDARD_IDS = (
    "72",
    "76",
    "77",
    "79",
    "90",
    "78",
    "80",
    "89",
    "73",
    "74",
    "81",
    "84",
    "87",
    "85",
    "86",
    "83",
)
FLF_SLOTS = {
    "fast": {
        "start": "62",
        "end": "68",
        "prompt": "6",
        "video": "67",
        "seed": "57",
        "prefix": "61",
        "fps": "60",
    },
    "20step": {
        "start": "80",
        "end": "89",
        "prompt": "90",
        "video": "81",
        "seed": "84",
        "prefix": "83",
        "fps": "86",
    },
}

# Fun Control. Fast is the muted 4-step LoRA group; 20step is the default group.
# Canny is bypassed in the template, so the API graph wires GetVideoComponents
# straight into control_video. Whether the I2V 4-step LoRA keeps pose adherence
# on these weights is untested.
FUN_FAST_IDS = (
    "162",
    "163",
    "164",
    "165",
    "166",
    "167",
    "168",
    "169",
    "170",
    "171",
    "174",
    "175",
    "176",
    "177",
    "178",
    "179",
    "180",
    "181",
    "182",
)
FUN_STANDARD_IDS = (
    "90",
    "91",
    "92",
    "93",
    "94",
    "95",
    "96",
    "97",
    "98",
    "99",
    "100",
    "101",
    "102",
    "145",
    "156",
    "158",
    "160",
)
FUN_SLOTS = {
    "fast": {
        "image": "178",
        "control": "174",
        "components": "171",
        "prompt": "179",
        "video": "180",
        "seed": "169",
        "prefix": "170",
        "fps": "163",
    },
    "20step": {
        "image": "145",
        "control": "158",
        "components": "156",
        "prompt": "99",
        "video": "160",
        "seed": "96",
        "prefix": "98",
        "fps": "100",
    },
}
_VIDEO_SUFFIXES = {".mp4", ".webm", ".mkv", ".mov", ".gif"}
_FRAME_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}

# Summary columns. motion_median is T95 and stays "-" until a record has it.
SUMMARY_COLUMNS = (
    ("flicker_median", "flicker med"),
    ("flicker_p95", "flicker p95"),
    ("smeared", "smeared"),
    ("smear_cells", "smear cells"),
    ("drift_median", "drift med"),
    ("recolour_cells", "recolour"),
    ("desat_cells", "desat"),
    ("motion_median", "motion"),
)

from pipeline.src.assets.videos import clip_sheet  # noqa: E402
from pipeline.src.filter import banned_tags  # noqa: E402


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
    route: str
    end_still: Path | None
    control_video: Path | None = None


def length_frames(duration_s: float, fps: float) -> int:
    """Frames the graph's ``floor(a * b + 1)`` node produces from duration and fps."""
    return math.floor(duration_s * fps + 1)


def prompt_tag(sheet_id: str, prompt_file: Path) -> str:
    """Stem suffix so two prompts for one sheet do not share an output name.

    The sheet's own prompt file (``measured-cut.json``) adds nothing, so a
    single-take stem stays ``measured-cut_blade-ready_seed7_fast``.
    """
    stem = prompt_file.stem
    if stem == sheet_id:
        return ""
    prefix = f"{sheet_id}-"
    if stem.startswith(prefix):
        return stem[len(prefix) :]
    return stem


def take_stem(
    sheet_id: str,
    beat_id: str,
    seed: int,
    branch: str,
    prompt: str = "",
    route: str = "",
    guide: str = "",
) -> str:
    parts = [sheet_id, beat_id]
    if prompt:
        parts.append(prompt)
    if guide:
        parts.append(guide)
    if route:
        parts.append(route)
    parts.append(f"seed{seed}")
    parts.append(branch)
    return "_".join(parts)


def guide_tag(path: Path | None) -> str:
    """Stem piece so two guides for one beat do not share an output name."""
    if path is None:
        return ""
    if path.name in {"skeleton", "silhouette"}:
        return path.parent.name
    return path.stem if path.suffix else path.name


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


def flf_branch(graph: dict[str, Any], branch: str) -> dict[str, Any]:
    """The one FLF branch this take submits. The other SaveVideo stays out of the prompt."""
    ids = FLF_FAST_IDS if branch == "fast" else FLF_STANDARD_IDS
    missing = [node_id for node_id in ids if node_id not in graph]
    if missing:
        raise ValueError(f"FLF graph is missing {branch} nodes: {', '.join(missing)}")
    return {node_id: graph[node_id] for node_id in ids}


def fun_branch(graph: dict[str, Any], branch: str) -> dict[str, Any]:
    """The one Fun Control branch this take submits."""
    ids = FUN_FAST_IDS if branch == "fast" else FUN_STANDARD_IDS
    missing = [node_id for node_id in ids if node_id not in graph]
    if missing:
        raise ValueError(f"Fun Control graph is missing {branch} nodes: {', '.join(missing)}")
    return {node_id: graph[node_id] for node_id in ids}


def control_paths(path: Path) -> list[Path]:
    """A video file, one frame, or the frames in a directory, in name order."""
    if path.is_dir():
        frames = sorted(item for item in path.iterdir() if item.suffix.lower() in _FRAME_SUFFIXES)
        if not frames:
            raise ValueError(f"{path}: control_video directory has no png or jpeg frames")
        return frames
    if path.is_file() and path.suffix.lower() in _VIDEO_SUFFIXES | _FRAME_SUFFIXES:
        return [path]
    raise ValueError(f"control_video must be a video or a frame directory: {path}")


def splice_control_frames(
    graph: dict[str, Any], slots: dict[str, str], names: Sequence[str]
) -> dict[str, Any]:
    """Replace LoadVideo with one uploaded frame per LoadImage, batched in order.

    ``Wan22FunControlToVideo`` scales that batch to the take width and height.
    """
    if not names:
        raise ValueError("fun_control needs control frames")
    graph.pop(slots["control"], None)
    graph.pop(slots["components"], None)
    load_ids: list[str] = []
    for index, name in enumerate(names):
        node_id = f"9{index:03d}"
        graph[node_id] = {
            "inputs": {"image": name},
            "class_type": "LoadImage",
            "_meta": {"title": "Control frame"},
        }
        load_ids.append(node_id)
    current = load_ids[0]
    for offset, node_id in enumerate(load_ids[1:]):
        batch_id = f"91{offset:03d}"
        graph[batch_id] = {
            "inputs": {"image1": [current, 0], "image2": [node_id, 0]},
            "class_type": "ImageBatch",
            "_meta": {"title": "Control frames"},
        }
        current = batch_id
    graph[slots["video"]]["inputs"]["control_video"] = [current, 0]
    return graph


def apply_slots(
    graph: dict[str, Any],
    plan: PlannedTake,
    image_name: str,
    end_name: str | None = None,
    control_names: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Return a copy of `graph` with this take's image, prompt, size, seed, and toggle."""
    if plan.route == "fun_control":
        if not control_names:
            raise ValueError("fun_control needs a control video or frame directory")
        patched = json.loads(json.dumps(fun_branch(graph, plan.branch)))
        slots = FUN_SLOTS[plan.branch]
        patched[slots["image"]]["inputs"]["image"] = image_name
        patched[slots["prompt"]]["inputs"]["text"] = plan.prompt
        video = patched[slots["video"]]["inputs"]
        video["width"] = plan.width
        video["height"] = plan.height
        video["length"] = plan.length
        patched[slots["seed"]]["inputs"]["noise_seed"] = plan.seed
        patched[slots["prefix"]]["inputs"]["filename_prefix"] = plan.prefix
        patched[slots["fps"]]["inputs"]["fps"] = plan.fps
        if len(control_names) == 1 and Path(control_names[0]).suffix.lower() in _VIDEO_SUFFIXES:
            patched[slots["control"]]["inputs"]["file"] = control_names[0]
            return patched
        return splice_control_frames(patched, slots, control_names)
    if plan.route == "first_last_frame":
        if end_name is None:
            raise ValueError("first/last-frame needs an end image name")
        patched = json.loads(json.dumps(flf_branch(graph, plan.branch)))
        slots = FLF_SLOTS[plan.branch]
        patched[slots["start"]]["inputs"]["image"] = image_name
        patched[slots["end"]]["inputs"]["image"] = end_name
        patched[slots["prompt"]]["inputs"]["text"] = plan.prompt
        patched[slots["video"]]["inputs"]["width"] = plan.width
        patched[slots["video"]]["inputs"]["height"] = plan.height
        patched[slots["video"]]["inputs"]["length"] = plan.length
        patched[slots["seed"]]["inputs"]["noise_seed"] = plan.seed
        patched[slots["prefix"]]["inputs"]["filename_prefix"] = plan.prefix
        patched[slots["fps"]]["inputs"]["fps"] = plan.fps
        return patched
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
    prompt_file: Path | None = None,
    route: str | None = None,
    control_video: Path | None = None,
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
    chosen_prompt = prompt_dir / f"{sheet_id}.json" if prompt_file is None else prompt_file
    motion = _prompt_motion(chosen_prompt)
    reason = screen_motion(sheet_id, motion)
    if reason:
        raise ValueError(reason)
    sheet_route = data.get("route")
    if route == "fun_control":
        chosen_route = "fun_control"
    elif route == "flf" or (route is None and sheet_route == "first_last_frame"):
        chosen_route = "first_last_frame"
    elif route == "i2v" or (route is None and sheet_route == "local_i2v"):
        chosen_route = "local_i2v"
    else:
        raise ValueError(f"{sheet_id}: route {sheet_route!r} is not a local runner route")
    still = game / data["source"]["still"]
    if not still.is_file():
        raise ValueError(f"source still missing: {still}")
    end_rel = (data.get("source") or {}).get("end_still")
    end_still: Path | None = None
    if chosen_route == "first_last_frame":
        if not isinstance(end_rel, str) or not end_rel.strip():
            raise ValueError(f"{sheet_id}: first/last-frame needs source.end_still")
        end_still = game / end_rel
        if not end_still.is_file():
            raise ValueError(f"end still missing: {end_still}")
    if chosen_route == "fun_control":
        if control_video is None:
            raise ValueError(f"{sheet_id}: fun_control needs a control_video")
        if not control_video.exists():
            raise ValueError(f"control_video missing: {control_video}")
        control_paths(control_video)
    if width is None or height is None:
        fitted_w, fitted_h = frame_size(still)
        width = fitted_w if width is None else width
        height = fitted_h if height is None else height
    route_tag = {"first_last_frame": "flf", "fun_control": "fun"}.get(chosen_route, "")
    tag = guide_tag(control_video) if chosen_route == "fun_control" else ""
    stem = take_stem(
        sheet_id,
        beat.beat_id,
        chosen,
        branch,
        prompt_tag(sheet_id, chosen_prompt),
        route_tag,
        tag,
    )
    chosen_workflow = workflow_path
    if chosen_workflow is None:
        if chosen_route == "first_last_frame":
            chosen_workflow = FLF_WORKFLOW_PATH
        elif chosen_route == "fun_control":
            chosen_workflow = CONTROL_WORKFLOW_PATH
        else:
            chosen_workflow = WORKFLOW_PATH
    return PlannedTake(
        sheet_id=sheet_id,
        beat_id=beat.beat_id,
        seed=chosen,
        branch=branch,
        still=still,
        prompt=motion,
        prompt_file=chosen_prompt,
        width=width,
        height=height,
        duration_s=beat.duration_s,
        fps=beat.fps,
        length=length_frames(beat.duration_s, beat.fps),
        prefix=f"video/rp_{stem}",
        stem=stem,
        turbo=branch == "fast",
        workflow_path=chosen_workflow,
        out_dir=(OUT_ROOT if out_root is None else out_root) / sheet_id,
        route=chosen_route,
        end_still=end_still,
        control_video=control_video,
    )


def take_record_path(plan: PlannedTake) -> Path:
    return plan.out_dir / f"{plan.stem}.take.json"


def existing_outputs(plan: PlannedTake) -> list[Path]:
    names = [f"{plan.stem}{suffix}" for suffix in (".mp4", ".ogv", ".post.ogv", ".take.json")]
    return [path for name in names if (path := plan.out_dir / name).exists()]


def format_plan(plan: PlannedTake) -> str:
    turbo = "on" if plan.turbo else "off"
    lines = [
        (
            f"clip-run {plan.sheet_id}  beat={plan.beat_id}  seed={plan.seed}"
            f"  branch={plan.branch}  route={plan.route}"
        ),
        f"  still {plan.still}",
        f"  size {plan.width}x{plan.height}  fps={plan.fps:g}  duration_s={plan.duration_s:g}"
        f"  length=floor({plan.duration_s:g}*{plan.fps:g}+1)={plan.length}  turbo={turbo}",
        f"  prefix {plan.prefix}",
        f"  prompt {plan.prompt}",
        f"  out {plan.out_dir / (plan.stem + '.mp4')}",
        "  dry-run: not submitting, no GPU lock",
    ]
    if plan.control_video is not None or plan.route == "fun_control":
        if plan.control_video is not None:
            lines.insert(-1, f"  control_video {plan.control_video}")
        if plan.route == "fun_control":
            lines.insert(-1, "  4-step LoRA (fast branch) is untested with Fun Control")
        reason = control_block([plan])
        if reason:
            lines.insert(-1, f"  {reason}")
    if plan.end_still is not None:
        lines.insert(2, f"  end still {plan.end_still}")
    existing = existing_outputs(plan)
    if existing:
        lines.append("  dest exists; a real run would refuse to overwrite")
    return "\n".join(lines)


@dataclass(frozen=True)
class SweepItem:
    plan: PlannedTake
    status: str


@dataclass(frozen=True)
class SweepPlan:
    sweep_id: str
    items: list[SweepItem]
    estimates: dict[str, tuple[int, int]]
    estimates_note: str


def load_estimates(
    data: dict[str, Any], config_path: Path | None = None
) -> tuple[dict[str, tuple[int, int]], str]:
    """Minute ranges per branch. The plan file wins; otherwise the config file.

    The numbers are a planning range for the owner's 3090 Ti, not a measurement.
    """
    raw = data.get("estimates_min")
    source = config_path or ESTIMATES_PATH
    note = "plan estimates_min"
    if raw is None:
        raw = json.loads(source.read_text(encoding="utf-8"))
        note = _repo_path(source)
    if not isinstance(raw, dict):
        raise ValueError("sweep estimates must be an object")
    out: dict[str, tuple[int, int]] = {}
    for key in ("fast", "20step"):
        pair = raw.get(key)
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or not all(
                isinstance(item, int) and not isinstance(item, bool) and item >= 0 for item in pair
            )
        ):
            raise ValueError(f"estimate {key} must be [low, high] minutes")
        if pair[0] > pair[1]:
            raise ValueError(f"estimate {key}: low is above high")
        out[key] = (pair[0], pair[1])
    return out, note


def _control_path(cell_value: Any, override: Path | None) -> Path | None:
    """CLI override wins. A cell path is repo-relative unless it is absolute."""
    if override is not None:
        return override
    if cell_value is None:
        return None
    if not isinstance(cell_value, str) or not cell_value.strip():
        raise ValueError("sweep control_video must be a path string")
    path = Path(cell_value)
    return path if path.is_absolute() else REPO_ROOT / path


def _cell_list(cell: dict[str, Any], key: str) -> list[Any]:
    value = cell.get(key)
    if not isinstance(value, list) or not value:
        raise ValueError(f"sweep cell needs a non-empty {key} list")
    return value


def item_status(plan: PlannedTake) -> str:
    """skip when the take record exists; blocked when media would be overwritten."""
    if take_record_path(plan).is_file():
        return "skip"
    if existing_outputs(plan):
        return "blocked"
    return "pending"


def narrow_sweep(
    plan: SweepPlan, *, only_guide: str | None = None, fast_only: bool = False
) -> SweepPlan:
    """Drop takes the caller did not ask for. Raises when the filter matches nothing."""
    items = plan.items
    if only_guide:
        items = [item for item in items if guide_tag(item.plan.control_video) == only_guide]
        if not items:
            raise ValueError(f"no take in this sweep uses guide {only_guide!r}")
    if fast_only:
        items = [item for item in items if item.plan.branch == "fast"]
        if not items:
            raise ValueError("no fast branch in this sweep")
    return SweepPlan(plan.sweep_id, items, plan.estimates, plan.estimates_note)


def guide_is_approved(guide_id: str, rows: Sequence[dict[str, Any]], log: Path) -> bool:
    """True when an approved register row for this guide preview has an owner keep.

    A keep on the composite or on ``strip_skeleton.png`` counts. A guide with
    no register row is not approved.
    """
    from pipeline.src.assets.registry import verdict_export
    from pipeline.src.assets.videos import motion_sources

    latest = verdict_export.latest_per_path(verdict_export.load_verdicts(log))
    for row in rows:
        preview = str(row.get("preview", ""))
        if not preview or Path(preview).parent.name != guide_id:
            continue
        if row.get("status") != "approved":
            continue
        if motion_sources.preview_approved(row, log):
            return True
        strip = Path(preview).with_name("strip_skeleton.png").as_posix()
        verdict = latest.get(strip)
        if verdict is not None and verdict.get("verdict") == "keep":
            return True
    return False


def apply_guide_wait(
    plan: SweepPlan, *, log: Path, rows: Sequence[dict[str, Any]] | None = None
) -> SweepPlan:
    """Mark pending fun_control takes ``waiting`` until the owner keeps the guide.

    Skip and blocked stay as they are. Waiting is not an error and is not submitted.
    """
    from pipeline.src.assets.videos import motion_sources

    register = list(motion_sources.load_register()) if rows is None else list(rows)
    items: list[SweepItem] = []
    for item in plan.items:
        status = item.status
        if status == "pending" and item.plan.route == "fun_control":
            guide = guide_tag(item.plan.control_video)
            if not guide_is_approved(guide, register, log):
                status = "waiting"
        items.append(SweepItem(item.plan, status))
    return SweepPlan(plan.sweep_id, items, plan.estimates, plan.estimates_note)


def expand_sweep(
    path: Path,
    *,
    sheets_dir: Path | None = None,
    prompts_dir: Path | None = None,
    game_dir: Path | None = None,
    workflow_path: Path | None = None,
    out_root: Path | None = None,
    estimates_path: Path | None = None,
    control_video: Path | None = None,
    seeds: Sequence[int] | None = None,
) -> SweepPlan:
    """Cartesian product of each cell's prompts, seeds and branches. No GPU."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: sweep must be an object")
    if data.get("format") != "rp-clip-sweep@1":
        raise ValueError(f"{path}: format must be rp-clip-sweep@1")
    sweep_id = data.get("id")
    if not isinstance(sweep_id, str) or not sweep_id.strip():
        raise ValueError(f"{path}: sweep needs an id")
    cells = data.get("cells")
    if not isinstance(cells, list) or not cells:
        raise ValueError(f"{path}: sweep needs a cells list")
    prompt_dir = (TOOLS_DIR / "clips" / "prompts") if prompts_dir is None else prompts_dir
    estimates, note = load_estimates(data, estimates_path)
    items: list[SweepItem] = []
    for cell in cells:
        if not isinstance(cell, dict):
            raise ValueError("sweep cell must be an object")
        sheet = cell.get("sheet")
        if not isinstance(sheet, str) or not sheet:
            raise ValueError("sweep cell needs a sheet")
        beat = cell.get("beat")
        if beat is not None and not isinstance(beat, str):
            raise ValueError("sweep cell beat must be a string")
        for prompt_name in _cell_list(cell, "prompts"):
            if not isinstance(prompt_name, str) or not prompt_name:
                raise ValueError("sweep prompt names must be strings")
            prompt_path = prompt_dir / f"{prompt_name}.json"
            seed_values = list(seeds) if seeds is not None else _cell_list(cell, "seeds")
            for seed in seed_values:
                if isinstance(seed, bool) or not isinstance(seed, int):
                    raise ValueError("sweep seeds must be integers")
                for branch in _cell_list(cell, "branch"):
                    if branch not in ("fast", "20step"):
                        raise ValueError(f"sweep branch must be fast or 20step, got {branch!r}")
                    cell_route = cell.get("route", "sheet")
                    if cell_route not in ("sheet", "i2v", "flf", "fun_control"):
                        raise ValueError(
                            "sweep route must be sheet, i2v, flf or fun_control, "
                            f"got {cell_route!r}"
                        )
                    video = _control_path(cell.get("control_video"), control_video)
                    planned = plan_take(
                        sheet,
                        beat,
                        seed,
                        branch,
                        sheets_dir=sheets_dir,
                        prompts_dir=prompts_dir,
                        game_dir=game_dir,
                        workflow_path=workflow_path,
                        out_root=out_root,
                        prompt_file=prompt_path,
                        route=None if cell_route == "sheet" else cell_route,
                        control_video=video,
                    )
                    items.append(SweepItem(planned, item_status(planned)))
    return SweepPlan(sweep_id, items, estimates, note)


def estimate_span(plan: SweepPlan) -> tuple[int, int]:
    """Sum the config range over pending takes. Skipped and blocked add nothing."""
    low = high = 0
    for item in plan.items:
        if item.status != "pending":
            continue
        pair = plan.estimates[item.plan.branch]
        low += pair[0]
        high += pair[1]
    return low, high


def format_sweep(plan: SweepPlan, *, file_task: bool = True) -> str:
    pending = sum(item.status == "pending" for item in plan.items)
    skipped = sum(item.status == "skip" for item in plan.items)
    blocked = sum(item.status == "blocked" for item in plan.items)
    waiting = sum(item.status == "waiting" for item in plan.items)
    low, high = estimate_span(plan)
    fast = plan.estimates["fast"]
    slow = plan.estimates["20step"]
    lines = [
        (
            f"sweep {plan.sweep_id}  {len(plan.items)} take(s); "
            f"{skipped} skip; {blocked} blocked; {pending} pending; {waiting} waiting"
        ),
        f"  estimate {low}-{high} min for pending takes",
        (
            f"  per take: fast {fast[0]}-{fast[1]} min, "
            f"20step {slow[0]}-{slow[1]} min ({plan.estimates_note})"
        ),
        "  planning range, not a measurement",
    ]
    for item in plan.items:
        dest = item.plan.out_dir / f"{item.plan.stem}.mp4"
        lines.append(
            f"  {item.status:<8} {item.plan.stem}  route={item.plan.route}"
            f"  prompt={item.plan.prompt_file.name}"
        )
        lines.append(f"           {item.plan.width}x{item.plan.height}  {dest}")
        if item.status == "waiting":
            lines.append("           waiting for owner keep")
    out_root = plan.items[0].plan.out_dir.parent if plan.items else OUT_ROOT
    compare = summary_path(out_root, plan.sweep_id).with_name("compare.png")
    lines.append(f"  compare {compare}")
    lines.append("  compare is written after a real sweep, when an .ogv exists")
    if file_task:
        lines.append("  owner task: one task after the sweep, --by cursor")
    else:
        lines.append("  owner task: skipped (--no-task)")
    guided = [
        item.plan
        for item in plan.items
        if item.plan.control_video or item.plan.route == "fun_control"
    ]
    if guided:
        shown = next((item.control_video for item in guided if item.control_video), None)
        if shown is not None:
            lines.append(f"  control_video {shown}")
        if any(item.route == "fun_control" for item in guided):
            lines.append("  4-step LoRA (fast branch) is untested with Fun Control")
            runnable: list[str] = []
            for item in plan.items:
                if item.status != "pending" or item.plan.route != "fun_control":
                    continue
                guide = guide_tag(item.plan.control_video)
                if guide and guide not in runnable:
                    runnable.append(guide)
            lines.append("  would run: " + (", ".join(runnable) if runnable else "(none)"))
        reason = control_block(guided)
        if reason:
            lines.append(f"  {reason}")
    lines.append("  dry-run: not submitting, no GPU lock")
    return "\n".join(lines)


def summary_path(out_root: Path, sweep_id: str) -> Path:
    return out_root / "sweeps" / sweep_id / "summary.md"


def _metric_cell(metrics: dict[str, Any], key: str) -> str:
    if key not in metrics:
        return "-"
    value = metrics[key]
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def verdict_words(log: Path | None = None) -> dict[str, str]:
    """Owner verdict word per ``<sheet>/<stem>.ogv``, from the dashboard log.

    A missing log yields an empty map. The summary prints ``-`` for those rows.
    """
    from pipeline.src.assets.registry import verdict_export

    path = verdict_export.default_log() if log is None else log
    rows = verdict_export.latest_per_ogv(verdict_export.load_verdicts(path))
    return {rel: str(row.get("verdict") or "-") for rel, row in rows.items()}


def write_summary(plan: SweepPlan, out_root: Path, *, verdict_log: Path | None = None) -> Path:
    """One table. Motion stays '-' until a take record carries motion_median.

    The verdict column is the owner's word from the verdict log (keep, maybe,
    reject), or '-' when that take has no log row.
    """
    words = verdict_words(verdict_log)
    header = ["take", "status", "verdict", *[label for _key, label in SUMMARY_COLUMNS]]
    rows = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for item in plan.items:
        record_file = take_record_path(item.plan)
        status = item.status
        metrics: dict[str, Any] = {}
        if record_file.is_file():
            payload = json.loads(record_file.read_text(encoding="utf-8"))
            raw = payload.get("metrics") if isinstance(payload, dict) else None
            if isinstance(raw, dict):
                metrics = raw
            if status == "pending":
                status = "done"
        rel = f"{item.plan.out_dir.name}/{item.plan.stem}.ogv"
        cells = [item.plan.stem, status, words.get(rel, "-")]
        cells.extend(_metric_cell(metrics, key) for key, _label in SUMMARY_COLUMNS)
        rows.append("| " + " | ".join(cells) + " |")
    dest = summary_path(out_root, plan.sweep_id)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return dest


def control_block(plans: Sequence[PlannedTake]) -> str | None:
    """Why these takes must not submit. None when every guide is a fun_control take.

    A control video on an image-to-video or first/last-frame take is refused so
    the guide is not silently ignored. A missing API graph is refused too.
    """
    needs = [plan for plan in plans if plan.route == "fun_control" or plan.control_video]
    if not needs:
        return None
    shown = next((plan.control_video for plan in needs if plan.control_video), None)
    if not CONTROL_WORKFLOW_PATH.is_file():
        return (
            f"control_video is set ({shown}) but no control workflow is vendored "
            f"(expected {_repo_path(CONTROL_WORKFLOW_PATH)}). Not submitting."
        )
    missing = [plan for plan in plans if plan.route == "fun_control" and plan.control_video is None]
    if missing:
        return f"{missing[0].stem}: fun_control needs a control_video. Not submitting."
    stray = [
        plan for plan in plans if plan.control_video is not None and plan.route != "fun_control"
    ]
    if stray:
        return (
            f"control_video is set ({stray[0].control_video}) but the route is {stray[0].route}, "
            "not fun_control. Not submitting."
        )
    return None


def list_open(clips_root: Path, log: Path | None = None) -> list[str]:
    """``.ogv`` paths under ``clips_root`` that have no row in the verdict log."""
    judged = set(verdict_words(log))
    if not clips_root.is_dir():
        return []
    open_takes: list[str] = []
    for path in sorted(clips_root.rglob("*.ogv")):
        rel = path.relative_to(clips_root).as_posix()
        if rel not in judged:
            open_takes.append(rel)
    return open_takes


def group_open(clips_root: Path, log: Path | None = None) -> dict[str, list[str]]:
    """Unjudged takes from `list_open` grouped by sheet dir (T203 backlog summary).

    ``strike/x.ogv`` -> group ``strike``; a top-level take lands in ``.``.
    Groups are sorted; takes keep the sorted order inside each group.
    """
    groups: dict[str, list[str]] = {}
    for rel in list_open(clips_root, log):
        group = rel.split("/", 1)[0] if "/" in rel else "."
        groups.setdefault(group, []).append(rel)
    return dict(sorted(groups.items()))


def write_compare_sheets(plan: SweepPlan, out_root: Path) -> list[Path]:
    """One contact sheet per source still, next to the sweep summary.

    Takes with no ``.ogv`` are left out. An empty sweep writes nothing.
    """
    from pipeline.src.assets.videos import clip_compare

    grouped: dict[Path, list[PlannedTake]] = {}
    for item in plan.items:
        ogv = item.plan.out_dir / f"{item.plan.stem}.ogv"
        if ogv.is_file():
            grouped.setdefault(item.plan.still, []).append(item.plan)
    if not grouped:
        return []
    folder = summary_path(out_root, plan.sweep_id).parent
    folder.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    single = len(grouped) == 1
    for still, takes in grouped.items():
        name = "compare.png" if single else f"compare-{takes[0].sheet_id}.png"
        dest = folder / name
        strips = [guide_strip(take.control_video) for take in takes]
        clip_compare.compare(
            [take.out_dir / f"{take.stem}.ogv" for take in takes],
            still,
            dest,
            labels=[take.stem for take in takes],
            strips=strips if any(strips) else None,
        )
        written.append(dest)
    return written


def _prompt_tests(path: Path) -> str:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    text = data.get("tests") if isinstance(data, dict) else None
    return text.strip() if isinstance(text, str) else ""


def task_description(plan: SweepPlan, sheets: Sequence[Path]) -> str:
    """The owner task body: the takes, the strip, and each prompt's tests line."""
    lines = [f"Sweep {plan.sweep_id}."]
    for sheet in sheets:
        lines.append(f"Compare sheet: {sheet.name}")
    lines.append("Takes:")
    for item in plan.items:
        ogv = item.plan.out_dir / f"{item.plan.stem}.ogv"
        if ogv.is_file():
            lines.append(f"- {item.plan.stem}")
    seen: list[str] = []
    for item in plan.items:
        text = _prompt_tests(item.plan.prompt_file)
        if text and text not in seen:
            seen.append(text)
            lines.append(f"tests: {text}")
    return "\n".join(lines)


def _task_item(path: Path, worktree: str) -> str:
    rel = path.resolve().relative_to(REPO_ROOT.resolve())
    return f"{worktree}:{rel.as_posix()}"


def file_owner_task(
    plan: SweepPlan,
    sheets: Sequence[Path],
    *,
    worktree: str = "main",
) -> str:
    """One dashboard task for this sweep. ``--by cursor``. Returns the CLI stdout."""
    items: list[str] = []
    for sheet in sheets:
        items.append(_task_item(sheet, worktree))
    for item in plan.items:
        ogv = item.plan.out_dir / f"{item.plan.stem}.ogv"
        if ogv.is_file():
            items.append(_task_item(ogv, worktree))
    where = f"Review / clips / sweeps / {plan.sweep_id}"
    command = [
        sys.executable,
        "-m",
        "src.main",
        "task",
        "add",
        "--title",
        f"Review {plan.sweep_id} clip batch",
        "--description",
        task_description(plan, sheets),
        "--where",
        where,
        "--by",
        "cursor",
    ]
    for ref in items:
        command.extend(["--item", ref])
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "control")
    result = subprocess.run(
        command,
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(detail or "task add failed")
    return result.stdout.strip()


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
def gpu_lock(path: Path, plan: PlannedTake, *, sweep_id: str | None = None):
    """Hold the one-generator lock. A lock whose pid is dead is replaced."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload_data: dict[str, Any] = {
        "pid": os.getpid(),
        "sheet": plan.sheet_id,
        "beat": plan.beat_id,
        "seed": plan.seed,
        "branch": plan.branch,
    }
    if sweep_id is not None:
        payload_data["sweep"] = sweep_id
    payload = json.dumps(payload_data)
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
    """ffmpeg command for the engine file — delegated to ogv_encode (T90): libtheora -q:v 8 -an."""
    return ogv_encode.ogv_argv(mp4, ogv)


def convert_mp4_to_ogv(mp4: Path, ogv: Path, *, loop_crossfade: int = 0) -> list[str]:
    if loop_crossfade:
        ogv_encode.crossfade_mp4(mp4, loop_crossfade)
    return ogv_encode.convert_mp4_to_ogv(mp4, ogv)


WAIVER_NOTE = "owner passed --owner-waives-keep"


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


def _rewrite_uploaded(graph: dict[str, Any], names: dict[str, str]) -> None:
    """Replace local filenames with the names ComfyUI assigned on upload."""
    for node in graph.values():
        inputs = node.get("inputs") or {}
        for key, value in inputs.items():
            if isinstance(value, str) and value in names:
                inputs[key] = names[value]


def run_on_comfy(
    base_url: str,
    graph: dict[str, Any],
    still: Path,
    dest_mp4: Path,
    *,
    end_still: Path | None = None,
    start_node: str = IMAGE_NODE,
    end_node: str | None = None,
    control_files: Sequence[Path] | None = None,
) -> str:
    """Upload the still, submit the patched prompt, and copy the mp4 to `dest_mp4`.

    Control frames use the same upload call as the still. A video is one file
    for ``LoadVideo``. A frame directory is one image per frame.
    """
    uploaded = {still.name: upload_image(base_url, still)}
    graph[start_node]["inputs"]["image"] = uploaded[still.name]
    if end_still is not None:
        if end_node is None:
            raise ValueError("first/last-frame needs an end image node")
        uploaded[end_still.name] = upload_image(base_url, end_still)
        graph[end_node]["inputs"]["image"] = uploaded[end_still.name]
    if control_files:
        for path in control_files:
            uploaded[path.name] = upload_image(base_url, path)
        _rewrite_uploaded(graph, uploaded)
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
        clip_metrics = importlib.import_module("pipeline.src.assets.videos.clip_metrics")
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
        "motion_median",
    ):
        if hasattr(score, key):
            value = getattr(score, key)
            payload[key] = round(value, 2) if isinstance(value, float) else value
    return payload


def _game_relative(path: Path) -> str:
    """Path under ``game/`` (``art/concepts/...``), as a sheet ``source.end_still`` writes it."""
    parts = path.resolve().parts
    if "game" in parts:
        i = len(parts) - 1 - parts[::-1].index("game")
        return "/".join(parts[i + 1 :])
    return path.name


def _repo_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _path_sha256(path: Path) -> str:
    """sha256 of a file, or of a directory's files in name order."""
    if path.is_file():
        return sha256_file(path)
    digest = hashlib.sha256()
    files = sorted(item for item in path.iterdir() if item.is_file())
    for item in files:
        digest.update(item.name.encode())
        digest.update(item.read_bytes())
    return digest.hexdigest()


def _guide_root(control: Path) -> Path:
    if control.name in {"skeleton", "silhouette"} or not control.is_dir():
        return control.parent
    return control


def _guide_manifest(control: Path) -> dict[str, Any] | None:
    path = _guide_root(control) / "guide.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def fun_control_fields(control: Path) -> dict[str, Any]:
    """Provenance a fun_control take record stores for its guide.

    ``guide`` is the preview id, the licensed source file, the source-frame
    window, and that file's sha256, read from ``guide.json`` when it sits next
    to the frames. ``motion_source`` is the register id (``cmu-<clip>``).
    """
    fields: dict[str, Any] = {
        "control_video": _repo_path(control),
        "control_video_sha256": _path_sha256(control),
        "control_generator": {"name": "pose_from_bvh.py"},
    }
    manifest = _guide_manifest(control)
    if not manifest:
        return fields
    source = manifest.get("source_bvh")
    window = manifest.get("window_frames")
    sha = manifest.get("source_sha256")
    label = manifest.get("label")
    source_path = Path(source) if isinstance(source, str) and source else None
    if (
        isinstance(label, str)
        and label.strip()
        and source_path is not None
        and isinstance(sha, str)
        and isinstance(window, list)
        and len(window) == 2
        and len(sha) == 64
        and all(char in "0123456789abcdef" for char in sha)
    ):
        fields["guide"] = {
            "id": label.strip(),
            "source_file": _repo_path(source_path),
            "window": [int(window[0]), int(window[1])],
            "sha256": sha,
        }
        fields["motion_source"] = f"cmu-{source_path.stem}"
    return fields


def guide_strip(control: Path | None) -> Path | None:
    """The skeleton contact strip that belongs above this take, if it was rendered."""
    if control is None:
        return None
    strip = _guide_root(control) / "strip_skeleton.png"
    return strip if strip.is_file() else None


def take_record(
    plan: PlannedTake,
    graph: dict[str, Any],
    *,
    prompt_id: str,
    mp4: Path,
    ogv: Path,
    ffmpeg: list[str],
    metrics: dict[str, Any],
    gpu_wall_s: float | None = None,
    owner_waives_keep: bool = False,
    waiver_date: str | None = None,
    loop_crossfade: int = 0,
    post: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One rendered take. Field list matches the T90 take-record brief (clips/_take.schema.json)."""
    record = {
        "format": "rp-take-record@1",
        "sheet_id": plan.sheet_id,
        "beat": plan.beat_id,
        "seed": plan.seed,
        "route": plan.route,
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
    if plan.end_still is not None:
        record["end_still"] = _game_relative(plan.end_still)
        record["end_still_sha256"] = sha256_file(plan.end_still)
    if plan.route == "fun_control" and plan.control_video is not None:
        record.update(fun_control_fields(plan.control_video))
    if gpu_wall_s is not None:
        record["gpu_wall_s"] = round(gpu_wall_s, 3)
    if owner_waives_keep:
        record["owner_waives_keep"] = {
            "date": waiver_date or date.today().isoformat(),
            "note": WAIVER_NOTE,
        }
    if loop_crossfade:
        record["loop_crossfade"] = loop_crossfade
    if post is not None:
        record["post"] = post
    return record


def _render(
    plan: PlannedTake,
    graph: dict[str, Any],
    *,
    base_url: str,
    owner_waives_keep: bool = False,
    loop_crossfade: int = 0,
    post: str | None = None,
) -> Path:
    mp4 = plan.out_dir / f"{plan.stem}.mp4"
    ogv = plan.out_dir / f"{plan.stem}.ogv"
    record_path = take_record_path(plan)
    end_name = None if plan.end_still is None else plan.end_still.name
    frames: list[Path] | None = None
    if plan.route == "fun_control":
        if plan.control_video is None:
            raise ValueError(f"{plan.sheet_id}: fun_control needs a control_video")
        frames = control_paths(plan.control_video)
    control_names = None if frames is None else [path.name for path in frames]
    patched = apply_slots(
        graph, plan, image_name=plan.still.name, end_name=end_name, control_names=control_names
    )
    started = time.perf_counter()
    if plan.route == "first_last_frame":
        slots = FLF_SLOTS[plan.branch]
        prompt_id = run_on_comfy(
            base_url,
            patched,
            plan.still,
            mp4,
            end_still=plan.end_still,
            start_node=slots["start"],
            end_node=slots["end"],
        )
    elif plan.route == "fun_control":
        slots = FUN_SLOTS[plan.branch]
        prompt_id = run_on_comfy(
            base_url,
            patched,
            plan.still,
            mp4,
            start_node=slots["image"],
            control_files=frames,
        )
    else:
        prompt_id = run_on_comfy(base_url, patched, plan.still, mp4)
    gpu_wall_s = time.perf_counter() - started
    ffmpeg = convert_mp4_to_ogv(mp4, ogv, loop_crossfade=loop_crossfade)
    post_record = None
    if post:
        post_path = ogv_encode.post_ogv_path(ogv)
        post_argv = ogv_encode.convert_post(mp4, post_path, post)
        post_record = {
            "name": post,
            "ogv": post_path.name,
            "ogv_sha256": sha256_file(post_path),
            "ffmpeg": post_argv,
        }
    metrics = score_take_metrics(ogv, plan.still)
    record = take_record(
        plan,
        patched,
        prompt_id=prompt_id,
        mp4=mp4,
        ogv=ogv,
        ffmpeg=ffmpeg,
        metrics=metrics,
        gpu_wall_s=gpu_wall_s,
        owner_waives_keep=owner_waives_keep,
        loop_crossfade=loop_crossfade,
        post=post_record,
    )
    record_path.parent.mkdir(parents=True, exist_ok=True)
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record_path


def execute(
    plan: PlannedTake,
    graph: dict[str, Any],
    *,
    base_url: str,
    lock_path: Path,
    already_locked: bool = False,
    owner_waives_keep: bool = False,
    loop_crossfade: int = 0,
    post: str | None = None,
) -> Path:
    """Submit one take. Caller has already required --owner-go.

    ``already_locked`` is for a sweep that holds the GPU lock across the batch.
    """
    existing = existing_outputs(plan)
    if existing:
        raise ValueError(f"refusing to overwrite {existing[0]}")
    if already_locked:
        return _render(
            plan,
            graph,
            base_url=base_url,
            owner_waives_keep=owner_waives_keep,
            loop_crossfade=loop_crossfade,
            post=post,
        )
    with gpu_lock(lock_path, plan):
        return _render(
            plan,
            graph,
            base_url=base_url,
            owner_waives_keep=owner_waives_keep,
            loop_crossfade=loop_crossfade,
            post=post,
        )


def execute_sweep(
    plan: SweepPlan,
    graph: dict[str, Any],
    *,
    base_url: str,
    lock_path: Path,
    out_root: Path,
    file_task: bool = True,
    worktree: str = "main",
    owner_waives_keep: bool = False,
    loop_crossfade: int = 0,
    post: str | None = None,
) -> Path:
    """Run pending takes under one lock. Records already on disk are left alone.

    The summary is written even when a later take fails, so a resume can see
    which rows finished. A compare sheet and one owner task follow when an
    ``.ogv`` exists. ``file_task=False`` still writes the sheet.
    """
    blocked = control_block([item.plan for item in plan.items])
    if blocked:
        raise ValueError(blocked)
    pending = [item for item in plan.items if item.status == "pending"]
    written: Path | None = None
    try:
        if pending:
            with gpu_lock(lock_path, pending[0].plan, sweep_id=plan.sweep_id):
                for item in pending:
                    take_graph = graph
                    if item.plan.workflow_path.is_file():
                        take_graph = load_workflow(item.plan.workflow_path)
                    execute(
                        item.plan,
                        take_graph,
                        base_url=base_url,
                        lock_path=lock_path,
                        already_locked=True,
                        owner_waives_keep=owner_waives_keep,
                        loop_crossfade=loop_crossfade,
                        post=post,
                    )
    finally:
        written = write_summary(plan, out_root)
    sheets = write_compare_sheets(plan, out_root)
    if file_task and sheets:
        print(file_owner_task(plan, sheets, worktree=worktree))
    return written


def _print_loop(n: int) -> None:
    if n > 0:
        print(f"  loop crossfade: last {n} frames blend into frame 0")


def _print_post(name: str | None) -> None:
    if name:
        print(f"  post: {name} writes <stem>.post.ogv; raw ogv kept")


def parse_seed_list(text: str | None) -> list[int] | None:
    """Comma-separated seeds. None leaves the sweep file's own list."""
    if text is None:
        return None
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if not parts:
        raise ValueError("--seed-list needs at least one seed")
    seeds: list[int] = []
    for part in parts:
        if not part.isdigit():
            raise ValueError(f"--seed-list values must be integers, got {part!r}")
        seeds.append(int(part))
    return seeds


def _refuse_without_go() -> int:
    print(
        "clip_run: refused. Pass --dry-run to plan, or --owner-go to submit. "
        "Generation without owner-go is not run.",
        file=sys.stderr,
    )
    return 2


def _main_sheet(args: argparse.Namespace) -> int:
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
            control_video=args.control_video,
            route=args.route,
        )
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(format_plan(planned))
        _print_loop(args.loop_crossfade)
        _print_post(ogv_encode.resolve_post(args.post))
        return _print_control_block([planned])
    if _print_control_block([planned]):
        return 2
    graph = load_workflow(planned.workflow_path)
    lock = args.lock_file or LOCK_PATH
    try:
        record = execute(
            planned,
            graph,
            base_url=args.base_url.rstrip("/"),
            lock_path=lock,
            owner_waives_keep=args.owner_waives_keep,
            loop_crossfade=args.loop_crossfade,
            post=ogv_encode.resolve_post(args.post),
        )
    except LockHeld as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError, urllib.error.URLError, KeyError, ValueError) as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 1
    print(f"clip_run: wrote {record}")
    return 0


def _print_control_block(plans: Sequence[PlannedTake]) -> int:
    reason = control_block(plans)
    if reason is None:
        return 0
    print(f"clip_run: {reason}", file=sys.stderr)
    return 2


def _main_list_open(args: argparse.Namespace) -> int:
    root = OUT_ROOT if args.clips_root is None else args.clips_root
    open_takes = list_open(root, args.verdict_log)
    for rel in open_takes:
        print(f"open {rel}")
    print(f"{len(open_takes)} open")
    return 0


def _main_list_unjudged(args: argparse.Namespace) -> int:
    # T203: grouped unjudged-backlog summary for the owner (clips list --unjudged)
    root = OUT_ROOT if args.clips_root is None else args.clips_root
    groups = group_open(root, args.verdict_log)
    total = sum(len(takes) for takes in groups.values())
    print(f"unjudged: {total} take(s) in {len(groups)} group(s)")
    for group, takes in groups.items():
        print(f"  {group}/ ({len(takes)})")
        for rel in takes:
            print(f"    {rel}")
    return 0


def _main_sweep(args: argparse.Namespace) -> int:
    out_root = OUT_ROOT if args.out_root is None else args.out_root
    try:
        plan = expand_sweep(
            args.sweep,
            workflow_path=args.workflow,
            out_root=out_root,
            control_video=args.control_video,
            seeds=parse_seed_list(args.seed_list),
        )
        plan = narrow_sweep(plan, only_guide=args.only_guide, fast_only=args.fast_only)
        from pipeline.src.assets.registry import verdict_export

        log = args.verdict_log if args.verdict_log is not None else verdict_export.default_log()
        if not args.owner_waives_keep:
            plan = apply_guide_wait(plan, log=log)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 2
    plans = [item.plan for item in plan.items]
    if args.dry_run:
        print(format_sweep(plan, file_task=not args.no_task))
        _print_loop(args.loop_crossfade)
        _print_post(ogv_encode.resolve_post(args.post))
        return _print_control_block(plans)
    if _print_control_block(plans):
        return 2
    graph = load_workflow(plan.items[0].plan.workflow_path if plan.items else args.workflow)
    lock = args.lock_file or LOCK_PATH
    try:
        summary = execute_sweep(
            plan,
            graph,
            base_url=args.base_url.rstrip("/"),
            lock_path=lock,
            out_root=out_root,
            file_task=not args.no_task,
            owner_waives_keep=args.owner_waives_keep,
            loop_crossfade=args.loop_crossfade,
            post=ogv_encode.resolve_post(args.post),
        )
    except LockHeld as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError, urllib.error.URLError, KeyError, ValueError) as exc:
        print(f"clip_run: {exc}", file=sys.stderr)
        return 1
    print(f"clip_run: wrote {summary}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", default=None)
    parser.add_argument("--sweep", type=Path, default=None)
    parser.add_argument("--beat", default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--branch", choices=("fast", "20step"), default="fast")
    parser.add_argument(
        "--route",
        choices=("i2v", "flf", "fun_control"),
        default=None,
        help="override the sheet route for this beat. fun_control needs --control-video.",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--owner-waives-keep",
        action="store_true",
        help="owner said to generate before a guide preview keep; skips the waiting gate",
    )
    parser.add_argument(
        "--only-guide",
        default=None,
        help="fun_control sweep: keep only takes whose guide id matches",
    )
    parser.add_argument(
        "--fast-only",
        action="store_true",
        help="sweep: drop the 20-step branch",
    )
    parser.add_argument(
        "--owner-go",
        action="store_true",
        help="required to submit. Dry-run does not need it and does not submit.",
    )
    parser.add_argument(
        "--loop-crossfade",
        type=int,
        default=0,
        help="blend the last N frames of the mp4 into frame 0 before the ogv encode",
    )
    parser.add_argument(
        "--post",
        choices=("off", "denoise", "hqdn3d", "nlmeans"),
        default="off",
        help="CPU denoise written to <stem>.post.ogv; the raw ogv is kept. Default off.",
    )
    parser.add_argument(
        "--seed-list",
        default=None,
        help="sweep only: comma-separated seeds that replace the plan's seeds",
    )
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("--height", type=int, default=None)
    parser.add_argument("--workflow", type=Path, default=None)
    parser.add_argument("--lock-file", type=Path, default=None)
    parser.add_argument("--out-root", type=Path, default=None)
    parser.add_argument("--base-url", default=os.environ.get("COMFYUI_URL", DEFAULT_BASE))
    parser.add_argument(
        "--list-open",
        action="store_true",
        help="print takes under the clips root that have no owner verdict yet",
    )
    parser.add_argument(
        "--unjudged",
        action="store_true",
        help="like --list-open, but print the unjudged backlog grouped by sheet (T203)",
    )
    parser.add_argument("--clips-root", type=Path, default=None)
    parser.add_argument("--verdict-log", type=Path, default=None)
    parser.add_argument(
        "--no-task",
        action="store_true",
        help="after a sweep, still write the compare sheet but do not file an owner task",
    )
    parser.add_argument(
        "--control-video",
        type=Path,
        default=None,
        help="video file or frame directory. A fun_control take requires it.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.list_open or args.unjudged:
        if args.sheet or args.sweep:
            print("clip_run: --list-open/--unjudged takes no --sheet/--sweep", file=sys.stderr)
            return 2
        handler = _main_list_unjudged if args.unjudged else _main_list_open
        return handler(args)
    if args.loop_crossfade < 0 or (args.sheet is None) == (args.sweep is None):
        if args.loop_crossfade < 0:
            print("clip_run: --loop-crossfade must be 0 or more", file=sys.stderr)
        else:
            print("clip_run: pass exactly one of --sheet or --sweep", file=sys.stderr)
        return 2
    if not args.dry_run and not args.owner_go:
        return _refuse_without_go()
    if args.sweep is not None:
        return _main_sweep(args)
    return _main_sheet(args)


if __name__ == "__main__":
    sys.exit(main())
