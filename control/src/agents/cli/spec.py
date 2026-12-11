"""The ``ca`` argument tree, as clap derive builds it from ``crates/cli/src/app/*.rs``.

Help strings are the doc comments after clap derive's processing: lines of a paragraph
joined with one space, and the one trailing period removed.
"""

from __future__ import annotations

from src.agents.cli.clap import (APPEND, BOOL, SET, SET_TRUE, Arg, Choices, Command, f64, i64,
                                 path, string, u8, u32, u64, usize)


def opt(arg_id: str, help: str = "", *, required: bool = False, default: str | None = None,
        parser=string, delimiter: str | None = None, value_name: str | None = None,
        env: str | None = None) -> Arg:
    """``#[arg(long)] field: T`` (required) or ``Option<T>`` / defaulted ``T``."""
    return Arg(arg_id, long=arg_id.replace("_", "-"), help=help, required=required,
               default=default, parser=parser, delimiter=delimiter, value_name=value_name, env=env)


def req(arg_id: str, help: str = "", *, parser=string) -> Arg:
    return opt(arg_id, help, required=True, parser=parser)


def many(arg_id: str, help: str = "", *, long: str | None = None, delimiter: str | None = None,
         value_name: str | None = None) -> Arg:
    """``Vec<T>`` (or ``Option<Vec<T>>``) option: ``ArgAction::Append``."""
    return Arg(arg_id, long=long or arg_id.replace("_", "-"), help=help, action=APPEND,
               delimiter=delimiter, value_name=value_name)


def flag(arg_id: str, help: str = "", *, requires: tuple[str, ...] = (), aliases: tuple[str, ...] = (),
         default: str | None = None) -> Arg:
    """``bool`` field: ``ArgAction::SetTrue``."""
    return Arg(arg_id, long=arg_id.replace("_", "-"), help=help, action=SET_TRUE, takes_value=False,
               requires=requires, aliases=aliases, default=default)


def pos(arg_id: str, help: str = "", *, required: bool = True, parser=string) -> Arg:
    return Arg(arg_id, help=help, required=required, parser=parser)


def cmd(name: str, about: str = "", *items) -> Command:
    args = [i for i in items if isinstance(i, Arg)]
    subs = [i for i in items if isinstance(i, Command)]
    return Command(name, about, args, subs)


_DOC = "{agent, instruction, role?, max_retries?, parallel_group?, peer?, branch?}"


def _memory() -> Command:
    scope_tier_ws = lambda: [opt("limit", default="20", parser=usize), opt("scope"), opt("tier"),  # noqa: E731
                             opt("workspace")]
    return cmd(
        "memory", "Shared memory operations",
        cmd("write", "",
            opt("tier", "short_term | episodic | semantic", default="short_term"),
            opt("scope", "global | workspace", default="global"),
            opt("agent"), opt("workspace"), opt("title"),
            many("tags", delimiter=","), pos("body")),
        cmd("list", "",
            opt("scope", "global | workspace"),
            opt("tier", "short_term | episodic | semantic"),
            opt("workspace"), flag("include_stale", default="false")),
        cmd("search", "", pos("query")),
        cmd("update", "Edit a memory in place (keeps id, tier, scope and agent). Omitted fields are "
            "left unchanged; an empty --title clears the title and an empty --tags clears the tags. "
            "Tier changes go through `promote`",
            pos("id"), opt("title"), opt("body"), many("tags", delimiter=",")),
        cmd("stale", "", pos("id"), flag("unstale", default="false")),
        cmd("promote", "Promote a memory to a higher tier (short_term→episodic→semantic)",
            pos("id"), opt("to", "episodic | semantic", default="episodic")),
        cmd("delete", "Delete a memory row permanently", pos("id")),
        cmd("compact", "Compact short-term: keep newest N, promote the rest to episodic",
            opt("keep", default="50", parser=usize)),
        cmd("purge-stale", "Permanently delete memories marked stale"),
        cmd("age-out", "Soft-stale short-term rows older than N hours",
            opt("hours", default="72", parser=i64)),
        cmd("link", "Draw a directed edge from one memory to another",
            pos("from"), pos("to"), opt("relation"), req("created_by")),
        cmd("unlink", "Remove a memory link by id", pos("link_id")),
        cmd("links", "List directed links incident on a memory", pos("memory_id")),
        cmd("related", "Walk related memories out to a given hop depth (0 is a no-op)",
            pos("memory_id"), opt("depth", default="1", parser=u8)),
        cmd("topic", "Group memories whose title, body, or tags match a topic query", pos("query")),
        cmd("suggest-links", "Score existing memories for likely links without creating any edges",
            pos("memory_id"), opt("limit", default="10", parser=usize)),
        cmd("apply-suggestions", "Apply the configured link-suggestion policy to a memory",
            pos("memory_id"), opt("mode", default="suggest"), opt("limit", default="10", parser=usize)),
        cmd("semantic-search", "Semantic vector search across memories using cosine distance",
            pos("query"), *scope_tier_ws()),
        cmd("hybrid-search", "Hybrid search blending lexical and semantic retrieval (RRF)",
            pos("query"), *scope_tier_ws()),
        cmd("reindex", "Backfill embedding vectors for all memories lacking one"),
    )


