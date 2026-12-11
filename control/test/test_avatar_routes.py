"""Agent avatars (``store/avatars.py``, ``routes/avatar.py``). Ported from the tests in
``crates/hub/src/store/agents/avatar.rs`` and ``src-tauri/src/commands/hub/avatar.rs``, named
per test; the golden cases are in ``test_avatar_replay.py``.
"""

from __future__ import annotations

import base64
import unittest
from urllib.parse import quote

from golden_support import TempCaHome
from src.agents import routes
from src.agents.routes import attachments as attachment_routes
from src.agents.routes import avatar as avatar_routes
from src.agents.store import agents, attachments, avatars, open_hub
from src.agents.store.errors import StoreError
from src.server import accounts
from src.shared.errors import JobError
from src.shared.request import Request
from support import ServerCase


def set_avatar(agent_id: str, filename: str, data_base64: str, mime: str = "image/png") -> dict:
    body = {"agent_id": agent_id, "filename": filename, "mime": mime, "data_base64": data_base64}
    return avatar_routes.hub_set_agent_avatar(Request(args=(), query={}, json=body))


def clear_avatar(agent_id: str) -> dict:
    return avatar_routes.hub_clear_agent_avatar(Request(args=(), query={"agent_id": [agent_id]}))


def fetch(attachment_id: str) -> bytes:
    found = attachment_routes.hub_get_attachment(Request(args=(attachment_id,), query={}))
    return base64.b64decode(found["data_base64"])


class StoreTest(TempCaHome, unittest.TestCase):
    def test_set_agent_avatar_persists_the_attachment_and_updates_the_pointer(self) -> None:
        # store/agents/avatar.rs: set_agent_avatar_persists_the_attachment_and_updates_the_pointer
        with open_hub() as hub:
            updated = avatars.set_agent_avatar(hub, "claude", "avatar.png", "image/png", b"fake-png-bytes")
            attachment_id = updated["avatar_attachment_id"]
            record, data = attachments.read_attachment(hub, attachment_id)
            self.assertEqual((record["filename"], data), ("avatar.png", b"fake-png-bytes"))
            self.assertEqual(agents.get_agent(hub, "claude")["avatar_attachment_id"], attachment_id)

    def test_set_agent_avatar_on_an_unknown_agent_is_not_found(self) -> None:
        # store/agents/avatar.rs: set_agent_avatar_on_an_unknown_agent_is_not_found
        with open_hub() as hub, self.assertRaises(StoreError) as caught:
            avatars.set_agent_avatar(hub, "nonexistent", "a.png", "image/png", b"x")
        self.assertEqual(str(caught.exception), "not found: nonexistent")

    def test_clear_agent_avatar_nulls_the_pointer_without_deleting_the_attachment(self) -> None:
        # store/agents/avatar.rs: clear_agent_avatar_nulls_the_pointer_without_deleting_the_attachment
        with open_hub() as hub:
            attachment_id = avatars.set_agent_avatar(hub, "grok", "avatar.png", "image/png", b"bytes")["avatar_attachment_id"]
            self.assertIsNone(avatars.clear_agent_avatar(hub, "grok")["avatar_attachment_id"])
            self.assertIsNotNone(attachments.read_attachment(hub, attachment_id))

    def test_clear_agent_avatar_on_an_unknown_agent_is_not_found(self) -> None:
        # store/agents/avatar.rs: clear_agent_avatar_on_an_unknown_agent_is_not_found
        with open_hub() as hub, self.assertRaises(StoreError):
            avatars.clear_agent_avatar(hub, "nonexistent")


