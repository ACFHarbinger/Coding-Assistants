"""LanceDB embeddings interface (§6.4, §7.2).

One row per ``(image, model, version)``. Re-embedding is a job, not a silent
overwrite. The pin lives in ``pipeline/configs/pipeline.lock.json`` under
``lancedb``. This module does not import LanceDB and does not download weights.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class EmbeddingsNotReady(NotImplementedError):
    """LanceDB is an interface only until an embed job pins and opens an index."""


class EmbeddingsIndex(Protocol):
    def upsert(
        self, image_id: str, model: str, version: str, vector: Sequence[float]
    ) -> str: ...

    def knn(
        self, vector: Sequence[float], k: int, *, model: str, version: str
    ) -> list[tuple[str, float]]: ...


def open_index(*_args: object, **_kwargs: object) -> EmbeddingsIndex:
    """Open the SigLIP / LanceDB index. Blocked until an embed worker lands."""
    raise EmbeddingsNotReady(
        "LanceDB embeddings are an interface only in this slice: no LanceDB "
        "dependency is imported. The pin is pipeline.lock.json key 'lancedb'. "
        "Combinable kNN with tag search lands with the embed job."
    )
