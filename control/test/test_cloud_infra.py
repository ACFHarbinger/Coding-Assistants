"""Offline unit tests for GCP cloud lane scripts, lock/manifest generation, kill switch, and parity gate."""

from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from rp_host import HOST, require_host

REPO = HOST
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

require_host("infra/cloud/generate_lock.py")

from infra.cloud import banned_assets, generate_lock
from infra.cloud.gcp import parity_gate
from infra.cloud.gcp.billing_killswitch import main as killswitch


class CloudManifestAndLockTests(unittest.TestCase):
    def test_committed_lock_and_models_toml_exclude_banned_lora_and_host_paths(self) -> None:
        lock_path = REPO / "infra/cloud/comfy.lock"
        models_path = REPO / "infra/cloud/models.toml"
        lock_text = lock_path.read_text(encoding="utf-8")
        models_text = models_path.read_text(encoding="utf-8")
        self.assertNotIn("/home/", lock_text)
        self.assertNotIn("/home/", models_text)

        lock_data = json.loads(lock_text)
        self.assertEqual(lock_data["schema"], "rp-comfy-lock@1")
        self.assertEqual(len(lock_data["comfyui"]["commit"]), 40)

        manifest = tomllib.loads(models_text)
        self.assertEqual(manifest["schema"], "rp-models-manifest@1")
        self.assertEqual(manifest["default_profile"], "t1_style_lab")
        for item in manifest["models"]:
            self.assertFalse(banned_assets.contains_banned(item["loader_path"]))
            self.assertFalse(banned_assets.contains_banned(item["id"]))
            self.assertFalse(banned_assets.is_banned_weight(item["sha256"]))
            self.assertEqual(item["tier_scope"], "t1")
            self.assertEqual(len(item["sha256"]), 64)
            if item["category"] == "loras":
                self.assertTrue(item["upload_requires_approval"])
                self.assertEqual(item["visibility"], "private_gcs")

    def test_generate_lock_synthetic_repo_excludes_banned_lora_and_hashes_accurately(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ComfyUI"
            root.mkdir(parents=True)
            subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
            (root / "requirements.txt").write_text("torch==2.5.0\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "init"], check=True)

            # Custom nodes: 1 git repo, 1 tarball marker, 1 unpinned
            n_git = root / "custom_nodes" / "ComfyUI-TestNode"
            n_git.mkdir(parents=True)
            subprocess.run(["git", "-C", str(n_git), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(n_git), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(n_git), "config", "user.name", "Test"], check=True)
            (n_git / "init.py").write_text("# node\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(n_git), "add", "."], check=True)
            subprocess.run(["git", "-C", str(n_git), "commit", "-q", "-m", "node"], check=True)

            n_tar = root / "custom_nodes" / "ComfyUI-ppm"
            n_tar.mkdir()
            (n_tar / "INSTALLED_FROM.txt").write_text(
                "Source: https://github.com/pamparamm/ComfyUI-ppm\nCommit: b273ad410a8f259f2b316d2a021303fc013f8b79\n",
                encoding="utf-8",
            )
            (root / "custom_nodes" / "local_unpinned").mkdir()

            models_dir = root / "models"
            for rel in generate_lock.T1_STYLE_LAB_PATHS:
                p = models_dir / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(f"weights:{rel}".encode())
            # Add the placeholder-named banned LoRA to confirm hard exclusion even under scope=all
            banned = models_dir / "loras" / "BANNED_STYLE_LORA.safetensors"
            banned.write_bytes(b"forbidden")

            lock = generate_lock.build_comfy_lock(root)
            by_name = {n["name"]: n for n in lock["custom_nodes"]}
            self.assertTrue(by_name["ComfyUI-TestNode"]["install"])
            self.assertEqual(by_name["ComfyUI-ppm"]["source_type"], "tarball")
            self.assertFalse(by_name["local_unpinned"]["install"])

            manifest = generate_lock.build_models_manifest(root, scope="all")
            paths = [m["loader_path"] for m in manifest["models"]]
            self.assertNotIn("loras/BANNED_STYLE_LORA.safetensors", paths)
            parsed = tomllib.loads(generate_lock.render_models_toml(manifest))
            expected_sha = hashlib.sha256(b"weights:loras/ref_char_01.safetensors").hexdigest()
            ref_char_01 = next(m for m in parsed["models"] if m["id"] == "ref_char_01")
            self.assertEqual(ref_char_01["sha256"], expected_sha)


class BillingKillswitchTests(unittest.TestCase):
    def test_parse_and_disable_logic(self) -> None:
        raw = base64.b64encode(
            json.dumps({"costAmount": 19.5, "budgetAmount": 25.0, "alertThresholdExceeded": 0.75}).encode("utf-8")
        ).decode("ascii")
        payload = killswitch.decode_pubsub_payload({"data": {"message": {"data": raw}}})
        cost, budget, thresh = killswitch.parse_budget_event(payload)
        self.assertFalse(killswitch.should_disable_billing(cost, budget, thresh))
        self.assertTrue(killswitch.should_disable_billing(25.0, 25.0, 1.0))

        svc = MagicMock()
        svc.projects.return_value.getBillingInfo.return_value.execute.return_value = {"billingEnabled": True}
        self.assertEqual(
            killswitch.disable_project_billing("rp-test", billing_service=svc, dry_run=True),
            "dry_run",
        )
        svc.projects.return_value.updateBillingInfo.assert_not_called()

        self.assertEqual(
            killswitch.disable_project_billing("rp-test", billing_service=svc, dry_run=False),
            "disabled",
        )
        svc.projects.return_value.updateBillingInfo.assert_called_once()


class ParityGateAndScriptsTests(unittest.TestCase):
    def test_parity_gate_t1_guards_and_verdict(self) -> None:
        with self.assertRaises(ValueError):
            parity_gate.validate_t1_only(
                {"workflow_defaults": {"loras": [["BANNED_STYLE_LORA.safetensors", 1.0]]}, "shots": {"a": {}}}
            )
        with self.assertRaises(ValueError):
            parity_gate.validate_t1_only({"tier": "t2", "workflow_defaults": {"loras": []}, "shots": {"t2_1": {}}})

        base_s = {
            "composite_score": 0.7200,
            "per_image": [{"file": "dev1_cap_s101.png", "dino_style_cos": 0.95, "dino_cos": 0.70, "siglip_cos": 0.86}],
        }
        close_s = {
            "composite_score": 0.7240,
            "per_image": [{"file": "dev1_cap_s101.png", "dino_style_cos": 0.952, "dino_cos": 0.703, "siglip_cos": 0.861}],
        }
        far_s = {
            "composite_score": 0.7000,
            "per_image": [{"file": "dev1_cap_s101.png", "dino_style_cos": 0.90, "dino_cos": 0.65, "siglip_cos": 0.82}],
        }
        self.assertEqual(parity_gate.evaluate_parity(base_s, close_s, base_s, close_s)["verdict"], "PASS")
        self.assertEqual(parity_gate.evaluate_parity(base_s, far_s, base_s, close_s)["verdict"], "FAIL")

    def test_parity_gate_requires_a_positive_budget_also_for_a_loopback_tunnel(self) -> None:
        # Its documented server is a loopback tunnel, which no host test can call remote: the
        # budget is required whatever the URL, and "not a number" is not a budget.
        for raw in ("0", "-1", "nan", "NaN"):
            for target in (["--remote-url", "http://127.0.0.1:9188"], ["--remote-slot", "0"]):
                with self.subTest(budget=raw, target=target[0]), \
                        self.assertRaisesRegex(SystemExit, "--budget-usd must be > 0"):
                    parity_gate.main(["--budget-usd", raw, *target, "--dry-run"])

    def test_shell_scripts_syntax_dry_runs_and_bootstrap_hash_mismatch(self) -> None:
        scripts = [
            REPO / "infra/cloud/bootstrap_comfy.sh",
            REPO / "infra/cloud/idle_autostop.sh",
            REPO / "infra/cloud/gcp/setup_project.sh",
            REPO / "infra/cloud/gcp/launch_spot.sh",
            REPO / "infra/cloud/gcp/teardown.sh",
        ]
        subprocess.run(["bash", "-n", *[str(s) for s in scripts]], check=True)

        setup_out = subprocess.run(
            [
                str(REPO / "infra/cloud/gcp/setup_project.sh"),
                "--project",
                "rp-test-proj",
                "--billing-account",
                "000000-000000-000000",
                "--budget-usd",
                "25",
                "--bucket",
                "rp-test-bucket",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertIn("[DRY-RUN]", setup_out)
        self.assertIn("billing-killswitch", setup_out)

        # launch_spot.sh must require --budget-usd and reject --tier t2 by default
        bad_launch = subprocess.run(
            [str(REPO / "infra/cloud/gcp/launch_spot.sh"), "--project", "rp-test-proj", "--bucket", "b"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(bad_launch.returncode, 0)

        t2_launch = subprocess.run(
            [
                str(REPO / "infra/cloud/gcp/launch_spot.sh"),
                "--project",
                "rp-test-proj",
                "--bucket",
                "b",
                "--budget-usd",
                "25",
                "--tier",
                "t2",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(t2_launch.returncode, 0)

        # bootstrap_comfy.sh --check-only refuses corrupted model hash
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            lock_p = troot / "comfy.lock"
            lock_p.write_text(
                json.dumps({"comfyui": {"url": "https://example.com/c.git", "commit": "abc"}, "custom_nodes": []}),
                encoding="utf-8",
            )
            models_p = troot / "models.toml"
            good_bytes = b"good-checkpoint"
            good_sha = hashlib.sha256(good_bytes).hexdigest()
            manifest = {
                "schema": "rp-models-manifest@1",
                "generated_at": "2026-12-01T00:00:00Z",
                "default_profile": "t1_style_lab",
                **banned_assets.manifest_fields(),
                "profiles": {"t1_style_lab": {"tier_scope": "t1", "required": ["wai"]}},
                "models": [
                    {
                        "id": "wai",
                        "name": "wai.safetensors",
                        "loader_path": "checkpoints/wai.safetensors",
                        "category": "checkpoints",
                        "size_bytes": len(good_bytes),
                        "sha256": good_sha,
                        "serialization": "safetensors",
                        "tier_scope": "t1",
                        "visibility": "gcs_mirror",
                        "upload_requires_approval": False,
                        "source": "gs://bucket/models/checkpoints/wai.safetensors",
                    }
                ],
            }
            models_p.write_text(generate_lock.render_models_toml(manifest), encoding="utf-8")
            install_dir = troot / "srv"
            ckpt = install_dir / "ComfyUI" / "models" / "checkpoints" / "wai.safetensors"
            ckpt.parent.mkdir(parents=True)
            ckpt.write_bytes(b"corrupted-checkpoint")

            mismatch = subprocess.run(
                [
                    str(REPO / "infra/cloud/bootstrap_comfy.sh"),
                    "--lock",
                    str(lock_p),
                    "--models",
                    str(models_p),
                    "--install-dir",
                    str(install_dir),
                    "--check-only",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("Hash mismatch", mismatch.stderr)

            ckpt.write_bytes(good_bytes)
            ok = subprocess.run(
                [
                    str(REPO / "infra/cloud/bootstrap_comfy.sh"),
                    "--lock",
                    str(lock_p),
                    "--models",
                    str(models_p),
                    "--install-dir",
                    str(install_dir),
                    "--check-only",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("[OK] Verified", ok.stdout)
            self.assertTrue((install_dir / "READY.json").is_file())


if __name__ == "__main__":
    unittest.main()


class BannedAssetsTests(unittest.TestCase):
    def test_hash_needle_matches_substring_case_insensitively(self) -> None:
        needles = ((4, hashlib.sha256(b"zorp").hexdigest()),)
        self.assertTrue(banned_assets.contains_banned("loras/ZORP_style-v1.safetensors", needles))
        self.assertFalse(banned_assets.contains_banned("loras/zor_p.safetensors", needles))

    def test_placeholder_and_weight_hash_are_blocked(self) -> None:
        self.assertTrue(banned_assets.contains_banned("loras/Banned_Style_LoRA.safetensors"))
        self.assertTrue(banned_assets.is_banned_weight(next(iter(banned_assets.WEIGHT_SHA256)).upper()))
        self.assertFalse(banned_assets.contains_banned("loras/ref_char_01.safetensors"))
