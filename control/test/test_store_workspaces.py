"""Saved workspaces: the Rust unit tests' cases, plus byte-length names and the routes."""

from __future__ import annotations

import os
import unittest
from unittest import mock

import golden_support as g
from src.agents.routes import workspaces as ws_routes
from src.agents.store import StoreError, open_hub, workspaces
from src.shared.errors import JobError
from src.shared.request import Request


class WorkspaceStoreTest(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.hub = open_hub()
        self.addCleanup(self.hub.close)

    def _session(self, session_id: str, name: str) -> None:
        self.hub.conn.execute(
            "INSERT INTO work_sessions(id, name, created_at) VALUES (?, ?, '2026-01-01T00:00:00Z')", (session_id, name)
        )

    def test_save_list_rename_and_delete(self) -> None:  # workspaces.rs
        created = workspaces.save_workspace(self.hub, None, "Coding Assistants", "/tmp/ca-u24-a")
        self.assertEqual((created["name"], created["path"], created["linked_session_id"]), ("Coding Assistants", "/tmp/ca-u24-a", None))
        self.assertEqual([w["id"] for w in workspaces.list_workspaces(self.hub)], [created["id"]])
        renamed = workspaces.save_workspace(self.hub, created["id"], "CA", "/tmp/ca-u24-b")
        self.assertEqual((renamed["id"], renamed["name"], renamed["path"]), (created["id"], "CA", "/tmp/ca-u24-b"))
        workspaces.delete_workspace(self.hub, created["id"])
        self.assertEqual(workspaces.list_workspaces(self.hub), [])

    def test_same_path_renames_the_existing_row(self) -> None:
        first = workspaces.save_workspace(self.hub, None, "One", "/tmp/ca-u24-same")
        second = workspaces.save_workspace(self.hub, None, "Two", "/tmp/ca-u24-same//")
        self.assertEqual((second["id"], second["name"]), (first["id"], "Two"))
        self.assertEqual(len(workspaces.list_workspaces(self.hub)), 1)
        self.assertEqual(workspaces.save_workspace(self.hub, None, "Root", "/")["path"], "/")

    def test_link_session_and_delete_clears_it(self) -> None:
        workspace = workspaces.save_workspace(self.hub, None, "Linked", "/tmp/ca-u24-link")
        self._session("s1", "Team chat")
        linked = workspaces.save_workspace(self.hub, workspace["id"], "Linked", "/tmp/ca-u24-link", " s1 ")
        self.assertEqual((linked["linked_session_id"], linked["linked_session_name"]), ("s1", "Team chat"))
        self.assertEqual(workspaces.get_work_session(self.hub, "s1")["workspace_id"], workspace["id"])
        workspaces.delete_workspace(self.hub, workspace["id"])
        self.assertIsNone(workspaces.get_work_session(self.hub, "s1")["workspace_id"])
        with self.assertRaises(StoreError) as ctx:
            workspaces.save_workspace(self.hub, None, "X", "/tmp/x", "no-such-session")
        self.assertEqual(str(ctx.exception), "not found: no-such-session")

    def test_rejections(self) -> None:
        cases = [
            (("x", "relative"), "invalid argument: workspace path must be an absolute path"),
            (("   ", "/tmp/x"), "invalid argument: workspace name must be between 1 and 120 characters"),
            (("é" * 61, "/tmp/x"), "invalid argument: workspace name must be between 1 and 120 characters"),
        ]
        for (name, path), text in cases:
            with self.assertRaises(StoreError) as ctx:
                workspaces.save_workspace(self.hub, None, name, path)
            self.assertEqual(str(ctx.exception), text)
        self.assertEqual(workspaces.save_workspace(self.hub, None, "é" * 60, "/tmp/x")["name"], "é" * 60)
        with self.assertRaises(StoreError) as ctx:
            workspaces.delete_workspace(self.hub, "missing")
        self.assertEqual(str(ctx.exception), "not found: missing")
        with self.assertRaises(StoreError) as ctx:
            workspaces.save_workspace(self.hub, "missing", "x", "/tmp/y")
        self.assertEqual(str(ctx.exception), "not found: missing")

    def test_list_order_ignores_case(self) -> None:
        for name, path in (("beta", "/b"), ("Alpha", "/a"), ("alpha", "/c")):
            workspaces.save_workspace(self.hub, None, name, path)
        self.assertEqual([w["path"] for w in workspaces.list_workspaces(self.hub)], ["/a", "/c", "/b"])


class WorkspaceRouteTest(g.TempCaHome, unittest.TestCase):
    def call(self, fn, body: dict | None = None, args: tuple = ()):
        return fn(Request(args=args, query={}, json=body))

    def test_tilde_expands_to_home(self) -> None:
        with mock.patch.dict(os.environ, {"HOME": "/home/someone"}):
            saved = self.call(ws_routes.hub_save_workspace, {"name": "Mine", "path": "~/projects/x"})
            self.assertEqual(saved["path"], "/home/someone/projects/x")
            self.assertEqual(ws_routes.expand_tilde("~"), "/home/someone")
            self.assertEqual(ws_routes.expand_tilde("~other/x"), "~other/x")

    def test_unique_path_clash_is_a_sqlite_error(self) -> None:
        a = self.call(ws_routes.hub_save_workspace, {"name": "A", "path": "/a"})
        self.call(ws_routes.hub_save_workspace, {"name": "B", "path": "/b"})
        with self.assertRaises(JobError) as ctx:
            self.call(ws_routes.hub_save_workspace, {"id": a["id"], "name": "A", "path": "/b"})
        self.assertEqual(str(ctx.exception), "sqlite: UNIQUE constraint failed: workspaces.path")
        self.assertEqual(ctx.exception.status, 500)

    def test_delete_and_body_types(self) -> None:
        a = self.call(ws_routes.hub_save_workspace, {"name": "A", "path": "/a"})
        self.assertIsNone(self.call(ws_routes.hub_delete_workspace, args=(a["id"],)))
        with self.assertRaises(JobError) as ctx:
            self.call(ws_routes.hub_delete_workspace, args=(a["id"],))
        self.assertEqual(ctx.exception.status, 404)
        for body in ({"name": "A"}, {"name": "A", "path": "/a", "id": 3}, ["A", "/a"]):
            with self.assertRaises(JobError) as ctx:
                self.call(ws_routes.hub_save_workspace, body)
            self.assertEqual(ctx.exception.status, 400)


if __name__ == "__main__":
    unittest.main()
