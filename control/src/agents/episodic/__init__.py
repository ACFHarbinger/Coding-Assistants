"""T1 episodic memory: an append-only record of what happened (plan §6, D8 design phase 1, lane M1).

T1 holds events as their sources wrote them, so later tiers can cite them. It lives in its own
file, ``<data root>/episodic.db``, never in ``hub.db``. There is no Rust counterpart.

| Module | What it does |
| --- | --- |
| ``store`` | the database: schema, ids, inserts, cursors, full-text search, lookups |
| ``ingest`` | the five ingesters and ``ingest(...)``, the one entry point |
| ``vectors`` | embeddings through the memory worker, vector and hybrid search |
| ``seams`` | the hook later tiers (T3 salience, consolidation) attach to |

Each event has a stable key, ``<kind>:<id in the source>``, and an integer id derived from that
key, so a row does not depend on when or in which order it was ingested. Ingesting the same input
again adds nothing; a source's cursor lets the next run start where the last one stopped. A
message can be edited, so its key also carries a hash of the text T1 copies: each version is its
own event, and one key always means one text. The key does not name the source: when two
sources hold the same event (two clones of one repo share commits), the first source to ingest
it keeps it, and the other counts it as a duplicate.

Kinds and keys:

| Kind | Reads | Key |
| --- | --- | --- |
| ``ca_captures`` | ``harness_captures`` in hub.db (lane P8's transcript captures) | ``ca_captures:<row id>`` |
| ``ca_bus`` | ``bus_entries`` in hub.db | ``ca_bus:<row id>`` |
| ``ca_messages`` | ``messages`` in hub.db | ``ca_messages:<row id>:<version>`` |
| ``rp_bus`` | a Rogue Play JSONL bus file (``ci/agent/bus_event.schema.json``) | ``rp_bus:<ev-id>`` |
| ``git`` | ``git log`` of a repository | ``git:<commit sha>`` |

``<version>`` is ``ingest.message_version``: 16 hex digits of the SHA-256 of the copied fields.

Known limits:

* An edited message is only picked up by ``rescan: true`` (an edit leaves ``created_at`` alone),
  and the superseded text stays stored and searchable beside the new text.
* Capture rows are read with this lane's own SQL (``ingest.read_hub_rows``): P8 has no function
  that lists ``harness_captures`` yet. When it does, set ``ingest.capture_reader`` to it.
* ``episodic.db`` has no purge and no cross-machine sync. Events stay until the file is removed
  by hand, and each machine keeps its own file.

Out of scope (design phases 2 to 5): T3 salience, consolidation into T2, the approval queue
and the benchmark. ``seams`` is where they attach.
"""

from __future__ import annotations
