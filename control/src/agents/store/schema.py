"""The hub.db schema, copied verbatim from the Rust store (``SCHEMA_VERSION = 3``).

SQLite keeps each ``CREATE`` statement's text in ``sqlite_master.sql`` exactly as written
(and appends a column there on ``ALTER TABLE ... ADD COLUMN``), so these strings keep the
Rust source's whitespace and run in the Rust order. Do not reformat them:
``test_store_schema`` compares ``sqlite_master`` with ``fixtures/golden/schema/tables.json``.

Not here: ``memory_vectors`` (vec0). See ``add_memory_vectors``.
"""

from __future__ import annotations

import sqlite3

SCHEMA_VERSION = 3


# crates/hub/src/store/policies/audit.rs, HubStore::migrate
MAIN = r"""
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY NOT NULL,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agents (
                id TEXT PRIMARY KEY NOT NULL,
                display_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                card_json TEXT,
                team_member INTEGER NOT NULL DEFAULT 0,
                role TEXT,
                custom_display_name INTEGER NOT NULL DEFAULT 0,
                animated_avatar INTEGER NOT NULL DEFAULT 0,
                vtuber_character TEXT
            );

            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY NOT NULL,
                scope TEXT NOT NULL,
                workspace_path TEXT,
                tier TEXT NOT NULL,
                agent_id TEXT,
                title TEXT,
                body TEXT NOT NULL,
                tags_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                stale INTEGER NOT NULL DEFAULT 0,
                source_event_id TEXT,
                tool TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_memories_scope_tier
                ON memories(scope, tier, stale);
            CREATE INDEX IF NOT EXISTS idx_memories_workspace
                ON memories(workspace_path);

            CREATE TABLE IF NOT EXISTS memory_links (
                id TEXT PRIMARY KEY NOT NULL,
                from_memory_id TEXT NOT NULL,
                to_memory_id TEXT NOT NULL,
                relation TEXT,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(from_memory_id) REFERENCES memories(id) ON DELETE CASCADE,
                FOREIGN KEY(to_memory_id) REFERENCES memories(id) ON DELETE CASCADE,
                CHECK (from_memory_id != to_memory_id)
            );

            CREATE INDEX IF NOT EXISTS idx_memory_links_from
                ON memory_links(from_memory_id);
            CREATE INDEX IF NOT EXISTS idx_memory_links_to
                ON memory_links(to_memory_id);

            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY NOT NULL,
                from_agent TEXT NOT NULL,
                to_agent TEXT NOT NULL,
                workspace_path TEXT,
                task_id TEXT,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                subject TEXT,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                acked_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_messages_to_status
                ON messages(to_agent, status, created_at);

            CREATE TABLE IF NOT EXISTS wake_requests (
                id TEXT PRIMARY KEY NOT NULL,
                target_agent TEXT NOT NULL,
                message_id TEXT,
                reason TEXT,
                status TEXT NOT NULL,
                requires_human_gate INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_wake_target_status
                ON wake_requests(target_agent, status);

            CREATE TABLE IF NOT EXISTS work_sessions (
                id TEXT PRIMARY KEY NOT NULL,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS work_session_members (
                session_id TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY(session_id, agent_id),
                FOREIGN KEY(session_id) REFERENCES work_sessions(id) ON DELETE CASCADE,
                FOREIGN KEY(agent_id) REFERENCES agents(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY NOT NULL,
                title TEXT NOT NULL,
                workspace_path TEXT,
                status TEXT NOT NULL,
                step_index INTEGER NOT NULL DEFAULT 0,
                steps_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_message_id TEXT,
                output_watermark_id TEXT,
                attempts_json TEXT NOT NULL DEFAULT '{}',
                open_agents_json TEXT NOT NULL DEFAULT '[]',
                pending_agents_json TEXT NOT NULL DEFAULT '[]',
                max_parallel INTEGER NOT NULL DEFAULT 4,
                require_human_approval INTEGER NOT NULL DEFAULT 1
            );

            CREATE INDEX IF NOT EXISTS idx_tasks_status
                ON tasks(status, updated_at);

            CREATE TABLE IF NOT EXISTS agent_budgets (
                agent_id TEXT PRIMARY KEY NOT NULL,
                limit_units REAL NOT NULL,
                spent_units REAL NOT NULL DEFAULT 0,
                paused INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_metrics (
                agent_id TEXT PRIMARY KEY NOT NULL,
                lines_written INTEGER NOT NULL DEFAULT 0,
                tokens_used INTEGER NOT NULL DEFAULT 0,
                tokens_cached INTEGER NOT NULL DEFAULT 0,
                provider_calls INTEGER NOT NULL DEFAULT 0,
                output_chars INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_events (
                id TEXT PRIMARY KEY NOT NULL,
                root_path TEXT NOT NULL,
                path TEXT NOT NULL,
                operation TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                process_json TEXT NOT NULL,
                content_hash TEXT,
                previous_hash TEXT,
                event_hash TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'pending'
            );

            CREATE INDEX IF NOT EXISTS idx_audit_status_time
                ON audit_events(status, observed_at);

            CREATE TABLE IF NOT EXISTS tagged_send_outcomes (
                id TEXT PRIMARY KEY NOT NULL,
                subject TEXT NOT NULL,
                from_agent TEXT NOT NULL,
                to_agent TEXT NOT NULL,
                is_task INTEGER NOT NULL DEFAULT 0,
                is_wake INTEGER NOT NULL DEFAULT 0,
                accepted INTEGER NOT NULL,
                enrolled INTEGER NOT NULL DEFAULT 0,
                wake_requested INTEGER NOT NULL DEFAULT 0,
                reason TEXT,
                policy_decision TEXT,
                message_id TEXT,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_tagged_send_outcomes_subject
                ON tagged_send_outcomes(subject, created_at);

            CREATE TABLE IF NOT EXISTS message_recipient_sets (
                subject TEXT PRIMARY KEY NOT NULL,
                session_id TEXT,
                recipient_ids_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS harness_captures (
                id TEXT PRIMARY KEY NOT NULL,
                harness TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                session_id TEXT,
                content_hash TEXT NOT NULL,
                message_id TEXT,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(harness, agent_id, session_id, content_hash)
            );

            CREATE INDEX IF NOT EXISTS idx_harness_captures_session
                ON harness_captures(session_id, created_at);

            CREATE TABLE IF NOT EXISTS chat_channels (
                id TEXT PRIMARY KEY NOT NULL,
                name TEXT NOT NULL,
                topic TEXT,
                builtin INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                deleted_at TEXT
            );

            CREATE TABLE IF NOT EXISTS read_markers (
                agent_id TEXT NOT NULL,
                scope TEXT NOT NULL,
                last_read_at TEXT NOT NULL,
                PRIMARY KEY (agent_id, scope)
            );

            CREATE INDEX IF NOT EXISTS idx_read_markers_scope
                ON read_markers(scope);

            CREATE TABLE IF NOT EXISTS attachments (
                id TEXT PRIMARY KEY NOT NULL,
                filename TEXT NOT NULL,
                mime TEXT NOT NULL,
                byte_size INTEGER NOT NULL,
                relative_path TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS roles (
                id TEXT PRIMARY KEY NOT NULL,
                display_name TEXT NOT NULL,
                is_builtin INTEGER NOT NULL DEFAULT 0,
                daily_ungated_quota INTEGER,
                max_broadcast_recipients INTEGER,
                can_archive_messages INTEGER NOT NULL DEFAULT 0,
                can_update_agent_roles INTEGER NOT NULL DEFAULT 0,
                can_allocate_tasks INTEGER NOT NULL DEFAULT 0,
                responsibilities_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_role_assignments (
                agent_id TEXT NOT NULL,
                role_id TEXT NOT NULL,
                assigned_at TEXT NOT NULL,
                PRIMARY KEY (agent_id, role_id),
                FOREIGN KEY(role_id) REFERENCES roles(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_agent_role_assignments_role
                ON agent_role_assignments(role_id);

            CREATE TABLE IF NOT EXISTS role_provider_defaults (
                provider TEXT NOT NULL,
                workspace_path TEXT NOT NULL DEFAULT '',
                role_id TEXT NOT NULL,
                PRIMARY KEY (provider, workspace_path),
                FOREIGN KEY(role_id) REFERENCES roles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS gate_quota_usage (
                agent_id TEXT NOT NULL,
                usage_date TEXT NOT NULL,
                ungated_sends_used INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (agent_id, usage_date)
            );

            CREATE TABLE IF NOT EXISTS pending_gate_approvals (
                id TEXT PRIMARY KEY NOT NULL,
                subject TEXT NOT NULL,
                from_agent TEXT NOT NULL,
                to_agents_json TEXT NOT NULL,
                is_task INTEGER NOT NULL DEFAULT 0,
                is_wake INTEGER NOT NULL DEFAULT 0,
                body TEXT NOT NULL,
                workspace_path TEXT,
                task_id TEXT,
                session_id TEXT,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                resolved_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_pending_gate_approvals_status
                ON pending_gate_approvals(status, created_at);

            CREATE TABLE IF NOT EXISTS harness_session_registrations (
                harness TEXT NOT NULL,
                workspace TEXT NOT NULL,
                disk_session_id TEXT NOT NULL,
                leader_socket TEXT,
                registered_at TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'observed',
                state TEXT NOT NULL DEFAULT 'ready',
                managed_pid INTEGER,
                writer_owner TEXT,
                writer_acquired_at TEXT,
                PRIMARY KEY (harness, workspace)
            );

            CREATE TABLE IF NOT EXISTS linked_account (
                owner TEXT NOT NULL,
                provider TEXT NOT NULL,
                external_label TEXT,
                connection_kind TEXT NOT NULL CHECK (connection_kind IN ('oauth_device', 'vendor_cli_login')),
                linked_at INTEGER NOT NULL,
                token_ref TEXT,
                PRIMARY KEY (owner, provider)
            );
            """

