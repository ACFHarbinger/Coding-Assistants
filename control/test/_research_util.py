"""Shared fixtures for the research journal, run, launcher and lab tests."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from src.dashboard.research import journals as rj
from src.dashboard.research import runs as rr


def _patch_journal_repo(repo):
    """Point every research_journals module that resolves the repo root at ``repo``."""
    stack = contextlib.ExitStack()
    for module in (rj.parse, rj.files):
        stack.enter_context(patch.object(module, "repo_root", return_value=repo))
    return stack

REPO = Path(__file__).resolve().parents[2]
MINUS = "−"

JOURNAL = textwrap.dedent(f"""\
    ---
    journal: test-line
    title: Test line of work
    pipeline: comfyui   # comment is stripped
    status: active
    baseline: temp/ref-frames/runs/base/config.json
    updated: 2026-11-30
    ---

    # Test journal

    Intro text.

    ## Goal

    Find a recipe.

    ## Setup

    ```markdown
    ## Not a heading inside a fence
    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    ```

    ## Current state

    | | Config | DEV | EVAL |
    | --- | --- | --- | --- |
    | Baseline | `x` | 0.7 | 0.6 |

    ## Log

    ### 2026-11-30 · Newest session (Claude Cross)

    Narrative before.

    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | g_cfg30 | c3 | all | `cfg` 5.0 → 3.0 | 0.7546 ({MINUS}0.0003) | **0.6868 (+0.0200)** | candidate | `_agent_claude_g_cfg30` |
    | **c3** | v2 | dev4, dev5 | **d4a + d5a** | **0.7549 (+0.0041)** | 0.6668 | **candidate** | `_agent_claude_c3` |
    | j3 | v1 | dev1 | a \\| b | — | — | keep (in v2) | `_agent_cursor_j3` |
    | d6c | v2 | dev6 | wall | 0.7501 (−0.0007) | 0.6616 (−0.0036) | visual-vs-metric call | `_agent_claude_d6c` |

    Narrative after.

    ### 2026-11-29 · Older session

    No table here yet.

    ## What worked

    - Things.

    ## Dead ends

    ## Open questions and future work
    """)


class JournalBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        self.dir = self.repo / "docs" / "design" / "journals"
        self.dir.mkdir(parents=True)
        (self.dir / "README.md").write_text("# not a journal\n", encoding="utf-8")
        self.path = self.dir / "test_line.md"
        self.path.write_bytes(JOURNAL.encode("utf-8"))


# --------------------------------------------------------------------- runs

PNG = b"\x89PNG\r\n\x1a\nfake"


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    elif isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data), encoding="utf-8")


def _score(composite: float, files: list[str]) -> dict:
    return {"composite_score": composite, "dino_style_cos": 0.9, "siglip_cos": 0.8, "dino_cos": 0.7,
            "cel_low_zdist": 2.0, "per_image": [{"file": f, "dino_cos": 0.7, "dino_style_cos": 0.9,
                                                 "siglip_cos": 0.8} for f in files]}


SHOT_FILES = [f"{s}_s{seed}.png" for s in rr.DEV_SHOTS for seed in (101, 202)]


class RunsBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.ref = self.tmp / "ref"
        self.runs = self.ref / "runs"
        self.runs.mkdir(parents=True)
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.runs),
                                      "ROGUE_PLAY_REF_FRAMES": str(self.ref),
                                      "ROGUE_PLAY_DATA": str(self.tmp / "data"),
                                      "ROGUE_PLAY_HOT": str(self.tmp / "hot")})
        env.start()
        self.addCleanup(env.stop)
        # The default pool, whatever this shell points at: no URL or pool of the developer's,
        # and not the main checkout's pool file.
        for name in ("COMFYUI_URL", "ROGUE_PLAY_GPU_POOL", "ROGUE_PLAY_GPU_SLOT"):
            os.environ.pop(name, None)
        main_pool = patch.object(rr.lab_paths(), "_main_runs", lambda: self.tmp / "main")
        main_pool.start()
        self.addCleanup(main_pool.stop)
        # Reference frames: names sort in shot order.
        for i, _shot in enumerate(rr.DEV_SHOTS):
            _write(self.ref / "dev" / "t1" / f"Show - 0{i} [x]_{i}ms.png", PNG + bytes([i]))
        cfg = {"workflow_defaults": {"cfg": 5.0, "seeds": [101, 202]},
               "shots": {s: {"positive": "p", "negative": "n"} for s in rr.DEV_SHOTS}}
        base = self.runs / "base_v2"
        _write(base / "baseline_config.json", cfg)
        for f in SHOT_FILES:
            _write(base / "images" / f, PNG)
        _write(base / "score_dev_t1.json", _score(0.75, SHOT_FILES))
        _write(base / "score_eval_t1.json", _score(0.66, SHOT_FILES))
        # A summary run with a recorded base.
        new = self.runs / "_agent_claude_g_cfg30"
        _write(new / "config.json", cfg)
        _write(new / "change.txt", "w['cfg']=3.0\n")
        for f in SHOT_FILES[4:6]:
            _write(new / "images" / f, PNG + b"new")
        for f in SHOT_FILES:
            _write(new / "full16" / f, PNG)
        _write(new / "summary.json", {
            "base": "base_v2", "shots": "dev3_gym",
            "dev": {k: [0.75, 0.7546] for k in rr.METRICS}, "eval": {k: [0.66, 0.6868] for k in rr.METRICS},
            "dev_shots": {"dev3_gym_s101.png": -0.131}, "eval_shots": {"dev3_gym_s101.png": 0.01}})
        _write(new / "T1_NOTE.txt", "deleted one image\n")
        # A score-only run (no summary): fallback.
        old = self.runs / "_agent_gemini_a_old"
        for f in SHOT_FILES:
            _write(old / "images" / f, PNG)
        _write(old / "score_dev_t1.json", _score(0.71, SHOT_FILES))
        # Not runs.
        _write(self.runs / "_claude_lab" / "config.json", {})
        _write(self.runs / "sheets_only" / "a.jpg", b"x")


# --------------------------------------------------------------------- launcher

def one_slot() -> list[dict]:
    """A pool of one slot on device 0, for a launcher given its slots explicitly."""
    return [{"index": 0, "url": rr.comfy_url(), "cuda": None, "device": "0"}]


FAKE_EXP = textwrap.dedent("""\
    import json, os, sys, time
    from pathlib import Path
    name, shots, edit, trace, sleep = sys.argv[1:6]
    out = Path(os.environ["ROGUE_PLAY_RESEARCH_RUNS"]) / f"_agent_{os.environ['AGENT']}_{name}"
    with open(trace, "a") as f:
        f.write(f"start {name} {time.time()} {os.environ.get('ROGUE_PLAY_GPU_LOCK_HELD')} {os.environ['BASE']}\\n")
    print("[style_lab] phase=render", flush=True)
    time.sleep(float(sleep))
    print("[style_lab] phase=score", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text("{}")
    (out / "summary.json").write_text(json.dumps({"base": os.environ["BASE"], "shots": shots,
        "dev": {"composite_score": [0.75, 0.76]}, "eval": {"composite_score": [0.66, 0.65]}}))
    with open(trace, "a") as f:
        f.write(f"end {name} {time.time()}\\n")
    if name.startswith("fail"):
        sys.exit(3)
    print("done", name, flush=True)
    """)


# --------------------------------------------------------------------- exp.py end to end (fake python)

FAKE_PYTHON = textwrap.dedent("""\
    #!{python}
    import json, sys
    from pathlib import Path
    script, args = Path(sys.argv[1]).name, sys.argv[2:]
    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args else default
    def slot_held():
        import fcntl, os
        for lock in (Path(os.environ["ROGUE_PLAY_HOT"]) / "gpu").glob("gpu-*.lock"):
            with open(lock, "a+") as fh:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
                fcntl.flock(fh, fcntl.LOCK_UN)
        return False
    # exp.py holds the GPU slot for the renders only; both scorers run after it is released.
    # (A caller that says it holds the slot itself is not checked: nothing here locks then.)
    if __import__("os").environ.get("ROGUE_PLAY_GPU_LOCK_HELD") != "1":
        assert slot_held() == (script == "run_t1_baseline.py"), (script, slot_held())
    if script == "run_t1_baseline.py":
        cfg = json.loads(Path(opt("--config")).read_text())
        out = Path(opt("--out-dir"))
        shots = opt("--shots", "").split(",") if opt("--shots") else list(cfg["shots"])
        for s in shots:
            for seed in cfg["workflow_defaults"]["seeds"]:
                (out / "images" / f"{{s}}_s{{seed}}.png").write_bytes(b"new")
                print(f"{{s}}_s{{seed}}.png (0.0s)")
    elif script == "score_ref_style.py":
        cand = Path(opt("--cand"))
        files = sorted(p.name for p in cand.glob("*.png"))
        per = [{{"file": f, "dino_cos": 0.8 if (cand / f).read_bytes() == b"new" else 0.7}} for f in files]
        res = {{"composite_score": 0.8, "dino_style_cos": 0.9, "siglip_cos": 0.8, "dino_cos": 0.72,
               "cel_low_zdist": 2.0, "per_image": per}}
        Path(opt("--json-out")).write_text(json.dumps(res))
    elif script == "score_extra.py":
        # The slot was released after the render: score_extra takes it itself (gpu_slot).
        assert args[0] == "score" and "--no-lock" not in args, args
        assert __import__("os").environ.get("ROGUE_PLAY_GPU_SLOT") == "0"
        for folder, role in ((Path(args[1]), "run"), (Path(opt("--base")), "base")):
            sub = next(d for d in (("images", "full16") if role == "run" else ("full16", "images"))
                       if (folder / d).is_dir() and any((folder / d).glob("*.png")))
            val = {{"csd_cos": 0.9, "gram_set": 0.4}} if role == "run" else {{"csd_cos": 0.8, "gram_set": 0.5}}
            per = {{p.name: dict(val, face_dino_set=None) for p in sorted((folder / sub).glob("*.png"))}}
            for split in ("dev", "eval"):
                (folder / f"score_extra_{{split}}.json").write_text(json.dumps({{
                    "per_image": per, "mean": val, "n_images": len(per), "image_dir": sub,
                    "orientation": {{"csd_cos": 1, "gram_set": -1}}}}))
        print("[score_extra] done")
    else:
        sys.exit("unexpected script " + script)
    """)


SLOT_EXP = textwrap.dedent("""\
    import json, os, sys, time
    from pathlib import Path
    name, trace, sleep = sys.argv[1:4]
    env = os.environ
    with open(trace, "a") as f:
        f.write(json.dumps({"event": "start", "name": name, "t": time.time(), "slot": env.get("ROGUE_PLAY_GPU_SLOT"),
                            "url": env.get("COMFYUI_URL"), "cuda": env.get("CUDA_VISIBLE_DEVICES"),
                            "pool": env.get("ROGUE_PLAY_GPU_POOL"), "held": env.get("ROGUE_PLAY_GPU_LOCK_HELD")}) + "\\n")
    print("[style_lab] phase=render", flush=True)
    time.sleep(float(sleep))
    with open(trace, "a") as f:
        f.write(json.dumps({"event": "end", "name": name, "t": time.time()}) + "\\n")
    """)


def lab_slot(folder: Path) -> dict:
    return json.loads((folder / "slot.json").read_text())


# --------------------------------------------------------------------- round 11m: lineage, queue, sweep

def _dead_port() -> int:
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _FakeComfy:
    """Tiny ComfyUI stand-in: answers /queue and /system_stats on a loopback port."""

    def __init__(self, queue: dict) -> None:
        import http.server
        import threading

        body = json.dumps(queue).encode()

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                payload = body if self.path == "/queue" else b"{}"
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def _journal(rows: list[dict], jid: str = "line") -> dict:
    return {"id": jid, "sessions": [{"rows": [{"verdict_text": r.get("verdict"), **r} for r in rows]}]}
