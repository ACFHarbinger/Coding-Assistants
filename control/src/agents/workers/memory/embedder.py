"""Text to a 384-float vector: fastembed's AllMiniLML6V2, or the Rust test stub.

MiniLM must match fastembed exactly (plan section 10, ``fixtures/golden/vectors``): truncate
at min(512, ``tokenizer_config.model_max_length``) = 256 tokens, no padding (one text per
call), ``token_type_ids`` all zero, no query or passage prefix, mean-pool
``last_hidden_state`` with the attention mask, then ``v / (||v||_2 + 1e-12)``.

Like fastembed, ``tokenizer_config.json`` is required: without it the limit would fall back
to 512 and long texts would embed differently from Rust.
"""

from __future__ import annotations

import json
import math
import threading
from pathlib import Path

import numpy as np

from src.agents.memory import VECTOR_DIMENSIONS
from src.agents.memory.text import f32, is_alphanumeric
from src.agents.store.text import trim
from src.shared.errors import JobError

FASTEMBED_REPO_DIR = "models--Qdrant--all-MiniLM-L6-v2-onnx"
REQUIRED_FILES = ("model.onnx", "tokenizer.json", "tokenizer_config.json")
MAX_LENGTH = 512  # fastembed's TextEmbedding default
UNAVAILABLE = "local MiniLM embedding unavailable"


def _snapshot_dir(model_dir: Path) -> Path | None:
    """The directory holding ``model.onnx``: the dir itself, or the fastembed cache snapshot."""
    if all((model_dir / name).is_file() for name in REQUIRED_FILES):
        return model_dir
    repo = model_dir / FASTEMBED_REPO_DIR
    snapshots = repo / "snapshots"
    ref = repo / "refs" / "main"
    candidates: list[Path] = []
    if ref.is_file():
        candidates.append(snapshots / ref.read_text(encoding="utf-8").strip())
    if snapshots.is_dir():
        candidates.extend(sorted(p for p in snapshots.iterdir() if p.is_dir()))
    for candidate in candidates:
        if all((candidate / name).is_file() for name in REQUIRED_FILES):
            return candidate
    return None


def _max_length(config: Path) -> int:
    """fastembed's truncation: min(512, ``model_max_length``), which it requires."""
    try:
        declared = json.loads(config.read_text(encoding="utf-8")).get("model_max_length")
    except (OSError, ValueError, AttributeError) as exc:
        raise JobError(f"{UNAVAILABLE}: unreadable tokenizer_config.json ({type(exc).__name__})", 503) from exc
    if isinstance(declared, bool) or not isinstance(declared, (int, float)) or declared < 1:
        raise JobError(f"{UNAVAILABLE}: tokenizer_config.json has no usable model_max_length", 503)
    return int(min(MAX_LENGTH, declared))


class MiniLM:
    """One ONNX session and tokenizer. ``embed`` is serialised; the session is not shared."""

    def __init__(self, model_dir: Path) -> None:
        snapshot = _snapshot_dir(model_dir)
        if snapshot is None:
            raise JobError(f"{UNAVAILABLE}: model files not found, need {', '.join(REQUIRED_FILES)} "
                           "(set CA_MEMORY_MODEL_DIR)", 503)
        self.max_length = _max_length(snapshot / "tokenizer_config.json")
        try:
            import onnxruntime
            from tokenizers import Tokenizer

            self.tokenizer = Tokenizer.from_file(str(snapshot / "tokenizer.json"))
            self.tokenizer.enable_truncation(self.max_length)
            self.tokenizer.no_padding()
            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = 1  # deterministic sums, and polite on a shared machine
            options.inter_op_num_threads = 1
            self.session = onnxruntime.InferenceSession(
                str(snapshot / "model.onnx"), options, providers=["CPUExecutionProvider"])
        except JobError:
            raise
        except Exception as exc:  # noqa: BLE001 — a broken model file is the same outage
            raise JobError(f"{UNAVAILABLE}: {type(exc).__name__}", 503) from exc
        self.inputs = {item.name for item in self.session.get_inputs()}
        self._lock = threading.Lock()

    def embed(self, text: str) -> list[float]:
        with self._lock:
            encoding = self.tokenizer.encode(text)
            ids = np.array([encoding.ids], dtype=np.int64)
            mask = np.array([encoding.attention_mask], dtype=np.int64)
            feeds = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.inputs:
                feeds["token_type_ids"] = np.zeros_like(ids)
            hidden = self.session.run(None, feeds)[0]
        weights = mask[..., None].astype(np.float32)
        pooled = (hidden * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), np.float32(1e-9))
        vector = pooled[0].astype(np.float32)
        vector = vector / (np.float32(np.linalg.norm(vector)) + np.float32(1e-12))
        if vector.shape != (VECTOR_DIMENSIONS,):
            raise JobError(f"local MiniLM returned {vector.shape[-1]} dimensions "
                           f"(expected {VECTOR_DIMENSIONS})", 500)
        return [float(x) for x in vector.astype(np.float32)]