def _msg() -> Command:
    return cmd(
        "msg", "Durable inbox/outbox messages between agents",
        cmd("send", "", req("from"), req("to"), opt("kind", default="message"), opt("subject"),
            opt("workspace"), opt("task"), pos("body")),
        cmd("tag", "Send a Goal and/or wake. Goal keeps the task contract: the recipient must already "
            "be a team or session member (rejected otherwise, no spawn) and the stored body starts with "
            "`/goal`. `--goal` is an alias of `--task`. Wake may enroll a new identity, subject to wake "
            "policy",
            req("from"),
            many("to", "Comma-separated recipient agent ids", delimiter=","),
            flag("task", "Goal send. `--goal` is the same flag", aliases=("goal",), default="false"),
            flag("wake", default="false"),
            opt("subject"), opt("workspace"), opt("task_id"), opt("session"),
            flag("dispatch", "Inject each accepted target through its harness after the durable "
                 "tagged-send policy accepts delivery. Requires an absolute --workspace; rejected "
                 "targets are never dispatched", requires=("workspace",), default="false"),
            opt("kimi_mode", "Kimi-only (#363): prefix a plain-language task body with `/swarm ` or "
                "`/goal ` for this dispatch. Wins over the workspace's `kimi_mode` settings.toml "
                "override; a body that already starts with `/` (e.g. `/goal status`) passes through "
                "unchanged", parser=Choices(("swarm", "goal"))),
            pos("body")),
        cmd("poll", "", req("to"), flag("no_ack", default="false")),
        cmd("list", "", opt("to"), opt("status")),
        cmd("channel", "List one Messager-style channel (`channel:<name>` messages only)",
            pos("channel"), opt("limit", default="100", parser=usize)),
        cmd("memories", "Resolve durable memory references embedded in a message body",
            pos("message_id")),
        cmd("read", "Mark that `agent` has read `scope` (a channel id, work session id, or "
            "`dm-<agent>` pairing) as of now, or an explicit `--at` RFC 3339 timestamp. Never "
            "regresses an existing, more recent marker",
            req("agent"), req("scope"), opt("at")),
        cmd("readers", "List every team member's read marker for `scope`", pos("scope")),
        cmd("status", "Mark a message done/acked/cancelled", pos("id"), req("status")),
        cmd("edit", "Edit a message (and every sibling copy of the same team/channel broadcast). "
            "Only Harbinger's own posts may be edited (CA-106/CA-109)",
            req("id"), req("from"), pos("body")),
        cmd("delete", "Delete (cancel) a message and every sibling copy of the same team/channel "
            "broadcast. Only Harbinger's own posts may be deleted",
            req("id"), req("from")),
    )


def _wake() -> Command:
    return cmd(
        "wake", "Ephemeral wake requests (separate from durable memory/messages)",
        cmd("request", "", req("target"), opt("reason"), opt("message_id"),
            flag("human_gate", default="false")),
        cmd("list", "", opt("target"), flag("pending_only", default="false")),
        cmd("resolve", "Mark a wake delivered or cancelled", pos("id"),
            opt("status", default="delivered")),
        cmd("policy", "Get or set standing wake/human-gate policy (C4)",
            opt("set_default_gate", parser=BOOL), opt("set_allow_auto", parser=BOOL)),
    )


