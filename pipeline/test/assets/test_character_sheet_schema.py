"""_presets.json validates against _presets.schema.json; every sheet against _schema.json.

Standard library only: this suite also runs in the bare cmake-native-tests job, where
only python3 exists (no uv environment, no jsonschema package, no Pillow), so the subset
of JSON Schema draft 2020-12 that the two schema files use is validated here by hand,
and pose_maps.POSES is read with ast instead of imported. The semantic rules that depend
on other files — tag slot names come from _presets.json tag_order, settings keys are
known run_batch prompt parameters, pose skeletons exist in pose_maps.POSES with an
ordered area box, the lock image exists — are checked on top of the schemas.
"""

import ast
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
TOOLS = REPO_ROOT / "pipeline" / "src" / "assets" / "images"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.src.assets.images import character_sheet  # noqa: E402

run_batch = character_sheet.run_batch

SHEETS_DIR = character_sheet.SHEETS_DIR
SCHEMA_PATH = SHEETS_DIR / "_schema.json"
PRESETS_SCHEMA_PATH = SHEETS_DIR / "_presets.schema.json"
PRESETS_PATH = SHEETS_DIR / "_presets.json"


_TYPE_CHECKS = {
    "object": lambda n: isinstance(n, dict),
    "array": lambda n: isinstance(n, list),
    "string": lambda n: isinstance(n, str),
    "number": lambda n: isinstance(n, (int, float)) and not isinstance(n, bool),
    "integer": lambda n: isinstance(n, int) and not isinstance(n, bool),
    "boolean": lambda n: isinstance(n, bool),
    "null": lambda n: n is None,
}


def _is_type(node: Any, type_name: str) -> bool:
    check = _TYPE_CHECKS.get(type_name)
    if check is None:
        raise ValueError(f"unsupported schema type {type_name!r}")
    return check(node)


def _validate(
    node: Any, schema: dict[str, Any], root: dict[str, Any], path: str, errors: list[str]
) -> None:
    """Validate node against the JSON Schema draft 2020-12 subset _schema.json uses."""
    ref = schema.get("$ref")
    if isinstance(ref, str):
        target: Any = root
        for part in ref.removeprefix("#/").split("/"):
            target = target[part]
        _validate(node, target, root, path, errors)
        return
    if "const" in schema and node != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {node!r}")
    if "enum" in schema and node not in schema["enum"]:
        errors.append(f"{path}: {node!r} not in enum {schema['enum']!r}")
    type_spec = schema.get("type")
    if type_spec is not None:
        names = [type_spec] if isinstance(type_spec, str) else list(type_spec)
        if not any(_is_type(node, name) for name in names):
            errors.append(f"{path}: expected type {type_spec!r}, got {type(node).__name__}")
            return
    if isinstance(node, str):
        pattern = schema.get("pattern")
        if isinstance(pattern, str) and re.search(pattern, node) is None:
            errors.append(f"{path}: {node!r} does not match pattern {pattern!r}")
        min_length = schema.get("minLength")
        if isinstance(min_length, int) and len(node) < min_length:
            errors.append(f"{path}: shorter than minLength {min_length}")
    number = node if isinstance(node, (int, float)) and not isinstance(node, bool) else None
    if number is not None:
        minimum = schema.get("minimum")
        if isinstance(minimum, (int, float)) and not isinstance(minimum, bool) and number < minimum:
            errors.append(f"{path}: {number} below minimum {minimum}")
        exclusive = schema.get("exclusiveMinimum")
        if (
            isinstance(exclusive, (int, float))
            and not isinstance(exclusive, bool)
            and number <= exclusive
        ):
            errors.append(f"{path}: {number} not above exclusiveMinimum {exclusive}")
        maximum = schema.get("maximum")
        if isinstance(maximum, (int, float)) and not isinstance(maximum, bool) and number > maximum:
            errors.append(f"{path}: {number} above maximum {maximum}")
        exclusive_max = schema.get("exclusiveMaximum")
        if (
            isinstance(exclusive_max, (int, float))
            and not isinstance(exclusive_max, bool)
            and number >= exclusive_max
        ):
            errors.append(f"{path}: {number} not below exclusiveMaximum {exclusive_max}")
    if isinstance(node, dict):
        for key in schema.get("required", []):
            if key not in node:
                errors.append(f"{path}: missing required key {key!r}")
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in node.items():
            child = f"{path}.{key}"
            if key in properties:
                _validate(value, properties[key], root, child, errors)
            elif isinstance(additional, dict):
                _validate(value, additional, root, child, errors)
            elif additional is False:
                errors.append(f"{child}: additional property not allowed")
        min_props = schema.get("minProperties")
        if isinstance(min_props, int) and len(node) < min_props:
            errors.append(f"{path}: fewer than minProperties {min_props}")
    if isinstance(node, list):
        items = schema.get("items")
        if isinstance(items, dict):
            for index, item in enumerate(node):
                _validate(item, items, root, f"{path}[{index}]", errors)
        min_items = schema.get("minItems")
        if isinstance(min_items, int) and len(node) < min_items:
            errors.append(f"{path}: fewer than minItems {min_items}")
        max_items = schema.get("maxItems")
        if isinstance(max_items, int) and len(node) > max_items:
            errors.append(f"{path}: more than maxItems {max_items}")
        if schema.get("uniqueItems"):
            encoded = {json.dumps(item, sort_keys=True) for item in node}
            if len(encoded) != len(node):
                errors.append(f"{path}: items are not unique")


