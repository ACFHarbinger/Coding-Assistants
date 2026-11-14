"""§10.2 precise age and minor-coded filter.

One rule for every stage: site tags at crawl time, predicted WD tags after
enrich, comma-separated captions at the dataset gate and catalog search all
match by **exact equality of the normalised token**. There is no substring
match, no word-boundary scan of prose and no flexible-letter matching. Count
and gender tags such as ``1girl`` are allowlisted and can never block.

Lists live in ``pipeline/configs/tag_filter.yaml`` (versioned). The hard
deny list must stay a superset of ``lora_policy.deny_tags`` in
``models.lock.json`` so the LoRA screen and the pipeline cannot drift;
:func:`lock_drift` reports any gap and a test keeps it empty.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

from rogue_play_pipeline import CONFIG_DIR, MODELS_LOCK

DEFAULT_PATH = CONFIG_DIR / "tag_filter.yaml"
_SPACES = re.compile(r"\s+")


class TagFilterError(ValueError):
    """The list file is malformed or would make an allowlisted tag block."""


def normalize_tag(tag: object) -> str:
    """Strip, lowercase, fold underscores to spaces, collapse runs of spaces.

    The same fold ``check_dataset.py`` and ``run_batch.py`` use, so a deny
    hit means the same thing everywhere. Hyphens are kept (``onee-shota``).
    """
    return _SPACES.sub(" ", str(tag).strip().lower().replace("_", " ")).strip()


def parse_tag_list(text: str) -> list[str]:
    """Tokens of a comma- or newline-separated tag string, normalised.

    Prose inside one token stays one token: ``a young woman`` is not split
    into words, so it cannot hit ``young``.
    """
    tokens = []
    for chunk in text.replace("\n", ",").split(","):
        tag = normalize_tag(chunk)
        if tag:
            tokens.append(tag)
    return tokens


def _norm_set(values: Iterable[object], where: str) -> frozenset[str]:
    out = set()
    for value in values or ():
        tag = normalize_tag(value)
        if not tag:
            raise TagFilterError(f"{where}: empty tag")
        out.add(tag)
    return frozenset(out)


@dataclass(frozen=True)
class TagFilterLists:
    version: str
    allowlist: frozenset[str]
    hard_deny: frozenset[str]
    review_tags: frozenset[str]
    source_hard_deny: Mapping[str, frozenset[str]]

    def hard_deny_for(self, source: str | None) -> frozenset[str]:
        if source is None:
            return self.hard_deny
        return self.hard_deny | self.source_hard_deny.get(normalize_tag(source), frozenset())

    def validate(self) -> None:
        """Raise unless the allowlist can never block anywhere."""
        if not self.allowlist:
            raise TagFilterError("allowlist is empty")
        if not self.hard_deny:
            raise TagFilterError("hard_deny is empty")
        clash = self.allowlist & self.hard_deny
        if clash:
            raise TagFilterError(f"allowlisted tags on hard_deny: {sorted(clash)}")
        clash = self.allowlist & self.review_tags
        if clash:
            raise TagFilterError(f"allowlisted tags on review_tags: {sorted(clash)}")
        for source, tags in self.source_hard_deny.items():
            clash = self.allowlist & tags
            if clash:
                raise TagFilterError(f"allowlisted tags on {source} hard_deny: {sorted(clash)}")


def lists_from_mapping(doc: Mapping, where: str = "tag_filter") -> TagFilterLists:
    if not isinstance(doc, Mapping):
        raise TagFilterError(f"{where}: top level must be a mapping")
    version = doc.get("version")
    if version in (None, ""):
        raise TagFilterError(f"{where}: version is required")
    overrides = {}
    for source, block in (doc.get("source_overrides") or {}).items():
        if not isinstance(block, Mapping):
            raise TagFilterError(f"{where}: source_overrides.{source} must be a mapping")
        overrides[normalize_tag(source)] = _norm_set(block.get("hard_deny"), f"{where}:{source}")
    lists = TagFilterLists(
        version=str(version),
        allowlist=_norm_set(doc.get("allowlist"), f"{where}:allowlist"),
        hard_deny=_norm_set(doc.get("hard_deny"), f"{where}:hard_deny"),
        review_tags=_norm_set(doc.get("review_tags"), f"{where}:review_tags"),
        source_hard_deny=overrides,
    )
    lists.validate()
    return lists


def load_lists(path: Path | str = DEFAULT_PATH) -> TagFilterLists:
    path = Path(path)
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    return lists_from_mapping(doc, str(path))


@dataclass(frozen=True)
class Decision:
    """Outcome of screening one tag list. Hard hits win over review hits."""

    hard_hits: tuple[str, ...]
    review_hits: tuple[str, ...]
    list_version: str

    @property
    def dropped(self) -> bool:
        return bool(self.hard_hits)

    @property
    def needs_review(self) -> bool:
        return not self.dropped and bool(self.review_hits)

    @property
    def passed(self) -> bool:
        return not self.dropped


def screen(tags: Iterable[object], lists: TagFilterLists, source: str | None = None) -> Decision:
    """Exact-token screen of normalised tags. Prose is never split."""
    tokens = {normalize_tag(tag) for tag in tags}
    tokens.discard("")
    deny = lists.hard_deny_for(source)
    return Decision(
        hard_hits=tuple(sorted(tokens & deny)),
        review_hits=tuple(sorted(tokens & lists.review_tags)),
        list_version=lists.version,
    )


def screen_caption(text: str, lists: TagFilterLists, source: str | None = None) -> Decision:
    """Screen a comma-separated caption by its tokens (§10.2 gate rule)."""
    return screen(parse_tag_list(text), lists, source)


def skip_log_entry(decision: Decision, *, source: str, post_ref: str, stage: str,
                   job_id: str | None = None) -> dict:
    """The only record kept for a hard-deny drop: reason and source, no pixels.

    No thumbnail, no pixel hash and no path field exist on purpose (§7.1).
    """
    if not decision.dropped:
        raise ValueError("skip log entries are for dropped items only")
    return {
        "rule": "age",
        "tags": list(decision.hard_hits),
        "list_version": decision.list_version,
        "source": source,
        "post_ref": post_ref,
        "stage": stage,
        "job_id": job_id,
    }


def pass_rate(samples: Iterable[Iterable[object]], lists: TagFilterLists,
              source: str | None = None) -> float:
    """Fraction of tag lists the hard filter lets through (review is a pass)."""
    total = passed = 0
    for tags in samples:
        total += 1
        if screen(tags, lists, source).passed:
            passed += 1
    return passed / total if total else 1.0


def blocking_tags(samples: Iterable[Iterable[object]], lists: TagFilterLists,
                  source: str | None = None) -> list[tuple[str, int]]:
    """Top blocking tags over a sample, most frequent first (desk metric)."""
    counts: dict[str, int] = {}
    for tags in samples:
        for tag in screen(tags, lists, source).hard_hits:
            counts[tag] = counts.get(tag, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def lock_deny_tags(lock_path: Path | str = MODELS_LOCK) -> frozenset[str]:
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    policy = lock.get("lora_policy") or {}
    return _norm_set(policy.get("deny_tags"), "lora_policy.deny_tags")


def lock_drift(lists: TagFilterLists, lock_path: Path | str = MODELS_LOCK) -> frozenset[str]:
    """Lock deny tags the pipeline hard list is missing. Must be empty."""
    return lock_deny_tags(lock_path) - lists.hard_deny
