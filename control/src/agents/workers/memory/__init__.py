"""The memory worker: MiniLM embeddings and the sqlite-vec ``memory_vectors`` table (lane P5).

Runs under the repo ``.venv`` (onnxruntime, tokenizers, numpy, sqlite-vec); the control server
reaches it through ``src.agents.store.memory_vectors``. Methods, one JSON request each:

| Method | Params | Result |
| --- | --- | --- |
| ``embed`` | ``text``, embedder | 384 floats (the f32 values) |
| ``upsert`` | ``db``, ``memory_id``, ``text``, embedder | ``null`` |
| ``knn`` | ``db``, ``vector`` | ``[[memory_id, distance], ...]``, nearest first, over every row |
| ``reindex`` | ``db``, embedder | how many memories had no vector and got one |
| ``ensure`` | ``db``, embedder | ``{"rebuilt": n or null}`` |

"embedder" is two params: ``model_dir`` (the fastembed cache directory, or a directory holding
``model.onnx``, ``tokenizer.json`` and ``tokenizer_config.json``) and ``embedder``: ``minilm`` (the default) or
``test-hash``, a port of the Rust ``cfg(test)`` hashing stub that the ``store_memory`` golden
fixtures were recorded with. Only tests select ``test-hash``.

Every call with a ``db`` first does what ``HubStore::open`` does for vectors: it creates
``memory_vectors`` (``schema.add_memory_vectors``) and, when ``meta.embedding_model`` is not
``minilm-l6-v2``, deletes every vector, re-embeds every memory and writes the marker. A failed
rebuild leaves the marker unset, so the next call tries again, as Rust does.

A missing model is a 503: ``local MiniLM embedding unavailable: ...``.
"""
