"""SQLite schema migrations for the catalog (§7).

Version 1 is the image row, ``image_tags``, skip log, graph edges, and
dataset versions. Apply with :func:`migrate` on a connection that already
has ``PRAGMA foreign_keys=ON`` and WAL.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

SCHEMA_VERSION = 1

SCHEMA_V1 = """
CREATE TABLE images (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL UNIQUE,
    phash TEXT,
    dhash TEXT,
    width INTEGER,
    height INTEGER,
    mime TEXT,
    bytes INTEGER,
    media_type TEXT NOT NULL,
    source_site TEXT,
    source_url TEXT,
    source_post_id TEXT,
    artist TEXT,
    author TEXT,
    copyright TEXT,
    licence TEXT,
    site_score INTEGER,
    site_rating TEXT,
    content_tier TEXT,
    review_state TEXT NOT NULL,
    adult_review TEXT,
    owner_rating INTEGER,
    aesthetic_waifu_v3 REAL,
    aesthetic_v25 REAL,
    caption TEXT,
    caption_origin TEXT,
    embedding_model TEXT,
    embedding_version TEXT,
    embedding_vector_id TEXT,
    parent_video_id TEXT,
    t_start REAL,
    t_end REAL,
    storage_tier TEXT,
    blob_path TEXT,
    age_signal TEXT,
    filter_version TEXT,
    created_at TEXT NOT NULL,
    ingested_by_job TEXT
);

CREATE INDEX images_created_at ON images (created_at, id);
CREATE INDEX images_source_site ON images (source_site);
CREATE INDEX images_review_state ON images (review_state);
CREATE INDEX images_phash ON images (phash);

CREATE TABLE image_tags (
    image_id TEXT NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    tag TEXT NOT NULL,
    category TEXT,
    confidence REAL,
    origin TEXT NOT NULL,
    PRIMARY KEY (image_id, tag, origin)
);

CREATE INDEX image_tags_tag ON image_tags (tag);
CREATE INDEX image_tags_image ON image_tags (image_id);

CREATE TABLE skip_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule TEXT NOT NULL,
    tags TEXT,
    list_version TEXT,
    source TEXT,
    post_ref TEXT,
    stage TEXT,
    job_id TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX skip_log_rule ON skip_log (rule);

CREATE TABLE graph_edges (
    src_type TEXT NOT NULL,
    src_id TEXT NOT NULL,
    rel TEXT NOT NULL,
    dst_type TEXT NOT NULL,
    dst_id TEXT NOT NULL,
    weight REAL,
    evidence TEXT,
    PRIMARY KEY (src_type, src_id, rel, dst_type, dst_id)
);

CREATE TABLE dataset_versions (
    id TEXT PRIMARY KEY,
    name TEXT,
    purpose TEXT NOT NULL,
    created_at TEXT NOT NULL,
    filter_query TEXT,
    image_ids TEXT NOT NULL,
    gate_result TEXT,
    adult_confirmed INTEGER NOT NULL DEFAULT 0,
    manifest TEXT NOT NULL
);

CREATE TABLE dataset_images (
    dataset_id TEXT NOT NULL REFERENCES dataset_versions(id),
    image_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    PRIMARY KEY (dataset_id, image_id)
);

CREATE INDEX dataset_images_image ON dataset_images (image_id);
"""


def migrate(conn: sqlite3.Connection) -> int:
    """Apply pending catalog migrations. Returns the schema version now on disk."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()
    current = int(row[0])
    if current < 1:
        conn.executescript(SCHEMA_V1)
        conn.execute(
            "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
            (1, datetime.now(UTC).isoformat()),
        )
        conn.commit()
        current = 1
    if current != SCHEMA_VERSION:
        raise RuntimeError(
            f"catalog schema version {current} is newer than this package "
            f"({SCHEMA_VERSION})"
        )
    return current