def _journal() -> Command:
    return cmd(
        "journal", "Append to a private, per-agent journal (never shared)",
        cmd("append", "", req("agent"), pos("entry"),
            flag("shared", "Write to the shared coordination log (`bus_entries`) instead of the "
                 "private per-agent journal file. Private files stay legacy", default="false"),
            opt("topic", "Topic for a shared entry (default `log`)"),
            opt("issue", "Issue reference for a shared entry (e.g. `#330`)"),
            opt("task", "Task id for a shared entry")),
        cmd("list", "", opt("agent"), opt("topic"),
            opt("since", "RFC3339 lower bound on `created_at`"),
            opt("issue"), opt("task"), opt("limit", parser=i64)),
    )


def _agent() -> Command:
    return cmd(
        "agent", "Manage known agent identities and A2A Agent Cards",
        cmd("list", "List known agent identities"),
        cmd("team", "List agents with persisted Messager/Orchestrate team enrollment"),
        cmd("enroll", "Enroll an existing agent on the team roster", req("id")),
        cmd("unenroll", "Remove an agent from the team roster (still privately addressable)", req("id")),
        cmd("register", "Register a new agent identity. With --team, the stored id is `<team>/<id>` "
            "(an id that already starts with `<team>/` is kept)",
            pos("id"), req("name", 'Display name, e.g. "Claude Cross"'),
            opt("team", 'Team namespace, e.g. "cross"')),
        cmd("register-card", "Register an A2A Agent Card for discovery",
            req("agent"), req("path", "Path to the agent.json card file", parser=path)),
        cmd("set-avatar", "Set an agent's profile image from a local file. Any identity may set any "
            "agent's avatar, including its own",
            pos("agent_id"),
            pos("path", "Path to a png/jpg/gif/webp (or any file; unknown types are stored as "
                "octet-stream)", parser=path)),
        cmd("clear-avatar", "Clear an agent's profile-image pointer. The attachment file is kept",
            pos("agent_id")),
    )


def _task() -> Command:
    return cmd(
        "task", "Sequential multi-agent workflow tasks (C5)",
        cmd("create", f"Create a workflow. --steps is JSON array of {_DOC} objects. Consecutive steps "
            "sharing parallel_group form a bounded parallel stage. branch = {criteria: [GateCriterion], "
            "combinator?: all|any, on_pass: {kind: next|stage|done|fail, index?}, on_fail?: same} picks "
            "the next stage with Schedule's gate evaluator (needs --workspace)",
            req("title"), opt("workspace"), req("steps"),
            opt("max_parallel", "Max concurrent wakes inside a parallel stage (default 4)", default="4",
                parser=u32),
            flag("require_approval", default="true")),
        cmd("list", "", opt("status")),
        cmd("get", "", pos("id")),
        cmd("advance", "Advance one **stage** (or complete after the last stage). Fails while a "
            "parallel stage still has open agents", pos("id"), opt("from"), opt("note")),
        cmd("complete", "Mark one agent finished in the current parallel stage (wakes queued agents)",
            pos("id"), req("agent"), opt("note")),
        cmd("retry", "Wake queued parallel members, or re-dispatch the stage (honours max_retries)",
            pos("id"), opt("from"), opt("note")),
        cmd("cancel", "", pos("id")),
    )


def _budget() -> Command:
    return cmd(
        "budget", "Per-agent spend budgets and exhaustion handoffs (C6)",
        cmd("set", "Set (or reset) an agent's budget", req("agent"), req("limit", parser=f64)),
        cmd("status", "Show an agent's current spend/limit/pause status", pos("agent")),
        cmd("spend", "Record spend against an agent's budget", req("agent"), req("amount", parser=f64)),
        cmd("consume", "Reserve units before an external provider call; rejects over-limit calls",
            req("agent"), req("amount", parser=f64)),
        cmd("pause", "Pause an agent, write a Markdown handoff summary, and hand the task off to "
            'another agent (or "human" by default)',
            req("agent"), opt("task"), req("objective"), req("completed"), req("missing"),
            opt("delegate_to")),
        cmd("resume", "Clear a budget pause so the agent can receive wakes again", pos("agent")),
    )


def _audit() -> Command:
    return cmd(
        "audit", "Observe filesystem changes and retain them for owner review",
        cmd("watch", "Watch a directory recursively until interrupted", pos("root", parser=path)),
        cmd("pending", "List changes that have not yet been owner-approved or quarantined"),
        cmd("list", "List all recorded changes"),
        cmd("approve", "Mark one event approved, or approve all currently pending events",
            pos("id", required=False), flag("all", default="false")),
        cmd("quarantine", "Mark an event as quarantined pending a later remediation workflow", pos("id")),
        cmd("verify", "Verify every hash-chain link"),
    )