# crates/hub/src/store/board.rs, ensure_board_tables
BOARD = r"""
            CREATE TABLE IF NOT EXISTS board_internal_tasks (
                id TEXT PRIMARY KEY NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL,
                assignees_json TEXT NOT NULL DEFAULT '[]',
                labels_json TEXT NOT NULL DEFAULT '[]',
                deadline TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS board_overlays (
                issue_number INTEGER PRIMARY KEY NOT NULL,
                assignees_json TEXT NOT NULL DEFAULT '[]',
                deadline TEXT
            );
            CREATE TABLE IF NOT EXISTS board_github_cache (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                fetched_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );
            """

# crates/hub/src/store/branch_links.rs, ensure_branch_link_table
BRANCH_LINKS = r"""
            CREATE TABLE IF NOT EXISTS branch_issue_links (
                workspace TEXT NOT NULL,
                branch TEXT NOT NULL,
                issue_number INTEGER NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (workspace, branch)
            );
            """

# crates/hub/src/store/workspaces.rs, ensure_workspaces_table
WORKSPACES = r"""
            CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY NOT NULL,
                name TEXT NOT NULL,
                path TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            );
            """

# crates/hub/src/store/bus_entries.rs, ensure_bus_entries_table
BUS_ENTRIES = r"""
            CREATE TABLE IF NOT EXISTS bus_entries (
                id TEXT PRIMARY KEY NOT NULL,
                agent TEXT NOT NULL,
                topic TEXT NOT NULL DEFAULT 'log',
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                issue_ref TEXT,
                task_id TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_bus_entries_created ON bus_entries(created_at);
            CREATE INDEX IF NOT EXISTS idx_bus_entries_agent_created ON bus_entries(agent, created_at);
            CREATE INDEX IF NOT EXISTS idx_bus_entries_topic_created ON bus_entries(topic, created_at);
            """

