"""Enrichment job pipeline (§6.3, §7.1): tagger, filters, caption, scores, catalog.

Each still goes through:

1. Content hash (SHA-256) and idempotency check (already-enriched hashes skip
   backend calls and never duplicate catalog rows).
2. WD-style tagger predicting tags with ``category`` and ``confidence``
   (plus optional soft ``age_signal`` predictions).
3. §10.2 exact-tag screening (:func:`tagfilter.screen`): a hard-deny hit
   immediately deletes the blob and writes a reason-and-source-only skip log.
4. §10.4 character-block screening (:func:`characters.screen_characters`, layers
   1 and 2): a block hit deletes the blob and writes the skip log.
5. English-only captioner (count tags such as ``1girl`` are preserved).
6. Dual aesthetic scorers (``Waifu Scorer V3`` and ``Aesthetic Predictor V2.5``;
   stored separately, never mixed).
7. ``content_tier`` hint (from ``site_rating`` + WD rating tags, never count
   tags), explicit-only soft ``age_signal``, and ``review_state`` routing
   (``needs_adult_review`` for review rules or explicit soft age signals).
8. Persistence via :class:`catalog.db.Catalog` when present, else an injectable
   callback.

Real backends are named by ``pipeline/configs/pipeline.lock.json`` entry keys
and raise :exc:`BackendWeightsError` when model weights are absent.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from pipeline.src import PIPELINE_LOCK
from pipeline.src.enrich import characters
from pipeline.src import config
from pipeline.src.catalog import db
from pipeline.src.datasets.import_folder import probe_image, sha256_bytes
from pipeline.src.enrich import tagfilter
from pipeline.src.storage import tiers as storage_tiers

LOCK_TAGGER_KEY = "wd-eva02-large-tagger-v3"
LOCK_JOYCAPTION_KEY = "JoyCaption Beta One"
LOCK_FLORENCE_KEY = "Florence-2-large"
LOCK_WAIFU_SCORER_KEY = "Waifu Scorer V3"
LOCK_AESTHETIC_V25_KEY = "Aesthetic Predictor V2.5"

_RATING_TIER_MAP = {
    "g": "T0",
    "general": "T0",
    "safe": "T0",
    "s": "T1",
    "sensitive": "T1",
    "q": "T1",
    "questionable": "T1",
    "e": "T2",
    "explicit": "T2",
}
_TIER_RANK = {"T0": 0, "T1": 1, "T2": 2}
_DEFAULT_AGE_SIGNAL_THRESHOLD = 0.5


class EnrichError(RuntimeError):
    """Base error for enrichment validation, backend, or persistence failures."""


class BackendWeightsError(EnrichError, FileNotFoundError):
    """Raised when a locked model backend's weights are absent on disk."""


@dataclass(frozen=True)
class TagPrediction:
    """One predicted tag with category and confidence."""

    tag: str
    category: str = "general"
    confidence: float = 1.0


@dataclass(frozen=True)
class CaptionResult:
    """Natural-language caption output."""

    text: str
    origin: str = "JoyCaption"
    language: str = "en"


@runtime_checkable
class Tagger(Protocol):
    """Predicts tags (and optional soft age signals) for an image."""

    model_key: str

    def tag(
        self, image_path: Path, *, source_site: str | None = None
    ) -> Sequence[TagPrediction | Mapping[str, Any]]: ...


@runtime_checkable
class Captioner(Protocol):
    """Generates an English-only caption for an image."""

    model_key: str

    def caption(
        self, image_path: Path, *, tags: Sequence[TagPrediction] = ()
    ) -> CaptionResult | str | Mapping[str, Any]: ...


@runtime_checkable
class Scorer(Protocol):
    """Computes one scalar aesthetic score for an image."""

    model_key: str

    def score(self, image_path: Path) -> float: ...