def _review() -> Command:
    return cmd(
        "review", "Classified review findings and owner corrections (Team Scorecard T7)",
        cmd("finding", "Record one classified review finding on the hash-chained audit stream. Findings "
            "are the evidence layer behind the scorecard's reviewer-side signature (fix-find rate, "
            "owner-override reversals)",
            req("reviewer", "Reviewer agent id (explicit identity — never inferred)"),
            opt("task", "Hub task id the finding belongs to (optional but feeds fix-find rate)"),
            req("severity", "blocking | major | minor | note"),
            req("origin", "implementation_defect | changed_requirement | clarification | "
                "reviewer_preference"),
            opt("note")),
        cmd("correct", "Owner correction of a finding's classification. Correction, not deletion: the "
            "original row stays on the chain and this row points at it, which is exactly the reversal "
            "signal",
            req("finding_id", "Audit id of the `review.finding` row being corrected"), req("reason")),
    )


def _inbox() -> Command:
    return cmd(
        "inbox", "Run a long-lived adapter-facing inbox consumer",
        cmd("watch", "Stream an agent's pending messages as JSONL until interrupted",
            req("agent"),
            opt("interval_ms", "Poll interval in milliseconds", default="500", parser=u64),
            flag("accept_gated", "Consume wakes marked as requiring human approval. Use only when the "
                 "adapter itself is the approved recipient boundary", default="false"),
            opt("forward", "Optional long-lived adapter program. JSONL records are forwarded to its "
                "stdin in addition to this command's stdout", parser=path, value_name="PROGRAM"),
            many("forward_args", "Argument passed to --forward; may be repeated", long="forward-arg")),
    )


def _harness() -> Command:
    return cmd(
        "harness", "Poll a harness's on-disk session transcript into the shared hub (C12)",
        cmd("capture", "Read a harness's on-disk session transcript and record any new "
            "assistant-authored text into the shared hub (C12), the same way the desktop's periodic "
            "refresh does — but usable headless, so a C13 live acceptance run does not require the "
            "Tauri app to be open",
            req("harness", "grok | claude | chat (Codex) | gemini"),
            req("workspace", "Absolute path to the workspace the harness session ran in", parser=path),
            opt("disk_session", "The harness's own on-disk session/conversation id. Locates one "
                "specific transcript; omit to use the most recently modified one"),
            opt("hub_session", "The Chat & Memory work-session uuid to scope this capture into "
                "(`channel:session:<id>:capture`). Omit to post to the team feed")),
    )


def _telegram() -> Command:
    return cmd(
        "telegram", "Telegram remote-control bot (U25). Opt-in; outbound long-poll only",
        cmd("pair", "Print a one-time pairing code (valid 10 minutes)"),
        cmd("status", "Show bound Telegram user ids and whether a bot token is set"),
        cmd("unbind", "Remove one bound user, or every bound user if `--user-id` is omitted",
            opt("user_id", parser=i64)),
        cmd("run", "Long-poll Telegram and map commands onto the Hub (opt-in, outbound only)"),
    )


def _discord() -> Command:
    return cmd(
        "discord", "Discord remote-control bot (U25). Opt-in; outbound channel poll only",
        cmd("pair", "Print a one-time pairing code (valid 10 minutes) for a guild channel",
            req("channel", "Snowflake id of the channel the bot watches for `/start <code>`", parser=u64)),
        cmd("status", "Show bound Discord user ids and whether a bot token is set"),
        cmd("unbind", "Remove one bound user, or every bound user if `--user-id` is omitted",
            opt("user_id", parser=u64)),
        cmd("run", "Poll bound Discord channels and map commands onto the Hub (opt-in, outbound REST "
            "only; needs the Message Content intent)",
            opt("interval_secs", "Seconds between poll cycles (clamped to >= 5; Discord rate limits)",
                default="5", parser=u64)),
    )


