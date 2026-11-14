"""Persistent stdio catalog service; HTTP and accounts stay in control."""

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import uuid
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict

from pipeline.src import REPO_ROOT
from pipeline.src.enrich import artists, characters
from pipeline.src import config
from pipeline.src.catalog import db
from pipeline.src.crawl import query
from pipeline.src.datasets.import_folder import export_snapshot
from pipeline.src.enrich import tagfilter
from pipeline.src.storage import StorageGuardError, resolve_roots


class RequestError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class CatalogService:
    def __init__(self, catalog: db.Catalog, *, sources=None, refresh=True, exporter=export_snapshot):
        self.catalog = catalog
        self.sources = sources if sources is not None else config.load_sources()
        self.refresh = refresh
        self.exporter = exporter

    def _refresh(self):
        if self.refresh:
            self.catalog.lists = tagfilter.load_lists()
            self.catalog.blocks = characters.load_character_blocks(lists=self.catalog.lists)
            self.catalog.artist_block = artists.load_artist_block(lists=self.catalog.lists)
            self.sources = config.load_sources()

    def _style(self, source, args):
        requested = args.get("style_filter", False)
        if not isinstance(requested, bool):
            raise RequestError("style_filter must be true or false")
        # A request cannot switch off an enabled permanent source setting.
        return bool((self.sources.get(source) or {}).get("style_filter")) or requested

    def _effective(self, args):
        raw = args.get("query", args.get("q", {}))
        if isinstance(raw, str):
            transient = query.TagQuery.from_mapping(json.loads(raw)) if raw.lstrip().startswith("{") else query.parse_legacy_tags(raw)
        elif isinstance(raw, Mapping):
            transient = query.TagQuery.from_mapping(raw.get("transient", raw))
        else:
            raise RequestError("query must be an object or a tag string")
        overrides = {key: args[key] for key in ("artist", "rating", "min_site_score") if key in args}
        if overrides:
            transient = query.TagQuery.from_mapping({**transient.to_mapping(), **overrides})
        source = args.get("source") or (transient.source if transient.source in self.sources else "danbooru")
        if not isinstance(source, str) or source not in self.sources:
            raise RequestError("unknown source")
        effective = query.effective_query(
            transient, source=source, subreddit=args.get("subreddit"),
            lists=self.catalog.lists, blocks=self.catalog.blocks,
            artist_block=self.catalog.artist_block, style_filter=self._style(source, args),
        )
        return effective, source

    def _visibility(self, image, tags, args):
        source = image.get("source_site") or "owner"
        names = sorted({*(row["tag"] for row in tags), *tagfilter.parse_tag_list(image.get("caption") or "")})
        decision = tagfilter.screen(names, self.catalog.lists, source)
        if decision.hard_hits:
            return "age", decision.hard_hits[0]
        site_tags = [row["tag"] for row in tags if row.get("origin") != "wd14"]
        site_tags.extend(tagfilter.parse_tag_list(image.get("caption") or ""))
        wd_tags = {row["tag"]: row.get("confidence") or 0 for row in tags
                   if row.get("origin") == "wd14" and row.get("category") == "character"}
        character = characters.screen_characters(site_tags, wd_tags, source,
                                                 blocks=self.catalog.blocks, lists=self.catalog.lists)
        if character.block_hits:
            return "character", character.block_hits[0].tag
        style = artists.screen_style(
            enabled=self._style(source, args), site_artist_tags=[*names, image.get("artist") or ""],
            account_site=source, account_id=image.get("author"), artists=self.catalog.artist_block,
        )
        if style.artist_hits:
            return "style-artist", style.artist_hits[0].match
        return None

    @staticmethod
    def _filters(args):
        for key in ("review_state", "content_tier", "source_site", "site_rating", "media_type", "dataset"):
            if key in args and (not isinstance(args[key], str) or not args[key]):
                raise RequestError(f"{key} must be a nonempty string")
        return {key: args[key] for key in ("review_state", "content_tier", "source_site", "site_rating", "media_type", "dataset")
                if args.get(key) is not None}

    def _page(self, effective, args, limit=50, cursor=None):
        return self.catalog.search(
            effective, limit=limit, cursor=cursor, filters=self._filters(args),
            visibility=lambda image, tags: self._visibility(image, tags, args),
        )

    @staticmethod
    def _drops(hidden):
        counts = Counter()
        for row in hidden:
            counts[row["rule"]] += row["count"]
        return [{"reason": rule, "count": count} for rule, count in sorted(counts.items())]

    def _summary(self, effective, args):
        count = 0
        hidden = Counter()
        cursor = None
        while True:
            page = self._page(effective, args, limit=200, cursor=cursor)
            count += page.shown
            for row in page.hidden:
                hidden[(row["rule"], row["tag"])] += row["count"]
            if page.cursor is None:
                break
            cursor = page.cursor
        return count, [{"rule": rule, "tag": tag, "count": n, "observed": True}
                       for (rule, tag), n in sorted(hidden.items())]

    def dispatch(self, operation, args):
        if not isinstance(args, dict):
            raise RequestError("args must be an object")
        self._refresh()
        if operation == "stats":
            if args.get("dataset") and self.catalog.get_dataset(args["dataset"]) is None:
                raise RequestError("dataset not found", 404)
            return self.catalog.stats(dataset=args.get("dataset"),
                                      style_filter_for_source=lambda source: self._style(source, args))
        if operation == "tag-vocab":
            fixture = json.loads((REPO_ROOT / "pipeline/tests/fixtures/booru_tags.json").read_text())
            tags = set(self.catalog.lists.allowlist)
            for key in ("sfw", "adult_t2", "deny_positives", "review"):
                for caption in fixture.get(key, []):
                    tags.update(tagfilter.parse_tag_list(caption))
            return {"tags": sorted(tags), "stub": True,
                    "source": "tag_filter allowlist and recorded tag fixture; WD vocabulary not pinned"}
        if operation == "dataset":
            return self._dataset(args)
        if operation == "image":
            row = self.catalog.get_image(args.get("id"))
            if row is None or self._visibility(row, row["tags"], args):
                raise RequestError("catalog image not found", 404)
            return row
        if operation not in {"preview", "search", "images"}:
            raise RequestError("unknown catalog operation")
        effective, source = self._effective(args)
        if operation == "preview":
            compiled = query.compile_query(effective, source=source, sources=self.sources, lists=self.catalog.lists)
            count, hidden = self._summary(effective, args)
            transient = {"min_site_score": None, "rating": None, "source": None, "artist": None,
                         **effective.transient.to_mapping()}
            return {
                "effective": {"transient": transient,
                              "locked_excludes": [asdict(c) for c in effective.locked_excludes],
                              "locked_includes": [asdict(c) for c in effective.locked_includes],
                              "effective_exclude_tags": sorted(effective.effective_exclude_tags),
                              "effective_include_tags": sorted(effective.effective_include_tags)},
                "compiled": asdict(compiled), "preview_count": count,
                "drop_stats": self._drops(hidden), "preview_scope": "catalog",
            }
        limit = args.get("limit", 50)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise RequestError("limit must be an integer between 1 and 200")
        cursor = args.get("cursor")
        if cursor is not None and (not isinstance(cursor, str) or len(cursor) > 1024):
            raise RequestError("cursor must be an opaque string")
        page = self._page(effective, args, limit=limit, cursor=cursor)
        result = page.to_mapping()
        result["drop_stats"] = self._drops(page.hidden)
        if operation == "search":
            total, hidden = self._summary(effective, args)
            result["total"] = total
            result["drop_stats"] = self._drops(hidden)
        if operation == "images":
            result["images"] = result.pop("hits")
            result["route"] = "GET /catalog/images"
        return result

    def _dataset(self, args):
        if set(args) - {"image_ids", "purpose", "filter_query", "name", "adult_confirmed", "trigger", "style_filter", "source"}:
            raise RequestError("unknown dataset field")
        if args.get("name") is not None and not isinstance(args["name"], str):
            raise RequestError("name must be a string")
        if not isinstance(args.get("trigger", "rp_charlotte"), str):
            raise RequestError("trigger must be a string")
        ids = args.get("image_ids")
        if (not isinstance(ids, list) or not ids or len(ids) > 1000
                or not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids)):
            raise RequestError("image_ids must be a nonempty unique list (at most 1000)")
        if args.get("adult_confirmed") is not True:
            raise RequestError("adult_confirmed: true is required")
        purpose = args.get("purpose")
        if not isinstance(purpose, str) or not purpose.strip():
            raise RequestError("purpose is required")
        rows = []
        for image_id in ids:
            row = self.catalog.get_image(image_id)
            if row is None:
                raise RequestError("catalog image not found", 404)
            if self._visibility(row, row["tags"], args):
                raise RequestError("selection contains an image hidden by current permanent filters")
            review = row.get("adult_review") or {}
            if not isinstance(review, Mapping):
                raise RequestError("invalid recorded adult review")
            if row["content_tier"] in {"T1", "T2"} and review.get("state") != "passed":
                raise RequestError("each T1/T2 image needs a passed adult-appearance review")
            # Explicit request confirmation, never a synthesized default.
            rows.append({**row, "adult_only": True})
        filter_query = args.get("filter_query", {})
        if not isinstance(filter_query, (dict, str)):
            raise RequestError("filter_query must be a tag string or object")
        effective, _ = self._effective({**args, "query": filter_query})
        for row in rows:
            if not query.matches_transient([t["tag"] for t in row["tags"]], effective.transient,
                                            source=row["source_site"], artist=row["artist"]):
                raise RequestError("selection does not match filter_query")
        version_id = str(uuid.uuid4())
        out_dir = resolve_roots()["hot"] / "datasets" / version_id
        snapshot = self.exporter(rows, out_dir, trigger=args.get("trigger", "rp_charlotte"))
        try:
            record = self.catalog.create_dataset_version(
                ids, purpose, effective, name=args.get("name"), adult_confirmed=True,
                snapshot_manifest=snapshot.manifest, version_id=version_id,
            )
        except BaseException:
            self.catalog._conn.rollback()
            shutil.rmtree(out_dir)
            raise
        return {**record, "out_dir": str(snapshot.out_dir), "manifest_path": str(snapshot.manifest_path),
                "warnings": list(snapshot.warnings), "gate_summary": snapshot.gate_summary}


def serve(service, reader, writer):
    for line in reader:
        try:
            request = json.loads(line)
            result = service.dispatch(request["op"], request.get("args", {}))
            response = {"ok": True, "result": result}
        except (ValueError, TypeError, KeyError) as exc:
            service.catalog._conn.rollback()
            response = {"ok": False, "status": getattr(exc, "status", 400), "error": str(exc)}
        except StorageGuardError as exc:
            response = {"ok": False, "status": 409, "error": str(exc)}
        except (OSError, sqlite3.Error):
            service.catalog._conn.rollback()
            response = {"ok": False, "status": 503, "error": "catalog storage unavailable"}
        except Exception:  # noqa: BLE001 — keep the service alive; details stay out of the response
            service.catalog._conn.rollback()
            response = {"ok": False, "status": 500, "error": "internal catalog error"}
        writer.write(json.dumps(response) + "\n")
        writer.flush()


def main(argv):
    if argv:
        raise RequestError("catalog-broker takes no arguments")
    with db.Catalog(db.default_path()) as catalog:
        serve(CatalogService(catalog), sys.stdin, sys.stdout)
    return 0
