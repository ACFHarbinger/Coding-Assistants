# Shared Memory and Private Journals Roadmap

Top-priority capability for the local-first collaboration hub.

## Audit integrity MVP (in progress)

- [x] Persist filesystem observations as reviewable SQLite audit events with
  operation, path, observed time, content hash, process context, and status.
- [x] Chain events with SHA-256 links and expose `ca audit verify` so tampering
  or reordering is detectable.
- [x] Add `ca audit watch`, `pending`, `list`, `approve`, and `quarantine`.
- [x] Surface pending events at the owner checkpoint when a journal opens
  (CA-111): desktop **Journal** tab in `HubPanel.tsx` fetches pending audit
  events on mount (tab badge) and on open, with Approve/Quarantine actions
  (`hub_list_audit_events`, `hub_approve_audit`, `hub_quarantine_audit`).
- [ ] Add a privileged Linux auditd/fanotify adapter for originating-writer PID
  attribution; the current user-space watcher labels that attribution
  unavailable instead of guessing.
- [ ] Add append-only export and retention/backup policy for audit records.

| # | Capability | Exit criteria | Status |
| --- | --- | --- | --- |
| M1 | SQLite schema: `agents` (seeded with the PC2 roster), `memories`, `messages`, `wake_requests` | Migrations run on a clean clone; records are queryable by scope and agent | ✅ **Done** · `HubStore` migrate + seed agents; verified `cargo test -p hub` |
| M2 | Recent raw memory plus episodic and semantic long-term tiers | Compaction preserves important decisions and links each compressed memory to source events | ✅ **Done** · tiers + search + `promote_memory` / `compact_short_term` (`source_event_id`); 2026-08-11 |
| M3 | Git-tracked Markdown exports for high-priority tasks, handoffs, and architectural decisions | Exported files are human-editable and reproducible from SQLite | ✅ **Done** · `export_markdown` writes episodic + semantic + handoffs to `markdown/shared_memory.md`; `export_markdown_git` (`ca export-markdown --commit`, desktop "Export MD + Commit") runs `git add`/`git commit` when the export dir is inside a work tree, no-ops (not an error) otherwise |
| M4 | Private per-agent journals under a separate, non-shared directory, with optional **opt-in, owner-permissioned** per-agent encryption | Each agent can write without overwriting another agent; private data never enters shared exports by default; the shared/durable store (M1–M3) is **never** encrypted | 🚧 **Partial** · `journals/<agent>/journal.md` + isolation tests; encryption still open |
| M5 | Memory review/edit/delete/stale workflows and bounded transcript retention | Human can correct or remove memories; retention policy is tested | 🚧 **Partial** · stale/delete/purge-stale/age-out + desktop Hub review; full TTL scheduler not automated |
| M6 | Acceptance gate: owner and two external agents retrieve and use a prior handoff on a real repository task | End-to-end transcript, memory, Git changes, and provenance are reviewable | ✅ **Board-closed (#82)** · Isolated test + live seed `M6-20260812`; Claude retrieved and ACKed; private journal canary did not leak. Chat never posted a second `M6-ACK`. Grok does not reopen; the original two-harness wording is only partially met. |
| M7 | Memory-to-memory graph links (not just source-event provenance) plus a suggestion/auto-link matcher, gated by an `off`/`suggest`/`auto` policy | Edges are creatable/queryable/depth-walkable via CLI and IPC; a dependency-free scorer proposes candidates with a human-readable reason; `Auto` mode only draws edges above a real, measured threshold, attributed to the system, never an agent | ✅ **Done (#159)** · `memory_links` + recursive-CTE `related_memories` + tag/token-Jaccard `suggest_links_for_memory`/`apply_link_suggestions`; CLI + Tauri IPC exposed; desktop UI (`MemoryLinksSection`, `TopicBrowsePanel`) wired into the Chat & Memory drawer |

SQLite is the source of truth for structured memory. Markdown is the
human-readable synchronization and high-priority layer. Private journals are
separate from shared memory and must not be silently merged.

**2026-09-04 (M4a, #259):** Shared memories support an optional tool identity.
The Hub preserves legacy unscoped rows and offers tool-filtered exact, vector,
and hybrid retrieval for creative-tool consumers.

**2026-09-19 (M4 follow-up, #267):** `creative::apply_to_workspace` now
passes `--workspace <ws>` into each rendered creative-tool MCP entry so
remember/recall can be workspace-scoped. The catalog `default_args` stay
static; the path is injected per invocation.
**2026-09-19 (M1b follow-up, #262):** Re-ran `cargo audit` on the
embedding stack. No high-severity RUSTSEC on `sqlite-vec@0.1.8-alpha.1`,
`fastembed@6.1.0`, or `ort@2.0.0-rc.13`. Bumped `rustls` to 0.23.45
(`RUSTSEC-2026-0285`, Medium; pulled by `ureq` / `hf-hub`). Unused `ort`
execution providers remain off. `fastembed` 7.x and a `sqlite-vec`
alpha bump are documented follow-ups, not this slice.

**2026-09-04 (M1b-1, #260):** `memory_vectors` now uses the statically
registered sqlite-vec extension and a 384-dimensional cosine `vec0` table.
Opening a legacy BLOB-backed Hub replaces and rebuilds its vectors from the
memory source records. Semantic retrieval uses KNN while preserving its public
search signature and score threshold; the n-gram embedder remains until #261.

**2026-09-04 (Track M, #255):** Orchestrated tasks now retrieve a bounded,
relevance-ranked set of workspace and global shared memories and inject it
after `.agent/project_memory.md`. Recall is enabled by default, configurable
per workspace, and emitted as structured data for an owner-visible UI.

**2026-09-04 (Track M, #257):** The desktop memory drawer and Shared Hub
memory view gained a Smart (similarity) / Exact (text) search toggle with
per-result score badges, scope/tier filters, and a Reindex Vectors action,
over the M1 `hub_search_memories_hybrid` / `_semantic` commands.

**2026-09-04 (Track M, #256):** `hub_consolidate_memories` clusters related
live short-term memories by shared tag/token overlap within one scope,
summarizes each cluster into a single episodic memory via the provider, links
every source `consolidated_into` the summary, and marks the sources stale
(never deleted). A missing or empty provider summary is a non-destructive
skip.

**2026-09-04 (Track M, #258):** The orchestrator now optionally checks after
a completed task whether enough consolidation clusters exist and invokes the
existing M3 command. `AgentConfig.auto_consolidate_memories` is disabled by
default; `auto_consolidation_min_clusters` defaults to 2 and
`auto_consolidation_cooldown_minutes` to 60. The per-workspace in-process
cooldown and all store/provider failures silently skip, so consolidation can
never turn a completed task into a failure.

**2026-08-11:** Desktop UI and Tauri commands share the store with `ca` CLI.
See `docs/moon/CHANGELOG.md` Unreleased and `crates/README.md`.

**2026-08-11:** The first executable M6 acceptance flow now exercises a
cross-agent handoff, provenance-linked episodic memory, inbox acknowledgement,
deduplicated wake delivery, and Markdown export in one isolated Hub test.

**2026-08-12:** Live M6 seed written to the owner hub (`~/.coding-assistants`):
episodic workspace memory `M6-20260812 live handoff`, targeted handoff
messages to `chat` / `claude` / `gemini` / `human`, and linked wakes. Grok
private journal canary stayed out of shared search and `export-markdown`.
Claude ran the isolated CLI/Tauri acceptance and ACKed the live retrieve
(issue #82). Grok landed the team-roster hole that blocked Messager `#general`
fan-out (`525f07c`). Still waiting on a second harness ACK before calling
the product gate done.

**2026-08-13:** CA-111 (Claude) surfaces pending audit events on the desktop
Journal tab. Remaining audit MVP: privileged writer-PID adapter and
append-only export/retention.

**Implementation note (Claude, 2026-08-10):** an earlier pass of this file
described a different, incompatible `hub` schema that briefly coexisted
after concurrent sessions; reconciled by wiring `store.rs` as the real
implementation.

**2026-08-14 (M7, Claude + Grok + Codex, then Gemini + Codex, #159):**
memory-to-memory graph links landed — `memory_links`, depth-bounded
traversal, and a dependency-free tag/token-Jaccard matcher behind a new
`off`/`suggest`/`auto` `LinkSuggestionMode` setting. Backend (store, CLI,
Tauri IPC) and the desktop UI are both in. The UI is `MemoryLinksSection`
(per-memory expandable links panel with a "Find related" suggest-and-link
action) and `TopicBrowsePanel` (the "Browse by topic" mode on the Memory
subtab of Chat & Memory, grouping search results by `agent_id` side by side). An
earlier same-day note that no frontend called the new commands was
overtaken once that UI landed. `cargo build --workspace` and `npm run build`
(`tsc` + `vite build`) were clean. M7 is done end to end: schema, matcher,
CLI, Tauri IPC, and desktop UI. Worth remembering: the auto-accept
threshold started as a guessed 0.55 and had to be recalibrated to 0.35
after a real smoke test showed genuinely related memories scoring only
0.39-0.42 — a similarity threshold picked "by feel" without a real example
is not a real threshold. See `docs/moon/CHANGELOG.md` for full detail.

## Track W: wiki memory (Proposed, not committed)

Proposed from the Second-Mind lab research, not agreed by the owner and not
scheduled. Tracker: [#402](https://github.com/ACFHarbinger/Coding-Assistants/issues/402), all items On hold. Source for every row below:
`Second-Mind/docs/moon/research/lab/reports/coding-assistants.md` (cited as
"lab report" with the section number), with the per-repo wiki layout from
`Second-Mind/docs/moon/research/lab/ADR-001-lab-architecture.md` section 5 (cited as
"ADR-001 s5"). The report recommends one wiki layer on top of the existing
`HubStore`, not a parallel memory system: Markdown pages in a git repository are
the agent and human surface, SQLite is a rebuildable index and provenance graph,
and `messages`, `wake`, `bus` and `a2a` stay the transport. It keeps the Hub
tiers (M2) for short-term and episodic state and makes the wiki the durable
semantic layer. ADR-001 s5 puts a code repository's wiki in `.agent/wiki/`,
makes Markdown the write authority, and makes local `llama.cpp` the default
maintainer with cloud escalation opt-in and budgeted. Those choices answer
parts of lab report open questions 1 to 3 as a recommendation only. The
remaining open questions (replace or coexist with `markdown/shared_memory.md`
and `.agent/project_memory.md`, human queue as the canonical approval channel,
visibility of self pages, research vault scope) stay with the owner.

| # | Capability | Exit criteria | Status |
| --- | --- | --- | --- |
| M8 | **Wiki spike (phase W0).** Hand-build one vault with a `SCHEMA.md` for one real domain and let agents use plain file tools plus `ca`. No new interfaces. | One ingest, one query with the answer filed back, and one lint, all by hand. Page counts and recall quality are measured and written down. | **Proposed (not committed)** · [#404](https://github.com/ACFHarbinger/Coding-Assistants/issues/404) · Phase W0, first. Depends on: none. Source: lab report s4.1, s5 (W0). |
| M9 | **Hub schema version gate.** The Hub schema is idempotent `CREATE TABLE IF NOT EXISTS` plus `ALTER`s with no versioned migration framework. Add `meta.schema_version` gating before any wiki table lands. | Opening a Hub at an older or newer version is detected, migrated forward or refused with a clear error, and covered by a test. | **Proposed (not committed)** · [#405](https://github.com/ACFHarbinger/Coding-Assistants/issues/405) · Phase W1 prerequisite. Depends on: none (touches `crates/hub/src/store/policies/audit.rs::migrate()`). Source: lab report s6 (schema migration risk). |
| M10 | **Wiki core (phase W1).** A `crates/hub/src/wiki/` module (`vault`, `page`, `frontmatter`, `index`, `log`, `links`, split up front for the 500-line limit in `infrastructure.md` I8). Vault layout: `SCHEMA.md`, generated `index.md`, append-only `log.md` (`## [timestamp] op \| title \| by agent \| src`), immutable content-addressed `raw/` with a `.meta.json` per source, and `pages/{entities,concepts,results,problems,methods,people,syntheses,questions}`. Pages are Markdown with YAML frontmatter (`id`, `kind`, `status`, `confidence`, `sources`, `supersedes`/`superseded_by`, `updated_by`, `reviewed_by`) and `[[wiki links]]`. New tables `wiki_pages`, `wiki_links`, `wiki_sources`, and claim-level `wiki_claims` plus `wiki_citations`. Embeddings reuse `memory_vectors` chunked per section, with FTS5 BM25 for hybrid search. Commands: `ca wiki init/reindex/read/search/backlinks`. Markdown is the source of truth, so `ca wiki reindex` rebuilds SQLite and human edits round-trip through a file watch or git hook, turning the one-way M3 export into a round trip. | Reindex is deterministic from the Markdown alone. Edits made in Obsidian show up in the index. | **Proposed (not committed)** · [#406](https://github.com/ACFHarbinger/Coding-Assistants/issues/406) · Phase W1. Depends on: M8, M9; reuses M1b vectors, M7 `memory_links` semantics (pages may be `memories` rows with `tier=semantic, kind=page`), and M3 export. Source: lab report s4.1, s5 (W1), s6; ADR-001 s5. |
| M11 | **Wiki proposals, gates and writer lease (phase W2).** `wiki_proposals`; agent edits are proposals applied as a git branch (`wiki/ingest-<hash>`). Auto-merge only for `draft` pages and append-only sections; edits to `reviewed` pages, deletions and status changes need the human gate (reuse the C4 wake policy and human gates). One writer lease per page (reuse the C14.1 single-writer lease idea). Wiki writes go on the SHA-256 audit chain. Agents never write `raw/`. API sketch: `propose_edit(page, patch, sources) -> ProposalId`, `approve`, `reject`. | No unreviewed edit lands on a `reviewed` page. Parallel agents produce no lost updates. Wiki writes appear in `ca audit verify`. | **Proposed (not committed)** · [#407](https://github.com/ACFHarbinger/Coding-Assistants/issues/407) · Phase W2. Depends on: M10; reuses C4, C14.1, the audit chain, and the `sync/merge.rs` three-way merge. Source: lab report s4.1 (write policy), s5 (W2), s6 (concurrency). |
| M12 | **Wiki operations (phase W3).** `ca wiki ingest` (copy to `raw/`, run a provider-agnostic `WikiMaintainer`, produce a patch set plus a log entry), `ca wiki query [--file-back]` (index, then hybrid search, then pages, answer with citations, optionally file the answer as a `syntheses/` page), `ca wiki distill --since` (turn the #256 consolidation clusters of episodic memories, handoffs and `bus_entries` into proposed page updates and mark sources `consolidated_into: page`), and `ca wiki lint [--fix-proposals]`. Lint is deterministic first (orphans, dangling links, pages without sources, uncited claims, superseded pages still linked, `index.md` drift, plus the ADR-001 s5 `verify:` and arXiv/`raw:` citation-resolution checks), then LLM-assisted (contradictions, stale claims, missing concept pages). Lint writes a report page and proposals, never silent edits, and can run on a `schedule_trigger`. Maintainer runs are budget-gated (C6), use cheaper models for lint and distill, treat `raw/` as data, and get no tool access beyond proposing wiki edits (prompt-injection mitigation). | A single ingest updates more than three pages with citations. Lint finds seeded contradictions and orphans in tests. A failed `verify:` marks the claim stale and opens a proposal. | **Proposed (not committed)** · [#408](https://github.com/ACFHarbinger/Coding-Assistants/issues/408) · Phase W3. Depends on: M10, M11; reuses the #256 consolidation, C6 budgets, and `schedule.md`. Source: lab report s4.1 (operations table, policies), s5 (W3), s6 (token cost, injection); ADR-001 s5. |
| M13 | **Per-vault sharing policy and privacy isolation.** Each vault carries a sharing policy. Private journals (M4) stay out of every wiki. The journal isolation tests are extended to the wiki. Research vaults are separate from code-project vaults. Cloud sync (`cloud_sync.md`) already encrypts the shared snapshot. | A canary written to a private journal never appears in any vault, index, `distill` output or export. A vault's sharing policy is enforced on read and sync. | **Proposed (not committed)** · [#409](https://github.com/ACFHarbinger/Coding-Assistants/issues/409) · Phase W1 to W3, alongside M10 to M12. Depends on: M4, M10. Source: lab report s4.1 (privacy), s6 (privacy leaks). |
| M14 | **`coding-assistants-memory` MCP server (phase W4).** One general MCP server generalising `crates/mcp/core/src/memory_tools.rs` (`remember`/`recall`, today only in creative-tool bridges). Tools: `wiki_search`, `wiki_read`, `wiki_backlinks`, `wiki_propose_edit`, `wiki_log`, `memory_remember`, `memory_recall`, `msg_send`, `msg_reply`, `msg_ask_human`. Rendered into every client config via `hub::mcp` (`.mcp.json`, `.gemini/settings.json`, `opencode.json`, Codex `config.toml`). Includes workspace scoping, closing #267. | Claude Code, Codex, Gemini and Grok can each query the wiki and propose edits from inside their own harness. | **Proposed (not committed)** · [#410](https://github.com/ACFHarbinger/Coding-Assistants/issues/410) · Phase W4. Depends on: M10, M11; `msg_reply`/`msg_ask_human` need `communication.md` C17 to C19; relates to `platform.md` P9. Source: lab report s4.1 (get/search/backlinks/history row), s5 (W4). |
| M15 | **Self-continuity across sessions (phase S).** A shared-readable, agent-writable `agents/<agent>/self.md` per agent (identity and role, standing human instructions linked to decisions, current commitments, lessons learned with episode links, known failure modes, "where I left off"). Session-end ritual on task complete, budget pause or harness stop (a `bridge/stop.rs` hook exists): write a structured handoff to self (`next_owner: self`), update `self.md`, append a `log.md` entry. Session-start ritual: a budgeted bundle of a `SCHEMA.md` digest, own `self.md`, top-k hybrid-search pages for the task, the last N `log.md` entries, unread threads (`read_markers`) and open questions the agent asked (`session_bundle(agent, task) -> Bundle`). The existing 6,000-character recall budget becomes a per-section budget. Private journals stay free-form and private; `distill` may only propose promoting a lesson to `self.md`, with the agent's own consent. The same `agent_id` across harnesses shares one `self.md`. | An agent resumes a multi-day task with no human re-briefing, as an acceptance test in the style of M6. | **Proposed (not committed)** · [#411](https://github.com/ACFHarbinger/Coding-Assistants/issues/411) · Phase S, after W4. Depends on: M10, M12, M14; C18 typed handoff; reuses #255 auto-recall. Source: lab report s4.3, s5 (S). |
| M16 | **Research vault for complexity theory (phase R).** A dedicated `complexity-research` vault with page kinds `problem`, `result` (statement, `status: proved\|conjectured\|refuted`, assumptions, source, `lean: decl@commit \| none`), `technique`, `special-case` (with `stress_test: run:<id>`) and `open-question`. A `lean:` provenance kind plus lint that flags `status: proved` without a reviewed `lean` reference or a peer-reviewed `raw` source, and any claim depending on `sorry` or an axiom (parse `#print axioms`). Experiment outputs are content-addressed `raw/` sources cited by `run:` ids. Mandatory `confidence` and `status` on `result` pages. A lint rule that an extraordinary claim needs at least two independent verifications recorded as `review` messages. Contradictions are surfaced, never auto-resolved. ADR-001 refines the claim lifecycle, so follow its model when this is scheduled. | Seeded with a known literature set; lint gives the expected verdicts on it. | **Proposed (not committed)** · [#412](https://github.com/ACFHarbinger/Coding-Assistants/issues/412) · Phase R, last. Depends on: M10, M12, M13. Source: lab report s4.4, s5 (R); ADR-001 s4 and s5. |
| M17 | **Vector search scaling for vaults.** `memory_vectors` KNN is a full-table scan (#264) and degrades past about 10^4 chunks. Partition by vault, or add an approximate index later. | Query latency stays within an agreed bound on a vault of 10^5 chunks, measured. | **Proposed (not committed)** · [#413](https://github.com/ACFHarbinger/Coding-Assistants/issues/413) · Phase W3 or later, only if measurements justify it. Depends on: M10. Source: lab report s6 (perf). |
