"""Research runs: list and inspect style-lab run folders, serve their images, record SFW
checks, and launch new experiments through ``harness/src/style_lab/exp.py``.

Roots come from the environment (never hard-coded home paths):

- ``ROGUE_PLAY_RESEARCH_RUNS``: run folders, default ``<repo>/temp/ref-frames/runs``.
- ``ROGUE_PLAY_REF_FRAMES``: reference frames, default ``<repo>/temp/ref-frames``.
- ``ROGUE_PLAY_STYLE_PYTHON``: the python that runs the experiment, default ``python3``.
- ``COMFYUI_URL``: ComfyUI, default ``http://127.0.0.1:8188``. Launching refuses with 503
  when ``GET /system_stats`` does not answer.

The launcher is an in-process queue with one worker thread: one job at a time. The
worker holds ``<runs root>/_claude_lab/gpu.lock`` (``fcntl.flock`` LOCK_EX) for the whole
render and score, and tells ``exp.py`` it already holds it (``ROGUE_PLAY_GPU_LOCK_HELD=1``).
"""

from __future__ import annotations

import argparse
import collections
import fcntl
import json
import os
import queue
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from pathlib import Path

from src.artlab.jobs import JobError, repo_root

DEV_SHOTS = ("dev1_cap", "dev2_bucket", "dev3_gym", "dev4_behind", "dev5_cheer_stand",
             "dev6_cheer_shock", "dev7_bikini_up", "dev8_closeup")
METRICS = ("composite_score", "dino_style_cos", "siglip_cos", "dino_cos", "cel_low_zdist")
LAB_DIR = "_claude_lab"
DEFAULT_BASE = "_dev8_sfw_baseline_v2_20261130"

_RUN_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_IMAGE_FILE = re.compile(r"^[A-Za-z0-9_.-]+\.png$")
_GRAPH_FILE = re.compile(r"^[A-Za-z0-9_.-]+\.json$")
_SHOT = re.compile(r"^[A-Za-z0-9_]{1,64}$")
_AGENT = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
_EXP_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_AGENT_RUN = re.compile(r"^_agent_(gemini_[a-c]|[a-z0-9]+)_")
_SCORE_FILES = {"dev": "score_dev_sfw.json", "eval": "score_eval_sfw.json"}
_NOTE_FILES = ("SFW_NOTE.txt", "SUPERSEDED.txt")


# --------------------------------------------------------------------- config

def runs_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_RESEARCH_RUNS", "").strip()
    return (Path(raw).expanduser() if raw else repo_root() / "temp" / "ref-frames" / "runs").resolve()


def ref_root() -> Path:
    raw = os.environ.get("ROGUE_PLAY_REF_FRAMES", "").strip()
    return (Path(raw).expanduser() if raw else repo_root() / "temp" / "ref-frames").resolve()


def style_python() -> str:
    return os.environ.get("ROGUE_PLAY_STYLE_PYTHON", "").strip() or "python3"


def comfy_url() -> str:
    return (os.environ.get("COMFYUI_URL", "").strip() or "http://127.0.0.1:8188").rstrip("/")


def gpu_lock_path() -> Path:
    return runs_root() / LAB_DIR / "gpu.lock"


# --------------------------------------------------------------------- helpers

def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def run_dir(name: str, *, must_exist: bool = True) -> Path:
    if not isinstance(name, str) or not _RUN_NAME.fullmatch(name) or name in {LAB_DIR, "jobs"} or ".." in name:
        raise JobError("bad run name", 400)
    root = runs_root()
    path = root / name
    if not _inside(path, root) or path.resolve().parent != root:
        raise JobError("bad run name", 400)
    if must_exist and not path.is_dir():
        raise JobError(f"no run {name!r}", 404)
    return path


def _images_dir(run: Path) -> Path | None:
    for sub in ("images", "sfw"):
        if (run / sub).is_dir():
            return run / sub
    return None


def _full16_dir(run: Path) -> Path | None:
    for sub in ("full16", "full16_images"):
        if (run / sub).is_dir():
            return run / sub
    return None