class _LockedBackendBase:
    """Validates a ``pipeline.lock.json`` entry and refuses when weights are absent."""

    model_key: str

    def __init__(
        self,
        *,
        weights_path: Path | str | None = None,
        lock_path: Path | str = PIPELINE_LOCK,
    ) -> None:
        self.lock_path = Path(lock_path)
        self.weights_path = Path(weights_path) if weights_path is not None else None
        lock = config.load_pipeline_lock(self.lock_path)
        entries = lock.get("entries") or {}
        if self.model_key not in entries:
            raise EnrichError(
                f"model key {self.model_key!r} is not pinned in {self.lock_path}"
            )
        self.lock_entry = dict(entries[self.model_key])

    def ensure_weights(self) -> Path:
        source = self.lock_entry.get("source", "<unknown>")
        version = self.lock_entry.get("version", "<unknown>")
        if self.weights_path is None or not self.weights_path.exists():
            raise BackendWeightsError(
                f"weights absent for pipeline.lock.json key {self.model_key!r} "
                f"(version={version}, source={source}); download weights before running enrich"
            )
        if self.lock_entry.get("sha256_pending") is True or self.lock_entry.get("sha256") is None:
            raise BackendWeightsError(
                f"weights for pipeline.lock.json key {self.model_key!r} are still marked "
                "sha256_pending in the lock; owner must pin sha256 and provide runtime inference"
            )
        raise BackendWeightsError(
            f"runtime inference backend for {self.model_key!r} is not wired in Phase 1"
        )


class WdEva02Tagger(_LockedBackendBase):
    """Real WD tagger backend keyed by ``wd-eva02-large-tagger-v3``."""

    model_key = LOCK_TAGGER_KEY

    def tag(
        self, image_path: Path, *, source_site: str | None = None
    ) -> Sequence[TagPrediction]:
        self.ensure_weights()
        return ()  # pragma: no cover


class JoyCaptioner(_LockedBackendBase):
    """Real captioner backend keyed by ``JoyCaption Beta One``."""

    model_key = LOCK_JOYCAPTION_KEY

    def caption(
        self, image_path: Path, *, tags: Sequence[TagPrediction] = ()
    ) -> CaptionResult:
        self.ensure_weights()
        return CaptionResult(text="", origin=self.model_key)  # pragma: no cover


class FlorenceCaptioner(_LockedBackendBase):
    """Alternative captioner backend keyed by ``Florence-2-large``."""

    model_key = LOCK_FLORENCE_KEY

    def caption(
        self, image_path: Path, *, tags: Sequence[TagPrediction] = ()
    ) -> CaptionResult:
        self.ensure_weights()
        return CaptionResult(text="", origin=self.model_key)  # pragma: no cover


class WaifuScorerV3(_LockedBackendBase):
    """Real anime aesthetic scorer keyed by ``Waifu Scorer V3``."""

    model_key = LOCK_WAIFU_SCORER_KEY

    def score(self, image_path: Path) -> float:
        self.ensure_weights()
        return 0.0  # pragma: no cover


class AestheticPredictorV25(_LockedBackendBase):
    """Real general aesthetic scorer keyed by ``Aesthetic Predictor V2.5``."""

    model_key = LOCK_AESTHETIC_V25_KEY

    def score(self, image_path: Path) -> float:
        self.ensure_weights()
        return 0.0  # pragma: no cover


@dataclass(frozen=True)
class EnrichInput:
    """One image queued for enrichment."""

    blob_path: Path | str
    source_site: str = "owner"
    subreddit: str | None = None
    site_tags: Sequence[Mapping[str, Any] | str] = ()
    site_character_tags: Sequence[str] = ()
    site_rating: str | None = None
    content_tier: str | None = None
    media_type: str = "still"
    source_url: str | None = None
    source_post_id: str | None = None
    artist: str | None = None
    author: str | None = None
    copyright: str | None = None
    licence: str | None = None
    site_score: int | None = None
    storage_tier: str | None = None
    parent_video_id: str | None = None
    t_start: float | None = None
    t_end: float | None = None
    post_ref: str | None = None
    soft_age_signal: str | Mapping[str, Any] | float | None = None
    adult_review: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class EnrichItemResult:
    """Outcome of enriching one image."""

    status: str  # "enriched" | "dropped" | "skipped_existing"
    sha256: str
    image_id: str | None = None
    review_state: str | None = None
    content_tier: str | None = None
    age_signal: str | None = None
    rule: str | None = None
    skip_log: dict[str, Any] | None = None
    blob_deleted: bool = False
    row: dict[str, Any] | None = None


