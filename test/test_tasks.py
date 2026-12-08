"""Overseer dashboard tasks: store, CLI, API validation, unreviewed and seen counts."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_overseer
from src.artlab.server import serve
from src.dashboard.overseer import tasks
from src.dashboard.review import media
from src.main import main
from src.shared.errors import JobError


class TaskStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.base / "data"), "ROGUE_PLAY_HOT": str(self.base / "hot")})
        env.start()
        self.addCleanup(env.stop)

    def test_create_list_and_status_transitions(self):
        created = tasks.create(
            "Review Verdigris batch",
            "Five combat stills",
            where="Review / concepts / mob-1",
            created_by="codex",
            items=["art-lab:game/art/concepts/mob-1/a.png"],
        )
        self.assertEqual(created["status"], "pending")
        self.assertEqual(created["created_by"], "codex")
        self.assertEqual(created["items"][0], {"worktree": "art-lab", "root": "concepts", "path": "mob-1/a.png"})
        self.assertTrue(created["link"].startswith("#/review?"))
        self.assertIn("worktree=art-lab", created["link"])
        self.assertIn("library=concepts", created["link"])
        self.assertIn("mob-1/a.png", created["link"])
        self.assertIsNone(created["read_at"])
        listed = tasks.list_tasks("pending")
        self.assertEqual(listed["pending"], 1)
        self.assertEqual(listed["unread"], 1)
        self.assertEqual(listed["tasks"][0]["id"], created["id"])

        started = tasks.update(created["id"], status="in_progress")
        self.assertEqual(started["status"], "in_progress")
        self.assertEqual(started["history"][-1]["status"], "in_progress")
        done = tasks.update(created["id"], status="done", note="looks good")
        self.assertEqual(done["status"], "done")
        self.assertEqual(done["history"][-1]["note"], "looks good")
        with self.assertRaises(JobError):
            tasks.update(created["id"], status="rejected")
        reopened = tasks.update(created["id"], status="pending")
        self.assertEqual(reopened["status"], "pending")
        rejected = tasks.update(created["id"], status="rejected", note="hands")
        self.assertEqual(rejected["status"], "rejected")
        read = tasks.update(created["id"], read=True)
        self.assertTrue(read["read_at"])

    def test_bad_links_and_items_rejected(self):
        with self.assertRaises(JobError):
            tasks.validate_link("https://example.com")
        with self.assertRaises(JobError):
            tasks.validate_link("javascript:alert(1)")
        with self.assertRaises(JobError):
            tasks.validate_link("#/nope")
        with self.assertRaises(JobError):
            tasks.validate_link("#/review?next=https://evil.example")
        self.assertEqual(tasks.validate_link("#/review?worktree=art-lab"), "#/review?worktree=art-lab")
        self.assertEqual(tasks.validate_link("#/inspect?a=ui:x.png&b=ui:y.png"), "#/inspect?a=ui:x.png&b=ui:y.png")
        self.assertEqual(tasks.validate_link("#/atlas?pin=annex"), "#/atlas?pin=annex")
        self.assertEqual(tasks.validate_link(""), "")
        self.assertEqual(tasks.parse_item("main:game/art/ui/icons/contact_sheet.png"), {
            "worktree": "main",
            "root": "ui",
            "path": "icons/contact_sheet.png",
        })
        self.assertEqual(tasks.parse_item("main:game/art/models/props/lantern.glb"), {
            "worktree": "main",
            "root": "art_models",
            "path": "props/lantern.glb",
        })
        self.assertEqual(tasks.parse_item("main:ui:icons/cost.png"), {
            "worktree": "main",
            "root": "ui",
            "path": "icons/cost.png",
        })
        self.assertEqual(tasks.parse_item("main:art_models:props/lantern.glb"), {
            "worktree": "main",
            "root": "art_models",
            "path": "props/lantern.glb",
        })
        with self.assertRaises(JobError):
            tasks.parse_item("art-lab:etc/passwd")
        with self.assertRaises(JobError):
            tasks.parse_item("art-lab:game/art/concepts/../secret.png")
        with self.assertRaises(JobError):
            tasks.create("Title", "Desc", created_by="codex", link="https://example.com")
        with self.assertRaises(JobError):
            tasks.create("", "Desc", created_by="codex")
        with self.assertRaises(JobError):
            tasks.create("Title", "Desc", created_by="")

    def test_cli_add_list_update(self):
        self.assertEqual(
            main([
                "task", "add",
                "--title", "Check clips",
                "--description", "Watch the new take",
                "--where", "Review / clips",
                "--by", "rogue-play",
                "--item", "art-lab:temp/renders/clips/cut/take.ogv",
                "--link", "#/review?worktree=art-lab&library=clips&paths=cut/take.ogv",
            ]),
            0,
        )
        listed = tasks.list_tasks()
        self.assertEqual(len(listed["tasks"]), 1)
        task_id = listed["tasks"][0]["id"]
        self.assertEqual(listed["tasks"][0]["created_by"], "rogue-play")
        self.assertEqual(main(["task", "list", "--status", "pending"]), 0)
        self.assertEqual(main(["task", "update", task_id, "--status", "in_progress", "--note", "started", "--read"]), 0)
        updated = tasks.get_task(task_id)
        self.assertEqual(updated["status"], "in_progress")
        self.assertTrue(updated["read_at"])
        self.assertEqual(updated["history"][-1]["note"], "started")


class TaskApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(Path(self._tmp.name) / "data"),
            "ROGUE_PLAY_HOT": str(Path(self._tmp.name) / "hot"),
        })
        env.start()
        self.addCleanup(env.stop)
        self.headers = {"Authorization": "Bearer " + bootstrap_overseer("test-overseer")}
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def _json(self, method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
        body = None if payload is None else json.dumps(payload).encode()
        headers = {**self.headers}
        if body is not None:
            headers["content-type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            payload_out = json.loads(exc.read().decode() or "{}")
            exc.close()
            return exc.code, payload_out

    def test_http_create_update_and_bad_link(self):
        status, created = self._json("POST", "/tasks", {
            "title": "Review stills",
            "description": "Identity pass",
            "where": "Review / concepts",
            "created_by": "codex",
            "items": ["art-lab:concepts:mob-1/v.png"],
        })
        self.assertEqual(status, 201)
        self.assertEqual(created["status"], "pending")
        self.assertIn("mob-1/v.png", created["link"])
        status, listed = self._json("GET", "/tasks?status=pending")
        self.assertEqual(status, 200)
        self.assertEqual(listed["pending"], 1)
        status, patched = self._json("PATCH", f"/tasks/{created['id']}", {"status": "in_progress"})
        self.assertEqual(status, 200)
        self.assertEqual(patched["status"], "in_progress")
        status, rejected = self._json("PATCH", f"/tasks/{created['id']}", {"status": "rejected", "note": "off model"})
        self.assertEqual(status, 200)
        self.assertEqual(rejected["status"], "rejected")
        status, bad_move = self._json("PATCH", f"/tasks/{created['id']}", {"status": "done"})
        self.assertEqual(status, 400)
        status, bad_link = self._json("POST", "/tasks", {
            "title": "Nope",
            "description": "external",
            "created_by": "codex",
            "link": "https://example.com",
        })
        self.assertEqual(status, 400)
        self.assertIn("hash route", str(bad_link.get("error") or bad_link))
        status, js = self._json("POST", "/tasks", {
            "title": "Nope",
            "description": "js",
            "created_by": "codex",
            "link": "javascript:alert(1)",
        })
        self.assertEqual(status, 400)
        status, marked = self._json("POST", "/tasks/read", {})
        self.assertEqual(status, 200)
        self.assertIn("tasks", marked)


class UnreviewedTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.clips = base / "clips"
        (self.clips / "cut").mkdir(parents=True)
        (self.clips / "cut" / "take_seed7.ogv").write_bytes(b"clip")
        (self.clips / "cut" / "take_seed8.ogv").write_bytes(b"clip2")
        concepts = base / "concepts"
        (concepts / "mob-1").mkdir(parents=True)
        (concepts / "mob-1" / "new.png").write_bytes(b"img")
        (base / "models").mkdir()
        (base / "models" / "prop.glb").write_bytes(b"glb")
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(base / "data"),
            "ROGUE_PLAY_HOT": str(base / "hot"),
            "ROGUE_PLAY_MEDIA_CLIPS": str(self.clips),
            "ROGUE_PLAY_MEDIA_CONCEPTS": str(concepts),
            "ROGUE_PLAY_MEDIA_MODELS": str(base / "models"),
            "ROGUE_PLAY_MEDIA_UI": str(base / "ui-empty"),
            "ROGUE_PLAY_MEDIA_ART_MODELS": str(base / "art-models-empty"),
            "ROGUE_PLAY_MEDIA_OUTFITS": str(base / "outfits-empty"),
        })
        env.start()
        self.addCleanup(env.stop)

    def test_unreviewed_counts_drop_after_verdict(self):
        summary = media.unreviewed()
        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["by_root"]["clips"], 2)
        self.assertEqual(summary["by_root"]["concepts"], 1)
        self.assertEqual(summary["by_root"]["models"], 1)
        files = {row["name"]: row for row in media.list_dir("clips", "cut")["files"]}
        self.assertFalse(files["take_seed7.ogv"]["reviewed"])
        media.save_verdict("clips", "cut/take_seed7.ogv", "keep", "ok", True)
        files = {row["name"]: row for row in media.list_dir("clips", "cut")["files"]}
        self.assertTrue(files["take_seed7.ogv"]["reviewed"])
        self.assertFalse(files["take_seed8.ogv"]["reviewed"])
        summary = media.unreviewed()
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["by_root"]["clips"], 1)

    def test_unreviewed_http(self):
        headers = {"Authorization": "Bearer " + bootstrap_overseer("test-overseer")}
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        with urllib.request.urlopen(urllib.request.Request(f"http://{host}:{port}/media/unreviewed", headers=headers)) as response:
            body = json.load(response)
        self.assertEqual(body["total"], 4)
        self.assertEqual(body["by_root"]["concepts"], 1)


class SeenTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.clips = base / "clips"
        (self.clips / "cut").mkdir(parents=True)
        (self.clips / "cut" / "take_seed7.ogv").write_bytes(b"clip")
        (self.clips / "cut" / "take_seed8.ogv").write_bytes(b"clip2")
        concepts = base / "concepts"
        (concepts / "mob-1").mkdir(parents=True)
        (concepts / "mob-1" / "new.png").write_bytes(b"img")
        (base / "models").mkdir()
        (base / "models" / "prop.glb").write_bytes(b"glb")
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(base / "data"),
            "ROGUE_PLAY_HOT": str(base / "hot"),
            "ROGUE_PLAY_MEDIA_CLIPS": str(self.clips),
            "ROGUE_PLAY_MEDIA_CONCEPTS": str(concepts),
            "ROGUE_PLAY_MEDIA_MODELS": str(base / "models"),
            "ROGUE_PLAY_MEDIA_UI": str(base / "ui-empty"),
            "ROGUE_PLAY_MEDIA_ART_MODELS": str(base / "art-models-empty"),
            "ROGUE_PLAY_MEDIA_OUTFITS": str(base / "outfits-empty"),
        })
        env.start()
        self.addCleanup(env.stop)

    def test_seen_clears_unreviewed_without_a_verdict(self):
        summary = media.unreviewed()
        self.assertEqual(summary["total"], 4)
        files = {row["name"]: row for row in media.list_dir("concepts", "mob-1")["files"]}
        self.assertFalse(files["new.png"]["reviewed"])
        self.assertFalse(files["new.png"]["seen"])
        marked = media.mark_seen("concepts", "mob-1/new.png")
        self.assertEqual(marked["path"], "mob-1/new.png")
        self.assertEqual(marked["root"], "concepts")
        store = Path(os.environ["ROGUE_PLAY_DATA"]) / "dashboard" / "seen.json"
        self.assertTrue(store.is_file())
        files = {row["name"]: row for row in media.list_dir("concepts", "mob-1")["files"]}
        self.assertFalse(files["new.png"]["reviewed"])
        self.assertTrue(files["new.png"]["seen"])
        summary = media.unreviewed()
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["by_root"]["concepts"], 0)
        media.mark_seen("concepts", "mob-1/new.png")
        self.assertEqual(media.unreviewed()["total"], 3)
        with self.assertRaises(JobError):
            media.mark_seen("concepts", "mob-1/missing.png")
        with self.assertRaises(JobError):
            media.mark_seen("packs", "still.png")

    def test_seen_http(self):
        headers = {"Authorization": "Bearer " + bootstrap_overseer("test-overseer")}
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        payload = json.dumps({"root": "clips", "path": "cut/take_seed7.ogv"}).encode()
        req = urllib.request.Request(
            f"http://{host}:{port}/media/seen",
            data=payload,
            headers={**headers, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as response:
            body = json.load(response)
        self.assertEqual(body["path"], "cut/take_seed7.ogv")
        with urllib.request.urlopen(urllib.request.Request(f"http://{host}:{port}/media/unreviewed", headers=headers)) as response:
            summary = json.load(response)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["by_root"]["clips"], 1)




if __name__ == "__main__":
    unittest.main()