def _known_run_batch_params() -> set[str]:
    """Prompt keys run_batch.py reads, extracted from its source so this test cannot drift."""
    source = (TOOLS / "run_batch.py").read_text(encoding="utf-8")
    keys = set(re.findall(r'prompt\.get\(\s*["\']([A-Za-z_0-9]+)["\']', source))
    keys.update(re.findall(r'prompt\[\s*["\']([A-Za-z_0-9]+)["\']\s*\]', source))
    for group in re.findall(r"for key in \(([^)]*)\)", source):
        keys.update(re.findall(r'["\']([A-Za-z_0-9]+)["\']', group))
    return keys


def _pose_skeleton_names() -> set[str]:
    """Names in pose_maps.POSES, read via ast: pose_maps imports Pillow, absent in bare CI."""
    tree = ast.parse((TOOLS / "pose_maps.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "POSES" for t in node.targets):
            continue
        if isinstance(node.value, ast.Dict):
            names: set[str] = set()
            for key in node.value.keys:
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    names.add(key.value)
            return names
    raise ValueError("pose_maps.py has no POSES dict literal")


def _check_box(test: unittest.TestCase, box: Any, ship_w: int, ship_h: int, where: str) -> None:
    """A [x0, y0, x1, y1] box in ship pixels: four integers, ordered, inside the ship."""
    test.assertEqual(len(box), 4, where)
    test.assertTrue(all(isinstance(v, int) and not isinstance(v, bool) for v in box), where)
    x0, y0, x1, y1 = box
    test.assertGreaterEqual(x0, 0, where)
    test.assertGreaterEqual(y0, 0, where)
    test.assertLess(x0, x1, where)
    test.assertLess(y0, y1, where)
    test.assertLessEqual(x1, ship_w, where)
    test.assertLessEqual(y1, ship_h, where)


def _check_patch(
    test: unittest.TestCase,
    patch: dict[str, Any],
    tag_order: set[str],
    known_params: set[str],
    skeletons: set[str],
    where: str,
    *,
    is_pose: bool,
) -> None:
    """Cross-file rules for one expression/pose patch: tag slots, known params, skeleton, area."""
    unknown_slots = set(patch.get("tags", {})) - tag_order
    test.assertEqual(unknown_slots, set(), where)
    extra = set(patch) - {"tags", "stages", "skeleton", "area", "more_areas"}
    test.assertLessEqual(extra, known_params, where)
    if is_pose:
        test.assertIn(patch.get("skeleton"), skeletons, where)
        for area in [patch["area"], *patch.get("more_areas", [])]:
            test.assertEqual(len(area), 4, where)
            test.assertLess(area[0], area[2], where)
            test.assertLess(area[1], area[3], where)


class SheetSchemaTests(unittest.TestCase):
    schema: dict[str, Any]
    sheets: list[Path]

    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        cls.sheets = sorted(p for p in SHEETS_DIR.glob("*.json") if not p.name.startswith("_"))

    def _sheet(self, path: Path) -> tuple[dict[str, Any], list[str]]:
        data = json.loads(path.read_text(encoding="utf-8"))
        errors: list[str] = []
        _validate(data, self.schema, self.schema, f"${path.name}", errors)
        return data, errors

    def test_schema_file_is_the_sheet_contract(self) -> None:
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(self.schema["title"], "rp-character-sheet@1")
        self.assertIn("character-1", [p.stem for p in self.sheets])

    def test_every_sheet_validates_against_schema(self) -> None:
        self.assertTrue(self.sheets)
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                _, errors = self._sheet(path)
                self.assertEqual(errors, [])

    def test_id_matches_filename_and_lock_exists(self) -> None:
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                self.assertEqual(sheet["id"], path.stem)
                self.assertIsInstance(sheet["lock"], str)
                self.assertTrue((run_batch.GAME_DIR / sheet["lock"]).is_file(), sheet["lock"])

    def test_tag_slots_come_from_tag_order(self) -> None:
        presets = json.loads((SHEETS_DIR / "_presets.json").read_text(encoding="utf-8"))
        tag_order = set(presets["tag_order"])
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                unknown = set(sheet["tags"]) - tag_order
                self.assertEqual(unknown, set())

    def test_settings_keys_are_known_run_batch_params(self) -> None:
        known = _known_run_batch_params()
        self.assertIn("seed", known)  # sanity check that the extraction works
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                unknown = set(sheet.get("settings", {})) - known
                self.assertEqual(unknown, set())

    def test_skeleton_fit_is_positive_scale_and_two_number_offset(self) -> None:
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                skeleton = sheet.get("skeleton")
                if skeleton is None:
                    continue
                scale = skeleton["scale"]
                offset = skeleton["offset"]
                self.assertIsInstance(scale, (int, float))
                self.assertNotIsInstance(scale, bool)
                self.assertGreater(scale, 0)
                self.assertEqual(len(offset), 2)
                self.assertTrue(all(isinstance(v, (int, float)) for v in offset))

    def test_sheet_poses_and_expressions_follow_the_cross_file_rules(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        tag_order = set(presets["tag_order"])
        known = _known_run_batch_params()
        skeletons = _pose_skeleton_names()
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                for name, patch in sheet.get("poses", {}).items():
                    _check_patch(
                        self,
                        patch,
                        tag_order,
                        known,
                        skeletons,
                        f"{path.name} pose {name!r}",
                        is_pose=True,
                    )
                for name, patch in sheet.get("expressions", {}).items():
                    _check_patch(
                        self,
                        patch,
                        tag_order,
                        known,
                        skeletons,
                        f"{path.name} expression {name!r}",
                        is_pose=False,
                    )

    def test_sheet_expressions_name_a_preset_expression_or_define_tags(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        shared = set(presets["expressions"])
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                for name, patch in sheet.get("expressions", {}).items():
                    self.assertTrue(
                        name in shared or "tags" in patch,
                        f"{path.name} expression {name!r} is neither a _presets.json "
                        "expression nor defines its own tags",
                    )

    def test_repose_positive_is_a_known_run_batch_param(self) -> None:
        # Asked on the bus: pose patches may set repose_positive (read via prompt.get in run_batch).
        self.assertIn("repose_positive", _known_run_batch_params())

    def test_skip_poses_names_are_star_or_preset_poses(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        shared_poses = set(presets["poses"])
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                for name in sheet.get("skip_poses", []):
                    self.assertTrue(
                        name == "*" or name in shared_poses,
                        f"{path.name}: skip_poses {name!r} is neither '*' nor a _presets.json pose",
                    )

    def test_skip_expressions_names_are_star_or_preset_expressions(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        shared_expressions = set(presets["expressions"])
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                for name in sheet.get("skip_expressions", []):
                    self.assertTrue(
                        name == "*" or name in shared_expressions,
                        f"{path.name}: skip_expressions {name!r} is neither '*' nor a "
                        "_presets.json expression",
                    )

    def test_skip_seeds_names_are_known_expressions_and_seeds_are_ints(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        shared_expressions = set(presets["expressions"])
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                known = shared_expressions | set(sheet.get("expressions", {}))
                for name, seeds in sheet.get("skip_seeds", {}).items():
                    self.assertIn(
                        name,
                        known,
                        f"{path.name}: skip_seeds {name!r} is neither a _presets.json nor a "
                        "sheet expression",
                    )
                    self.assertIsInstance(seeds, list, f"{path.name}: skip_seeds[{name!r}]")
                    for seed in seeds:
                        self.assertIsInstance(seed, int, f"{path.name}: seed {seed!r} not an int")
                        self.assertNotIsInstance(
                            seed, bool, f"{path.name}: seed {seed!r} is a bool"
                        )

    def test_lock_box_requires_lock_paste_and_vice_versa(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                settings = {**presets.get("settings", {}), **sheet.get("settings", {})}
                boxes = [k for k in ("lock_box", "lock_box2") if settings.get(k) is not None]
                paste = bool(settings.get("stages", {}).get("lock_paste"))
                self.assertEqual(
                    bool(boxes), paste, f"{path.name}: lock_box(es) {boxes} vs lock_paste {paste}"
                )

    def test_tan_and_pale_skin_do_not_appear_together(self) -> None:
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                texts = list(sheet.get("tags", {}).values())
                for kind in ("expressions", "poses"):
                    for patch in sheet.get(kind, {}).values():
                        if isinstance(patch, dict) and patch.get("repose_positive"):
                            texts.append(str(patch["repose_positive"]))
                tags = {t.strip() for text in texts for t in text.split(",")}
                self.assertFalse(
                    {"tan", "pale_skin"} <= tags, f"{path.name}: tan and pale_skin together"
                )

    def test_box_settings_are_ordered_and_within_ship_size(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, errors = self._sheet(path)
                self.assertEqual(errors, [])  # schema: box settings are four integers
                settings = {**presets.get("settings", {}), **sheet.get("settings", {})}
                ship_w = settings.get("ship_width", 0)
                ship_h = settings.get("ship_height", 0)
                for key in ("face_keep_box", "lock_box", "lock_box2"):
                    box = settings.get(key)
                    if box is not None:
                        _check_box(self, box, ship_w, ship_h, f"{path.name} {key}")

    def test_bad_box_settings_fail(self) -> None:
        settings_schema = self.schema["properties"]["settings"]
        for bad in ([[10, 20, 30]], [[10.5, 20, 30, 40]], ["a", "b", "c", "d"]):
            errors: list[str] = []
            _validate({"face_keep_box": bad}, settings_schema, self.schema, "$", errors)
            self.assertTrue(errors, f"schema must reject {bad!r}")
        with self.assertRaises(AssertionError):  # inverted box
            _check_box(self, [900, 40, 100, 300], 1296, 1728, "inverted")
        with self.assertRaises(AssertionError):  # beyond the ship size
            _check_box(self, [0, 0, 9999, 10], 1296, 1728, "too large")

    def test_recolour_ignore_boxes_are_ordered_fractions(self) -> None:
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                for box in sheet.get("recolour_ignore", []):
                    self.assertEqual(len(box), 4, f"{path.name}: recolour_ignore {box}")
                    self.assertLess(box[0], box[2], f"{path.name}: recolour_ignore {box} x order")
                    self.assertLess(box[1], box[3], f"{path.name}: recolour_ignore {box} y order")
        items_schema = self.schema["properties"]["recolour_ignore"]["items"]
        for bad in ([0.1, 0.2, 0.3], [0.1, 0.2, 0.3, 1.5], ["a", "b", "c", "d"]):
            errors: list[str] = []
            _validate(bad, items_schema, self.schema, "$", errors)
            self.assertTrue(errors, f"schema must reject {bad!r}")

    def test_recolour_ignore_boxes_stay_off_the_figure(self) -> None:
        """An ignore box excuses a small light source, never a figure-sized region.

        The colour checks would stay silent over whatever a big box covers, so a
        box larger than 30%x30% of the picture (any standing figure is taller)
        means the ignore landed on the character, not a background flicker.
        """
        for path in self.sheets:
            with self.subTest(sheet=path.name):
                sheet, _ = self._sheet(path)
                for box in sheet.get("recolour_ignore", []):
                    area = (box[2] - box[0]) * (box[3] - box[1])
                    self.assertLessEqual(
                        area, 0.09, f"{path.name}: recolour_ignore {box} covers {area:.0%}"
                    )

    def test_bad_more_areas_box_fails(self) -> None:
        presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        tag_order = set(presets["tag_order"])
        known = _known_run_batch_params()
        skeletons = _pose_skeleton_names()
        base = None
        for path in self.sheets:
            sheet, _ = self._sheet(path)
            for patch in sheet.get("poses", {}).values():
                if "more_areas" in patch:
                    base = patch
        if base is None:
            base = next(iter(presets["poses"].values()))
        pose_schema = self.schema["properties"]["poses"]["additionalProperties"]
        short_box = {**base, "more_areas": [[10, 20, 30]]}
        errors: list[str] = []
        _validate(short_box, pose_schema, self.schema, "$", errors)
        self.assertTrue(errors, "a three-number more_areas box must fail the schema")
        inverted_box = {**base, "more_areas": [[300, 20, 100, 400]]}
        with self.assertRaises(AssertionError):
            _check_patch(
                self, inverted_box, tag_order, known, skeletons, "inverted more_areas", is_pose=True
            )

    def test_init_output_passes_the_schema(self) -> None:
        probe = SHEETS_DIR / "zz-schema-probe.json"
        try:
            character_sheet.new_sheet(
                "zz-schema-probe", "art/concepts/character-1/neutral-locked.jpg"
            )
            data = json.loads(probe.read_text(encoding="utf-8"))
            errors: list[str] = []
            _validate(data, self.schema, self.schema, "$", errors)
            self.assertEqual(errors, [])
        finally:
            probe.unlink(missing_ok=True)


class PresetsSchemaTests(unittest.TestCase):
    schema: dict[str, Any]
    presets: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = json.loads(PRESETS_SCHEMA_PATH.read_text(encoding="utf-8"))
        cls.presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))

    def test_presets_schema_file_is_the_presets_contract(self) -> None:
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(self.schema["title"], "rp-character-presets@1")

    def test_presets_validate_against_schema(self) -> None:
        errors: list[str] = []
        _validate(self.presets, self.schema, self.schema, "$", errors)
        self.assertEqual(errors, [])

    def test_face_slots_are_tag_order_slots(self) -> None:
        tag_order = set(self.presets["tag_order"])
        self.assertLessEqual(set(self.presets["face_slots"]), tag_order)
        self.assertLessEqual(set(self.presets["tags"]), tag_order)

    def test_presets_settings_keys_are_known_run_batch_params(self) -> None:
        known = _known_run_batch_params()
        self.assertIn("seed", known)  # sanity check that the extraction works
        self.assertLessEqual(set(self.presets["settings"]), known)

    def test_preset_expressions_follow_the_cross_file_rules(self) -> None:
        tag_order = set(self.presets["tag_order"])
        known = _known_run_batch_params()
        for name, patch in self.presets["expressions"].items():
            with self.subTest(expression=name):
                _check_patch(
                    self, patch, tag_order, known, set(), f"expression {name!r}", is_pose=False
                )

    def test_every_preset_pose_names_a_real_skeleton_with_ordered_area(self) -> None:
        tag_order = set(self.presets["tag_order"])
        known = _known_run_batch_params()
        skeletons = _pose_skeleton_names()
        self.assertIn("hip", skeletons)  # sanity check that the extraction works
        for name, patch in self.presets["poses"].items():
            with self.subTest(pose=name):
                _check_patch(
                    self, patch, tag_order, known, skeletons, f"pose {name!r}", is_pose=True
                )


if __name__ == "__main__":
    unittest.main()
