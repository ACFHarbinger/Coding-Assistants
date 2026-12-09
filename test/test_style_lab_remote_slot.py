"""Unit tests for remote GPU slot support in ``harness/src/style_lab/``."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from typing import Self

from common import gpu_lock
from harness.src.style_lab import gpu_slot as gs
from harness.src.style_lab import lab_paths, run_t1_baseline, timing_run

QUIET = {"announce": lambda m: None, "poll": 0.02}


class _FakeResp:
    def __init__(self, body: bytes) -> None:
        self._buf = io.BytesIO(body)

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


UNLISTED = "http://unlisted.invalid:8188"  # a host no pool lists: nothing may reach it unpaid
UNLISTED_DEVICE = "remote-unlisted_invalid_8188"
LAB_CONFIG = json.loads((Path(__file__).resolve().parent / "fixtures" / "style_lab"
                         / "default_graphs.json").read_text(encoding="utf-8"))["config"]


class _Sent(Exception):
    """A request reached the patched ``urlopen``; the runner stops there."""


class RemoteServerBudgetTests(unittest.TestCase):
    """A remote ComfyUI gets no job without a positive budget, however it was chosen."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.main_runs = self.tmp / "main-runs"  # stands in for the main checkout's pool
        env = {"ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / "runs"), "ROGUE_PLAY_HOT": str(self.tmp / "hot"),
               "ROGUE_PLAY_AGENT_BUS": str(self.tmp / "bus.md"), "AGENT": "tester"}
        for patcher in (patch.dict(os.environ, env),
                        patch.object(lab_paths, "_main_runs", lambda: self.main_runs)):
            patcher.start()
            self.addCleanup(patcher.stop)
        for key in ("ROGUE_PLAY_GPU_POOL", "ROGUE_PLAY_GPU_SLOT", gpu_lock.HELD_ENV, gpu_lock.DEVICES_ENV,
                    "ROGUE_PLAY_BUDGET_USD", "COMFYUI_URL", "CUDA_VISIBLE_DEVICES"):
            os.environ.pop(key, None)

    def main_pool(self, text: str, name: str = "gpu_pool.txt") -> None:
        (self.main_runs / "_claude_lab").mkdir(parents=True, exist_ok=True)
        (self.main_runs / "_claude_lab" / name).write_text(text, encoding="utf-8")

    def assert_untouched_now(self, device: str) -> None:
        """Not held at this moment (an earlier hold may have left the lock file behind)."""
        self.assertFalse(gpu_lock.is_held(device), f"device {device} is still locked")

    def assert_untouched(self, device: str) -> None:
        self.assertFalse(gpu_lock.is_held(device))
        self.assertFalse(gpu_lock.lock_path(device).exists(), "the lock was taken before the refusal")

    def test_server_hold_refuses_a_remote_server_before_it_locks(self) -> None:
        cases = (("", UNLISTED, UNLISTED_DEVICE), (f"colab={UNLISTED}", UNLISTED, "remote-colab"),
                 ("tunnel=http://127.0.0.1:9188", "http://localhost:9188", "remote-tunnel"))
        for pool, url, device in cases:
            for raw in (None, "", "0", "-1", "nan", "NaN", "plenty"):
                env = {"ROGUE_PLAY_GPU_POOL": pool}
                if raw is not None:
                    env["ROGUE_PLAY_BUDGET_USD"] = raw
                with self.subTest(url=url, pool=pool, budget=raw), patch.dict(os.environ, env):
                    with self.assertRaisesRegex(ValueError, "ROGUE_PLAY_BUDGET_USD") as caught, \
                            gs.server_hold(url, **QUIET):
                        self.fail("the body ran")
                    self.assertIsInstance(caught.exception, gpu_lock.RemoteBudgetError)
                    self.assertNotIn("None", str(caught.exception))
                    self.assert_untouched(device)

    def test_server_hold_with_a_budget_locks_the_remote_server(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_BUDGET_USD": "2.5"}), \
                gs.server_hold(UNLISTED, **QUIET) as slot:
            self.assertEqual((slot["device"], slot["remote"]), (UNLISTED_DEVICE, True))
            self.assertTrue(gpu_lock.is_held(UNLISTED_DEVICE))
        self.assertFalse(gpu_lock.is_held(UNLISTED_DEVICE))

    def test_a_local_server_needs_no_budget_whatever_the_variable_says(self) -> None:
        for raw in ("", "nan", "plenty"):
            with self.subTest(budget=raw), patch.dict(os.environ, {"ROGUE_PLAY_BUDGET_USD": raw}), \
                    gs.server_hold("http://localhost:8188", **QUIET) as slot:
                self.assertEqual((slot["device"], slot["remote"]), ("0", False))

    def test_only_a_remote_slot_reads_the_budget(self) -> None:
        """A typo in ``ROGUE_PLAY_BUDGET_USD`` stops a remote job and never a local one:
        ``gpu_slot()`` and ``require_budget()`` follow the rule ``server_hold()`` has."""
        local = "http://127.0.0.1:8188"
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"{local}=0\ncolab={UNLISTED}"}), self.budget("plenty"):
            for index in (None, 0):  # wave0 and wave1 take a local slot by index before they send
                with self.subTest(index=index), gs.gpu_slot(index, **QUIET) as slot:
                    self.assertEqual((slot["device"], slot["remote"]), ("0", False))
            with gs.gpu_slot("colab", card="1", **QUIET) as slot:  # computed on a card here: nothing is sent
                self.assertEqual((slot["name"], gpu_lock.is_held("1")), ("colab", True))
            gs.require_budget(lab_paths.server_slot(local))  # the HPO evaluator's check of --comfy-url
            refused = {
                "by name": lambda: gs.gpu_slot("colab", **QUIET),
                "by index": lambda: gs.gpu_slot(1, **QUIET),
                "any slot, remote ones included": lambda: gs.gpu_slot(include_remote=True, **QUIET),
            }
            for how, hold in refused.items():
                with self.subTest(remote=how):
                    with self.assertRaisesRegex(gpu_lock.RemoteBudgetError, "ROGUE_PLAY_BUDGET_USD"), hold():
                        self.fail("the body ran")
                    for device in ("0", "remote-colab"):
                        self.assert_untouched_now(device)
            with self.assertRaisesRegex(gpu_lock.RemoteBudgetError, "ROGUE_PLAY_BUDGET_USD"):
                gs.require_budget(lab_paths.server_slot(UNLISTED))
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"colab={UNLISTED}"}), self.budget("plenty"), \
                self.assertRaisesRegex(gpu_lock.RemoteBudgetError, "ROGUE_PLAY_BUDGET_USD"), gs.gpu_slot(**QUIET):
            self.fail("the body ran")
        # An explicit budget still pays for a remote slot, and its holder record still states it.
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"colab={UNLISTED}"}), self.budget("plenty"), \
                gs.gpu_slot("colab", budget_usd=2.5, **QUIET) as slot:
            self.assertEqual(gs.read_holder(slot)["budget_usd"], 2.5)

    def test_a_nan_budget_is_refused_by_gpu_slot(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"colab={UNLISTED}"}):
            with self.assertRaises(gpu_lock.RemoteBudgetError), \
                    gs.gpu_slot("colab", budget_usd=float("nan"), **QUIET):
                self.fail("the body ran")
            with patch.dict(os.environ, {"ROGUE_PLAY_BUDGET_USD": "nan"}):
                with self.assertRaises(gpu_lock.RemoteBudgetError), gs.gpu_slot("colab", **QUIET):
                    self.fail("the body ran")
                with self.assertRaises(gpu_lock.RemoteBudgetError), gs.gpu_slot(**QUIET):
                    self.fail("the body ran")
            self.assert_untouched("remote-colab")

    def test_comfyui_url_and_a_named_url_are_the_same_server(self) -> None:
        self.main_pool("http://127.0.0.1:8189=1\nhttp://box.invalid:8188=1\n"
                       "colab=http://paid.invalid:8188\n")
        cases = {
            "http://127.0.0.1:8188": ("0", False),
            "http://localhost:8188/": ("0", False),
            "http://LocalHost:8188": ("0", False),
            "http://[::1]:8188": ("0", False),
            "http://0.0.0.0:8188": ("0", False),
            "127.0.0.1:8188": ("0", False),
            "http://localhost:8189": ("1", False),  # listed as card 1
            "http://box.invalid:8188": ("1", False),  # a pool says this host is a card here
            "http://paid.invalid:8188": ("remote-colab", True),
            UNLISTED: (UNLISTED_DEVICE, True),
            "https://unlisted.invalid": ("remote-unlisted_invalid_443", True),
            "http://127.0.1.1:8188": ("remote-127_0_1_1_8188", True),  # not a listed loopback spelling
        }
        for url, expected in cases.items():
            with self.subTest(url=url), patch.dict(os.environ, {"COMFYUI_URL": url}):
                (default,) = lab_paths.gpu_slots()
                named = lab_paths.server_slot(url)
                self.assertEqual((default["device"], default["remote"]), expected)
                self.assertEqual((named["device"], named["remote"]), expected)
                self.assertEqual(default["index"], 0)
                self.assertEqual(default["cuda"], None if expected[1] else expected[0])

    def test_the_default_slot_of_an_unlisted_remote_server_needs_a_budget(self) -> None:
        with patch.dict(os.environ, {"COMFYUI_URL": UNLISTED}):
            for index in (None, 0):
                with self.subTest(index=index):
                    with self.assertRaises(gpu_lock.RemoteBudgetError), gs.gpu_slot(index, **QUIET):
                        self.fail("the body ran")
                    self.assert_untouched(UNLISTED_DEVICE)
            self.assertFalse(gpu_lock.lock_path("0").exists())
            # img2img-run holds the slot and then the server again: one lock, no order error.
            with patch.dict(os.environ, {"ROGUE_PLAY_BUDGET_USD": "1"}), \
                    gs.gpu_slot(**QUIET) as slot, gs.server_hold(slot["url"], **QUIET) as server:
                self.assertEqual((slot["device"], server["device"]), (UNLISTED_DEVICE, UNLISTED_DEVICE))

    def test_gpu_slot_refuses_remote_only_candidates_before_it_waits(self) -> None:
        def never(**_):
            raise AssertionError("queued for a lock it may not use")

        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"colab={UNLISTED}"}), \
                patch.object(lab_paths, "acquire_slot", never), \
                self.assertRaises(gpu_lock.RemoteBudgetError), gs.gpu_slot(**QUIET):
            self.fail("the body ran")

    def test_a_main_pool_that_cannot_be_read_never_makes_a_paid_tunnel_local(self) -> None:
        """A worktree has no pool of its own: the main checkout's says which loopback address
        is a paid tunnel. One bad entry there used to drop the whole pool, and the tunnel was
        then card 0 with no budget asked. Now nothing is locked or sent until it is repaired."""
        tunnel = "http://127.0.0.1:9188"
        cfg = self.tmp / "config.json"
        cfg.write_text(json.dumps(LAB_CONFIG), encoding="utf-8")
        listed = f"http://127.0.0.1:8188=0\ntunnel={tunnel}\n"
        broken = {
            "a mistyped flag": (listed + "=remot\n", "gpu_pool.txt"),
            "a stray token": (listed + "name=gcp\n", "gpu_pool.txt"),
            "one bad entry in a line": (f"{tunnel}=remot", "gpu_pool.txt"),
            "JSON that is not a list": (json.dumps({"url": tunnel, "remote": True}), "gpu_pool.json"),
            "cut-off JSON": (json.dumps([{"url": tunnel, "remote": True}])[:-2], "gpu_pool.json"),
        }
        for why, (text, name) in broken.items():
            for stale in (self.main_runs / "_claude_lab").glob("gpu_pool.*"):
                stale.unlink()
            self.main_pool(text, name)
            for raw in (None, "5"):  # a budget does not help: nobody can say which lock is the server's
                with self.subTest(pool=why, budget=raw), patch.dict(os.environ, {"COMFYUI_URL": tunnel}), \
                        self.budget(raw):
                    with self.assertRaisesRegex(ValueError, "main checkout's GPU pool .*_claude_lab"):
                        lab_paths.server_slot(tunnel)
                    with self.assertRaisesRegex(ValueError, "main checkout's GPU pool"):
                        lab_paths.gpu_slots()  # the default slot is COMFYUI_URL
                    with self.assertRaisesRegex(ValueError, "main checkout's GPU pool"):
                        gs.require_server_budget()
                    with self.assertRaisesRegex(ValueError, "main checkout's GPU pool"), \
                            gs.server_hold(tunnel, **QUIET):
                        self.fail("the body ran")
                    for index in (None, 0):
                        with self.assertRaisesRegex(ValueError, "main checkout's GPU pool"), \
                                gs.gpu_slot(index, **QUIET):
                            self.fail("the body ran")
                    out = self.tmp / "out_broken"
                    with self.assertRaisesRegex(ValueError, "main checkout's GPU pool"):
                        self.sends(run_t1_baseline.main, "--config", cfg, "--out-dir", out, "--warmup")
                    self.assertEqual(self.seen, [])
                    self.assertFalse(out.exists(), "the refused run left a folder")
                    for device in ("0", "remote-tunnel"):
                        self.assert_untouched(device)
            # This checkout's own pool lists the server, so the main checkout's is never asked.
            with self.subTest(pool=why, own_pool=True), \
                    patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"mine={tunnel}", "COMFYUI_URL": tunnel}):
                self.assertEqual(lab_paths.server_slot(tunnel)["device"], "remote-mine")
                with self.assertRaises(gpu_lock.RemoteBudgetError):
                    gs.require_server_budget()

    def test_a_main_checkout_without_a_pool_file_is_no_error(self) -> None:
        self.assertFalse(self.main_runs.exists())
        self.assertEqual(lab_paths.server_slot("http://127.0.0.1:9188")["device"], "0")
        self.main_pool("# nothing listed yet\n")
        self.assertEqual(lab_paths.server_slot("http://127.0.0.1:9188")["device"], "0")

    # -- runners that send without a hold of their own: a budget check only, never a lock

    def sends(self, main, *argv: object) -> list[str]:
        """Run a runner's ``main`` and return the URLs it asked for; its first request ends it."""
        self.seen: list[str] = []

        def urlopen(req, *args, **kw):
            self.seen.append(getattr(req, "full_url", req))
            raise _Sent

        with patch.object(sys, "argv", ["runner", *map(str, argv)]), patch("urllib.request.urlopen", urlopen):
            try:
                main()
            except _Sent:
                pass
        return self.seen

    def budget(self, raw: str | None):
        return patch.dict(os.environ, {} if raw is None else {"ROGUE_PLAY_BUDGET_USD": raw})

    def test_the_budget_check_alone_takes_no_lock(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": f"colab={UNLISTED}"}):
            for raw in (None, "", "0", "-1", "nan", "plenty"):
                with self.subTest(budget=raw), self.budget(raw), \
                        self.assertRaisesRegex(gpu_lock.RemoteBudgetError, "ROGUE_PLAY_BUDGET_USD"):
                    gs.require_server_budget(UNLISTED)
            with self.budget("2.5"):
                self.assertEqual(gs.require_server_budget(UNLISTED)["device"], "remote-colab")
            self.assert_untouched("remote-colab")
        with self.budget("plenty"):  # a local job never reads the variable
            self.assertFalse(gs.require_server_budget("http://localhost:8188")["remote"])
        with patch.dict(os.environ, {"COMFYUI_URL": UNLISTED}), self.assertRaises(gpu_lock.RemoteBudgetError):
            gs.require_server_budget()  # no URL given: the server COMFYUI_URL names

    def test_the_runner_refuses_a_remote_server_before_its_first_request(self) -> None:
        """``run_t1_baseline.py`` typed directly, or started by a parent with no budget to pass on.
        With ``--warmup`` its first request is the warm-up prompt."""
        cfg = self.tmp / "config.json"
        cfg.write_text(json.dumps(LAB_CONFIG), encoding="utf-8")
        for pool, url in (("", UNLISTED), ("tunnel=http://127.0.0.1:9188", "http://127.0.0.1:9188")):
            out = self.tmp / f"out_{pool[:6]}"
            argv = ("--config", cfg, "--out-dir", out)
            with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": pool, "COMFYUI_URL": url}):
                for raw in (None, "0", "nan"):
                    with self.subTest(url=url, budget=raw), self.budget(raw):
                        with self.assertRaisesRegex(gpu_lock.RemoteBudgetError, "ROGUE_PLAY_BUDGET_USD"):
                            self.sends(run_t1_baseline.main, *argv, "--warmup")
                        self.assertEqual(self.seen, [])
                        self.assertFalse(out.exists(), "the refused run left a folder")
                with self.subTest(url=url, budget="1"), self.budget("1"):  # paid for: the warm-up goes out
                    self.assertEqual(self.sends(run_t1_baseline.main, *argv, "--warmup"), [f"{url}/prompt"])
                with self.subTest(url=url, graphs_only=True):  # nothing is sent, so nothing is asked
                    self.assertEqual(self.sends(run_t1_baseline.main, *argv, "--graphs-only"), [])

    def test_the_runner_sends_to_a_local_server_whatever_the_variable_says(self) -> None:
        cfg = self.tmp / "config.json"
        cfg.write_text(json.dumps(LAB_CONFIG), encoding="utf-8")
        with patch.dict(os.environ, {"COMFYUI_URL": "http://localhost:8188"}), self.budget("plenty"):
            self.assertEqual(self.sends(run_t1_baseline.main, "--config", cfg, "--out-dir", self.tmp / "out"),
                             ["http://localhost:8188/prompt"])

    def test_the_timing_run_refuses_a_remote_server_before_it_queues(self) -> None:
        one = {"workflow_defaults": {**LAB_CONFIG["workflow_defaults"], "seeds": [101]},
               "shots": {"shot_a": LAB_CONFIG["shots"]["shot_a"]}}
        cfg = self.tmp / "one.json"
        cfg.write_text(json.dumps(one), encoding="utf-8")
        argv = ("--config", cfg, "--trace", self.tmp / "trace.jsonl", "--out-dir", self.tmp / "timing",
                "--tone-dp", self.tmp / "tone_dp.py")
        with patch.dict(os.environ, {"COMFYUI_URL": UNLISTED}):
            for raw in (None, "0", "nan"):
                with self.subTest(budget=raw), self.budget(raw):
                    with self.assertRaisesRegex(gpu_lock.RemoteBudgetError, "ROGUE_PLAY_BUDGET_USD"):
                        self.sends(timing_run.main, *argv)
                    self.assertEqual(self.seen, [])
            with self.budget("1"):
                self.assertEqual(self.sends(timing_run.main, *argv), [f"{UNLISTED}/prompt"])
            self.assertEqual(self.sends(timing_run.main, *argv, "--graph-only"), [])
        self.assert_untouched(UNLISTED_DEVICE)

    def test_every_copy_of_the_module_raises_the_one_refusal_type(self) -> None:
        # The HPO modules and cast_objective load gpu_slot.py by path, under other names.
        spec = importlib.util.spec_from_file_location("_gpu_slot_copy", REPO / "harness/src/style_lab/gpu_slot.py")
        copy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(copy)
        self.assertTrue(issubclass(gpu_lock.RemoteBudgetError, ValueError))
        with self.assertRaises(gpu_lock.RemoteBudgetError), copy.server_hold(UNLISTED, **QUIET):
            self.fail("the body ran")


class RemoteSlotTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        env = {"ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp), "AGENT": "tester", "ROGUE_PLAY_HOT": str(self.tmp / "hot")}
        p = patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        for key in (
            "ROGUE_PLAY_GPU_POOL",
            "ROGUE_PLAY_GPU_SLOT",
            "ROGUE_PLAY_GPU_LOCK_HELD",
            "ROGUE_PLAY_BUDGET_USD",
            "ROGUE_PLAY_REMOTE_SLOT",
            "ROGUE_PLAY_REMOTE_READY_JSON",
            "COMFYUI_OUTPUT_DIR",
            "CUDA_VISIBLE_DEVICES",
        ):
            os.environ.pop(key, None)

    def test_parses_named_remote_line_shorthand_and_json_pool(self) -> None:
        lab_dir = self.tmp / "_claude_lab"
        lab_dir.mkdir(parents=True, exist_ok=True)
        pool_txt = lab_dir / "gpu_pool.txt"
        pool_txt.write_text(
            "http://127.0.0.1:8188=0\n"
            "gcp-spot-0 = http://127.0.0.1:9188 remote=true host=rp-comfy-spot-1 ready=/tmp/r.json\n",
            encoding="utf-8",
        )
        slots = lab_paths.gpu_slots()
        self.assertEqual(len(slots), 2)
        self.assertFalse(slots[0]["remote"])
        self.assertTrue(slots[1]["remote"])
        self.assertEqual(slots[1]["name"], "gcp-spot-0")
        self.assertEqual(slots[1]["host"], "rp-comfy-spot-1")
        self.assertEqual(slots[1]["ready_path"], "/tmp/r.json")
        self.assertEqual(slots[1]["lock"].name, "gpu-remote-gcp-spot-0.lock")

        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9189=remote:spot-b"}):
            (rs,) = lab_paths.gpu_slots()
            self.assertTrue(rs["remote"])
            self.assertEqual(rs["name"], "spot-b")

        pool_json = lab_dir / "gpu_pool.json"
        pool_json.write_text(
            json.dumps([
                {"url": "http://127.0.0.1:8188", "cuda": "0", "remote": False},
                {"url": "http://127.0.0.1:9190", "remote": True, "name": "gcp-spot-1", "host": "vm-1"},
            ]),
            encoding="utf-8",
        )
        jslots = lab_paths.gpu_slots()
        self.assertEqual(len(jslots), 2)
        self.assertTrue(jslots[1]["remote"])
        self.assertEqual(jslots[1]["host"], "vm-1")

    def test_remote_slot_requires_positive_budget_and_leases_exclusively(self) -> None:
        pool_txt = self.tmp / "_claude_lab" / "gpu_pool.txt"
        pool_txt.parent.mkdir(parents=True, exist_ok=True)
        pool_txt.write_text(
            "http://127.0.0.1:8188=0\n"
            "gcp-spot-0 = http://127.0.0.1:9188 remote=true host=rp-spot-1\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError), gs.gpu_slot("gcp-spot-0", **QUIET):
            pass
        with self.assertRaises(ValueError), gs.gpu_slot("gcp-spot-0", budget_usd=0.0, **QUIET):
            pass

        events: list[str] = []
        with gs.gpu_slot("gcp-spot-0", purpose="parity gate", budget_usd=15.0, **QUIET) as slot:
            self.assertTrue(slot["remote"])
            holder = json.loads(gs.holder_file(slot).read_text(encoding="utf-8"))
            self.assertEqual(holder["host"], "rp-spot-1")
            self.assertTrue(holder["remote"])
            self.assertEqual(holder["budget_usd"], 15.0)

            def waiter() -> None:
                with gs.gpu_slot("gcp-spot-0", purpose="second job", budget_usd=10.0, **QUIET):
                    events.append("second")

            t = threading.Thread(target=waiter)
            t.start()
            time.sleep(0.15)
            self.assertEqual(events, [])
            events.append("first_done")
        t.join(5)
        self.assertEqual(events, ["first_done", "second"])

    def test_auto_acquire_skips_remote_unless_include_remote(self) -> None:
        with patch.dict(
            os.environ,
            {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9188=remote:gcp-0,http://127.0.0.1:8188=0"},
        ):
            hold, slot = lab_paths.acquire_slot(poll=0.02, announce=lambda _: None)
            self.assertFalse(slot["remote"])
            self.assertEqual(slot["url"], "http://127.0.0.1:8188")
            hold.release()

    def test_slot_env_and_fetch_output_force_view_for_remote(self) -> None:
        remote_slot = {
            "index": 1,
            "name": "gcp-spot-0",
            "url": "http://127.0.0.1:9188",
            "cuda": None,
            "remote": True,
            "host": "rp-spot-1",
            "lock": self.tmp / "remote.lock",
        }
        base_env = {
            "COMFYUI_OUTPUT_DIR": str(self.tmp / "local_out"),
            "CUDA_VISIBLE_DEVICES": "0",
        }
        renv = lab_paths.slot_env(remote_slot, base_env)
        self.assertEqual(renv["COMFYUI_URL"], "http://127.0.0.1:9188")
        self.assertEqual(renv["ROGUE_PLAY_REMOTE_SLOT"], "1")
        self.assertNotIn("COMFYUI_OUTPUT_DIR", renv)
        self.assertNotIn("CUDA_VISIBLE_DEVICES", renv)

        dest = self.tmp / "fetched.png"
        with patch.dict(os.environ, {**renv, "COMFYUI_OUTPUT_DIR": str(self.tmp / "missing_local")}), patch(
            "urllib.request.urlopen",
            return_value=_FakeResp(b"PNGDATA"),
        ) as mock_open:
            run_t1_baseline.fetch_output({"filename": "x.png", "subfolder": ""}, dest)
            self.assertEqual(dest.read_bytes(), b"PNGDATA")
            self.assertIn("/view?filename=x.png", mock_open.call_args.args[0])

    def test_ready_json_provenance_and_remote_slot_record(self) -> None:
        ready_file = self.tmp / "READY.json"
        ready_file.write_text(
            json.dumps({
                "host": "rp-comfy-spot-1",
                "gpu_name": "NVIDIA L4",
                "comfy_commit": "abc123",
                "ready_sha256": "deadbeef" * 8,
            }),
            encoding="utf-8",
        )
        slot = {
            "index": 2,
            "name": "gcp-spot-0",
            "url": "http://127.0.0.1:9188",
            "cuda": None,
            "remote": True,
            "host": "rp-comfy-spot-1",
            "ready_path": str(ready_file),
        }
        ready = lab_paths.read_ready_info(slot)
        self.assertIsNotNone(ready)
        rec = lab_paths.slot_record(slot, "dynamic", ready=ready)
        self.assertTrue(rec["remote"])
        self.assertEqual(rec["host"], "rp-comfy-spot-1")
        self.assertEqual(rec["gpu_name"], "NVIDIA L4")
        self.assertEqual(rec["ready_sha256"], "deadbeef" * 8)

        local_rec = lab_paths.slot_record({"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0"}, "dynamic")
        self.assertEqual(
            local_rec,
            {"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0", "render_mode": "dynamic"},
        )


if __name__ == "__main__":
    unittest.main()