# crates/hub/src/store/schedule/schema.rs, ensure_schedule_tables
SCHEDULE = r"""
            CREATE TABLE IF NOT EXISTS scheduled_tasks (
                id TEXT PRIMARY KEY NOT NULL,
                name TEXT NOT NULL,
                instruction TEXT NOT NULL,
                target_json TEXT NOT NULL,
                workspace TEXT NOT NULL,
                fire_at TEXT NOT NULL,
                repeat_interval_secs INTEGER,
                response_timeout_secs INTEGER NOT NULL DEFAULT 3600,
                gate_criteria_json TEXT NOT NULL DEFAULT '[]',
                gate_combinator TEXT NOT NULL DEFAULT 'all',
                budget_json TEXT NOT NULL DEFAULT '{}',
                max_attempts INTEGER NOT NULL,
                deadline TEXT,
                status TEXT NOT NULL,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_fired_at TEXT,
                next_fire_at TEXT,
                attempts INTEGER NOT NULL DEFAULT 0,
                token_baseline_json TEXT NOT NULL DEFAULT '{}',
                handoff_metadata_json TEXT,
                context_filter TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_scheduled_tasks_due
                ON scheduled_tasks(status, next_fire_at);
            CREATE TABLE IF NOT EXISTS scheduled_dispatch_outbox (
                id TEXT PRIMARY KEY NOT NULL,
                schedule_id TEXT NOT NULL,
                attempt INTEGER NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                delivered_at TEXT,
                UNIQUE(schedule_id, attempt),
                FOREIGN KEY(schedule_id) REFERENCES scheduled_tasks(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_scheduled_outbox_pending
                ON scheduled_dispatch_outbox(schedule_id, attempt);
            CREATE TABLE IF NOT EXISTS scheduled_dispatch_recipients (
                schedule_id TEXT NOT NULL,
                attempt INTEGER NOT NULL,
                to_agent TEXT NOT NULL,
                message_id TEXT,
                claimed_at TEXT NOT NULL,
                PRIMARY KEY (schedule_id, attempt, to_agent)
            );
            """

