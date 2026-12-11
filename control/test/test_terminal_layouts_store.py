"""Terminal grid layouts (``store/terminal_layouts.py``). No golden fixture exists for these
commands (fixtures/golden/store_work/README.md), so the Rust tests in
``commands/terminal_grid.rs`` and ``terminal_grid_io.rs`` are the oracle; each port names its
source test.
"""

from __future__ import annotations

import json
import os
import stat
import unittest
from pathlib import Path

from golden_support import TempCaHome
from src.agents.serde_json import loads
from src.agents.store import terminal_layouts as layouts
from src.agents.store.clock import is_rfc3339
from src.shared.errors import JobError

PAIR = {
    "type": "split", "id": "split-1", "direction": "row", "ratio": 0.5,
    "first": {"type": "leaf", "id": "leaf-1", "harness": "claude"},
    "second": {"type": "leaf", "id": "leaf-2", "harness": "gemini"},
}


def ubuntu_leaf(cwd: str) -> dict:
    return {"Columns": 60, "Command": "", "Lines": 10, "SessionRestoreId": 0, "WorkingDirectory": cwd}


class LayoutCase(TempCaHome, unittest.TestCase):
    def error(self, call, *args) -> str:
        with self.assertRaises(JobError) as caught:
            call(*args)
        return str(caught.exception)