def _pngs(folder: Path | None) -> list[str]:
    if folder is None:
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_file() and _IMAGE_FILE.fullmatch(p.name))


def _shot_of(file: str) -> str:
    return file[:-4].rsplit("_s", 1)[0] if file.endswith(".png") else file


def _change(run: Path) -> str | None:
    try:
        text = (run / "change.txt").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    lines = [ln for ln in text.splitlines() if not re.match(r"^\s*#?\s*BASE\s*=", ln)]
    return "\n".join(lines).strip() or None


def _base(run: Path, summary: dict | None) -> str | None:
    if isinstance(summary, dict) and isinstance(summary.get("base"), str) and summary["base"]:
        return summary["base"]
    try:
        for line in (run / "change.txt").read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*#?\s*BASE\s*=\s*(\S+)\s*$", line)
            if m:
                return m.group(1)
    except (OSError, UnicodeError):
        pass
    for name in ("config_used.json", "config.json"):
        data = _load_json(run / name)
        if isinstance(data, dict):
            for key in ("BASE", "base", "_base"):
                if isinstance(data.get(key), str) and data[key]:
                    return data[key]
    return None


def _config(run: Path) -> dict | None:
    for name in ("config.json", "config_used.json", "baseline_config.json"):
        data = _load_json(run / name)
        if isinstance(data, dict):
            return data
    return None


def _shots(run: Path, summary: dict | None, images: list[str], config: dict | None) -> str | None:
    if isinstance(summary, dict) and isinstance(summary.get("shots"), str):
        return summary["shots"]
    if not images:
        return None
    rendered = sorted({_shot_of(f) for f in images})
    every = set(config["shots"]) if isinstance(config, dict) and isinstance(config.get("shots"), dict) else set(DEV_SHOTS)
    if set(rendered) >= every:
        return "all"
    return ",".join(rendered)


def _score_pair(summary: dict | None, run: Path, split: str) -> dict | None:
    if isinstance(summary, dict) and isinstance(summary.get(split), dict):
        pair = summary[split].get("composite_score")
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            b, v = pair
            delta = round(v - b, 4) if isinstance(b, (int, float)) and isinstance(v, (int, float)) else None
            return {"base": b, "value": v, "delta": delta}
    score = _load_json(run / _SCORE_FILES[split])
    if isinstance(score, dict) and isinstance(score.get("composite_score"), (int, float)):
        return {"base": None, "value": score["composite_score"], "delta": None}
    return None


def _sfw_map(run: Path) -> dict:
    data = _load_json(run / "sfw_checked.json")
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, bool)}


def _is_run(path: Path) -> bool:
    if not path.is_dir() or path.name == LAB_DIR or not _RUN_NAME.fullmatch(path.name):
        return False
    return (path / "config.json").is_file() or any(path.glob("score*.json"))


# --------------------------------------------------------------------- read API

def list_runs(prefix: str = "") -> dict:
    root = runs_root()
    runs = []
    if root.is_dir():
        for path in sorted(root.iterdir(), key=lambda p: p.name):
            if prefix and not path.name.startswith(prefix):
                continue
            if not _is_run(path):
                continue
            summary = _load_json(path / "summary.json")
            summary = summary if isinstance(summary, dict) else None
            images = _pngs(_images_dir(path))
            sfw = _sfw_map(path)
            m = _AGENT_RUN.match(path.name)
            runs.append({
                "name": path.name,
                "agent": m.group(1) if m else None,
                "change": _change(path),
                "shots": _shots(path, summary, images, _config(path)),
                "base": _base(path, summary),
                "mtime": int(path.stat().st_mtime),
                "dev": _score_pair(summary, path, "dev"),
                "eval": _score_pair(summary, path, "eval"),
                "has_summary": summary is not None,
                "n_images": len(images),
                "sfw": {"checked": sum(1 for f in images if sfw.get(f) is True), "total": len(images)},
                "has_sfw_note": (path / "SFW_NOTE.txt").is_file(),
            })
    return {"root": str(root), "runs": runs}


