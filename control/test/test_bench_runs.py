"""Bench Lab step 1: benchmark runs in the Research runs list, lineage, compare view,
image serving and the ``benchmark`` launcher job kind.

Synthetic runs root and ref frames in a tmp dir; the end-to-end launcher test runs the
real ``pipeline.benchmark`` in ``--dry-run`` (graphs only, no ComfyUI, no GPU).
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.dashboard.bench import launch as bench_launch
from src.dashboard.bench import runs as bench_runs
from src.dashboard.research import runs as rr
from src.server import serve
from src.server.accounts import bootstrap_overseer
from src.shared.errors import JobError

from _research_util import one_slot

from rp_host import HOST, needs_host

REPO = HOST
PAID = {"index": 1, "url": "http://paid.invalid:8188", "cuda": None, "device": "remote-paid", "remote": True,
        "name": "paid", "host": "paid.invalid"}  # a remote (paid) pool slot: no job without a budget


def paid_slot() -> list[dict]:
    return [dict(PAID)]


def mixed_pool() -> list[dict]:
    return [*one_slot(), dict(PAID)]
def real_png(shade: int, size: int = 8) -> bytes:
    """A valid grey RGBA PNG (stdlib only)."""
    import struct
    import zlib

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    row = b"\x00" + bytes([shade % 256, shade % 256, shade % 256, 255]) * size
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * size)) + chunk(b"IEND", b""))


PNG = real_png(40)
SHOTS = ("dev1_cap", "dev2_bucket")
SEEDS = (101, 202)


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def _cfg() -> dict:
    return {"workflow_defaults": {"ckpt": "m.safetensors", "loras": [], "width": 512, "height": 512, "steps": 4,
                                  "cfg": 5.0, "sampler": "euler", "scheduler": "normal", "seeds": [101, 202]},
            "shots": {s: {"positive": "p", "negative": "n", "og_ref": f"dev/t1/dev_t1_0{i + 1}.png"}
                      for i, s in enumerate(SHOTS)}}


def make_bench_run(runs: Path, name: str, *, base_config: str | None = None, tier: str = "t1",
                   composite: float = 0.72, skip: str = "") -> Path:
    run = runs / name
    images = []
    for i, shot in enumerate(SHOTS):
        for seed in SEEDS:
            file = f"{shot}_s{seed}.png"
            if file != skip:
                _write(run / "images" / file, real_png(len(name) * 7 + seed))
            images.append({"shot": shot, "seed": seed, "file": f"images/{file}", "graph": f"graphs/{shot}_s{seed}.json",
                           "og_ref": f"dev/t1/dev_t1_0{i + 1}.png", "elapsed_s": 1.5})
    _write(run / "config.json", _cfg())
    _write(run / "run_meta.json", {"schema": bench_runs.SCHEMA, "run_name": name, "created_at": "2026-12-01T00:00:00+00:00",
                                   "base_config": base_config, "ref_split": "dev", "tier": tier,
                                   "ref_root": "/elsewhere", "seeds": list(SEEDS), "shots": list(SHOTS),
                                   "dry_run": False, "comfy_url": "http://x", "images": images})
    _write(run / f"score_dev_{tier}.json", {
        "n_ref": 2, "n_cand": 4, "composite_score": composite, "dino_style_cos": 0.95, "dino_cos": 0.67,
        "siglip_cos": 0.85, "cel_low_zdist": 2.2,
        "per_image": [{"file": Path(r["file"]).name, "dino_style_cos": 0.9, "dino_cos": 0.6, "siglip_cos": 0.8}
                      for r in images]})
    return run


class BenchBase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.ref = self.tmp / "ref"
        self.runs = self.ref / "runs"
        self.runs.mkdir(parents=True)
        self.configs = self.tmp / "configs"
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.runs), "ROGUE_PLAY_REF_FRAMES": str(self.ref),
                                      "ROGUE_PLAY_BENCH_CONFIGS": str(self.configs),
                                      "ROGUE_PLAY_DATA": str(self.tmp / "data"), "ROGUE_PLAY_HOT": str(self.tmp / "hot")})
        env.start()
        self.addCleanup(env.stop)
        for i in range(1, 4):
            _write(self.ref / "dev" / "t1" / f"dev_t1_0{i}.png", real_png(i * 50))
        _write(self.ref / "sets_KEY.csv", "split,tier,anon_name,original_name\n")
        _write(self.configs / "cfg_a.json", _cfg())
        _write(self.configs / "sets_KEY.json", {"shots": {"x": {}}})
        self.base = make_bench_run(self.runs, "_agent_claude_bench_base", composite=0.70)
        self.child = make_bench_run(self.runs, "_agent_claude_bench_child", composite=0.74, tier="t2",
                                    base_config=str(self.base / "config.json"), skip="dev2_bucket_s202.png")
        (self.child / "contact_sheet.jpg").write_bytes(b"\xff\xd8jpg")


class IngestTests(BenchBase):
    def test_list_runs_marks_benchmark_runs_with_scores_and_base(self):
        runs = {r["name"]: r for r in rr.list_runs()["runs"]}
        child = runs["_agent_claude_bench_child"]
        self.assertEqual(child["kind"], "benchmark")
        self.assertEqual(child["base"], "_agent_claude_bench_base")
        self.assertEqual(child["dev"]["value"], 0.74)  # read from score_dev_t2.json
        self.assertEqual(child["bench"]["tier"], "t2")
        self.assertEqual(child["bench"]["scores"]["dev_t2"]["composite_score"], 0.74)
        self.assertTrue(child["bench"]["has_sheet"])
        self.assertIsNone(runs["_agent_claude_bench_base"]["base"])

    def test_lineage_links_child_to_base(self):
        tree = rr.lineage()
        self.assertIn({"from": "_agent_claude_bench_base", "to": "_agent_claude_bench_child", "via": "run"}, tree["edges"])
        self.assertIn("_agent_claude_bench_base", tree["roots"])

    def test_base_config_outside_runs_root_is_a_root(self):
        meta = {"base_config": str(self.configs / "cfg_a.json")}
        self.assertIsNone(bench_runs.base_run(meta))
        self.assertEqual(bench_runs.base_config_label(meta), "configs/cfg_a.json")


class CompareTests(BenchBase):
    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_compare_lists_og_and_every_variant_in_shot_order(self):
        data = bench_runs.compare("_agent_claude_bench_child")
        self.assertEqual([r["shot"] for r in data["shots"]], list(SHOTS))
        self.assertEqual(data["shots"][0]["og"], "dev/t1/dev_t1_01.png")
        self.assertEqual([v["seed"] for v in data["shots"][1]["variants"]], [101, 202])
        missing = data["shots"][1]["variants"][1]
        self.assertFalse(missing["exists"])  # still listed, never filtered
        self.assertEqual(data["shots"][0]["variants"][0]["scores"]["dev_t2"]["dino_cos"], 0.6)
        self.assertEqual(data["base"], "_agent_claude_bench_base")
        self.assertNotIn("ref_root", json.dumps(data))

    def test_images_by_name_only(self):
        data, ctype = bench_runs.image_bytes("_agent_claude_bench_child", "gen", file="dev1_cap_s101.png")
        self.assertEqual(ctype, "image/png")
        self.assertEqual(data, real_png(len("_agent_claude_bench_child") * 7 + 101))
        og, _ = bench_runs.image_bytes("_agent_claude_bench_child", "og", shot="dev2_bucket")
        self.assertEqual(og, real_png(100))
        _sheet, ctype = bench_runs.image_bytes("_agent_claude_bench_child", "sheet")
        self.assertEqual(ctype, "image/jpeg")
        for kind, kw in (("gen", {"file": "../config.json"}), ("gen", {"file": "x.json"}), ("og", {"shot": "../x"}),
                         ("og", {"shot": "nope"}), ("raw", {})):
            with self.assertRaises(JobError, msg=f"{kind} {kw}"):
                bench_runs.image_path("_agent_claude_bench_child", kind, **kw)

    def test_image_bytes_refuses_a_symlinked_image(self):
        # Lane 1g: image_bytes now opens through src.core.records.read_bundle_file,
        # so a symlinked file inside the images bundle is refused at open time.
        outside = self.tmp / "outside.png"
        outside.write_bytes(b"not-served")
        link = self.child / "images" / "dev1_cap_s999.png"
        link.symlink_to(outside)
        with self.assertRaises(JobError) as ctx:
            bench_runs.image_bytes("_agent_claude_bench_child", "gen", file="dev1_cap_s999.png")
        self.assertEqual(ctx.exception.status, 404)
        with self.assertRaises(JobError):
            bench_runs.image_path("_agent_claude_bench_child", "gen", file="dev1_cap_s999.png")
        link.unlink()

    def test_image_info_reads_headers(self):
        info = bench_runs.image_info("_agent_claude_bench_child", "gen", file="dev1_cap_s101.png")
        self.assertEqual((info["format"], info["width"], info["height"], info["colour"], info["bit_depth"], info["alpha"]),
                         ("png", 8, 8, "RGBA", 8, True))
        og = bench_runs.image_info("_agent_claude_bench_child", "og", shot="dev1_cap")
        self.assertEqual(og["name"], "OG dev1_cap")
        jpeg = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffc0001108002a00400301220002110103110100")
        self.assertEqual(bench_runs.file_info(jpeg)["width"], 64)
        self.assertEqual(bench_runs.file_info(jpeg)["height"], 42)
        self.assertEqual(bench_runs.file_info(b"nope")["format"], None)
        with self.assertRaises(JobError):
            bench_runs.image_info("_agent_claude_bench_child", "gen", file="../run_meta.json")

    def test_file_info_webp_png_trns_past_4kb_and_jpeg_fill_bytes(self):
        import struct
        import zlib

        def chunk(tag: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        # Paletted PNG with a >4 KiB iTXt chunk before tRNS.
        long_text = chunk(b"iTXt", b"Comment\x00\x00\x00\x00\x00" + b"x" * 5000)
        png_trns = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", b"\x00\x00\x00\xff\xff\xff")
            + long_text
            + chunk(b"tRNS", b"\x00\xff")
            + chunk(b"IEND", b"")
        )
        info = bench_runs.file_info(png_trns)
        self.assertEqual((info["format"], info["width"], info["height"], info["colour"], info["alpha"]),
                         ("png", 4, 4, "palette", True))

        # JPEG with extra 0xff fill bytes before SOF0.
        jpeg_fill = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffffffc0001108001e00280301220002110103110100")
        jinfo = bench_runs.file_info(jpeg_fill)
        self.assertEqual((jinfo["format"], jinfo["width"], jinfo["height"]), ("jpeg", 40, 30))

        # Lossless VP8L WebP header (12x8).
        packed = (12 - 1) | ((8 - 1) << 14) | (1 << 28)
        vp8l = b"VP8L" + struct.pack("<I", 5) + b"\x2f" + struct.pack("<I", packed)
        webp = b"RIFF" + struct.pack("<I", len(vp8l) + 4) + b"WEBP" + vp8l
        winfo = bench_runs.file_info(webp)
        self.assertEqual((winfo["format"], winfo["width"], winfo["height"], winfo["alpha"]), ("webp", 12, 8, True))

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_symlink_escapes_refused(self):
        outside = self.tmp / "secret.png"
        outside.write_bytes(PNG)
        # Symlinked sheet
        (self.base / "contact_sheet.jpg").symlink_to(outside)
        with self.assertRaises(JobError):
            bench_runs.image_path("_agent_claude_bench_base", "sheet")
        # Symlinked generated image
        (self.base / "images" / "sym.png").symlink_to(outside)
        meta = json.loads((self.base / "run_meta.json").read_text())
        meta["images"].append({"shot": "dev1_cap", "seed": 303, "file": "images/sym.png", "og_ref": "dev/t1/dev_t1_01.png"})
        (self.base / "run_meta.json").write_text(json.dumps(meta))
        with self.assertRaises(JobError):
            bench_runs.image_path("_agent_claude_bench_base", "gen", file="sym.png")
        # Symlinked og_ref
        sym_og = self.ref / "dev" / "t1" / "sym_og.png"
        sym_og.symlink_to(outside)
        for rec in meta["images"]:
            if rec["shot"] == "dev1_cap":
                rec["og_ref"] = "dev/t1/sym_og.png"
        (self.base / "run_meta.json").write_text(json.dumps(meta))
        with self.assertRaises(JobError):
            bench_runs.image_path("_agent_claude_bench_base", "og", shot="dev1_cap")
        self.assertIsNone(bench_runs.compare("_agent_claude_bench_base")["shots"][0]["og"])

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_og_ref_pointing_at_key_or_outside_is_refused(self):
        meta = json.loads((self.child / "run_meta.json").read_text())
        meta["images"][0]["og_ref"] = "../sets_KEY.csv"
        meta["images"][1]["og_ref"] = "../sets_KEY.csv"
        (self.child / "run_meta.json").write_text(json.dumps(meta))
        with self.assertRaises(JobError):
            bench_runs.image_path("_agent_claude_bench_child", "og", shot="dev1_cap")
        self.assertIsNone(bench_runs.compare("_agent_claude_bench_child")["shots"][0]["og"])

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_legacy_style_lab_run_also_compares(self):
        legacy = self.runs / "old_run"
        _write(legacy / "config.json", _cfg())
        _write(legacy / "images" / "dev1_cap_s101.png", PNG)
        data = bench_runs.compare("old_run")
        self.assertEqual(data["kind"], "style_lab")
        self.assertEqual(data["shots"][0]["variants"][0]["seed"], 101)


class LaunchTests(BenchBase):
    def test_validate_builds_a_benchmark_request(self):
        req = bench_launch.validate({"kind": "benchmark", "name": "b1", "config": "cfg_a",
                                     "base": "_agent_claude_bench_base", "shots": "dev1_cap",
                                     "overrides": {"cfg": 4.5, "steps": 20}})
        self.assertEqual(req["run"], "_agent_claude_b1")
        self.assertEqual(req["seeds"], [101, 202])
        self.assertTrue(req["base_config"].endswith("_agent_claude_bench_base/config.json"))
        cmd = bench_launch.command({"request": req})
        self.assertIn("--base-config", cmd)
        merged = json.loads(Path(cmd[cmd.index("--config") + 1]).read_text())
        self.assertEqual(merged["workflow_defaults"]["cfg"], 4.5)
        self.assertEqual(merged["shots"]["dev1_cap"]["positive"], "p")

    def test_validate_refusals(self):
        bad = [
            {"name": "b", "config": "nope"},
            {"name": "b", "config": "sets_KEY"},
            {"name": "b", "config": "cfg_a", "seeds": [101]},
            {"name": "b", "config": "cfg_a", "seeds": [1, 1]},
            {"name": "b", "config": "cfg_a", "overrides": {"positive": "new prompt"}},
            {"name": "b", "config": "cfg_a", "overrides": {"width": 513}},
            {"name": "b", "config": "cfg_a", "overrides": {"cfg": True}},
            {"name": "b", "config": "cfg_a", "overrides": {"cfg": float("nan")}},
            {"name": "b", "config": "cfg_a", "shots": "dev9_x"},
            {"name": "b", "config": "cfg_a", "shots": ["dev1_cap", "dev1_cap"]},
            {"name": "b", "config": "cfg_a", "split": "heldout"},
            {"name": "bench_base", "config": "cfg_a"},  # run exists
        ]
        for payload in bad:
            with self.assertRaises(JobError, msg=json.dumps(payload, allow_nan=True)):
                bench_launch.validate(payload)

    def test_launch_supports_splits_dotted_shots_subdir_loras_and_symlinks(self):
        cfg = _cfg()
        cfg["shots"]["shot-1.a"] = {"positive": "p", "negative": "n", "og_ref": "dev/t1/dev_t1_01.png"}
        _write(self.configs / "cfg_b.json", cfg)
        sym_cfg = self.configs / "cfg_sym.json"
        sym_cfg.symlink_to(self.configs / "cfg_a.json")
        with self.assertRaises(JobError):
            bench_launch.validate({"name": "b_sym", "config": "cfg_sym"})
        sym_base = self.tmp / "sym_base"
        sym_base.mkdir()
        (sym_base / "config.json").symlink_to(self.configs / "cfg_a.json")
        (self.runs / "_agent_claude_symbase").mkdir()
        (self.runs / "_agent_claude_symbase" / "config.json").symlink_to(self.configs / "cfg_a.json")
        with self.assertRaises(JobError):
            bench_launch.validate({"name": "b_sym2", "config": "cfg_a", "base": "_agent_claude_symbase"})

        req = bench_launch.validate({
            "kind": "benchmark",
            "name": "evalrun",
            "config": "cfg_b",
            "base": "_agent_claude_bench_base",
            "split": "eval",
            "shots": "shot-1.a",
            "overrides": {"loras": [{"name": "styles/ref_char_01_v2.safetensors", "strength": 0.8}],
                          "denoise": 0.75, "ipadapter_weight": 0.3},
        })
        self.assertEqual(req["split"], "eval")
        self.assertEqual(req["shots"], "shot-1.a")
        # bench_job passes --baseline-score to pipeline.benchmark score when base score exists
        from src.dashboard.bench import job as bench_job
        calls: list[list[str]] = []
        with patch.object(bench_job, "step", side_effect=lambda args: calls.append(args) or 0):
            rc = bench_job.main([
                "--config", str(self.configs / "cfg_b.json"),
                "--out-dir", str(self.runs / "_agent_claude_evalrun"),
                "--split", "dev",
                "--tier", "t1",
                "--seeds", "101,202",
                "--base-config", str(self.base / "config.json"),
            ])
        self.assertEqual(rc, 0)
        score_args = next(c for c in calls if c[0] == "score")
        self.assertIn("--baseline-score", score_args)
        self.assertIn(str(self.base / "score_dev_t1.json"), score_args)

    def test_configs_listing_hides_prompts_and_keys(self):
        listed = bench_launch.list_configs()
        self.assertEqual([c["name"] for c in listed["configs"]], ["cfg_a"])
        self.assertNotIn("positive", json.dumps(listed))

    def test_cuda_scoring_holds_the_card_it_scores_on(self):
        # The launcher lends the job its slot. A local card is also where scoring runs, so the
        # job keeps it; a remote slot is not, so it goes back and the local card is locked.
        from common import gpu_lock
        from src.dashboard.bench import job as bench_job

        for slot, card in (("1", "1"), ("remote-spot", "0")):
            with self.subTest(slot=slot), gpu_lock.acquire(slot) as hold:
                env = hold.child_env({}, child_may_release=True)
                seen, codes = [], []

                def step(args, seen=seen):
                    seen.append((args[0], [d for d in ("0", "1", "remote-spot") if gpu_lock.is_held(d)]))
                    return 0

                def job(codes=codes):
                    codes.append(bench_job.main(["--config", "c.json", "--out-dir", str(self.tmp / "out"),
                                                 "--seeds", "1", "--score-device", "cuda"]))

                with patch.dict(os.environ, env), patch.object(bench_job, "step", step):
                    if "CUDA_VISIBLE_DEVICES" not in env:
                        os.environ.pop("CUDA_VISIBLE_DEVICES", None)
                    child = threading.Thread(target=job)  # a hold of its own, as in a child process
                    child.start()
                    child.join(30)
                self.assertEqual(codes, [0])
                self.assertEqual(dict(seen)["run"], [slot])
                self.assertEqual(dict(seen)["score"], [card])
                self.assertEqual(dict(seen)["sheet"], [])

    @needs_host()
    def test_launcher_runs_benchmark_job_end_to_end_dry(self):
        """Real pipeline.benchmark ``run --dry-run`` -> sheet, through RunLauncher."""
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("PIL not installed")

        def command(job):
            return [*bench_launch.command(job), "--dry-run"]

        with patch.object(rr.run_launcher, "style_python", return_value=sys.executable):
            launcher = rr.RunLauncher(command=command, health=lambda: True, slots=one_slot)
            job = launcher.submit({"kind": "benchmark", "name": "dry", "config": "cfg_a", "base": "_agent_claude_bench_base"})
            done = launcher.wait(job["id"], timeout=120)
        self.assertEqual(done["status"], "done", done["log_tail"])
        self.assertIn("[style_lab] slot released", done["log_tail"])
        run = self.runs / "_agent_claude_dry"
        meta = json.loads((run / "run_meta.json").read_text())
        self.assertEqual(meta["schema"], bench_runs.SCHEMA)
        self.assertEqual(len(meta["images"]), 4)
        self.assertEqual(bench_runs.base_run(meta), "_agent_claude_bench_base")
        self.assertTrue((run / "contact_sheet.jpg").is_file())

    @needs_host()
    def test_a_benchmark_launch_that_could_reach_a_paid_slot_needs_the_servers_budget(self):
        """Refused at launch: nothing queued, nothing started, no slot locked. The budget is
        the control server's own ``ROGUE_PLAY_BUDGET_USD``; the request cannot carry one."""
        from common import gpu_lock

        started = []

        def command(job):
            started.append(job["request"]["run"])
            return [sys.executable, "-c", "pass"]

        payload = {"kind": "benchmark", "name": "paid", "config": "cfg_a", "budget_usd": 5,
                   "ROGUE_PLAY_BUDGET_USD": "5"}
        for slots in (paid_slot, mixed_pool):  # the launcher may give the job any slot of its pool
            launcher = rr.RunLauncher(command=command, health=lambda: True, slots=slots)
            for raw in (None, "", "0", "-1", "nan", "plenty"):
                env = {} if raw is None else {"ROGUE_PLAY_BUDGET_USD": raw}
                with self.subTest(pool=slots.__name__, budget=raw), patch.dict(os.environ, env):
                    if raw is None:
                        os.environ.pop("ROGUE_PLAY_BUDGET_USD", None)
                    with self.assertRaises(JobError) as caught:
                        launcher.submit(payload)
                    self.assertEqual(caught.exception.status, 409)
                    self.assertIn("ROGUE_PLAY_BUDGET_USD", str(caught.exception))
                    self.assertEqual(launcher.list(), {"jobs": []})
            self.assertEqual(started, [])
            self.assertFalse(launcher._workers, "a worker was started for a refused launch")
        for device in ("0", "remote-paid"):
            self.assertFalse(gpu_lock.is_held(device))
            self.assertFalse(gpu_lock.lock_path(device).exists(), f"device {device} was locked")
        self.assertFalse((self.runs / rr.LAB_DIR / bench_launch.BENCH_DIR).exists(), "a job config was written")

    def test_a_benchmark_launch_is_refused_while_the_pool_cannot_be_read(self):
        # Nobody can say such a job stays on a local card, so it is not queued.
        def broken() -> list[dict]:
            raise ValueError("bad GPU pool entry 'x'")

        launcher = rr.RunLauncher(command=lambda job: [sys.executable, "-c", "pass"], health=lambda: True,
                                  slots=broken)
        with self.assertRaises(JobError) as caught:
            launcher.submit({"kind": "benchmark", "name": "nopool", "config": "cfg_a"})
        self.assertEqual((caught.exception.status, str(caught.exception)), (500, "bad GPU pool: bad GPU pool entry 'x'"))
        self.assertEqual(launcher.list(), {"jobs": []})

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_a_benchmark_launch_is_refused_while_the_main_checkouts_pool_cannot_be_read(self):
        """A control server run from a worktree has no pool of its own. The main checkout's
        pool marks the paid tunnel; with one bad entry in it the launch is refused, not
        started on what would then look like local card 0."""
        started = []
        pool = self.tmp / "main" / rr.LAB_DIR / "gpu_pool.txt"
        pool.parent.mkdir(parents=True)
        pool.write_text("tunnel=http://127.0.0.1:8188\n=remot\n", encoding="utf-8")
        launcher = rr.RunLauncher(command=lambda job: started.append(job) or [sys.executable, "-c", "pass"],
                                  health=lambda: True)  # the default pool: lab_paths.gpu_slots()
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "", "COMFYUI_URL": "http://127.0.0.1:8188"}), \
                patch.object(rr.lab_paths(), "_main_runs", lambda: self.tmp / "main"), \
                self.assertRaises(JobError) as caught:
            launcher.submit({"kind": "benchmark", "name": "tunnel", "config": "cfg_a"})
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("bad GPU pool: the main checkout's GPU pool", str(caught.exception))
        self.assertEqual((launcher.list(), started), ({"jobs": []}, []))
        self.assertFalse(launcher._workers, "a worker was started for a refused launch")

    @needs_host("harness/src/style_lab/gpu_slot.py")
    def test_a_benchmark_launch_on_a_paid_slot_runs_with_the_servers_budget(self):
        launcher = rr.RunLauncher(command=lambda job: [sys.executable, "-c", "pass"], health=lambda: True,
                                  slots=paid_slot)
        with patch.dict(os.environ, {"ROGUE_PLAY_BUDGET_USD": "2.5"}):
            job = launcher.submit({"kind": "benchmark", "name": "paid", "config": "cfg_a"})
            done = launcher.wait(job["id"], timeout=60)
        self.assertEqual((done["status"], done["slot"]["url"]), ("done", PAID["url"]), done["log_tail"])

    @needs_host()
    def test_a_local_pool_needs_no_budget_whatever_the_variable_says(self):
        launcher = rr.RunLauncher(command=lambda job: [sys.executable, "-c", "pass"], health=lambda: True,
                                  slots=one_slot)
        with patch.dict(os.environ, {"ROGUE_PLAY_BUDGET_USD": "plenty"}):
            job = launcher.submit({"kind": "benchmark", "name": "local", "config": "cfg_a"})
            self.assertEqual(launcher.wait(job["id"], timeout=60)["status"], "done")

    @needs_host()
    def test_cancel_stops_a_benchmark_job(self):
        script = self.tmp / "slow.py"
        script.write_text("import time\nprint('[style_lab] phase=render', flush=True)\ntime.sleep(30)\n")
        launcher = rr.RunLauncher(command=lambda job: [sys.executable, str(script)], health=lambda: True,
                                  slots=one_slot)
        job = launcher.submit({"kind": "benchmark", "name": "slow", "config": "cfg_a"})
        for _ in range(200):
            if launcher.get(job["id"])["status"] == "running":
                break
            import time
            time.sleep(0.02)
        launcher.cancel(job["id"])
        self.assertEqual(launcher.wait(job["id"], timeout=20)["status"], "cancelled")