class NamedLayoutTest(LayoutCase):
    def test_validate_layout_name(self) -> None:
        # terminal_grid.rs: test_validate_layout_name
        v = layouts.validate_layout_name
        self.assertEqual(v("quad-split"), "quad-split")
        self.assertEqual(v("quad.split"), "quad.split")
        self.assertEqual(v(" my layout "), "my layout")
        self.assertEqual(v("A_B-1 2"), "A_B-1 2")
        self.assertEqual(v(".hidden"), ".hidden")
        for bad in ("", "   ", "a/b", "a\\b", "../test", "test\0bad", "x" * 65, "café"):
            with self.subTest(bad=bad), self.assertRaises(JobError):
                v(bad)
        self.assertEqual(self.error(v, "a/b"), "Layout name contains invalid path characters")
        self.assertEqual(self.error(v, "a:b"),
                         "Layout name must contain only letters, numbers, spaces, dots, hyphens, and underscores")

    def test_save_load_list_delete_round_trip(self) -> None:
        # terminal_grid.rs: test_save_load_list_delete_round_trip
        canvas = {"width": 1280.0, "height": 720.0}
        self.assertEqual(layouts.list_layouts(), [])
        saved = layouts.save_layout("my-pair", PAIR, canvas)
        self.assertEqual((saved["name"], saved["version"], saved["canvas"], saved["layout"]),
                         ("my-pair", 1, canvas, PAIR))
        self.assertTrue(is_rfc3339(saved["savedAt"]))
        self.assertEqual(layouts.load_layout("my-pair"), saved)
        self.assertEqual(layouts.list_layouts(), [{"name": "my-pair", "savedAt": saved["savedAt"], "paneCount": 2}])
        layouts.delete_layout("my-pair")
        self.assertEqual(layouts.list_layouts(), [])
        self.assertIn("not found", self.error(layouts.load_layout, "my-pair"))
        self.assertEqual(self.error(layouts.delete_layout, " my-pair "), "Layout 'my-pair' not found")

    def test_answers_hold_layout_keys_sorted_as_serde_value(self) -> None:
        # The layout is a serde_json::Value (BTreeMap): save, export, load and import all answer
        # with sorted keys, whatever order the caller or a hand-written file used.
        unsorted = {"type": "split", "second": PAIR["second"], "ratio": 0.5, "id": "s", "first": PAIR["first"],
                    "direction": "row", "zeta": {"b": 1, "a": 2}}

        def keys_sorted(value: object) -> bool:
            if isinstance(value, dict):
                return list(value) == sorted(value) and all(keys_sorted(v) for v in value.values())
            return not isinstance(value, list) or all(keys_sorted(v) for v in value)

        saved = layouts.save_layout("order", unsorted, None)
        self.assertTrue(keys_sorted(saved["layout"]))
        self.assertEqual(saved["layout"], unsorted)
        self.assertEqual(list(saved), ["version", "name", "savedAt", "canvas", "layout"])
        self.assertTrue(keys_sorted(layouts.load_layout("order")["layout"]))
        user = self.tmp / "user"
        user.mkdir()
        self.assertTrue(keys_sorted(layouts.export_layout(str(user / "e.json"), unsorted, None)["layout"]))
        hand = user / "hand.json"
        hand.write_text(json.dumps({"version": 1, "name": "hand", "savedAt": "x", "layout": unsorted}))
        self.assertTrue(keys_sorted(layouts.import_layout(str(hand))["layout"]))
        ubuntu = user / "ubuntu.json"
        ubuntu.write_text(json.dumps({"Orientation": "Horizontal", "Widgets": [ubuntu_leaf("/a"), ubuntu_leaf("/b")]}))
        self.assertTrue(keys_sorted(layouts.import_layout(str(ubuntu))["layout"]))

    def test_atomic_write_leaves_no_temp_files(self) -> None:
        # terminal_grid.rs: test_atomic_write_leaves_no_temp_files
        layouts.save_layout("atomic-test", {"type": "leaf", "id": "1", "harness": "muse"}, None)
        self.assertEqual(sorted(os.listdir(layouts.layouts_dir())), ["atomic-test.json"])

    def test_rejects_oversized_or_non_object_layouts(self) -> None:
        # terminal_grid.rs: test_rejects_oversized_or_non_object_layouts
        oversized = {"payload": "x" * layouts.MAX_LAYOUT_BYTES}
        self.assertIn("256 KiB", self.error(layouts.save_layout, "large", oversized, None))
        self.assertIn("JSON object", self.error(layouts.save_layout, "array", [], None))
        self.assertIn("finite positive", self.error(layouts.save_layout, "c", PAIR, {"width": 0.0, "height": 1.0}))
        self.assertFalse(layouts.layouts_dir().exists())

    def test_list_skips_malformed_layout_files(self) -> None:
        # terminal_grid.rs: test_list_skips_malformed_layout_files
        directory = layouts.layouts_dir()
        directory.mkdir(parents=True)
        (directory / "bad.json").write_text('{ "version": 1, "name": "bad", "layout": {} }')
        (directory / "bad-name.json").write_text('{"version":1,"name":"a/b","savedAt":"x","layout":{"type":"leaf","id":"i","harness":"h"}}')
        (directory / "bad-tree.json").write_text('{"version":1,"name":"t","savedAt":"x","layout":{"type":"split"}}')
        (directory / "notes.txt").write_text("{}")
        layouts.save_layout("zebra", {"type": "leaf", "id": "one", "harness": "claude"}, None)
        layouts.save_layout("alpha", {"type": "leaf", "id": "two", "harness": "gemini"}, None)
        self.assertEqual([s["name"] for s in layouts.list_layouts()], ["alpha", "zebra"])

    def test_saved_layout_is_private(self) -> None:
        # terminal_grid.rs: test_saved_layout_is_private
        layouts.save_layout("private", {"type": "leaf", "id": "one", "harness": "claude"}, None)
        mode = stat.S_IMODE((layouts.layouts_dir() / "private.json").stat().st_mode)
        self.assertEqual(mode, 0o600)

    def test_file_is_serde_pretty_in_struct_order(self) -> None:
        layout = {"type": "leaf", "id": "x", "harness": "claude", "cwd": "/w", "extra": {"b": [1, 2.5], "a": None}}
        data = layouts.layout_file("pretty", {"width": 1280.0, "height": 720.5}, layout, "2026-12-11T10:00:00+00:00")
        self.assertEqual(layouts.file_text(data), """{
  "version": 1,
  "name": "pretty",
  "savedAt": "2026-12-11T10:00:00+00:00",
  "canvas": {
    "width": 1280.0,
    "height": 720.5
  },
  "layout": {
    "cwd": "/w",
    "extra": {
      "a": null,
      "b": [
        1,
        2.5
      ]
    },
    "harness": "claude",
    "id": "x",
    "type": "leaf"
  }
}""")
        data["canvas"] = None
        self.assertIn('\n  "canvas": null,\n', layouts.file_text(data))
        self.assertEqual(loads(layouts.file_text(data))["layout"], layout)

    def test_load_reads_serde_struct_rules(self) -> None:
        directory = layouts.layouts_dir()
        directory.mkdir(parents=True)
        (directory / "x.json").write_text('{"version": 1, "name": "x", "savedAt": "t", "layout": null, "more": 1}')
        self.assertEqual(layouts.load_layout("x"), {"version": 1, "name": "x", "savedAt": "t", "canvas": None, "layout": None})
        (directory / "y.json").write_text('{"version": -1, "name": "y", "savedAt": "t", "layout": {}}')
        self.assertTrue(self.error(layouts.load_layout, "y").startswith("failed to parse layout JSON: "))
        (directory / "z.json").write_text('{"version": 1, "name": "z", "savedAt": "t", "canvas": {"width": 2}, "layout": {}}')
        self.assertEqual(self.error(layouts.load_layout, "z"), "failed to parse layout JSON: canvas: missing field `height`")

    def test_pane_count(self) -> None:
        self.assertEqual(layouts.pane_count(PAIR), 2)
        self.assertIsNone(layouts.pane_count({"type": "leaf", "id": 1, "harness": "c"}))
        self.assertIsNone(layouts.pane_count({**PAIR, "direction": "diag"}))
        self.assertIsNone(layouts.pane_count({**PAIR, "ratio": "half"}))
        self.assertEqual(layouts.pane_count({**PAIR, "ratio": 1}), 2)
        self.assertIsNone(layouts.pane_count({k: v for k, v in PAIR.items() if k != "second"}))