class CommandTest(TempCaHome, unittest.TestCase):
    def error(self, call, *args) -> JobError:
        with self.assertRaises(JobError) as caught:
            call(*args)
        return caught.exception

    def test_set_and_clear_avatar_round_trips_through_base64(self) -> None:
        # commands/hub/avatar.rs: set_and_clear_avatar_round_trips_through_base64
        updated = set_avatar("claude", "avatar.png", base64.b64encode(b"pretend-png-bytes").decode())
        self.assertEqual(fetch(updated["avatar_attachment_id"]), b"pretend-png-bytes")
        self.assertIsNone(clear_avatar("claude")["avatar_attachment_id"])

    def test_invalid_base64_is_rejected_before_touching_the_store(self) -> None:
        # commands/hub/avatar.rs: invalid_base64_is_rejected_before_touching_the_store
        err = self.error(set_avatar, "claude", "x.png", "not-valid-base64!!")
        self.assertEqual((str(err), err.status), ("invalid base64 avatar data: Invalid symbol 45, offset 3.", 400))
        self.assertFalse((self.ca_home / "hub.db").exists())

    def test_empty_base64_reads_filename_as_a_filesystem_path(self) -> None:
        # commands/hub/avatar.rs: empty_base64_reads_filename_as_a_filesystem_path
        image = self.tmp / "picked.png"
        image.write_bytes(b"from-disk")
        updated = set_avatar("grok", str(image), "")
        self.assertEqual(fetch(updated["avatar_attachment_id"]), b"from-disk")
        with open_hub() as hub:
            record = attachments.get_attachment_record(hub, updated["avatar_attachment_id"])
        self.assertEqual(record["filename"], "picked.png")
        err = self.error(set_avatar, "grok", str(self.tmp / "missing.png"), "")
        self.assertEqual(str(err), "avatar data is empty (provide dataBase64 or an existing file path)")

    def test_unknown_agent_is_not_found(self) -> None:
        # commands/hub/avatar.rs: unknown_agent_is_not_found
        err = self.error(set_avatar, "does-not-exist", "x.png", base64.b64encode(b"x").decode())
        self.assertEqual((str(err), err.status), ("not found: does-not-exist", 404))
        self.assertEqual(self.error(clear_avatar, "does-not-exist").status, 404)

    def test_read_preview_round_trips_file_bytes(self) -> None:
        # commands/hub/avatar.rs: read_preview_round_trips_file_bytes
        image = self.tmp / "picked.jpeg"
        image.write_bytes(b"preview-bytes")
        preview = avatar_routes.hub_read_avatar_preview(Request(args=(), query={"path": [str(image)]}))
        self.assertEqual(base64.b64decode(preview["dataBase64"]), b"preview-bytes")
        self.assertEqual(preview["mime"], "image/jpeg")
        self.assertEqual([avatar_routes.guess_image_mime(p) for p in ("/a.PNG", "/a.gif", "/a.webp", "/a", "/.png")],
                         ["image/png", "image/gif", "image/webp", "application/octet-stream",
                          "application/octet-stream"])

    def test_read_preview_missing_file_is_an_error(self) -> None:
        # commands/hub/avatar.rs: read_preview_missing_file_is_an_error
        err = self.error(avatar_routes.hub_read_avatar_preview,
                         Request(args=(), query={"path": ["/no/such/avatar-preview.png"]}))
        self.assertEqual((str(err), err.status), ("avatar preview file not found: /no/such/avatar-preview.png", 404))


class AvatarOverHttpTest(ServerCase):
    def test_all_three_need_the_overseer(self) -> None:
        self.assertEqual({r.role for r in avatar_routes.ROUTES}, {routes.OVERSEER})
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        body = {"agent_id": "cross/claude", "filename": "a.png", "mime": "image/png", "data_base64": "eA=="}
        for method, path, sent in (("POST", "/ca/agents/avatar", body),
                                   ("DELETE", "/ca/agents/avatar?agent_id=cross%2Fclaude", None),
                                   ("GET", "/ca/agents/avatar/preview?path=%2Fetc%2Fhostname", None)):
            with self.subTest(path=path):
                self.assertEqual(self.call(method, path, sent, token=partner)[::2],
                                 (403, {"error": "overseer role required"}))

    def test_slash_ids_travel_in_body_and_query(self) -> None:
        self.start()
        with open_hub() as hub:
            agents.upsert_agent(hub, "cross/claude", "Claude")
        body = {"agent_id": "cross/claude", "filename": "a.png", "mime": "image/png", "data_base64": "eA=="}
        status, _, updated = self.call("POST", "/ca/agents/avatar", body)
        self.assertEqual((status, updated["id"]), (200, "cross/claude"))
        self.assertIsNotNone(updated["avatar_attachment_id"])
        status, _, cleared = self.call("DELETE", f"/ca/agents/avatar?agent_id={quote('cross/claude', safe='')}")
        self.assertEqual((status, cleared["avatar_attachment_id"]), (200, None))
        status, _, payload = self.call("POST", "/ca/agents/avatar", {**body, "mime": 3})
        self.assertEqual((status, payload), (400, {"error": "mime must be a string"}))


if __name__ == "__main__":
    unittest.main()