class RouteTests(BenchBase):
    def setUp(self) -> None:
        super().setUp()
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.url = f"http://{host}:{port}"

    def _get(self, path: str, auth: bool = True):
        req = urllib.request.Request(self.url + path, headers={"Authorization": "Bearer " + self.token} if auth else {})
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read()
            exc.close()
            return exc.code, "", body

    @needs_host()
    def test_post_research_runs_refuses_a_benchmark_on_a_paid_slot_without_a_budget(self):
        """``POST /research/runs`` answers in its usual error shape, and no job is listed."""
        started = []
        rr.set_launcher(rr.RunLauncher(command=lambda job: started.append(job) or [sys.executable, "-c", "pass"],
                                       health=lambda: True, slots=paid_slot))
        self.addCleanup(rr.set_launcher, None)
        os.environ.pop("ROGUE_PLAY_BUDGET_USD", None)  # BenchBase's patch.dict puts it back
        req = urllib.request.Request(
            self.url + "/research/runs", method="POST",
            data=json.dumps({"kind": "benchmark", "name": "paid", "config": "cfg_a"}).encode(),
            headers={"Authorization": "Bearer " + self.token, "content-type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req)
        body = json.loads(caught.exception.read())
        caught.exception.close()
        self.assertEqual(caught.exception.code, 409)
        self.assertEqual(list(body), ["error"])
        self.assertIn("ROGUE_PLAY_BUDGET_USD", body["error"])
        status, _, jobs = self._get("/research/runs/jobs")
        self.assertEqual((status, json.loads(jobs)), (200, {"jobs": []}))
        self.assertEqual(started, [])

    @needs_host()
    def test_routes(self):
        status, ctype, body = self._get("/research/bench/runs/_agent_claude_bench_child")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["shots"][0]["shot"], "dev1_cap")
        status, ctype, body = self._get("/research/bench/runs/_agent_claude_bench_child/image?kind=og&shot=dev1_cap")
        self.assertEqual((status, ctype), (200, "image/png"))
        status, ctype, _ = self._get("/research/bench/runs/_agent_claude_bench_child/image?kind=sheet")
        self.assertEqual((status, ctype), (200, "image/jpeg"))
        status, _, _ = self._get("/research/bench/runs/_agent_claude_bench_child/image?kind=gen&file=..%2Fconfig.json")
        self.assertIn(status, (400, 404))
        status, _, body = self._get("/research/bench/runs/_agent_claude_bench_child/image_info?kind=gen&file=dev1_cap_s101.png")
        self.assertEqual((status, json.loads(body)["colour"]), (200, "RGBA"))
        status, _, body = self._get("/research/bench/configs")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["configs"][0]["name"], "cfg_a")
        status, _, _ = self._get("/research/bench/runs/_agent_claude_bench_child", auth=False)
        self.assertIn(status, (401, 403))

        # Partner token is forbidden from all /research/bench/* routes
        from src.server.accounts import save_account
        partner = save_account("partner", "partner")["token"]
        for p in ("/research/bench/runs/_agent_claude_bench_child", "/research/bench/configs"):
            req = urllib.request.Request(self.url + p, headers={"Authorization": "Bearer " + partner})
            try:
                with urllib.request.urlopen(req):
                    self.fail(f"expected 403 for partner on {p}")
            except urllib.error.HTTPError as exc:
                exc.close()
                self.assertEqual(exc.code, 403, p)

        # NaN in score file must serialize as strict RFC 8259 JSON (no NaN token)
        score_path = self.child / "score_dev_t2.json"
        raw_score = score_path.read_text().replace("0.85", "NaN", 1)
        score_path.write_text(raw_score)
        status, _, body = self._get("/research/bench/analytics")
        self.assertEqual(status, 200)
        parsed = json.loads(body, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        child_row = next(r for r in parsed["runs"] if r["name"] == "_agent_claude_bench_child")
        self.assertNotIn("siglip_cos", child_row["scores"]["dev_t2"])


if __name__ == "__main__":
    unittest.main()
