"""§10.3 artist exclusion filter.

Separate from §10.2. When ``style_filter`` is off for a source or job, every
function here is a no-op; §10.2 still runs elsewhere. The filter matches
exact booru artist tags and platform account ids after the same
normalisation as §10.2. Nothing probabilistic exists here (owner decision
2026-11-14); the loader refuses any key beyond the four it knows.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

from pipeline.src.enrich import metrics
from pipeline.src import CONFIG_DIR
from pipeline.src.enrich import tagfilter

DEFAULT_PATH = CONFIG_DIR / "artist_block.yaml"
STATES = ("needs_review", "active")
ACCOUNT_SITES = frozenset({"danbooru", "gelbooru", "pixiv", "deviantart", "reddit"})

_BOORU_KEYS = {"tag", "state", "reason"}
_ACCOUNT_KEYS = {"site", "id", "state", "reason"}
_TOP_KEYS = {"version", "pass_rate", "booru_artists", "accounts"}


class ArtistBlockError(ValueError):
    """The artist list is malformed or breaks a §10.3 invariant."""


def _norm_tag(value: object, where: str) -> str:
    if value is None:
        raise ArtistBlockError(f"{where}: value is required")
    tag = tagfilter.normalize_tag(value)
    if not tag:
        raise ArtistBlockError(f"{where}: empty value")
    return tag


def _reject_allowlisted(tag: str, allowlist: frozenset[str], where: str) -> None:
    if tag in allowlist:
        raise ArtistBlockError(
            f"{where}: {tag!r} is §10.2-allowlisted; count/gender tags cannot "
            "be artist-block entries")


def _check_state(raw: Mapping, where: str) -> str:
    state = raw.get("state", "active")
    if state not in STATES:
        raise ArtistBlockError(f"{where}: state must be one of {STATES}, got {state!r}")
    return str(state)


@dataclass(frozen=True)
class BooruArtist:
    tag: str
    state: str
    reason: str

    @property
    def active(self) -> bool:
        return self.state == "active"


@dataclass(frozen=True)
class AccountBlock:
    site: str
    account_id: str
    state: str
    reason: str

    @property
    def active(self) -> bool:
        return self.state == "active"


@dataclass(frozen=True)
class ArtistBlockList:
    version: str
    pass_rate: metrics.PassRateThresholds
    booru_artists: tuple[BooruArtist, ...]
    accounts: tuple[AccountBlock, ...]

    def booru_entry_for(self, tag: str) -> BooruArtist | None:
        for entry in self.booru_artists:
            if entry.tag == tag:
                return entry
        return None

    def account_entry_for(self, site: str, account_id: str) -> AccountBlock | None:
        site_norm = tagfilter.normalize_tag(site)
        id_norm = tagfilter.normalize_tag(account_id)
        for entry in self.accounts:
            if entry.site == site_norm and entry.account_id == id_norm:
                return entry
        return None


def _parse_booru(raw: object, where: str, allowlist: frozenset[str]) -> BooruArtist:
    if not isinstance(raw, Mapping):
        raise ArtistBlockError(f"{where}: entry must be a mapping")
    unknown = set(raw) - _BOORU_KEYS
    if unknown:
        raise ArtistBlockError(f"{where}: unknown keys {sorted(unknown)}")
    tag = _norm_tag(raw.get("tag"), f"{where}.tag")
    _reject_allowlisted(tag, allowlist, where)
    return BooruArtist(
        tag=tag,
        state=_check_state(raw, where),
        reason=str(raw.get("reason") or ""),
    )


def _parse_account(raw: object, where: str, allowlist: frozenset[str]) -> AccountBlock:
    if not isinstance(raw, Mapping):
        raise ArtistBlockError(f"{where}: entry must be a mapping")
    unknown = set(raw) - _ACCOUNT_KEYS
    if unknown:
        raise ArtistBlockError(f"{where}: unknown keys {sorted(unknown)}")
    site = _norm_tag(raw.get("site"), f"{where}.site")
    if site not in ACCOUNT_SITES:
        raise ArtistBlockError(
            f"{where}.site: must be one of {sorted(ACCOUNT_SITES)}, got {site!r}")
    account_id = _norm_tag(raw.get("id"), f"{where}.id")
    _reject_allowlisted(account_id, allowlist, where)
    return AccountBlock(
        site=site,
        account_id=account_id,
        state=_check_state(raw, where),
        reason=str(raw.get("reason") or ""),
    )


def artists_from_mapping(doc: Mapping, lists: tagfilter.TagFilterLists,
                         where: str = "artist_block") -> ArtistBlockList:
    if not isinstance(doc, Mapping):
        raise ArtistBlockError(f"{where}: top level must be a mapping")
    version = doc.get("version")
    if version in (None, ""):
        raise ArtistBlockError(f"{where}: version is required")
    unknown = set(doc) - _TOP_KEYS
    if unknown:
        raise ArtistBlockError(f"{where}: unknown keys {sorted(unknown)}; §10.3 is an exact "
                               "artist list and takes no other settings")
    allowlist = lists.allowlist
    pass_rate = metrics.thresholds_from_mapping(doc.get("pass_rate") or {},
                                                f"{where}.pass_rate")
    booru = tuple(_parse_booru(b, f"{where}.booru_artists[{i}]", allowlist)
                  for i, b in enumerate(doc.get("booru_artists") or ()))
    accounts = tuple(_parse_account(a, f"{where}.accounts[{i}]", allowlist)
                     for i, a in enumerate(doc.get("accounts") or ()))

    seen_tags: dict[str, str] = {}
    for entry in booru:
        if entry.tag in seen_tags:
            raise ArtistBlockError(
                f"{where}: duplicate booru artist tag {entry.tag!r}")
        seen_tags[entry.tag] = entry.tag
    seen_accounts: set[tuple[str, str]] = set()
    for entry in accounts:
        key = (entry.site, entry.account_id)
        if key in seen_accounts:
            raise ArtistBlockError(
                f"{where}: duplicate account {entry.site}/{entry.account_id!r}")
        seen_accounts.add(key)

    return ArtistBlockList(str(version), pass_rate, booru, accounts)


def load_artist_block(path: Path | str = DEFAULT_PATH,
                      lists: tagfilter.TagFilterLists | None = None) -> ArtistBlockList:
    path = Path(path)
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if lists is None:
        lists = tagfilter.load_lists()
    return artists_from_mapping(doc, lists, str(path))


@dataclass(frozen=True)
class ArtistHit:
    layer: int  # always 1: booru tag or account id
    match: str
    reason: str


@dataclass(frozen=True)
class StyleDecision:
    """Outcome of §10.3 when the filter is enabled for this job."""

    enabled: bool
    dropped: bool
    artist_hits: tuple[ArtistHit, ...]
    list_version: str

    @property
    def passed(self) -> bool:
        return not self.dropped


def screen_style(*,
                 enabled: bool,
                 site_artist_tags: Iterable[object] = (),
                 account_site: str | None = None,
                 account_id: str | None = None,
                 artists: ArtistBlockList | None = None) -> StyleDecision:
    """Exact artist tag and account id match. No-op when ``enabled`` is false."""
    if artists is None:
        artists = load_artist_block()
    if not enabled:
        return StyleDecision(False, False, (), artists.version)

    site = {tagfilter.normalize_tag(t) for t in site_artist_tags}
    site.discard("")

    hits: list[ArtistHit] = []
    for tag in sorted(site):
        entry = artists.booru_entry_for(tag)
        if entry is not None and entry.active:
            hits.append(ArtistHit(1, tag, entry.reason))

    if account_site and account_id:
        entry = artists.account_entry_for(account_site, account_id)
        if entry is not None and entry.active:
            key = f"{entry.site}/{entry.account_id}"
            hits.append(ArtistHit(1, key, entry.reason))

    return StyleDecision(True, bool(hits), tuple(hits), artists.version)


def skip_log_entry(decision: StyleDecision, *, source: str, post_ref: str, stage: str,
                   job_id: str | None = None) -> dict:
    """Skip log for a §10.3 drop: reason and source only, no pixels."""
    if not decision.dropped:
        raise ValueError("skip log entries are for dropped items only")
    return {
        "rule": "style_artist",
        "artists": [hit.match for hit in decision.artist_hits],
        "list_version": decision.list_version,
        "source": source,
        "post_ref": post_ref,
        "stage": stage,
        "job_id": job_id,
    }