"""Worktree selector: allowlist, multi-read merge, id-qualified lookups, one write target."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_overseer
from src.artlab.server import serve
from src.dashboard.files import worktrees
from src.dashboard.review import gallery, media
from src.dashboard.review.blind.pairs import packs_root
from src.shared.errors import JobError


def _git(cwd: Path, *args: str) -> None:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=env)


def _init_repo(base: Path) -> tuple[Path, Path]:
    main = base / "Project-Rogue-Play"
    main.mkdir()
    _git(main, "init", "-b", "main")
    _git(main, "config", "user.email", "test@example.com")
    _git(main, "config", "user.name", "Test")
    (main / "README").write_text("x\n")
    _git(main, "add", "README")
    _git(main, "commit", "-m", "init")
    parent = base / "Project-Rogue-Play.worktrees"
    parent.mkdir()
    lab = parent / "art-lab"
    _git(main, "worktree", "add", "-b", "agent/art-lab", str(lab))
    return main, lab


class WorktreeSelectorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.main, self.lab = _init_repo(base)
        self.data = base / "data"
        self.data.mkdir()
        # Existing media tests set these; they must not leak into merge tests.
        env = {
            "ROGUE_PLAY_DATA": str(self.data),
            "ROGUE_PLAY_HOT": str(base / "hot"),
        }
        self._env = patch.dict(os.environ, env, clear=False)
        self._env.start()
        self.addCleanup(self._env.stop)
        keys = ("ROGUE_PLAY_MEDIA_CLIPS", "ROGUE_PLAY_MEDIA_CONCEPTS",
                "ROGUE_PLAY_MEDIA_MODELS", "ROGUE_PLAY_PACKS")
        saved = {key: os.environ.get(key) for key in keys}
        for key in keys:
            os.environ.pop(key, None)

        def _restore_media_env() -> None:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        self.addCleanup(_restore_media_env)
        self._repo = patch("src.dashboard.files.worktrees.repo_root", side_effect=lambda: self.main.resolve())
        self._data = patch("src.dashboard.files.worktrees.data_root", side_effect=lambda: self.data.resolve())
        self._repo.start()
        self._data.start()
        self.addCleanup(self._repo.stop)
        self.addCleanup(self._data.stop)
        worktrees.reset_selection()
        self.addCleanup(worktrees.reset_selection)

    def test_allowlist_and_default_selection(self):
        entries = {row["id"]: row for row in worktrees.list_entries()}
        self.assertIn("main", entries)
        self.assertIn("art-lab", entries)
        self.assertTrue(entries["main"]["is_current"])
        self.assertFalse(entries["art-lab"]["is_current"])
        self.assertEqual(entries["art-lab"]["branch"], "agent/art-lab")
        self.assertFalse(entries["art-lab"]["detached"])
        state = worktrees.state()
        self.assertEqual(state["read"], ["main"])
        self.assertEqual(state["write"], "main")

    def test_set_state_and_rejections(self):
        out = worktrees.set_state(["art-lab", "main"], "art-lab")
        self.assertEqual(out["read"], ["art-lab", "main"])
        self.assertEqual(out["write"], "art-lab")
        # Write may be a tree that is not in the read set.
        out = worktrees.set_state(["main"], "art-lab")
        self.assertEqual(out["read"], ["main"])
        self.assertEqual(out["write"], "art-lab")
        # Select by path as well as id.
        out = worktrees.set_state([str(self.lab)], str(self.main))
        self.assertEqual(out["read"], ["art-lab"])
        self.assertEqual(out["write"], "main")
        with self.assertRaises(JobError):
            worktrees.set_state([], "main")
        with self.assertRaises(JobError):
            worktrees.set_state(["main"], "nope")
        with self.assertRaises(JobError):
            worktrees.set_state(["main"], str(self.main / ".." / "secret"))
        with self.assertRaises(JobError):
            worktrees.set_state(["main"], "/etc")
        with self.assertRaises(JobError):
            worktrees.set_state(["main\x00"], "main")

    def test_media_merge_lookups_and_verdicts(self):
        (self.main / "game" / "art" / "concepts").mkdir(parents=True)
        (self.lab / "game" / "art" / "concepts").mkdir(parents=True)
        (self.main / "game" / "art" / "concepts" / "card.png").write_bytes(b"MAINPNG")
        (self.lab / "game" / "art" / "concepts" / "card.png").write_bytes(b"LABPNG")
        (self.main / "game" / "art" / "concepts" / "main-only.png").write_bytes(b"M")
        (self.lab / "game" / "art" / "concepts" / "lab-only.png").write_bytes(b"L")
        (self.main / "game" / "art" / "concepts" / "only-main").mkdir()
        (self.lab / "game" / "art" / "concepts" / "only-lab").mkdir()
        worktrees.set_state(["main", "art-lab"], "art-lab")
        listing = media.list_dir("concepts", "")
        names = {(f["name"], f.get("worktree")) for f in listing["files"]}
        self.assertIn(("card.png", "main"), names)
        self.assertIn(("card.png", "art-lab"), names)
        self.assertIn(("main-only.png", "main"), names)
        self.assertIn(("lab-only.png", "art-lab"), names)
        self.assertTrue({"only-main", "only-lab"}.issubset(set(listing["dirs"])))
        path, _ = media.file_info("concepts", "card.png", "art-lab")
        self.assertEqual(path.read_bytes(), b"LABPNG")
        path, _ = media.file_info("concepts", "card.png", "main")
        self.assertEqual(path.read_bytes(), b"MAINPNG")
        media.save_verdict("concepts", "card.png", "keep", "from lab", True, "art-lab")
        media.save_verdict("concepts", "card.png", "reject", "from main", False, "main")
        rows = media.latest_verdicts("concepts")["verdicts"]
        by_tree = {row["worktree"]: row for row in rows if row.get("path") == "card.png"}
        self.assertEqual(by_tree["art-lab"]["verdict"], "keep")
        self.assertEqual(by_tree["main"]["verdict"], "reject")
        # Historical untagged rows are still returned.
        log = self.data / "media" / "verdicts.jsonl"
        with log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({
                "ts": 1, "root": "concepts", "path": "legacy.png",
                "verdict": "maybe", "note": "old", "watched_all": False, "size": 1,
            }) + "\n")
        legacy = [row for row in media.latest_verdicts("concepts")["verdicts"] if row["path"] == "legacy.png"]
        self.assertEqual(legacy[0]["verdict"], "maybe")
        self.assertNotIn("worktree", legacy[0])

    def test_write_target_and_env_override(self):
        for tree in (self.main, self.lab):
            folder = tree / "game" / "build" / "art_samples"
            folder.mkdir(parents=True)
        worktrees.set_state(["main"], "art-lab")
        self.assertEqual(packs_root(), (self.lab / "game" / "build" / "art_samples").resolve())
        worktrees.set_state(["main"], "main")
        self.assertEqual(packs_root(), (self.main / "game" / "build" / "art_samples").resolve())
        other = Path(self._tmp.name) / "override"
        other.mkdir()
        (other / "still.png").write_bytes(b"O")
        os.environ["ROGUE_PLAY_MEDIA_CONCEPTS"] = str(other)
        self.addCleanup(lambda: os.environ.pop("ROGUE_PLAY_MEDIA_CONCEPTS", None))
        worktrees.set_state(["main", "art-lab"], "art-lab")
        listing = media.list_dir("concepts", "")
        self.assertEqual([f["name"] for f in listing["files"]], ["still.png"])

    def test_gallery_merge(self):
        for tree, name in ((self.main, "main.png"), (self.lab, "lab.png")):
            folder = tree / "game" / "build" / "art_samples" / "pack"
            folder.mkdir(parents=True)
            (folder / name).write_bytes(b"\x89PNG")
        worktrees.set_state(["main", "art-lab"], "main")
        listing = gallery.list_dir("pack")
        names = {(img["name"], img.get("worktree")) for img in listing["images"]}
        self.assertEqual(names, {("main.png", "main"), ("lab.png", "art-lab")})
        data, _ = gallery.image_file("pack/lab.png", "art-lab")
        self.assertEqual(data[:4], b"\x89PNG")
        with self.assertRaises(JobError):
            gallery.image_file("pack/lab.png")

    def test_http_get_and_put(self):
        token = bootstrap_overseer("test-overseer")
        headers = {"Authorization": "Bearer " + token}
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        with urllib.request.urlopen(urllib.request.Request(f"{base}/worktrees", headers=headers)) as response:
            body = json.load(response)
        ids = {row["id"] for row in body["worktrees"]}
        self.assertTrue({"main", "art-lab"}.issubset(ids))
        self.assertEqual(body["write"], "main")
        payload = json.dumps({"read": ["main", "art-lab"], "write": "art-lab"}).encode()
        req = urllib.request.Request(
            f"{base}/worktree", data=payload, method="PUT",
            headers={**headers, "content-type": "application/json"},
        )
        with urllib.request.urlopen(req) as response:
            body = json.load(response)
        self.assertEqual(body["read"], ["main", "art-lab"])
        self.assertEqual(body["write"], "art-lab")
        bad = json.dumps({"read": ["main"], "write": "/etc/passwd"}).encode()
        req = urllib.request.Request(
            f"{base}/worktree", data=bad, method="PUT",
            headers={**headers, "content-type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertIn(ctx.exception.code, {400, 404})
        ctx.exception.close()


if __name__ == "__main__":
    unittest.main()
