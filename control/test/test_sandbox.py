"""Tests for the throwaway dashboard sandbox seeder and cleaner (#244)."""

from __future__ import annotations

import json
import socket
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.artlab.png_edit import decode_png
from src.dashboard import sandbox
from rp_host import needs_host


class SandboxTests(unittest.TestCase):
    def test_validate_sandbox_root_refuses_real_data_root_and_home(self) -> None:
        with self.assertRaises(ValueError):
            sandbox.validate_sandbox_root(sandbox.real_data_root())
        with self.assertRaises(ValueError):
            sandbox.validate_sandbox_root(Path.home())
        with self.assertRaises(ValueError):
            sandbox.validate_sandbox_root(sandbox.repo_root() / "sandbox")
        self.assertEqual(
            sandbox.validate_sandbox_root(sandbox.default_sandbox_root()),
            sandbox.default_sandbox_root(),
        )

    def test_placeholder_png_generators_produce_valid_8bit_pngs(self) -> None:
        g = sandbox.make_gradient_png(64, 48, (20, 40, 80), (200, 120, 90), (240, 220, 200))
        w, h, bpp, _ = decode_png(g)
        self.assertEqual((w, h, bpp), (64, 48, 3))

        pair = sandbox.make_pair_png(128, 64, ((20, 40, 90), (90, 160, 210)), ((140, 50, 40), (220, 150, 80)))
        pw, ph, pbpp, _ = decode_png(pair)
        self.assertEqual((pw, ph, pbpp), (128, 64, 3))

        pan = sandbox.make_pan_frame_png(120, 80, 20)
        fw, fh, fbpp, _ = decode_png(pan)
        self.assertEqual((fw, fh, fbpp), (120, 80, 3))

    def test_find_spare_port_never_returns_live_port(self) -> None:
        port = sandbox.find_spare_port()
        self.assertNotEqual(port, 8877)
        self.assertGreaterEqual(port, 18877)

    def test_rejects_reserved_or_invalid_port_before_reseed(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "sandbox"
            root.mkdir()
            existing = root / "existing"
            existing.write_text("keep")
            for port in (8877, 0, -1, 65536):
                with self.subTest(port=port), self.assertRaisesRegex(ValueError, "port"):
                    sandbox.run_sandbox(sandbox_root=root, port=port, reseed=True)
                self.assertEqual(existing.read_text(), "keep")

    def test_occupied_port_fails_before_health_probe_or_seed(self) -> None:
        with TemporaryDirectory() as tmp, socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            root = Path(tmp) / "sandbox"
            port = listener.getsockname()[1]
            with patch("src.dashboard.sandbox.runner.wait_for_health") as health:
                with self.assertRaisesRegex(RuntimeError, "exited before binding"):
                    sandbox.run_sandbox(sandbox_root=root, port=port, seed_only=True)
                health.assert_not_called()
            self.assertFalse((root / ".sandbox_seeded.json").exists())

    @needs_host("pipeline/data/comfyui/workflows")
    def test_seed_only_end_to_end_and_clean(self) -> None:
        with TemporaryDirectory(prefix="rp_244_test_") as tmp:
            sb_root = Path(tmp) / "sandbox"
            summary = sandbox.run_sandbox(sandbox_root=sb_root, seed_only=True, reseed=True)
            manifest = summary["manifest"]

            self.assertEqual(manifest["blind_pack"]["name"], "sandbox-demo")
            self.assertEqual(manifest["blind_pack"]["pairs"], ["01", "02", "03", "04"])
            self.assertEqual(len(manifest["jobs"]), 3)
            self.assertEqual(manifest["curation_set"]["id"], "sandbox-set")
            self.assertEqual(len(manifest["curation_set"]["images"]), 3)
            self.assertEqual(len(manifest["drafts"]), 2)
            self.assertGreaterEqual(len(manifest["economy_entries"]), 2)
            self.assertEqual(len(manifest["tasks"]), 2)

            stitch_info = manifest["stitch_run"]
            self.assertTrue(Path(stitch_info["output_path"]).is_file())
            self.assertTrue(stitch_info["has_poses"])
            self.assertTrue(stitch_info["has_match_graph"])
            self.assertTrue(stitch_info["has_adjustments"])

            # Verify manifest persisted under sandbox root (never real ~/RoguePlay-Data)
            saved = json.loads((sb_root / ".sandbox_seeded.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["curation_set"]["id"], "sandbox-set")
            self.assertTrue((sb_root / "packs" / "sandbox-demo" / "PRIVATE" / "mapping.csv").is_file())

            # Clean removes the throwaway sandbox directory cleanly
            sandbox.clean_sandbox(sb_root)
            self.assertFalse(sb_root.exists())


if __name__ == "__main__":
    unittest.main()
