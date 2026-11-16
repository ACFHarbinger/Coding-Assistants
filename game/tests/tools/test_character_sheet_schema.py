"""Every characters/*.json sheet validates against characters/_schema.json (rp-character-sheet@1).

Standard library only: this suite also runs in the bare cmake-native-tests job, where
only python3 exists (no uv environment, no jsonschema package), so the subset of JSON
Schema draft 2020-12 that _schema.json uses is validated here by hand. The semantic
rules that depend on other files — tag slot names come from _presets.json tag_order,
settings keys are known run_batch prompt parameters, the lock image exists — are
checked on top of the schema.
"""

import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parents[2] / "tools" / "art" / "comfyui"
sys.path.insert(0, str(TOOLS))

import character_sheet  # noqa: E402  (needs TOOLS on the path)

run_batch = character_sheet.run_batch

SHEETS_DIR = character_sheet.SHEETS_DIR
SCHEMA_PATH = SHEETS_DIR / "_schema.json"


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


def _known_run_batch_params() -> set[str]:
    """Prompt keys run_batch.py reads, extracted from its source so this test cannot drift."""
    source = (TOOLS / "run_batch.py").read_text(encoding="utf-8")
    keys = set(re.findall(r'prompt\.get\(\s*["\']([A-Za-z_0-9]+)["\']', source))
    keys.update(re.findall(r'prompt\[\s*["\']([A-Za-z_0-9]+)["\']\s*\]', source))
    for group in re.findall(r"for key in \(([^)]*)\)", source):
        keys.update(re.findall(r'["\']([A-Za-z_0-9]+)["\']', group))
    return keys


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


if __name__ == "__main__":
    unittest.main()