def og_frames() -> dict[str, str]:
    """Shot name -> ``dev/sfw/<file>`` by sorted filename index."""
    folder = ref_root() / "dev" / "sfw"
    if not folder.is_dir():
        return {}
    files = sorted(p.name for p in folder.glob("*.png") if p.is_file())
    return {shot: f"dev/sfw/{name}" for shot, name in zip(DEV_SHOTS, files)}


def get_run(name: str) -> dict:
    run = run_dir(name)
    summary = _load_json(run / "summary.json")
    summary = summary if isinstance(summary, dict) else None
    scores: dict = {}
    shot_deltas: dict = {"dev": {}, "eval": {}}
    for split in ("dev", "eval"):
        if summary is not None and isinstance(summary.get(split), dict):
            scores[split] = {k: list(summary[split][k]) for k in METRICS
                             if isinstance(summary[split].get(k), (list, tuple))}
            deltas = summary.get(f"{split}_shots")
            if isinstance(deltas, dict):
                shot_deltas[split] = deltas
            continue
        score = _load_json(run / _SCORE_FILES[split])
        if isinstance(score, dict):
            scores[split] = {k: [None, score[k]] for k in METRICS if isinstance(score.get(k), (int, float))}
    base = _base(run, summary)
    base_images: list[str] = []
    if base:
        try:
            base_run = run_dir(base)
        except JobError:
            base_run = None
        if base_run is not None:
            base_images = _pngs(_full16_dir(base_run) or _images_dir(base_run))
    notes = []
    for note in _NOTE_FILES:
        try:
            notes.append((run / note).read_text(encoding="utf-8").strip())
        except (OSError, UnicodeError):
            pass
    images = _pngs(_images_dir(run))
    return {
        "name": run.name,
        "change": _change(run),
        "config": _config(run),
        "base": base,
        "shots": _shots(run, summary, images, _config(run)),
        "scores": scores,
        "shot_deltas": shot_deltas,
        "images": images,
        "full16": _pngs(_full16_dir(run)),
        "base_images": base_images,
        "og": og_frames(),
        "sfw": _sfw_map(run),
        "notes": notes,
        "graphs": _graphs(run),
    }


def _graphs(run: Path) -> list[str]:
    gdir = run / "graphs"
    if not gdir.is_dir():
        return []
    return sorted(p.name for p in gdir.iterdir() if p.is_file() and _GRAPH_FILE.fullmatch(p.name))


def graph_bytes(name: str, file: str) -> bytes:
    """API-format workflow JSON the runner wrote for one shot and seed."""
    run = run_dir(name)
    if not isinstance(file, str) or not _GRAPH_FILE.fullmatch(file) or file.startswith("."):
        raise JobError("bad graph file name", 400)
    root = run / "graphs"
    path = root / file
    if not _inside(path, root):
        raise JobError("path escapes its root", 400)
    if not path.is_file():
        raise JobError("graph not found", 404)
    return path.read_bytes()


def image_file(name: str, file: str, which: str = "run") -> Path:
    """Resolve an image path, refusing anything that escapes its root."""
    which = which or "run"
    if which not in {"run", "full16", "base", "og"}:
        raise JobError("set must be run, full16, base or og", 400)
    run = run_dir(name)
    if which == "og":
        if not isinstance(file, str) or not _SHOT.fullmatch(file):
            raise JobError("bad shot name", 400)
        rel = og_frames().get(file)
        if rel is None:
            raise JobError(f"no reference frame for {file!r}", 404)
        root = ref_root()
        path = root / rel
    else:
        if not isinstance(file, str) or not _IMAGE_FILE.fullmatch(file) or file.startswith("."):
            raise JobError("bad image file name", 400)
        if which == "run":
            root = _images_dir(run)
        elif which == "full16":
            root = _full16_dir(run)
        else:
            base = _base(run, _load_json(run / "summary.json"))
            if not base:
                raise JobError("run has no recorded base", 404)
            base_run = run_dir(base)
            root = _full16_dir(base_run) or _images_dir(base_run)
        if root is None:
            raise JobError("no such image set", 404)
        path = root / file
    if not _inside(path, root):
        raise JobError("path escapes its root", 400)
    if not path.is_file():
        raise JobError("image not found", 404)
    return path


