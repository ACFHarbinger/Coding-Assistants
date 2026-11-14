"""Versioned prompt suite loading and validation for Eval v0 (§6.8)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from rogue_play_pipeline.config import ConfigError, load_yaml

ALLOWED_ADAPTER_TIERS = ("T0", "T1", "T2")
CORE_SECTIONS = ("identity", "clothing", "poses", "T0", "out_of_distribution")
SUITE_SECTIONS = ("identity", "clothing", "poses", "T0", "T2", "out_of_distribution")

_SECTION_ALIASES: dict[str, str] = {
    "identity": "identity",
    "clothing": "clothing",
    "poses": "poses",
    "t0": "T0",
    "T0": "T0",
    "t2": "T2",
    "T2": "T2",
    "T2-when-adapter-is-T2": "T2",
    "t2-when-adapter-is-t2": "T2",
    "out_of_distribution": "out_of_distribution",
    "out-of-distribution": "out_of_distribution",
}
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class EvalError(Exception):
    """Base error for Eval v0 configuration, layout, or execution."""


class EvalSuiteError(EvalError, ValueError):
    """A prompt suite YAML is malformed or violates Eval v0 invariants."""


@dataclass(frozen=True)
class PromptCase:
    """Single prompt entry inside a versioned evaluation suite."""

    prompt_id: str
    section: str
    prompt: str
    negative_prompt: str = ""
    content_tier: str = "T0"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.prompt_id,
            "section": self.section,
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "content_tier": self.content_tier,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class EvalSuite:
    """Validated, fixed-seed prompt suite for checkpoint evaluation."""

    suite_id: str
    version: str
    seeds: tuple[int, ...]
    metrics: tuple[str, ...]
    sections: dict[str, tuple[PromptCase, ...]]

    def cases_for_tier(
        self,
        adapter_tier: str = "T0",
        *,
        require_t2_when_t2: bool = True,
    ) -> tuple[PromptCase, ...]:
        """Return prompt cases active for ``adapter_tier``.

        ``T2`` prompts are included if and only if ``adapter_tier == "T2"``.
        """
        if adapter_tier not in ALLOWED_ADAPTER_TIERS:
            raise EvalSuiteError(
                f"unknown adapter_tier {adapter_tier!r}; expected one of {ALLOWED_ADAPTER_TIERS}"
            )
        if adapter_tier == "T2" and require_t2_when_t2 and not self.sections.get("T2"):
            raise EvalSuiteError(
                f"suite {self.suite_id!r} v{self.version} has no 'T2' prompts for T2 adapter"
            )
        ordered: list[PromptCase] = []
        for section in SUITE_SECTIONS:
            if section == "T2" and adapter_tier != "T2":
                continue
            ordered.extend(self.sections.get(section, ()))
        return tuple(ordered)

    def to_dict(self) -> dict[str, Any]:
        return {
            "suite_id": self.suite_id,
            "version": self.version,
            "seeds": list(self.seeds),
            "metrics": list(self.metrics),
            "sections": {
                section: [case.to_dict() for case in cases]
                for section, cases in self.sections.items()
            },
        }

    def sha256(self) -> str:
        """Deterministic SHA-256 hex digest of the canonical suite payload."""
        encoded = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


def _parse_version(raw: Any, where: str) -> str:
    if isinstance(raw, bool):
        raise EvalSuiteError(f"{where}: version must be a non-empty string or integer")
    if isinstance(raw, int):
        if raw < 1:
            raise EvalSuiteError(f"{where}: integer version must be >= 1")
        return str(raw)
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    raise EvalSuiteError(f"{where}: version is required (non-empty string or positive int)")


def _parse_seeds(raw: Any, where: str) -> tuple[int, ...]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)) or not raw:
        raise EvalSuiteError(f"{where}: seeds must be a non-empty list of unique non-negative ints")
    out: list[int] = []
    seen: set[int] = set()
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int) or item < 0:
            raise EvalSuiteError(f"{where}: invalid seed {item!r}; must be non-negative int")
        if item in seen:
            raise EvalSuiteError(f"{where}: duplicate seed {item}")
        seen.add(item)
        out.append(item)
    return tuple(out)


def _parse_metrics(raw: Any, where: str) -> tuple[str, ...]:
    if raw is None:
        return ("sample_grid", "siglip_similarity")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)) or not raw:
        raise EvalSuiteError(f"{where}: metrics must be a non-empty list of metric names")
    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            raise EvalSuiteError(f"{where}: metric name must be a non-empty string")
        name = item.strip()
        if name not in seen:
            seen.add(name)
            out.append(name)
    return tuple(out)


def _parse_case(
    entry: Any,
    section: str,
    idx: int,
    seen_ids: set[str],
    where: str,
) -> PromptCase:
    if isinstance(entry, str):
        prompt = entry.strip()
        if not prompt:
            raise EvalSuiteError(f"{where}: {section}[{idx}] prompt cannot be empty")
        prompt_id = f"{section}_{idx + 1:02d}"
        negative_prompt = ""
        tier = "T2" if section == "T2" else "T0"
        metadata: dict[str, Any] = {}
    elif isinstance(entry, Mapping):
        raw_id = entry.get("id") or entry.get("prompt_id") or f"{section}_{idx + 1:02d}"
        if not isinstance(raw_id, str) or not _ID_RE.fullmatch(raw_id.strip()):
            raise EvalSuiteError(
                f"{where}: {section}[{idx}] id {raw_id!r} must match {_ID_RE.pattern}"
            )
        prompt_id = raw_id.strip()
        raw_prompt = entry.get("prompt")
        if not isinstance(raw_prompt, str) or not raw_prompt.strip():
            raise EvalSuiteError(f"{where}: {section}[{idx}] requires a non-empty 'prompt'")
        prompt = raw_prompt.strip()
        raw_neg = entry.get("negative_prompt", "")
        if not isinstance(raw_neg, str):
            raise EvalSuiteError(f"{where}: {section}[{idx}] negative_prompt must be a string")
        negative_prompt = raw_neg.strip()
        default_tier = "T2" if section == "T2" else "T0"
        tier = str(entry.get("content_tier", default_tier))
        if tier not in ALLOWED_ADAPTER_TIERS:
            raise EvalSuiteError(
                f"{where}: {section}[{idx}] content_tier {tier!r} must be in "
                f"{ALLOWED_ADAPTER_TIERS}"
            )
        if section == "T2" and tier != "T2":
            raise EvalSuiteError(
                f"{where}: {section}[{idx}] under T2 must declare content_tier='T2'"
            )
        extra = entry.get("metadata")
        if extra is not None and not isinstance(extra, Mapping):
            raise EvalSuiteError(f"{where}: {section}[{idx}] metadata must be a mapping")
        metadata = dict(extra) if extra else {}
        if "tags" in entry and "tags" not in metadata:
            metadata["tags"] = list(entry["tags"]) if isinstance(entry["tags"], list) else []
    else:
        raise EvalSuiteError(f"{where}: {section}[{idx}] must be a string or mapping")

    if prompt_id in seen_ids:
        raise EvalSuiteError(f"{where}: duplicate prompt id {prompt_id!r}")
    seen_ids.add(prompt_id)
    return PromptCase(
        prompt_id=prompt_id,
        section=section,
        prompt=prompt,
        negative_prompt=negative_prompt,
        content_tier=tier,
        metadata=metadata,
    )


def suite_from_mapping(doc: Any, where: str = "eval_suite.yaml") -> EvalSuite:
    """Validate and construct an :class:`EvalSuite` from a decoded YAML mapping."""
    if not isinstance(doc, Mapping):
        raise EvalSuiteError(f"{where}: top-level document must be a mapping")

    version = _parse_version(doc.get("version"), where)
    raw_suite_id = doc.get("suite_id") or f"eval-suite-v{version}"
    if not isinstance(raw_suite_id, str) or not _ID_RE.fullmatch(raw_suite_id.strip()):
        raise EvalSuiteError(f"{where}: suite_id {raw_suite_id!r} must match {_ID_RE.pattern}")
    suite_id = raw_suite_id.strip()

    seeds = _parse_seeds(doc.get("seeds"), where)
    metrics = _parse_metrics(doc.get("metrics"), where)

    raw_sections = doc.get("sections")
    if not isinstance(raw_sections, Mapping):
        raise EvalSuiteError(f"{where}: needs a 'sections' mapping")

    normalized_sections: dict[str, tuple[PromptCase, ...]] = {sec: () for sec in SUITE_SECTIONS}
    seen_sections: set[str] = set()
    seen_ids: set[str] = set()

    for raw_key, raw_entries in raw_sections.items():
        if not isinstance(raw_key, str) or raw_key not in _SECTION_ALIASES:
            raise EvalSuiteError(
                f"{where}: unknown section {raw_key!r}; expected one of {SUITE_SECTIONS}"
            )
        canonical = _SECTION_ALIASES[raw_key]
        if canonical in seen_sections:
            raise EvalSuiteError(f"{where}: duplicate section mapping to {canonical!r}")
        seen_sections.add(canonical)
        if not isinstance(raw_entries, Sequence) or isinstance(raw_entries, (str, bytes)):
            raise EvalSuiteError(f"{where}: section {raw_key!r} must be a list of prompts")
        cases = tuple(
            _parse_case(item, canonical, idx, seen_ids, where)
            for idx, item in enumerate(raw_entries)
        )
        normalized_sections[canonical] = cases

    for required in CORE_SECTIONS:
        if not normalized_sections[required]:
            raise EvalSuiteError(
                f"{where}: required section {required!r} must contain at least one prompt"
            )

    return EvalSuite(
        suite_id=suite_id,
        version=version,
        seeds=seeds,
        metrics=metrics,
        sections=normalized_sections,
    )


def load_suite(path: Path | str) -> EvalSuite:
    """Load and validate an Eval v0 prompt suite YAML file."""
    target = Path(path)
    try:
        doc = load_yaml(target)
    except ConfigError as exc:
        raise EvalSuiteError(str(exc)) from None
    return suite_from_mapping(doc, where=str(target))