def _sync() -> Command:
    return cmd(
        "sync", "Cloud Drive sync (S4). Owner-started only; preview never transfers",
        cmd("preview", "Show account, policy counts, last verified base, and schema warnings"),
        cmd("up", "Owner-started upload run. Takes the Hub lock; encrypts a snapshot"),
        cmd("down", "Owner-started download run. Takes the Hub lock; restores into staging"),
        cmd("sync", "Owner-started up then down. Takes the Hub lock; never replaces live hub.db"),
        cmd("cancel", "Release a held Hub sync lock"),
        cmd("conflicts", "List staged conflicts as JSON (slug, reason, decision)"),
        cmd("resolve", "Apply an owner choice: local | remote | keep-both | manual",
            pos("slug"), pos("choice")),
        cmd("tombstones", "List confirm-only tombstones as JSON"),
        cmd("expired", "List expired tombstone/conflict cleanup candidates (no delete)"),
        cmd("purge-expired", "Owner-explicit purge of expired tombstones and conflict copies only",
            flag("confirm", "Required. Lists expired items, then deletes only those")),
        cmd("devices", "List the local trust list as JSON (hashed folders, no key material)"),
        cmd("register", "Register a device UUID as trusted", pos("id")),
        cmd("revoke", "Revoke a device UUID. Does not rotate cloud-sync.key", pos("id")),
        cmd("trust", "Owner re-trust of a device UUID", pos("id")),
        cmd("retry", "Owner-started retry of a pending resume. Invalid without resume.json"),
        cmd("history", "Print recent sync history (redacted)"),
        cmd("diagnostics", "Export redacted diagnostics JSON"),
        cmd("limits", "Show bandwidth/quota limits"),
    )


def _tool() -> Command:
    run = cmd("run", "Run a PATH program with explicit argv (never a shell)",
              opt("cwd", "Working directory. Defaults to the current directory", parser=path),
              opt("workspace", "Workspace root used by the sandbox. Defaults to --cwd", parser=path),
              pos("program", "Program name on PATH (Standard/Strict) or absolute path (Permissive)"),
              Arg("args", help="Arguments passed as data, one argv slot each", action=APPEND,
                  multiple=True, trailing_var_arg=True, allow_hyphen=True))
    run.allow_hyphen_values = True
    return cmd(
        "tool", "OS-level tool execution with sandbox and audit (P5)",
        run,
        cmd("approve", "Execute a pending `os_tool.proposed` audit after human approval", pos("id")),
        cmd("pending", "List pending OS-tool proposals"),
    )


def _schedule() -> Command:
    return cmd(
        "schedule", "Scheduled Goals: list/create/get/cancel plus the headless tick OS triggers invoke "
        "(S4 / #354). Thin wrapper over the shared Hub API — dispatch, gates, budget, and wake policy "
        "all live in `hub`",
        cmd("list", "List scheduled tasks, newest first. --status filters by state",
            opt("status", "scheduled | active | paused | completed | cancelled | failed")),
        cmd("create", "Create a scheduled task (one-shot by default; --repeat-interval-secs keeps it "
            "re-prompting until gates pass or a stop condition trips)",
            req("name"), req("instruction"),
            req("target", 'Agent id to target, or "team" for the standing roster'),
            req("workspace", "Absolute workspace path the schedule runs against"),
            req("fire_at", "First-fire time, RFC3339"),
            opt("repeat_interval_secs", "Seconds between re-prompts while gates are unmet. Omit for a "
                "one-shot task (fires once, no gate loop)", parser=i64),
            opt("response_timeout_secs", "Wait for a response this long before counting the attempt "
                "as failed (against max-attempts) and re-prompting", default="3600", parser=i64),
            opt("gate_criteria", "JSON array of GateCriterion objects, same shape the hub stores, e.g. "
                '[{"kind":"max_lines_per_file","max_lines":100,"globs":["**/*.rs"]}]', default="[]"),
            opt("gate_combinator", "How criteria combine: all (default) | any", default="all"),
            opt("credit_allowance", "In-hub credit ceiling for this task. Enforced by headless tick",
                parser=f64),
            flag("stop_on_quota_exhausted", "Also pause when a live provider-quota window is "
                 "exhausted. Only the in-app poller (S6) can honor this; headless `ca schedule tick` "
                 "never sees live quota (S5c bridges that gap)", default="false"),
            opt("max_attempts", "Mandatory stop condition: attempts cap, >= 1", default="1", parser=u32),
            opt("deadline", "Optional wall-clock cutoff, RFC3339"),
            opt("created_by", default="human"),
            opt("handoff_metadata", 'JSON object `{"reason":"...","priority":...}` stored for audit '
                "only"),
            opt("context_filter", "Opt-in prior-context filter: strip_tools, cap:<n>, summarize, or a "
                "comma-separated list. Omit to keep the full unfiltered prompt")),
        cmd("get", "Show one scheduled task as JSON", pos("id")),
        cmd("cancel", "Cancel a scheduled task (terminal; already-terminal tasks are a no-op)", pos("id")),
        cmd("tick", "Run the dispatch/response/gate state machine for every due task and print a "
            "per-task outcome summary. This is the headless entry point OS triggers (cron/systemd) "
            "invoke. Enforces the in-hub credit allowance only — live provider quota is app-side and "
            "out of reach here (see roadmap S5c)",
            opt("now", "Override the execution clock (RFC3339) for diagnostics. This still dispatches "
                "real work; it is NOT a dry run. Defaults to the real current time")),
    )


