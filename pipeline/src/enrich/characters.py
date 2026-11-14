"""§10.4 per-character block list.

Separate from the §10.2 age filter: a source that mixes adult and
minor-coded characters in one franchise can still be crawled when the
minor-coded characters are blocked and the adult ones keep flowing through
§10.2. Matching is the same exact whole-tag equality after
:func:`tagfilter.normalize_tag` — never a substring or word scan.

Layers (§10.4 "Matching"):

1. Booru-provided character tags, screened before download.
2. WD tagger character predictions above a confidence threshold (list
   default, optional per-entry override).
3. SigLIP similarity for untagged posts — **not implemented**: open owner
   decision §13 item 3 (auto-delete vs review-queue vs defer).

Only ``state: active`` entries fire; seeded rows stay ``needs_review``
until the owner accepts them. A block is a delete and the skip log keeps
reason and source only, same as §10.2. A review rule never drops: it
routes the post to ``needs_adult_review``, and a §10.2 hard-deny tag on
the same post still wins (:func:`screen_characters` runs ``tagfilter``
first). Entries whose tag is §10.2-allowlisted (``1girl``, …) are
rejected at load: an allowlisted count tag can never block.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

from pipeline.src import CONFIG_DIR
from pipeline.src import config
from pipeline.src.enrich import tagfilter

DEFAULT_PATH = CONFIG_DIR / "character_block.yaml"
STATES = ("needs_review", "active")
LAYER_SITE = 1
LAYER_WD = 2

_BLOCK_KEYS = {"tag", "state", "reason", "scopes", "aliases", "wd_threshold"}
_RULE_KEYS = {"tag", "state", "reason"}
_SCOPE_KEYS = {"source", "subreddit"}
_REQUIRES_KEYS = {"source", "subreddit", "tags"}


class CharacterBlockError(ValueError):
    """The character list is malformed or breaks a §10.4 invariant."""


def _norm_tag(value: object, where: str) -> str:
    if value is None:
        raise CharacterBlockError(f"{where}: value is required")
    tag = tagfilter.normalize_tag(value)
    if not tag:
        raise CharacterBlockError(f"{where}: empty tag")
    return tag


def _reject_allowlisted(tag: str, allowlist: frozenset[str], where: str) -> None:
    if tag in allowlist:
        raise CharacterBlockError(
            f"{where}: {tag!r} is §10.2-allowlisted; an allowlisted count tag "
            "can never be a character entry")


def _check_state(raw: Mapping, where: str) -> str:
    state = raw.get("state")
    if state not in STATES:
        raise CharacterBlockError(f"{where}: state must be one of {STATES}, got {state!r}")
    return str(state)


def _check_threshold(value: object, where: str) -> float:
    try:
        threshold = float(value)
    except (TypeError, ValueError):
        raise CharacterBlockError(f"{where}: wd_threshold must be a number") from None
    if not 0.0 < threshold <= 1.0:
        raise CharacterBlockError(f"{where}: wd_threshold must be in (0, 1]")
    return threshold


@dataclass(frozen=True)
class Scope:
    """One source (and optionally one subreddit) an entry is limited to."""

    source: str
    subreddit: str | None = None

    def matches(self, source: str, subreddit: str | None) -> bool:
        if self.source != tagfilter.normalize_tag(source):
            return False
        if self.subreddit is None:
            return True
        return subreddit is not None and self.subreddit == tagfilter.normalize_tag(subreddit)


@dataclass(frozen=True)
class BlockEntry:
    tag: str
    state: str
    reason: str
    scopes: tuple[Scope, ...]
    aliases: frozenset[str]
    wd_threshold: float | None

    @property
    def active(self) -> bool:
        return self.state == "active"

    def covers(self, source: str, subreddit: str | None) -> bool:
        return not self.scopes or any(s.matches(source, subreddit) for s in self.scopes)

    def matches_tag(self, tag: str) -> bool:
        return tag == self.tag or tag in self.aliases


@dataclass(frozen=True)
class ReviewRule:
    tag: str
    state: str
    reason: str

    @property
    def active(self) -> bool:
        return self.state == "active"


@dataclass(frozen=True)
class RequiresActive:
    """A source or subreddit that refuses to crawl until its entries are active."""

    source: str
    subreddit: str | None
    tags: tuple[str, ...]

    def matches(self, source: str, subreddit: str | None) -> bool:
        if self.source != tagfilter.normalize_tag(source):
            return False
        if self.subreddit is None:
            return True
        if subreddit is None:
            return True  # subreddit unknown: gate rather than start unguarded
        return self.subreddit == tagfilter.normalize_tag(subreddit)


@dataclass(frozen=True)
class CharacterBlockList:
    version: str
    default_wd_threshold: float
    blocks: tuple[BlockEntry, ...]
    review_rules: tuple[ReviewRule, ...]
    requires_active: tuple[RequiresActive, ...]

    def entry_for(self, tag: str) -> BlockEntry | None:
        for entry in self.blocks:
            if entry.matches_tag(tag):
                return entry
        return None


def _parse_block(raw: object, where: str, allowlist: frozenset[str]) -> BlockEntry:
    if not isinstance(raw, Mapping):
        raise CharacterBlockError(f"{where}: entry must be a mapping")
    unknown = set(raw) - _BLOCK_KEYS
    if unknown:
        raise CharacterBlockError(f"{where}: unknown keys {sorted(unknown)}")
    tag = _norm_tag(raw.get("tag"), f"{where}.tag")
    _reject_allowlisted(tag, allowlist, where)
    scopes = []
    for i, scope in enumerate(raw.get("scopes") or ()):
        swhere = f"{where}.scopes[{i}]"
        if not isinstance(scope, Mapping):
            raise CharacterBlockError(f"{swhere}: scope must be a mapping")
        unknown = set(scope) - _SCOPE_KEYS
        if unknown:
            raise CharacterBlockError(f"{swhere}: unknown keys {sorted(unknown)}")
        source = _norm_tag(scope.get("source"), f"{swhere}.source")
        subreddit = scope.get("subreddit")
        subreddit = _norm_tag(subreddit, f"{swhere}.subreddit") if subreddit else None
        scopes.append(Scope(source, subreddit))
    aliases = frozenset(_norm_tag(a, f"{where}.aliases") for a in raw.get("aliases") or ())
    for alias in aliases:
        _reject_allowlisted(alias, allowlist, where)
    threshold = raw.get("wd_threshold")
    return BlockEntry(
        tag=tag,
        state=_check_state(raw, where),
        reason=str(raw.get("reason") or ""),
        scopes=tuple(scopes),
        aliases=aliases,
        wd_threshold=_check_threshold(threshold, where) if threshold is not None else None,
    )


def _parse_rule(raw: object, where: str, allowlist: frozenset[str]) -> ReviewRule:
    if not isinstance(raw, Mapping):
        raise CharacterBlockError(f"{where}: entry must be a mapping")
    unknown = set(raw) - _RULE_KEYS
    if unknown:
        raise CharacterBlockError(f"{where}: unknown keys {sorted(unknown)}")
    tag = _norm_tag(raw.get("tag"), f"{where}.tag")
    _reject_allowlisted(tag, allowlist, where)
    return ReviewRule(tag=tag, state=_check_state(raw, where), reason=str(raw.get("reason") or ""))


def _parse_requires(raw: object, where: str) -> RequiresActive:
    if not isinstance(raw, Mapping):
        raise CharacterBlockError(f"{where}: entry must be a mapping")
    unknown = set(raw) - _REQUIRES_KEYS
    if unknown:
        raise CharacterBlockError(f"{where}: unknown keys {sorted(unknown)}")
    source = _norm_tag(raw.get("source"), f"{where}.source")
    subreddit = raw.get("subreddit")
    subreddit = _norm_tag(subreddit, f"{where}.subreddit") if subreddit else None
    tags = raw.get("tags")
    if not isinstance(tags, list) or not tags:
        raise CharacterBlockError(f"{where}: tags must be a non-empty list")
    return RequiresActive(source, subreddit, tuple(_norm_tag(t, f"{where}.tags") for t in tags))


def blocks_from_mapping(doc: Mapping, lists: tagfilter.TagFilterLists,
                        where: str = "character_block") -> CharacterBlockList:
    if not isinstance(doc, Mapping):
        raise CharacterBlockError(f"{where}: top level must be a mapping")
    version = doc.get("version")
    if version in (None, ""):
        raise CharacterBlockError(f"{where}: version is required")
    allowlist = lists.allowlist
    default_threshold = _check_threshold(doc.get("default_wd_threshold", 0.5),
                                         f"{where}.default_wd_threshold")
    blocks = tuple(_parse_block(b, f"{where}.blocks[{i}]", allowlist)
                   for i, b in enumerate(doc.get("blocks") or ()))
    rules = tuple(_parse_rule(r, f"{where}.review_rules[{i}]", allowlist)
                  for i, r in enumerate(doc.get("review_rules") or ()))
    requires = tuple(_parse_requires(r, f"{where}.requires_active[{i}]")
                     for i, r in enumerate(doc.get("requires_active") or ()))

    owner: dict[str, str] = {}
    for entry in blocks:
        for form in (entry.tag, *entry.aliases):
            if form in owner:
                raise CharacterBlockError(
                    f"{where}: tag {form!r} appears in both {owner[form]!r} and "
                    f"{entry.tag!r}")
            owner[form] = entry.tag
    for rule in rules:
        if rule.tag in owner:
            raise CharacterBlockError(
                f"{where}: review rule {rule.tag!r} collides with block "
                f"{owner[rule.tag]!r}; a tag is one or the other")
    for row in requires:
        for tag in row.tags:
            if tag not in owner:
                raise CharacterBlockError(
                    f"{where}: requires_active references {tag!r}, which is not a "
                    "block entry or alias")
    return CharacterBlockList(str(version), default_threshold, blocks, rules, requires)


def load_character_blocks(path: Path | str = DEFAULT_PATH,
                          lists: tagfilter.TagFilterLists | None = None) -> CharacterBlockList:
    path = Path(path)
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if lists is None:
        lists = tagfilter.load_lists()
    return blocks_from_mapping(doc, lists, str(path))


@dataclass(frozen=True)
class BlockHit:
    tag: str                # matched tag as it appeared on the post (normalised)
    entry: str              # canonical tag of the entry that fired
    layer: int              # LAYER_SITE or LAYER_WD
    confidence: float | None
    reason: str


@dataclass(frozen=True)
class CharacterDecision:
    """Outcome of screening one post's tags. Hard deny and block hits drop."""

    hard_deny_hits: tuple[str, ...]     # §10.2, via tagfilter (run first)
    block_hits: tuple[BlockHit, ...]    # §10.4 layers 1 and 2
    review_hits: tuple[str, ...]        # §10.2 review tags + §10.4 review rules
    list_version: str                   # character_block.yaml version
    tag_list_version: str               # tag_filter.yaml version

    @property
    def dropped(self) -> bool:
        return bool(self.hard_deny_hits or self.block_hits)

    @property
    def needs_adult_review(self) -> bool:
        return not self.dropped and bool(self.review_hits)

    @property
    def passed(self) -> bool:
        return not self.dropped