# ---------------------------------------------------------------------------- test stub


def _fnv1a(data: bytes) -> int:
    value = 0xCBF29CE484222325
    for byte in data:
        value = ((value ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def _ascii_lower(word: str) -> str:
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in word)


class TestHash:
    """``embeddings_test_support::compute_embedding``, in f32 arithmetic.

    Rust adds the features in ``HashMap`` order; this adds them in first-seen order. The
    order only matters when three or more features share a bucket.
    """

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * VECTOR_DIMENSIONS
        cleaned = trim(text)
        if not cleaned:
            return vector
        words: list[str] = []
        current: list[str] = []
        for c in cleaned:
            if is_alphanumeric(c) or c in "_-":
                current.append(c)
            elif current:
                words.append(_ascii_lower("".join(current)))
                current = []
        if current:
            words.append(_ascii_lower("".join(current)))
        features: dict[str, float] = {}

        def add(name: str, amount: float) -> None:
            features[name] = f32(features.get(name, 0.0) + amount)

        for index, word in enumerate(words):
            add(f"w:{word}", 1.0)
            chars = list(word)
            for width in (3, 4):
                for start in range(len(chars) - width + 1):
                    add(f"c{width}:{''.join(chars[start:start + width])}", 0.5 if width == 3 else 0.75)
            if index + 1 < len(words):
                add(f"b:{word}_{words[index + 1]}", 1.25)
        floor = f32(0.1)
        for name, count in features.items():
            digest = _fnv1a(name.encode("utf-8"))
            sign = 1.0 if (digest >> 32) & 1 == 0 else -1.0
            weight = max(f32(1.0 + f32(math.log(count))), floor)
            bucket = digest % VECTOR_DIMENSIONS
            vector[bucket] = f32(vector[bucket] + f32(sign * weight))
        total = 0.0
        for value in vector:
            total = f32(total + f32(value * value))
        norm = f32(math.sqrt(total))
        if norm > 1e-6:
            vector = [f32(value / norm) for value in vector]
        return vector


# ---------------------------------------------------------------------------- choosing one

_CACHE: dict[tuple[str, str], object] = {}
_CACHE_LOCK = threading.Lock()


def embedder_for(params: dict) -> MiniLM | TestHash:
    """The embedder a request names (``embedder``, ``model_dir``), loaded once per process."""
    kind = params.get("embedder") or "minilm"
    if kind == "test-hash":
        return TestHash()
    if kind != "minilm":
        raise JobError(f"unknown embedder {kind!r}", 400)
    model_dir = params.get("model_dir")
    if not isinstance(model_dir, str) or not model_dir:
        raise JobError("model_dir must be a non-empty string", 400)
    key = (kind, model_dir)
    with _CACHE_LOCK:
        found = _CACHE.get(key)
        if found is None:
            found = MiniLM(Path(model_dir))  # a failure is not cached: the model may appear later
            _CACHE[key] = found
        return found  # type: ignore[return-value]