@dataclass(frozen=True)
class EnrichBatchResult:
    """Summary of enriching a batch of images."""

    results: tuple[EnrichItemResult, ...]
    enriched: int
    dropped: int
    skipped_existing: int
    needs_adult_review: int


def _coerce_input(item: EnrichInput | Path | str) -> EnrichInput:
    if isinstance(item, EnrichInput):
        return item
    return EnrichInput(blob_path=item)


def _coerce_predictions(
    raw_items: Sequence[TagPrediction | Mapping[str, Any]],
) -> list[TagPrediction]:
    out: list[TagPrediction] = []
    for idx, raw in enumerate(raw_items):
        if isinstance(raw, TagPrediction):
            tag = tagfilter.normalize_tag(raw.tag)
            category = str(raw.category or "general").strip().lower()
            conf = float(raw.confidence)
        elif isinstance(raw, Mapping):
            tag = tagfilter.normalize_tag(raw.get("tag"))
            category = str(raw.get("category") or "general").strip().lower()
            conf = float(raw.get("confidence", 1.0))
        else:
            raise EnrichError(f"tagger prediction[{idx}] must be TagPrediction or mapping")
        if not tag:
            continue
        if not 0.0 <= conf <= 1.0:
            raise EnrichError(f"tagger prediction {tag!r}: confidence {conf} must be in [0, 1]")
        out.append(TagPrediction(tag=tag, category=category, confidence=conf))
    return out


def _coerce_caption(
    raw: CaptionResult | str | Mapping[str, Any], default_origin: str
) -> CaptionResult:
    if isinstance(raw, CaptionResult):
        res = raw
    elif isinstance(raw, str):
        res = CaptionResult(text=raw, origin=default_origin, language="en")
    elif isinstance(raw, Mapping):
        res = CaptionResult(
            text=str(raw.get("text") or ""),
            origin=str(raw.get("origin") or default_origin),
            language=str(raw.get("language") or "en"),
        )
    else:
        raise EnrichError(f"captioner returned unsupported type {type(raw).__name__}")

    lang = res.language.strip().lower().replace("_", "-")
    if lang != "en" and not lang.startswith("en-"):
        raise EnrichError(f"captions must be English only, got language={res.language!r}")
    text = res.text.strip()
    if not text:
        raise EnrichError("captioner returned an empty caption")
    return CaptionResult(text=text, origin=res.origin.strip() or default_origin, language="en")


