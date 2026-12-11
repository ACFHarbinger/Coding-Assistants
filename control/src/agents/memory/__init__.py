"""Hub memory, the parts both sides share (plan lane P5).

The store side (``src/agents/store/memories.py``, ``memory_links.py``, ``memory_vectors.py``,
``memory_consolidation.py``) is standard library only. The vector work (MiniLM embeddings
and the sqlite-vec ``memory_vectors`` table) runs in the memory worker,
``src/agents/workers/memory/``. Both import this package, so it stays standard library only.

| Module | Rust source |
| --- | --- |
| ``text`` | ``upsert_memory_vector``'s embedded text, f32 arithmetic, ``serde_json`` tag lists |
| ``consolidation`` | ``hub_consolidate_memories`` (the Tauri command) with an injectable summarizer |
"""

from __future__ import annotations

# crates/hub/src/store/models/embeddings.rs
VECTOR_DIMENSIONS = 384
LOCAL_EMBEDDING_MODEL = "minilm-l6-v2"