# The ALTERs ensure_schedule_tables runs right after SCHEDULE; errors are ignored.
SCHEDULE_ALTERS = (
    "ALTER TABLE scheduled_tasks ADD COLUMN pending_gate_json TEXT",
    "ALTER TABLE scheduled_tasks ADD COLUMN handoff_metadata_json TEXT",
    "ALTER TABLE scheduled_tasks ADD COLUMN context_filter TEXT",
)

# crates/hub/src/store/guardrails.rs, ensure_guardrail_table
GUARDRAILS = r"""
            CREATE TABLE IF NOT EXISTS guardrail_rules (
                id TEXT PRIMARY KEY NOT NULL,
                name TEXT NOT NULL,
                workspace_path TEXT,
                stage TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'blocking',
                spec_json TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_guardrail_rules_scope
                ON guardrail_rules(stage, workspace_path, created_at);
            """

# Soft migrations in HubStore::migrate, in order; a duplicate column error is ignored.
ALTERS = (
    "ALTER TABLE messages ADD COLUMN context_body TEXT",
    "ALTER TABLE agents ADD COLUMN card_json TEXT",
    "ALTER TABLE agents ADD COLUMN team_member INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE agents ADD COLUMN avatar_attachment_id TEXT",
    "ALTER TABLE agents ADD COLUMN role TEXT",
    "ALTER TABLE agents ADD COLUMN oversight_role TEXT",
    "ALTER TABLE agents ADD COLUMN custom_display_name INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE agents ADD COLUMN animated_avatar INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE agents ADD COLUMN vtuber_character TEXT",
    "ALTER TABLE tasks ADD COLUMN attempts_json TEXT NOT NULL DEFAULT '{}'",
    "ALTER TABLE tasks ADD COLUMN open_agents_json TEXT NOT NULL DEFAULT '[]'",
    "ALTER TABLE tasks ADD COLUMN pending_agents_json TEXT NOT NULL DEFAULT '[]'",
    "ALTER TABLE tasks ADD COLUMN max_parallel INTEGER NOT NULL DEFAULT 4",
    "ALTER TABLE tasks ADD COLUMN require_human_approval INTEGER NOT NULL DEFAULT 1",
    "ALTER TABLE tasks ADD COLUMN output_watermark_id TEXT",
    "ALTER TABLE tagged_send_outcomes ADD COLUMN policy_decision TEXT",
    "ALTER TABLE harness_session_registrations ADD COLUMN mode TEXT NOT NULL DEFAULT 'observed'",
    "ALTER TABLE harness_session_registrations ADD COLUMN state TEXT NOT NULL DEFAULT 'ready'",
    "ALTER TABLE harness_session_registrations ADD COLUMN managed_pid INTEGER",
    "ALTER TABLE harness_session_registrations ADD COLUMN writer_owner TEXT",
    "ALTER TABLE harness_session_registrations ADD COLUMN writer_acquired_at TEXT",
    "ALTER TABLE memories ADD COLUMN tool TEXT",
    "ALTER TABLE work_sessions ADD COLUMN workspace_id TEXT",
)