class ExportImportTest(LayoutCase):
    def setUp(self) -> None:
        super().setUp()
        self.dir = self.tmp / "user"
        self.dir.mkdir()

    def write(self, name: str, value: object) -> Path:
        path = self.dir / name
        path.write_text(value if isinstance(value, str) else json.dumps(value, indent=2))
        return path

    def test_export_import_round_trip_to_user_path(self) -> None:
        # terminal_grid_io.rs: test_export_import_round_trip_to_user_path
        target = self.dir / "my-alignment.json"
        layout = {**PAIR, "first": {**PAIR["first"], "cwd": "/tmp/proj-a"}}
        exported = layouts.export_layout(str(target), layout, {"width": 1280.0, "height": 720.0})
        self.assertEqual(exported["name"], "my-alignment")
        self.assertTrue(target.is_file())
        self.assertEqual([p for p in os.listdir(self.dir) if p.startswith(".")], [])
        imported = layouts.import_layout(str(target))
        self.assertEqual(imported["layout"], layout)
        self.assertEqual(imported["canvas"], exported["canvas"])
        self.assertEqual(imported, exported)

    def test_export_appends_json_extension_and_validates_parent(self) -> None:
        # terminal_grid_io.rs: test_export_appends_json_extension_and_validates_parent
        layout = {"type": "leaf", "id": "l", "harness": "claude"}
        saved = layouts.export_layout(str(self.dir / "alignment"), layout, None)
        self.assertEqual(saved["name"], "alignment")
        self.assertTrue((self.dir / "alignment.json").is_file())
        self.assertIn("does not exist", self.error(layouts.export_layout, str(self.dir / "nope" / "x.json"), layout, None))
        # Rust prints Path::parent().display(): the caller's "//" stays in the message.
        self.assertEqual(self.error(layouts.export_layout, f"{self.dir}//nope/x.layout", layout, None),
                         f"Directory '{self.dir}//nope' does not exist")
        # set_extension replaces another extension; JSON in any ASCII case is kept.
        self.assertEqual(layouts.export_layout(str(self.dir / "two.layout"), layout, None)["name"], "two")
        self.assertTrue((self.dir / "two.json").is_file())
        layouts.export_layout(str(self.dir / "Three.JSON"), layout, None)
        self.assertTrue((self.dir / "Three.JSON").is_file())

    def test_import_rejects_relative_and_missing_paths(self) -> None:
        # terminal_grid_io.rs: test_import_rejects_relative_and_missing_paths
        self.assertIn("absolute", self.error(layouts.import_layout, "relative.json"))
        self.assertIn("not found", self.error(layouts.import_layout, "/no/such/file.json"))
        self.assertEqual(self.error(layouts.import_layout, "  "), "Layout file path cannot be empty")

    def test_import_ubuntu_alignment_nested(self) -> None:
        # terminal_grid_io.rs: test_import_ubuntu_alignment_nested
        cwd = "/home/u/Repositories/Game/Project"

        def row(n: int) -> dict:
            return {"Orientation": "Horizontal", "Widgets": [ubuntu_leaf(cwd) for _ in range(n)]}

        ubuntu = {"Orientation": "Vertical",
                  "Widgets": [row(2), row(2), {"Orientation": "Vertical", "Widgets": [row(2), row(2), row(2)]}]}
        imported = layouts.import_layout(str(self.write("dark-star.json", ubuntu)))
        self.assertEqual((imported["name"], imported["canvas"], imported["version"]), ("dark-star", None, 1))
        layout = imported["layout"]
        self.assertEqual(layouts.pane_count(layout), 10)
        self.assertEqual((layout["type"], layout["direction"]), ("split", "col"))
        self.assertAlmostEqual(layout["ratio"], 1.0 / 3.0, delta=1e-9)
        self.assertEqual(layout["first"]["direction"], "row")
        self.assertAlmostEqual(layout["first"]["ratio"], 0.5, delta=1e-9)
        leaves: list[dict] = []

        def walk(node: dict) -> None:
            if node["type"] == "leaf":
                leaves.append(node)
            else:
                walk(node["first"])
                walk(node["second"])

        walk(layout)
        self.assertEqual(len({leaf["id"] for leaf in leaves}), 10)
        self.assertTrue(all(leaf["harness"] == "claude" and leaf["cwd"] == cwd for leaf in leaves))
        # Rust's counter order: a leaf takes the next number, a split takes it after its first child.
        self.assertEqual((layout["id"], layout["first"]["id"], layout["first"]["first"]["id"]),
                         ("split-import-4", "split-import-2", "leaf-import-1"))

    def test_import_ubuntu_single_child_container_collapses(self) -> None:
        # terminal_grid_io.rs: test_import_ubuntu_single_child_container_collapses
        path = self.write("single.json", {"Orientation": "Horizontal", "Widgets": [ubuntu_leaf("/tmp/only")]})
        imported = layouts.import_layout(str(path))
        self.assertEqual((imported["layout"]["type"], imported["layout"]["cwd"]), ("leaf", "/tmp/only"))

    def test_import_rejects_malformed_ubuntu_and_unknown_formats(self) -> None:
        # terminal_grid_io.rs: test_import_rejects_malformed_ubuntu_and_unknown_formats
        cases = [
            ({"Orientation": "Diagonal", "Widgets": [ubuntu_leaf("/tmp")]}, "unknown Orientation"),
            ({"Orientation": "Vertical", "Widgets": []}, "no widgets"),
            ({"Orientation": "Vertical", "Widgets": [{"Columns": 1}]}, "neither a container nor a terminal leaf"),
            ({"hello": "world"}, "Unrecognized layout file format"),
            ({"Widgets": [ubuntu_leaf("/tmp")]}, "missing 'Orientation'"),
            ("[1, 2]", "Unrecognized layout file format"),
            ("{not json", "failed to parse layout JSON: "),
        ]
        for index, (value, expected) in enumerate(cases):
            with self.subTest(index=index):
                self.assertIn(expected, self.error(layouts.import_layout, str(self.write(f"bad-{index}.json", value))))

    def test_import_rejects_oversized_file(self) -> None:
        # terminal_grid_io.rs: test_import_rejects_oversized_file
        path = self.write("big.json", '{"blob": "' + "x" * layouts.MAX_LAYOUT_BYTES + '"}')
        self.assertIn("256 KiB", self.error(layouts.import_layout, str(path)))

    def test_import_rejects_ca_file_with_invalid_tree(self) -> None:
        # terminal_grid_io.rs: test_import_rejects_ca_file_with_invalid_tree
        path = self.write("broken.json", '{ "version": 1, "name": "broken", "savedAt": "2026-01-01T00:00:00Z", '
                                         '"canvas": null, "layout": { "type": "split", "id": "x" } }')
        self.assertIn("invalid tree shape", self.error(layouts.import_layout, str(path)))


if __name__ == "__main__":
    unittest.main()
