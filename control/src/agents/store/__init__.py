"""The hub.db store: a stdlib ``sqlite3`` port of ``crates/hub/src/store`` (plan lane P4).

``open_hub()`` opens (creating and migrating on first use) ``<data root>/hub.db`` and
returns a ``Hub``; the family modules (``agents``, ``workspaces``, ...) take that ``Hub``.
Open one per request or thread and close it (``with open_hub() as hub: ...``).

| Module | Rust source |
| --- | --- |
| ``hub`` | ``HubStore::open``, ``migrate``, the schema-version gate |
| ``schema`` | every ``CREATE`` and soft ``ALTER``, verbatim; ``add_memory_vectors`` |
| ``seed`` | identities, roster, built-in channels, ``cto`` and starter roles |
| ``audit`` | ``insert_audit_event``, settings audit rows, ``verify_audit_chain`` |
| ``agents`` | agent records, cards, display name, team role, ``register_agent`` |
| ``oversight`` | ``effective_oversight_role`` (read side) |
| ``workspaces`` | saved workspaces and the work-session link |
| ``sync_lock`` | ``ensure_mutable`` (the cloud-sync lock, read side) |
| ``clock``, ``jsontext``, ``text`` | chrono timestamps, serde_json text, Rust ``str`` rules |

A hub.db created here has no ``memory_vectors`` (vec0) and no ``meta.embedding_model``;
the memory worker adds both (``schema.add_memory_vectors``).
"""

from __future__ import annotations

from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub, open_hub

__all__ = ["Hub", "StoreError", "open_hub"]
