"""Read the countable fields and their allowed values from the card schema.

Nothing here names a field or a value: every list comes from the schema file, so the
suite follows the schema when it changes.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Field:
    """One countable field. kind is 'enum' (one value), 'multi' (list of enum values) or 'tags' (free tags)."""

    path: str
    kind: str
    values: tuple = ()
    nullable: bool = False


@dataclass
class SchemaInfo:
    title: str
    fields: list[Field] = field(default_factory=list)
    age_min: int | None = None
    age_max: int | None = None

    def get(self, path: str) -> Field | None:
        return next((f for f in self.fields if f.path == path), None)

    def values(self, path: str) -> tuple:
        f = self.get(path)
        return f.values if f else ()


def _resolve(node: dict, root: dict) -> dict:
    """Follow $ref, merge allOf, and unwrap a oneOf of 'something or null'."""
    out: dict = {}
    nullable = False
    stack = [node]
    while stack:
        cur = stack.pop()
        if "$ref" in cur:
            target = root
            for part in cur["$ref"].lstrip("#/").split("/"):
                target = target[part]
            stack.append(target)
        for part in cur.get("allOf", []):
            stack.append(part)
        for part in cur.get("oneOf", []):
            if part.get("type") == "null":
                nullable = True
            else:
                stack.append(part)
        for key, value in cur.items():
            if key in ("$ref", "allOf", "oneOf", "description"):
                continue
            if key == "properties":
                out.setdefault("properties", {}).update(value)
            else:
                out.setdefault(key, value)
    if nullable:
        out["_nullable"] = True
    return out


def _walk(node: dict, root: dict, path: str, found: list[Field]) -> None:
    node = _resolve(node, root)
    types = node.get("type")
    types = types if isinstance(types, list) else [types]
    if "enum" in node:
        values = tuple(v for v in node["enum"] if v is not None)
        found.append(Field(path, "enum", values, None in node["enum"] or node.get("_nullable", False)))
    elif "array" in types and isinstance(node.get("items"), dict):
        items = _resolve(node["items"], root)
        if "enum" in items:
            found.append(Field(path, "multi", tuple(v for v in items["enum"] if v is not None), "null" in types))
        elif "pattern" in items and "properties" not in items:
            found.append(Field(path, "tags", (), "null" in types))
    elif "properties" in node:
        for name, child in node["properties"].items():
            _walk(child, root, f"{path}.{name}" if path else name, found)


def load_schema(schema_path: str | Path, ignore_fields: tuple | list = ()) -> SchemaInfo:
    root = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    found: list[Field] = []
    _walk(root, root, "", found)
    info = SchemaInfo(title=root.get("title", ""), fields=[f for f in found if f.path not in set(ignore_fields)])
    age = _resolve(root.get("properties", {}).get("age", {}), root)
    info.age_min = _age_bound(age, root, "minimum", min)
    info.age_max = _age_bound(age, root, "maximum", max)
    return info


def _age_bound(age: dict, root: dict, key: str, widest) -> int | None:
    """The bound every card shares, else the widest one a conditional rule sets.

    The schema may bound age only for some cards (a root `allOf` rule whose `then` or `else`
    sets it, say per species). The age bands then span the widest stated range; a card the
    schema leaves unbounded can lie outside it.
    """
    if age.get(key) is not None:
        return age[key]
    stated = []
    for rule in root.get("allOf", []):
        for branch in ("then", "else"):
            node = rule.get(branch, {}).get("properties", {}).get("age")
            if isinstance(node, dict) and _resolve(node, root).get(key) is not None:
                stated.append(_resolve(node, root)[key])
    return widest(stated) if stated else None
