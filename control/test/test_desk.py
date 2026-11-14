"""Catalog, curation sets, drafts, and the training plan."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_owner
from src.artlab.jobs import JobError
from src.artlab.png_edit import encode_png
from src.artlab.server import serve
from src.desk.catalog import catalog
from src.desk.ledger import hash_model, ledger_rows
from src.desk.training_plan import run_dataset_gate, training_plan


def _png() -> bytes:
    row = bytearray((8, 9, 10) * 8)
    return encode_png(8, 2, 3, [bytearray(row), bytearray(row)])


class DeskTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": self._tmp.name + "/hot"})
        env.start()
        self.addCleanup(env.stop)
        self._old_data = os.environ.get("ROGUE_PLAY_DATA")
        self._old_models = os.environ.get("COMFYUI_MODELS")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name
        os.environ["COMFYUI_MODELS"] = self._tmp.name
        self.token = bootstrap_owner("test-owner")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        if self._old_data is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old_data
        if self._old_models is None:
            os.environ.pop("COMFYUI_MODELS", None)
        else:
            os.environ["COMFYUI_MODELS"] = self._old_models
        self._tmp.cleanup()

    def _call(self, method: str, path: str, payload: dict | None = None, body: bytes | None = None, content_type: str = "application/json"):
        import urllib.error
        import urllib.request

        data = body if body is not None else (None if payload is None else json.dumps(payload).encode())
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("Authorization", "Bearer " + self.token)
        if data is not None:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request) as response:
                raw = response.read()
                parsed = json.loads(raw.decode()) if raw[:1] in (b"{", b"[") else raw
                return response.status, parsed
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode())
            finally:
                exc.close()

    def test_catalog_ledger_and_plan_do_not_launch(self) -> None:
        board = catalog()
        self.assertIn("card_art", {item["name"] for item in board["workflows"]})
        self.assertTrue(all(item["format"] == "rp-comfy-segments@1" for item in board["workflows"]))
        self.assertTrue(any(item["asset_id"] == "card.advance.art" for item in board["prompts"]))
        rows = ledger_rows()
        self.assertTrue(rows["rows"])
        self.assertTrue(all(row["present"] is False for row in rows["rows"]))
        missing = hash_model("checkpoints/Illustrious-XL-v2.0.safetensors")
        self.assertFalse(missing["present"])
        plan = training_plan()
        self.assertEqual(plan["command"], "bash game/tools/art/lora_training/train_lora.sh")
        self.assertEqual(plan["output_name"], "rogue_play_style_v1")
        self.assertTrue(plan["sd_scripts_commit"].startswith("690ea7f"))

    def test_curate_draft_and_rating_roundtrip(self) -> None:
        status, overview = self._call("GET", "/overview")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(overview["prompts"], 1)
        status, created = self._call("POST", "/sets", {"name": "Card art"})
        self.assertEqual(status, 201)
        set_id = created["id"]
        status, image = self._call("POST", f"/sets/{set_id}/image", body=_png(), content_type="image/png")
        self.assertEqual(image["bucket"], "inbox")
        status, _blocked = self._call("POST", f"/sets/{set_id}/caption", {"image": image["name"], "text": "loli portrait"})
        self.assertEqual(status, 422)
        status, captioned = self._call(
            "POST",
            f"/sets/{set_id}/caption",
            {"image": image["name"], "text": "anime wooden training dummy, adult duelist"},
        )
        self.assertEqual(status, 200)
        self.assertIn("dummy", captioned["caption"])
        status, moved = self._call("POST", f"/sets/{set_id}/move", {"image": image["name"], "to": "kept"})
        self.assertEqual(moved["bucket"], "kept")
        status, promoted = self._call("POST", f"/sets/{set_id}/promote", {"adult_confirmed": False})
        self.assertEqual(status, 200)
        self.assertFalse(promoted["training_manifest"])
        ready = Path(promoted["ready_dir"])
        self.assertTrue((ready / image["name"]).is_file())
        self.assertFalse((ready / "dataset_manifest.json").exists())
        self.assertTrue(str(ready).startswith(self._tmp.name))

        status, draft = self._call(
            "POST",
            "/drafts",
            {"title": "Advance", "workflow": "card_art", "asset_id": "card.advance.art", "prompt": "crimson chevrons, adult duelist", "seed": 3},
        )
        self.assertEqual(status, 201)
        status, accepted = self._call("POST", f"/drafts/{draft['id']}/accept")
        self.assertEqual(accepted["job"]["status"], "pending")
        status, rated = self._call("POST", f"/jobs/{accepted['job']['id']}/rating", {"owner_rating": 4})
        self.assertEqual(rated["owner_rating"], 4)
        status, bible = self._call("GET", "/bible")
        self.assertEqual(bible["tier"], "T0")
        self.assertIn("loli", bible["deny_tags"])
        status, gate = self._call("POST", "/training/gate", {"dataset_dir": self._tmp.name})
        self.assertFalse(gate["ok"])
        self.assertTrue(gate["errors"])

    def test_gate_refuses_paths_outside_home(self) -> None:
        try:
            run_dataset_gate("/etc")
        except JobError as exc:
            self.assertIn("home", str(exc))
            return
        self.fail("a path outside the home directory was accepted")


if __name__ == "__main__":
    unittest.main()
