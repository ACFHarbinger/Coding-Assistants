"""Catalog: SQLite metadata, shared query model, embeddings stub (§6.4, §7).

Query types stay in :mod:`rogue_play_pipeline.catalog.search` (re-exported
from crawl). The SQLite catalog is :class:`rogue_play_pipeline.catalog.db.Catalog`.
"""

from __future__ import annotations

from rogue_play_pipeline.catalog.db import (
    CATALOG_ROUTES,
    Catalog,
    CatalogError,
    SearchPage,
    connect,
    create_dataset_version,
    default_path,
    insert_image,
    stats,
    upsert_tags,
)
from rogue_play_pipeline.catalog.embeddings import EmbeddingsNotReady, open_index

__all__ = [
    "CATALOG_ROUTES",
    "Catalog",
    "CatalogError",
    "EmbeddingsNotReady",
    "SearchPage",
    "connect",
    "create_dataset_version",
    "default_path",
    "insert_image",
    "open_index",
    "stats",
    "upsert_tags",
]
