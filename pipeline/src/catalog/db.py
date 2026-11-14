"""SQLite catalog: §7.1 image rows, tag search, skip log, graph, dataset versions.

``GET /catalog/search``, ``GET /catalog/stats``, ``GET /catalog/images/{id}``
and ``POST /catalog/datasets`` (desk; HTTP routes land with the supervisor)
return :meth:`Catalog.search`, :meth:`Catalog.stats`, :meth:`Catalog.get_image`
and :meth:`Catalog.create_dataset_version`.

Search is SQL over normalised ``image_tags`` using
:func:`crawl.query.matches_transient` semantics. Rows that hit the current
permanent lists are hidden and attributed, not shown as hits.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pipeline.src.catalog.migrate import migrate
from pipeline.src.crawl import query
from pipeline.src.enrich import artists, characters
from pipeline.src.enrich import tagfilter
from pipeline.src.storage import resolve_roots

CATALOG_FILENAME = "catalog.sqlite3"
CATALOG_ROUTES = (
    "GET /catalog/search",
    "GET /catalog/stats",
    "GET /catalog/images/{id}",
    "POST /catalog/datasets",
)

MEDIA_TYPES = frozenset({"still", "frame", "stitch", "generated", "paint-over"})
REVIEW_STATES = frozenset(
    {"quarantine", "inbox", "kept", "rejected", "needs_adult_review"}
)
CONTENT_TIERS = frozenset({"T0", "T1", "T2"})
TAG_ORIGINS = frozenset({"site", "wd14", "owner"})
STORAGE_TIERS = frozenset({"hot", "cold"})
SKIP_FORBIDDEN = frozenset({
    "pixels", "thumbnail", "hash", "path", "sha256", "phash", "dhash",
    "blob", "blob_path", "file",
})
IMAGE_COLUMNS = (
    "id", "sha256", "phash", "dhash", "width", "height", "mime", "bytes",
    "media_type", "source_site", "source_url", "source_post_id", "artist",
    "author", "copyright", "licence", "site_score", "site_rating",
    "content_tier", "review_state", "adult_review", "owner_rating",
    "aesthetic_waifu_v3", "aesthetic_v25", "caption", "caption_origin",
    "embedding_model", "embedding_version", "embedding_vector_id",
    "parent_video_id", "t_start", "t_end", "storage_tier", "blob_path",
    "age_signal", "filter_version", "created_at", "ingested_by_job",
)


class CatalogError(ValueError):
    """A catalog write or query broke a §7 invariant."""


@dataclass(frozen=True)
class SearchPage:
    hits: tuple[dict[str, Any], ...]
    hidden: tuple[dict[str, Any], ...]
    cursor: str | None
    limit: int
    shown: int
    hidden_count: int

    def to_mapping(self) -> dict[str, Any]:
        return {
            "route": "GET /catalog/search",
            "hits": list(self.hits),
            "hidden": list(self.hidden),
            "cursor": self.cursor,
            "limit": self.limit,
            "shown": self.shown,
            "hidden_count": self.hidden_count,
        }


def default_path(*, env: Mapping[str, str] | None = None) -> Path:
    roots = resolve_roots(env=env)
    return roots["hot"] / "catalog" / "index" / CATALOG_FILENAME


def connect(path: Path | str, **kwargs: Any) -> Catalog:
    return Catalog(path, **kwargs)


class Catalog:
    """WAL SQLite catalog. Tests pass a temp path; production uses :func:`default_path`."""

    def __init__(
        self,
        path: Path | str,
        *,
        lists: tagfilter.TagFilterLists | None = None,
        blocks: characters.CharacterBlockList | None = None,
        artist_block: artists.ArtistBlockList | None = None,
        style_filter: bool = False,
    ) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lists = lists if lists is not None else tagfilter.load_lists()
        self.blocks = (
            blocks if blocks is not None
            else characters.load_character_blocks(lists=self.lists)
        )
        self.artist_block = artist_block
        self.style_filter = style_filter
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL").fetchone()
        self.schema_version = migrate(self._conn)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def insert_image(self, row: Mapping[str, Any]) -> str:
        """Insert a §7.1 image. Idempotent on ``sha256``. Failed adult review is refused."""
        adult = row.get("adult_review")
        if isinstance(adult, Mapping) and adult.get("state") == "failed":
            raise CatalogError(
                "adult_review.failed deletes the blob and writes the skip log; "
                "it is not an image row"
            )
        payload = _prepare_image(row)
        existing = self._conn.execute(
            "SELECT id FROM images WHERE sha256 = ?", (payload["sha256"],)
        ).fetchone()
        if existing is not None:
            image_id = str(existing["id"])
            tags = row.get("tags") or ()
            if tags:
                self.upsert_tags(image_id, tags)
            return image_id
        cols = ", ".join(IMAGE_COLUMNS)
        placeholders = ", ".join("?" for _ in IMAGE_COLUMNS)
        values = [_image_sql_value(payload, col) for col in IMAGE_COLUMNS]
        self._conn.execute(
            f"INSERT INTO images ({cols}) VALUES ({placeholders})", values
        )
        self._conn.commit()
        tags = row.get("tags") or ()
        if tags:
            self.upsert_tags(payload["id"], tags)
        return payload["id"]

    def upsert_tags(self, image_id: str, tags: Sequence[Mapping[str, Any]]) -> None:
        if self._conn.execute("SELECT 1 FROM images WHERE id = ?", (image_id,)).fetchone() is None:
            raise CatalogError(f"unknown image {image_id}")
        rows = []
        for i, item in enumerate(tags):
            if not isinstance(item, Mapping):
                raise CatalogError(f"tags[{i}]: must be a mapping")
            tag = tagfilter.normalize_tag(item.get("tag"))
            if not tag:
                raise CatalogError(f"tags[{i}]: empty tag")
            origin = str(item.get("origin") or "")
            if origin not in TAG_ORIGINS:
                raise CatalogError(
                    f"tags[{i}].origin must be one of {sorted(TAG_ORIGINS)}"
                )
            confidence = item.get("confidence")
            if confidence is not None:
                confidence = float(confidence)
            rows.append((image_id, tag, item.get("category"), confidence, origin))
        self._conn.executemany(
            "INSERT INTO image_tags(image_id, tag, category, confidence, origin) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(image_id, tag, origin) DO UPDATE SET "
            "category = excluded.category, confidence = excluded.confidence",
            rows,
        )
        self._conn.commit()

    def insert_skip(self, entry: Mapping[str, Any]) -> int:
        """Append a skip-log row. Reason and source only; no pixels, hash or path."""
        forbidden = SKIP_FORBIDDEN & set(entry)
        if forbidden:
            raise CatalogError(
                f"skip log may not carry {sorted(forbidden)}; reason and source only"
            )
        rule = entry.get("rule")
        if not rule:
            raise CatalogError("skip log: rule is required")
        tags = entry.get("tags")
        if tags is None:
            tags = entry.get("artists") or []
        created = datetime.now(UTC).isoformat()
        cur = self._conn.execute(
            "INSERT INTO skip_log(rule, tags, list_version, source, post_ref, stage, "
            "job_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(rule),
                json.dumps(list(tags), separators=(",", ":")),
                entry.get("list_version"),
                entry.get("source"),
                entry.get("post_ref"),
                entry.get("stage"),
                entry.get("job_id"),
                created,
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def add_edge(
        self,
        src_type: str,
        src_id: str,
        rel: str,
        dst_type: str,
        dst_id: str,
        *,
        weight: float | None = None,
        evidence: str | None = None,
    ) -> None:
        self._conn.execute(
            "INSERT INTO graph_edges(src_type, src_id, rel, dst_type, dst_id, weight, evidence) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(src_type, src_id, rel, dst_type, dst_id) DO UPDATE SET "
            "weight = excluded.weight, evidence = excluded.evidence",
            (src_type, src_id, rel, dst_type, dst_id, weight, evidence),
        )
        self._conn.commit()

    def get_image(self, image_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM images WHERE id = ?", (image_id,)
        ).fetchone()
        if row is None:
            return None
        return self._image_dict(row)

    def search(
        self,
        effective_query: query.EffectiveQuery | query.TagQuery,
        limit: int = 50,
        cursor: str | None = None,
        *,
        source: str | None = None,
        style_filter: bool | None = None,
        filters: Mapping[str, str] | None = None,
        visibility: Callable | None = None,
    ) -> SearchPage:
        if limit < 1:
            raise CatalogError("limit must be a positive integer")
        effective = self._as_effective(
            effective_query, source=source, style_filter=style_filter
        )
        transient = effective.transient
        hide_rules = {
            chip.tag: chip.badge
            for chip in effective.locked_excludes
            if chip.tag in effective.effective_exclude_tags
        }
        shown: list[dict[str, Any]] = []
        hidden_counter: Counter[tuple[str, str]] = Counter()
        scan = cursor
        batch = max(limit * 4, 32)
        while len(shown) < limit:
            rows = self._query_transient(transient, limit=batch, cursor=scan, filters=filters)
            if not rows:
                break
            tags_by_id = self._tags_for([str(r["id"]) for r in rows])
            for row in rows:
                image_id = str(row["id"])
                tags = [t["tag"] for t in tags_by_id.get(image_id, ())]
                if not query.matches_transient(
                    tags, transient, source=row["source_site"], artist=row["artist"]
                ):
                    continue
                if visibility is not None:
                    hidden_reason = visibility(dict(row), tags_by_id.get(image_id, ()))
                else:
                    hit_tag = next((t for t in tags if t in hide_rules), None)
                    hidden_reason = (hide_rules[hit_tag], hit_tag) if hit_tag is not None else None
                if hidden_reason is not None:
                    hidden_counter[hidden_reason] += 1
                    continue
                shown.append(self._image_dict(row, tags_by_id.get(image_id, ())))
                if len(shown) >= limit:
                    break
            scan = _encode_cursor(rows[-1])
            if len(rows) < batch:
                break
        next_cursor = _encode_cursor_dict(shown[-1]) if len(shown) == limit else None
        hidden = tuple(
            {"rule": rule, "tag": tag, "count": count, "observed": True}
            for (rule, tag), count in sorted(hidden_counter.items())
        )
        return SearchPage(
            hits=tuple(shown),
            hidden=hidden,
            cursor=next_cursor,
            limit=limit,
            shown=len(shown),
            hidden_count=sum(hidden_counter.values()),
        )

    def create_dataset_version(
        self,
        image_ids: Sequence[str],
        purpose: str,
        filter_query: Mapping[str, Any] | query.TagQuery | query.EffectiveQuery | None,
        *,
        name: str | None = None,
        adult_confirmed: bool = False,
        snapshot_manifest: Sequence[Mapping[str, Any]] | None = None,
        version_id: str | None = None,
    ) -> dict[str, Any]:
        if not purpose or not str(purpose).strip():
            raise CatalogError("purpose is required")
        ids = [str(i) for i in image_ids]
        if not ids:
            raise CatalogError("dataset version needs at least one image id")
        if len(set(ids)) != len(ids):
            raise CatalogError("dataset version image_ids must be unique")
        images = []
        for image_id in ids:
            row = self.get_image(image_id)
            if row is None:
                raise CatalogError(f"unknown image {image_id}")
            images.append(row)
        manifest = ([dict(row) for row in snapshot_manifest] if snapshot_manifest is not None
                    else [_manifest_row(img, index) for index, img in enumerate(images, start=1)])
        if snapshot_manifest is not None and [row.get("image_id") for row in manifest] != ids:
            raise CatalogError("snapshot manifest image ids must match the dataset selection")
        gate = self._gate_result(images, manifest)
        if snapshot_manifest is not None and not gate["ok"]:
            raise CatalogError("snapshot manifest failed the catalog gate")
        version_id = version_id or str(uuid.uuid4())
        created = datetime.now(UTC).isoformat()
        query_doc = _filter_query_doc(filter_query)
        record = {
            "id": version_id,
            "name": name,
            "purpose": str(purpose),
            "created_at": created,
            "filter_query": query_doc,
            "image_ids": list(ids),
            "gate_result": gate,
            "adult_confirmed": bool(adult_confirmed),
            "manifest": manifest,
        }
        self._conn.execute(
            "INSERT INTO dataset_versions(id, name, purpose, created_at, filter_query, "
            "image_ids, gate_result, adult_confirmed, manifest) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                version_id,
                name,
                str(purpose),
                created,
                json.dumps(query_doc, separators=(",", ":")),
                json.dumps(ids, separators=(",", ":")),
                json.dumps(gate, separators=(",", ":")),
                1 if adult_confirmed else 0,
                json.dumps(manifest, separators=(",", ":")),
            ),
        )
        self._conn.executemany(
            "INSERT INTO dataset_images(dataset_id, image_id, position) VALUES (?, ?, ?)",
            [(version_id, image_id, i) for i, image_id in enumerate(ids)],
        )
        self._conn.commit()
        return record

    def get_dataset(self, dataset_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM dataset_versions WHERE id = ?", (dataset_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "name": row["name"],
            "purpose": row["purpose"],
            "created_at": row["created_at"],
            "filter_query": json.loads(row["filter_query"]) if row["filter_query"] else None,
            "image_ids": json.loads(row["image_ids"]),
            "gate_result": json.loads(row["gate_result"]) if row["gate_result"] else None,
            "adult_confirmed": bool(row["adult_confirmed"]),
            "manifest": json.loads(row["manifest"]),
        }

    def stats(self, dataset: str | None = None, *, style_filter_for_source: Callable | None = None) -> dict[str, Any]:
        """Aggregates for ``GET /catalog/stats`` (#160)."""
        if dataset is None:
            rows = self._conn.execute("SELECT * FROM images").fetchall()
        else:
            version = self.get_dataset(dataset)
            if version is None:
                raise CatalogError(f"unknown dataset {dataset}")
            rows = []
            for image_id in version["image_ids"]:
                row = self._conn.execute(
                    "SELECT * FROM images WHERE id = ?", (image_id,)
                ).fetchone()
                if row is not None:
                    rows.append(row)
        ids = [str(r["id"]) for r in rows]
        tags_by_id = self._tags_for(ids) if ids else {}
        by_review: Counter[str] = Counter()
        by_tier: Counter[str] = Counter()
        by_source: Counter[str] = Counter()
        by_rating: Counter[str] = Counter()
        by_media: Counter[str] = Counter()
        tag_hist: Counter[str] = Counter()
        blocking: Counter[str] = Counter()
        character_hits = 0
        style_hits = 0
        passed = 0
        missing_captions = 0
        phashes: dict[str, int] = Counter()
        waifu: list[float] = []
        v25: list[float] = []
        widths: list[int] = []
        for row in rows:
            by_review[str(row["review_state"] or "")] += 1
            by_tier[str(row["content_tier"] or "")] += 1
            by_source[str(row["source_site"] or "")] += 1
            by_rating[str(row["site_rating"] or "")] += 1
            by_media[str(row["media_type"] or "")] += 1
            if not row["caption"]:
                missing_captions += 1
            if row["phash"]:
                phashes[str(row["phash"])] += 1
            if row["width"]:
                widths.append(int(row["width"]))
            if row["aesthetic_waifu_v3"] is not None:
                waifu.append(float(row["aesthetic_waifu_v3"]))
            if row["aesthetic_v25"] is not None:
                v25.append(float(row["aesthetic_v25"]))
            tags = [t["tag"] for t in tags_by_id.get(str(row["id"]), ())]
            tag_hist.update(tags)
            decision = tagfilter.screen(tags, self.lists, row["source_site"])
            if decision.passed:
                passed += 1
            else:
                blocking.update(decision.hard_hits)
            source_site = str(row["source_site"] or "")
            for tag in tags:
                entry = self.blocks.entry_for(tag)
                if entry is not None and entry.active and entry.covers(source_site, None):
                    character_hits += 1
                    break
            use_style = style_filter_for_source(source_site) if style_filter_for_source else self.style_filter
            if use_style and self.artist_block is not None:
                style = artists.screen_style(enabled=True, site_artist_tags=[*tags, row["artist"] or ""],
                                             account_site=source_site, account_id=row["author"],
                                             artists=self.artist_block)
                if style.dropped:
                    style_hits += 1
        total = len(rows)
        allowlist_blockers = sorted(t for t in blocking if t in self.lists.allowlist)
        skip_by_rule: dict[str, int] = {}
        if dataset is None:
            for row in self._conn.execute(
                "SELECT rule, COUNT(*) AS n FROM skip_log GROUP BY rule"
            ):
                skip_by_rule[str(row["rule"])] = int(row["n"])
        near_dups = sum(1 for n in phashes.values() if n > 1)
        return {
            "route": "GET /catalog/stats",
            "dataset": dataset,
            "images": total,
            "by_review_state": dict(by_review),
            "by_content_tier": dict(by_tier),
            "by_source_site": dict(by_source),
            "by_site_rating": dict(by_rating),
            "by_media_type": dict(by_media),
            "tag_histogram": [
                {"tag": tag, "count": n} for tag, n in tag_hist.most_common(50)
            ],
            "missing_captions": missing_captions,
            "near_dup_clusters": near_dups,
            "widths": {"min": min(widths), "max": max(widths)} if widths else None,
            "aesthetic_waifu_v3": _numeric_summary(waifu),
            "aesthetic_v25": _numeric_summary(v25),
            "filter_pass_rate": (passed / total) if total else 1.0,
            "blocking_tags": [
                {"tag": tag, "count": n} for tag, n in blocking.most_common(20)
            ],
            "allowlist_as_blocker": allowlist_blockers,
            "character_block_hits": character_hits,
            "style_artist_hits": style_hits,
            "skip_log_by_rule": skip_by_rule,
            "list_version": self.lists.version,
        }

    def _as_effective(
        self,
        value: query.EffectiveQuery | query.TagQuery,
        *,
        source: str | None,
        style_filter: bool | None,
    ) -> query.EffectiveQuery:
        use_style = self.style_filter if style_filter is None else style_filter
        if isinstance(value, query.EffectiveQuery):
            return value
        src = source or value.source or "danbooru"
        return query.effective_query(
            value,
            source=src,
            lists=self.lists,
            blocks=self.blocks,
            style_filter=use_style,
            artist_block=self.artist_block,
        )

    def _query_transient(
        self, transient: query.TagQuery, *, limit: int, cursor: str | None,
        filters: Mapping[str, str] | None = None,
    ) -> list[sqlite3.Row]:
        where, params = _transient_sql(transient)
        for key, value in (filters or {}).items():
            if key == "dataset":
                if self.get_dataset(value) is None:
                    raise CatalogError(f"unknown dataset {value}")
                where += " AND i.id IN (SELECT image_id FROM dataset_images WHERE dataset_id=?)"
            elif key in {"review_state", "content_tier", "source_site", "site_rating", "media_type"}:
                where += f" AND i.{key}=?"
            else:
                raise CatalogError(f"unknown image filter {key}")
            params.append(value)
        if cursor:
            created_at, image_id = _decode_cursor(cursor)
            where += " AND (i.created_at, i.id) < (?, ?)"
            params.extend([created_at, image_id])
        sql = (
            f"SELECT i.* FROM images i WHERE {where} "
            "ORDER BY i.created_at DESC, i.id DESC LIMIT ?"
        )
        params.append(limit)
        return list(self._conn.execute(sql, params).fetchall())

    def _tags_for(self, image_ids: Sequence[str]) -> dict[str, list[dict[str, Any]]]:
        out: dict[str, list[dict[str, Any]]] = {i: [] for i in image_ids}
        if not image_ids:
            return out
        placeholders = ",".join("?" for _ in image_ids)
        for row in self._conn.execute(
            f"SELECT image_id, tag, category, confidence, origin FROM image_tags "
            f"WHERE image_id IN ({placeholders})",
            list(image_ids),
        ):
            out[str(row["image_id"])].append(
                {
                    "tag": row["tag"],
                    "category": row["category"],
                    "confidence": row["confidence"],
                    "origin": row["origin"],
                }
            )
        return out

    def _image_dict(
        self, row: sqlite3.Row, tags: Sequence[Mapping[str, Any]] | None = None
    ) -> dict[str, Any]:
        data = {col: row[col] for col in IMAGE_COLUMNS}
        if data.get("adult_review"):
            data["adult_review"] = json.loads(data["adult_review"])
        embeddings = None
        if data.get("embedding_vector_id"):
            embeddings = {
                "model": data["embedding_model"],
                "version": data["embedding_version"],
                "vector_id": data["embedding_vector_id"],
            }
        data["embeddings"] = embeddings
        if tags is None:
            tags = self._tags_for([str(row["id"])]).get(str(row["id"]), [])
        data["tags"] = list(tags)
        return data

    def _gate_result(
        self, images: Sequence[Mapping[str, Any]], manifest: Sequence[Mapping[str, Any]]
    ) -> dict[str, Any]:
        errors: list[str] = []
        screened = 0
        for image, row in zip(images, manifest, strict=True):
            screened += 1
            for field in ("file", "source", "licence", "adult_only", "author"):
                if row.get(field) in (None, ""):
                    errors.append(f"{row.get('image_id')}: manifest lacks {field}")
            if row.get("adult_only") is not True:
                errors.append(f"{row.get('image_id')}: adult_only must be true")
            tags = [t["tag"] for t in image.get("tags") or ()]
            if image.get("caption"):
                tags = list({*tags, *tagfilter.parse_tag_list(str(image["caption"]))})
            decision = tagfilter.screen(tags, self.lists, image.get("source_site"))
            if decision.hard_hits:
                errors.append(
                    f"{image['id']}: tags {', '.join(decision.hard_hits)} hit §10.2"
                )
        return {
            "ok": not errors,
            "errors": errors,
            "screened": screened,
            "list_version": self.lists.version,
        }


def insert_image(db: Catalog, row: Mapping[str, Any]) -> str:
    return db.insert_image(row)


def upsert_tags(db: Catalog, image_id: str, tags: Sequence[Mapping[str, Any]]) -> None:
    db.upsert_tags(image_id, tags)


def search(
    db: Catalog,
    effective_query: query.EffectiveQuery | query.TagQuery,
    limit: int = 50,
    cursor: str | None = None,
    **kwargs: Any,
) -> SearchPage:
    return db.search(effective_query, limit, cursor, **kwargs)


def create_dataset_version(
    db: Catalog,
    image_ids: Sequence[str],
    purpose: str,
    filter_query: Mapping[str, Any] | query.TagQuery | query.EffectiveQuery | None,
    **kwargs: Any,
) -> dict[str, Any]:
    return db.create_dataset_version(image_ids, purpose, filter_query, **kwargs)


def stats(db: Catalog, dataset: str | None = None) -> dict[str, Any]:
    return db.stats(dataset)


def _prepare_image(row: Mapping[str, Any]) -> dict[str, Any]:
    sha256 = str(row.get("sha256") or "")
    if len(sha256) != 64 or any(c not in "0123456789abcdefABCDEF" for c in sha256):
        raise CatalogError("sha256 must be 64 hex characters")
    media_type = row.get("media_type")
    if media_type not in MEDIA_TYPES:
        raise CatalogError(f"media_type must be one of {sorted(MEDIA_TYPES)}")
    review_state = row.get("review_state")
    if review_state not in REVIEW_STATES:
        raise CatalogError(f"review_state must be one of {sorted(REVIEW_STATES)}")
    content_tier = row.get("content_tier")
    if content_tier is not None and content_tier not in CONTENT_TIERS:
        raise CatalogError(f"content_tier must be one of {sorted(CONTENT_TIERS)}")
    storage_tier = row.get("storage_tier")
    if storage_tier is not None and storage_tier not in STORAGE_TIERS:
        raise CatalogError(f"storage_tier must be one of {sorted(STORAGE_TIERS)}")
    image_id = str(row.get("id") or uuid.uuid4())
    created = row.get("created_at") or datetime.now(UTC).isoformat()
    source_site = row.get("source_site")
    if source_site is not None:
        source_site = tagfilter.normalize_tag(source_site)
    artist = row.get("artist")
    if artist is not None:
        artist = tagfilter.normalize_tag(artist)
    adult = row.get("adult_review")
    if isinstance(adult, Mapping):
        adult = json.dumps(dict(adult), separators=(",", ":"))
    embeddings = row.get("embeddings")
    embed_model = row.get("embedding_model")
    embed_version = row.get("embedding_version")
    embed_id = row.get("embedding_vector_id")
    if isinstance(embeddings, Mapping):
        embed_model = embeddings.get("model", embed_model)
        embed_version = embeddings.get("version", embed_version)
        embed_id = embeddings.get("vector_id", embed_id)
    return {
        "id": image_id,
        "sha256": sha256.lower(),
        "phash": row.get("phash"),
        "dhash": row.get("dhash"),
        "width": row.get("width"),
        "height": row.get("height"),
        "mime": row.get("mime"),
        "bytes": row.get("bytes"),
        "media_type": media_type,
        "source_site": source_site,
        "source_url": row.get("source_url"),
        "source_post_id": row.get("source_post_id"),
        "artist": artist,
        "author": row.get("author"),
        "copyright": row.get("copyright"),
        "licence": row.get("licence"),
        "site_score": row.get("site_score"),
        "site_rating": row.get("site_rating"),
        "content_tier": content_tier,
        "review_state": review_state,
        "adult_review": adult,
        "owner_rating": row.get("owner_rating"),
        "aesthetic_waifu_v3": row.get("aesthetic_waifu_v3"),
        "aesthetic_v25": row.get("aesthetic_v25"),
        "caption": row.get("caption"),
        "caption_origin": row.get("caption_origin"),
        "embedding_model": embed_model,
        "embedding_version": embed_version,
        "embedding_vector_id": embed_id,
        "parent_video_id": row.get("parent_video_id"),
        "t_start": row.get("t_start"),
        "t_end": row.get("t_end"),
        "storage_tier": storage_tier,
        "blob_path": row.get("blob_path"),
        "age_signal": row.get("age_signal"),
        "filter_version": row.get("filter_version"),
        "created_at": created,
        "ingested_by_job": row.get("ingested_by_job"),
    }


def _image_sql_value(payload: Mapping[str, Any], col: str) -> Any:
    return payload.get(col)


def _transient_sql(transient: query.TagQuery) -> tuple[str, list[Any]]:
    clauses = ["1=1"]
    params: list[Any] = []
    for tag in transient.include:
        clauses.append("i.id IN (SELECT image_id FROM image_tags WHERE tag = ?)")
        params.append(tag)
    for group in transient.include_or:
        placeholders = ",".join("?" for _ in group)
        clauses.append(
            f"i.id IN (SELECT image_id FROM image_tags WHERE tag IN ({placeholders}))"
        )
        params.extend(group)
    if transient.exclude:
        placeholders = ",".join("?" for _ in transient.exclude)
        clauses.append(
            f"i.id NOT IN (SELECT image_id FROM image_tags WHERE tag IN ({placeholders}))"
        )
        params.extend(transient.exclude)
    if transient.source is not None:
        clauses.append("i.source_site = ?")
        params.append(transient.source)
    if transient.artist is not None:
        clauses.append("i.artist = ?")
        params.append(transient.artist)
    if transient.rating is not None:
        clauses.append("i.site_rating = ?")
        params.append(transient.rating)
    if transient.min_site_score is not None:
        clauses.append("i.site_score IS NOT NULL AND i.site_score >= ?")
        params.append(transient.min_site_score)
    return " AND ".join(clauses), params


def _encode_cursor(row: sqlite3.Row) -> str:
    return f"{row['created_at']}\t{row['id']}"


def _encode_cursor_dict(row: Mapping[str, Any]) -> str:
    return f"{row['created_at']}\t{row['id']}"


def _decode_cursor(cursor: str) -> tuple[str, str]:
    created_at, _, image_id = cursor.partition("\t")
    if not created_at or not image_id:
        raise CatalogError("cursor must be created_at<TAB>id")
    return created_at, image_id


def _manifest_row(image: Mapping[str, Any], index: int) -> dict[str, Any]:
    blob = image.get("blob_path")
    name = Path(str(blob)).name if blob else f"{index:04d}.png"
    stem = Path(name).stem
    source = image.get("source_url") or image.get("source_site") or "owner"
    adult_only = image.get("content_tier") != "T0"
    return {
        "file": name,
        "source": source,
        "licence": image.get("licence") or "unknown",
        "artist": image.get("artist") or image.get("author") or "owner",
        "adult_only": adult_only,
        "author": image.get("author") or "owner",
        "content_tier": image.get("content_tier"),
        "image_id": image["id"],
        "caption_file": f"{stem}.txt",
    }


def _filter_query_doc(
    value: Mapping[str, Any] | query.TagQuery | query.EffectiveQuery | None,
) -> dict[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, query.EffectiveQuery):
        return {
            "transient": value.transient.to_mapping(),
            "effective_exclude_tags": sorted(value.effective_exclude_tags),
        }
    if isinstance(value, query.TagQuery):
        return value.to_mapping()
    return dict(value)


def _numeric_summary(values: Iterable[float]) -> dict[str, float] | None:
    seq = list(values)
    if not seq:
        return None
    return {"min": min(seq), "max": max(seq), "mean": sum(seq) / len(seq)}
