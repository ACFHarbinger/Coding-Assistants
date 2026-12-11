"""The terminal grid layout routes over HTTP: roles, queries, bodies and refusals."""

from __future__ import annotations

import unittest
from urllib.parse import quote

from src.agents import routes
from src.agents.routes import terminal_layouts as layout_routes
from src.server import accounts
from support import ServerCase

LEAF = {"type": "leaf", "id": "one", "harness": "claude"}


class RouteTableTest(unittest.TestCase):
    def test_export_and_import_need_the_overseer(self) -> None:
        roles = {(r.method, r.path): r.role for r in layout_routes.ROUTES}
        self.assertEqual(roles, {
            ("GET", "/ca/terminal-layouts"): routes.ANY,
            ("POST", "/ca/terminal-layouts"): routes.ANY,
            ("GET", "/ca/terminal-layouts/layout"): routes.ANY,
            ("DELETE", "/ca/terminal-layouts/layout"): routes.ANY,
            ("POST", "/ca/terminal-layouts/export"): routes.OVERSEER,
            ("POST", "/ca/terminal-layouts/import"): routes.OVERSEER,
        })


class LayoutsOverHttpTest(ServerCase):
    def test_partner_saves_named_layouts_but_not_files(self) -> None:
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        status, _, saved = self.call("POST", "/ca/terminal-layouts",
                                     {"name": " my layout ", "layout": LEAF, "canvas": {"width": 800, "height": 600}},
                                     token=partner)
        self.assertEqual((status, saved["name"], saved["canvas"], saved["layout"]),
                         (200, "my layout", {"width": 800.0, "height": 600.0}, LEAF))
        self.assertEqual(list(saved), ["version", "name", "savedAt", "canvas", "layout"])
        self.assertEqual(list(saved["layout"]), ["harness", "id", "type"])  # serde Value: keys sorted
        name = quote("my layout")
        self.assertEqual(self.call("GET", f"/ca/terminal-layouts/layout?name={name}", token=partner)[::2], (200, saved))
        self.assertEqual(self.call("GET", "/ca/terminal-layouts", token=partner)[::2],
                         (200, [{"name": "my layout", "savedAt": saved["savedAt"], "paneCount": 1}]))
        target = str(self.home / "export.json")
        for path, body in (("/ca/terminal-layouts/export", {"path": target, "layout": LEAF}),
                           ("/ca/terminal-layouts/import", {"path": target})):
            with self.subTest(path=path):
                self.assertEqual(self.call("POST", path, body, token=partner)[::2],
                                 (403, {"error": "overseer role required"}))
        self.assertEqual(self.call("DELETE", f"/ca/terminal-layouts/layout?name={name}", token=partner)[::2], (200, None))
        self.assertEqual(self.call("DELETE", f"/ca/terminal-layouts/layout?name={name}", token=partner)[::2],
                         (404, {"error": "Layout 'my layout' not found"}))

    def test_overseer_exports_and_imports(self) -> None:
        self.start()
        status, _, exported = self.call("POST", "/ca/terminal-layouts/export",
                                        {"path": str(self.home / "pair"), "layout": LEAF, "canvas": None})
        self.assertEqual((status, exported["name"]), (200, "pair"))
        self.assertEqual(self.call("POST", "/ca/terminal-layouts/import", {"path": str(self.home / "pair.json")})[::2],
                         (200, exported))

    def test_refusals(self) -> None:
        self.start()
        cases = [
            ({"name": "x"}, "layout is required"),
            ({"name": "x", "layout": LEAF, "canvas": {"width": 1}}, "canvas: missing field `height`"),
            ({"name": "x", "layout": LEAF, "canvas": {"width": "1", "height": 1}}, "canvas.width must be a number"),
            ({"name": "x", "layout": []}, "Terminal grid layout must be a JSON object"),
            ({"name": "../x", "layout": LEAF}, "Layout name contains invalid path characters"),
            ({"name": 3, "layout": LEAF}, "name must be a string"),
        ]
        for body, error in cases:
            with self.subTest(body=body):
                self.assertEqual(self.call("POST", "/ca/terminal-layouts", body)[::2], (400, {"error": error}))

    def test_a_large_layout_fits_the_raised_body_limit(self) -> None:
        self.start()
        big = {**LEAF, "pad": "x" * 200_000}
        status, _, saved = self.call("POST", "/ca/terminal-layouts", {"name": "big", "layout": big})
        self.assertEqual((status, saved["layout"]["pad"][:3]), (200, "xxx"))


if __name__ == "__main__":
    unittest.main()