def image_bytes(name: str, file: str, which: str = "run") -> bytes:
    return image_file(name, file, which).read_bytes()


def _atomic_json(path: Path, data) -> None:
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=1, sort_keys=True)
            handle.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


_SFW_LOCK = threading.Lock()


def save_sfw(name: str, payload: dict) -> dict:
    run = run_dir(name)
    if not isinstance(payload, dict) or not payload:
        raise JobError("body must map image file names to true or false", 400)
    known = set(_pngs(_images_dir(run))) | set(_pngs(_full16_dir(run)))
    for key, value in payload.items():
        if not isinstance(key, str) or not _IMAGE_FILE.fullmatch(key):
            raise JobError(f"bad image file name {key!r}", 400)
        if not isinstance(value, bool):
            raise JobError(f"{key}: value must be true or false", 400)
        if key not in known:
            raise JobError(f"{key} is not an image of this run", 400)
    with _SFW_LOCK:
        merged = _sfw_map(run)
        merged.update(payload)
        _atomic_json(run / "sfw_checked.json", merged)
    return merged


# --------------------------------------------------------------------- launcher

def comfy_up(timeout: float = 3.0) -> bool:
    try:
        with urllib.request.urlopen(f"{comfy_url()}/system_stats", timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def default_command(job: dict) -> list[str]:
    return [style_python(), str(repo_root() / "harness" / "src" / "style_lab" / "exp.py"),
            job["request"]["name"], job["request"]["shots"], job["request"]["edit"]]


_PHASE = re.compile(r"^\[style_lab\] phase=(\w+)")
_TERMINAL = {"done", "failed", "cancelled"}


class RunLauncher:
    """One worker thread, one job at a time, GPU lock held for the whole job."""

    def __init__(self, *, command: Callable[[dict], list[str]] = default_command,
                 health: Callable[[], bool] = comfy_up, lock_path: Callable[[], Path] = gpu_lock_path,
                 tail: int = 60, lock_poll: float = 0.5) -> None:
        self._command = command
        self._health = health
        self._lock_path = lock_path
        self._tail = tail
        self._lock_poll = lock_poll
        self._jobs: dict[str, dict] = {}
        self._order: list[str] = []
        self._procs: dict[str, subprocess.Popen] = {}
        self._cancel: set[str] = set()
        self._queue: queue.Queue[str] = queue.Queue()
        self._mutex = threading.Lock()
        self._worker: threading.Thread | None = None

    # -- public API
    def submit(self, payload: dict) -> dict:
        request = self._validate(payload or {})
        if not self._health():
            raise JobError(f"ComfyUI is not answering at {comfy_url()}/system_stats", 503)
        with self._mutex:
            for jid in self._order:
                job = self._jobs[jid]
                if job["name"] == request["run"] and job["status"] not in _TERMINAL:
                    raise JobError(f"a job for {request['run']} is already queued", 409)
            jid = uuid.uuid4().hex
            job = {"id": jid, "status": "queued", "name": request["run"], "request": request,
                   "log_tail": collections.deque(maxlen=self._tail), "created": time.time(),
                   "started": None, "ended": None, "result": None, "error": None, "returncode": None}
            self._jobs[jid] = job
            self._order.append(jid)
            self._ensure_worker()
            self._queue.put(jid)
            return self._view(job)

    def list(self) -> dict:
        with self._mutex:
            return {"jobs": [self._view(self._jobs[j]) for j in reversed(self._order)]}

    def get(self, job_id: str) -> dict:
        with self._mutex:
            job = self._jobs.get(job_id)
            if job is None:
                raise JobError("no such job", 404)
            return self._view(job)

    def cancel(self, job_id: str) -> dict:
        with self._mutex:
            job = self._jobs.get(job_id)
            if job is None:
                raise JobError("no such job", 404)
            if job["status"] in _TERMINAL:
                return self._view(job)
            self._cancel.add(job_id)
            if job["status"] == "queued":
                job["status"] = "cancelled"
                job["ended"] = time.time()
            proc = self._procs.get(job_id)
        if proc is not None:
            _terminate(proc)
        return self.get(job_id)

    def wait(self, job_id: str, timeout: float = 30.0) -> dict:
        deadline = time.time() + timeout
        while time.time() < deadline:
            view = self.get(job_id)
            if view["status"] in _TERMINAL:
                return view
            time.sleep(0.02)
        return self.get(job_id)

    # -- internals
    def _validate(self, payload: dict) -> dict:
        name = payload.get("name")
        if not isinstance(name, str) or not _EXP_NAME.fullmatch(name):
            raise JobError("name must be letters, digits, _ . - (up to 80)", 400)
        agent = payload.get("agent") or "claude"
        if not isinstance(agent, str) or not _AGENT.fullmatch(agent):
            raise JobError("agent must be lowercase letters, digits or _", 400)
        base = payload.get("base") or DEFAULT_BASE
        base_dir = run_dir(base if isinstance(base, str) else "")
        cfg = None
        for cfg_name in ("baseline_config.json", "config.json"):
            if (base_dir / cfg_name).is_file():
                cfg = _load_json(base_dir / cfg_name)
                break
        if not isinstance(cfg, dict):
            raise JobError(f"base run {base} has no readable config", 400)
        shots = payload.get("shots") or "all"
        if not isinstance(shots, str):
            raise JobError("shots must be 'all' or a comma list", 400)
        shots = shots.replace(" ", "")
        if shots != "all":
            names = [s for s in shots.split(",") if s]
            if not names or any(not _SHOT.fullmatch(s) for s in names):
                raise JobError("shots must be 'all' or a comma list of shot names", 400)
            known = cfg.get("shots") if isinstance(cfg.get("shots"), dict) else {}
            unknown = [s for s in names if s not in known]
            if unknown:
                raise JobError("unknown shots for this base: " + ", ".join(unknown), 400)
            shots = ",".join(names)
        edit = payload.get("edit")
        if not isinstance(edit, str) or not edit.strip() or len(edit) > 8000:
            raise JobError("edit must be a non-empty python statement (up to 8000 chars)", 400)
        run = f"_agent_{agent}_{name}"
        out = run_dir(run, must_exist=False)
        if out.exists():
            raise JobError(f"run {run} already exists", 409)
        return {"name": name, "agent": agent, "base": base, "shots": shots, "edit": edit, "run": run}

    def _ensure_worker(self) -> None:
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._loop, name="research-runs", daemon=True)
            self._worker.start()

    def _view(self, job: dict) -> dict:
        out = {k: v for k, v in job.items() if k != "log_tail"}
        out["request"] = dict(job["request"])
        out["log_tail"] = list(job["log_tail"])
        return out

    def _set(self, jid: str, **fields) -> None:
        with self._mutex:
            self._jobs[jid].update(fields)

    def _log(self, jid: str, line: str) -> None:
        with self._mutex:
            self._jobs[jid]["log_tail"].append(line)

    def _cancelled(self, jid: str) -> bool:
        with self._mutex:
            return jid in self._cancel

    def _loop(self) -> None:
        while True:
            jid = self._queue.get()
            try:
                self._run(jid)
            except Exception as exc:  # noqa: BLE001 — a failed job must not kill the worker
                self._set(jid, status="failed", error=f"launcher error: {exc}", ended=time.time())
            finally:
                self._queue.task_done()

    def _run(self, jid: str) -> None:
        if self._cancelled(jid):
            self._set(jid, status="cancelled", ended=self._jobs[jid]["ended"] or time.time())
            return
        self._set(jid, status="waiting_gpu", started=time.time())
        lock_path = self._lock_path()
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(lock_path, "a+") as lock:
            while True:
                if self._cancelled(jid):
                    self._set(jid, status="cancelled", ended=time.time())
                    return
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    time.sleep(self._lock_poll)
            try:
                self._run_locked(jid)
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def _run_locked(self, jid: str) -> None:
        with self._mutex:
            job = self._jobs[jid]
            request = dict(job["request"])
        cmd = self._command({"id": jid, "request": request})
        env = dict(os.environ)
        env.update({"BASE": request["base"], "AGENT": request["agent"], "ROGUE_PLAY_GPU_LOCK_HELD": "1",
                    "ROGUE_PLAY_RESEARCH_RUNS": str(runs_root()), "ROGUE_PLAY_REF_FRAMES": str(ref_root()),
                    "ROGUE_PLAY_STYLE_PYTHON": style_python(), "PYTHONUNBUFFERED": "1"})
        self._set(jid, status="running")
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                env=env, cwd=str(repo_root()), text=True, errors="replace",
                                start_new_session=True)
        with self._mutex:
            self._procs[jid] = proc
            cancel_now = jid in self._cancel
        if cancel_now:
            _terminate(proc)
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            self._log(jid, line)
            m = _PHASE.match(line)
            if m and m.group(1) in {"render", "running"}:
                self._set(jid, status="running")
            elif m and m.group(1) == "score":
                self._set(jid, status="scoring")
        rc = proc.wait()
        with self._mutex:
            self._procs.pop(jid, None)
        if self._cancelled(jid):
            self._set(jid, status="cancelled", ended=time.time(), returncode=rc)
            return
        if rc != 0:
            self._set(jid, status="failed", ended=time.time(), returncode=rc, error=f"exit code {rc}")
            return
        result = None
        try:
            run = run_dir(request["run"])
            summary = _load_json(run / "summary.json")
            summary = summary if isinstance(summary, dict) else None
            result = {"dev": _score_pair(summary, run, "dev"), "eval": _score_pair(summary, run, "eval")}
        except JobError:
            pass
        self._set(jid, status="done", ended=time.time(), returncode=rc, result=result)