def screen_characters(site_character_tags: Iterable[object],
                      wd_character_tags: Mapping[object, object] | None,
                      source: str,
                      subreddit: str | None = None,
                      *,
                      blocks: CharacterBlockList | None = None,
                      lists: tagfilter.TagFilterLists | None = None) -> CharacterDecision:
    """Screen a post's tags through §10.2 first, then §10.4 layers 1 and 2.

    ``site_character_tags`` are the booru-provided character tags (layer 1);
    ``wd_character_tags`` maps predicted character tags to confidence (layer 2,
    thresholded per entry or by the list default). ``tagfilter.screen`` runs
    first so a hard-deny tag such as ``loli`` drops even when a review rule or
    a non-firing entry also matches. Review rules route to
    ``needs_adult_review``; they never drop, and an inactive entry does not
    fire at all.
    """
    if lists is None:
        lists = tagfilter.load_lists()
    if blocks is None:
        blocks = load_character_blocks(lists=lists)

    site = {tagfilter.normalize_tag(t) for t in site_character_tags}
    site.discard("")
    wd: dict[str, float] = {}
    for tag, confidence in (wd_character_tags or {}).items():
        normalised = tagfilter.normalize_tag(tag)
        if not normalised:
            continue
        try:
            wd[normalised] = float(confidence)
        except (TypeError, ValueError):
            raise CharacterBlockError(
                f"wd_character_tags[{tag!r}]: confidence must be a number") from None

    decision_102 = tagfilter.screen(site | set(wd), lists, source)

    block_hits: list[BlockHit] = []
    for tag in sorted(site):
        entry = blocks.entry_for(tag)
        if entry is not None and entry.active and entry.covers(source, subreddit):
            block_hits.append(BlockHit(tag, entry.tag, LAYER_SITE, None, entry.reason))
    for tag, confidence in sorted(wd.items()):
        entry = blocks.entry_for(tag)
        if entry is None or not entry.active or not entry.covers(source, subreddit):
            continue
        threshold = (entry.wd_threshold if entry.wd_threshold is not None
                     else blocks.default_wd_threshold)
        if confidence >= threshold:
            block_hits.append(BlockHit(tag, entry.tag, LAYER_WD, confidence, entry.reason))

    review_hits = set(decision_102.review_hits)
    for rule in blocks.review_rules:
        if not rule.active:
            continue
        if rule.tag in site or (rule.tag in wd
                                and wd[rule.tag] >= blocks.default_wd_threshold):
            review_hits.add(rule.tag)

    return CharacterDecision(
        hard_deny_hits=decision_102.hard_hits,
        block_hits=tuple(block_hits),
        review_hits=tuple(sorted(review_hits)),
        list_version=blocks.version,
        tag_list_version=decision_102.list_version,
    )


