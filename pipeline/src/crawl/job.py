"""§6.1 crawl job runner: query compile, paging, pre-download chain, archive writes.

The runner is sequential — one request at a time — and every request to the
same host waits at least the source's ``interval_s`` rate note
(``sources.yaml``). Booru-family listings carry tags before bytes, so the
pre-download chain (§10.2 → §10.4 → §10.3 when the source enables it → the
job's transient query) runs on post metadata. A hard-deny hit is never
requested and never written, not even as a temp file.

Outputs on a real run land under the cold root at
``archive/crawl/{source}/{date}/{job}/``: numbered-free filenames per post
(``{post_id}{ext}``), a ``manifest.jsonl`` provenance row per kept file, and a
``skips.jsonl`` of reason-and-source-only drop rows. A ``dry_run`` returns the
observed count and a metadata-only sample and writes nothing.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import stat
import time
import urllib.parse
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any

from pipeline.src import __version__
from pipeline.src.enrich import artists, characters
from pipeline.src import config
from pipeline.src.crawl import query
from pipeline.src.crawl.adapters import adapter_for
from pipeline.src.crawl.adapters.base import (
    CrawlError,
    SecretsError,
    Transport,
    TransportError,
    UrllibTransport,
)
from pipeline.src.enrich import tagfilter
from pipeline.src.storage import tiers as storage

DATA_ROOT_ENV = "ROGUE_PLAY_DATA"
DEFAULT_DATA_ROOT = "~/RoguePlay-Data"
SECRETS_SUBDIR = "secrets"
ARCHIVE_SUBDIR = PurePosixPath("archive/crawl")
DEFAULT_MAX_ITEMS = 100
MAX_MAX_ITEMS = 10_000
DEFAULT_TEMP_BYTE_CAP = 1024**3          # one download between free-space checks
LISTING_BYTE_CAP = 64 * 1024**2
SAMPLE_SIZE = 20
RATINGS = frozenset({"g", "s", "q", "e"})
USER_AGENT = f"rogue-play-pipeline/{__version__} (personal archiving pipeline)"
_JOB_SLUG = re.compile(r"[^A-Za-z0-9_.-]")

_PAYLOAD_BYPASS_KEYS = frozenset({
    "skip_filters",
    "bypass_filters",
    "relax_safety",
    "disable_tag_filter",
    "disable_character_block",
    "disable_artist_block",
})


class CrawlJobError(CrawlError, ValueError):
    """A crawl payload, source config, or job state cannot run."""


@dataclass(frozen=True)
class CrawlJobResult:
    job_id: str | None
    source: str
    dry_run: bool
    content_tier: str | None
    sent: str
    sent_native_parts: tuple[str, ...]
    client_side: tuple[dict[str, Any], ...]     # clauses that did not fit the native cap
    post_download_checks: tuple[str, ...]
    count_upper_bound_only: bool
    site_count: int | None                       # sources that publish a total
    posts_seen: int
    accepted: int
    skipped: int
    bytes_written: int
    sample: tuple[dict[str, Any], ...]           # dry-run sample, metadata only
    skips: tuple[dict[str, Any], ...]
    downloads: tuple[str, ...]
    target: str | None                           # archive dir on a real run


def _resolve_data_root(data_root: Path | str | None, env: Mapping[str, str] | None) -> Path:
    if data_root is not None:
        return Path(data_root).expanduser()
    environ = os.environ if env is None else env
    return Path(environ.get(DATA_ROOT_ENV, DEFAULT_DATA_ROOT)).expanduser()


def _load_auth(source: str, adapter, data_root: Path, requires: bool) -> dict[str, str]:
    path = data_root / SECRETS_SUBDIR / f"{source}.json"
    if path.exists():
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            raise SecretsError(f"{path}: permissions {oct(mode)}; secrets must be 0600")
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SecretsError(f"{path}: invalid JSON: {exc}") from exc
        if not isinstance(doc, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in doc.items()):
            raise SecretsError(f"{path}: must be a JSON object of string keys to strings")
        return adapter.validate_auth(doc, source=source)
    if requires:
        raise SecretsError(
            f"{source}: this source requires credentials; add "
            f"{path} (mode 0600) with the site's API credentials")
    return {}


def _job_slug(job_id: str | None) -> str:
    if not job_id:
        return "manual"
    slug = _JOB_SLUG.sub("_", str(job_id))
    return slug or "manual"


def _transient_miss(post, transient: query.TagQuery,
                    ratings_allowed: frozenset[str], source: str,
                    artist_pool) -> str | None:
    """Best-effort reason the post fails the job query, or None when it passes.

    ``artist_pool`` is the post's artist tags, or the full tag list for
    sources whose listings carry no tag categories (Gelbooru family). Artist
    predicates use the same exact flat-tag semantics as permanent exclusions,
    including when no native query slot was available for the predicate.
    """
    if query.matches_transient(post.tags, transient, source=source,
                               artist=artist_pool):
        if transient.min_site_score is not None:
            if post.score is None:
                return f"site score unknown < {transient.min_site_score}"
            if post.score < transient.min_site_score:
                return f"site score {post.score} < {transient.min_site_score}"
        if transient.rating is not None and post.rating != transient.rating:
            return f"rating {post.rating} != requested {transient.rating}"
        if post.rating not in ratings_allowed:
            return f"rating {post.rating} not in ratings_allowed"
        return None
    tags = {tagfilter.normalize_tag(t) for t in post.tags}
    tags.discard("")
    for tag in transient.exclude:
        if tag in tags:
            return f"excluded tag: {tag}"
    for tag in transient.include:
        if tag not in tags:
            return f"missing include: {tag}"
    for group in transient.include_or:
        if not any(alt in tags for alt in group):
            return "missing OR group: " + " | ".join(group)
    if transient.source is not None and tagfilter.normalize_tag(source) != transient.source:
        return f"source {source} != requested {transient.source}"
    if transient.artist is not None and transient.artist not in {
            tagfilter.normalize_tag(a) for a in artist_pool}:
        return f"artist not: {transient.artist}"
    return "transient query miss"


def _screen_post(post, *, source: str, subreddit: str | None,
                 lists: tagfilter.TagFilterLists, blocks: characters.CharacterBlockList,
                 artist_block: artists.ArtistBlockList, style_filter: bool,
                 transient: query.TagQuery, ratings_allowed: frozenset[str],
                 job_id: str | None, categorized_tags: bool) -> dict[str, Any] | None:
    """The pre-download chain (§6.1). Returns a skip-log row or None to keep."""
    post_ref = f"{source}:{post.post_id}"
    decision_102 = tagfilter.screen(post.tags, lists, source)
    if decision_102.dropped:
        return tagfilter.skip_log_entry(
            decision_102, source=source, post_ref=post_ref, stage="crawl", job_id=job_id)
    # Missing category metadata never disables a permanent exact-tag rule.
    character_pool = post.character_tags if categorized_tags else post.tags
    artist_pool = post.artist_tags if categorized_tags else post.tags
    decision_104 = characters.screen_characters(
        character_pool, None, source, subreddit, blocks=blocks, lists=lists)
    if decision_104.dropped:
        return characters.skip_log_entry(
            decision_104, source=source, post_ref=post_ref, stage="crawl", job_id=job_id)
    decision_103 = artists.screen_style(
        enabled=style_filter, site_artist_tags=artist_pool, artists=artist_block)
    if decision_103.dropped:
        return artists.skip_log_entry(
            decision_103, source=source, post_ref=post_ref, stage="crawl", job_id=job_id)
    reason = _transient_miss(post, transient, ratings_allowed, source, artist_pool)
    if reason is not None:
        return {"rule": "job", "reason": reason, "source": source,
                "post_ref": post_ref, "stage": "crawl", "job_id": job_id}
    return None


def _file_suffix(url: str) -> str:
    path = urllib.parse.urlsplit(url).path
    suffix = Path(path).suffix.lower()
    if 1 < len(suffix) <= 6 and suffix[1:].isalnum():
        return suffix
    return ".bin"


def run_crawl(payload: Mapping[str, Any], *,
              transport: Transport | None = None,
              data_root: Path | str | None = None,
              env: Mapping[str, str] | None = None,
              sources: Mapping[str, Mapping] | None = None,
              lists: tagfilter.TagFilterLists | None = None,
              blocks: characters.CharacterBlockList | None = None,
              artist_block: artists.ArtistBlockList | None = None,
              storage_cfg: Mapping[str, Any] | None = None,
              statvfs: Callable[[Path | str], Any] | None = None,
              on_skip: Callable[[Mapping[str, Any]], Any] | None = None,
              sleep: Callable[[float], None] = time.sleep,
              monotonic: Callable[[], float] = time.monotonic,
              today: Callable[[], date] = date.today) -> CrawlJobResult:
    """Run one crawl job and return its outcome. Never raises on dropped posts.

    ``payload`` is the §6.1 job shape (source, query/tags, max_items,
    ratings_allowed, dry_run, …). Permanent filters always run and cannot be
    loosened by the payload; credential material is read from
    ``$ROGUE_PLAY_DATA/secrets/<source>.json`` and never travels in the
    payload, the result, or the skip log.
    """
    if not isinstance(payload, Mapping):
        raise CrawlJobError("payload must be a mapping")
    for key in _PAYLOAD_BYPASS_KEYS:
        if payload.get(key):
            raise CrawlJobError(f"payload: {key!r} is not allowed")
    source = str(payload.get("source") or "").strip()
    if not source:
        raise CrawlJobError("payload: source is required")
    if sources is None:
        sources = config.load_sources()
    block = sources.get(source)
    if block is None:
        raise CrawlJobError(f"{source}: not an allowlisted source")
    adapter = adapter_for(source, sources)
    if not block.get("tags_before_download"):
        raise CrawlJobError(
            f"{source}: this slice only runs sources whose listings carry tags "
            "before download")
    interval = block.get("interval_s")
    if interval is None or isinstance(interval, bool) or float(interval) <= 0:
        raise CrawlJobError(f"{source}: sources.yaml needs a positive interval_s rate note")
    interval_s = float(interval)
    style_filter = bool(block.get("style_filter", False))

    subreddit = payload.get("subreddit")
    if lists is None:
        lists = tagfilter.load_lists()
    if blocks is None:
        blocks = characters.load_character_blocks(lists=lists)
    if artist_block is None:
        artist_block = artists.load_artist_block(lists=lists)
    ok, reason = characters.startable(sources, source, None, subreddit=subreddit,
                                      blocks=blocks, lists=lists)
    if not ok:
        raise CrawlJobError(reason)

    raw_query = payload.get("query")
    raw_tags = payload.get("tags")
    if raw_query is not None and raw_tags is not None:
        raise CrawlJobError("payload: send either 'query' or 'tags', not both")
    if payload.get("preset"):
        raise CrawlJobError(
            "payload: 'preset' resolution is not implemented in this slice; "
            "send the query mapping")
    if raw_tags is not None:
        transient = query.parse_legacy_tags(str(raw_tags), "tags")
    elif raw_query is not None:
        transient = query.TagQuery.from_mapping(raw_query, "query")
    else:
        transient = query.TagQuery((), (), ())
    effective = query.effective_query(
        transient, source=source, subreddit=subreddit, style_filter=style_filter,
        lists=lists, blocks=blocks, artist_block=artist_block)
    compiled = query.compile_query(effective, source=source, sources=sources, lists=lists)

    max_items = payload.get("max_items", DEFAULT_MAX_ITEMS)
    try:
        max_items = int(max_items)
    except (TypeError, ValueError):
        raise CrawlJobError(f"payload.max_items: must be an integer, got {max_items!r}") from None
    if not 1 <= max_items <= MAX_MAX_ITEMS:
        raise CrawlJobError(f"payload.max_items: must be between 1 and {MAX_MAX_ITEMS}")
    ratings_allowed = payload.get("ratings_allowed")
    if ratings_allowed is None:
        ratings = RATINGS
    else:
        if (not isinstance(ratings_allowed, (list, tuple))
                or not all(isinstance(r, str) for r in ratings_allowed)):
            raise CrawlJobError("payload.ratings_allowed: must be a list of rating letters")
        ratings = frozenset(r.lower() for r in ratings_allowed)
        if not ratings <= RATINGS:
            raise CrawlJobError(f"payload.ratings_allowed: unknown ratings {sorted(ratings - RATINGS)}")
        if not ratings:
            raise CrawlJobError("payload.ratings_allowed: cannot be empty")
    dry_run = bool(payload.get("dry_run", False))
    job_id = payload.get("job_id")
    job_id = str(job_id) if job_id else None
    temp_cap = payload.get("temp_byte_cap", DEFAULT_TEMP_BYTE_CAP)
    try:
        temp_cap = int(temp_cap)
    except (TypeError, ValueError):
        raise CrawlJobError(f"payload.temp_byte_cap: must be an integer, got {temp_cap!r}") from None
    if temp_cap <= 0:
        raise CrawlJobError("payload.temp_byte_cap: must be positive")
    mode = payload.get("mode", "all")
    if payload.get("url") or mode != "all":
        raise CrawlJobError(
            "payload: url and mode one/subset crawls are not implemented in this slice")

    auth = _load_auth(
        source, adapter, _resolve_data_root(data_root, env),
        bool(block.get("requires_credentials")))
    if transport is None:
        transport = UrllibTransport(USER_AGENT)

    roots = storage.resolve_roots(storage_cfg)
    target = storage.assert_within_root(
        roots["cold"] / ARCHIVE_SUBDIR / source / str(today()) / _job_slug(job_id),
        roots["cold"])
    host = str(block.get("host") or "")

    seen = accepted = skipped = 0
    bytes_written = 0
    site_count: int | None = None
    sample: list[dict[str, Any]] = []
    skips: list[dict[str, Any]] = []
    downloads: list[str] = []
    manifest_f = None
    skips_f = None
    last_request: dict[str, float] = {}

    def throttle(url: str) -> None:
        request_host = urllib.parse.urlsplit(url).hostname or ""
        now = monotonic()
        earliest = last_request.get(request_host, float("-inf")) + interval_s
        if now < earliest:
            sleep(earliest - now)
            now = earliest
        last_request[request_host] = now

    def emit_skip(entry: Mapping[str, Any]) -> None:
        nonlocal skipped
        skipped += 1
        skips.append(dict(entry))
        if skips_f is not None:
            skips_f.write(json.dumps(entry, sort_keys=True) + "\n")
            skips_f.flush()
        if on_skip is not None:
            on_skip(entry)

    with contextlib.ExitStack() as files:
        if not dry_run:
            target.mkdir(parents=True, exist_ok=True)
            manifest_f = files.enter_context(
                open(target / "manifest.jsonl", "a", encoding="utf-8"))
            skips_f = files.enter_context(
                open(target / "skips.jsonl", "a", encoding="utf-8"))

        page = 1
        while seen < max_items:
            url = adapter.listing_url(host, compiled.sent, page, auth)
            throttle(url)
            doc = transport.get_json(url, max_bytes=LISTING_BYTE_CAP)
            listing = adapter.parse_listing(doc, host)
            if page == 1:
                site_count = listing.site_count
            if not listing.posts:
                break
            for post in listing.posts:
                if seen >= max_items:
                    break
                seen += 1
                entry = _screen_post(
                    post, source=source, subreddit=subreddit, lists=lists, blocks=blocks,
                    artist_block=artist_block, style_filter=style_filter,
                    transient=transient, ratings_allowed=ratings, job_id=job_id,
                    categorized_tags=adapter.categorized_tags)
                if entry is not None:
                    emit_skip(entry)
                    continue
                if dry_run:
                    accepted += 1
                    if len(sample) < SAMPLE_SIZE:
                        sample.append({
                            "post_ref": f"{source}:{post.post_id}",
                            "page_url": post.page_url,
                            "rating": post.rating,
                            "score": post.score,
                            "tags": list(post.tags),
                        })
                    continue
                if not post.file_url:
                    emit_skip({"rule": "job", "reason": "no file url", "source": source,
                               "post_ref": f"{source}:{post.post_id}", "stage": "crawl",
                               "job_id": job_id})
                    continue
                final = target / f"{post.post_id}{_file_suffix(post.file_url)}"
                if final.exists():
                    emit_skip({"rule": "job", "reason": "already archived",
                               "source": source, "post_ref": f"{source}:{post.post_id}",
                               "stage": "crawl", "job_id": job_id})
                    continue
                # The guard is rechecked before every download; statvfs and the
                # quota walk already see bytes_written, so only the upcoming
                # temp allocation is reserved here.
                storage.guard("cold", temp_cap / storage.BYTES_PER_GB,
                              storage_cfg, statvfs=statvfs)
                throttle(post.file_url)
                tmp = target / ".tmp" / f"{post.post_id}.part"
                tmp.parent.mkdir(parents=True, exist_ok=True)
                try:
                    data = transport.get_bytes(post.file_url, max_bytes=temp_cap)
                except TransportError as exc:
                    tmp.unlink(missing_ok=True)
                    raise CrawlJobError(
                        f"{source}:{post.post_id}: download failed: {exc}") from exc
                tmp.write_bytes(data)
                digest = hashlib.sha256(data).hexdigest()
                os.replace(tmp, final)
                row = {
                    "post_ref": f"{source}:{post.post_id}",
                    "file": final.name,
                    "sha256": digest,
                    "bytes": len(data),
                    "rating": post.rating,
                    "score": post.score,
                    "page_url": post.page_url,
                    "file_url": post.file_url,
                    "tags": list(post.tags),
                }
                manifest_f.write(json.dumps(row, sort_keys=True) + "\n")
                manifest_f.flush()
                bytes_written += len(data)
                downloads.append(str(final))
                accepted += 1
            if len(listing.posts) < adapter.page_size:
                break
            page += 1

    return CrawlJobResult(
        job_id=job_id,
        source=source,
        dry_run=dry_run,
        content_tier=payload.get("content_tier"),
        sent=compiled.sent,
        sent_native_parts=compiled.sent_native_parts,
        client_side=tuple({
            "text": clause.text,
            "badge": clause.badge,
            "locked": clause.locked,
            "kind": clause.kind,
        } for clause in compiled.client_side),
        post_download_checks=compiled.post_download_checks,
        count_upper_bound_only=compiled.count_upper_bound_only,
        site_count=site_count,
        posts_seen=seen,
        accepted=accepted,
        skipped=skipped,
        bytes_written=bytes_written,
        sample=tuple(sample),
        skips=tuple(skips),
        downloads=tuple(downloads),
        target=None if dry_run else str(target),
    )