def _terminate(proc: subprocess.Popen) -> None:
    """Stop the experiment and its children (the runner and scorer). ComfyUI's queue is untouched."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        try:
            proc.terminate()
        except ProcessLookupError:
            return

    def _reap() -> None:
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                proc.kill()

    threading.Thread(target=_reap, name="research-runs-reap", daemon=True).start()


_LAUNCHER: RunLauncher | None = None
_LAUNCHER_LOCK = threading.Lock()


def launcher() -> RunLauncher:
    global _LAUNCHER
    with _LAUNCHER_LOCK:
        if _LAUNCHER is None:
            _LAUNCHER = RunLauncher()
        return _LAUNCHER


def set_launcher(value: RunLauncher | None) -> None:
    """Swap the process-wide launcher (tests use a fake command)."""
    global _LAUNCHER
    with _LAUNCHER_LOCK:
        _LAUNCHER = value


# --------------------------------------------------------------------- CLI

def add_cli_parser(sub) -> None:
    p = sub.add_parser("research-runs", help="List or show style-lab research runs")
    p.add_argument("action", nargs="?", choices=("list", "show"), default="list")
    p.add_argument("run", nargs="?", help="run folder name for 'show'")
    p.add_argument("--prefix", default="", help="only runs whose name starts with this")


def run_cli(args) -> int:
    try:
        if args.action == "show":
            if not args.run:
                print("research-runs show needs a run name", file=sys.stderr)
                return 2
            print(json.dumps(get_run(args.run), ensure_ascii=False, indent=2))
            return 0
        print(json.dumps(list_runs(args.prefix), ensure_ascii=False, indent=2))
        return 0
    except JobError as exc:
        print(str(exc), file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.dashboard.research_runs")
    sub = parser.add_subparsers(dest="command", required=True)
    add_cli_parser(sub)
    return run_cli(parser.parse_args(["research-runs", *(argv if argv is not None else sys.argv[1:])]))


if __name__ == "__main__":
    sys.exit(main())