def _normalize_site_tags(
    site_tags: Sequence[Mapping[str, Any] | str],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(site_tags):
        if isinstance(item, str):
            tag = tagfilter.normalize_tag(item)
            if tag:
                out.append({"tag": tag, "category": "general", "confidence": None, "origin": "site"})
        elif isinstance(item, Mapping):
            tag = tagfilter.normalize_tag(item.get("tag"))
            if not tag:
                continue
            conf = item.get("confidence")
            out.append({
                "tag": tag,
                "category": str(item.get("category") or "general").strip().lower(),
                "confidence": float(conf) if conf is not None else None,
                "origin": "site",
            })
        else:
            raise EnrichError(f"site_tags[{idx}] must be str or mapping")
    return out


def _infer_content_tier(
    explicit_tier: str | None,
    site_rating: str | None,
    wd_tags: Sequence[TagPrediction],
) -> tuple[str | None, bool]:
    """Map site rating + WD rating tags (never count tags) to ``T0/T1/T2``."""
    if explicit_tier is not None:
        if explicit_tier not in db.CONTENT_TIERS:
            raise EnrichError(
                f"content_tier must be one of {sorted(db.CONTENT_TIERS)}, got {explicit_tier!r}"
            )
        return explicit_tier, explicit_tier == "T2"

    candidates: list[str] = []
    if site_rating is not None:
        norm_site = tagfilter.normalize_tag(site_rating)
        if norm_site in _RATING_TIER_MAP:
            candidates.append(_RATING_TIER_MAP[norm_site])

    rating_preds = [p for p in wd_tags if p.category == "rating"]
    if rating_preds:
        top = max(rating_preds, key=lambda p: p.confidence)
        tag_name = top.tag.removeprefix("rating:").strip()
        if tag_name in _RATING_TIER_MAP:
            candidates.append(_RATING_TIER_MAP[tag_name])

    if not candidates:
        return None, False
    best = max(candidates, key=lambda t: _TIER_RANK[t])
    return best, best == "T2"


def _resolve_age_signal(
    is_explicit: bool,
    wd_age_preds: Sequence[TagPrediction],
    input_signal: str | Mapping[str, Any] | float | None,
    threshold: float,
) -> str | None:
    """Soft age signal for explicit images only; never auto-deletes."""
    if not is_explicit:
        return None

    hits: list[dict[str, Any]] = []
    for pred in wd_age_preds:
        if pred.confidence >= threshold:
            hits.append({"tag": pred.tag, "confidence": round(pred.confidence, 4)})

    if input_signal is not None:
        if isinstance(input_signal, Mapping):
            score = input_signal.get("score")
            if score is None or float(score) >= threshold:
                hits.append(dict(input_signal))
        elif isinstance(input_signal, (int, float)) and not isinstance(input_signal, bool):
            if float(input_signal) >= threshold:
                hits.append({"score": round(float(input_signal), 4)})
        else:
            text = str(input_signal).strip()
            if text:
                hits.append({"label": text})

    if not hits:
        return None
    if len(hits) == 1 and "label" in hits[0] and len(hits[0]) == 1:
        return str(hits[0]["label"])
    return json.dumps(hits, separators=(",", ":"), sort_keys=True)


def _safe_post_ref(item: EnrichInput, source_site: str) -> str:
    """Reference for skip log; never a filesystem path or pixel hash."""
    if item.post_ref:
        return str(item.post_ref)
    if item.source_url:
        return str(item.source_url)
    if item.source_post_id:
        return f"{source_site}:{item.source_post_id}"
    return f"{source_site}:post"


def _delete_blob(blob_path: Path, storage_roots: Mapping[str, Path] | None) -> bool:
    if storage_roots is not None:
        storage_tiers.assert_within_any_root(blob_path, storage_roots, allow_root=False)
    if blob_path.is_dir() and not blob_path.is_symlink():
        raise EnrichError(f"refusing to delete directory as blob: {blob_path}")
    if blob_path.exists() or blob_path.is_symlink():
        blob_path.unlink()
        return True
    return False


@dataclass
class EnrichJob:
    """Idempotent-on-SHA-256 enrichment runner with injectable backends."""

    tagger: Tagger = field(default_factory=WdEva02Tagger)
    captioner: Captioner = field(default_factory=JoyCaptioner)
    waifu_scorer: Scorer = field(default_factory=WaifuScorerV3)
    aesthetic_scorer: Scorer = field(default_factory=AestheticPredictorV25)
    catalog: db.Catalog | None = None
    on_row: Callable[[Mapping[str, Any]], str] | None = None
    on_skip: Callable[[Mapping[str, Any]], Any] | None = None
    lists: tagfilter.TagFilterLists | None = None
    blocks: characters.CharacterBlockList | None = None
    storage_roots: Mapping[str, Path] | None = None
    job_id: str | None = None
    default_review_state: str = "inbox"
    age_signal_threshold: float = _DEFAULT_AGE_SIGNAL_THRESHOLD
    known_sha256: Mapping[str, str] | set[str] | None = None
    _seen_sha256: dict[str, str] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.default_review_state not in db.REVIEW_STATES:
            raise EnrichError(
                f"default_review_state must be one of {sorted(db.REVIEW_STATES)}, "
                f"got {self.default_review_state!r}"
            )
        if self.lists is None:
            self.lists = (
                self.catalog.lists if self.catalog is not None else tagfilter.load_lists()
            )
        if self.blocks is None:
            self.blocks = (
                self.catalog.blocks
                if self.catalog is not None
                else characters.load_character_blocks(lists=self.lists)
            )
        if isinstance(self.known_sha256, Mapping):
            self._seen_sha256.update({str(k).lower(): str(v) for k, v in self.known_sha256.items()})
        elif self.known_sha256 is not None:
            for sha in self.known_sha256:
                self._seen_sha256[str(sha).lower()] = ""

    def _lookup_existing(
        self, sha256: str, cat: db.Catalog | None
    ) -> tuple[str | None, bool]:
        """Return ``(existing_id, already_enriched)``."""
        if cat is not None:
            row = cat._conn.execute(
                "SELECT id, caption, aesthetic_waifu_v3, aesthetic_v25 "
                "FROM images WHERE sha256 = ?",
                (sha256,),
            ).fetchone()
            if row is not None:
                # Completion means the enrichment outputs this job writes, not
                # merely any caption: a 14C owner import carries an owner
                # sidecar caption with NULL scores and no WD tags, and must
                # still be enriched. Both aesthetic scores are written only by
                # this pipeline, so their presence is the reliable marker.
                enriched = (
                    row["caption"] is not None
                    and row["aesthetic_waifu_v3"] is not None
                    and row["aesthetic_v25"] is not None
                )
                return str(row["id"]), enriched
        if sha256 in self._seen_sha256:
            return self._seen_sha256[sha256] or None, True
        return None, False

    def _persist_enrichment(
        self,
        cat: db.Catalog | None,
        row: dict[str, Any],
        existing_id: str | None,
    ) -> str:
        if cat is not None:
            image_id = cat.insert_image(row)
            if existing_id is not None:
                cat._conn.execute(
                    "UPDATE images SET aesthetic_waifu_v3 = ?, aesthetic_v25 = ?, "
                    "caption = ?, caption_origin = ?, review_state = ?, content_tier = ?, "
                    "age_signal = ?, filter_version = ?, dhash = COALESCE(dhash, ?), "
                    "width = COALESCE(width, ?), height = COALESCE(height, ?), "
                    "mime = COALESCE(mime, ?), bytes = COALESCE(bytes, ?), "
                    "ingested_by_job = COALESCE(?, ingested_by_job) WHERE id = ?",
                    (
                        row["aesthetic_waifu_v3"],
                        row["aesthetic_v25"],
                        row["caption"],
                        row["caption_origin"],
                        row["review_state"],
                        row["content_tier"],
                        row["age_signal"],
                        row["filter_version"],
                        row["dhash"],
                        row["width"],
                        row["height"],
                        row["mime"],
                        row["bytes"],
                        row["ingested_by_job"],
                        image_id,
                    ),
                )
                cat._conn.commit()
            return image_id
        assert self.on_row is not None
        return str(self.on_row(row))

    def _record_skip(self, cat: db.Catalog | None, entry: dict[str, Any]) -> None:
        if cat is not None:
            cat.insert_skip(entry)
        elif self.on_skip is not None:
            self.on_skip(entry)

    def _process_with_catalog(
        self,
        item: EnrichInput,
        cat: db.Catalog | None,
        *,
        force: bool,
    ) -> EnrichItemResult:
        assert self.lists is not None and self.blocks is not None
        blob_path = Path(item.blob_path)
        if not blob_path.is_file():
            raise EnrichError(f"image blob not found: {blob_path}")
        if item.media_type not in db.MEDIA_TYPES:
            raise EnrichError(
                f"media_type must be one of {sorted(db.MEDIA_TYPES)}, got {item.media_type!r}"
            )
        if item.storage_tier is not None and item.storage_tier not in db.STORAGE_TIERS:
            raise EnrichError(
                f"storage_tier must be one of {sorted(db.STORAGE_TIERS)}, "
                f"got {item.storage_tier!r}"
            )

        data = blob_path.read_bytes()
        sha256 = sha256_bytes(data)

        existing_id, already_enriched = self._lookup_existing(sha256, cat)
        if existing_id is not None and already_enriched and not force:
            return EnrichItemResult(
                status="skipped_existing",
                sha256=sha256,
                image_id=existing_id,
            )

        source_site = tagfilter.normalize_tag(item.source_site) or "owner"
        safe_post_ref = _safe_post_ref(item, source_site)

        # 1. WD Tagger predictions (tags with category + confidence, plus optional age_signal).
        raw_preds = self.tagger.tag(blob_path, source_site=source_site)
        all_preds = _coerce_predictions(raw_preds)
        wd_tags = [p for p in all_preds if p.category != "age_signal"]
        wd_age_preds = [p for p in all_preds if p.category == "age_signal"]

        site_tag_rows = _normalize_site_tags(item.site_tags)

        # 2. §10.2 exact-tag screening over WD + site tags.
        screen_pool = [p.tag for p in wd_tags] + [t["tag"] for t in site_tag_rows]
        tag_decision = tagfilter.screen(screen_pool, self.lists, source_site)
        if tag_decision.dropped:
            deleted = _delete_blob(blob_path, self.storage_roots)
            skip_entry = tagfilter.skip_log_entry(
                tag_decision,
                source=source_site,
                post_ref=safe_post_ref,
                stage="enrich",
                job_id=self.job_id,
            )
            self._record_skip(cat, skip_entry)
            if cat is not None and existing_id is not None:
                cat._conn.execute("DELETE FROM images WHERE id = ?", (existing_id,))
                cat._conn.commit()
            return EnrichItemResult(
                status="dropped",
                sha256=sha256,
                rule=skip_entry["rule"],
                skip_log=skip_entry,
                blob_deleted=deleted,
            )

        # 3. §10.4 character-block screening (layer 1 site + layer 2 WD character tags).
        site_chars = [tagfilter.normalize_tag(t) for t in item.site_character_tags]
        site_chars.extend(t["tag"] for t in site_tag_rows if t["category"] == "character")
        wd_chars = {p.tag: p.confidence for p in wd_tags if p.category == "character"}
        char_decision = characters.screen_characters(
            [c for c in site_chars if c],
            wd_chars,
            source_site,
            item.subreddit,
            blocks=self.blocks,
            lists=self.lists,
        )
        if char_decision.dropped:
            deleted = _delete_blob(blob_path, self.storage_roots)
            skip_entry = characters.skip_log_entry(
                char_decision,
                source=source_site,
                post_ref=safe_post_ref,
                stage="enrich",
                job_id=self.job_id,
            )
            self._record_skip(cat, skip_entry)
            if cat is not None and existing_id is not None:
                cat._conn.execute("DELETE FROM images WHERE id = ?", (existing_id,))
                cat._conn.commit()
            return EnrichItemResult(
                status="dropped",
                sha256=sha256,
                rule=skip_entry["rule"],
                skip_log=skip_entry,
                blob_deleted=deleted,
            )

        # 4. English-only caption (count tags such as 1girl stay intact).
        caption_res = _coerce_caption(
            self.captioner.caption(blob_path, tags=wd_tags),
            getattr(self.captioner, "model_key", "JoyCaption"),
        )

        # 5. Dual aesthetic scores (never mixed).
        waifu_score = float(self.waifu_scorer.score(blob_path))
        v25_score = float(self.aesthetic_scorer.score(blob_path))

        # 6. Content tier, explicit-only soft age signal, and review routing.
        content_tier, is_explicit = _infer_content_tier(
            item.content_tier, item.site_rating, wd_tags
        )
        age_signal = _resolve_age_signal(
            is_explicit, wd_age_preds, item.soft_age_signal, self.age_signal_threshold
        )
        needs_review = (
            tag_decision.needs_review
            or char_decision.needs_adult_review
            or (is_explicit and age_signal is not None)
        )
        review_state = "needs_adult_review" if needs_review else self.default_review_state

        mime, width, height, dhash = probe_image(data)
        tag_rows = [
            {
                "tag": p.tag,
                "category": p.category,
                "confidence": p.confidence,
                "origin": "wd14",
            }
            for p in wd_tags
        ] + site_tag_rows

        now_iso = datetime.now(UTC).isoformat()
        row: dict[str, Any] = {
            "id": existing_id or str(uuid.uuid4()),
            "sha256": sha256,
            "phash": None,
            "dhash": dhash,
            "width": width,
            "height": height,
            "mime": mime,
            "bytes": len(data),
            "media_type": item.media_type,
            "source_site": source_site,
            "source_url": item.source_url,
            "source_post_id": item.source_post_id,
            "artist": item.artist,
            "author": item.author,
            "copyright": item.copyright,
            "licence": item.licence or "unknown",
            "site_score": item.site_score,
            "site_rating": item.site_rating,
            "content_tier": content_tier,
            "review_state": review_state,
            "adult_review": dict(item.adult_review) if item.adult_review is not None else None,
            "owner_rating": None,
            "aesthetic_waifu_v3": waifu_score,
            "aesthetic_v25": v25_score,
            "caption": caption_res.text,
            "caption_origin": caption_res.origin,
            "embeddings": None,
            "parent_video_id": item.parent_video_id,
            "t_start": item.t_start,
            "t_end": item.t_end,
            "storage_tier": item.storage_tier,
            "blob_path": str(blob_path),
            "age_signal": age_signal,
            "filter_version": self.lists.version,
            "created_at": now_iso,
            "ingested_by_job": self.job_id,
            "tags": tag_rows,
        }

        image_id = self._persist_enrichment(cat, row, existing_id)
        row["id"] = image_id
        self._seen_sha256[sha256] = image_id
        return EnrichItemResult(
            status="enriched",
            sha256=sha256,
            image_id=image_id,
            review_state=review_state,
            content_tier=content_tier,
            age_signal=age_signal,
            row=row,
        )

    def process_one(
        self, item: EnrichInput | Path | str, *, force: bool = False
    ) -> EnrichItemResult:
        """Enrich one image, opening the default catalog only when needed."""
        coerced = _coerce_input(item)
        owned_cat: db.Catalog | None = None
        cat = self.catalog
        if cat is None and self.on_row is None:
            owned_cat = db.connect(db.default_path(), lists=self.lists, blocks=self.blocks)
            cat = owned_cat
        try:
            return self._process_with_catalog(coerced, cat, force=force)
        finally:
            if owned_cat is not None:
                owned_cat.close()

    def process_batch(
        self, items: Iterable[EnrichInput | Path | str], *, force: bool = False
    ) -> EnrichBatchResult:
        """Enrich a sequence of images with shared catalog connection and idempotency."""
        owned_cat: db.Catalog | None = None
        cat = self.catalog
        if cat is None and self.on_row is None:
            owned_cat = db.connect(db.default_path(), lists=self.lists, blocks=self.blocks)
            cat = owned_cat
        try:
            results = [
                self._process_with_catalog(_coerce_input(item), cat, force=force)
                for item in items
            ]
        finally:
            if owned_cat is not None:
                owned_cat.close()

        return EnrichBatchResult(
            results=tuple(results),
            enriched=sum(1 for r in results if r.status == "enriched"),
            dropped=sum(1 for r in results if r.status == "dropped"),
            skipped_existing=sum(1 for r in results if r.status == "skipped_existing"),
            needs_adult_review=sum(
                1 for r in results if r.review_state == "needs_adult_review"
            ),
        )


def enrich_image(
    item: EnrichInput | Path | str,
    *,
    tagger: Tagger | None = None,
    captioner: Captioner | None = None,
    waifu_scorer: Scorer | None = None,
    aesthetic_scorer: Scorer | None = None,
    catalog: db.Catalog | None = None,
    on_row: Callable[[Mapping[str, Any]], str] | None = None,
    on_skip: Callable[[Mapping[str, Any]], Any] | None = None,
    force: bool = False,
    **job_kwargs: Any,
) -> EnrichItemResult:
    """Convenience entry point to enrich one image."""
    job = EnrichJob(
        tagger=tagger if tagger is not None else WdEva02Tagger(),
        captioner=captioner if captioner is not None else JoyCaptioner(),
        waifu_scorer=waifu_scorer if waifu_scorer is not None else WaifuScorerV3(),
        aesthetic_scorer=(
            aesthetic_scorer if aesthetic_scorer is not None else AestheticPredictorV25()
        ),
        catalog=catalog,
        on_row=on_row,
        on_skip=on_skip,
        **job_kwargs,
    )
    return job.process_one(item, force=force)
