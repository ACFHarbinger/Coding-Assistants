"""§6.1.1 transient tag query: parser, validation, effective union, and compiler.

Crawl and catalog search both import this module. Matching uses
:func:`tagfilter.normalize_tag` and exact whole-tag equality only.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml

from pipeline.src.enrich import artists, characters
from pipeline.src import CONFIG_DIR
from pipeline.src.enrich import tagfilter

PRESETS_SEED = CONFIG_DIR / "query_presets.seed.yaml"
DEFAULT_TAG_SLOTS = 32
DANBOORU_ADAPTER = "danbooru"

_BYPASS_KEYS = frozenset({
    "skip_filters",
    "bypass_filters",
    "relax_safety",
    "disable_tag_filter",
    "disable_character_block",
})
_METATAG = re.compile(r"^(rating|source|artist|score):(.+)$", re.IGNORECASE)


class QueryError(ValueError):
    """A query is malformed or breaks a §6.1.1 invariant."""


@dataclass(frozen=True)
class TagQuery:
    include: tuple[str, ...]
    include_or: tuple[tuple[str, ...], ...]
    exclude: tuple[str, ...]
    min_site_score: int | None = None
    rating: str | None = None
    source: str | None = None
    artist: str | None = None

    def to_mapping(self) -> dict:
        out: dict = {
            "include": list(self.include),
            "include_or": [list(group) for group in self.include_or],
            "exclude": list(self.exclude),
        }
        if self.min_site_score is not None:
            out["min_site_score"] = self.min_site_score
        if self.rating is not None:
            out["rating"] = self.rating
        if self.source is not None:
            out["source"] = self.source
        if self.artist is not None:
            out["artist"] = self.artist
        return out

    @staticmethod
    def from_mapping(doc: Mapping, where: str = "query") -> TagQuery:
        if not isinstance(doc, Mapping):
            raise QueryError(f"{where}: must be a mapping")
        for key in _BYPASS_KEYS:
            if doc.get(key):
                raise QueryError(f"{where}: {key!r} is not allowed")

        def norm_list(field: str) -> tuple[str, ...]:
            raw = doc.get(field)
            if raw is None:
                raw = []
            if not isinstance(raw, list):
                raise QueryError(f"{where}.{field}: must be a list")
            return tuple(_norm_required(t, f"{where}.{field}") for t in raw)

        include = norm_list("include")
        exclude = norm_list("exclude")
        raw_or = doc.get("include_or")
        if raw_or is None:
            raw_or = []
        if not isinstance(raw_or, list):
            raise QueryError(f"{where}.include_or: must be a list")
        include_or: list[tuple[str, ...]] = []
        for i, group in enumerate(raw_or):
            if not isinstance(group, list) or not group:
                raise QueryError(f"{where}.include_or[{i}]: must be a non-empty list")
            include_or.append(tuple(_norm_required(t, f"{where}.include_or[{i}]") for t in group))

        min_score = doc.get("min_site_score")
        if min_score is not None:
            try:
                min_score = int(min_score)
            except (TypeError, ValueError):
                raise QueryError(f"{where}.min_site_score: must be an integer") from None
            if min_score < 0:
                raise QueryError(f"{where}.min_site_score: must be >= 0")

        rating = doc.get("rating")
        source = doc.get("source")
        artist = doc.get("artist")
        for name, value in (("rating", rating), ("source", source), ("artist", artist)):
            if value is not None:
                if not str(value).strip():
                    raise QueryError(f"{where}.{name}: empty")
                value = tagfilter.normalize_tag(value)
            if name == "rating":
                rating = value
            elif name == "source":
                source = value
            else:
                artist = value

        return TagQuery(include, tuple(include_or), exclude, min_score, rating, source, artist)


def _norm_required(value: object, where: str) -> str:
    tag = tagfilter.normalize_tag(value)
    if not tag:
        raise QueryError(f"{where}: empty tag")
    return tag


def _legacy_tokens(text: str, where: str) -> Iterable[str | tuple[str, ...]]:
    """Keep each infix OR chain separate from the surrounding AND terms."""
    try:
        tokens = shlex.split(text)
    except ValueError as exc:
        raise QueryError(f"{where}: {exc}") from exc
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.upper() == "OR":
            raise QueryError(f"{where}: OR requires a positive tag on each side")
        group = [token]
        while index + 1 < len(tokens) and tokens[index + 1].upper() == "OR":
            index += 2
            if index >= len(tokens):
                raise QueryError(f"{where}: OR requires a positive tag on each side")
            group.append(tokens[index])
        if len(group) > 1:
            if any(t.upper() == "OR" or t.startswith(("-", "~")) or _METATAG.match(t)
                   for t in group):
                raise QueryError(f"{where}: OR operands must be positive tags")
            yield tuple(group)
        else:
            yield token
        index += 1


def parse_legacy_tags(text: str, where: str = "tags") -> TagQuery:
    """Parse a Danbooru-like tag string into a :class:`TagQuery`."""
    text = (text or "").strip()
    if not text:
        return TagQuery((), (), ())

    include: list[str] = []
    include_or: list[list[str]] = []
    exclude: list[str] = []
    or_group: list[str] | None = None
    rating = source = artist = None
    min_site_score = None

    def close_or() -> None:
        nonlocal or_group
        if or_group:
            include_or.append(or_group)
            or_group = None

    for token in _legacy_tokens(text, where):
        if isinstance(token, tuple):
            close_or()
            include_or.append([_norm_required(t, where) for t in token])
            continue
        meta = _METATAG.match(token)
        if meta:
            close_or()
            kind, value = meta.group(1).lower(), meta.group(2).strip()
            if kind == "rating":
                rating = tagfilter.normalize_tag(value)
            elif kind == "source":
                source = tagfilter.normalize_tag(value)
            elif kind == "artist":
                artist = tagfilter.normalize_tag(value)
            elif kind == "score" and value.startswith(">="):
                try:
                    min_site_score = int(value[2:].strip())
                except ValueError:
                    raise QueryError(f"{where}: invalid score metatag {token!r}") from None
            continue

        if token.startswith("-"):
            close_or()
            exclude.append(_norm_required(token[1:], where))
            continue

        if token.startswith("~"):
            tag = _norm_required(token[1:], where)
            if or_group is None:
                or_group = []
            or_group.append(tag)
            continue

        close_or()
        include.append(_norm_required(token, where))

    close_or()
    return TagQuery(
        tuple(include),
        tuple(tuple(g) for g in include_or),
        tuple(exclude),
        min_site_score,
        rating,
        source,
        artist,
    )


def validate_query(
    query: TagQuery,
    *,
    lists: tagfilter.TagFilterLists | None = None,
    source: str | None = None,
) -> None:
    """Reject hard-deny tags on include lists (they would always drop)."""
    if lists is None:
        lists = tagfilter.load_lists()
    deny = lists.hard_deny_for(source)
    for tag in query.include:
        if tag in deny:
            raise QueryError(
                f"include contains hard-deny tag {tag!r}; job queries cannot "
                "include §10.2 deny-list tags")
    for group in query.include_or:
        for tag in group:
            if tag in deny:
                raise QueryError(
                    f"include_or contains hard-deny tag {tag!r}; job queries cannot "
                    "include §10.2 deny-list tags")


@dataclass(frozen=True)
class LockedChip:
    tag: str
    badge: str  # age | style-artist | character | job
    locked: bool
    reason: str
    removable: bool


@dataclass(frozen=True)
class EffectiveQuery:
    transient: TagQuery
    locked_excludes: tuple[LockedChip, ...]
    locked_includes: tuple[LockedChip, ...]  # reserved; empty until product rules add rows
    effective_exclude_tags: frozenset[str]
    effective_include_tags: frozenset[str]


def _locked_permanent_excludes(
    *,
    lists: tagfilter.TagFilterLists,
    blocks: characters.CharacterBlockList | None,
    source: str,
    subreddit: str | None = None,
    style_filter: bool = False,
    artist_block: artists.ArtistBlockList | None = None,
) -> list[LockedChip]:
    chips: list[LockedChip] = []
    for tag in sorted(lists.hard_deny_for(source)):
        chips.append(LockedChip(tag, "age", True, f"§10.2 hard deny v{lists.version}", False))
    for tag in sorted(lists.review_tags):
        chips.append(LockedChip(
            tag, "age", True,
            f"§10.2 review only (never pushed as -tag) v{lists.version}", False))
    if blocks is None:
        blocks = characters.load_character_blocks(lists=lists)
    for entry in blocks.blocks:
        if entry.active and entry.covers(source, subreddit):
            chips.append(LockedChip(
                entry.tag, "character", True, entry.reason or "§10.4 block", False))
    if style_filter:
        if artist_block is None:
            artist_block = artists.load_artist_block(lists=lists)
        for entry in artist_block.booru_artists:
            if entry.active:
                chips.append(LockedChip(
                    entry.tag, "style-artist", True, entry.reason or "§10.3 artist", False))
    return chips


def effective_query(
    transient: TagQuery,
    *,
    source: str,
    subreddit: str | None = None,
    style_filter: bool = False,
    lists: tagfilter.TagFilterLists | None = None,
    blocks: characters.CharacterBlockList | None = None,
    artist_block: artists.ArtistBlockList | None = None,
) -> EffectiveQuery:
    """Union transient job tags with permanent locked excludes (§6.1.1)."""
    validate_query(transient, lists=lists, source=source)
    if lists is None:
        lists = tagfilter.load_lists()
    locked = _locked_permanent_excludes(
        lists=lists,
        blocks=blocks,
        source=source,
        subreddit=subreddit,
        style_filter=style_filter,
        artist_block=artist_block,
    )
    deny = lists.hard_deny_for(source)
    perm_tags = frozenset(
        c.tag for c in locked
        if c.tag in deny or c.badge in ("character", "style-artist"))
    job_exclude = set(transient.exclude)
    merged_exclude = perm_tags | job_exclude
    chips: list[LockedChip] = list(locked)
    for tag in sorted(job_exclude):
        if tag not in perm_tags:
            chips.append(LockedChip(tag, "job", False, "transient exclude", True))
        elif tag in perm_tags:
            pass  # permanent chip already shown; job duplicate is redundant
    return EffectiveQuery(
        transient=transient,
        locked_excludes=tuple(chips),
        locked_includes=(),
        effective_exclude_tags=frozenset(merged_exclude),
        effective_include_tags=frozenset(transient.include),
    )


@dataclass(frozen=True)
class ClientSideClause:
    text: str
    badge: str
    locked: bool
    kind: str  # include | include_or | exclude | metatag


@dataclass(frozen=True)
class CompiledQuery:
    source: str
    sent: str
    sent_native_parts: tuple[str, ...]
    client_side: tuple[ClientSideClause, ...]
    post_download_checks: tuple[str, ...]
    count_upper_bound_only: bool
    tag_slots: int


def _tag_slots_for(source: str, sources: Mapping[str, Mapping]) -> int:
    block = sources.get(source) or {}
    slots = block.get("tag_slots")
    if slots is None:
        adapter = block.get("adapter")
        if adapter == DANBOORU_ADAPTER:
            return 2
        return DEFAULT_TAG_SLOTS
    try:
        return int(slots)
    except (TypeError, ValueError):
        raise QueryError(f"sources.{source}.tag_slots: must be an integer") from None


@dataclass(frozen=True)
class _PackItem:
    native: str | None
    slots: int
    clause: ClientSideClause


def _danbooru_or_native(group: Sequence[str]) -> str:
    return " ".join("~" + tag.replace(" ", "_") for tag in group)


def _exclude_native(tag: str) -> str:
    return f"-{tag.replace(' ', '_')}"


def _include_native(tag: str) -> str:
    return tag.replace(" ", "_")


def compile_query(
    effective: EffectiveQuery,
    *,
    source: str,
    sources: Mapping[str, Mapping] | None = None,
    lists: tagfilter.TagFilterLists | None = None,
) -> CompiledQuery:
    """Build the sent string and client-side overflow for a source (§6.1.1)."""
    if lists is None:
        lists = tagfilter.load_lists()
    if sources is None:
        from pipeline.src import config

        sources = config.load_sources()

    slots = _tag_slots_for(source, sources)
    review = lists.review_tags
    adapter = (sources.get(source) or {}).get("adapter")
    transient = effective.transient

    pack_queue: list[_PackItem] = []

    for tag in transient.include:
        pack_queue.append(_PackItem(
            _include_native(tag), 1,
            ClientSideClause(tag, "job", False, "include")))
    for index, group in enumerate(transient.include_or):
        # Danbooru's ~ terms form one global OR set. Other groups must stay
        # client-side to preserve the conjunction of independent groups.
        native = _danbooru_or_native(group) if adapter == DANBOORU_ADAPTER and index == 0 else None
        pack_queue.append(_PackItem(
            native, len(group),
            ClientSideClause(" OR ".join(group), "job", False, "include_or")))
    for tag in sorted(effective.effective_exclude_tags):
        if tag in review:
            continue
        chip = next(c for c in effective.locked_excludes if c.tag == tag)
        pack_queue.append(_PackItem(
            _exclude_native(tag), 1,
            ClientSideClause(tag, chip.badge, chip.locked, "exclude")))
    if transient.source is not None:
        # The catalog's source is the crawl site, not a booru source-URL search.
        pack_queue.append(_PackItem(
            None, 0,
            ClientSideClause(f"source:{transient.source}", "job", False, "metatag")))
    if transient.artist is not None:
        native = _include_native(transient.artist) if adapter in {"danbooru", "gelbooru"} else None
        pack_queue.append(_PackItem(
            native, 1,
            ClientSideClause(f"artist:{transient.artist}", "job", False, "metatag")))
    if transient.rating is not None:
        pack_queue.append(_PackItem(
            f"rating:{transient.rating}", 1,
            ClientSideClause(f"rating:{transient.rating}", "job", False, "metatag")))
    if transient.min_site_score is not None:
        pack_queue.append(_PackItem(
            f"score:>={transient.min_site_score}", 1,
            ClientSideClause(f"score:>={transient.min_site_score}", "job", False, "metatag")))

    sent_parts: list[str] = []
    client_side: list[ClientSideClause] = []
    remaining = slots
    overflow = False

    for item in pack_queue:
        if item.native is not None and item.slots <= remaining:
            sent_parts.append(item.native)
            remaining -= item.slots
        else:
            client_side.append(item.clause)
            overflow = True

    post_download: list[str] = []
    if client_side:
        post_download.append("client-side overflow tags, OR groups and metadata predicates")
    if transient.include_or:
        post_download.append("OR groups partially or fully client-side when not sent")
    post_download.extend([
        "§10.2 hard deny and review tags on predicted WD tags",
        "§10.4 WD character tags and SigLIP fallback",
        "§10.3 artist tags and account ids when enabled for this source",
        "soft age signals on explicit images",
    ])

    return CompiledQuery(
        source=source,
        sent=" ".join(sent_parts),
        sent_native_parts=tuple(sent_parts),
        client_side=tuple(client_side),
        post_download_checks=tuple(post_download),
        count_upper_bound_only=overflow,
        tag_slots=slots,
    )


def matches_transient(
    post_tags: Iterable[object], query: TagQuery, *,
    source: str | None = None, artist: str | Iterable[object] | None = None,
) -> bool:
    """Match exact tags and site/artist metadata; absent required metadata fails."""
    if query.source is not None and tagfilter.normalize_tag(source) != query.source:
        return False
    if query.artist is not None:
        artist_tags = [artist] if isinstance(artist, str) else (() if artist is None else artist)
        if query.artist not in {tagfilter.normalize_tag(a) for a in artist_tags}:
            return False
    tags = {tagfilter.normalize_tag(t) for t in post_tags}
    tags.discard("")
    for tag in query.exclude:
        if tag in tags:
            return False
    for tag in query.include:
        if tag not in tags:
            return False
    for group in query.include_or:
        if not any(alt in tags for alt in group):
            return False
    return True


@dataclass(frozen=True)
class DropRecord:
    rule: str
    tag: str
    observed: bool


def drop_record(rule: str, tag: str, *, observed: bool = True) -> DropRecord:
    """One attributed drop for job/search stats (§6.1.1)."""
    return DropRecord(rule=rule, tag=tagfilter.normalize_tag(tag), observed=observed)


def presets_dir(hot_root: Path | str) -> Path:
    return Path(hot_root).expanduser() / "ingest" / "presets"


def _load_presets_file(path: Path) -> dict[str, TagQuery]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, Mapping) or not isinstance(doc.get("presets"), Mapping):
        raise QueryError(f"{path}: needs a 'presets' mapping")
    out: dict[str, TagQuery] = {}
    for name, body in doc["presets"].items():
        out[str(name)] = TagQuery.from_mapping(body, f"{path}:presets.{name}")
    return out


def load_example_presets() -> dict[str, TagQuery]:
    return _load_presets_file(PRESETS_SEED)


def ensure_example_presets(hot_root: Path | str) -> Path:
    """Copy seed presets into the data root when the folder is missing."""
    root = presets_dir(hot_root)
    root.mkdir(parents=True, exist_ok=True)
    for name, query in load_example_presets().items():
        dest = root / f"{name.replace('/', '_')}.yaml"
        if dest.exists():
            continue
        body = {"version": 1, "query": query.to_mapping()}
        dest.write_text(yaml.safe_dump(body, sort_keys=False), encoding="utf-8")
    return root


def read_preset(name: str, hot_root: Path | str) -> TagQuery:
    root = presets_dir(hot_root)
    path = root / f"{name.replace('/', '_')}.yaml"
    if not path.is_file():
        raise QueryError(f"preset {name!r} not found under {root}")
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, Mapping) or not isinstance(doc.get("query"), Mapping):
        raise QueryError(f"{path}: needs a 'query' mapping")
    query = TagQuery.from_mapping(doc["query"], str(path))
    validate_query(query)
    return query


def write_preset(name: str, query: TagQuery, hot_root: Path | str) -> Path:
    validate_query(query)
    root = presets_dir(hot_root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{name.replace('/', '_')}.yaml"
    doc = {"version": 1, "name": name, "query": query.to_mapping()}
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return path