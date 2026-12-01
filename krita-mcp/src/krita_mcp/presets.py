"""Krita user resource and SQLite cache preset discovery."""

from __future__ import annotations

import sqlite3
import sys
from typing import Any

from mcp_common import error_response, load_text_asset, ok_response

from .discovery import find_krita_resource_dir, resolve_path

VALID_CATEGORIES = {
    "all",
    "paintoppresets",
    "brushes",
    "palettes",
    "templates",
    "bundles",
}

DIR_MAP = {
    "paintoppresets": ("paintoppresets", (".kpp",)),
    "brushes": ("brushes", (".gbr", ".gih", ".abr", ".png", ".svg")),
    "palettes": ("palettes", (".kpl", ".gpl", ".pal", ".aco")),
    "templates": ("templates", (".kra", ".desktop")),
}


def list_krita_presets_impl(
    category: str = "all",
    query: str = "",
    limit: int = 100,
    resource_dir: str | None = None,
) -> dict[str, Any]:
    if category not in VALID_CATEGORIES:
        return error_response(
            f"Invalid category '{category}'. Choose from: {', '.join(sorted(VALID_CATEGORIES))}"
        )
    if limit <= 0:
        return error_response("limit must be > 0")

    rdir = resolve_path(resource_dir) if resource_dir else find_krita_resource_dir()
    if not rdir or not rdir.is_dir():
        return error_response(
            "Krita resource directory not found. Launch Krita once or pass resource_dir."
        )

    q = query.strip().lower()
    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def _add(cat: str, name: str, source: str, path: str | None = None) -> None:
        if q and q not in name.lower():
            return
        key = (cat, name)
        if key in seen:
            return
        seen.add(key)
        entry: dict[str, Any] = {"category": cat, "name": name, "source": source}
        if path:
            entry["path"] = path
        items.append(entry)

    target_cats = (
        list(DIR_MAP.keys()) + ["bundles"] if category == "all" else [category]
    )

    for cat in target_cats:
        if cat == "bundles":
            for b in sorted(rdir.glob("*.bundle")):
                _add("bundles", b.stem, "filesystem", str(b))
        elif cat in DIR_MAP:
            sub_name, exts = DIR_MAP[cat]
            sub_dir = rdir / sub_name
            if sub_dir.is_dir():
                for f in sorted(sub_dir.rglob("*")):
                    if f.is_file() and f.suffix.lower() in exts:
                        _add(cat, f.stem, "filesystem", str(f))

    # Krita 5 indexes bundled presets in resourcecache.sqlite
    cache_db = rdir / "resourcecache.sqlite"
    sqlite_cats = [
        c for c in target_cats if c in ("paintoppresets", "brushes", "palettes")
    ]
    if cache_db.is_file() and sqlite_cats:
        try:
            sql_template = load_text_asset(__file__, "queries", "list_resources.sql")
            placeholders = ",".join("?" for _ in sqlite_cats)
            sql = sql_template.format(placeholders=placeholders)
            conn = sqlite3.connect(f"file:{cache_db}?mode=ro", uri=True)
            try:
                cur = conn.cursor()
                rows = cur.execute(sql, sqlite_cats).fetchall()
                for rt_name, res_name, storage_loc in rows:
                    _add(
                        str(rt_name),
                        str(res_name),
                        f"sqlite:{storage_loc or 'default'}",
                    )
            finally:
                conn.close()
        except (sqlite3.Error, OSError) as exc:
            print(f"[krita-mcp] sqlite read warning: {exc}", file=sys.stderr)

    total_matched = len(items)
    return ok_response(
        resource_dir=str(rdir),
        category=category,
        query=query,
        total_matched=total_matched,
        truncated=total_matched > limit,
        items=items[:limit],
    )