def _guardrail() -> Command:
    enable_on = opt("on", "`true` (default) enables; `--on false` disables", default="true", parser=BOOL)
    enable_on.action = SET
    return cmd(
        "guardrail", "Guardrails (P16 / #360): content tripwires screened before a task step or "
        "scheduled prompt is dispatched, and before a reply is accepted. Not an approval gate — sits "
        "before P5 and Schedule gates",
        cmd("list", "List rules (hub-wide plus --workspace's when given), oldest first",
            opt("workspace", "Absolute workspace path; omit for every rule")),
        cmd("add", 'Add a rule. --spec is one JSON object: {"kind":"deny_phrases","phrases":[...],'
            '"case_insensitive":true} | {"kind":"require_phrases","phrases":[...]} | {"kind":"max_chars",'
            '"max":N} | {"kind":"no_secrets"}',
            req("name"),
            req("stage", "input (screens a prompt before dispatch) | output (screens a reply before a "
                "stage advances / a gate is evaluated)"),
            opt("mode", "blocking (default) | parallel — see `hub::guardrails`", default="blocking"),
            opt("workspace", "Absolute workspace this rule is limited to; omit for hub-wide"),
            req("spec")),
        cmd("enable", "Enable or disable a rule without deleting it", pos("id"), enable_on),
        cmd("remove", "Delete a rule", pos("id")),
        cmd("check", "Dry-run: screen text (or stdin with -) against the effective rules for a "
            "stage/workspace. Writes no audit row",
            req("stage"), opt("workspace"), pos("text", 'Text to screen; "-" reads stdin')),
    )


def build() -> Command:
    """The whole ``ca`` tree (``app::Cli``), built."""
    root = cmd(
        "ca", "Coding-Assistants shared hub CLI",
        opt("home", "Hub data directory (contains hub.db, journals/, markdown/, wake/). Defaults to "
            "$CA_HOME or ~/.coding-assistants", parser=path, env="CA_HOME"),
        cmd("init", "Create the hub data directory and database if they don't exist yet"),
        _memory(), _msg(), _wake(), _journal(), _agent(),
        cmd("agents", "Backward-compatible alias for `agent list`"),
        cmd("export-markdown", "Export episodic/semantic memory as git-friendly Markdown",
            opt("out", parser=path),
            flag("commit", "`git add` + `git commit` the export if `out` (or the default `markdown/` "
                 "dir) is inside a Git work tree (M3). No-op, not an error, outside a repo or when "
                 "nothing changed"),
            Arg("message", long="message", requires=("commit",))),
        _task(), _budget(), _audit(), _review(), _inbox(), _harness(),
        cmd("shutdown", "Persist a cancellation/shutdown handoff so interrupted work is not lost (C6)",
            req("agent"), opt("task"), req("objective"), req("reason"), opt("delegate_to")),
        cmd("tui", "Launch the keyboard-driven Ratatui terminal client (U7)",
            opt("workspace", "Override the active workspace path for this invocation", parser=path),
            opt("session", "Override the active session ID for this invocation"),
            flag("set_as_default_workspace_settings", "Persist the specified invocation workspace as "
                 "the default workspace setting", requires=("workspace",)),
            flag("set_as_default_session_settings", "Persist the specified invocation session as the "
                 "default session setting", requires=("session",))),
        _telegram(), _discord(), _sync(), _tool(), _schedule(), _guardrail(),
        cmd("preflight", "Read-only C13 owner-run inspector. Never writes Hub, settings, or `.agent/**`",
            opt("workspace", "Repository to hash for Markdown-bus fallback files. Must be absolute",
                parser=path),
            opt("session", "Existing work-session id to describe (not created)"),
            flag("json", "Emit JSON instead of the #113 markdown block", default="false")),
    )
    return root.build()


__all__ = ["build", "SET"]
