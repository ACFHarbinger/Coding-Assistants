"""Eval v0 run records, hot-root persistence, SigLIP stub, and ledger candidate (§6.8)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from pipeline.src import PIPELINE_LOCK
from pipeline.src import config
from pipeline.src.eval.grid import (
    ComfyEvalRenderer,
    EvalRenderer,
    GridEntry,
    RenderRequest,
    assemble_contact_sheet,
    decode_png,
    plan_grid,
)
from pipeline.src.eval.suite import ALLOWED_ADAPTER_TIERS, EvalError, EvalSuite
from pipeline.src.storage import tiers as storage_tiers

SIGLIP_LOCK_KEY = "SigLIP"
DEFAULT_METRICS: tuple[str, ...] = ("sample_grid", "siglip_similarity")
_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class EvalRunError(EvalError, ValueError):
    """Invalid eval run configuration, sample input, or persistence state."""


class SiglipWeightsError(EvalError, FileNotFoundError):
    """Raised when the locked SigLIP similarity backend has no weights or runner."""


@dataclass(frozen=True)
class SimilarityResult:
    """Output of a SigLIP similarity metric evaluation."""

    model_key: str
    score: float | None
    reference_set: str
    status: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_key": self.model_key,
            "score": self.score,
            "reference_set": self.reference_set,
            "status": self.status,
            "details": dict(self.details),
        }


@runtime_checkable
class SiglipSimilarity(Protocol):
    """Protocol for computing CLIP/SigLIP reference similarity on eval outputs."""

    model_key: str

    def score_outputs(
        self,
        image_paths: Sequence[Path],
        reference_paths: Sequence[Path],
    ) -> SimilarityResult: ...


def load_siglip_lock_entry(lock_path: Path | str = PIPELINE_LOCK) -> dict[str, Any]:
    """Validate ``pipeline.lock.json`` and return the ``"SigLIP"`` lock entry."""
    lock = config.load_pipeline_lock(lock_path)
    entries = lock.get("entries") or {}
    if SIGLIP_LOCK_KEY not in entries:
        raise EvalRunError(f"{lock_path}: missing required lock entry {SIGLIP_LOCK_KEY!r}")
    return {
        "key": SIGLIP_LOCK_KEY,
        **dict(entries[SIGLIP_LOCK_KEY]),
    }


class LockedSiglipSimilarity:
    """Interface stub backed by ``pipeline.lock.json`` key ``"SigLIP"``.

    Eval v0 validates the lock entry without downloading or executing weights;
    calling :meth:`score_outputs` raises :exc:`SiglipWeightsError`.
    """

    model_key: str = SIGLIP_LOCK_KEY

    def __init__(self, lock_path: Path | str = PIPELINE_LOCK) -> None:
        self.lock_path = Path(lock_path)
        self.lock_entry = load_siglip_lock_entry(self.lock_path)

    def score_outputs(
        self,
        image_paths: Sequence[Path],
        reference_paths: Sequence[Path],
    ) -> SimilarityResult:
        raise SiglipWeightsError(
            f"SigLIP similarity is a stub in Eval v0: locked model key {self.model_key!r} "
            f"({self.lock_entry.get('version')}) has no local weights or inference runner."
        )


@dataclass(frozen=True)
class EvalSampleItem:
    """One rendered or imported sample PNG inside an eval run directory."""

    prompt_id: str
    section: str
    seed: int
    prompt: str
    image_path: Path
    sha256: str
    width: int
    height: int

    def to_dict(self, *, base_dir: Path | None = None) -> dict[str, Any]:
        rel = (
            str(self.image_path.relative_to(base_dir))
            if base_dir is not None and self.image_path.is_relative_to(base_dir)
            else str(self.image_path)
        )
        return {
            "prompt_id": self.prompt_id,
            "section": self.section,
            "seed": self.seed,
            "prompt": self.prompt,
            "image_path": rel,
            "sha256": self.sha256,
            "width": self.width,
            "height": self.height,
        }


@dataclass(frozen=True)
class EvalRunRecord:
    """Persisted metadata for one checkpoint evaluation run on the hot root."""

    run_id: str
    checkpoint: str
    adapter_tier: str
    suite_id: str
    suite_version: str
    suite_sha256: str
    seeds: tuple[int, ...]
    metrics: tuple[str, ...]
    output_dir: Path
    grid_path: Path | None
    items: tuple[EvalSampleItem, ...]
    metric_results: dict[str, Any]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        grid_rel: str | None = None
        if self.grid_path is not None:
            grid_rel = (
                str(self.grid_path.relative_to(self.output_dir))
                if self.grid_path.is_relative_to(self.output_dir)
                else str(self.grid_path)
            )
        return {
            "schema_version": 1,
            "run_id": self.run_id,
            "checkpoint": self.checkpoint,
            "adapter_tier": self.adapter_tier,
            "suite_id": self.suite_id,
            "suite_version": self.suite_version,
            "suite_sha256": self.suite_sha256,
            "seeds": list(self.seeds),
            "metrics": list(self.metrics),
            "output_dir": str(self.output_dir),
            "grid_path": grid_rel,
            "items": [item.to_dict(base_dir=self.output_dir) for item in self.items],
            "metric_results": dict(self.metric_results),
            "created_at": self.created_at,
        }


def resolve_eval_output_dir(
    run_id: str,
    *,
    env: Mapping[str, str] | None = None,
    storage_path: Path | str | None = None,
    storage_cfg: Mapping[str, Any] | None = None,
    output_dir: Path | str | None = None,
) -> Path:
    """Resolve and containment-check ``output_dir`` strictly on the hot root."""
    if not isinstance(run_id, str) or not _RUN_ID_RE.fullmatch(run_id):
        raise EvalRunError(f"invalid run_id {run_id!r}; must match {_RUN_ID_RE.pattern}")
    roots = storage_tiers.resolve_roots(storage_cfg, path=storage_path, env=env)
    hot_root = roots["hot"]
    eval_root = (hot_root / "eval").resolve()
    candidate = eval_root / run_id if output_dir is None else Path(output_dir)
    if output_dir is not None and not candidate.is_absolute():
        candidate = eval_root / candidate
    try:
        return storage_tiers.assert_within_root(candidate, eval_root, allow_root=False)
    except storage_tiers.StoragePathError as exc:
        raise EvalRunError(f"eval output_dir must stay inside hot eval root: {exc}") from None


def save_run_record(record: EvalRunRecord) -> Path:
    """Write ``run.json`` inside ``record.output_dir``."""
    record.output_dir.mkdir(parents=True, exist_ok=True)
    target = record.output_dir / "run.json"
    target.write_text(json.dumps(record.to_dict(), indent=2) + "\n", encoding="utf-8")
    return target


def load_run_record(path: Path | str) -> EvalRunRecord:
    """Load an :class:`EvalRunRecord` from a run directory or ``run.json`` path."""
    target = Path(path)
    json_path = target / "run.json" if target.is_dir() else target
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvalRunError(f"{json_path}: cannot load eval run record: {exc}") from None

    output_dir = Path(data["output_dir"])
    raw_grid = data.get("grid_path")
    grid_path: Path | None = None
    if raw_grid:
        candidate = Path(raw_grid)
        grid_path = candidate if candidate.is_absolute() else output_dir / candidate

    items: list[EvalSampleItem] = []
    for raw_item in data.get("items", ()):
        img = Path(raw_item["image_path"])
        resolved_img = img if img.is_absolute() else output_dir / img
        items.append(
            EvalSampleItem(
                prompt_id=str(raw_item["prompt_id"]),
                section=str(raw_item["section"]),
                seed=int(raw_item["seed"]),
                prompt=str(raw_item["prompt"]),
                image_path=resolved_img,
                sha256=str(raw_item["sha256"]),
                width=int(raw_item["width"]),
                height=int(raw_item["height"]),
            )
        )

    return EvalRunRecord(
        run_id=str(data["run_id"]),
        checkpoint=str(data["checkpoint"]),
        adapter_tier=str(data["adapter_tier"]),
        suite_id=str(data["suite_id"]),
        suite_version=str(data["suite_version"]),
        suite_sha256=str(data["suite_sha256"]),
        seeds=tuple(int(s) for s in data["seeds"]),
        metrics=tuple(str(m) for m in data["metrics"]),
        output_dir=output_dir,
        grid_path=grid_path,
        items=tuple(items),
        metric_results=dict(data.get("metric_results") or {}),
        created_at=str(data["created_at"]),
    )


def evaluate_siglip(
    record: EvalRunRecord,
    reference_paths: Sequence[Path | str],
    *,
    siglip: SiglipSimilarity | None = None,
    lock_path: Path | str = PIPELINE_LOCK,
) -> SimilarityResult:
    """Run SigLIP similarity on an eval run; default stub raises :exc:`SiglipWeightsError`."""
    backend: SiglipSimilarity = LockedSiglipSimilarity(lock_path) if siglip is None else siglip
    sample_paths = [item.image_path for item in record.items]
    refs = [Path(p) for p in reference_paths]
    return backend.score_outputs(sample_paths, refs)


def create_eval_run(
    *,
    run_id: str,
    checkpoint: str,
    suite: EvalSuite,
    adapter_tier: str = "T0",
    metrics: Sequence[str] | None = None,
    existing_images: Mapping[tuple[str, int], Path | str] | None = None,
    renderer: EvalRenderer | None = None,
    siglip: SiglipSimilarity | None = None,
    reference_images: Sequence[Path | str] = (),
    cols: int | None = None,
    cell_size: tuple[int, int] = (256, 256),
    env: Mapping[str, str] | None = None,
    storage_path: Path | str | None = None,
    storage_cfg: Mapping[str, Any] | None = None,
    statvfs: Callable[[Path | str], Any] | None = None,
    needed_gb: float = 0.01,
    lock_path: Path | str = PIPELINE_LOCK,
    output_dir: Path | str | None = None,
) -> EvalRunRecord:
    """Execute Eval v0 (existing PNGs or injectable renderer), build grid, and persist on hot root."""
    if not isinstance(checkpoint, str) or not checkpoint.strip():
        raise EvalRunError("checkpoint must be a non-empty string")
    if adapter_tier not in ALLOWED_ADAPTER_TIERS:
        raise EvalRunError(
            f"unknown adapter_tier {adapter_tier!r}; expected one of {ALLOWED_ADAPTER_TIERS}"
        )

    active_metrics = tuple(metrics) if metrics is not None else suite.metrics
    if not active_metrics:
        raise EvalRunError("metrics list cannot be empty")

    resolved_dir = resolve_eval_output_dir(
        run_id,
        env=env,
        storage_path=storage_path,
        storage_cfg=storage_cfg,
        output_dir=output_dir,
    )
    storage_tiers.guard(
        "hot",
        needed_gb,
        cfg=storage_cfg,
        statvfs=statvfs,
        path=storage_path,
        env=env,
    )

    siglip_lock = load_siglip_lock_entry(lock_path)
    cases = suite.cases_for_tier(adapter_tier)
    samples_dir = resolved_dir / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)

    active_renderer: EvalRenderer = ComfyEvalRenderer() if renderer is None else renderer
    provided = dict(existing_images or {})

    items: list[EvalSampleItem] = []
    grid_entries: list[GridEntry] = []
    for case in cases:
        for seed in suite.seeds:
            sample_out = samples_dir / f"{case.prompt_id}__seed_{seed}.png"
            key = (case.prompt_id, seed)
            if key in provided:
                src_path = Path(provided[key])
                width, height, _ = decode_png(src_path)
                raw_bytes = src_path.read_bytes()
                sample_out.write_bytes(raw_bytes)
            else:
                rendered = Path(
                    active_renderer.render(
                        RenderRequest(
                            prompt_id=case.prompt_id,
                            section=case.section,
                            prompt=case.prompt,
                            negative_prompt=case.negative_prompt,
                            seed=seed,
                            checkpoint=checkpoint.strip(),
                            output_path=sample_out,
                            adapter_tier=adapter_tier,
                        )
                    )
                )
                width, height, _ = decode_png(rendered)
                raw_bytes = rendered.read_bytes()
                if rendered.resolve() != sample_out.resolve():
                    sample_out.write_bytes(raw_bytes)

            digest = hashlib.sha256(raw_bytes).hexdigest()
            items.append(
                EvalSampleItem(
                    prompt_id=case.prompt_id,
                    section=case.section,
                    seed=seed,
                    prompt=case.prompt,
                    image_path=sample_out,
                    sha256=digest,
                    width=width,
                    height=height,
                )
            )
            grid_entries.append(
                GridEntry(
                    prompt_id=case.prompt_id,
                    section=case.section,
                    seed=seed,
                    image_path=sample_out,
                )
            )

    metric_results: dict[str, Any] = {}
    grid_path: Path | None = None
    if "sample_grid" in active_metrics:
        plan = plan_grid(
            grid_entries,
            cols=len(suite.seeds) if cols is None else cols,
            cell_size=cell_size,
        )
        grid_path = resolved_dir / "grid.png"
        sheet_meta = assemble_contact_sheet(plan, grid_path)
        (resolved_dir / "grid_plan.json").write_text(
            json.dumps(plan.to_dict(), indent=2) + "\n", encoding="utf-8"
        )
        metric_results["sample_grid"] = {
            "status": "assembled",
            "width": sheet_meta["width"],
            "height": sheet_meta["height"],
            "cell_count": sheet_meta["cell_count"],
        }

    if "siglip_similarity" in active_metrics:
        if siglip is not None:
            sim = siglip.score_outputs(
                [item.image_path for item in items],
                [Path(p) for p in reference_images],
            )
            metric_results["siglip_similarity"] = sim.to_dict()
        else:
            metric_results["siglip_similarity"] = {
                "model_key": SIGLIP_LOCK_KEY,
                "lock_version": siglip_lock.get("version"),
                "score": None,
                "reference_set": f"{len(reference_images)} refs",
                "status": "stub",
            }

    record = EvalRunRecord(
        run_id=run_id,
        checkpoint=checkpoint.strip(),
        adapter_tier=adapter_tier,
        suite_id=suite.suite_id,
        suite_version=suite.version,
        suite_sha256=suite.sha256(),
        seeds=suite.seeds,
        metrics=active_metrics,
        output_dir=resolved_dir,
        grid_path=grid_path,
        items=tuple(items),
        metric_results=metric_results,
        created_at=datetime.now(UTC).isoformat(),
    )
    save_run_record(record)
    return record


def build_ledger_candidate(
    record: EvalRunRecord,
    *,
    source: str | None = None,
    license_name: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Return a human-review ledger candidate payload; never writes ledger/lock files."""
    return {
        "status": "pending_human_acceptance",
        "human_reviewed": False,
        "checkpoint": record.checkpoint,
        "adapter_tier": record.adapter_tier,
        "eval_run_id": record.run_id,
        "suite_id": record.suite_id,
        "suite_version": record.suite_version,
        "seeds": list(record.seeds),
        "metrics": list(record.metrics),
        "metric_results": dict(record.metric_results),
        "grid_path": str(record.grid_path) if record.grid_path is not None else None,
        "source": source,
        "license": license_name,
        "notes": notes,
        "target_ledger_note": (
            "Human action required after inspecting grid/blind review; "
            "eval never modifies pipeline/data/generation/models-ledger.csv or models.lock.json."
        ),
    }