# HubStore::migrate: mark agents renamed before custom_display_name existed. Errors ignored.
CUSTOM_NAME_FIX = """UPDATE agents SET custom_display_name = 1
             WHERE id IN (
                 SELECT substr(path, 7, length(path) - 19)
                 FROM audit_events
                 WHERE path LIKE 'agent.%.display_name' AND operation LIKE 'rename:%'
             )"""

# crates/hub/src/store/policies/provider_usage.rs. Rust creates it on first use; Python
# creates it on open so a new hub.db has all 36 plain tables at once.
SPEND_KEYS = """CREATE TABLE IF NOT EXISTS harness_spend_keys (
                usage_key TEXT PRIMARY KEY NOT NULL,
                created_at TEXT NOT NULL
            )"""


# Everything vec0 owns. A hub.db created here lacks these until the memory worker runs
# ``add_memory_vectors``; ``sqlite_sequence`` exists only because two vec0 shadow tables
# use AUTOINCREMENT.
VEC0_TABLES = frozenset(
    {
        "memory_vectors",
        "memory_vectors_auxiliary",
        "memory_vectors_chunks",
        "memory_vectors_info",
        "memory_vectors_rowids",
        "memory_vectors_vector_chunks00",
        "sqlite_sequence",
    }
)

# The Rust statement, kept for the memory worker. Stdlib sqlite3 cannot run it.
MEMORY_VECTORS = """
                DROP TABLE IF EXISTS memory_vectors;
                CREATE VIRTUAL TABLE memory_vectors USING vec0(
                    embedding float[384] distance_metric=cosine,
                    +memory_id TEXT
                );
                """


def _soft(conn: sqlite3.Connection, sql: str) -> None:
    """Run one soft-migration statement; Rust ignores its error (e.g. a duplicate column)."""
    try:
        conn.execute(sql)
    except sqlite3.DatabaseError:
        pass


def create_tables(conn: sqlite3.Connection) -> None:
    """Every CREATE and soft ALTER of ``HubStore::migrate``, in Rust order, minus vec0."""
    conn.executescript(MAIN)
    conn.executescript(BOARD)
    conn.executescript(BRANCH_LINKS)
    conn.executescript(WORKSPACES)
    conn.executescript(BUS_ENTRIES)
    conn.executescript(SCHEDULE)
    for sql in SCHEDULE_ALTERS:
        _soft(conn, sql)
    conn.executescript(GUARDRAILS)
    for sql in ALTERS:
        _soft(conn, sql)
    _soft(conn, CUSTOM_NAME_FIX)
    conn.executescript(SPEND_KEYS)


def has_memory_vectors(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'memory_vectors'"
    ).fetchone()
    return bool(row and row[0] and "VIRTUAL TABLE" in row[0])


def add_memory_vectors(conn: sqlite3.Connection) -> None:
    """Create ``memory_vectors`` as Rust does. For the memory worker (lane P5) only.

    ``conn`` must have sqlite-vec loaded; stdlib sqlite3 cannot create a vec0 table, so a
    hub.db created by CA control has no ``memory_vectors`` until the worker calls this.
    Like Rust, it replaces a ``memory_vectors`` that is not a virtual table. The worker
    then owns ``meta.embedding_model`` too: it re-embeds every memory and writes the model
    name, as ``HubStore::migrate`` does when the marker is missing. CA control never
    writes that marker, so Rust opening a Python-created hub.db rebuilds the vectors.
    """
    if not has_memory_vectors(conn):
        conn.executescript(MEMORY_VECTORS)