def screen_siglip(*args: object, **kwargs: object) -> CharacterDecision:
    """§10.4 layer 3 (SigLIP similarity) — deliberately not implemented.

    Blocked on the open owner decision §13 item 3: auto-delete on similarity,
    route hits to the review queue, or defer the layer until an untagged
    source is in use. Layers 1 and 2 above stay as written either way.
    """
    raise NotImplementedError(
        "§10.4 layer 3 (SigLIP) is blocked on owner decision §13 item 3: "
        "auto-delete vs review-queue vs defer")


def _candidate_subreddits(sources: Mapping[str, Mapping], source: str,
                          category: str | None, subreddit: str | None) -> list[str | None]:
    if subreddit is not None:
        return [subreddit]
    block = sources.get(source)
    categories = block.get("categories") if block else None
    if isinstance(categories, Mapping) and category in categories:
        names = categories[category]
        if names:
            return [str(n) for n in names]
    return [None]


def startable(sources: Mapping[str, Mapping], source: str, category: str | None = None,
              *, subreddit: str | None = None, blocks: CharacterBlockList | None = None,
              lists: tagfilter.TagFilterLists | None = None) -> tuple[bool, str]:
    """Whether a crawl of ``source`` may start, with the reason when it may not.

    ``config.startable`` first (allowlist, paid tier, category); then every
    §10.4 ``requires_active`` row relevant to this crawl must have all its
    entries ``state: active``, or the crawl refuses with the pending tags.
    Relevance is the crawl's subreddit when given, else the category's
    subreddit list, else every row for the source (unknown target: gate).
    """
    ok, reason = config.startable(sources, source, category)
    if not ok:
        return False, reason
    if blocks is None:
        blocks = load_character_blocks(lists=lists)
    pending: set[str] = set()
    for candidate in _candidate_subreddits(sources, source, category, subreddit):
        for row in blocks.requires_active:
            if not row.matches(source, candidate):
                continue
            for tag in row.tags:
                entry = blocks.entry_for(tag)
                if entry is None or not entry.active:
                    pending.add(tag)
    if pending:
        return False, (f"{source}: character block entries not active: "
                       f"{', '.join(sorted(pending))}; the owner must review the "
                       "§10.4 seed before this crawl can start")
    return True, "ok"


def skip_log_entry(decision: CharacterDecision, *, source: str, post_ref: str, stage: str,
                   job_id: str | None = None) -> dict:
    """The only record kept for a §10.4 drop: reason and source, no pixels.

    Same shape as :func:`tagfilter.skip_log_entry`. Hard-deny hits (§10.2)
    log as ``rule: "age"``; character-block hits log as
    ``rule: "character_block"``. No thumbnail, no pixel hash and no path
    field exist on purpose (§7.1).
    """
    if not decision.dropped:
        raise ValueError("skip log entries are for dropped items only")
    if decision.hard_deny_hits:
        rule, tags = "age", list(decision.hard_deny_hits)
    else:
        rule = "character_block"
        tags = sorted({hit.entry for hit in decision.block_hits})
    return {
        "rule": rule,
        "tags": tags,
        "list_version": decision.list_version,
        "source": source,
        "post_ref": post_ref,
        "stage": stage,
        "job_id": job_id,
    }
